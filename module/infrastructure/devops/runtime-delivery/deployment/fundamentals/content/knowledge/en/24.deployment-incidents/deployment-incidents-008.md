# Conflicts Between Concurrent Deployments or Between Automation and Manual Edits

In a deployment environment, multiple actors may mutate the same service concurrently: two pipelines running close together, an operator patching directly on the cluster, a GitOps controller reconciling state, an emergency script updating config, or an infrastructure job applying state. Each actor may behave validly in isolation, yet when acting on the same resource simultaneously, they overwrite each other or produce an unintended state.

For example, pipeline A prepares to deploy image `4.2.0`. While A waits on rollout, pipeline B deploys image `4.2.1`. A then proceeds to run a scale command or apply an older manifest, inadvertently reverting the image back to `4.2.0`. Another scenario: GitOps declares 6 replicas, an on-call operator manually scales down to 2 to relieve load; the controller detects drift and scales right back to 6. If the operator is unaware reconciliation remains active, the mitigation lasts only seconds.

These are incidents of **state ownership, concurrency, and change ordering**. Resolving them properly requires identifying which actor owns the resource, which change is latest and approved, which mutations actually took effect, and how to converge the system back to a consistent state without losing data or evidence.

## 1. Identifying types of deployment conflicts

Conflicts can surface across multiple layers:

- **Pipeline vs. pipeline:** two releases concurrently deploy one service, run migrations, or mutate the same resource.
- **Automation vs. manual edits:** operators directly edit resources while GitOps, Terraform, or pipelines keep managing them.
- **Controller vs. controller:** two automation controllers or configs manage the same resource/field.
- **New release vs. old release:** an older pipeline continues executing after a newer release superseded it.
- **Application vs. migration jobs:** app startups or multiple jobs mutate schemas/data simultaneously.
- **Configuration vs. runtime:** secrets, flags, routing, or replicas change mid-rollout.
- **Environment vs. environment:** targeting the wrong context, cluster, namespace, account, or workspace writes a release to the wrong destination.

Common symptoms:

- Newly updated image or config reverts back to an older value.
- Replica count oscillates without matching scaling decisions.
- Pipeline A reports success while the actual resource holds pipeline B's revision.
- GitOps repeatedly flags drift or loops syncs.
- Terraform plan proposes changes to resources someone else just updated.
- Two migration runners execute simultaneously or the migration ledger enters an unexpected state.
- A manual hotfix vanishes on the next reconcile cycle.
- `ResourceVersion`, `ETag`, or state locks report conflicts.
- Release records diverge from live platform state.

Not every sequential mutation is a conflict. A newer pipeline may intentionally supersede an older one; an autoscaler may adjust replicas per policy; controllers routinely update metadata. Correlate actor, intent, revision, and timestamp before concluding conflict.

## 2. Why do two actors mutate the same resource?

Conflicts commonly arise when multiple actors read the same initial state and write diverging updates.

Suppose a resource currently runs image A. Pipeline 1 reads that state and prepares to write image B. Pipeline 2 also reads image A and prepares to write image C. Without concurrency controls, the last write wins even if constructed from a stale snapshot.

~~~text
Time 1: Pipeline A reads image A
Time 2: Pipeline B reads image A
Time 3: Pipeline B writes image C
Time 4: Pipeline A writes image B from stale manifest

Final state: image B
Pipeline B's newer intent was overwritten
~~~

This is a lost update. It occurs across databases, API resources, config files, state stores, and deployment manifests.

A variant is the check-then-act race:

~~~text
if no deployment is running:
    start deployment
~~~

Two pipelines can both check and observe no active deployment before either creates an operation. Atomic acquire or compare-and-set operations are required instead of relying on separate reads.

Deeper causes include:
- Missing locks scoped by service/environment/resource.
- Pipelines failing to verify release revisions before writing.
- `apply` commands using stale manifests without optimistic concurrency guards.
- Actors unaware another controller manages the resource.
- Manual edits never committed back to the source of truth.
- Post-timeout retries launching a second operation while the first still runs.
- Cleanup or rollback steps running later than a newer release.

## 3. Distinguishing desired state, observed state, and actor

To investigate, separate three questions:

- **Desired state:** what state was the system instructed to reach?
- **Observed state:** what state does the resource actually hold?
- **Actor/owner:** which user or controller performed the latest mutation?

Desired state may live in Git, Terraform configs, release manifests, API requests, or policies. Observed state comes from clusters, cloud APIs, databases, or runtimes. Actors include humans, pipeline identities, GitOps controllers, autoscalers, or service accounts.

An investigation table should capture:

| Element | What to record |
|---|---|
| Resource | Kind, name, namespace/project/account |
| Desired revision | Commit SHA, config revision, or release ID |
| Observed revision | Generation, `resourceVersion`, image digest, or provider state |
| Actor | User, service account, pipeline run, or controller |
| Timestamp | Submit, accept, and apply times |
| Operation | Operation ID, job ID, or deployment revision |
| Field ownership | Which actor owns which fields if supported by the platform |
| Result | Succeeded, superseded, conflict, partial, or unknown |

Never inspect only who edited the resource last. The last edit might be a controller reconciling an earlier change. Build a timeline from audit logs and operation records to trace the causal chain.

## 4. Establishing source of truth and ownership

Every resource should have a clearly defined authoritative source of management. For example:

- Application manifests managed by one GitOps repository.
- Cloud infrastructure managed by one Terraform workspace.
- Image versions updated by the release pipeline.
- Replica counts controlled by the autoscaler.
- Secrets managed by the secret manager.
- Schemas managed by a dedicated migration runner.

Different fields may belong to different owners. For example, GitOps manages the Deployment template while the Horizontal Pod Autoscaler manages replica counts. If GitOps keeps enforcing replica counts too, two controllers fight over the same field.

Explicitly document:
- Which primary owner governs each resource.
- Which fields are delegated to other controllers.
- Who is authorized for emergency overrides.
- Maximum duration for manual overrides.
- How to transfer ownership or reconcile edits back into the source of truth.
- How to detect multiple automations managing one resource.

Never let a pipeline and an operator mutate the same field without coordination rules. When multiple sources touch one field, assign strict field ownership or build explicit coordination.

## 5. Two pipelines deploying the same service concurrently

A service may receive releases close together. For instance, a new commit merges while the prior commit's pipeline is still rolling out. If the older pipeline runs subsequent steps, it can overwrite the newer candidate.

Define concurrency policies per scope:

- **Serialize:** only one deployment per service/environment runs at once; later pipelines queue.
- **Cancel older:** newer releases cancel or supersede older pipelines when safe to stop.
- **Reject stale:** older pipelines are barred from writing once their release sequence or source revision is obsolete.
- **Allow independent:** run concurrently only when resources and dependencies are completely disjoint.

Scope locks to the actual contested resources. Two independent services can deploy in parallel, whereas two pipelines targeting `orders-api` in production must serialize or enforce compare-and-set.

Avoid one repository-wide concurrency group if unrelated services need independent releases. Conversely, locking only by pipeline name fails to prevent two different workflows from mutating one resource. Lock by service, environment, database/schema, or resource scope.

## 6. Release sequence, revisions, and stale deployments

Each release needs a stable identifier to determine which change is newer. Options include:

- Pipeline run ID.
- Release ID.
- Commit SHA.
- Artifact digest.
- Monotonic deployment sequence.
- Platform-assigned resource generation or revision.

When a pipeline starts, it records its candidate revision. Before every significant mutation, it checks whether the candidate remains eligible to apply. If a newer release has already been accepted, the older pipeline must halt or transition to `Superseded`.

Never rely solely on runner wall-clock timestamps. Clock skew or early-starting jobs finishing late can scramble ordering. Prefer monotonic sequences or revisions from an authoritative source.

Example logic:

~~~text
candidate = release sequence 108
current desired sequence = 109

if candidate < current desired sequence:
    mark candidate as SUPERSEDED
    stop before mutating target
else:
    apply candidate using concurrency guard
~~~

Checking for stale revisions at pipeline start is insufficient if another release merges mid-run. Re-check right before apply or rely on locks/conditional updates so check-and-write cannot race.

## 7. Serializing deployments with locks or concurrency groups

A deployment lock ensures only one operation within a defined scope can mutate a resource at a time.

Locks may live in:
- CI/CD concurrency groups or environment locks.
- Deployment orchestrators.
- Database advisory locks for migrations.
- Distributed lock services.
- Cloud provider resource locks.
- A shared release coordinator.

A sound lock requires:
- Stable scope uniform across all pipelines.
- Unique owner ID per execution.
- Atomic acquisition.
- Wait timeout and busy-lock policy.
- Lease/heartbeat when time-bounded.
- Fencing tokens or stale-owner rejection where needed.
- Release in cleanup paths and handling for lost runners.

Capping concurrent jobs inside one pipeline does not block external workflows or manual edits. Every actor capable of mutating the resource must honor the same locking protocol, or the target itself must enforce optimistic concurrency.

Never delete lock records simply because a pipeline timed out. Before forcing release, verify the prior owner stopped and no remote operation remains active.

## 8. Optimistic concurrency and compare-and-set

Not every system needs exclusive locks throughout deployments. Some APIs provide optimistic concurrency: clients read the resource and its version, then write only if the version has not changed.

For instance, resources expose `resourceVersion` or APIs expose `ETag`. Clients submit conditional updates with the read version. If another actor mutated the resource in the interim, the server rejects the write with a conflict or precondition failure.

Pattern:

~~~text
read resource -> version 17
prepare desired update
write only if version is still 17

if version changed:
    reject update
    read latest state
    reconcile intent
~~~

This mechanism blocks lost updates, though it does not automatically merge conflicting semantics. On conflict, never blindly retry the exact stale payload. Read fresh state, identify changed fields, and merge valid intent.

With HTTP, `ETag`/`If-Match` protects updates when supported. With Kubernetes, stale `resourceVersion` updates get rejected; clients must re-read and resolve conflicts per controller/API semantics. Never bypass conflicts by force-writing without understanding impact.

## 9. Field ownership conflicts in Kubernetes and GitOps

In Kubernetes, multiple controllers can patch the same object. Server-Side Apply tracks field managers to record which manager owns which applied fields. When two managers claim the same field, the API server reports a field conflict rather than silently overwriting.

This signals ownership needs resolution. Examples:
- GitOps controller manages `spec.replicas`.
- Horizontal Pod Autoscaler also adjusts `replicas`.
- An operator runs a manual scale.
- Another pipeline applies a manifest carrying stale `replicas`.

When HPA governs `replicas`, configure GitOps manifests not to contest that field using tool-appropriate policies. During emergency overrides, understand what the next reconcile will do and how to persist intended state.

Do not use `force` apply by default to clear conflicts. Force transfers field ownership and clobbers legitimate edits by other managers. Use it only once the intended owner is confirmed and changes are reviewed.

## 10. GitOps reconciliation and emergency manual edits

In GitOps, controllers continuously align clusters with repositories. Manual cluster edits get overwritten on the next sync. Conversely, suspending reconciliation and forgetting to re-enable it leaves clusters drifted indefinitely from the source of truth.

An emergency change workflow should follow these steps:

1. Identify the exact resource and fields requiring changes.
2. Inspect GitOps application, sync status, and managing controller.
3. Apply scoped suspend/override if authorized by the runbook.
4. Record actor, reason, timestamp, and before/after values.
5. Apply the tightly scoped emergency change.
6. Verify runtime effect and monitor.
7. Open a matching commit in the repository or revert the override once no longer needed.
8. Re-enable reconciliation.
9. Confirm desired and observed state converge without unintended drift.

When feasible, make changes through Git so the controller applies them. During urgent incidents needing immediate blast-radius reduction, direct mutations may be used under approved permissions and runbooks—provided a clear path brings state back to the source of truth.

Avoid suspending the entire controller if tools allow scoping down to the single affected resource. Do not re-enable auto-sync before recovery commits are reviewed and verified if doing so could re-deploy the faulty state.

## 11. Terraform and state conflicts

With Terraform, concurrent users or pipelines on one state can plan from stale snapshots or write conflicting state. Backends with state locking ensure only one operation locks state at a time.

Principles:
- Use a remote backend with locking for shared state.
- Never maintain separate local states for the same environment as independent sources.
- Wait or abort when state is locked; verify the owner before clearing stale locks.
- Never run `force-unlock` while the prior operation remains active.
- Run `plan` against fresh state immediately before `apply`.
- Review the plan and target workspace/account prior to execution.
- Never hand-edit state files outside tightly controlled recovery procedures.

State locks block certain concurrent applies, yet do not prevent drift between Terraform and manual cloud console edits. When operators modify cloud resources directly, subsequent plans detect drift. Decide whether to codify the change in config, revert it at the provider, or import/refresh per process.

Never run `apply` from a stale saved plan after state has moved. The plan no longer reflects reality and can propose destructive changes.

## 12. Conflicts between automation and manual operations

Manual edits often happen during incidents because speed matters. They are legitimate when treated as production changes with clear ownership and audit trails.

Examples:
- Scaling replicas to relieve load.
- Toggling feature flags.
- Switching routes or backend pools.
- Adjusting timeouts or connection pools.
- Pausing workers or queue consumers.
- Revoking credentials.
- Patching ConfigMaps or secret references.

Risk emerges when automation enforces old values or manual edits never return to the source of truth. Two opposite failures occur: automation overwrites the hotfix, or the hotfix lingers and a later pipeline overwrites a newly reviewed configuration.

A minimal emergency change record should capture:
- Incident ID and resource scope.
- Operator and accountable owner.
- Before/after values.
- Reason and timestamp.
- Which automation/controller could overwrite it.
- Expiry window or sunset condition.
- Commit or change request syncing the source of truth.
- Verification results and closure method.

Avoid shared admin accounts for manual edits when personal or audited break-glass identities are available. Post-incident, revoke temporary privileges and audit remaining manual state.

## 13. Conflicts between autoscalers and deployment pipelines

Runtime controllers such as HPA, cluster autoscalers, or policy controllers manage specific fields. Pipelines may apply desired manifests while another controller dynamically tunes those fields from metrics.

For example, a pipeline deploys a manifest declaring `replicas = 4` while HPA scaled from 4 to 12 on CPU. If the pipeline repeatedly re-applies `replicas = 4`, autoscaling breaks or capacity oscillates.

Separate clearly:
- Fields owned by the release pipeline.
- Fields owned by the autoscaler.
- Fields owned by policy controllers.
- Fields initialized once and thereafter governed by runtime controllers.

Monitor events and audits to distinguish healthy autoscaling from a pipeline overriding policies. Do not flag every difference from static manifests as unwanted drift; some mutations represent intended controller behavior.

## 14. Conflicts in migrations, jobs, and asynchronous tasks

Two pipelines may launch migrations simultaneously, or an older pipeline may persist after caller timeout. Without locks and operation tracking, tasks execute concurrently or submit duplicates.

Protect:
- Migrations scoped by database/schema.
- Backfills by partition or checkpoint.
- Scheduled jobs vulnerable to overlap.
- Queue consumers and replays.
- Cloud operations creating/deleting resources.
- Tasks with external side effects outside the database.

Every operation should carry an ID, owner, release ID, and durable state. Before retrying after timeout, query the first operation's status. Use idempotency keys wherever APIs support them.

Separate migration runners from individual replica startups and enforce atomic locks. For backfills, shard partitions and claim work atomically for parallel execution. For partially run jobs, inspect checkpoints and side effects before restarting.

## 15. Conflict resolution: re-read, merge intent, and apply conditionally

When an update hits a conflict, follow a safe pattern:

1. Halt the current write and log conflict details.
2. Re-read the latest resource or state from the authoritative source.
3. Compare which fields changed and which actor changed them.
4. Determine whether both intents can be merged.
5. Preserve valid fields owned or updated by other actors.
6. Construct the new desired state from current state plus still-valid updates.
7. Apply via conditional update or under proper locking.
8. Re-read post-write and verify the outcome.

Never loop retries with the exact stale payload. That causes conflict storms or overwrites newer mutations.

For example, a pipeline only intends to update the image, yet its manifest specifies `replicas = 4` while HPA scaled to 9. Applying the full stale manifest clobbers `replicas`. Separate field management or use targeted patches updating only the image per API and policy rules.

When two intents cannot merge, escalate to an authorized decision-maker to establish order or target state. Never default to "last writer wins" on fields impacting data, security, or production traffic.

## 16. Recovering when two releases overwrite each other

Once overlapping releases have conflicted, first prevent actors from continuing to clobber each other:

1. Pause or serialize the involved pipelines.
2. Determine which release holds authorization as the desired state.
3. Snapshot current resource state, audit logs, and operation IDs.
4. Identify which changes already applied and which tasks remain running.
5. Cross-check against commits, release records, and approved artifact digests.
6. Select a single authoritative target revision.
7. Merge legitimate edits; discard stale or unapproved mutations.
8. Apply the target state via the source of truth or conditional updates.
9. Watch reconciliation and verify runtime health.
10. Re-open pipelines under enforced concurrency policies.

If the conflict touched schemas or data, do not merely force the image to the latest release. Inspect migrations, messages, and side effects emitted by both releases. A failed-looking pipeline may still have completed remote operations; reconcile actual state.

## 17. Example: two pipelines concurrently deploying Orders API

Suppose pipeline A triggers from commit 120 to deploy `orders-api:4.2.0`. While A awaits readiness, commit 121 merges and pipeline B deploys `orders-api:4.2.1`.

Conflict sequence:
1. A applies manifest for `4.2.0`.
2. B applies manifest for `4.2.1`.
3. B finishes rollout and passes smoke tests.
4. A reaches a post-deploy step and re-applies its stale manifest.
5. The Deployment reverts to `4.2.0` despite `4.2.1` having been accepted.

Prevention:
- Lock deployments per service and environment.
- Bind release sequence or commit SHA to operations.
- Before every write step, check whether the candidate was superseded.
- Permit only the pipeline owning the current release to promote.
- Restrict post-deploy steps to read-only checks or operations scoped to their own operation ID.

Recovery:
1. Halt writing pipelines.
2. Identify the latest approved release sequence.
3. Inspect schema and data changes between `4.2.0` and `4.2.1`.
4. Re-apply `4.2.1` via the authoritative pipeline.
5. Watch the exact revision and pass smoke tests.
6. Mark A as Superseded—do not record it as a successful release.

## 18. Example: operator scales manually while GitOps overwrites

Suppose Git declares `Orders API` at 8 replicas. During an incident, on-call spots database overload and scales the Deployment down to 3 replicas to cut connections. The GitOps controller remains active and auto-syncing; minutes later, it scales replicas right back to 8.

The issue is not merely "GitOps overwrote a manual fix." The value 8 came from an earlier release, while 3 was an intentional emergency mitigation. Clarify who owns replica counts and autoscaling policies.

Workflow:
1. Identify whether GitOps, HPA, or operators own replica counts.
2. Check controller sync status and audit actors.
3. If scaling down is an approved emergency control, update desired state or apply scoped suspend per runbook.
4. Monitor database load, request latency, and capacity.
5. Commit the temporary state or updated scaling policy to Git.
6. Post-incident, restore planned capacity and update Git.
7. Re-enable reconciliation and verify zero drift.
8. Review why GitOps and emergency actions contested the same field.

If HPA should own replicas, configure GitOps not to enforce a fixed competing count. If GitOps owns replicas, sync emergency overrides back to Git promptly.

## 19. Controlling actions when state is ambiguous

Sometimes it is unclear which operation is currently effective: runner disconnected, API timed out, controller events lag, or audit logs are delayed.

In those cases:
- Mark release status as `Unknown / Needs reconciliation`.
- Do not resubmit side-effecting operations before querying prior operations.
- Never force-apply or clear locks just to push past conflicts.
- Read state directly from the authoritative source and compare revisions.
- Inspect active operations, jobs, migrations, and background tasks.
- Keep traffic or rollout within safe bounds per incident policy.
- Capture evidence and assign an owner for follow-up verification.

Caller timeout never proves remote execution stopped. An old pipeline may still be running inside the orchestrator. Confirm prior operations finished, canceled, or remain active before launching a new pipeline.

## 20. Observability and auditing for deployment conflicts

To detect and investigate conflicts, every mutation needs identity and actor tracking. Log these fields:

- Service, environment, and resource identity.
- Release ID, pipeline run ID, and commit SHA.
- Artifact digest and config revision.
- Actor identity and automation/controller name.
- Desired revision before/after.
- `ResourceVersion`, `ETag`, generation, or state serial.
- Operation ID and status.
- Lock acquire/release, leases, and fencing tokens if used.
- Conflict responses, retry counts, and resolutions.
- Emergency override records.
- Rollout, health check, and smoke test outcomes.

Metrics to track:
- Deployment conflicts per service/environment.
- Superseded or stale pipeline counts.
- Lock wait duration and lock timeouts.
- Conditional update conflict rates.
- GitOps drift/sync loops.
- Terraform lock contention and stale locks.
- Post-conflict retry rates.
- Time elapsed from emergency override to source-of-truth sync.

Include correlation IDs in logs to stitch pipelines, controllers, and resource audits. Never emit secrets, tokens, or sensitive payloads in release metadata.

## 21. Design rules to minimize conflicts

Rules that prevent actors from contesting control:

- Give every resource/field a clear owner.
- Maintain a single source of truth per configuration layer.
- Serialize mutations on shared resources.
- Use optimistic concurrency for updates prone to staleness.
- Attach release sequences and artifact digests to every operation.
- Cancel or supersede older pipelines when newer releases enter.
- Exclude autoscaler/controller-owned fields from pipeline-applied manifests.
- Separate migration runners from application replica startups.
- Use idempotency and durable operation IDs for async tasks.
- Formalize emergency override procedures and expiration windows.
- Reconcile manual changes back into the source of truth.
- Test race conditions across pipelines, GitOps, and manual operations.

Not every change needs a global lock. Overly broad locks slow delivery and create unnecessary queues. Scope locks tightly while letting independent changes run in parallel.

## 22. Checklist for handling conflicts between deployments or manual edits

When a conflict surfaces, verify:

- [ ] Identified affected resource, environment, namespace/account, and scope.
- [ ] Listed all pipelines, controllers, and operators mutating the resource.
- [ ] Cross-checked release IDs, commit SHAs, artifact digests, and revisions.
- [ ] Read desired state and observed state from authoritative sources.
- [ ] Determined whether prior operations are running, completed, canceled, or unknown.
- [ ] Clarified field ownership across GitOps, autoscalers, Terraform, and manual edits.
- [ ] Blocked stale or superseded pipelines from further writes.
- [ ] Protected update operations with locks or optimistic concurrency.
- [ ] Resolved conflicts by re-reading and merging intent rather than blindly retrying stale payloads.
- [ ] Checked migrations, backfills, queues, and side effects if applicable.
- [ ] Recorded emergency overrides with actor, reason, expiry, and source-of-truth sync plan.
- [ ] Confirmed recovered resources match the approved desired revision.
- [ ] Verified readiness, rollout, smoke tests, and metrics post-change.
- [ ] Updated audit records and safeguards against recurrence.

Deployment conflicts are never resolved merely by re-running pipelines or forcing applies. Establish the source of truth, field owners, valid revisions, and which operations actually finished. Scoping locks accurately, checking revisions pre-write, and resolving conflicts by re-reading fresh state prevent lost updates. For emergency manual edits, record overrides, coordinate controllers, and sync recovered state back to the managing source so automations stop overwriting one another.
