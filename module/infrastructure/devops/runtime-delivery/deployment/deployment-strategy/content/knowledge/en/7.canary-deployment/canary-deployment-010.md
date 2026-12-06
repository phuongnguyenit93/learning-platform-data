# Confirming Canary Completion and Retiring the Control Version

A Canary rollout is complete only when the new version receives all planned traffic, satisfies operational and business criteria over the agreed observation window, and all remaining paths to the control version have been handled. Only then does the operations team retire the control version according to the rollback-retention plan.

This lesson belongs to the **Canary Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It explains how to confirm a Canary meets criteria to become the stable version, verify traffic convergence, handle lingering connections and tasks tied to control, preserve recovery capability, and safely retire old resources on Kubernetes or cloud.

## 1. Distinguishing Canary completion, promote, and control retirement

During a Canary rollout, two versions coexist:

- **Control/stable version:** the version serving the majority of traffic and providing the comparison baseline.
- **Canary (candidate) version:** the new version receiving a slice of traffic or selected cohort for evaluation.

When Canary reaches 100% traffic, the router has set the new version as the primary serving backend in configuration. This is the **promote** step. The release still requires a post-promote stabilization period and verification across non-HTTP paths like workers, webhooks, callbacks, or long-lived connections.

**Retiring the control version** stops service and releases compute resources of the old version once it is no longer needed as a control baseline or hot rollback target. Retirement does not mean immediately deleting images, manifests, configs, and release metadata. Retain those artifacts according to your rollback window and organizational retention policy.

| Stage | Traffic state | What must be proven |
| --- | --- | --- |
| Canary | Stable takes majority, Canary takes a slice | New version shows healthy signals in test scope |
| Promote | Ramp or shift Canary to 100% | New version meets SLOs and business flows at full production scale |
| Stabilize | Canary is primary backend; control kept as fallback | No new bugs, traffic converged, and data consistent |
| Retire control | Control receives zero traffic or tasks | No connections, consumers, or dependencies need old version; rollback path still exists |
| Close release | New release recorded as stable | Records, dashboards, runbooks, and desired config updated |

Do not collapse these stages into a single action. Flipping weight to 100% takes seconds, whereas connection draining, catching rare bugs, and data reconciliation can take far longer.

## 2. Defining completion criteria before promoting

Before starting Canary, agree on conditions to ramp, promote, hold, or roll back. Criteria should not be invented after viewing results, when release-completion pressure can bias decisions.

A promotion criteria set should cover:

1. **Sufficient coverage:** key endpoints, business flows, tenants, or cohorts were exercised—not merely a health endpoint returning 200.
2. **Sufficient samples:** minimum requests, users, or transactions met the plan; rare yet critical paths were checked separately.
3. **SLOs met:** error rates, latency, availability, and resource metrics stayed within agreed thresholds relative to baseline.
4. **Business correctness:** order creation, fee calculation, payments, state transitions, and related actions are accurate.
5. **Data safety:** no unexplained discrepancies, duplicate writes, data loss, constraint errors, or abnormal event backlogs.
6. **Recoverability:** artifacts, configs, migrations, and rollback runbooks remain accessible; control can still read current data state or a roll-forward plan exists.
7. **Sign-off:** service owner and release owner reviewed evidence and recorded approval.

| Metric | Example promote condition | Evidence |
| --- | --- | --- |
| HTTP 5xx / timeouts | Within margin vs. stable and SLO | Dashboards segmented by release/backend |
| p95/p99 latency | No regression past limit in window | Histograms by version and endpoint |
| Business transactions | Zero critical errors; target success rate met | Order, payment, or sample transaction reconciliation |
| Queues and workers | Lag, retries, and dead-letters within bounds | Broker metrics and consumer results |
| Resources | CPU/RAM, throttling, restarts, pools have capacity | Pod/node dashboards and logs |
| Data | Records, states, and events consistent | Reconciliation queries or audit reports |

Specific thresholds must derive from the service's SLOs and criticality. A severe error like miscalculated money, data exposure, or lost transactions can stop rollout immediately even when overall error rate looks low. Under low traffic, extend observation or run supplemental business tests rather than concluding from a few successful requests.

## 3. Promoting Canary to 100% traffic

Promotion can occur in steps or via a final cutover depending on strategy. If prior stages used weights, the final step sends 100% of traffic to Canary and sets control to 0.

Illustrative progression example:

| Stage | Stable/control | Canary/candidate | Condition to proceed |
| --- | ---: | ---: | --- |
| Initial trial | 95% | 5% | Routing accurate, zero critical errors |
| Expansion | 75% | 25% | Sufficient samples and operational metrics pass |
| Near completion | 25% | 75% | Business flows, data, and capacity pass |
| Promote | 0% | 100% | Service owner approves and routes converge |

These exact ratios are not mandatory. Some systems use 1%, 10%, 50%; others test an internal cohort before full cutover. Each step needs its own observation window and decision criteria.

Example Gateway API `HTTPRoute` when promoting:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 0
        - name: checkout-canary
          port: 80
          weight: 100
```

This is an illustrative configuration. Gateway, listener, controller, and both Services must exist, and the controller must support weighted backends. `weight: 0` removes the stable backend from new distribution per Gateway API semantics, yet it does not close previously established connections.

After updating the route, inspect resource status and observe real traffic:

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl describe httproute checkout-route -n checkout
kubectl get pods -n checkout -l app=checkout-api -L release
kubectl get endpointslice -n checkout
```

Route acceptance by the controller proves only that the control plane processed the config. Confirm the data plane received the update and new requests actually reach Canary across all key entry points, zones, and paths.

If using an ingress controller, cloud load balancer, or service mesh, promotion commands differ. Update the managed source of truth, check rollout status, and never treat a config-apply command succeeding as proof that all traffic has shifted.

## 4. Verifying zero new traffic reaches the control version

Post-promote, control may still receive unexpected traffic from an overlooked route, internal clients, legacy hostnames, or custom rules. Verify across all request paths.

Inspect these entry points:

- Public APIs, internal APIs, secondary hosts/paths, and admin endpoints.
- Gateways, Ingresses, load balancers, reverse proxies, and service meshes across all clusters/regions.
- Callbacks, webhooks, scheduled tasks, and integrations calling old addresses directly.
- Sticky sessions, cookie affinity, DNS caches, and client connection pools.
- Consumers, workers, or schedulers running on the old release outside HTTP routers.

### Using telemetry to prove traffic cutover

Metrics and logs need stable labels such as `service`, `release`, `version`, `slot`, `backend`, or `cluster`. Verify at minimum:

| Evidence | Interpretation |
| --- | --- |
| Request counter by release | Control receives zero new requests over the observation interval |
| Gateway/proxy access logs | Backend chosen per request and route |
| Connection count | Open connections to old version drop to 0 or an explained baseline |
| Endpoint/target health | Old backend removed from active serving pool |
| Queue consumer identity | Old consumers stopped or replaced cleanly |
| Synthetic tests | Requests across key hostnames/paths land on new release |

Do not conclude "zero traffic" from a flat zero metric if telemetry could be dropping samples, labels changed, or a route lacks instrumentation. Combine router-level logs, app-level metrics, and synthetic checks across entry points.

Some requests may still appear in old-version logs after weight hits 0 due to connections opened prior to promotion. Distinguish new requests from lingering traffic on old connections using timestamps, connection IDs, upstream selection, or connection lifecycle logs.

## 5. Draining connections and handling sessions pinned to control

Route updates primarily govern new connections. Active connections can keep hitting the old backend until completed or closed. Cases to check:

- HTTP keep-alive and HTTP/2 multiplexing.
- WebSockets and gRPC streaming.
- Long-lived requests, uploads/downloads, or synchronous tasks.
- In-memory Pod sessions.
- Sticky sessions, cookie affinity, and tokens issued by the old version.
- Clients caching DNS or pooling connections to old endpoints.

Before retiring control, identify maximum request/connection lifetimes, load balancer/proxy/client timeouts, draining policies, and client reconnect behavior. Never terminate old Pods merely because routes flipped. Closing connections prematurely causes client resets or mid-flow session loss.

For sessions, confirm the new version validates tokens and reads sessions created by the old version. If sessions live in old Pod memory, move to a shared store, migrate state, or wait for session expiration per communicated policy. Pod retirement must never drop carts, payment states, or pending business writes.

On cloud load balancers, use deregistration delay/connection draining where supported. On reverse proxies, perform graceful reloads and track old workers. On Kubernetes, coordinate readiness, `preStop`, `terminationGracePeriodSeconds`, and ingress/controller drain timers. Semantics vary per platform; rehearse on your actual implementation.

## 6. Retiring workers, schedulers, and background components

Shifting HTTP traffic to Canary does not automatically migrate background jobs. If control still runs workers or schedulers, it can continue writing data, emitting events, or processing jobs after API promotion.

Before halting old background components:

1. Identify which release each producer and consumer runs.
2. Ensure new consumers can parse backlogged messages created by the old version.
3. Stop old workers from picking up new jobs; wait for active jobs to finish or checkpoint safely.
4. Verify retries, visibility timeouts, dead-letter queues, and idempotency to avoid duplicate execution.
5. Hand off schedulers/crons to a single owner; use leader election or distributed locks if suitable.
6. Check queue lag, running jobs, and business outcomes before scaling old workers to 0.

Never let two schedulers fire the same periodic job simultaneously simply because both Deployments still exist. If keeping old workers for rollback, disable job-pickup permissions or scale to 0 while preserving manifests and images for rapid restart.

## 7. Reconciling data and concluding compatible changes

Canary and control often share databases, caches, or message brokers. While both coexist, data must remain bidirectionally compatible. After promotion, verify mutations made by Canary and decide when old structures can be removed.

Reconciliation steps may include:

- Comparing record counts, monetary totals, order statuses, or key business totals pre- and post-promote.
- Inspecting newly created records, updated rows, null values, and edge cases.
- Matching emitted events against processed events; inspecting backlogs and dead-letter queues.
- Verifying caches, search indices, objects/files, and sessions no longer depend on old formats.
- Checking retried tasks and transactions processed around cutover time.
- Logging discrepancies, owners, and fixes before closing the release.

If following the **expand → migrate → contract** pattern, execute `contract` only after:

1. No Pods, workers, jobs, or consumers still rely on the old schema.
2. Backfills are complete and reconciliation passes.
3. The rollback window requiring old-version support has expired.
4. Data owners approve dropping old structures.
5. Backups and recovery procedures appropriate for destructive changes are ready.

Never drop old columns, fields, event versions, or cache formats immediately when Canary hits 100%. Promoting HTTP traffic does not prove every consumer has stopped using the old contract.

## 8. Determining rollback retention window

Before retiring control, decide the required rollback readiness and how long the old version must stay available. This window depends on RTO, RPO, data complexity, bug-detection latency, and business rules.

Retention options:

| Retention option | Readiness level | Cost / limitations |
| --- | --- | --- |
| Keep control running without traffic | High; can shift routes back rapidly | Costs compute and requires blocking old workers from writing |
| Keep Deployment/VM scaled to 0 or stopped | Needs startup and warm-up time | Saves compute; must ensure images, configs, secrets, and capacity stay available |
| Retain only immutable artifacts, manifests, and configs | Requires redeployment before rollback | Lowest cost; longer RTO and dependent on registry/infra availability |

Rollback record items to preserve:

- Images/artifacts by digest or immutable identifier.
- Manifests, Helm charts, configs, and IaC/GitOps revisions used.
- References to required Secrets/ConfigMaps and keys; never store raw secrets in release records.
- Schema versions, migrations, feature flags, and event contracts.
- Instructions to rebuild target/backend pools, routes, and dependencies.
- Post-rollback verification steps and data compatibility boundaries.

Control retention must outlast the time required to surface latent bugs for that service. If a reconciliation error only appears at end-of-day settlement, deleting old artifacts or schemas after one hour of observation can make rollback impossible.

## 9. Retiring the control version on Kubernetes

Suppose `checkout-stable` serves `v1` and `checkout-canary` serves `v2`, both in namespace `checkout`. Once routes are promoted and drain/reconciliation checks pass, the team can stop the control workload.

### Checks before scaling down

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -L release
kubectl get endpointslice -n checkout
kubectl get deployment checkout-stable checkout-canary -n checkout
```

Confirm routes favor Canary, zero new requests hit stable, and lingering connections/jobs are resolved. Double-check Deployment names and labels against your actual manifests.

### Scaling control workload to 0

If preserving manifests and configs for restart within the rollback window:

```bash
kubectl scale deployment/checkout-stable -n checkout --replicas=0
kubectl rollout status deployment/checkout-stable -n checkout
kubectl get pods -n checkout -l release=stable
```

Scaling to 0 is safe only after workers, schedulers, and all side effects of the old release have been halted or handed over. If one Deployment runs both APIs and workers with differing lifecycles, separate retirement steps per workload.

Do not delete the Deployment immediately if fast rollback may still be needed. During retention, keeping standby replicas may be necessary if RTO demands near-instant recovery. With GitOps, update desired state in the managed config repository; direct `kubectl scale` commands can be overwritten by the reconciler.

### Deleting workloads after the rollback window expires

Once the retention period ends and accountable owners confirm control restart is unnecessary, delete the old Deployment or target group via standard infra workflows. Before deleting, confirm no Service selectors, routes, HPAs, PDBs, NetworkPolicies, monitors, alerts, or automations still reference it. Archive release records and artifacts per retention policy.

Never delete shared namespaces, primary Services, shared Secrets, PVCs, or databases just because one application version is retiring. Delete only resources verified as exclusive to the control version with zero remaining dependencies.

## 10. Retiring control on load balancers, proxies, and cloud

For load balancers, detach old backends from listeners/target groups after new traffic stabilizes, connection draining finishes, and no routes reference them. Empty target groups or old configs may be kept during the rollback window if platform limits and cost allow.

For reverse proxies, remove old upstreams from desired config after old workers finish draining. Validate and reload all proxy instances; confirm zero connections or upstream selections hit old addresses.

For service meshes or Gateways, remove old destinations/subsets and policies once routes no longer reference them. Verify control plane and data plane convergence before cleaning up old workloads.

For VMs or cloud servers, stop/disable old instances prior to termination. Inspect health checks, autoscaling groups, startup scripts, monitoring, and backup policies so old instances do not auto-respawn or trigger unintended deletions.

Before deleting old backends, audit DNS, certificates, firewalls/security groups, IAM roles, secrets, and permissions. Resources may be shared with the new version; accidental removal can disrupt the newly promoted release.

## 11. Updating release records and operations post-promote

Once Canary becomes the stable version, update configuration sources and records so other teams stop treating the old release as stable.

Tasks to complete:

- Mark the new release as stable/current in the release management system.
- Update GitOps/IaC, image digests, charts, manifests, and desired state.
- Update dashboards, alerts, SLOs, and default version labels.
- Update runbooks, rollback guides, dependency lists, and on-call ownership.
- Log final ratios, promote timestamp, observation duration, and control retirement timestamp.
- Store reconciliation results, promote decision, approvers, and any open exceptions.
- Track follow-up tasks for contract migrations or feature flag cleanup if dependencies remain.

Do not delete metrics or dashboards of the old release right when retiring workloads. Historical data supports performance comparisons, incident forensics, and proving when control stopped taking traffic.

## 12. Common mistakes when closing Canary

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Setting weight to 100% and declaring completion immediately | Unknown whether data plane, connections, and jobs converged | Check real traffic, connection draining, and stabilization time |
| Deleting control right after promote | Lose fast rollback path if latent bugs emerge | Enforce a rollback window and keep immutable artifacts/configs |
| Checking only HTTP requests | Old workers, webhooks, or schedulers keep mutating data | Inventory and verify every workload type separately |
| Skipping data reconciliation | Drift or duplicate transactions persist post-release | Run reconciliation queries and inspect queues/events |
| Contracting schema too early | Old version cannot read data on rollback | Separate schema contraction into a later change post-compatibility window |
| Updating only live routes, skipping GitOps | Reconciler reverts routes to old config | Update desired state source and confirm reconciliation |
| Deleting shared resources | New version loses secrets, volumes, services, or policies | Audit ownership and dependencies before deleting |
| Failing to record decisions | Next on-call shift doesn't know which release is stable or how to roll back | Update release records, runbooks, and dashboards |

## 13. Practice: promoting Canary and retiring control

**Scenario:** `checkout-api:v1` is stable/control and `checkout-api:v2` is Canary. Gateway API splits 25% traffic to `v2` and 75% to `v1`. Both versions share a compatible database; the system runs APIs, order-processing workers, and a periodic scheduler.

### Part A — Confirming promote eligibility

1. Verify request counts, cohorts, endpoints, and observation duration against the plan.
2. Compare 5xx, timeouts, p95/p99, CPU/RAM, and restarts across both releases.
3. Reconcile order creation, fees, payment states, and events.
4. Inspect workers, queue lag, retries, dead-letters, and schedulers.
5. Record the promote decision with approver and evidence.

### Part B — Promoting to 100%

1. Update the route so stable/control has weight 0 and Canary/candidate has weight 100.
2. Inspect route status, Gateway, and backend health.
3. Send synthetic requests via public hostnames, internal hostnames, and key paths.
4. Observe traffic by release across entry points; confirm new requests land on `v2`.
5. Start the post-promote stabilization window and continue monitoring SLOs.

### Part C — Draining and retiring control

1. Verify zero new traffic reaches `v1`; distinguish old requests on persistent connections.
2. Drain HTTP/WebSocket/gRPC, session affinity, and connection pools per configured timeouts.
3. Stop `v1` workers from accepting new jobs; wait for running jobs to finish or checkpoint.
4. Transfer scheduler ownership and confirm zero duplicate jobs.
5. Run final data/event reconciliation.
6. Scale control to 0 while preserving manifests/artifacts for the rollback window.

### Part D — Closing the release

Once the rollback window expires, confirm zero latent incidents, stable data, and approved contract migrations. Clean up control-exclusive workloads/resources per workflow; update release records, GitOps, dashboards, and runbooks.

### Result sheet

| Item | Required evidence |
| --- | --- |
| Promote decision | SLOs, sample size, business flows, approver |
| Final route | Stable 0%, Canary 100%, controller status, convergence timestamp |
| Control traffic | Timestamp of last new request to control; confirming logs/metrics |
| Connections and sessions | Drain duration, remaining connections, handled sessions |
| Workers/schedulers | Old consumers stopped, in-flight jobs, queues, and scheduler owner |
| Data reconciliation | Record/transaction/event counts, discrepancies, and resolution |
| Rollback window | Duration, retained artifacts/configs, expected RTO |
| Retirement | Scaled-down/deleted workloads, retained resources, timestamps |
| Release record | Updated stable release, GitOps, dashboards, alerts, and runbooks |

## 14. Lab completion criteria

Learners complete the lesson when they can:

1. Distinguish Canary promote, stabilization phase, and control retirement.
2. Build promote criteria grounded in SLOs, sample sizes, data, and business outcomes.
3. Shift Canary to 100% and verify both configuration and actual traffic convergence.
4. Prove zero new traffic reaches control across all critical routes and entry points.
5. Drain connections, sessions, workers, schedulers, and queues before stopping old workloads.
6. Reconcile data and determine when schema contraction is safe.
7. Select a rollback retention approach suited to RTO, recovery window, and cost.
8. Retire old workloads without deleting shared resources by mistake.
9. Update release records, GitOps, dashboards, alerts, and runbooks post-promote.

A Canary rollout truly closes only when the new version is verified stable, all traffic and background tasks have shifted, data is reconciled, and the control version is retired per the agreed rollback window. Preserving step-by-step evidence ensures the next on-call engineer knows precisely which release is serving and how to recover.
