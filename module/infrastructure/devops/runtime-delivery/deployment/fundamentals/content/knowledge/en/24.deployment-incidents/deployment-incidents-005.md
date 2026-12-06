# Partial Replica Updates and Coexisting States

In module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, a rollout typically does not replace every application replica at the exact same instant. During the transition window, old and new replicas can run concurrently, receive traffic simultaneously, or process messages in parallel. This is normal rolling deployment behavior, yet it becomes an incident when versions are incompatible, configuration states drift, or operations teams cannot identify which replicas are serving requests.

A partial rollout may arise when new Pods fail to start, fail readiness, lack resources to schedule, fail image pulls, or get blocked by policies. Meanwhile, some new replicas are already running while old replicas remain alive. The control plane may keep attempting to reach the desired state while users observe inconsistent behavior depending on which backend version handles their request.

This lesson explains how to distinguish desired state, actual replica state, and actual traffic; how to recognize a stuck rollout; how to assess risks when multiple versions coexist; and how to stabilize the system before proceeding, pausing, rolling back, or rolling forward. The emphasis is managing mixed states as an observable, controllable operational condition.

After this lesson, learners can:

- Distinguish intentional partial rollouts from stuck or failed rollouts.
- Accurately read desired, updated, ready, available replicas, and active endpoints.
- Pinpoint why a subset of replicas failed to update or become ready.
- Evaluate compatibility between old and new versions across APIs, schemas, configs, caches, sessions, and queues.
- Isolate traffic and apply containment without further reducing capacity.
- Choose to continue, pause, roll back, or roll forward based on evidence.
- Investigate and verify post-recovery state using release IDs, revisions, and telemetry.

## 1. What is a mixed-version state?

A mixed-version state occurs when multiple versions of the same workload run simultaneously for a period. In a rolling update, the controller typically creates new replicas, waits for them to become ready, and gradually scales down old replicas. Thus, during a transition window, both V1 and V2 run concurrently.

A mixed state is not inherently an error. It is acceptable when versions can coexist safely against current data, protocols, configuration, and dependencies. Incidents happen when one version writes data the other cannot parse, replicas enforce conflicting business rules on identical requests, or the rollout stalls short of its target state.

| State | Description | Assessment |
|---|---|---|
| Controlled mixed version | V1 and V2 run under a rolling/canary plan with compatibility and separate metrics | Normal during transition window |
| Progressing partial rollout | New replicas turn Ready sequentially while old replicas scale down as planned | Monitor progress |
| Stuck partial rollout | Updated replicas stall below target, new Pods stay Pending/NotReady, or rollout hits deadline | Requires investigation |
| Unplanned mixed version | Multiple revisions serve longer than expected or traffic deviates from weights | Risky condition |
| Split behavior | Identical requests or workflows yield different outcomes depending on backend | Incident requiring containment |

Knowing how many new Pods exist is insufficient. You must know which version receives traffic, which version processes background jobs, which schema/config each uses, and whether data remains compatible with both.

## 2. Distinguishing desired state, replica state, and traffic state

A frequent misconception is equating the Deployment's replica count with serving capacity. In reality, multiple distinct states exist:

- **Desired replicas:** target replica count requested of the controller.
- **Updated replicas:** replicas created from the new revision template.
- **Ready replicas:** replicas passing readiness checks.
- **Available replicas:** replicas meeting the workload's availability criteria.
- **Observed replicas:** replicas currently observed by the controller.
- **Serving endpoints:** endpoints actively placed into pools by Services, Gateways, or load balancers.
- **Traffic distribution:** actual proportion of requests hitting each revision.

Suppose a Deployment desires 10 replicas. Ten Pods exist: 6 on V2 and 4 on V1. Yet only 5 V2 Pods and 4 V1 Pods are Ready. The Service publishes 9 endpoints; a gateway might even drop some via its own health check. Traffic therefore will not necessarily split 6:4.

| Metric | Example | Question answered |
|---|---:|---|
| Desired replicas | 10 | How many replicas does the controller target? |
| Updated replicas | 6 | How many replicas use the new template? |
| Ready replicas | 9 | How many replicas pass readiness? |
| Available replicas | 8 | How many replicas meet availability criteria? |
| Serving endpoints | 8 | How many backends can actually receive traffic? |
| V2 traffic share | 38% | What share of real requests hit the new version? |

Counts diverge due to readiness, `minReadySeconds`, endpoint propagation, load balancer health checks, sticky sessions, connection pooling, or traffic policies. Gather data from the controller, Service/Gateway, and application telemetry to determine true state.

## 3. Why do multiple versions coexist?

Some cases are deliberate by design:

- Rolling updates introduce new versions in batches.
- Canaries keep a slice of traffic on the experimental version.
- Blue-green retains two environments during traffic cutover.
- Worker consumers upgrade in batches to avoid halting the entire queue.
- Regions roll out staggered updates to contain blast radius.
- Autoscaling spins up Pods from old or new ReplicaSets mid-rollout.

Unplanned cases typically involve:

- New Pods stuck `Pending` due to insufficient CPU, memory, quotas, or node constraints.
- Image pull failures from wrong tags, registry errors, or missing `imagePullSecret`.
- Misconfigured startup or readiness probes.
- Divergent ConfigMaps, Secrets, or environment variables across revisions.
- Admission policies or quotas blocking new Pods.
- Paused controller, exceeded progress deadline, or competing pipelines overwriting the deployment.
- Node drains, evictions, or autoscaler churn replacing Pods mid-rollout.
- Gateways or service meshes still holding routes to old backends.

Separate causes preventing Pod creation, Pod scheduling, Pod startup, and Pods running yet excluded from traffic. Each state demands a different response.

## 4. Rolling update mechanics and the mixed-version window

In Kubernetes Deployments, `RollingUpdate` uses bounds like `maxSurge` and `maxUnavailable` to govern how many extra Pods can be created and how many Pods can be unavailable during updates.

For example, a Deployment with 10 replicas, `maxSurge` 2, and `maxUnavailable` 1 allows creating up to 2 Pods above desired count while allowing at most 1 Pod unavailable under the rollout strategy. As new Pods become Ready and Available, the controller scales down old Pods.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

This is an illustrative example. Values must fit the service's startup time, capacity, SLOs, and dependencies. Higher `maxSurge` consumes extra resources; higher `maxUnavailable` reduces serving capacity. `progressDeadlineSeconds` detects stalled rollouts, though it neither fixes the root cause nor guarantees safe rollback.

While a rollout runs, an HPA may adjust desired replicas. Therefore, total Pods and capacity must be sized for the full autoscaling range, not merely the replica count at release start.

## 5. Compatibility is the prerequisite for a safe mixed state

While V1 and V2 run concurrently, they may read the same database, write the same records, call the same APIs, or consume the same messages. Both versions must interpret data and protocols compatibly.

Compatibility dimensions:

- **API compatibility:** request/response payloads, headers, status codes, and inter-service contracts.
- **Schema compatibility:** columns, data types, constraints, and migrations.
- **Semantic compatibility:** identical values carrying identical business meaning.
- **Event compatibility:** producers and consumers understanding message schemas.
- **Configuration compatibility:** both versions accepting the live configuration.
- **Cache/session compatibility:** serialized values, cookies, and cache keys interpreted accurately.
- **Operational compatibility:** workers, cron jobs, and admin tools operating harmoniously.

A rollout may succeed at the Pod level yet fail at the business level if V2 writes a new enum value V1 cannot parse. Therefore, verify compatibility before starting the rollout rather than waiting until half the replicas have updated.

## 6. Database compatibility and data changes

Schema migrations must follow compatibility patterns when multiple versions coexist. Expand-contract adds new structures first, deploys compatible code, backfills/migrates data, and removes old structures only once no consumer depends on them.

Before and during rollout, verify:

- Can V1 read the schema after expansion?
- Does V2 function before data backfills finish?
- Can V1 and V2 write concurrently without clobbering each other's data?
- Will new enum or status values break V1?
- Do migrations run concurrently with live requests or workers?
- Can backfills overwrite newer live updates?
- Is the rollback target compatible with current schema and data?

Do not run destructive migrations alongside a rolling update while old code remains live. If new data has already been written that V1 cannot understand, rolling back the image can widen the outage. In such cases, apply a compatibility release, adapter, or roll-forward.

## 7. Configuration, secrets, and feature flags across revisions

Pods from two revisions can receive different configurations. Differences may be intentional in a canary, yet you must know exactly which config revision each uses.

Common issues:

- Old Pods hold old Secrets or ConfigMaps while new Pods hold new values.
- Secret rotation happens mid-rollout, causing some replicas to authenticate while others fail.
- Feature flags update while SDK caches remain out of sync.
- A new config key carries different defaults between V1 and V2.
- Environment variables change yet old Pods have not restarted.
- Old endpoints or credentials are revoked while some replicas still rely on them.

Record release IDs, config revisions, and secret version IDs safely—never print secret values in logs. For major config changes, maintain an overlap window where both versions work before revoking old configs or credentials.

Feature flags can restrict traffic into new code paths, yet toggling a flag off does not undo already-written data or side effects. Monitor both flag state and actual data.

## 8. Routing and traffic when multiple versions serve together

Services generally add Ready endpoints to pools, yet actual traffic distribution depends on load balancers, gateways, service meshes, and client connections.

Reasons traffic diverges from Pod ratios:

- Some Ready endpoints are excluded by load balancer health checks.
- Sticky sessions pin clients to one backend for extended durations.
- HTTP keep-alive or connection pools hold connections open to old Pods.
- Service meshes apply separate weights or subset routing.
- Gateways cache endpoints or haven't picked up new configs.
- DNS or external load balancers have not converged.
- Long-lived connections remain bound to old backends after traffic shifts.

Therefore, never infer traffic split from Pod counts. Use server-side telemetry by revision, route metrics, access logs, and request IDs to measure which backends actually handle requests.

In a canary, check both request share and unique user/session counts. Repeatedly sending requests from one sticky client may hit only one version.

## 9. Why partial rollouts get stuck

| Cause group | Symptoms | Checks |
|---|---|---|
| Scheduling/capacity | Pod Pending, Unschedulable | CPU/memory requests, node capacity, quotas, taints/tolerations |
| Image/registry | ImagePullBackOff, ErrImagePull | Digest, registry reachability, `imagePullSecret` |
| Startup | Container restarts or startup timeout | Entrypoint, dependencies, startup probe, logs |
| Readiness | Pod Running yet NotReady | Probe path/port, dependency checks, warm-up |
| Configuration | CrashLoopBackOff or auth failures | Config revision, Secret references, env vars |
| Admission/policy | Pod creation rejected | Admission webhooks, policies, quotas |
| Networking | Pod Ready yet receives no traffic | Service selector, EndpointSlice, NetworkPolicy, mesh |
| Controller contention | Revision keeps flipping | Competing pipelines, GitOps reconcile, HPA, manual patches |
| Dependency | V2 Ready yet high errors/latency | Database, queue, downstream APIs, connection pools |

Avoid treating every Pod NotReady by raising timeouts. Probes may be wrong, the app may fail to boot, or dependencies may truly be down. Longer timeouts merely delay detection without fixing the cause.

## 10. Identifying partial rollouts via Kubernetes status

These commands inspect Deployments, ReplicaSets, and Pods:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o wide
kubectl describe deployment checkout-api -n checkout
kubectl get rs -n checkout -l app=checkout-api
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl get events -n checkout --sort-by=.lastTimestamp
~~~

When reading output, answer:

- Which revision is the Deployment targeting?
- Have updated replicas reached desired replicas?
- Are available replicas below threshold?
- How many Pods remain on the old ReplicaSet?
- Are new Pods Pending, ContainerCreating, Running, or CrashLoopBackOff?
- Are there events for FailedScheduling, FailedMount, ImagePull, or probe failures?
- Has the rollout exceeded its progress deadline or been paused?

Inspect image and revision per Pod to verify true running versions. Never rely solely on Pod names, which are insufficient proof of artifact digest or config revision.

## 11. Verifying actual endpoints and traffic

After checking Pods, verify Services and endpoints:

~~~bash
kubectl get svc checkout-api -n checkout
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl describe svc checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api --show-labels
~~~

Check:

- Does the Service selector match labels on all intended revisions?
- Which Pods appear in EndpointSlice and what are their Ready states?
- Do new Pod ports and protocols match `targetPort`?
- Do NetworkPolicies permit traffic from gateways or clients?
- Do gateways/service meshes enforce separate subset routes?
- Do load balancers exclude new targets from pools?

If endpoints are populated yet traffic skews, check connection reuse, sticky sessions, retries, circuit breakers, and traffic policies. If new Pods are absent from EndpointSlice, check readiness and Service selectors before modifying routes.

## 12. Observing by revision instead of aggregate service metrics

Aggregate metrics can mask failures in a new version while most traffic still hits the old version. Segment telemetry by revision, image digest, or release ID.

Key signals:

| Group | Metrics/events | Purpose |
|---|---|---|
| Rollout | Desired/updated/ready/available replicas | Track controller progress |
| Pod | Pending, restarts, OOMKilled, probe failures | Inspect individual replica health |
| Traffic | Request count per revision/backend | See which version receives requests |
| Reliability | Error rate, timeouts, retries per revision | Detect bugs in the new version |
| Performance | p50/p95/p99 latency, CPU, memory | Compare performance |
| Business | Checkout success, payment failures, order transitions | Verify business outcomes |
| Dependency | DB connections, queue lag, downstream errors | Catch cascading failures |
| Config | Config revision, flag variants, secret version IDs | Spot configuration divergence |

Never put user IDs, tokens, or secrets into metric labels. Use controlled-cardinality labels like service, revision, region, route, and cohort.

## 13. Impact of mixed versions on sessions, caches, and stateful workflows

A request may start on V1 and send its next call to V2. If session or cache formats are incompatible, users experience sporadic errors.

Scenarios to verify:

- Session cookies signed with a new key or format.
- Cache values serialized by V2 yet deserialized by V1.
- Cache key changes causing versions to update separate entries.
- Multi-step workflows storing state in one replica's memory.
- WebSockets or streaming connections surviving across rollout boundaries.
- Background jobs interrupted mid-run when old Pods terminate.
- Leader election or leases shifting as new replicas join.

Stateless designs and externalized state reduce single-replica dependencies. When sticky sessions are required, evaluate session lifetimes and backend handover during rollouts or rollbacks.

For stateful workers, enforce graceful shutdown, checkpoints, lease handling, and idempotency. Do not terminate old Pods merely because new Pods turned Ready if old workers hold work that cannot safely hand off.

## 14. Impact of mixed versions on queues and events

In event-driven architectures, producers and consumers often update at different times. V2 may publish new events while V1 consumers still run.

Check:

- Can old consumers parse the new event schema?
- Can new consumers process older messages sitting in the queue?
- Do retries or redeliveries duplicate side effects?
- Do partition ownership and consumer group rebalances stay stable?
- Does dead-letter queue volume spike after updating a consumer group?
- Does event ordering shift when multiple versions process concurrently?

If V1 consumers cannot parse V2 messages, pause the new producer, deploy an adapter, or roll out compatible consumers first. Never purge queues or drop messages merely to push a rollout through without a business decision.

## 15. Containment workflow when mixed states cause failures

When failures occur, the immediate goal is reducing impact and keeping the system investigable.

Reference sequence:

1. **Confirm scope:** does the failure affect one revision, one region, one route, or the whole service?
2. **Freeze changes:** pause other pipelines or automations that might touch the same workload.
3. **Snapshot state:** save Deployment, ReplicaSet, Pod, EndpointSlice, revision, image digest, and config revision.
4. **Measure traffic:** determine which backends receive requests and at what true share.
5. **Check compatibility:** determine whether V1/V2 can safely co-read/write data and process messages.
6. **Shrink blast radius:** pause rollout, reduce canary weight, or pull failing backends from traffic if safe.
7. **Preserve capacity:** do not delete healthy old replicas before knowing which version is safe.
8. **Pick recovery path:** proceed with rollout, fix config, roll back, or roll forward.
9. **Verify:** run smoke tests and business flows through real access paths.
10. **Log timeline:** record decisions, actors, timestamps, and outcomes.

Avoid running manual rollbacks while a pipeline or GitOps controller keeps applying the new revision. Before mutating desired state, identify which controller owns the resource and update the authoritative source of truth.

## 16. Deciding whether to continue, pause, roll back, or roll forward

Base decisions on version health, compatibility, and blast radius.

| Condition | Action | Notes |
|---|---|---|
| V2 healthy, compatibility holds, rollout advancing | Continue | Monitor revision and SLIs |
| Insufficient capacity or fixable transient error | Pause/Hold | Add capacity or fix preconditions, then resume |
| One route or cohort fails while old backend stays healthy | Reduce V2 traffic or disable feature path | Verify sessions and side effects |
| V2 broken, V1 compatible with current schema/data | Controlled rollback | Test reads/writes and consumers first |
| V2 wrote data V1 cannot parse | Roll forward or compatibility release | Avoid blind image rollback |
| Both versions fail due to shared dependency | Mitigate dependency | Code rollback may not fix the root cause |
| Unclear which version is safe | Hold and gather evidence | Do not increase traffic or remove healthy replicas |

Rolling back a Deployment does not automatically roll back databases, queues, or side effects. If migrations altered schemas or V2 emitted new messages, verify compatibility before bringing V1 back.

## 17. Coordinating with HPA, autoscalers, and other controllers

Mid-rollout, an HPA may adjust desired replicas based on metrics. Cluster Autoscaler may add or remove nodes. A GitOps controller may reconcile manifests. Another pipeline may update images or configs.

Establish which controller owns each field and resource:

- Deployment controller manages ReplicaSets and rollouts.
- HPA adjusts desired replica counts.
- Cluster Autoscaler adjusts node counts per scheduling/capacity.
- GitOps controller applies desired state from Git.
- Release pipelines update artifacts or configs through designated sources.

Avoid multiple automations writing the same replica count or image field. If HPA manages replicas, GitOps manifests should not continuously overwrite HPA-adjusted values. If GitOps manages images, direct `kubectl set image` edits may be reverted on reconciliation.

During an incident, pause the right controller or pipeline per runbook and update the source of truth. Do not disable controllers globally, which can break recovery for unrelated components.

## 18. Example incident: 4/10 new replicas updated while some requests fail

Checkout API runs V1 at 10 replicas. Release V2 alters serialization of `payment_status` and adds a `REFUND_PENDING` value. Rolling update begins with `maxSurge` 2 and `maxUnavailable` 1.

Minutes later, Deployment shows 10 desired replicas, 4 updated replicas, 3 Ready V2 Pods, and 7 Available V1 Pods. Some checkout requests fail intermittently because the gateway distributes traffic across both revisions. V2 writes `REFUND_PENDING` to the database; a V1 worker fails to recognize this status and retries endlessly.

**Step 1 — Determine state:** inspecting Deployment/ReplicaSet/Pods reveals the rollout stalled because one V2 Pod is NotReady due to readiness checking an unconfigured new endpoint. Another V2 Pod is Ready yet exhibits high error rates.

**Step 2 — Measure traffic:** EndpointSlice shows both V1 and V2 Pods registered in the Service. Per-revision telemetry confirms errors concentrate in V2, and V1 workers fail deserializing events.

**Step 3 — Containment:** pause rollout and reduce V2 traffic via prepared routing policy. Keep healthy V1 Pods running without ramping V1 traffic until data compatibility is verified.

**Step 4 — Inspect data:** queries confirm `REFUND_PENDING` records and new queue events already exist. V1 is incompatible with these values; full rollback to V1 is unsafe.

**Step 5 — Recovery:** the team fixes config/readiness and ships a compatibility worker release capable of parsing the new event. After validating against snapshots and safe queue replay, the team resumes rolling forward V2 as a canary.

**Step 6 — Verification:** track updated/ready/available replicas, per-revision traffic, error rates, queue lag, payment reconciliation, and checkout success. Close the incident only once traffic and business flows stay steady across the observation window.

This scenario shows that a subset of Ready Pods does not prove the new version is safe; healthy old replicas also do not guarantee rollback safety once data has mutated.

## 19. Preventing split behavior from partial rollouts

Before release:

- Verify compatibility between old and new versions.
- Use immutable artifact digests and traceable config revisions.
- Test startup/readiness against realistic dependencies.
- Budget capacity for surge and autoscaling.
- Define progress deadlines and release gates.
- Track metrics by revision and route.
- Rehearse pause, rollback, and roll-forward procedures.
- Use expand-contract for schemas.
- Design event consumers as tolerant readers or versioned contracts.
- Ensure sessions/caches can be shared safely across versions.
- Implement graceful shutdown for workers and long-lived connections.
- Prevent pipelines or controllers from contesting ownership of identical fields.

In release design, predefine acceptable mixed-version conditions, maximum expected transition duration, and stop criteria. A rollout must never remain split across two versions indefinitely without an owner or completion plan.

## 20. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every mixed version as an incident | Unnecessarily halts normal rollouts | Assess compatibility and progress |
| Equating all Pods Ready with rollout success | Misses business or traffic failures | Check SLIs and business flows per revision |
| Inferring traffic share from Pod counts | Misjudges actual backend ratios | Measure server-side traffic and endpoints |
| Deleting old Pods too soon | Loses capacity or rollback path | Keep healthy replicas until release gates pass |
| Raising `maxSurge` to fix all errors | Increases node and dependency pressure | Isolate Pending/NotReady causes |
| Rolling back images without checking data | Old version breaks on new schema or enums | Run compatibility gates |
| Looking only at aggregate service metrics | New version bugs hidden by old version | Segment by revision |
| Letting HPA and manifest both write `replicas` | Desired state oscillates or gets overwritten | Define `replicas` field ownership |
| Running two pipelines against one workload | Revisions constantly thrash | Serialize deployments and use locking |
| Ignoring queues/workers | Old consumers fail on new messages | Verify producer-consumer compatibility |
| Disabling readiness so rollout finishes | Traffic hits unready Pods | Fix probes or underlying dependencies |
| Not saving state before containment | Loses investigation evidence | Snapshot resources, revisions, and traffic first |

## 21. Partial rollout and mixed-version handling checklist

### Determine state

- [ ] Recorded desired, updated, ready, and available replicas.
- [ ] Identified revision, image digest, and config revision for each Pod group.
- [ ] Inspected old/new ReplicaSets and related events.
- [ ] Identified actual endpoints and backends receiving traffic.
- [ ] Measured traffic and error rate per revision.

### Compatibility

- [ ] V1/V2 compatible across API, schema, and semantic data.
- [ ] Enums, message schemas, and consumers verified.
- [ ] Caches, sessions, tokens, and configs compatible.
- [ ] Migrations do not break still-running versions.
- [ ] Side effects and in-flight transactions reconciled.

### Containment and recovery

- [ ] Paused competing automations if needed.
- [ ] Paused rollout or reduced traffic per runbook.
- [ ] Preserved capacity of healthy versions.
- [ ] Evaluated rollback compatibility before running old images.
- [ ] Selected continue, pause, roll back, roll forward, or mitigation with an owner.
- [ ] Verified traffic, SLIs, and business flows after changes.

### Prevention

- [ ] Configured appropriate rollout deadlines, readiness, and health gates.
- [ ] Pre-calculated surge and autoscaling capacity.
- [ ] Instrumented metrics by revision and release ID.
- [ ] Enforced deployment serialization and clear controller ownership.
- [ ] Maintained and rehearsed pause/resume/recovery runbooks.

## 22. Conclusion

Partially updated replicas and coexisting versions are natural characteristics of rolling deployments, canaries, and blue-green releases. This state remains safe only when versions are compatible with data, configuration, APIs, events, and dependencies, and when traffic is properly observed and steered.

When a rollout stalls or causes split behavior, distinguish desired state, replica state, and serving traffic; trace causes layer by layer; keep healthy capacity alive; verify data before rolling back; then choose continue, pause, roll back, or roll forward. Evidence tied to revision, release ID, and business metrics enables controlled recovery and prevents a partial rollout from escalating into a widespread outage.
