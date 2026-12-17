# Serializing Changes and Preventing Old Deployments from Overwriting New Ones

Multiple pipelines can simultaneously request deployment of the same service within a short window. An earlier run starts first but takes longer to build; a newer run starts later, finishes faster, and pushes the new version to production; then the older run continues and overwrites the newer version with an outdated artifact. Similar situations occur when two operators click deploy together, a job retries after a timeout, one region processes slowly, or a rollback runs concurrently with a new release. Each individual job may report success, yet the environment's final state does not match the release the organization intends to keep.

Within **DEVSECOPS_PIPELINE_SECURITY**, privileged deployments require ordering and state-update authority enforced at the service/environment level. Never rely on job start times, message arrival order, or workflow cancellation to guarantee ordering. Define policies for competing releases, issue monotonically increasing revisions or fencing tokens, lock/queue per target, check expected state before writing, and verify the actual digest post-deployment. Rollbacks must also be modeled as intentional new changes so old runs cannot overwrite newer decisions.

## 1. Why Can Deployments Race?

Asynchronous pipelines have multiple points where execution order diverges from request order:

- Run A is created earlier yet takes longer in build, scan, or approval wait than run B.
- Two different workflows deploy the same service: a release pipeline and a hotfix pipeline.
- Operators retry a job after timeout while the old job is still running.
- CI control plane reports canceled yet runner processes or deploy APIs have not halted.
- One region finishes rollout slowly and receives a late outdated update command.
- A deployment controller retries an expired request.
- A rollback is triggered while a new release is rolling out.
- Two teams concurrently update manifests or desired state without compare-and-swap.
- Another automation modifies tags or configurations after the pipeline already verified them.

For example, run A produces artifact digest A from an older commit. Run B produces digest B from a newer commit and deploys successfully. If A still holds credentials and invokes the deploy API after B, production can revert to digest A even though run B reported success. This is an ordering and concurrency bug, not necessarily a build failure.

## 2. Distinguishing Request Order, Build Order, and Deployment Order

These three orders are not identical:

| Order | Meaning | Cannot be inferred |
|---|---|---|
| Request order | Order in which releases/deploys are requested or accepted | Which run will finish first |
| Build completion order | Order in which artifacts finish building/scanning | Which artifact is business-newer |
| Deployment commit order | Order in which changes are written to the target environment | Based solely on job start time |

Pipelines must establish an authoritative order per target. Typically this uses a release sequence or deployment generation issued by the control plane when a request is accepted. Never rely solely on runner timestamps because clocks drift and old jobs can resume after new jobs finish.

Nor does a commit SHA establish release order by itself. A newer commit in Git history might not be an authorized release; hotfixes or rollbacks can deliberately select older commits. Therefore, decouple release order from commit order.

## 3. Defining Target and Serialization Scope

The serialization lock must represent the exact resources that two changes could contend over. Depending on the system, a target can be:

- Service + environment.
- Application + cluster + namespace.
- Infrastructure workspace/account/region.
- Database/schema.
- Package channel or release alias.
- A group of resources that must update atomically.

If locks are too broad, independent services block each other and hurt throughput. If locks are too narrow, two pipelines can still collide on shared resources. For instance, deployments of two distinct services might modify the same shared ingress or database schema; locking solely by service is insufficient.

Document scope explicitly in deployment policies. A deployment request must contain a stable target ID, environment, resource group, and operation type. Never construct lock keys from arbitrary display names in inputs; resolve to allowlisted resource IDs.

## 4. Choosing a Policy When Multiple Releases Wait

No single ordering policy fits all systems. Explicitly select one of the following models or combine per service:

| Policy | How it works | When suitable | Risks to manage |
|---|---|---|---|
| FIFO | Process in the order requests were accepted | Migrations or changes requiring sequential application | Old releases may deploy even when superseded |
| Latest-wins | Only the newest valid request continues | Stateless services, frequent releases | Must cancel/mark stale earlier requests |
| Explicit promotion | Only the release chosen by approvers deploys | Production with strict approvals | Approvals must bind to digest and generation |
| Priority queue | Incidents/hotfixes jump ahead | Operations with varying urgency levels | Control priority assignment rights and prevent starvation |
| Serialized stages | Only one active operation per target | Databases, infrastructure, or complex rollouts | Needs lease recovery and hung-job handling |

Never leave policy to implicit behavior. For example, a FIFO queue could still deploy an old artifact after a newer release was approved. If choosing FIFO, support canceling or superseding queued old requests before side effects begin. If choosing latest-wins, define "newest" by release generation or approval sequence—not runner timestamps.

## 5. Issuing Monotonically Increasing Generations or Sequences

When a valid request is accepted for a target, the control plane can issue an increasing generation:

- Generation 41: release A.
- Generation 42: release B.
- Generation 43: hotfix C.

Every deployment step must carry the generation alongside artifact digest and request ID. Resource controllers accept changes only with a generation greater than the current generation, or the exact generation being resumed for a registered operation.

Generations should be issued by storage/control planes offering atomic increments or reliable sequences. Never let runners pick numbers or increment local variables. Store relationships between generation, release, digest, target, and approval for auditing.

Generation tracks the order of deployment intent. It does not mean product version numbers must increase identically. A rollback may reintroduce an older artifact yet still receive a higher generation because it is a newer decision.

## 6. Rejecting Stale Runs with Stale-Run Checks

Before starting side effects, deployment workers must verify the request remains authorized for execution:

1. Read current generation or generation assigned to the request.
2. Read the target's desired release/digest.
3. Verify the request has not been canceled, superseded, expired, or revoked.
4. Verify approval remains valid and bound to the exact digest/target.
5. Check that the request's generation remains allowed per policy.
6. Only then execute update operations.

Never check only once at job startup. Jobs can wait on approvals, pull artifacts, run migrations, or wait for capacity over long intervals. Re-check right before side effects and at critical commit points.

Stale-run checks must be enforced at the authoritative deployment controller or resource API. A shell script checking generation and then calling an API still has a race: a new request could be accepted between the two steps. Use conditional updates/compare-and-swap to check and write atomically.

## 7. Compare-and-Swap and Optimistic Concurrency

Compare-and-swap (CAS) allows updates only when current state still matches what the worker read. Example:

~~~text
read target:
  current_generation = 42
  current_digest = sha256:OLD

request:
  expected_generation = 42
  new_generation = 43
  new_digest = sha256:NEW

atomic update:
  set generation = 43, digest = sha256:NEW
  only if current_generation == 42

if update count == 0:
  reject as conflict and reconcile
~~~

If another request already updated generation to 44, request 43's CAS fails and does not overwrite the newer state. Workers must re-read desired/actual state and determine whether the request is stale or needs rebasing per policy. Never retry CAS infinitely with stale data.

For APIs supporting `ETag`/`resourceVersion`, use corresponding `If-Match` or resource version preconditions. For databases, use transactions and version-conditioned updates. CAS protects only state checked by the target system itself; if deploy tools bypass generation and call another API directly, the boundary breaks.

## 8. Locks, Leases, and Fencing Tokens

Another option is allowing only one active operation per target. Locks must be centrally managed with owners, expirations, and recovery mechanisms:

- Acquire lock by target ID.
- Record request ID, worker identity, and lease expiry.
- Send heartbeats while the operation remains active.
- Renew leases conditionally on owner/token.
- Release locks upon completion or cancellation.
- If a lease expires, a new worker can take over after inspecting target state.

Locks alone are insufficient. An old worker can pause, lose connectivity, let its lease expire, and resume executing after a new worker acquired the lock. Use monotonically increasing fencing tokens: each new lease issues a higher token; resource APIs reject commands carrying older tokens.

Example:

- Worker A receives fencing token 120.
- Lease A expires; worker B receives fencing token 121.
- B updates target with token 121.
- A wakes up and sends a command with token 120; target rejects it.

If the target system lacks fencing support, use a single deployment controller as the sole writer or enforce CAS at an authoritative layer. Never rely on lock files inside runners or pipeline variables because they do not coordinate reliably across hosts.

## 9. Queues and Deployment Controllers as Single Writers

With multiple producers, a safe pattern is having pipelines submit requests to a single deployment controller holding ordering authority. The controller:

- Authenticates producers, requests, and artifact evidence.
- Identifies target and policy.
- Assigns generation or queue position.
- Deduplicates by request/idempotency key.
- Selects the next request per policy.
- Verifies approvals and freshness before execution.
- Invokes deploy adapters using scoped identities.
- Reconciles actual state and records outcomes.

Producers should not possess direct credentials to write production if all changes must flow through the controller. If multiple pipelines retain direct resource API permissions, queues cannot enforce global serialization.

Controllers require availability and recovery plans. If the controller goes down, requests should wait or transition to a controlled break-glass procedure; never let teams bypass it routinely with private credentials.

## 10. Do Not Confuse CI Concurrency Limits with Resource Locks

Some CI platforms offer concurrency groups or resource groups allowing only one job in a group to run at a time. While helpful, understand their limits:

- Group keys may apply only within a single repository/project.
- Canceling an old job does not prove old processes or side effects halted.
- Jobs can continue running on external systems after runners disconnect.
- Other pipelines or operators may call deployment APIs outside the group.
- Queue semantics might retain old jobs and run them after newer jobs if misconfigured.
- Concurrency groups do not verify digests, approvals, or generations.

Use concurrency groups to reduce contention within the same pipeline, paired with CAS/fencing or a controller at the target resource to enforce ordering. Never treat group names as security boundaries.

## 11. Re-Checking After Approval Wait Times

A release may wait hours for approvers. Meanwhile:

- Newer releases are created.
- Digests are quarantined or revoked.
- Approvals are revoked/expired.
- Policies change.
- Environments enter incident or freeze windows.
- Targets are updated by hotfixes.

After approval is granted, re-verify request generation, digest, policy version, target state, and incident status right before deploy. If the request is stale, never reuse old approvals for new requests. Require approvers to inspect the new release/digest per process.

Approvals should bind to release ID, digest, environment, and operation—not merely mutable branches or version strings.

## 12. Artifacts Must Stay Immutable While Queued

Serialization provides no benefit if artifacts mutate after verification. Requests must retain:

- Final artifact digest.
- Provenance subject digest and signer identity.
- Source commit and workflow revision.
- SBOM/scan evidence bound to the digest.
- Approval ID and policy version.
- Release generation and target.

When workers start, fetch artifacts by digest and re-verify. If registry tags shifted to new digests, never follow new tags automatically. If artifacts were quarantined or signatures revoked, halt requests even if the generation remains the newest.

If promotion copies artifacts to another registry, compare source/destination digests. If repackaging alters digests, produce appropriate new evidence and approvals for the new artifact.

## 13. Rollback Is a New Request with a New Generation

Rollback is often misunderstood as "re-running the previous release's deploy." That approach can race with newer releases:

1. Release 50 is running.
2. Incident operator requests rollback to release 47's artifact.
3. Pipeline for release 51 was created and is queued.
4. Rollback finishes.
5. Release 50 or 51 continues and unintentionally overwrites the rollback.

Safe model:

- Create a rollback request carrying ID, actor, incident/change reference, and justification.
- Verify the target artifact remains allowed: digest, provenance, signature, vulnerability policy, and compatibility.
- Issue a new generation for the rollback; never reuse the old release's generation.
- Place the rollback into the same queue/ordering policy as regular deployments.
- Define whether queued release requests are canceled, paused, or resumed after rollback.
- Bind approval to the rollback digest and target.
- After completion, verify actual digest and record the new desired state.

Rolling back to an older artifact is still a newer intent in control order. Modeling it otherwise risks the system rejecting rollback as stale or letting an old run overwrite the rollback decision.

## 14. Handling Hotfixes and Emergency Priorities

Hotfixes may need to leapfrog queued releases. Explicit priority rules are required:

- Who can mark a request urgent?
- Which incident/change IDs are required?
- At which checkpoints can running requests safely stop?
- How are non-cancelable migrations or side effects handled?
- Which older requests are superseded and which require rebasing?
- Who approves the artifact/digest and target?
- After a hotfix, does the release queue resume or require re-evaluation?

Do not merely assign a higher priority in CI and hope runners halt old jobs. Controllers must update desired generation and fencing so old workers cannot write after the hotfix. Hotfixes must still pass appropriate provenance, security gates, and credential policies; emergency processes require post-incident audits.

## 15. Multi-Step Rollouts and Multi-Region Deployments

A release can roll out via canary, staging, production, or multiple regions. Decide whether generations apply globally across the rollout or individually per target.

- If each region is an independent target, maintain per-region generations/locks and track states individually.
- If rollouts require global consistency, use a coordinating controller opening phases only after prior conditions succeed.
- Never let a slow region apply an old request after other regions adopted a new generation.
- When halting rollouts, mark the generation paused/superseded so remaining workers do not proceed.
- On partial rollbacks, record exactly which regions hold which digests and what the next desired state is.
- Verify actual digests on every instance, not just the aggregate pipeline status.

For eventually consistent systems, controllers need reconciliation loops and convergence deadlines. A single successful API return does not prove all replicas updated.

## 16. Database Migrations and Infrastructure Need Dedicated Ordering

Database migrations, Terraform applies, or IAM/network changes can be unsafe when run concurrently:

- Two migrations can edit the same schema or lock tables.
- A plan built from old state could apply after a newer plan.
- Two Terraform pipelines could update the same backend state concurrently.
- IAM changes could strip permissions from an in-flight pipeline.
- An older migration could break compatibility with the new application.

Use backend state locks, transactions, or database/schema-scoped migration locks. Bind plans/migrations to source revision, state version, target, and approval. Before applying, verify state version/drift and reject stale plans. For multi-step changes, use expand-and-contract and checkpoints; never assume rolling back applications reverts data migrations.

Terraform locks protect backend state operations, yet do not replace application release ordering or approvals. Similarly, database migration locks do not serialize workload deployments if controlled by separate pipelines.

## 17. Stale Deployment Prevention Policy Example

The pseudocode below illustrates controller decision logic. Map field names and APIs to real systems.

~~~text
accept_deployment(request):
  verify_producer_and_artifact(request)
  verify_approval_and_security_evidence(request)
  target = resolve_approved_target(request.target)
  generation = allocate_next_generation_atomically(target)
  persist_request(request.id, target, generation, request.digest)
  enqueue(target, request.id, generation)

execute_next(target):
  item = claim_next_queue_item_atomically(target)
  acquire_lease_and_fencing_token(target)
  current = read_target_state(target)

  if item.cancelled or item.superseded:
      mark_not_deployed(item)
      return

  if item.generation < current.desired_generation:
      mark_stale(item)
      return

  revalidate_digest_approval_policy(item)
  conditional_apply(
      target,
      expected_generation=current.generation,
      new_generation=item.generation,
      digest=item.digest,
      fencing_token=item.fencing_token
  )
  verify_actual_digest(target, item.digest)
  record_result(item, target)
~~~

Controllers must ensure generation allocation, queue claiming, and state updates are atomic. If conditional apply fails, re-read state and classify conflict/stale; never loop endlessly retrying outdated commands.

## 18. CI Concurrency Example and Its Limits

YAML example illustrating per-service/environment concurrency groups to reduce parallel runs within the same repository:

~~~yaml
concurrency:
  group: deploy-service-api-production
  cancel-in-progress: false

jobs:
  deploy:
    environment: production
    steps:
      - name: Verify release generation and digest
        run: /opt/trusted-deploy/bin/verify-release
      - name: Apply only if generation is current
        run: /opt/trusted-deploy/bin/deploy-with-fencing
~~~

This is strictly a structural example. Queue/cancel semantics depend on the CI provider. Groups must be normalized by target and never accept arbitrary values. Deploy scripts must still verify generation/fencing at the target system. If other pipelines or operators can call APIs directly, repository concurrency groups cannot stop them.

## 19. When Jobs Are Canceled or Time Out

Workflow cancellation is a control signal, not proof that side effects ceased. On cancellation:

1. Mark the request ineligible to begin new side effects.
2. Revoke or block credentials/sessions where appropriate.
3. Check whether deployment operations already sent to the target completed.
4. Reconcile desired/actual digest and resource versions.
5. If partially applied, resume reconciliation or create compensating actions per policy.
6. Release locks only after old workers lose write privileges; use fencing tokens to block late commands.
7. Record final state: `cancelled-before-apply`, `cancelled-after-apply`, `partial`, or `unknown`.

Never mark cancellation successful solely because the CI UI shows `cancelled`. A deploy API call can continue running after the runner exits.

## 20. Observing and Auditing Deployment Ordering

Every deployment event should record:

- Target ID and environment.
- Request/release ID, operation type, and priority.
- Generation/sequence and queue position.
- Source commit, workflow revision, run/attempt.
- Artifact digest, provenance, signer, and security gate decision.
- Approval/change/incident ID and timestamp.
- Lock/lease owner and fencing token reference.
- Expected previous generation/digest.
- Actual generation/digest after operation.
- Conflict, stale rejection, retry, cancel, or supersede reason.
- Deployment controller/worker identity and resource operation ID.
- Rollout/rollback status across regions or instances.

Use correlation IDs to link logs across CI, controllers, registries, and runtimes while keeping request IDs and run IDs distinct. Audit stores should be independent of runners and free of raw credentials. Alert when actual generations regress, digests mismatch desired state, or stale requests attempt target writes.

## 21. Testing Race Conditions and Stale Runs

Test in sandbox environments with two or more competing releases:

- Run A starts earlier yet finishes building after run B.
- A waits for approval while B gets approved and deploys.
- A times out after sending API request but before recording outcome.
- A is canceled while the old worker keeps running.
- Lease A expires, B receives a new fencing token, then A wakes up.
- Rollback is requested while a new release is rolling out.
- Hotfix carries higher priority than queued releases.
- Two pipelines update a shared resource simultaneously.
- Terraform plan or migration built from old state attempts apply after new changes.
- Slow region receives an old request after a newer generation has already applied.

Expected outcomes:

- Stale requests are rejected at the authoritative layer.
- Old workers cannot write with old fencing tokens.
- CAS conflicts preserve newer changes without overwriting.
- Rollbacks/hotfixes carry distinct generations and approvals.
- Desired and actual states can be reconciled after timeouts/cancellations.
- Every conflict, stale rejection, and partial operation has an audit record.

## 22. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Letting every run deploy immediately after build | Older runs can finish later and overwrite | Queue/ordering policy and stale-run checks |
| Using runner timestamps for ordering | Clock drift and long jobs break ordering | Control-plane-issued generations |
| Relying solely on CI concurrency groups | Other pipelines can still write targets | Enforce CAS/fencing at controller/resource |
| Canceling old jobs without revoking privileges | Old workers/APIs can finish side effects | Short-lived credentials, fencing, and reconciliation |
| Locks without leases | Dead workers lock targets forever | Leases, heartbeats, and recovery |
| Locks without fencing | Old workers write after new locks issue | Fencing tokens checked by targets |
| Retrying deploy commands without reconciliation | Creates duplicate operations or overwrites | Idempotency keys and reading actual state |
| Running rollbacks outside queues | Newer releases can overwrite rollbacks | Rollbacks are new requests with generations |
| Approvals bound only to branch/version | Artifacts or targets can change | Approvals bound to digest, target, and generation |
| Applying stale plans/migrations | State/schema overwritten or corrupted | Locks and state version/drift verification |

## 23. Checklist for Serializing Deployments

- [ ] Identify targets and resource scopes requiring serialization.
- [ ] Select FIFO, latest-wins, explicit promotion, or priority queue policies.
- [ ] Issue monotonically increasing generations/sequences atomically from the control plane.
- [ ] Requests contain release ID, target, digest, approval, and generation.
- [ ] Consumers deduplicate requests and persist durable state.
- [ ] Implement queues/controllers or single-writer mechanisms per target.
- [ ] Locks feature leases/heartbeats and fencing tokens checked by target systems.
- [ ] CAS/conditional updates protect current state from stale requests.
- [ ] Revalidate generation, digest, approval, and policy immediately before side effects.
- [ ] Reconcile cancellations/timeouts against actual operations; do not assume processes stopped.
- [ ] Rollbacks/hotfixes are new requests with distinct ordering and approvals.
- [ ] Artifacts and provenance bind via immutable digests.
- [ ] Migrations/IaC have locks/state versions and plans for handling stale plans.
- [ ] Multi-region rollouts track generations and actual digests per target.
- [ ] Audits log expected/actual generation, digest, actor, request, and conflicts.
- [ ] Late-finishing old runs, awakening old workers, and competing rollbacks have been tested.

## Conclusion

Deployment serialization must be enforced at the target level, where an old worker can be prevented from writing after a newer change. Select explicit ordering policies, issue increasing generations, use queues/controllers or single writers, and combine CAS with fencing tokens. Re-verify requests, digests, approvals, and policies immediately before side effects; reconcile actual state after timeouts or cancellations. Rollbacks and hotfixes must be modeled as new requests with dedicated generations so they are not confused with old releases. When CI concurrency, deployment controllers, and resource APIs enforce ordering rules together, late-finishing runs cannot silently overwrite newer releases.
