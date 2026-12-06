# Partitioning by Tenant, Customer Segment, or Operational Cluster

## 1. Why Deploy by Rings?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk levels. Those strategies describe how versions are replaced and how traffic shifts. Ring deployment adds another control dimension: **choosing which customer groups or operational scopes are exposed to the new version first**.

Instead of opening a release to all users simultaneously, the team divides targets into rings with clear boundaries. The initial ring has a small, easily observable, and easily supportable scope. Only when the new version satisfies health, performance, correctness, and business outcome criteria does the team expand to the next ring.

A ring can be defined by:

- **Tenant or organization:** an enterprise customer, organizational account, or workspace group.
- **Customer segment:** groups by size, service tier, industry, usage level, or readiness to participate in trials.
- **Operational cluster:** a Kubernetes cluster, namespace, region, cell, node group, or an infrastructure domain with operational boundaries.
- **Multi-dimensional combination:** for example, a group of trial tenants in a specific region first, then expanding to tenants in the same segment across other regions.

Ring deployment helps limit impact scope, verify compatibility across diverse customer types, and detect issues per operational domain. However, partitioning is only effective when the system routes rings accurately, telemetry distinguishes rings, and the team has explicit rules to promote, pause, or roll back.

After this lesson, learners will be able to:

1. Distinguish rings by tenant, customer segment, and operational cluster.
2. Select ring construction criteria based on risk, representativeness, load level, and supportability.
3. Design an expansion order from internal groups to broader scope.
4. Route requests by tenant or cohort using trusted identity.
5. Distinguish ring control at the application, gateway, cluster, and infrastructure layers.
6. Monitor per-ring metrics alongside system-wide metrics.
7. Manage shared data, sessions, queues, and dependencies when rings run different versions.
8. Plan pauses, rollbacks, and rehearse reverting a ring to the stable version.

## 2. What Is a Ring and How Does It Differ from Canary?

A ring is a predefined target group or infrastructure domain with its own release policy and observation criteria. For example:

- Ring 0: internal employees and test accounts.
- Ring 1: selected tenants that agreed to join a preview program.
- Ring 2: small tenants or customer groups with standard configurations.
- Ring 3: large tenants with high load or complex business workflows.
- Ring 4: the remainder of the population.

Rings do not have to be equal in size. Teams can select rings by risk level or representativeness instead of taking a flat percentage.

**Canary** typically emphasizes routing a portion of traffic or a subset of instances to the new version to observe errors and performance. **Ring deployment** emphasizes the ordered expansion across defined groups, such as tenants, customer segments, or clusters. Both can be combined: a tenant ring is directed into a canary backend, and only after passing guardrails is the whole ring moved to the new version.

| Aspect | Canary | Ring Deployment |
|---|---|---|
| Scope selection | Percentage of requests, Pods, instances, or a cohort | Group of tenants, segments, clusters, or operational domains |
| Observation unit | Usually request/instance/version | Ring and individual entities within the ring |
| Primary goal | Detect regressions while opening a slice of traffic | Ordered expansion across bounded groups with known traits |
| How scope increases | Increase weight or instance count | Promote the next ring after the prior ring passes criteria |
| Combination | Can serve as the routing mechanism inside a ring | Can use Canary, Blue-Green, or Rolling Update within a ring |

Rings do not replace Pod update strategies. A cluster ring can use Rolling Update; a tenant ring can be routed to a Blue-Green backend; a segment-based ring can toggle a feature flag. Distinguish **which user scope is exposed** from **the mechanism replacing versions on infrastructure**.

## 3. Choosing How to Partition Rings

There is no single right way to partition rings for every system. The design must reflect customer structure, real-world load, data architecture, and operational capacity.

### 3.1. Tenant-Based Rings

A tenant is a customer unit or organization with data, configurations, and users belonging to the same administrative domain. Tenant-based rings fit well when:

- Users within the same organization share data or workflows.
- A change must be enabled consistently for all members of a tenant.
- Requests can be routed by verified tenant ID.
- Errors, latency, and business outcomes can be measured per tenant.
- The number of tenants enabled in each stage can be bounded.

For example, a SaaS product has 500 tenants. The first ring has 3 internal tenants; the next has 10 preview tenants; the following includes a group of small tenants with standard configurations; then expansion proceeds to high-load tenants and finally the rest.

Do not select tenants merely by account creation order. Long-standing tenants may use legacy APIs; large tenants may have unique data shapes; new tenants may not have activated enough features. Select groups purposefully to test both common cases and risky scenarios.

### 3.2. Customer-Segment Rings

Segmentation helps select entities with similar behaviors or requirements. Segment dimensions may include:

| Segment Dimension | Examples | Deployment Benefit |
|---|---|---|
| Size | Small, medium, enterprise | Uncover load limits and large-dataset issues |
| Service tier | Free, Standard, Premium | Validate entitlements and feature gating |
| Usage level | Low, medium, high traffic | Evaluate performance across load tiers |
| Configuration complexity | Default, customized, integrations-heavy | Catch config and integration compatibility bugs |
| Geography | A region or market | Verify latency, data, and local dependencies |
| Industry vertical | Retail, logistics, finance | Validate specialized workflows and business rules |

Avoid combining too many attributes into an overly complex segment where it becomes hard to understand why a tenant belongs to a given ring. Pick key dimensions and record classification rationale. Segments should be derived from trusted data and have an owner.

### 3.3. Operational-Cluster Rings

For distributed infrastructure, a ring can be a cluster, region, cell, or workload group. For example:

- Ring 0: staging or an internal cluster.
- Ring 1: one production cluster with low load and strong recovery capability.
- Ring 2: remaining clusters in the same region.
- Ring 3: second region.
- Ring 4: all regions or the entire fleet.

This approach fits changes involving Kubernetes versions, node images, CNI, service mesh, ingress controllers, storage drivers, or platform configurations. Cluster selection must account for representativeness: a lightly loaded cluster may miss issues that occur under high concurrency; a cluster with different node types may expose CPU architecture or driver bugs.

### 3.4. Combining Rings Across Multiple Dimensions

Tenants and clusters can be combined—for example, enabling a group of preview tenants inside a single production cluster first. This bounds the blast radius along both dimensions, though it increases routing and analysis complexity.

Each entity must have one deterministic ring assignment at release time. If a tenant migrates clusters or changes service tiers during a rollout, the system must know which policy applies and how to preserve consistency during the release window.

## 4. Designing Ring Order and Member Selection Criteria

### 4.1. Increasing Gradually by Risk and Representativeness

An illustrative sequence:

| Ring | Members | Testing Purpose | Promotion Criteria |
|---|---|---|---|
| 0 – Internal | Staff, test accounts | Smoke tests, access control, basic flows | No critical errors; telemetry working |
| 1 – Preview | Opt-in tenants | Real behavior, common integrations | Technical and business guardrails pass |
| 2 – Standard | Small/medium tenants with common configs | Representative load and behavior | Sufficient samples, no per-segment regressions |
| 3 – Complex | Large tenants or heavy integrations | Capacity, large datasets, specialized flows | Evidence covering high-risk scenarios |
| 4 – General | Remaining population | Complete release | Prior rings pass and system-wide capacity is sufficient |

Order can vary. If a change specifically impacts large tenants, test a representative high-load tenant in a controlled environment before broad expansion. If a change only touches a Premium-tier feature, there is no need to include Free-tier accounts in that test ring.

### 4.2. Do Not Use Tenant Count as the Sole Proxy for Blast Radius

10 small tenants may generate less traffic than one enterprise tenant. Conversely, one large tenant may dominate database or queue load. Therefore, measure at least:

- Tenant count.
- Requests/s and concurrency.
- Share of transactions or background jobs.
- Data volume and growth rate.
- Usage of shared dependencies.
- Tenant criticality and recoverability.

You can cap both tenant count and traffic share per ring. For example, the preview ring holds at most 10 tenants and must not exceed 5% of production requests. These caps must be grounded in actual measurements.

### 4.3. Select Groups with Supportability

Early rings need contact channels, bug-reporting procedures, and accountable owners. For external customers, ensure preview agreements or appropriate notices are in place. Avoid selecting a business-critical tenant unable to coordinate testing if the risk of the change is still unclear.

A ring membership list should record:

- Tenant/customer ID or cluster ID.
- Segment and selection rationale.
- Operations owner and product owner (if applicable).
- Current version and target version.
- Opt-in/eligibility status.
- Start date, expiration date, or ring exit criteria.
- Approved exceptions.

Do not store personal data or secrets in ring configuration files unless necessary.

## 5. Routing Requests by Tenant Ring

### 5.1. Tenant Identity Must Come from a Trusted Source

To route by tenant ring, the gateway or service must know the request's tenant. Tenant ID should come from verified identity, validated tokens, server-side sessions, or context issued by a trusted layer.

Never trust a client-supplied header like `X-Tenant-ID` unless the gateway verifies it. If clients can alter tenant IDs or ring headers, they could access unauthorized data or features. Tenant identification and authorization checks must occur before using the ring for routing.

A typical flow:

1. Client sends request and authentication credentials.
2. Gateway validates token/session.
3. Gateway resolves the tenant belonging to the authorized identity.
4. Ring policy service looks up which ring the tenant belongs to for the specific release.
5. Router selects the corresponding backend/version.
6. Tenant, ring, and release context are propagated downstream via a trusted mechanism.
7. Logs/metrics record ring and release for analysis.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Gateway authenticates"]
    B --> C["Extract tenant from verified identity"]
    C --> D["Look up ring policy by release"]
    D --> E{"Ring promoted?"}
    E -->|No| F["Stable backend"]
    E -->|Yes| G["Candidate backend"]
    F --> H["Service processes and logs telemetry"]
    G --> H
    H --> I["Metrics/logs by tenant, ring, release"]
~~~

### 5.2. Ring Policy Must Remain Stable Within a Release

If a tenant switches rings repeatedly between requests, users may experience inconsistent behavior. For instance, a read request hits stable while a write request hits candidate; the two versions might handle schemas or caches differently.

Within a release, store a stable tenant → ring/variant mapping. Each request looks up the same decision or uses a signed/internally propagated context. Membership changes should be controlled operations with audit logs and explicit effective times.

When a tenant is promoted, determine:

- When the new ring takes effect.
- How in-flight requests on the old backend are drained.
- Whether sessions or long-lived connections remain on the old backend.
- Which version produced existing queue messages.
- Whether downstream services receive the same release context.

### 5.3. Do Not Use Kubernetes Labels as an Authorization Mechanism

Labels like `track: stable`, `track: candidate`, or `ring: preview` are useful for selecting Pods and observing workloads. They are not a tenant data-protection mechanism. Authorization must still be enforced inside the application or a trusted policy layer.

Kubernetes Service selectors can pick Pods by label, but selectors cannot inspect tenant context in HTTP requests. Routing specific tenants to stable or candidate requires an L7 gateway, service mesh, tenant-aware router, or appropriate application logic.

## 6. Kubernetes Example: Separating Stable and Candidate Backends

Two Deployments can run in parallel, each labeled by track:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-stable
spec:
  replicas: 4
  selector:
    matchLabels:
      app: billing
      track: stable
  template:
    metadata:
      labels:
        app: billing
        track: stable
        app.kubernetes.io/version: "3.8.1"
    spec:
      containers:
        - name: app
          image: registry.example.com/billing@sha256:STABLE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-candidate
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing
      track: candidate
  template:
    metadata:
      labels:
        app: billing
        track: candidate
        app.kubernetes.io/version: "3.9.0"
    spec:
      containers:
        - name: app
          image: registry.example.com/billing@sha256:CANDIDATE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Replace `STABLE_DIGEST` and `CANDIDATE_DIGEST` with full tested digests. Both Deployments have distinct selectors so Pods are not mismatched across tracks.

Create a separate Service for each track:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: billing-stable
spec:
  selector:
    app: billing
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: billing-candidate
spec:
  selector:
    app: billing
    track: candidate
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The gateway or tenant-aware router selects the appropriate Service per ring policy. The tenant routing config depends on the controller/gateway used, because a plain Kubernetes Service cannot pick backends by tenant.

Illustrative routing decision pseudocode:

~~~text
identity = authenticate(request)
tenant = authorized_tenant(identity, request)
ring = ring_policy.lookup(release_id, tenant.id)

if ring in promoted_rings:
    upstream = billing_candidate
else:
    upstream = billing_stable

forward(request, upstream, trusted_context={
    tenant_id: tenant.id,
    ring: ring,
    release_id: release_id
})
~~~

This is illustrative logic, not a configuration directly applicable to every gateway. In real implementations, verify that the context is created post-authentication, cannot be spoofed by clients, and propagates consistently across services.

## 7. Rings by Operational Cluster and Region

### 7.1. Choosing a Representative Cluster

When releasing platform or workload changes by cluster, rings are typically based on:

- Kubernetes version and control plane configuration.
- Node OS, CPU architecture, instance type.
- CNI, CSI, ingress, service mesh, and runtime.
- Region, availability zone, and network topology.
- Load level, namespace count, and workload count.
- Criticality of services running on the cluster.

The first ring should have strong observability and adequately represent remaining clusters. A tiny staging cluster might not reflect production conntrack limits, IP allocation, or load. Test near-production conditions within a recoverable scope.

### 7.2. Cluster Rings Differ from Tenant Rings

If tenants are pinned to a fixed cluster, you can open one cluster first and then the next. However, if a tenant can be served by multiple clusters, assigning rings by cluster does not guarantee all requests for that tenant hit the same version.

Choose one of two models:

- **Cluster-pinned:** tenants are bound to a single cluster during the release; routing and data remain consistent per cluster.
- **Tenant-aware routing across clusters:** routers look up the tenant ring and select clusters/backends by policy; sessions, failover, and cross-region data must be handled.

Do not assume DNS or geo-routing keeps a tenant in the same ring. DNS caching, failover, and client connections can send requests to a different cluster. If pinning is needed, use stateful routing or explicit mappings.

### 7.3. Region Rollout

When expanding by region, observe differences in:

- Latency between clients and regions.
- Database replication lag.
- Data residency and storage policies.
- Regional external service dependencies.
- Failover capability and spare capacity.
- Sync load when shifting traffic.

Do not promote the next region merely because the first region ran stably if the subsequent region differs significantly in topology, data, or dependencies.

## 8. Measuring Health and Outcomes per Ring

A system-wide aggregated dashboard can hide bugs occurring only in a small ring. Maintain both per-ring and global views.

### 8.1. Technical Metrics

| Category | Metrics | Question |
|---|---|---|
| Reliability | 4xx/5xx, timeouts, request success rate | Does the candidate ring have higher errors than stable? |
| Latency | p50/p95/p99 by route | Which customer groups are experiencing slower responses? |
| Capacity | CPU, memory, throttling, connection pools | Is the new ring overloading dependencies? |
| Database | Query latency, locks, connection saturation | Are large tenants generating abnormal load? |
| Queue | Lag, retries, dead-letter | Are background jobs for the ring backing up? |
| Pod health | Readiness, restarts, OOM, pending | Is the candidate stable in the cluster? |
| Routing | Request count by ring/backend/version | Are requests reaching the right ring? |

### 8.2. Business Metrics

Depending on the module, track:

- Successful transaction creation or processing rate.
- Percentage of tasks completed within SLA.
- Order cancellation, refund, or reprocessing rates.
- Per-tenant integration error rate.
- Support requests or complaints by ring.
- Data completeness and accuracy.

Metrics need consistent definitions and denominators. Comparing the error rate of a 3-tenant ring against a 300-tenant ring without accounting for request volume can be misleading.

### 8.3. Per-Ring Baselines

Enterprise tenants typically have different traffic and configurations from small tenants. Do not directly compare p95 between two rings if request mixes differ. Compare:

- Candidate against stable within the same tenant or same segment.
- Pre- and post-release within the same cluster and time window.
- Same route types, workloads, and load levels.
- System-wide aggregates to catch impacts on shared dependencies.

When a small ring has few samples, combine qualitative checks, business flow verification, and extended observation rather than drawing conclusions from a tiny denominator.

### 8.4. Guardrails and Promotion Decisions

A ring should only be promoted when all mandatory conditions pass. For example:

~~~text
PROMOTE next ring when:
  - Candidate is Ready with sufficient capacity
  - Requests are routed to the correct tenant/ring
  - Error rate and latency are within limits
  - Zero data or authorization errors
  - Queue/database/shared dependencies are stable
  - Sufficient samples or required business flows completed
  - Ring owner confirms no unresolved issues

PAUSE when:
  - Telemetry is missing or routing is unverified
  - Insufficient samples
  - Unexplained anomalous signals

ROLLBACK current ring when:
  - Hard guardrails are violated
  - Severe data, security, or business error occurs
  - Candidate cannot recover within the defined deadline
~~~

Do not auto-promote just because a timeout elapsed. If observability is down, the safe state is pause until evidence is available.

## 9. Managing Data and Dependencies Across Mixed-Version Rings

### 9.1. Shared Databases

If stable and candidate access the same database, migrations must be compatible with both versions throughout the mixed-version period.

Use expand–migrate–contract:

1. **Expand:** add new schema structures in a way the old version continues working.
2. **Migrate:** backfill data and verify.
3. **Rollout:** open candidate by ring while maintaining schema compatibility.
4. **Contract:** remove old structures only after all rings have transitioned and the rollback window has ended.

If each tenant has a dedicated database, migrations can run per tenant ring, but you must track schema versions per tenant and handle lagging tenants or failed migrations. If multiple tenants share a database, never assume you can roll back schema for one tenant without impacting others.

### 9.2. Caches and Sessions

Cache keys, session formats, and cookies may differ across versions. During a ring rollout window:

- Maintain a session format understood by both stable and candidate.
- Version cache keys if cache schemas change.
- Do not switch a tenant's ring mid-workflow if state is not synchronized.
- Determine whether session affinity keeps users on the old backend.
- Check cache invalidation and stale data after rollback.

### 9.3. Queues and Background Workers

Web requests may be routed by tenant ring while messages are processed later by workers in another cluster. If a candidate producer emits messages in a new schema that a stable consumer cannot parse, errors will surface outside the request path.

Attach tenant, schema version, and release context to messages per a defined contract. Consumers must validate permissions and process idempotently. When only one version may execute side effects for a tenant, establish an explicit policy or fencing mechanism to prevent two workers from double-processing.

### 9.4. Preventing Cross-Tenant Data Leaks

Ring routing must never replace tenant isolation. Every query, cache key, object storage path, and message handler must still enforce tenant scope. A routing misconfiguration might send a request to candidate, but must never alter tenant authorization.

Testing should cover:

- Tenant A cannot read Tenant B's data.
- Spoofed tenant headers are rejected or overwritten by the trusted gateway.
- Caches do not share keys across tenants when data requires isolation.
- Background workers verify tenant context before executing side effects.
- Rollback does not lose tenant mappings or permissions.

## 10. Per-Ring Pause, Promote, and Rollback

### 10.1. Promoting Ring by Ring

A promotion should be an auditable operation:

1. Confirm the current ring passes guardrails.
2. Check capacity for the next ring.
3. Confirm the member list and exceptions.
4. Update policy or routes for the release.
5. Verify live requests reach the target backend.
6. Monitor metrics and business flows.
7. Record timestamp, approver, and outcome.

Do not open multiple rings simultaneously without proof that the rings are independent and shared dependencies have headroom.

### 10.2. Roll Back One Ring or the Whole Release?

A ring-scoped rollback is possible when:

- The ring is routed independently.
- The stable version remains compatible with data written by candidate.
- Shared dependencies are not impacted in a way that spreads to other rings.
- Workers and side effects are properly scoped to the ring.

If the fault lies in a database migration, shared service, authorization, or global configuration, rolling back a single ring may be insufficient. Assess impact scope and consider a full release rollback or roll-forward.

### 10.3. Tenant Ring Rollback Runbook

| Step | Action | Evidence |
|---|---|---|
| 1 | Pause promotion to the next ring | Release policy stops expanding scope |
| 2 | Identify affected tenant/ring/version | Ring mapping and release ID |
| 3 | Verify stable is healthy and data-compatible | Health checks, schema, sessions, and queues |
| 4 | Revert affected tenants to stable | Routing policy updated |
| 5 | Verify new requests hit stable | Access logs/versions and synthetic requests |
| 6 | Drain candidate and related workers | Active requests/streams/queues finished |
| 7 | Verify business flows and data | Transactions, records, and recovered metrics |
| 8 | Document root cause, timestamps, and decision | Incident/release record |

If a tenant has in-flight requests or long-lived connections, updating routes does not immediately migrate existing connections. Drain according to protocol and timeouts. Do not delete the candidate immediately after flipping the mapping.

## 11. Example Ring Plan for a SaaS Service

Suppose the billing service has 500 tenants. Version 3.9.0 changes invoice calculation and needs validation across tenants with differing tax configs, integrations, and transaction volumes.

An illustrative plan:

| Ring | Members | Limits | Goal |
|---|---|---|---|
| 0 | Staff and sandbox tenants | Zero real transactions | Verify logic and telemetry |
| 1 | 3 opt-in preview tenants | Max 1% requests | Validate real flows with approved data |
| 2 | 15 small standard-config tenants | Max 5% requests | Confirm common behavior and load |
| 3 | 5 large/enterprise tenants | Max 15% requests | Validate load, integrations, and large data |
| 4 | Remaining tenants | Increase in batches | Expand scope after earlier rings pass |

Numbers are illustrative. Ring 3 has 5 tenants yet could generate the bulk of transactions; enforce traffic caps and monitor capacity rather than counting tenants alone. If billing runs monthly batch cycles, observe at least one relevant business cycle or use test data reproducing the cycle before promoting.

The plan must also verify that stable and candidate can both read/write the invoice schema. If candidate writes a new field that stable does not understand, rolling back Ring 3 may fail. Migrations must expand compatibly before live tenants are switched.

## 12. Practice Lab: Designing and Promoting Rings

### Objective

Design a ring deployment workflow for a multi-tenant SaaS service, then deploy the candidate ring by ring in a test namespace or cloud sandbox. Learners must demonstrate accurate group routing, per-ring metric collection, and rollback rehearsal.

### Preparation

- One stable service and one candidate with distinct release IDs/digests.
- A list of simulated tenants with segment attributes and load levels.
- A ring policy mapping tenant → ring for the specific release.
- A gateway or router capable of routing via trusted tenant context.
- Separate stable/candidate Services.
- A dashboard with metrics by ring, version, tenant segment, and dependency.
- Compatible database/session/message contracts across both versions.
- Promote, pause, and rollback runbooks.

### Steps

1. Create 20 simulated tenants: small, medium, enterprise, and custom-integration tenants.
2. Define attributes and rationale for assigning each tenant to Ring 0, 1, 2, or 3.
3. Create a ring policy with release ID, owner, member limits, traffic caps, and status.
4. Verify tenant ID is derived from authenticated identity; send a spoofed tenant header and confirm it is rejected/overwritten.
5. Deploy stable and candidate using separate digests; confirm readiness and capacity.
6. Configure the router to send Ring 0 to candidate and other rings to stable.
7. Send requests from tenants in each ring; record response versions and routing decisions.
8. Monitor error rate, latency, database/queue usage, and business metrics by ring.
9. Promote Ring 1 after passing guardrails; verify mapping and live requests.
10. Inject a controlled error affecting only Ring 2; pause the next ring and decide to roll back.
11. Revert Ring 2 to stable; verify requests, sessions, data, and workers.
12. Confirm other rings are unaffected by the local rollback.
13. Summarize promotion times, convergence times, blast radius, and outcomes.

### Result Recording Table

| Ring | Tenant Count | Actual Traffic | Candidate Version | Error Rate | p95 Latency | DB/Queue Health | Decision |
|---|---:|---:|---|---:|---:|---|---|
| 0 – Internal |  |  |  |  |  |  |  |
| 1 – Preview |  |  |  |  |  |  |  |
| 2 – Standard |  |  |  |  |  |  |  |
| 3 – Complex |  |  |  |  |  |  |  |

### Analysis Questions

- Why might a 5-tenant ring generate more traffic than a 20-tenant ring?
- Where should tenant ID come from and why must client-sent headers not be trusted?
- When a tenant switches rings, how are sessions and in-flight requests handled?
- If tenants share a database, can rolling back one tenant affect other tenants?
- If one cluster ring performs well, does that prove other regions are safe?
- When should you roll back a single ring versus the entire release?
- How do you prove traffic is routed to the right ring rather than just inspecting policy config?
- How many samples and how long are needed to evaluate a low-traffic tenant?

### Completion Criteria

- Clear ring map and grouping rationale.
- Trusted tenant identity and auditable routing decisions.
- Requests verified hitting the right stable/candidate per ring.
- Per-ring and global metrics with analysis by actual traffic.
- Defined guardrails and promote/pause/rollback conditions.
- Rehearsed single-ring rollback with verified data/session/worker integrity.
- Explanation of limitations across tenant, segment, and cluster rings.

## 13. Pre-Promotion Checklist for the Next Ring

- [ ] Ring membership and classification criteria are defined.
- [ ] Owner, release ID, and effective time exist for each ring.
- [ ] Tenant identity is derived from an authenticated source.
- [ ] Clients cannot spoof tenant or ring headers.
- [ ] Routing is verifiable via live requests and logs.
- [ ] Candidate uses an approved artifact digest.
- [ ] Next ring has adequate capacity for actual requests/concurrency.
- [ ] Per-ring, per-version, and global metrics exist.
- [ ] Baselines compare matching segments and workload types.
- [ ] Database, cache, session, queue, and API compatibility hold across versions.
- [ ] Tenant isolation and authorization remain enforced in every service.
- [ ] Traffic caps and blast radius limits are set.
- [ ] Promote, pause, abort, and rollback conditions are defined.
- [ ] Ring-scoped rollback rehearsed and shared dependency impact assessed.
- [ ] Plan exists to retain stable/candidate and observability data throughout the rollback window.

## 14. Self-Assessment

Learners complete this lesson when they can choose how to partition rings by tenant, customer segment, or operational cluster based on risk and representativeness. Learners must describe how to define membership, route using trusted identity, monitor per-ring metrics, and expand conditionally.

**Mistakes to avoid:** equating tenant count with traffic share; trusting client-sent headers for tenant identity; using Kubernetes labels as authorization; promoting a lightly loaded cluster and assuming all regions are safe; ignoring workers and shared dependencies; or assuming selector rollback immediately switches open connections.

The final deliverable is a ring deployment plan with expansion order, clear membership, traffic limits, guardrails, routing evidence, and a rollback runbook. This enables teams to deliver new versions to customer groups or operational clusters in an observable, controlled, and explainable manner.
