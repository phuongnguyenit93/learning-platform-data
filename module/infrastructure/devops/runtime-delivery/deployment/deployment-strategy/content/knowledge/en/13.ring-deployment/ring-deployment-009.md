# Comparing Ring Deployment with Traffic-Percentage Canary

## 1. Two Approaches to Expanding Release Scope

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud. Ring deployment and Canary are both progressive delivery approaches, yet they organize exposure to a new version from two distinct perspectives.

- **Ring deployment** partitions users, tenants, devices, regions, or environment clusters into groups of increasing scope and risk. Smaller groups update first; only with sufficient evidence does the next group update.
- **Traffic-percentage Canary** routes a percentage of requests or traffic to the new version—such as 1%, 5%, 10%—and gradually increases it. The remaining traffic continues going to the stable version.

Rings generally answer: **which group updates first and which updates next?** Traffic-percentage Canary answers: **how much traffic is allowed to reach the new version right now?** Both can be combined, but user groups must not be confused with request percentages.

After this lesson, you will be able to distinguish cohorts/rings from weighted traffic, choose rollout methods matching user structure and system architecture, design inter-ring promotion criteria, control routing on Kubernetes or the cloud, monitor impact, and roll back within the right scope.

## 2. How Does Ring Deployment Work?

A ring is a predefined group. Rings are ordered from small, easily controlled scopes to broader scopes. Each ring receives the new version after the prior ring satisfies health and business verification criteria.

For example, a B2B service might partition groups as follows:

| Ring | Recipient Group | Purpose |
| --- | --- | --- |
| Ring 0 | Internal staff and test accounts | Verify core flows in real conditions with direct support |
| Ring 1 | Selected opt-in partner tenants | Validate data and customer behavior at low risk |
| Ring 2 | Representative tenant group by industry/region | Test diversity across configurations, load, and integrations |
| Ring 3 | Majority of remaining tenants | Expand after sufficient evidence from prior groups |
| Ring 4 | All remaining scope | Complete release and monitor stability |

Rings do not need equal sizes. Ring 0 might hold just a few accounts, Ring 1 a handful of tenants, while the final ring covers most users. Each ring can be held, expanded, paused, or rolled back by a separate decision.

The core idea of rings is that **membership is defined by cohort or operational boundary**, such as a tenant allowlist, geographic region, device group, cluster, or staff group. Once a tenant enters Ring 1, its requests typically continue hitting the assigned version to preserve a consistent experience.

## 3. How Does Traffic-Percentage Canary Work?

Percentage Canary uses a router to split traffic between the old version and the new version. For example:

| Stage | Stable v1 | Canary v2 |
| --- | ---: | ---: |
| Start | 99% | 1% |
| Expansion 1 | 95% | 5% |
| Expansion 2 | 90% | 10% |
| Expansion 3 | 75% | 25% |
| Expansion 4 | 50% | 50% |
| Complete | 0% | 100% |

Weights are typically configured at the Gateway, Ingress controller, service mesh, or cloud load balancer. Routers may distribute by request, connection, cookie, or specific algorithms. Consequently, configured percentages do not necessarily match actual user, session, or transaction shares.

For instance, 5% of requests does not mean 5% of users experience v2. One user can send many requests, and some requests may retry or travel over long-lived connections. If consistent per-user/tenant versioning is needed, use key-based or cohort-based stable routing.

## 4. Comparing Rings and Traffic-Percentage Canary

| Criterion | Ring Deployment | Traffic-Percentage Canary |
| --- | --- | --- |
| Expansion unit | Group of users, tenants, devices, regions, clusters, or environments | Requests, connections, sessions, or traffic weight per router capability |
| Scope definition | Predefined cohort lists or criteria | Weights or routing rules adjusted across stages |
| Group stability | Usually pinned per ring to keep experience consistent | May be sticky or vary depending on routing algorithm |
| Primary emphasis | Test across groups with distinct traits and risk profiles | Test new version behavior on a slice of real traffic |
| Expansion speed | By ring and ring transition gates | Weights can be raised or lowered rapidly |
| Representativeness | Depends on ring selection; initial ring may not represent whole population | Potentially more representative if randomly distributed, though request share does not guarantee user share |
| Rollback scope | Can revert a single ring or stop before updating the next ring | Can drop v2 weight to 0 or reduce to a low percentage |
| Routing requirement | Needs cohort/ring identification and persistence | Needs weighted routing or equivalent traffic-splitting support |
| Data analysis | Compare by ring, tenant, region, or device type | Compare by version, traffic share, route, and cohort if tracked |
| Key risk | Picking the wrong initial group, missing traits of later rings, or misclassifying members | Traffic share does not reflect users; shared faults can spill past the Canary slice |

Both Ring and Canary are progressive delivery methods. Rings emphasize ordering and group boundaries; percentage Canary emphasizes how much traffic routes to the new version. A rollout can use rings to choose eligible tenants and Canary weights inside that ring to ramp requests toward v2.

## 5. When Should You Choose Ring Deployment?

Rings fit well when users or workloads divide into operationally meaningful groups requiring consistent experience within each group.

Common scenarios:

- **Multi-tenant SaaS:** update internal tenants, partner tenants, and representative customer groups before broad expansion.
- **Enterprise applications:** release first to a support-ready department or business unit, then to others.
- **Distributed devices/agents:** update a group of devices, sites, or regions first; verify telemetry and connectivity before expanding.
- **Multi-cluster/multi-region infrastructure:** update one cluster or region, watch compatibility and regional incidents before deploying elsewhere.
- **Integrations with varying risk:** start with simply configured, collaborative tenants before opening to complex integrations.

Rings are especially valuable when bugs depend on a group's configuration or environment. For example, an agent release may run fine on Linux yet fail on an older Windows cohort. Partitioning rings by platform catches differences before updating the entire fleet.

However, never assume Ring 0 or internal rings represent all customers. Staff may use fewer features, simpler data, higher permissions, and simpler workflows. Rings must cover varied risk profiles before completion.

## 6. When Should You Choose Traffic-Percentage Canary?

Percentage Canary fits well when:

- The system has a Gateway, service mesh, or load balancer supporting weighted routing.
- Request volume is large enough to compare v1 and v2 over the same timeframe.
- The application is stateless or safely handles requests split across both versions.
- The team wants to gradually ramp load onto the new version to observe latency, errors, saturation, and load capacity.
- v2 traffic can be dropped to 0 rapidly if guardrails are breached.

Percentage Canary works well for high-traffic APIs, stateless workloads, and clear per-release metrics. Watch out for sticky sessions, retries, long-lived connections, WebSockets, gRPC streams, and requests with side effects. If consecutive requests from the same user can hit different versions, application behavior and data must remain compatible during the overlap window.

## 7. Ring vs. Canary: Decision Matrix

| System/Change Characteristic | Suitable Approach | Rationale |
| --- | --- | --- |
| Many tenants with varied configs and integrations | Tenant-based Ring | Test groups with distinct real-world traits sequentially |
| High-traffic stateless API needing gradual load ramp | Percentage Canary | Easy to tune exposure and compare per-version metrics |
| Desktop/agent app updating by device or site | Device/site-based Ring | Members have stable IDs and update status can be tracked |
| Multi-region/multi-cluster system | Region/cluster-based Ring | Surfaces topology-dependent or regional config issues |
| Want internal tenants first, then load testing inside the group | Ring + Canary | Rings pick the population; Canary tunes request share within that population |
| High-risk change touching shared data | Small Ring or tiny Canary after compatibility checks | Limits exposure while monitoring shared data impact |
| Low traffic, insufficient samples via percentage | Targeted cohort Ring or supplemental tests | Intentionally select qualifying groups; still verify representativeness |
| Cannot identify users/tenants stably | Request- or connection-based Canary if suitable | Cohort-based rings may not sustain stable membership |

Final decisions must account for how data is shared. If v2 writes to a database v1 reads, even a small ring can break users in un-updated rings. If Canary takes only 1% of requests yet executes migrations or spikes load on a shared dependency, blast radius can still exceed 1%.

## 8. Designing Meaningful Rollout Rings

Do not partition rings solely by user count. Pick attributes linked to the risk of the change.

### 8.1. Selecting Ring Criteria

Commonly used attributes:

- Trust and collaboration readiness: internal, partners, early-adopter customers.
- Business criticality: non-critical workloads first, critical workloads later.
- Technical configuration: OS, client version, database type, plugins, or integrations.
- Geography/infrastructure: region, site, cluster, zone, or network segment.
- Size and load: small tenants first, high-load tenants later, provided small groups remain representative.
- Data characteristics: workflow type, transaction type, data state, or complexity level.

Do not pick rings merely because the first group is convenient to reach. Include groups capable of exposing critical risks in the plan, even if they do not enter the very first ring.

### 8.2. Setting Transition Criteria

Each ring requires:

1. Member list or membership resolution rules.
2. Deployed version and configuration.
3. Observation window long enough to cover relevant behavior.
4. Technical and business metrics alongside guardrails.
5. Promotion criteria for advancing to the next ring.
6. Hold, ring removal, or rollback conditions.
7. Monitoring owner and authorized decision-maker.

Example planning table:

| Ring | Scope | Observation Window | Promotion Criteria |
| --- | --- | --- | --- |
| 0 | Internal staff | One smoke and core-flow cycle | Zero critical errors; logs/metrics and support channels working |
| 1 | 5 partner tenants | At least one relevant business cycle | Zero SLO breaches; data and integrations accurate |
| 2 | 20 representative tenants | Across peak hours or required batch cycles | Per-tenant-type metrics stable; no widespread config bugs |
| 3 | 50% of remaining tenants | Predefined window | Capacity and dependencies sufficient; no critical cohort impacted |
| 4 | All tenants | Post-expansion | Rollout complete, post-deploy monitoring, and release closure |

Tenant counts and durations are illustrative. Choose quantities based on diversity, traffic, and time needed to observe business behavior.

## 9. Keeping Membership and Routing Consistent

With Rings, a user or tenant should remain in the same ring throughout a rollout unless deliberately reassigned. If membership flips per request, users see inconsistent behavior and analytical data gets mixed.

Ways to determine membership:

- Controlled allowlist/denylist for internal or early-adopter rings.
- Tenant/user attributes stored in the rollout management system.
- Stable ID hashing for reproducible percentage cohort assignment when random allocation is needed.
- Device/site/cluster labels or metadata in fleet management systems.
- Versioned, audited feature flag targeting rules.

Never use a client-sent header as the sole source of trust to grant access to a privileged ring. Membership must be resolved from server-side identity or metadata.

When moving a tenant from one ring to another, log the timestamp and version. If the tenant has active sessions, jobs, or long-running transactions, define how to drain or handle them so a workflow started on v1 does not continue incompatibly on v2.

## 10. Implementing Rings on Kubernetes or Cloud

Kubernetes has no built-in Deployment strategy named `Ring`. Rings are typically orchestrated by CI/CD or GitOps combining namespaces/clusters, labels, feature flags, and routing. You must define membership, promotion order, and stop conditions in your pipeline or rollout system.

### 10.1. Rings by Namespace or Cluster

For a multi-cluster service, pipelines can deploy the exact same image digest sequentially to `ring-0`, `ring-1`, and `ring-2`. Each cluster/namespace may carry environment-specific configs, while the artifact stays pinned to avoid deploying different binaries across rings.

Example metadata config for a Ring 0 Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: ring-0
  labels:
    app: checkout
    rollout-ring: ring-0
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
      rollout-ring: ring-0
  template:
    metadata:
      labels:
        app: checkout
        rollout-ring: ring-0
        version: v42
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_IMMUTABLE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Labels aid querying and workload management, but **labels alone do not restrict traffic**. Configure the Service/Gateway or routing layer so Ring 0 traffic reaches only the intended backend. When deploying Ring 1, reuse the verified image digest and update target cluster/namespace per plan.

### 10.2. Tenant-Based Rings via Feature Flags

In multi-tenant SaaS, all tenants can share a Deployment while feature flags govern which tenants receive the new behavior. Example:

```yaml
key: checkout.release-v42
type: release
owner: checkout-service-team
default_value: false
targeting:
  ring-0:
    tenant_ids: [internal-demo, qa-tenant]
  ring-1:
    tenant_ids: [partner-101, partner-205]
  ring-2:
    segment: representative-tenants
```

This is illustrative metadata, not a universal schema across flag providers. Ensure tenant IDs are verified server-side, targeting is audited, assignments remain stable, and a global kill switch exists for the release flag. If the flag provider is unreachable, fallback must follow a predefined policy.

### 10.3. Percentage Canary Inside a Ring

If Ring 1 contains a selected group of tenants, the Gateway can send a slice of requests from that specific group to v2—for instance, 10% of Ring 1 requests to v2 and 90% to v1. Once guardrails pass, ramp to 50% then 100% within Ring 1 before introducing Ring 2.

This hybrid controls both stable group membership and traffic volume hitting the new version. Measure:

- Actual percentage of tenants in the ring.
- Actual percentage of ring requests handled by v2.
- Errors/latency by ring and version.
- Impact on system-wide shared dependencies.

## 11. Example Weighted Canary Routing on Kubernetes

A standard Kubernetes Service balances requests across selected endpoints, but lacks general weighted HTTP routing across two Deployments. Use a Gateway API implementation, Ingress controller, service mesh, or cloud load balancer supporting weights.

Conceptual Gateway API `HTTPRoute` example routing 95% traffic to v1 and 5% to v2:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: demo
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-v1
          port: 80
          weight: 95
        - name: checkout-v2
          port: 80
          weight: 5
```

This is a weighted routing example, not a complete ring config. To scope it to a ring, add match rules on hostname, verified headers/identity, or a dedicated Gateway for that ring. Confirm your Gateway controller supports the fields and behavior; inspect actual request counts, because connection reuse, retries, and session affinity can skew observed shares away from configured weights.

## 12. Observation and Promotion Criteria

Do not promote simply because the current ring or small Canary reported zero errors. Verify observability data is fresh, sample sizes are sufficient, and the tested group's traits are covered.

| Signal Group | Indicators | Usage |
| --- | --- | --- |
| Release health | Ready replicas, restarts, OOM, startup/readiness failures | Confirm new workloads run cleanly |
| Reliability | 5xx, timeouts, retries, crashes | Catch application errors |
| Performance | p50/p95/p99, throughput, CPU/memory, throttling | Check load and latency |
| Dependency | DB connections/locks/queries, caches, queues, external APIs | Catch shared impacts beyond the cohort |
| Business | Successful orders, payments, data discrepancies, workflow completion | Verify business correctness |
| Cohort | Ring ID, tenant/region/device type, version | Spot group-specific defects |
| Data quality | Freshness, sample count, missing series, routing share | Ensure decisions rest on valid data |

With Rings, compare the current ring against an appropriate baseline and already-released rings. With percentage Canary, split v1/v2 metrics and verify actual traffic share. In both approaches, monitor v1 as well because the old version can be degraded by shared databases, caches, or dependencies.

### 12.1. Promotion Criteria

Before advancing a ring or raising weights, confirm:

- Image digest, config, and cohort scope match expectations.
- Duration and sample count cover critical flows.
- Zero critical guardrail violations.
- Business and data metrics show no unexplained discrepancies.
- Shared dependencies retain sufficient capacity.
- No critical cohort's errors are masked by aggregate metrics.
- An owner is accountable and rollback is ready.

If data is missing or contradictory, hold the stage and investigate; never treat "no errors seen" as safety proof when telemetry is broken.

## 13. Risks and Limitations of Ring Deployment

### 13.1. Initial Ring Fails to Represent Later Groups

Internal staff may use fewer features, hold higher permissions, or have cleaner data than customers. A green internal ring does not guarantee complex integrations will succeed. Choose rings by risk and diversity, not convenience alone.

### 13.2. Incorrect or Unintended Membership Changes

If a tenant is misassigned or membership flips mid-flight, unapproved groups may receive new code. Validate rules, audit changes, and verify live routing per tenant/user.

### 13.3. Shared Data and Dependencies

Small rings do not isolate database migrations, shared cache namespaces, queue consumers, or external API quotas. An action from Ring 0 can break Ring 3. Verify two-way compatibility between old and new versions and guard write paths.

### 13.4. Extended Rollout Duration

If each ring must observe a long business cycle, rollouts stretch out. Account for elapsed time, cost of maintaining multiple versions, config drift risk, and support windows. Never shorten observation windows when bugs have long detection latency such as batch jobs, reconciliation, or queues.

### 13.5. Misleading Canary Percentages

Request share does not equal user, tenant, or transaction share. If requests from a single user hit both v1 and v2, outcomes may become inconsistent. Use sticky routing or stable cohorts when business logic requires it, and measure actual exposure.

## 14. Rollback by Ring and by Canary Weight

### 14.1. Ring-Based Rollback

When an error occurs in the current ring:

1. Halt promotion to the next ring.
2. Identify the affected ring scope and start time.
3. Revert that cohort/ring to the stable version or turn off its feature flag.
4. Verify live membership/routing has reverted properly.
5. Inspect data, queues, caches, and side effects created by the new version.
6. Resume other rings only after understanding fault scope and proving they are unaffected.

Not all rings need rollback if the defect is confined to one cohort and others remain unaffected. However, if the fault involves databases/schemas or shared dependencies, assess system-wide impact before keeping other rings running.

### 14.2. Percentage Canary Rollback

With weighted routing, drop v2 weight to 0 or a safe predefined threshold. Confirm the gateway stops sending new requests to v2, while still checking in-flight requests and workers. If v2 wrote data, v1 must remain compatible with those writes, or forward-fix/compensation is needed.

### 14.3. Combined Rollback

When using Ring + Canary, halt expansion on both axes: stop adding tenants to new rings and stop raising v2 weight inside the active ring. Drop v2 weight to 0 inside the active ring, keep unexposed rings on v1, and remediate data and dependencies.

Routing rollback does not undo migrations, events, caches, payments, or external tasks. Runbooks must address workloads, traffic, and data together.

## 15. Practice Lab: Releasing Checkout Across Rings

A SaaS platform has 120 tenants. `checkout-api` v42 updates shipping fee calculation and upgrades an address-parsing library. Tenants have varied tax configs, addresses, and payment integrations. The Gateway supports weighted routing; the feature flag provider supports targeting by tenant ID. All tenants share one database.

Build a rollout plan:

1. Partition tenants into rings by risk level and config diversity.
2. Decide whether Ring 0 includes internal staff or test tenants; explain representativeness limits.
3. Decide whether to use percentage Canary inside each ring.
4. Define release, business, and dependency metrics to monitor.
5. Verify v41 can read data v42 might write; identify shared migrations/caches/events.
6. Define promote, hold, and rollback conditions for each ring.
7. Write how to verify live membership and routing per tenant.
8. Handle a scenario where Ring 1 is stable but Ring 2 fails with one integration type.
9. Handle a scenario where v42 increases database locks, impacting tenants not yet in the ring.

### Reference Solution Approach

You can define Ring 0 as internal staff and QA tenants; Ring 1 as several partner tenants with simple configs; Ring 2 as representative tenants with varied tax/address setups; Ring 3 as the remaining group; and Ring 4 as all tenants. Choose exact counts based on traffic and support capacity.

Inside each ring, you can route a portion of requests to v42 first—such as 10%, then 50%, then 100% once guardrails pass. Keep tenant membership stable and ensure requests within the same workflow do not split across versions unintentionally. Monitor 5xx, p95/p99, checkout completion rate, fee discrepancies, payment errors, database locks/connections, and errors by integration type.

If Ring 2 fails on a specific integration, halt Ring 3 promotion, isolate the failing cohort, roll back affected tenants, or disable the flag for that integration. If database locks rise and hit un-upgraded tenants, that is a shared impact: halt the entire rollout, throttle or stop locking jobs, and resolve database contention before proceeding. Never assume un-upgraded rings cannot be affected.

## 16. Checklist Before Choosing Ring or Canary

- [ ] Rollout unit defined: tenant, user, device, region, cluster, or request.
- [ ] Ring partitioning criteria tied to risk and diversity.
- [ ] Membership is stable, verified, and audited.
- [ ] Tenant/user share distinguished from request/traffic share.
- [ ] Sticky sessions, long-lived connections, retries, and multi-step workflows checked.
- [ ] Routing layer confirmed to support the intended rollout mechanism.
- [ ] Data compatibility verified between old and new versions during overlap.
- [ ] Metrics split by ring, version, cohort, and shared dependencies.
- [ ] Minimum samples/observation windows tailored to each group.
- [ ] Clear promote, hold, and rollback conditions per stage.
- [ ] Mechanism exists to halt expansion and revert traffic/cohorts to stable.
- [ ] Side effects and post-rollback data remediation procedures defined.

Ring deployment structures releases by groups with explicit membership and ordering; traffic-percentage Canary controls request volume reaching the new version. Rings fit when you need validation across distinct tenants, devices, regions, or clusters. Percentage Canary fits when ramping load gradually on a new version with solid routing and telemetry. When you need both targeted user groups and controlled load within those groups, combine both approaches. In every case, expansion decisions must rest on health, business data, compatibility, and shared dependency impact.
