# Rollback by Version Replacement and Rollback by Traffic Switching

When a release fails, operations teams need to return users to stable service as quickly as possible. Two common recovery approaches exist: redeploying the previous stable version into the current environment, or shifting traffic away from the faulty version to an environment or instance group still running the stable version.

Both approaches can restore service, though their impacts and prerequisites differ. Version replacement requires deploying the old artifact and waiting for new workloads to become ready; traffic switching can be faster if the old environment remains active, but depends on routing, data state, and synchronization between environments. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, choosing a rollback method must be based on architecture, failure type, compatibility, and post-switch verification evidence.

## 1. What Is Rollback and What Is the Recovery Goal?

Rollback is the action of returning a system to a version, configuration, or serving path identified as stable after a new change introduces unacceptable errors or risks.

The primary goal is restoring service to users. Next, the team must preserve data consistency, stop errors from spreading further, preserve forensic evidence, and prepare a root-cause fix.

Rollback does not necessarily revert everything to the exact pre-release state. While the new version was active, the system may have accepted requests, written data, emitted messages, sent emails, or processed payments. These effects do not disappear when swapping images or switching traffic. Therefore, recovery plans must separate:

- Restoring the serving version or configuration.
- Restoring routing and traffic-handling capacity.
- Ensuring schema and data compatibility.
- Reconciling or compensating side effects that occurred.
- Verifying technical and business metrics.

A rollback is only considered complete when the service has recovered according to defined criteria, not merely when the deploy or route-switch command returns success.

## 2. Two Primary Rollback Approaches

**Rollback by version replacement** redeploys the artifact or configuration of the previous stable release into the active workload. Current instances are gradually replaced with instances running the old version. This is common when only one active environment exists or when the old version is no longer kept deployed.

**Rollback by traffic switching** changes routing so requests go to an environment or instance group already running the stable version. The new environment can be kept intact for investigation while traffic is drained away from it. This commonly appears in Blue-Green deployments or canary rollouts.

| Criterion | Version Replacement | Traffic Switching |
|---|---|---|
| Primary action | Redeploy the stable artifact | Change routes or traffic weights |
| Prerequisite | Old artifact is available and compatible with current state | Stable backend is still running with sufficient capacity |
| Recovery time | Depends on deploy, startup, and readiness duration | Can be fast if routes update quickly and backend is ready |
| Resources | Can reuse the same cluster and rollout capacity | Usually requires maintaining two groups or two environments |
| Primary risk | Old version incompatible with new schema/config | Old backend lacks new data or routes fail to converge |
| Investigation capability | New version may be replaced in the same workload | Faulty backend can be preserved to gather evidence |

Neither approach is universally better. If the old environment has been shut down or new data exists only in the new environment, simple traffic switching may be unsafe. If the old artifact is incompatible with the current schema, version replacement can worsen the failure.

## 3. Identifying the Stable Release Before Rollback

Before executing, pinpoint exactly which version is considered stable. Avoid relying solely on tag names like `previous` or `latest`, as tags can move or point to different contents after a build.

Details to cross-check:

- Release ID and release timestamp.
- Source commit SHA.
- Immutable artifact digest or checksum.
- Applied configurations and manifests.
- Database migration version.
- Related secret or policy changes.
- Target environment, cluster, namespace, and service.
- Evidence demonstrating that version operated stably.

Save a release manifest for each release so you know precisely which artifacts, configurations, and migrations belonged together. Having only an image digest without runtime configuration may fail to reproduce the old behavior when redeployed.

An intentional rollback should be represented as a new release intent. For example, returning an old artifact digest to production is a new release decision at the current timestamp, with an accountable owner and an audit trail. This distinguishes an approved rollback from a late-arriving old pipeline.

## 4. Rollback by Version Replacement: Basic Workflow

A version replacement workflow may include:

1. Halt rollout expansion and block newer pipelines from overwriting recovery state.
2. Identify the faulty release, current artifact, and stable version to restore.
3. Verify schema, messages, caches, sessions, and configs are compatible with the old version.
4. Select the old artifact by verified digest.
5. Update the workload or manifest to the stable artifact.
6. Perform rolling replacement according to capacity and policy.
7. Wait for restored old instances to pass startup and readiness.
8. Verify routing, smoke tests, and business metrics.
9. Document results, recovery time, and impacts requiring reconciliation.

Throughout the process, monitor Available replica counts, error rates, latency, restarts, connection pools, and queue lag. If the old version fails to start or is incompatible with data state, halt automation and switch to forward fix or data recovery per runbook.

## 5. Example of Version Rollback in Kubernetes

Kubernetes Deployments store Pod template revision history within configured revision history limits. You can inspect history and revert a Deployment to an earlier revision with:

~~~bash
kubectl rollout history deployment/order-api -n production
kubectl rollout undo deployment/order-api -n production --to-revision=12
kubectl rollout status deployment/order-api -n production
~~~

Revision 12 is an illustrative value. Before running, verify the exact revision, cluster, namespace, and Deployment. Never run rollback commands against an unverified target.

`rollout undo` restores the Deployment's Pod template. It does not automatically restore ConfigMaps, Secrets, Services, Ingresses, database schemas, messages, or external resources modified during the release. If configurations outside the Pod template changed, restore them per the release manifest or a separate workflow.

In GitOps, a rollback change is typically expressed as a new commit setting desired state back to the stable digest or configuration. The controller then reconciles the cluster to the new commit. Avoid editing the cluster directly when GitOps manages resources without updating the source of truth, as the controller may revert state back to Git.

## 6. Rolling Replacement When Redeploying an Old Version

When replacing versions within the same workload, the team must still control the replacement process:

- Set the stable version's image digest and configuration.
- Ensure sufficient capacity for surge or batch replacement.
- Maintain minimum required ready replicas.
- Wait for readiness before terminating remaining instances.
- Drain requests and connections on replaced instances.
- Monitor errors while old and new versions coexist.

For a period, the faulty version and stable version may run side by side. Thus, APIs, schemas, and messages must be compatible with both. If the faulty version wrote data unreadable by the old version, rolling rollback can trigger errors as soon as old instances receive requests.

Do not treat rollback as merely changing a single image field. It remains a deployment requiring preflight checks, rollout control, readiness, traffic management, and post-deployment verification.

## 7. Rollback by Traffic Switching: Principles

Traffic-switching rollback changes where requests go rather than immediately redeploying code. If two backends coexist, the system can shift traffic away from the new backend back to the stable backend.

Example:

- Blue is the environment running the stable version.
- Green is the newly deployed environment.
- Before cutover, Blue receives all traffic.
- After cutover, Green receives traffic.
- If Green fails, routes switch back to Blue.

This approach can cut recovery time because the Blue backend is already started and pre-checked. However, Blue needs sufficient capacity, compatible data, and route updates propagated across relevant network components.

Traffic rollback can occur at the load balancer, ingress, service mesh, API gateway, DNS, or platform traffic-routing layer. Mechanisms and convergence times vary; test the exact layer in use.

## 8. Blue-Green Rollback and Retaining the Old Environment

Blue-Green deployment maintains two servable environments. One active environment receives traffic, while the other is staged for a new release or retained as a recovery target.

Typical switching flow:

1. Blue serves production.
2. Deploy Green with the new artifact.
3. Verify Green's configuration, readiness, smoke tests, and dependencies.
4. Shift traffic from Blue to Green.
5. Monitor metrics and verify business flows.
6. Keep Blue ready during the rollback window.
7. If Green fails, shift traffic back to Blue.
8. Decommission Blue only after the release stabilizes and the retention window expires.

Blue must remain in a servable state. If the old environment was scaled to 0, credentials expired, certificates expired, or database connections became stale, traffic switching may fail to restore service as quickly as expected.

Maintaining two environments increases compute, network, and sometimes database or licensing costs. Teams must balance cost against recovery time objectives.

## 9. Canary Rollback by Reverting Traffic Weights to Stable

Canary releases send a portion of traffic to the new version before expanding. If the canary fails criteria, the team can set the new version's traffic share to 0% and return all traffic to the stable backend.

Example progression:

| Stage | Stable | Canary |
|---|---:|---:|
| Start | 100% | 0% |
| Internal check | 95% | 5% |
| Expand | 75% | 25% |
| Expand further | 50% | 50% |
| Complete | 0% | 100% |

If the canary fails at 25%, recovery sets stable to 100% and canary to 0%. These numbers are illustrative; real systems must account for requests, sessions, tenants, or specific cohort mechanisms.

Avoid using relative commands like "decrease by 25%" to roll back if an operation could be retried. Declare the explicit target state, such as stable 100% and canary 0%, then read back routing configuration to verify.

## 10. Routing Convergence Is Not Always Instantaneous

After changing routes, not every request immediately goes to the newly selected backend. Delays can arise from:

- Load balancer or gateway config propagation time.
- Service mesh proxies receiving asynchronous updates.
- DNS caches and TTLs at resolvers or clients.
- Existing keep-alive connections, HTTP/2 streams, or WebSockets.
- Sticky sessions pinning users to the old backend.
- Application or client endpoint caching.

Therefore, measure actual traffic per backend rather than just checking route configs. For long-lived connections, traffic switching may affect only new connections; open connections must be drained or closed per policy.

When using DNS to switch environments, low TTLs do not guarantee all clients obey TTLs. Some resolvers and applications maintain private caches. DNS cutover is rarely suitable when rollback within seconds is required.

## 11. Shared Data and Risks When Switching Traffic

Blue and Green environments may share a single database, or each may have its own database. Both models carry distinct risks.

**Shared database:** traffic switching is faster since data is shared, but old and new versions must be compatible with the same schema and data. Incompatible migrations can break the old backend.

**Separate databases:** require data synchronization, identifying the primary writer, and controlling replication lag. Switching traffic to the old database can lose transactions written to the new database if data has not been synced back.

Before switching traffic, know:

- Which backend is the primary data writer.
- Whether the database is shared.
- Whether the current schema is compatible with the stable version.
- Whether new data exists only in the environment being left behind.
- Whether read replicas or replication channels are lagging.
- Which jobs, consumers, and cron tasks are still running in the old or new backend.

Never let two worker groups consume from the same queue or run the same job without partitioning, leasing, or deduplication. Switching HTTP traffic does not automatically transfer ownership of background processing.

## 12. Database Migrations Can Make Rollback Infeasible

Swapping the image back to an old version does not restore the schema. If the new release dropped columns, altered data types, or wrote values old code cannot understand, application rollback can worsen failures.

The expand–migrate–contract model preserves recoverability:

1. Expand schema so the old version continues working.
2. Deploy new code capable of reading old and new data.
3. Backfill data in batches.
4. Shift traffic or enable the new feature.
5. Observe during the rollback window.
6. Contract old schema only after the release is stable with no remaining dependencies.

If contract has already run, evaluate forward fix or data restore options. Do not automatically run downgrade migrations if they could delete data created post-release.

## 13. Rollback Does Not Undo External Side Effects

While the new version served traffic, the application may have:

- Sent emails or SMS.
- Sent webhooks or messages to external systems.
- Captured or refunded payments.
- Created orders, tickets, or business records.
- Updated data in external services.
- Triggered jobs or workflows that cannot be stopped immediately.

These actions are not undone by swapping images or switching traffic. Operation IDs, idempotency keys, and audit logs are needed for reconciliation.

If compensation is required, it is a new business operation. For example, captured payments require a refund flow; sent emails require correction notices; emitted messages may need compensating events. Each compensating action must also enforce access controls and duplicate prevention.

## 14. When to Choose Version Replacement vs. Traffic Switching?

The choice depends on the old backend's state, failure type, recovery time requirements, and compatibility.

| Condition | Version Replacement | Traffic Switching |
|---|---|---|
| Only one running environment | Usually appropriate | No standby old backend to switch to |
| Old backend still running with sufficient capacity | Usable, though replacement takes time | Usually appropriate if data and routes are ready |
| Old version requires restart | Must deploy and wait for readiness | Route switch only helps if old backend is healthy |
| Need to preserve faulty version for investigation | Artifacts/logs can be kept, though workload is replaced | Easy to keep faulty backend isolated for observation |
| Data out of sync between two environments | Must check schema compatibility | High risk switching to a backend with stale data |
| Error lies in routing config | May not need to change images | Fixing routes can be the direct remedy |
| Error lies in new artifact | Deploying stable artifact is an option | Switch back to stable backend if still available |

If the bug lies in shared secrets or configs, both approaches may keep failing until the config is fixed. If an external dependency is down, switching traffic or swapping versions may not address the root cause.

## 15. Rollback or Roll-Forward?

Rollback returns the system to a known-stable version or configuration. **Roll-forward** fixes the error via a new change, typically a patch or subsequent release.

| Situation | Potentially Appropriate Approach |
|---|---|
| New artifact crashes; prior version is data-compatible | Artifact rollback |
| Minor bug with quick patch; rollback carries schema risk | Roll-forward |
| Migration deleted data or made irreversible changes | Forward fix or data recovery per runbook |
| Wrong routing config, healthy artifact | Fix config or switch traffic |
| External dependency fails across all versions | Fallback, load shedding, or dependency handling |
| Old version has a severe security flaw | May require roll-forward instead of reverting |

Decisions must consider impact scope, fix time, data compatibility, and security risk. Rollback is not always the safest option; old versions may contain bugs or vulnerabilities fixed in the new release.

## 16. Conditional Automated Rollback

Pipelines can automatically stop rollouts or roll back when defined criteria are breached. Common conditions include:

- Error rate exceeds threshold over a window with sufficient samples.
- p95/p99 latency increases relative to baseline.
- Business success rate drops.
- New replicas fail to become Available before deadline.
- Increases in CrashLoopBackOff, OOMKilled, or readiness failures.
- Queue lag or replication lag exceeds thresholds.
- Smoke tests or synthetic checks fail.

An automated workflow should:

1. Identify the release ID and target being monitored.
2. Verify signals have sufficient data and match the evaluation window.
3. Stop rollout progression or lock new releases.
4. Check compatibility criteria and approved rollback method.
5. Execute version replacement or set routes back to the stable backend.
6. Wait for convergence and verify.
7. Send notifications with cause, evidence, and outcome.

Do not trigger automated rollback from a single metric data point or single failed probe in systems with known noise. Require thresholds, sustained duration, minimum sample sizes, and retry limits. For irreversible data changes, pipelines should pause and require a runbook or authorized human decision.

## 17. Idempotency and Preventing Duplicate Rollbacks

Rollback commands may be submitted multiple times due to timeouts, retries, or manual triggers. If each run creates a release or modifies routes incrementally, system state can become unpredictable.

Safe design:

- Tie rollback to a release intent ID and incident ID.
- Use the stable artifact digest of the version to restore.
- Declare desired route state rather than adding/subtracting traffic weights.
- Read actual state before re-executing.
- If rollback is already complete, proceed to post-verification instead of repeating side effects.
- Serialize rollback operations against other deploys or migrations.
- Record actor, timestamp, reason, and before/after state.

For example, if stable already receives 100% of traffic but the pipeline timed out before recording success, the retry run should inspect routing and verify stable is actually receiving traffic. No further route switch is needed if postconditions are already satisfied.

## 18. Practical Rollback Process from Detection to Verification

A general runbook:

**Phase 1 – Detection and Containment**

1. Confirm alerts and user impact.
2. Halt rollout or stop traffic from increasing toward the faulty version.
3. Record release ID, digest, configuration, and start time.
4. Determine whether the error is in artifact, config, data, routing, or dependencies.

**Phase 2 – Selecting Approach**

5. Identify the stable version and operational evidence.
6. Check schema, messages, caches, sessions, and side effects.
7. Choose version replacement, traffic switching, or roll-forward.
8. Assign owner, deadline, and stop conditions.

**Phase 3 – Execution**

9. Lock pipelines that could overwrite recovery state.
10. Swap artifact or update routes under a new release intent.
11. Wait for workloads and routing to converge.
12. Drain or isolate the faulty backend if kept for investigation.

**Phase 4 – Verification and Closure**

13. Run smoke tests and synthetic tests.
14. Check error rates, latency, replicas, queues, and databases.
15. Confirm new requests hit the right backend with no unintended traffic remaining.
16. Reconcile data and side effects.
17. Record audit logs, timeline, outcomes, and root-cause follow-ups.

## 19. Example: Rolling Back Order API Both Ways

Order API released version 3.1.0. After traffic increased to 50%, order creation error rates and p95 latency exceeded thresholds. The prior stable version was 3.0.4, with its artifact digest stored in the release manifest.

**Option A – Version replacement:** if only one Deployment is active, the team stops the rollout, verifies the schema remains compatible with 3.0.4, updates the Pod template to the old digest, and waits for rolling replacement. Once old replicas are Ready, the team runs smoke tests to create and query orders, checks queues, and confirms error rates return to baseline.

**Option B – Traffic switching:** if Blue still runs 3.0.4 and Green runs 3.1.0, the team sets Green traffic to 0% and Blue to 100%. The team checks actual routes, long-lived connections, sessions, and backend health. Green stays isolated for log collection and investigation.

In both cases, the team inspects orders created while 3.1.0 received traffic. With a shared, schema-compatible database, data continues to be processed. If messages or payments occurred, the team reconciles by operation ID and compensates if needed.

The release is marked recovered only when users can create and query orders, error rates and latency meet thresholds, traffic has left the faulty backend, workers process messages normally, and no critical data was dropped.

## 20. Testing Before Real Rollbacks Are Needed

Do not wait for the first production incident to validate runbooks. Rehearse in staging or an equivalent test environment:

- Deploy a new version with a controlled fault.
- Execute rollback using the old artifact.
- Execute traffic switching from Green back to Blue.
- Check routing propagation and connection draining.
- Create data using the new version and verify the old version can read it.
- Simulate pipeline timeout after the target system receives the rollback command.
- Re-run the same rollback intent to verify idempotency.
- Simulate an unhealthy old backend or insufficient capacity.
- Test the roll-forward workflow when rollback is blocked by schema.

Drills must have clear scope, data, and stop conditions. Record time from detection to recovery, manual steps, and missing runbook details.

## 21. Checklist for Choosing and Executing Rollback

Before and during recovery, teams can review:

- [ ] Stable release identified by release ID, source revision, and artifact digest.
- [ ] Runtime configuration and dependencies of the stable version fully retained.
- [ ] Rollout stopped and old pipelines blocked from overwriting recovery decisions.
- [ ] Error isolated to artifact, configuration, data, routing, or dependencies.
- [ ] Old version compatible with current schema, messages, caches, sessions, and data.
- [ ] If switching traffic, stable backend remains healthy with sufficient capacity.
- [ ] Routes, DNS, proxies, sticky sessions, and long-lived connections accounted for.
- [ ] If replacing versions, rollout has proper readiness, capacity, and graceful shutdown.
- [ ] Migrations and side effects are not assumed to roll back automatically.
- [ ] Idempotency key or release intent exists to prevent duplicate rollbacks.
- [ ] Clear stop conditions, owner, and deadline exist.
- [ ] Smoke tests, synthetic tests, and business metrics pass post-recovery.
- [ ] Actual traffic has departed the faulty backend.
- [ ] Data, messages, and external impacts have been reconciled.
- [ ] Audit trail and timeline record decisions, actions, and outcomes.
- [ ] Runbook updated after drills or incidents.

Rollback by version replacement is suitable when redeploying the stable artifact within the current workload; rollback by traffic switching is suitable when the stable backend still exists and can handle load. Both require checking data compatibility, managing traffic, preventing duplicate operations, and verifying against user behavior. When release intents, artifacts, configurations, and recovery outcomes are clearly recorded, teams can choose the right approach and shorten the time to restore service stability.
