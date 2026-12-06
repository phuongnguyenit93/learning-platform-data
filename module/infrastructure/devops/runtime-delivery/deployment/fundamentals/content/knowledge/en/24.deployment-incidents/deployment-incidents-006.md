# Stalled, Disconnected, or Timed-Out Change Processes

A pipeline may report a timeout while the target system is still deploying; a runner may lose connectivity after the API already accepted the command; or a rollout may sit in a `Progressing` state without advancing. These situations easily trigger harmful actions: re-running resource creation commands, mistakenly aborting a migration mid-write, or starting another deploy while the previous one remains active.

When a change hangs, disconnects, or times out, the first priority is determining the target system's actual state. Job status in CI/CD only describes what the runner observed; it does not always reflect the final outcome of a remote operation. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, resolving these incidents requires separating execution failures from observation failures, checking what impact has occurred, preventing competing mutations, and proceeding only once reliable evidence is established.

## 1. Three common scenarios

Symptoms may look identical, yet causes and remedies differ:

- **Stalled change:** the operation is still running or waiting on a dependency, lock, capacity, or controller; state fails to advance within the expected window.
- **Lost connectivity:** the runner or client cannot reach the target system. The command may never have arrived, may be processing, or may have finished while the response was lost.
- **Monitoring timeout:** the monitoring tool or wait command stopped polling because its deadline expired. The operation on the target system may still be running.

For example, a pipeline calls an API to update a Deployment and waits ten minutes for new Pods to turn Ready. The runner times out at minute ten. This only proves the runner stopped waiting; it does not prove Kubernetes canceled the rollout. The controller may still be creating Pods, Pods may still be pulling images, or readiness may still be pending.

## 2. Distinguishing pipeline state from target system state

A distributed workflow has at least two states to observe:

- **Workflow state:** job, step, attempt, and checkpoint status recorded by CI/CD.
- **Target state:** actual resource state and side effects in the cluster, database, cloud API, registry, or external service.

These two states can diverge:

| Workflow state | Target state | Interpretation |
|---|---|---|
| Failed / Timeout | No change yet | Command may never have been sent or was rejected |
| Failed / Timeout | Changing | Remote operation continues after runner stopped waiting |
| Failed / Timeout | Completed | Response or checkpoint write step was lost |
| Running | Completed | Runner missed result or is awaiting post-condition checks |
| Success | Requirements unmet | Command accepted yet workload or business flow unhealthy |

Do not treat a pipeline's `Failed` status as proof that the environment remained untouched. For critical operations, actual target state and post-conditions govern the next step.

## 3. Ambiguous outcomes

An ambiguous outcome happens when the client cannot tell for sure whether the target system executed the operation. This commonly occurs when connectivity drops right while sending a request or receiving its response.

A typical sequence:

1. Runner sends a release creation request.
2. API server receives and processes the request.
3. Resource is created successfully.
4. Connection drops before the response reaches the runner.
5. Runner logs a timeout.

If the runner blindly retries a new request without checking state, it may create duplicate releases or resources. The right remedy is reconciliation: query by operation ID, release ID, idempotency key, or resource identifier; then determine whether the operation never occurred, is running, completed, or completed partially.

If the target system lacks operation ID queries, rely on stable resource names, generation numbers, audit events, migration history, or business state. When evidence is insufficient, mark the state for investigation and avoid retries that generate new side effects.

## 4. Pinpointing the failure point in a multi-step change

A deployment may span preflight, artifact publishing, migration, workload update, traffic shift, and smoke tests. Pinpoint exactly which step was interrupted and which steps finished.

| Failure point | Question to answer |
|---|---|
| Before sending command | Did the target system receive the request? |
| During API call | Was an operation ID or resource created? |
| After API acceptance | Did the controller begin execution? |
| During rollout | How many old/new instances exist and what is their readiness? |
| During migration | Is the transaction or DDL still running, waiting on a lock, or committed? |
| After traffic shift | Which backends receive real traffic? |
| During smoke test | Did the change complete while the test failed, or did the test never run? |
| Before writing checkpoint | Were post-conditions satisfied while the workflow failed to record results? |

Do not re-run the entire workflow if only a final checkpoint step failed to save. Inspect each step's state and resume only from a verified point.

## 5. Find the root cause instead of merely raising timeouts

Too-short timeouts can cut off normal operations prematurely. Yet raising timeouts will not resolve deadlocks, capacity shortages, bad permissions, unresponsive dependencies, or broken controllers.

Common cause categories:

- **Control plane:** API server, cloud control plane, or CI provider overloaded or degraded.
- **Network:** DNS, routing, proxy, firewall, TLS, or VPN connectivity issues.
- **Capacity:** missing CPU, memory, disk, IPs, quotas, or matching nodes.
- **Dependency:** registry, database, secret manager, message broker, or supporting service unavailable.
- **Concurrency:** another migration, deployment, or IaC apply holds a lock or writes the same resource.
- **Application:** slow startup, failing readiness, crash loops, or configuration bugs.
- **Authorization:** expired tokens, revoked roles, or policies denying operations.
- **Workflow:** runner killed, checkpoint failure, overly short global deadline, or missing step retries.

Collect time-correlated evidence around the incident. Comparing state before, during, and after the job timeout separates root causes from downstream symptoms.

## 6. Initial response workflow

When alerted that a change hung or lost connectivity, operators should:

1. Record workflow run ID, attempt, step, release ID, and target.
2. Identify the affected environment, cluster, namespace, database, or resources.
3. Check whether the pipeline is still running or ended; check if retries or other runners are active.
4. Read actual target system state using read-only observation.
5. Determine whether the change started, completed, or applied partially.
6. Check for competing operations or active locks.
7. Assess user impact and restrict new changes if needed.
8. Decide whether to keep waiting, reconcile, cancel, recover, or roll forward.

If production is impacted, update the incident channel per organizational process and assign one coordinator. Log decisions and timestamps so teams do not execute conflicting commands.

## 7. Gathering state from Kubernetes

For Kubernetes rollouts, read-only status commands reveal Deployment, ReplicaSet, and Pod state:

~~~bash
kubectl get deployment order-api -n production
kubectl describe deployment order-api -n production
kubectl rollout history deployment/order-api -n production
kubectl get rs,pods -n production -l app=order-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

These commands are illustrative; verify context, cluster, and namespace before running. Inspect the image digest in the Pod template, desired/updated/available replica counts, Deployment conditions, Pod statuses, events, image pulls, and readiness.

To resume observing a rollout:

~~~bash
kubectl rollout status deployment/order-api -n production --timeout=5m
~~~

If this command times out, it stops waiting on the client side. It does not automatically cancel the Deployment or halt the cluster controller. After a timeout, re-read state and decide the next step.

## 8. Deployment ProgressDeadlineExceeded and stalled rollouts

A Kubernetes Deployment can report `ProgressDeadlineExceeded` when the rollout fails to advance within the configured progress deadline. This signals the Deployment is not making expected progress; it does not automatically roll back the version.

Possible causes include:

- Pods unschedulable due to missing capacity or constraints.
- Image fails to pull or image reference is invalid.
- Container crashes or fails to start.
- Readiness probes fail.
- Pods blocked by quotas, admission policies, or volume mounts.
- Required dependencies unavailable.

Inspect Deployment descriptions, ReplicaSets, Pod events, and container logs to pinpoint bottlenecks. Do not bump the progress deadline just to clear the alert. Adjust it only after verifying normal startup legitimately needs more time and ruling out actual failures.

## 9. When a rollout progresses yet the runner disconnects

If the runner loses connectivity while the controller continues working, keep observing the target system. Determine:

- How many new Pods have been created.
- Which Pods are Ready and which are failing.
- Whether old Pods still serve traffic.
- Which image digest and revision are declared.
- Whether another rollout or deployment job started afterward.
- Whether service error rates and latency shifted.

If the rollout advances cleanly without adverse impact, resume monitoring via a new observation session. If the rollout reaches desired state, run post-checks and update the checkpoint with verified state. If the rollout stalls or causes errors, halt expansion and follow recovery runbooks.

Do not create a second Deployment merely to "retry" while the first Deployment remains managed by the controller. Operate on the same resource and release identity to advance desired state.

## 10. Distinguishing pause, cancel, abort, and rollback

These operations are not synonymous:

- **Pause:** temporarily suspends a process or rollout if supported by the tool; already-created resources typically remain.
- **Cancel:** instructs the runner or workflow to stop; remote operations may continue running.
- **Abort:** terminates an operation via the target system's mechanism; consequences and leftover state must be understood.
- **Rollback:** returns workloads or configurations to a chosen stable state.
- **Roll-forward:** fixes via a new change to bring the system to a healthy state.

For example, canceling a CI job does not automatically cancel a Kubernetes rollout. Pausing a Deployment does not delete already-created Pods. Rolling back a Pod template does not automatically undo database migrations. Before acting, understand whether the command targets the runner, controller, resources, or data.

## 11. When to wait vs. when to stop

Waiting is reasonable when the operation continues progressing, load stays within bounds, user impact is minimal, and deadlines have headroom. Stopping or recovering should be weighed when:

- No progress occurs past thresholds.
- Readiness failures or crashes keep climbing.
- Error rate or latency breaches operational limits.
- Capacity or disk approaches critical limits.
- A migration holds locks impacting live transactions.
- Traffic has partially shifted onto a broken version.
- Two runners are concurrently mutating the same target.
- State is ambiguous with high risk of duplicate side effects.

Base decisions on signals and blast radius. Neither let a rollout hang indefinitely for lack of a stop command, nor abort immediately over a slightly slow step if the system is still converging cleanly.

## 12. Handling stalled or disconnected migrations

Migrations demand caution because DDL and DML exhibit different transaction semantics across database engines. When a runner times out, a migration may be:

- Not yet started because it is waiting on a lock.
- Actively executing inside a transaction.
- Committed, yet the runner failed to write migration history or receive the response.
- Partially complete if the process runs in batches.
- Leaving indexes or objects in an invalid state if interrupted.

Inspection steps:

1. Identify database, schema, migration version, and runner.
2. Check active sessions, transactions, lock waits, and blockers.
3. Check migration history and actual schema state.
4. Confirm whether DDL is transactional on the running engine/version.
5. Check how far data updates progressed and which checkpoints were saved.
6. Never re-run the migration before establishing the prior run's state.

If an operation is still running while holding locks, operators must weigh waiting, canceling, or letting it finish. Do not kill a session solely because it is slow; aborting can trigger lengthy rollbacks or leave states requiring manual repair.

## 13. Handling stalled IaC applies

An infrastructure apply may provision cloud resources while the runner disconnects before updating state. The state file and cloud reality then drift out of sync.

Before running apply again:

- Check whether backend state and locks still exist.
- Confirm whether the old runner is still active.
- Read resource state from the provider using stable identifiers.
- Check active operations in the cloud control plane.
- Reconcile actual resources against state and desired configuration.
- Handle state locks only after confirming no legitimate apply remains running.

Do not forcibly clear state locks arbitrarily. A lock may be protecting a live process; clearing it lets another apply write concurrently and corrupt state. If a dead runner orphaned a lock, use the backend/IaC tool's recovery procedure and record who performed it.

## 14. Checking network and TLS on lost connectivity

When runners cannot reach targets, isolate whether the error sits in DNS, TCP, TLS, proxy, routing, or authorization:

- Does DNS resolve the hostname accurately?
- Can a TCP connection establish to the endpoint?
- Is the certificate valid and matching the hostname?
- Does a proxy or firewall block the path?
- Has the token expired or does the audience mismatch?
- Does the API server return 429, 5xx, or throttling errors?
- Did the runner's network, IP, or route change mid-job?

Separate connection failures before requests hit the server from lost responses after server processing. The former likely produced no changes; the latter creates an ambiguous outcome requiring reconciliation.

Never disable TLS verification or permanently open wide firewalls to "fix timeouts." If temporary testing is needed, use safe methods and environments with strict scope and expiry.

## 15. Timeouts across layers and setting deadlines

A workflow involves multiple nested timeouts:

| Layer | What the timeout governs |
|---|---|
| DNS/connect timeout | Name resolution and connection setup duration |
| Request timeout | Time client waits for an API response |
| Operation timeout | Duration target system allows an operation to run |
| Step timeout | Maximum duration for one pipeline step |
| Job timeout | Maximum duration for the entire job |
| Rollout/progress deadline | Window controller expects workload to make progress |
| Business deadline | Maximum acceptable time for a release to serve users |

Timeouts must nest deliberately. For instance, request timeout can be shorter than operation timeout; the client stops waiting while the operation keeps running. Step timeouts must accommodate requests, polling, and post-checks. Job timeouts must cover combined steps while staying inside business deadlines.

Avoid setting every timeout to the same value or raising them across the board on errors. Pinpoint which layer expired and which layers remain active.

## 16. Controlled retries and exponential backoff

Retries suit transient errors such as network resets, HTTP 429, or 503, yet must remain bounded:

- Retry only explicitly classified transient errors.
- Use exponential backoff to widen delays between attempts.
- Add jitter so multiple runners do not retry in lockstep.
- Enforce maximum attempts and an overall deadline.
- Honor `Retry-After` headers when provided by APIs.
- Reuse the same idempotency key or operation ID for a single operational intent.
- Reconcile before resending requests with ambiguous outcomes.

Do not continuously retry config errors, permission denied, invalid manifests, or constraint violations. Those require fixing the root cause. Aggressive retries can overwhelm control planes or databases further.

## 17. Checkpoints and safe workflow resumption

Long workflows should persist checkpoints for each completed step. A checkpoint may store:

- Run ID and step ID.
- Release ID, source revision, and artifact digest.
- Target environment and resource identity.
- Operation ID or migration version.
- Pre-step and post-step state.
- Timestamp, attempt, and post-check evidence.
- Status indicating resumable or requiring operator action.

When resuming, pipelines must read the checkpoint and verify post-conditions at the target system. If the operation completed yet the checkpoint wasn't saved, update the checkpoint once evidence is verified. If the checkpoint claims completed yet resources drifted, reconcile against release intent.

Never store tokens, passwords, or sensitive payloads in checkpoints. Checkpoints coordinate execution; they do not replace audit logs or actual target state.

## 18. Preventing concurrent runs from mutating the same target

When a runner times out, job retries or operators may launch a new attempt while the old attempt still executes remotely. This creates classic race conditions.

Controls include:

- Concurrency groups scoped by environment and resource boundary.
- Distributed locks or time-bounded leases.
- Fencing tokens to reject writes from stale runners that lost ownership.
- Optimistic concurrency via generation, `resourceVersion`, or ETag.
- Stable idempotency keys and operation IDs.
- Enforcing a single migration runner per database/schema.

Pipeline-level locks alone fall short if manual actions or external tools skip those locks. Critical resources need guards on the target system or state controller to reject stale-version writes.

## 19. When to roll back or roll forward

After establishing true target state, choose an approach by cause and compatibility:

| Scenario | Potentially appropriate handling |
|---|---|
| Runner timed out yet rollout advances cleanly | Keep observing and run post-checks |
| Request never reached target system | Bounded retry |
| Operation completed yet checkpoint missing | Reconcile and record outcome |
| Rollout stalled due to bad image/config | Stop expanding, fix config, or roll back |
| Migration waiting on lock | Identify blocker and follow database runbook |
| IaC apply has active remote operation | Monitor operation and protect state lock |
| New version broken, old version compatible with data | Roll back artifact or traffic |
| Schema changed incompatibly with old version | Forward fix or controlled data recovery |
| External dependency failing | Fallback, shed load, or restore dependency |

Never choose rollback solely because a pipeline reported Failed. Determine how far the release progressed, whether data mutated, and whether the older version can operate safely on current state.

## 20. Example: runner disconnects after updating a Deployment

A pipeline submits an `order-api` manifest with a new image digest to Kubernetes. The API server accepts the update, yet the runner loses connectivity before receiving the response and the job ends with a timeout.

The responder:

1. Records run ID, release ID, cluster, and namespace.
2. Verifies no competing attempt is deploying to the same target.
3. Reads the Deployment and Pod template to check the active digest.
4. Reads ReplicaSet, Pod statuses, events, and rollout conditions.
5. If the digest updated and Pods are progressing, resumes observation with a fresh status command.
6. Once rollout finishes, runs smoke tests and checks metrics; then writes the checkpoint from verified state.
7. If new Pods stay NotReady or error rates climb, halts expansion and executes rollback/roll-forward runbooks.
8. If the digest never changed and no operation is running, determines whether the prior request ever hit the API server before retrying the same release intent.

The responder neither creates a duplicate Deployment nor deletes Pods merely to re-run the pipeline. The target system remains the source of truth for the next decision.

## 21. Example: migration times out waiting on a lock

A migration needs to add an index to the `orders` table. The pipeline waits ten minutes and times out. Before retrying, the operator checks sessions and finds the DDL blocked on a metadata/table lock held by a long-running transaction.

Handling sequence:

1. Identify the transaction holding the lock and its owner.
2. Assess whether the transaction belongs to an active business request.
3. Assess the lock wait's impact on latency and connection pools.
4. If appropriate, allow or guide the app to finish the transaction per procedure; avoid killing sessions arbitrarily.
5. Verify whether the DDL remains queued or was canceled when the client timed out.
6. Read the schema and index catalog to establish actual state.
7. Retry only after confirming the prior operation stopped and lock conditions cleared.

If the index already built while the pipeline missed confirmation, check the index definition and validity before re-running. On certain engines, interrupted concurrent index builds can leave an invalid index behind; follow engine documentation and runbooks to clean up.

## 22. Recording and communicating during incidents

When multiple teams collaborate, track information on a shared timeline:

- Change start time and release ID.
- Pipeline run, step, attempt, and runner identity.
- Timestamp of timeout or disconnect.
- Target state before and after inspection.
- Operation IDs, resource versions, or migration versions.
- Responder executing diagnostics or recovery.
- Decision to wait, retry, abort, roll back, or roll forward, and rationale.
- Smoke test results, metrics, and business verification.

Incident updates should separate confirmed facts, unknowns, and next steps. Avoid declaring "deploy failed with no changes" solely from runner logs before reading target state.

## 23. Preventing recurring incidents

Once the service stabilizes, identify root causes and harden the system:

- Tune timeouts to real per-layer durations.
- Add operation IDs, idempotency keys, and checkpoints.
- Improve workflow progress reporting and heartbeats.
- Add alerts for lock waits, stalled rollouts, and controller failures.
- Bound concurrency per target.
- Improve retry policies, backoff, and jitter.
- Separate apply steps from wait and post-check steps where helpful.
- Add runbooks for reading target state after timeouts.
- Test runner crashes, network partitions, and lost responses after target commits.
- Review runner permissions, credentials, and network paths.

Do not merely raise timeouts to turn the pipeline green again. Verify changes actually converge and users remain unaffected.

## 24. Checklist for stalled, disconnected, or timed-out changes

When a deployment fails to complete as expected, teams can verify:

- [ ] Recorded workflow run ID, step, attempt, release ID, and target.
- [ ] Separated workflow state from target state.
- [ ] Classified outcome as not executed, still running, completed, or ambiguous.
- [ ] Confirmed no competing runner or pipeline is mutating the target.
- [ ] Read resource, operation, migration, or routing state directly from the target system.
- [ ] Identified whether timeout occurred at connect, request, operation, step, job, or progress deadline layer.
- [ ] Checked network, authorization, capacity, dependencies, and lock waits.
- [ ] Avoided retrying side effects before reconciling the prior attempt's outcome.
- [ ] Avoided clearing lock state or killing sessions before verifying owner and impact.
- [ ] Bounded retries with backoff, jitter, and shared operation identity.
- [ ] Updated checkpoints only after verified post-condition evidence.
- [ ] Selected wait, continue, abort, roll back, or roll forward using clear criteria.
- [ ] Ran smoke tests and checked business metrics post-recovery.
- [ ] Documented timeline, decisions, and outcomes in the incident record.
- [ ] Updated runbooks or pipelines to prevent recurrence.

When a change hangs, disconnects, or times out, job status alone cannot establish what happened in the target environment. Responders must read actual target state, identify which steps produced side effects, check for competing operations, and retry only once outcomes are clear or protected against duplicates. Combining layered deadlines, checkpoints, idempotency, and verification runbooks enables controlled recovery without turning a timeout into a second deployment incident.
