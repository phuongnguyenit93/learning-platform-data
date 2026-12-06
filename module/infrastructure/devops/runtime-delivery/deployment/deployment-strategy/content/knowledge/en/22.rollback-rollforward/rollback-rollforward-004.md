# Rolling Back via Route Switching, Instance Replacement, or Configuration Restore

## 1. Three rollback mechanisms and their objectives

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; while practicing traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

When a release fails, "rollback" can refer to several different actions. Three common mechanisms are:

1. **Route rollback:** shifting requests away from a failing version back to a stable backend or version pool.
2. **Instance rollback:** replacing Pods/VMs/containers running the faulty version with the previous release's artifact.
3. **Configuration rollback:** reverting application or infrastructure configuration to a previously known-good version.

Each mechanism acts on a different layer. Route rollback changes where requests are handled. Instance rollback changes the running code. Configuration rollback changes parameters controlling application or infrastructure behavior.

All three can be combined during an incident. For instance, with Blue-Green, traffic can be routed back to Blue first while keeping Green for investigation. With Rolling Update, Deployment revisions can replace candidate Pods with the old image. If a bug is caused by a feature flag or routing policy, restoring configuration alone may suffice without replacing images.

None of these mechanisms automatically undoes effects that have already happened. Completed requests, written transactions, emitted events, migrated sessions, and external system side effects must still be evaluated separately.

After this lesson, learners will be able to:

1. Distinguish route rollback, instance rollback, and configuration rollback.
2. Choose a rollback mechanism based on deployment strategy and fault type.
3. Shift traffic back to a stable backend using load balancers, ingress, or service mesh.
4. Replace images/instances using immutable, verified artifacts.
5. Restore versioned application configurations, feature flags, and infrastructure settings.
6. Coordinate health checks, capacity, sticky sessions, and connection draining.
7. Verify database, event, cache, and session compatibility before rolling back.
8. Verify outcomes using telemetry and business metrics.
9. Write a rollback runbook with ordering, owners, and stop conditions.

## 2. Route rollback: shifting requests to a stable backend

### 2.1. How it works

Route rollback changes routing rules so new requests go to a different backend. The old backend may still be running and ready to serve; the rollback primarily modifies traffic policy.

Blue-Green example:

- Blue is serving production.
- Green is the new version, warmed up and tested.
- After cutover, Green receives 100% of traffic.
- Errors are detected in Green.
- The router shifts traffic back to Blue.
- Green is retained for investigation or fixing.

Canary example:

- Stable receives 95% of traffic.
- Candidate receives 5%.
- Candidate breaches an error-rate guardrail.
- Reduce candidate weight to 0 and route all traffic back to stable.
- Keep candidate idle with zero traffic until the next decision.

Route rollback is typically fast when the stable pool is still running, has enough capacity, and passes health checks. It is especially useful when both versions run concurrently.

### 2.2. Layers where route rollback can be executed

| Routing layer | How to roll back | Points to watch |
|---|---|---|
| Cloud load balancer | Switch target group or backend weights | Old targets must be healthy and have sufficient capacity |
| Ingress controller | Change service backend or traffic weights | Wait for controller and proxies to update |
| Service mesh | Change VirtualService/route policy or subset weights | Config may propagate asynchronously across proxies |
| Kubernetes Service | Change selector or endpoint targets | EndpointSlices and data plane need convergence time |
| API gateway | Switch upstream, route, or version mapping | Check config caches and keep-alive connections |
| DNS | Point record back to old endpoint | Resolvers/clients may cache per TTL; unsuitable for instant cutover |

### 2.3. Route rollback using weighted routing

Illustrative gateway policy example:

~~~yaml
routes:
  - match:
      pathPrefix: /api
    backends:
      - service: orders-stable
        weight: 100
      - service: orders-candidate
        weight: 0
~~~

This is a hypothetical structure to illustrate the concept, not the exact schema of a specific ingress or service mesh. In real tools, check exact weight fields, route ordering, default policies, and propagation delays.

When setting weight to 0, verify the candidate backend actually stops receiving new requests. Already-open connections or requests chosen by proxies prior to the update may still reach the candidate.

### 2.4. Advantages

- Traffic can shift quickly if the stable backend is already ready.
- No need to rebuild or restart all old instances.
- Well suited for Blue-Green and Canary.
- Can roll back by route, tenant, region, or cohort if routing supports it.
- Preserves the candidate to collect logs, traces, and investigate.
- Can reduce blast radius before deciding whether to replace images.

### 2.5. Limitations

- Requires maintaining two pools or compatible backends during transition.
- The old version may lack capacity if scaled down.
- Sessions or in-memory data on the candidate do not automatically transfer to stable.
- Open connections may continue flowing to the candidate backend.
- Routing updates have convergence latency.
- Requests already processed by the candidate cannot be "re-routed retroactively" to stable.
- Database writes or events emitted by the candidate still persist.

Route rollback only changes where new requests are processed. It does not revert databases, queues, caches, or side effects to their pre-release state.

## 3. Prerequisites before shifting traffic back to the old backend

Before shifting traffic, verify:

1. The old backend still exists and runs the exact approved artifact.
2. Old backend readiness and health checks pass.
3. Old backend has enough capacity for the incoming traffic load.
4. Current database schema remains compatible with old code.
5. Newly emitted events/messages can still be safely handled by old consumers.
6. Sessions, cookies, tokens, and cache formats are compatible.
7. Route policies do not create loops or send traffic into a failing zone.
8. Old backend TLS certificates, secrets, and network policies remain valid.
9. Metrics distinguish between stable and candidate.
10. A plan exists to drain the candidate once it stops receiving new requests.

If the old backend has been stopped or its image is no longer in the registry, route rollback cannot complete by changing weights alone. Restore instances first or choose another approach.

### 3.1. Checking capacity

Suppose stable originally served 100% traffic with 6 replicas. During Blue-Green, stable scaled down to 2 replicas to save resources. Shifting 100% of traffic back to stable immediately may overload CPUs, connection pools, or the database.

Before reversing cutover:

- Check replica count and node capacity.
- Scale up capacity if needed.
- Wait for new Pods to become Ready and backend targets healthy.
- Verify whether the autoscaler can scale fast enough.
- Check connection pools and downstream capacity.
- Only then shift traffic at an appropriate pace.

Never treat route rollback as instantaneous if the destination backend lacks capacity for the load.

### 3.2. Checking state and compatibility

If the candidate wrote data under a new schema, stable must be able to read that data. Areas to check:

- Database schema and new records.
- Events published to brokers.
- Sessions and tokens.
- Cache keys or serialization formats.
- Created files/objects.
- Running jobs and workflows.
- Side effects in payment or external systems.

If stable cannot understand the current state, route rollback can spread errors further. Roll forward, add an adapter, or perform controlled data conversion instead.

## 4. DNS rollback and cache limitations

DNS can point a hostname back to an older endpoint, but DNS should not be treated as an instant rollback switch.

Common pitfalls:

- Resolvers may cache records until TTL expires.
- Clients or proxies may hold their own DNS caches.
- Connections may keep using previously resolved IPs.
- DNS propagation varies across networks and regions.
- Low TTLs do not guarantee every client refreshes immediately.
- Switching DNS can affect every route sharing that hostname.

When fast, per-request controlled rollback is required, use load balancers, gateways, or service meshes instead. DNS fits endpoint/region failover when health-aware routing is designed and convergence time is acceptable.

When using DNS failover, test actual TTLs, resolver behavior, connection reuse, and failback capability.

## 5. Instance rollback: replacing running instances with the previous artifact

### 5.1. How it works

Instance rollback replaces candidate Pods, containers, VMs, or packages with the previous release's artifact.

In a Kubernetes Deployment, each Pod template change can create a ReplicaSet revision. You can inspect history and revert to a prior revision if still retained.

Example:

~~~bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
~~~

These commands are operational examples. Before running them in production, confirm the exact context, namespace, Deployment, and target revision. **`rollout undo`** restores the previous revision's Pod template; it does not automatically undo database migrations, standalone ConfigMaps/Secrets, ingress routes, or external side effects.

### 5.2. Rollback by image digest

Reference artifacts by immutable digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:PREVIOUS_APPROVED_DIGEST
~~~

Digests pinpoint exact image contents. Tags like *stable*, *previous*, or *latest* can mutate and cannot prove the exact artifact is being redeployed.

Retain old artifacts in the registry for the required rollback window. If the registry garbage-collected the image, the old revision may exist in Deployment history while new Pods fail to pull the image.

### 5.3. Rolling rollback

With Rolling Update, rolling back to an old image is itself a new rollout in reverse:

1. Update the Pod template back to the old image digest.
2. Create new Pods running the old image.
3. Wait for startup and readiness.
4. Register old Pods in the Service.
5. Gradually scale down candidate Pods.
6. Drain requests and connections.
7. Confirm all replicas run the old artifact.

This can take as long as a normal rollout. If the candidate is causing severe failures, combine it with pausing the rollout, routing policies, or traffic caps to limit impact while instance rollback completes.

### 5.4. Recreate rollback

With Recreate, the old version may have stopped completely. Instances must be recreated from the old artifact, warmed up, and readied before opening traffic. Downtime may persist during startup.

Prepare:

- Old artifact.
- Compatible configuration and secrets.
- Database/schema compatibility.
- Capacity to start up.
- Health checks and warm-up.
- Downtime notification plan if needed.

### 5.5. Blue-Green rollback

In Blue-Green, if Blue is still running, route rollback is usually fastest. Instance rollback is needed only if Blue was deleted, is unhealthy, or must be rebuilt from the old artifact.

Keeping Blue throughout the rollback window costs resources but shortens recovery time. Retention duration for the old pool should balance criticality, cost, and alternative recovery capabilities.

### 5.6. StatefulSets and workloads with persistent data

Rolling back a StatefulSet requires greater caution than a Deployment:

- Pod ordinals and identities are stable.
- PersistentVolumeClaims may hold data modified by the new version.
- The old image may fail to read upgraded volume formats.
- Partitioned rolling updates may leave certain ordinals on the new version.
- Stateful applications may require quorum or specific upgrade/downgrade ordering.

Never assume rolling back a Pod template rolls back data on persistent volumes. Check file format, database engine, replication protocol, and written-state compatibility.

### 5.7. Jobs, workers, and consumers

Rolling back a web Deployment does not automatically roll back background workers or Jobs. Check:

- Which workers are running the candidate image.
- Which image CronJobs will spawn for upcoming Jobs.
- Whether running Jobs can continue or must be stopped.
- Whether messages consumed under the new schema can be reprocessed by old workers.
- Whether offsets, checkpoints, and idempotency remain intact.

A release often spans multiple workloads; rollback must cover every component participating in the same change.

## 6. Configuration rollback: restoring a known-good configuration

### 6.1. Configuration can alter release behavior

Configuration spans multiple layers:

- Environment variables and application config.
- Kubernetes ConfigMaps and Secrets.
- Feature flags and experiment assignments.
- Ingress, Gateway API, or service mesh route policies.
- Resource requests/limits and autoscaling.
- Timeouts, retries, circuit breakers, and connection pools.
- IAM/RBAC, network policies, and security settings.
- Cloud load balancer target groups or health check policies.

A release can fail due to new code or an accompanying configuration change. If config is the cause, restoring config may recover service without changing images.

### 6.2. Configurations must be versioned

Every critical configuration change should record:

- Version or revision.
- Author/automation making the change.
- Application timestamp.
- Environment and scope.
- Schema validation.
- Before/after diff.
- How to revert to the prior revision.
- Audit trail.

Never edit production configuration directly without saving prior state. Under GitOps, changes should be represented as revertible commits reconciled by the controller.

### 6.3. Restoring ConfigMaps or Secrets

Example using a version-named ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v17
data:
  REQUEST_TIMEOUT_MS: "1500"
  ENABLE_NEW_CHECKOUT: "false"
~~~

The Pod template references a specific ConfigMap version. During rollback, revert the Pod template to reference the previously tested ConfigMap revision.

For Secrets, never log or write sensitive values into release records. Store only version/reference and metadata. Ensure old Secrets still exist, permissions remain valid, and rotation policies permit reuse within the rollback window.

If a ConfigMap is edited in place under the same name, running Pods may eventually receive updated mounted files depending on mount type, while environment variables will not update automatically. Applications may require a reload or restart. Using versioned/immutable names and Pod template checksums makes configuration rollouts more controllable.

### 6.4. Feature flag rollback

Feature flags are often the fastest way to reduce blast radius:

- Disable a new feature.
- Return a cohort to stable behavior.
- Restrict a feature by tenant/region.
- Turn off a problematic code path while keeping the release.

However, disabling a flag does not delete data already created by that feature. If the new flag wrote an incompatible schema/data, handle data and compatibility separately.

Feature flags require:

- Owner.
- Safe default value.
- Rollout scope.
- Audit log.
- Tested kill switch.
- Expiration/cleanup timeline for stale flags.
- Fallback behavior when the flag service is unreachable.

### 6.5. Infrastructure configuration and routing policies

A bad timeout, retry, or weight change can cause an incident even when code stays unchanged. Configuration rollback must assess impact:

- Will the old retry policy trigger a retry storm?
- Is the old timeout too short for current workloads?
- Is the old health check path still valid?
- Does the old ingress route point to a deleted backend?
- Do old autoscaling targets fit current load?
- Does the old network policy expose overly broad permissions?

Restoring an older config is not automatically safe just because it came before. Dependencies, traffic, and code may have changed since.

## 7. GitOps and managing desired state

In GitOps, Git stores desired state. Controllers continuously compare cluster state against desired state and reconcile differences.

To roll back:

1. Identify the commit containing the known-good configuration.
2. Create a revert commit or select the prior revision per procedure.
3. Review the diff and affected resources.
4. Merge/publish the change under proper authority.
5. Wait for controller reconciliation.
6. Verify actual state inside the cluster.
7. Run health/smoke tests.
8. Save the release/incident record.

Do not manually edit resources in the cluster and assume the change will stick. The GitOps controller can overwrite it back to Git state. If break-glass is required, document it and sync the change back into desired state.

### 7.1. Separating code rollback and config rollback in GitOps

A single commit might modify both an image tag and a ConfigMap. Reverting the whole commit reverts both, yet if only one piece caused the bug, a selective revert may be needed. Before reverting, inspect dependencies between code and config.

If code V2 requires a new config key, rolling back config before code can crash V2. Conversely, code V1 may not understand new config values. Ordering must follow the compatibility matrix.

### 7.2. Never rely on mutable tags as the sole source of desired state

If Git only references mutable tags, controllers may pull different contents depending on timing or node caches. Use image digests or immutable artifact promotion so rollbacks reproduce the exact binary.

## 8. Choosing a mechanism by deployment strategy

| Strategy | Common rollback mechanism | Relative speed | Key conditions |
|---|---|---|---|
| Recreate | Replace instances with old image; restore config if needed | Slower due to recreating instances and warm-up | Downtime tolerated; old artifact and schema remain compatible |
| Rolling Update | Roll rollout backward to old image/revision | Moderate; Pods replaced in batches | Sufficient capacity and mixed-version compatibility |
| Blue-Green | Switch route back to old pool | Fast if old pool stays healthy | Old pool retained and state compatible |
| Canary | Set candidate weight to 0 or route cohorts to stable | Usually fast at the routing layer | Stable has capacity; assignment and sessions handled properly |

### 8.1. Recreate

Recreate stops the old version before launching the new one. If the new release fails, old instances must be recreated. Downtime may occur during startup and warm-up.

Approach:

- Prepare old image and old config.
- Verify current schema supports the old image.
- Stop or isolate failing instances.
- Create new instances from the old artifact.
- Wait for readiness, backend registration, and smoke tests.
- Open traffic.
- Monitor business metrics.

### 8.2. Rolling Update

Rolling Update replaces Pods in batches. Rollback is a reverse rollout. Check each batch and pause if errors appear.

Approach:

- Stop promoting the candidate further.
- Select the old revision/image digest.
- Execute the reverse rollout.
- Wait for old Pods to become Ready and endpoints to converge.
- Monitor error rate/latency.
- Verify all replicas run the intended release.

If the candidate is failing across all traffic, reduce routes or engage a feature flag kill switch before the reverse rollout completes.

### 8.3. Blue-Green

Blue-Green switches traffic between two pools. This is the clearest route rollback scenario.

Approach:

- Confirm Blue is healthy and has sufficient capacity.
- Switch routes/weights back to Blue.
- Verify new requests actually reach Blue.
- Drain candidate connections.
- Retain Green for investigation.
- Delete Green only after the incident is resolved and the rollback window closes.

### 8.4. Canary

Canary restricts the candidate to a percentage or cohort. Upon failure:

- Set candidate weight to 0.
- Move cohort assignments back to stable.
- Disable related feature flags if appropriate.
- Check in-flight requests and long-lived connections.
- Verify stable handles the returning traffic.
- Retain candidate for investigation.

Do not merely change weights while ignoring sticky cookies or connection pools; a fraction of requests may keep reaching the candidate until connections close or affinity expires.

## 9. Action selection matrix by failure symptom

| Symptom | First action to evaluate | Why |
|---|---|---|
| High 5xx on candidate while stable is healthy | Route rollback or set canary weight to 0 | Rapidly cuts traffic to buggy code |
| A feature flag causes errors | Configuration rollback / kill switch | Disables the code path without swapping images |
| New image crashes or fails logic across all Pods | Instance rollback | Replaces artifact with a known-good one |
| Route/weight points to wrong backend | Configuration rollback of routing policy | Fixes request routing |
| New Pods not Ready due to bad config | Restore config or instance rollback depending on cause | Swapping image alone may not fix config |
| New schema incompatible with old code | Roll forward or adapter | Code rollback could worsen failures |
| Database already has valid new writes | Keep schema and evaluate code/config rollback | Do not drop data just to revert binary |
| V2 sessions unreadable by V1 | Roll forward reader or converter | Routing to V1 will not fix session format |
| One region fails while another is healthy | Regional route/failover if data and capacity allow | Isolates blast radius |
| Retry config triggers cascading load | Controlled restore of retry/timeout | Prevents retry storms from amplifying faults |

This matrix is an initial guide. The incident commander must assess root cause, scope, and data state before deciding.

## 10. Incident rollback sequence

A rollback runbook must be prepared before release. When an incident occurs, the general sequence is:

1. **Confirm the incident:** identify affected release, service, region, routes, and metrics.
2. **Stop expansion:** pause rollout or halt candidate weight increases.
3. **Contain impact:** disable feature flags or set candidate route to 0 if stable is healthy.
4. **Verify rollback target:** check old backend/image/config and capacity.
5. **Check compatibility:** database, events, sessions, cache, and external side effects.
6. **Execute action:** route rollback, instance rollback, or config rollback per cause.
7. **Controlled drain:** stop new requests, finish in-flight requests/connections.
8. **Verify runtime:** Pods Ready, backends registered, routes accurate, smoke tests pass.
9. **Verify business:** error rate, latency, transaction success, and data integrity.
10. **Preserve evidence:** save logs, traces, release metadata, and before/after configs.
11. **Close incident or move to forward fix:** only once recovery criteria are met.

Do not apply multiple major changes simultaneously without knowing which one helps. Changing images, routes, configs, and schemas all at once obscures root cause and can create an even harder-to-recover state.

### 10.1. Stop conditions

Halt rollback actions if:

- The old backend is unhealthy or lacks capacity.
- Current schema/data is incompatible with old code.
- Old config references expired secrets or revoked permissions.
- Route rollback creates a routing loop or sends traffic to a failing region.
- The exact artifact/revision cannot be identified.
- Data loss risk or unreconciled side effects exist.

In these cases, isolate the candidate, keep traffic at a safe level, and devise a roll-forward or specialized recovery plan.

## 11. Draining, sessions, and connections during route changes

Routing policies can update quickly, but active requests and connections need time to finish.

Handle:

- HTTP keep-alive connections.
- HTTP/2 and gRPC streams.
- WebSockets.
- Sticky session cookies.
- In-memory session state.
- Request-triggered background tasks.
- Active database write requests.

Typical workflow:

1. Place candidate into a state rejecting new requests.
2. Update routes/weights.
3. Wait for proxies/LBs to update and confirm new traffic has shifted.
4. Drain in-flight requests.
5. Send reconnect signals to WebSockets/gRPC if needed.
6. Flush state and terminate processes.
7. Retain candidate instances or logs for investigation.

Do not delete the candidate pool the instant a dashboard displays weight 0. Inspect active connections, request counts, and deregistration state.

### 11.1. Sticky sessions can delay route rollback

If the load balancer issues affinity cookies, users may remain pinned to the candidate despite weight updates. Know how the LB behaves when a target is marked unhealthy, cookies expire, or backends deregister.

Never clear application session cookies to work around affinity. The two cookies serve different purposes. If affinity cookies must be reset, use gateway/LB mechanisms without breaking user authentication sessions.

### 11.2. Reconnect and resume

For WebSockets/gRPC, clients need mechanisms to:

- Reconnect with backoff and jitter.
- Present valid session/token credentials.
- Resume from a cursor/sequence if supported.
- Deduplicate repeated messages or operations.
- Discover the new version/route if needed.

Route rollback does not transparently migrate an already-open connection to a different backend.

## 12. Databases, events, and side effects do not roll back with routes or code

This is a fundamental limitation of every rollback mechanism.

### 12.1. Databases

The candidate may have added columns, written new data, or updated state. Rolling routes back to stable leaves the database in its current state.

Before bringing stable back:

- Is the new schema backward compatible?
- Can stable read data written by the candidate?
- Do triggers/defaults/constraints break old code?
- Did the migration contain destructive operations?
- Is a forward fix or data repair needed?

Never run a down migration simply because traffic routed back to the old version.

### 12.2. Events and queues

Published events do not vanish when code rolls back. Stable consumers may receive new events emitted earlier by the candidate.

Check:

- Is the event schema compatible?
- Do old consumers ignore unknown fields/types?
- Would replaying events cause duplicate side effects?
- Is an adapter or consumer roll-forward needed?
- Can consumers be paused during investigation?

### 12.3. Sessions and caches

New sessions or cache keys may be incompatible with old code. Keep compatible readers, converters, or roll forward. Never flush an entire Redis/cache cluster to "clean up" candidate data if it wipes shared sessions and state.

### 12.4. External side effects

Payments, emails, webhooks, files, and off-database workflows require reconciliation or compensation. For example, if the candidate submitted a payment request, route rollback does not reverse that transaction. Use idempotency keys and reconcile against the provider.

## 13. GitOps, Helm, and release history

### 13.1. Helm rollback

Helm tracks release revisions. History can be inspected and rolled back per operational procedure:

~~~bash
helm history orders-api -n production
helm rollback orders-api 12 -n production --wait
~~~

This is an example; revision 12 is illustrative. Verify chart revision, values, hooks, and resource ownership. Helm rollback may execute hooks or modify Kubernetes resources, but does not automatically reverse database migrations or application data.

### 13.2. GitOps revert

With GitOps, rollback usually means reverting the configuration commit or restoring desired state to a previous revision. After controller reconciliation, confirm the cluster has converged.

Never assume a revert commit instantaneously reverts all resources. Reconciliation, health checks, image pulls, and readiness still take time.

### 13.3. Retaining history long enough

Ensure retention for:

- Container images/packages.
- Deployment/ReplicaSet revisions.
- Helm release history.
- Git commits and tags.
- ConfigMap/Secret version references.
- Route policies.
- Migration artifacts and release records.

If any element is purged early, the rollback runbook may lack the inputs needed to execute.

## 14. Observing and verifying after rollback

Rollback is considered successful only once requests and business workflows have recovered. Observe:

| Area | Metrics/evidence | What to confirm |
|---|---|---|
| Routing | Backend weights, route versions, target health | New requests hit the intended backend |
| Instance | Image digest, replica availability, restart counts | Exact old artifact is running |
| Config | Config revision, flag values, controller sync | Desired configuration converged |
| Health | 5xx, timeouts, latency, readiness | Runtime is stable |
| Capacity | CPU, memory, pools, queue lag | Target backend handles traffic |
| Session | Login resets, session misses, deserialize errors | User sessions continue working |
| Data | Transaction consistency, reconciliation | No further data drift |
| Events | Publish/consume, retries, DLQ | Backlogged messages processed properly |
| Business | Checkout/payment/order success | Business outcomes recovered |

### 14.1. Comparing against baseline

Do not just confirm metrics look "green." Compare against pre-release baseline:

- Error rate by route and version.
- p95/p99 latency.
- Throughput.
- Business success rate.
- Queue lag and processing time.
- Session reset rate.
- Resource saturation.

If error rate drops while business success stays low, rollback is incomplete.

### 14.2. Retaining candidate for investigation

After a route rollback, keep the candidate out of traffic to gather:

- Logs and traces.
- Heap/core dumps if permitted.
- Runtime metrics.
- Config snapshots.
- Release metadata.
- Exact timestamps when errors began.

Before keeping instances up long-term, weigh cost and data security. If the candidate must be stopped, capture required evidence first.

## 15. Lab exercise: rolling back by route, instance, and config

### Objectives

Simulate `orders-api` deployed via Blue-Green and Rolling Update. Learners handle three distinct failures, choose the appropriate rollback mechanism, and verify requests and business metrics recover.

### Prerequisites

- Kubernetes cluster or cloud test environment.
- Stable artifact V1 and candidate V2 with separate image digests.
- Two Deployments or two backend pools.
- Gateway/Ingress capable of adjusting route weights.
- Versioned ConfigMaps/feature flags.
- Dashboards distinguishing releases and backends.
- Synthetic checkout using test data.
- Database with schema compatible across V1/V2.
- Sample runbook and release record.

### Scenario A — Candidate fails while Blue stays healthy

1. Deploy Blue V1 and Green V2.
2. Verify both pools are Ready, registered, and have sufficient capacity.
3. Shift 10% of traffic to Green.
4. Simulate rising 5xx errors on Green.
5. Pause promotion and set Green weight to 0.
6. Verify new requests go to Blue.
7. Monitor active connections and drain Green.
8. Run synthetic checkout and inspect business metrics.
9. Keep Green for investigation.

Question: Why is route rollback preferable to rebuilding Blue in this situation?

### Scenario B — Rolling Update uses a faulty image

1. Deploy V2 via Rolling Update.
2. Simulate a logic bug across all V2 Pods.
3. Pause the rollout.
4. Identify the approved V1 revision and digest.
5. Check whether schema and data are compatible with V1.
6. Run `rollout undo` or update the Pod template to the V1 digest.
7. Wait for V1 Pods to become Ready and endpoints to converge.
8. Check all replicas, error rate, and latency.
9. Verify background workers also reverted to a compatible version.

Question: Why doesn't `rollout undo` automatically revert database migrations?

### Scenario C — Feature flag or config causes failure

1. Deploy tested image V2.
2. Enable a new feature flag for one cohort.
3. Simulate checkout errors occurring only when the flag is ON.
4. Turn off the flag or restore the previous config revision.
5. Verify V2 handles requests under stable behavior again.
6. Confirm the config controller reconciled.
7. Assess data written while the flag was ON.
8. If config rollback is insufficient, plan instance rollback or forward fix.

Question: Why doesn't turning off a feature flag delete data created while the feature was enabled?

### Result log table

| Scenario | Selected action | State before | Outcome after | Evidence |
|---|---|---|---|---|
| A: Green fails | Route rollback |  |  |  |
| B: Image V2 fails | Instance rollback |  |  |  |
| C: Flag/config fails | Configuration rollback |  |  |  |

### Completion criteria

- Can distinguish the three rollback mechanisms.
- Route rollback verifies target backend health and capacity.
- Instance rollback uses exact artifact digest/revision.
- Config rollback restores exact revision with audit.
- Checked database, event, session, and cache compatibility.
- Handled connection draining and sticky sessions.
- Smoke tests and business metrics pass after rollback.
- Release record clearly states decision and evidence.

## 16. Pre-release checklist

- [ ] A known-good stable backend or old artifact exists.
- [ ] Old artifacts are retained in the registry across the rollback window.
- [ ] Images/packages are referenced by immutable digest or version.
- [ ] The old backend can start and warm up.
- [ ] Stable capacity can absorb traffic after route rollback.
- [ ] Route/weight policies can be restored and have been tested.
- [ ] DNS is not relied upon as an instant switch unless TTL/caches are verified.
- [ ] ConfigMaps/Secrets/feature flags are versioned and audited.
- [ ] GitOps/Helm history suffices to restore desired state.
- [ ] Old code is compatible with current schema and data.
- [ ] New events/messages have compatible consumers.
- [ ] Session/token/cache formats have compatible readers.
- [ ] WebSockets/gRPC and long-lived connections have drain/reconnect handling.
- [ ] Runbooks exist for route, instance, and config rollback.
- [ ] Stop conditions exist if the target backend is unhealthy or data is incompatible.
- [ ] Post-rollback smoke tests and business checks exist.
- [ ] Metrics distinguish release, backend, route, and config revision.
- [ ] Candidate is kept long enough to collect evidence if needed.
- [ ] Side effects and emitted transactions have reconciliation plans.
- [ ] Rollback has been rehearsed in a production-equivalent environment.

## 17. Self-assessment

Learners complete this lesson when they can diagnose whether a fault lies in routing, instances, or configuration and choose the matching rollback action. Learners must prove the target backend is healthy, artifact/config revisions are exact, data is compatible, and actual traffic has returned to a stable state.

**Mistakes to avoid:** routing back to a scaled-down old backend; using mutable image tags; assuming Deployment rollback reverses migrations; reverting config before compatible code is running; deleting the candidate the moment weight hits 0; ignoring sticky sessions and long-lived connections; or declaring success based solely on Pod Ready.

The final deliverable is an executable rollback runbook: knowing when to switch routes, when to replace instances, and when to restore configuration; verifying compatibility before acting; draining connections; monitoring runtime and business outcomes; and preserving enough evidence to continue investigating or roll forward.
