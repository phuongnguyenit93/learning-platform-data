# Comparing Live State Against the Plan to Detect Intervening Changes

Before deployment, a pipeline typically holds a reviewed plan: which artifact will run, which configuration will apply, which resources will change, and which environment is targeted. Yet between planning time and execution time, the environment can still change. An operator might edit settings directly, another pipeline might deploy the same service, an autoscaler might adjust replica counts, or an emergency infrastructure change might be applied outside the expected workflow.

If the pipeline executes an outdated plan without re-checking live state, it may overwrite newer changes, apply a step that no longer fits, or deploy into an environment that has diverged from what was approved. Therefore, pre-deployment checks must compare **actual live state** against the **approved plan**, catch any intervening changes, and decide whether to proceed or re-plan.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson focuses on verifying state right before execution. The goal is to ensure deployment actions rest on fresh, accurate target data and remain explainable, while avoiding conflicts when multiple people or automated tools modify the same system.

## 1. Plans and Live State Can Diverge

A deployment plan describes intended state or actions. It may come from manifests, configuration, Infrastructure as Code (IaC), a release record, a migration plan, or a CD tool's diff computation.

Live state is what the system actually contains at check time: running resources, applied configuration, application versions, data schemas, dependency health, access permissions, and changes not captured in the plan.

Three concepts to distinguish:

- **Desired state:** the state configuration or the plan declares the system should reach.
- **Observed/actual state:** the state the platform or API reports currently exists.
- **Planned change:** the delta the tool expects to execute to bring actual state to desired state.

A deployment plan is trustworthy only for the inputs and state it observed. If live state shifts after the plan was generated, the planned delta may have shifted too.

### 1.1. Example of an Intervening Change

Suppose the deployment plan for **catalog-api** intends to:

- Upgrade the image from digest A to digest B.
- Keep three replicas.
- Use config revision **catalog-prod-42**.
- Make no database schema changes.

After the plan is reviewed but before apply runs, an on-call operator scales replicas to five to handle a traffic spike and updates production timeouts to revision **catalog-prod-43**. If the pipeline blindly applies the old plan, it may scale replicas back down to three or overwrite the newly tuned timeout.

An intervening change is not necessarily wrong. It may be a valid, approved incident mitigation. The problem is that the stale plan does not account for it. The pipeline must detect it, verify its origin, and decide whether to re-plan or preserve the approved change.

### 1.2. Sources of Live State Changes

| Source of change | Example | Risk if unverified |
|---|---|---|
| Operators | Editing env vars, replicas, or firewall rules in the console | Pipeline overwrites emergency fixes |
| Other pipelines | Two releases modifying the same service or shared resource | Overlapping updates and inconsistent state |
| Automated controllers | Autoscalers, operators, GitOps controllers | Competing tools fight over resource state |
| Platform/cloud | Node replacement, IP changes, managed service state shifts | Plan relies on stale infrastructure info |
| Migrations/jobs | Schema or data updated ahead of release | Old/new apps lose compatibility |
| External dependencies | API version, quota, certificate, or endpoint changes | Earlier checks no longer reflect live conditions |
| Security operations | Credential revocation, policy updates, or closing ports | Workload fails to authenticate or connect post-deploy |

Not every runtime change must block rollout. For instance, an autoscaler adjusting replicas from metrics is normal behavior within policy. What you must catch are changes that break the plan's assumptions, ownership, or safety preconditions.

## 2. What to Compare Before Deployment?

Pre-deployment comparison must cover every component the release reads, modifies, or depends on. Tailor scope to system complexity; a simple web app needs fewer checks than a distributed platform with dedicated databases, queues, and infrastructure.

| Category | Information to compare | Verification question |
|---|---|---|
| Target | Account, project, cluster, region, namespace, subscription | Are we targeting the exact approved environment? |
| Artifact | Version, digest, signature, provenance | Does the actual artifact match the release record? |
| Workload | Running image, replicas, rollout state, labels | Is another release or rollout already in progress? |
| Configuration | Config revision, feature flags, secret references | Are there changes missing from the plan? |
| Infrastructure | Resource versions, IaC state, network, storage, quotas | Is there drift or out-of-band resource modification? |
| Data | Schema version, migration history, backup status | Is the migration still compatible and has data state changed? |
| Dependencies | API versions, endpoints, certificates, quotas, health | Do integration assumptions still hold? |
| Security | IAM/RBAC, service identities, network policies | Do current permissions and policies allow the operation? |
| Change activity | Active deployments, maintenance, incidents, locks | Is another activity conflicting? |

Comparisons should consult each component's authoritative source of truth. Pull running app versions from runtime metadata or deployment controllers; pull config revisions from the config management store; pull migration state from an authoritative migration ledger or database metadata.

### 2.1. Verifying the Exact Target Before Reading or Writing

Targeting the wrong environment is one of the severest deployment mistakes. The name **production** may exist across multiple cloud accounts, clusters, or regions. Pipelines must verify full identifiers:

- Account/project/subscription ID.
- Cluster or API endpoint.
- Region/zone.
- Namespace or resource group.
- Service and workload name.
- Environment label or release target ID.

Do not rely only on display names or shell defaults. Before applying, confirm the live target matches the release record and approval.

### 2.2. Comparing Artifacts and Running Versions

Tags like **2.8.0** help humans read versions, yet can be moved if a registry allows overwrites. When checking running versions, compare actual digests against planned digests.

Example:

| Attribute | Plan | Live state | Conclusion |
|---|---|---|---|
| Artifact tag | `catalog-api:2.8.0` | `catalog-api:2.7.4` | Older version currently running |
| Target digest | `sha256:ab12...` | `sha256:cd34...` | Not yet deployed |
| Config revision | `catalog-prod-42` | `catalog-prod-42` | Matches |
| Active rollout | None | Another deployment running | Conflict risk |

If the digest in the registry changed from the checked digest, halt and verify its origin. If live state is simply running the expected prior version, the pipeline can proceed once other conditions pass.

## 3. Distinguishing Drift, Valid Changes, and Dynamic State

Not every difference represents configuration drift to be reverted. Classify differences before acting.

### 3.1. Configuration Drift

Drift is a discrepancy between actual state and desired/managed state not explained by an approved change. Examples:

- A network port opened directly in the cloud console.
- An environment variable edited outside the repository.
- Replicas manually scaled with no matching manifest update.
- A node pool or storage policy differing from IaC.
- A service account granted extra permissions outside the process.

Drift can stem from misconfiguration, an emergency fix, or unauthorized access. Never automatically revert all drift before determining its origin and impact.

### 3.2. Approved Changes Missing from the Current Plan

A change may have been approved under an incident or another change request, yet not merged into the current release plan. Verify approval, owner, timestamp, and scope. If valid, update desired state or generate a new plan incorporating it.

### 3.3. Dynamic State Managed by Controllers

Some attributes are adjusted automatically by the platform:

- Replica counts managed by an autoscaler.
- Platform-assigned endpoints or IP addresses.
- Pods placed on different nodes by the scheduler.
- Automatically renewed certificates.
- Continuously changing queue depths, cache states, or connection counts.

Do not treat these as drift merely because live values differ from an older snapshot. Separate statically managed fields from dynamic fields, and identify the owning controller. If a pipeline tries to overwrite a controller-managed field, two systems can fight over updates continuously.

### 3.4. Discrepancy Classification Matrix

| Discrepancy type | Signal | Handling |
|---|---|---|
| Expected change | Covered in plan or managed by an authorized controller | Proceed if other gates pass |
| Approved change | Has valid approval/change record missing from current plan | Update plan and re-review |
| Unapproved drift | No clear change origin or approval | Pause, investigate, and identify owner |
| Concurrent operation | Another pipeline/job is modifying the same resource | Wait for lock or completion, then refresh and re-plan |
| Dynamic state | Value fluctuates automatically at runtime | Validate against invariants/policies rather than static snapshots |
| Unknown state | Unreachable API or missing observation data | Never assume pass; resolve observability error before applying |

## 4. Pre-Apply Comparison Workflow

A practical workflow chains steps from target verification right up to pre-mutation checks.

### Step 1: Load the Approved Plan

Load release ID, artifact digest, config revision, target, resources slated for change, migration plan, rollout strategy, and approval. Verify approval validity and plan version.

### Step 2: Read Live State from Authoritative Sources

Fetch workload state, configuration, infrastructure, data, dependencies, and active deployments. Record timestamps and API/resource versions or revisions so you know exactly when data was read.

### Step 3: Normalize and Compare

Strip irrelevant dynamic fields or normalize ordering/formatting before diffing. Compare meaningful attributes against the plan, classify differences, and assess impact.

### Step 4: Check Concurrent Activity

Check deployment locks, IaC state locks, maintenance windows, migration jobs, and open change requests. Determine whether another process owns or is modifying the same resource.

### Step 5: Decide

- No significant discrepancy: continue through remaining preflight gates.
- Approved change present: update the plan, diff, and re-review.
- Unexplained drift present: pause and investigate.
- Concurrent activity detected: wait or sequence cleanly, then re-read state.
- Unable to read state: stop apply until reliable data is obtained.

### Step 6: Re-Read Immediately Before Execution

A comparison run at pipeline start may already be stale by apply time. Run a final check close to mutation time, using version preconditions or locks to minimize the gap between check and execution.

### Step 7: Record Evidence

Store plan ID, target ID, live state snapshot/revision, diff, change origin, decision, actor, and timestamp. If proceeding after accepting a discrepancy, document rationale and approval.

~~~mermaid
flowchart TD
    A["Load plan and approval"] --> B["Verify target"]
    B --> C["Read actual state"]
    C --> D["Normalize and compare with plan"]
    D --> E["Check locks and concurrent activity"]
    E --> F{"Significant discrepancy?"}
    F -->|No| G["Final check right before apply"]
    F -->|Yes, approved| H["Update plan and re-review"]
    F -->|Yes, unexplained| I["Pause and investigate"]
    F -->|Concurrent operation| J["Wait/coordinate then re-read"]
    H --> G
    J --> C
    I --> K["Record and resolve drift"]
    G --> L{"Preconditions still hold?"}
    L -->|Yes| M["Apply per plan"]
    L -->|No| C
    M --> N["Verify outcome and store evidence"]
~~~

## 5. Controlling Concurrent Changes

When multiple pipelines or operators modify the same resource, snapshot comparison alone is insufficient. Coordination mechanisms prevent two operations from overwriting each other or acting on stale state.

### 5.1. Resource or Scope Locking

Locks prevent multiple processes from mutating a protected resource simultaneously. Lock scopes can target:

- Service and environment, e.g., **catalog-api/production**.
- Terraform state or workspace.
- Database schema or migration domain.
- Cluster/namespace or shared resource group.
- Release train or maintenance window.

Locks should record owner, start time, TTL/lease, and process metadata. If a lock stays held too long because a worker died or a pipeline disconnected, provide stale-lock detection and controlled release.

Overly broad locks bottleneck parallel deployments; overly narrow locks miss shared resources. Size lock scopes around actual dependencies and mutation boundaries.

### 5.2. Optimistic Concurrency and Version Checks

Not every system needs long-lived exclusive locks. Another pattern is reading the current version, preparing the change, and writing only if the version has not changed—optimistic concurrency control.

Conceptual flow:

1. Read resource and receive revision **r17**.
2. Build change against **r17**.
3. Submit update conditioned on revision still equal to **r17**.
4. If the resource moved to **r18**, the server rejects the update.
5. Read the new state, recompute diff, and re-plan.

Some APIs support `ETag`/`If-Match`, resource versions, or similar preconditions. In Kubernetes, object updates can pass `metadata.resourceVersion` to detect modifications since the read. Exact details depend on your APIs and tools.

Optimistic concurrency detects stale writes, though it does not substitute for validating semantic correctness. After a conflict, the pipeline must re-read and re-evaluate rather than blindly retrying the stale payload.

### 5.3. State Locking in IaC

IaC tools use state locks to prevent concurrent applies on the same state file. Locks keep two runs from corrupting state or racing on a resource group. However, state locks do not prevent someone from editing resources directly in the cloud console or via another tool not sharing that state.

Therefore, still refresh/re-plan and check provider drift. When a backend lacks locking or locking is disabled, concurrent apply risk increases.

### 5.4. Serializing Migrations

Database migrations typically need a lock or leader/lease mechanism so only one process runs migrations at a time. A migration ledger should record version, status, timestamp, and outcome. If a migration is running or failed mid-way, the next release must inspect live state before retrying.

Never allow multiple independent services to alter a shared schema without clear ownership and migration sequencing.

## 6. Refresh, Diff, and Re-Planning

Refresh fetches fresh live state from the target system to update the tool's planning inputs. Diff shows discrepancies among desired state, stored state, and actual state. Re-planning produces a fresh plan from updated inputs and live state.

Typical loop:

1. Refresh state from the provider/API.
2. Compute diff between actual state and desired state.
3. Classify intended changes versus drift.
4. Update manifests or config if valid changes exist.
5. Generate a new plan.
6. Re-review and re-approve if change scope differs from the old plan.
7. Apply the new plan using appropriate locks or preconditions.

### 6.1. Diff Example

Suppose the old plan wanted two replicas and a 2-second timeout:

~~~diff
 replicas: 2
-timeout_ms: 2000
+timeout_ms: 1500
~~~

Live state, however, currently has five replicas and a 1,000 ms timeout due to an emergency fix. Acting only on the old diff could shrink replicas to two and raise timeout back to 1,500 ms. Before applying, determine why live state changed, whether it was approved, and what the new target should be.

A revised plan can keep five replicas during peak load, retain the service owner's timeout setting, and update only the image. That revised plan must be reviewed for its actual scope of change.

### 6.2. Plan Validity Windows

A plan reflects a snapshot at time $T$. As the gap between $T$ and apply time widens, the chance of intervening changes increases. Enforce a plan TTL or require regeneration when:

- The defined expiration period elapses.
- Resource version or state revision changes.
- A new deployment or migration touches the same resource.
- Approval expires or the change window closes.
- Artifact digest, config revision, or target changes.
- A critical dependency changes version, endpoint, or state.

TTL does not replace version checks. A plan generated seconds ago can still go stale if another operation lands right afterward.

### 6.3. Saved Plans and Approvals

With tools supporting saved plans, ensure approvals bind to the exact plan artifact or plan hash. If the plan changes after review, the prior approval must not silently carry over to the new scope.

Preserve:

- Plan ID/hash and creation timestamp.
- Source revision, artifact digest, and config revision.
- Target environment ID.
- State revision or snapshot reference.
- Projected create/update/delete actions.
- Reviewer and approval scope.
- Expiration time.

If tooling cannot guarantee a saved plan remains valid at apply time, enforce precondition/version checks or refresh/re-plan per tool guidance.

## 7. Closing the Gap Between Check and Execution

A key risk is TOCTOU (time-of-check to time-of-use): state is checked at one moment, yet changes before the operation acts on it. For example, a pipeline reads config revision **r17**, someone updates it to **r18**, and the pipeline writes based on **r17**.

Reduce this risk by:

- Holding a lock from the final check through completion of conflicting mutations.
- Using conditional writes or resource version preconditions.
- Minimizing the delay between preflight and apply.
- Splitting large operations into smaller steps with re-checks between steps.
- Checking state before every non-idempotent mutation.
- Halting on API conflict or version mismatch; never retrying stale payloads.
- Verifying actual state after apply.

You cannot eliminate every external change in a distributed system. The aim is to guard critical synchronization boundaries, detect conflicts, and fail safely when assumptions break.

## 8. Dry-Runs and Their Limits

Dry-run or plan modes preview intended changes without mutating live state. They help reviewers spot unintended operations.

However, dry-runs reflect only what the tool knows at run time within API/provider limits. They may miss:

- Changes occurring after the dry-run completes.
- Unmodeled external system side effects.
- Runtime behavior tied to live traffic or new data.
- APIs whose validation semantics differ from apply semantics.
- Manual edits on resources not yet refreshed in state/provider.
- Effects of unsimulated concurrent operations.

Treat dry-run as one preflight layer, not a guarantee that apply is safe. Pair it with refresh, diff, locks/version checks, and post-execution verification.

## 9. Practical Example: Intervening Production Change Between Plan and Apply

Suppose release **catalog-api 2.8.0** is prepared at 09:00. The plan records:

- Three replicas.
- Config revision **catalog-prod-42**.
- Database schema **v31**.
- No active competing rollouts.

The plan is reviewed for a 09:20 apply. At 09:12, on-call scales replicas to five for traffic; at 09:15, a configuration pipeline tunes timeouts and creates revision **catalog-prod-43**. When final preflight runs, it detects actual state differs from the plan.

Resolution workflow:

1. Pipeline halts and refuses to apply the stale plan.
2. Logs deployment ID, config revision, and change timestamps.
3. Confirms the replica increase belongs to an approved incident action.
4. Confirms **catalog-prod-43** is accepted by the service owner.
5. Refreshes state and generates a new plan updating only the image digest while keeping current replicas and config revision.
6. Re-reviews the diff and obtains approval for the new plan.
7. Verifies lock/version preconditions, then applies.
8. Post-rollout, verifies image digest, replicas, config revision, and health/metric gates.

This ships the new release without clobbering valuable emergency mitigations. Had the origin of the new revision been unknown, the workflow would pause for investigation before mutating anything.

## 10. Common Pitfalls When Comparing Live State

| Pitfall | Consequence | Improvement |
|---|---|---|
| Generating a plan once and applying late | Plan rests on stale state | Refresh and validate plan freshness right before apply |
| Comparing names/versions instead of digests | Risks deploying tampered or swapped artifacts | Compare digests and release records |
| Ignoring manual edits | Overwrites hotfixes or emergency changes | Detect drift, verify owner and approval |
| Auto-reverting all drift | Strips valid mitigations or worsens incidents | Classify origin and impact before reconciling |
| Skipping locks on shared resources | Pipelines overwrite one another | Lock by service/state/migration domain |
| Retrying stale payloads after version conflict | Forces writes from outdated assumptions | Re-read, diff, and re-plan |
| Treating dry-run as safety proof | Misses post-check mutations | Combine preconditions with final check |
| Snapshotting dynamic fields | Triggers false drift and fights controllers | Define field ownership and dynamic invariants |
| Not recording revisions/snapshots | Cannot explain what state informed the plan | Save timestamps, resource versions, and plan IDs |
| Unbound approvals | Old approval applied to altered scope | Bind approvals to plan hash and target |
| Skipping post-apply state checks | Misses partial failures | Re-read actual state and verify post-deploy |

## 11. Pre-Deployment Comparison Checklist

### Plan and Target

- [ ] Release ID, plan ID, and approval remain valid.
- [ ] Artifact digest and config revision match the release record.
- [ ] Account/project, cluster, region, namespace, and workload match the target.
- [ ] Plan hash or revision is recorded.
- [ ] Approval binds to the exact plan and deployment scope.

### Live State

- [ ] Running workload version, digest, replicas, and rollout state were re-read.
- [ ] Config revision and secret references are verified.
- [ ] IaC/provider state and live resources were refreshed appropriately.
- [ ] Schema/migration state and backup readiness were checked.
- [ ] Dependency versions, endpoints, quotas, and certificates remain valid.
- [ ] Any manual or emergency changes have clear owners and approvals.

### Conflicts and Freshness

- [ ] No conflicting pipeline, migration, or change job is running.
- [ ] Locks or concurrency controls are verified.
- [ ] Resource versions/ETags/preconditions still match where supported.
- [ ] Plan has not exceeded TTL or changed post-approval.
- [ ] Diff contains only reviewed operations.
- [ ] On conflict, the pipeline re-reads and re-plans instead of retrying stale payloads.

### Execution and Evidence

- [ ] Final preflight runs close to apply time.
- [ ] Comparison results and discrepancies are logged.
- [ ] Execution can halt safely on unknown state or incomplete observations.
- [ ] Post-apply, actual state is re-read and checked against desired state.
- [ ] Deployment record logs plan, target, revision, actor, and outcome.

## 12. Measuring Effectiveness of Intervening-Change Checks

Track metrics such as:

- **Drift detection rate:** share of unplanned changes caught prior to apply.
- **Stale plan rejection rate:** share of plans rejected due to changed state/revision.
- **Concurrent deployment conflict rate:** frequency of detecting competing mutations on a resource.
- **Unexplained drift count:** discrepancies lacking an identified source or owner.
- **Preflight duration:** time from starting comparison to apply readiness.
- **Plan re-approval rate:** share of plans requiring re-review after live state shifted.
- **Post-apply convergence rate:** share of resources reaching desired state after execution.

Do not optimize by suppressing drift detection or forcing fewer re-plans. Stronger detection may reject more stale plans, yet lowers the risk of overwriting fixes and deploying on outdated assumptions. Interpret these metrics alongside concurrent-change incidents, deployment lead time, and audit quality.

## 13. Conclusion

Comparing live state against the plan is an essential safeguard prior to deployment. Pipelines must verify the exact target, artifacts, configuration, infrastructure, data, dependencies, and running activity; separate unapproved drift from valid changes or dynamic controller state; and enforce locks, version checks, or conditional writes to catch conflicts.

When live state diverges from the plan, the safe response is to verify the change's origin, refresh inputs, recompute the diff, and re-plan if needed. Bind plans and approvals to concrete revisions, and run the final check right before apply. After execution, re-read actual state to confirm convergence. This prevents overwriting intervening changes and keeps every deployment explainable, controlled, and auditable.
