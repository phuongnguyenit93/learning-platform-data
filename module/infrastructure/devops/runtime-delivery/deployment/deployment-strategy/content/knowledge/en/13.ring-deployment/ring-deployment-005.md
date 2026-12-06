# Setting Ring Transition Criteria and Inter-Ring Observation Windows

> **Chapter:** Ring Deployment  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** designing rings by target group or infrastructure boundary; defining promotion gates, sample sizes, observation windows, and rules for advancing, holding, or rolling back; applying on Kubernetes and cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain ring deployment and distinguish rings from purely request-percentage-based Canary.
2. Design ring sequences from internal, pilot, and representative customer groups to broad scope.
3. Set transition conditions based on technical health, SLOs, business outcomes, data integrity, and rollback readiness.
4. Select observation windows with sufficient sample sizes covering representative usage cycles.
5. Handle the three outcomes PASS, FAIL, and INCONCLUSIVE consistently.
6. Organize per-ring promotion, pause, and rollback on Kubernetes or the cloud.
7. Retain evidence and decisions to audit, reproduce, and improve the release process.

## 2. What Is Ring Deployment?

**Ring deployment** is a method of releasing a new version across predefined target groups or scopes, called rings. A version is first delivered to a small ring, observed and evaluated, and only then expanded to the next ring.

An example plan:

- **Ring 0 – Internal:** authenticated engineers, QA, and internal users.
- **Ring 1 – Pilot:** selected tenants or customers who agreed to participate in testing.
- **Ring 2 – Early adopters:** a customer group with high diversity yet still bounded scope.
- **Ring 3 – Broad rollout:** majority of eligible targets.
- **Ring 4 – General availability:** all targets in the release scope.

Rings can be defined by tenant, account, user, region, cluster, device group, or environment. The core idea is that every ring has clear boundaries, entry conditions, observation methods, and advancement criteria.

```text
Build and test release
          |
          v
Ring 0: Internal
          |
      Health + gates
          |
        PASS?
        /   \
      Yes   Not met
      |       |
      v       v
Ring 1     Hold / fix / roll back
          |
      Health + gates
          |
        PASS?
          |
          v
Ring 2 -> Ring 3 -> Ring 4
          |
          v
Post-release monitoring
```

This diagram depicts sequential promotion. Some organizations allow independent rings to run in parallel, but dependencies, shared data, and safeguards preventing unapproved rings from receiving the new version must be explicitly defined.

Ring deployment helps limit impact scope and intentionally select verification groups. It does not guarantee safety on its own: if all rings share the same database, queue, or payment service, a failure in one ring can still impact the entire system.

## 3. Distinguishing Ring, Canary, Cohort, and Environment

These concepts are related but not identical.

| Concept | How Defined | Primary Purpose |
|---|---|---|
| Ring | A release stage/target group in a deployment plan | Expand scope across control gates |
| Canary | A portion of traffic or instances receiving the new version | Measure impact of the new version under real load |
| Cohort | A group of entities sharing an attribute or assignment | Analyze behavior and compare groups |
| Environment | Dev, staging, production environments | Test and operate at production-like levels |
| Region/cluster ring | A group of regions or infrastructure clusters | Limit infrastructure blast radius and test geographically |

A ring can use Canary internally. For example, Ring 1 contains 20 pilot tenants; within each tenant, 5% of requests route to the new version. After passing gates, Ring 1 can open to 100% of pilot tenants before bringing the release to Ring 2.

Do not equate "Ring 1" with "5% traffic." A tenant-based ring might represent only 2% of tenants yet generate 40% of traffic; a region-based ring might hold a massive share of data or transactions. Measure both entity share and actual load.

## 4. Designing Ring Structure

### 4.1. Start with Change Scope and Risk

Before creating rings, classify the change:

- UI or content changes with minimal side effects.
- Inter-service API or contract changes.
- Pricing, promotion, billing, or access-control logic changes.
- Database schema, event/message, or background worker changes.
- Runtime, network, ingress, storage, or shared infrastructure changes.

The broader the change's impact, the smaller and more isolated the first ring needs to be. However, a ring that is too small may not generate enough traffic or data for evaluation. Balance risk containment against observability.

### 4.2. Choosing Grouping Criteria

| Ring Unit | When Appropriate | What to Control |
|---|---|---|
| Internal staff | Early verification, fast feedback support | Does not represent customer load and behavior |
| Tenant/account | Multi-org SaaS, shared workflows | Size and traffic can vary wildly across tenants |
| User cohort | Individual features or UX experiments | A single user may belong to multiple tenants |
| Region | Geography-based infrastructure and traffic | Differences in latency, data residency, and dependencies |
| Cluster/cell | Isolate infrastructure blast radius | Must sync schemas/configs and prevent config drift |
| Device/client version | Mobile/web rollouts | Older clients may stay on legacy versions long-term |
| Internal service consumer | Releasing API/provider by consumer | Un-upgraded consumers may still call old contracts |

Choose a stable, traceable grouping key. For tenants, use canonical tenant IDs from the identity/authorization system; do not trust arbitrary client-sent headers. For regions, derive information from verified routing and infrastructure configs.

### 4.3. Rings Must Have Explicit Order and Entry Criteria

A ring definition should record:

- Ring name and objective.
- List/selector of eligible targets.
- Target version and configuration.
- Traffic percentage or instance count inside the ring.
- Accountable owner.
- Entry conditions.
- Metrics and observation duration.
- PASS/FAIL/INCONCLUSIVE conditions.
- Halt, rollback, and customer support procedures.
- Conditions for advancing to the next ring.

Avoid using a continuously mutating target list without snapshots or history. If a tenant is added to Ring 1 mid-rollout, you must know when it received the release and under which decision.

## 5. Designing Promotion Gates

A **promotion gate** is the set of conditions that must be met before allowing a release to move from the current ring to the next. Gates must be measurable, tied to the change's risks, and paired with explicit actions when unmet.

### 5.1. Workload Health Gates

Baseline conditions:

- New Pods/instances reach Ready and Available.
- No CrashLoopBackOff, OOMKilled, or abnormal restarts.
- Startup, readiness, and liveness probes behave as designed.
- Services, Gateways, Ingress, or load balancers route accurately to the ring.
- No critical configuration, secret, permission, or dependency connection errors.
- Replicas, endpoints, and capacity meet expected load.

Pods being in the Running state is not enough. Confirm Ready state, actual endpoint routing, and end-to-end user-path functionality.

### 5.2. SLO and Technical Metric Gates

| Category | Metrics | Question |
|---|---|---|
| Reliability | HTTP 5xx, timeouts, retries, failed requests | Does the new version increase errors? |
| Latency | p50, p95, p99 by endpoint | Are there SLO breaches or regressions? |
| Capacity | CPU, memory, throttling, connection pools | Is there headroom for the next ring? |
| Database | Query latency, locks, connections, replication lag | Does it introduce excessive load or data errors? |
| Queue | Backlog, consumer lag, retries, DLQ | Are workers keeping up and processing accurately? |
| Dependency | Downstream errors, timeouts, circuit breakers | Are failures cascading to other services? |
| Runtime | Restarts, GC, thread/connection saturation | Are there signs of degradation over time? |

Compare the new ring against the Stable baseline in the same time window and for the same request types. Looking only at system-wide metrics can mask bugs in a small ring.

### 5.3. Business and Data Gates

Healthy technical metrics do not guarantee correct business behavior. Define service-specific invariants:

- Order creation success rate does not drop outside bounds.
- No miscalculated prices, taxes, discounts, or payment totals.
- No duplicate transactions, lost orders, or incorrect inventory updates.
- No authorization violations or cross-tenant data leaks.
- Events emit with valid schemas and consumers process them properly.
- Retries do not duplicate side effects.
- Cross-system data reconciliation stays within allowed tolerances.

For severe defects such as incorrect monetary amounts or data exposure, a single confirmed case can be a hard stop even if average rates look low.

### 5.4. Compatibility Gates

Before transitioning rings, confirm:

- Old and new versions coexist cleanly during the mixed-version window.
- Database migrations are backward-compatible and do not drop old structures prematurely.
- API clients/service consumers in un-updated rings remain supported.
- New events/messages do not break old workers.
- Cache keys, sessions, and serialized data are compatible.
- Rolling back to the previous version can still read newly written data.

Rings only control who receives the release. They do not isolate data if rings share a database. If a data change is incompatible, use phased migrations or isolate data by tenant/cell.

### 5.5. Rollback Readiness Gates

Before promotion, verify:

- Can the current ring be routed back to the stable version?
- Does Stable have enough capacity to absorb the ring's traffic?
- Do the old image digest, manifest, and config version still exist?
- Are database schemas and events still compatible?
- Can feature flags be disabled or per-ring routes switched?
- Are on-call staff and owners available during the release window?

Do not expand scope without a verified recovery path.

## 6. Choosing Inter-Ring Observation Windows

The observation window is the time spent collecting data after applying the release to the current ring and before making a promotion decision. Do not choose it based solely on a fixed minute count.

Consider simultaneously:

1. **Duration:** long enough for startup bugs, timeouts, retries, or gradual degradation to appear.
2. **Sample size:** enough requests/transactions for meaningful comparison.
3. **Representativeness:** covering key traffic types, tenants, regions, or workflows.
4. **Business cycles:** covering async jobs, batches, settlements, or periodic tasks if impacted by the change.
5. **Data lag:** metrics, logs, and reconciliation may arrive with delay after requests complete.

### 6.1. Estimating Request Count in a Window

If total traffic is QPS, the ring receives traffic share `w`, and the observation window lasts `t` seconds:

```text
N_ring = QPS_total × w × t
```

For example, total traffic is 800 requests/second, the ring gets 2% of traffic, and observation lasts 10 minutes:

```text
N_ring = 800 × 0.02 × 600
       = 9,600 requests
```

This is expected request count, not independent sample count. Requests may correlate by user, session, tenant, or retry. If rings are tenant-based, count actual tenants and transactions in the ring rather than inferring solely from request share.

### 6.2. Observing Zero Errors Does Not Mean Zero Risk

With `n` independent requests and zero observed errors, the "rule of three" approximation for the 95% upper bound on error rate is about `3/n`. Zero errors in 300 requests still corresponds to an upper bound near 1%; reaching an upper bound near 0.1% requires roughly 3,000 error-free requests under simple assumptions.

This calculation provides only statistical intuition. Real traffic is rarely independent; errors can cluster around a single tenant, region, device type, or time period. Always stratify data and combine with business testing.

### 6.3. Observation Windows by Signal Type

| Signal | Reference Window | Notes |
|---|---|---|
| Startup/readiness/restarts | Immediately post-deploy and first few minutes | Catches startup failures |
| HTTP 5xx/timeouts | Until sufficient samples and representative load | Low traffic requires longer wait |
| p95/p99 latency | Sufficient requests per endpoint/transaction | Percentiles are unstable at low sample counts |
| DB/queue/dependencies | Aligned with processing time and retries | Issues may surface with delay |
| Payments/orders | By completed transaction count | Do not count raw HTTP requests alone |
| Batch/cron/settlement | Cover at least one relevant cycle | A few minutes may be insufficient |
| Memory leaks/saturation | Tens of minutes or longer depending on workload | Requires trend monitoring |
| Mobile/legacy clients | Aligned with client update and activity cycles | Users may keep old apps for days |

These benchmarks are guidelines. If a change touches a daily job, gather evidence from an actual cycle or representative replay/test before promoting.

### 6.4. Combining Time and Sample Thresholds

A ring must not promote just because a timer expired if sample counts remain too low. Conversely, hitting enough requests in 30 seconds does not prove a 20-minute workflow completes properly.

Define windows like:

- Minimum duration: e.g., 10 minutes.
- Minimum requests: e.g., 5,000 eligible requests.
- Minimum business transactions: e.g., 100 completed orders if metrics evaluate orders.
- Load coverage: at least one representative traffic period.
- Metric lag buffer: wait an additional measured interval for data completeness.

Evaluation occurs only when both duration and sample thresholds are met. Derive exact numbers from your service's SLOs, baselines, and transaction frequencies rather than copying example values directly to production.

## 7. Three Outcomes of a Promotion Gate

Every ring evaluation must return one of three statuses:

### PASS

All hard gates pass, sample size is sufficient, metrics are valid, and no regressions exceed thresholds. Authorized owners may approve moving to the next ring.

### FAIL

There is evidence of threshold breaches or confirmed severe defects. Halt promotion, contain impact, and execute rollback/incident response per runbook.

### INCONCLUSIVE

Insufficient data, metric provider errors, delayed telemetry, unrepresentative traffic, or unreliable group comparison. Hold the current ring, extend observation, or add tests.

**INCONCLUSIVE is not PASS.** Do not promote merely because no errors were seen. Nor should an observability outage be misclassified as an app failure; fix telemetry first and re-evaluate.

## 8. Designing a Ring Promotion Schedule

An illustrative schedule:

| Ring | Scope | Goal | Exit Criteria |
|---|---|---|---|
| Ring 0 | Internal/QA | Verify core flows, config, and smoke tests | Health and functional tests PASS |
| Ring 1 | 2–5 pilot tenants | Test real workflows and integrations | Sufficient transactions, business invariants PASS |
| Ring 2 | 5–10% tenants or one small region | Test diversity and higher load | SLOs, capacity, and compatibility PASS |
| Ring 3 | 25–50% of eligible targets | Validate at significant scale | No regressions, rollback remains viable |
| Ring 4 | 100% of eligible targets | Complete release | Final validation and post-release monitoring |

Not every release needs five rings. A minor change might use internal → pilot → general availability. A platform change might require cluster/region rings and longer observation windows.

### 8.1. Rings Should Increase Gradually in Diversity

The first ring should not contain only the "easiest" users. Select groups capable of testing important scenarios:

- Small and large tenants.
- Multiple plans/entitlements.
- Different regions or networks.
- New and old client versions.
- Different external integrations.
- Read, write, retry, and async workflows.

Start with a small scope while ensuring coverage for the risks requiring verification.

### 8.2. Do Not Open the Next Ring While the Prior Ring Is Unfinished

If a ring is INCONCLUSIVE, do not automatically advance the next ring into the rollout. If parallel execution is justified, isolate blast radii and document the decision—for example, independent regional rings without shared databases or dependencies. If resources are shared, faults in one ring can distort metrics in another.

## 9. Transition Workflow from One Ring to the Next

### Step 1 — Confirm Targets and Release

- Identify the current ring and the next ring.
- Check selectors, tenant/user/region lists, and traffic shares.
- Confirm image digest, config version, and feature flags.
- Ensure release IDs match across dashboards, logs, and change records.

### Step 2 — Check Readiness and Traffic Paths

- Pods/instances reach Ready/Available.
- Service/Ingress/Gateway routes properly to the ring.
- Smoke tests along live paths succeed.
- No stale endpoints or unintended routes exist.
- No authentication, secret, or dependency errors.

### Step 3 — Collect Metrics During the Observation Window

- Compare the new ring with Stable.
- Count eligible requests and transactions.
- Monitor error rates, latency, saturation, and business metrics.
- Wait for delayed metrics and async jobs to finish.
- Note any alerts or events that could introduce noise.

### Step 4 — Evaluate Gates

- Hard gates have zero violations.
- Statistical gates have sufficient samples and stay within thresholds.
- Data/contract gates pass.
- Capacity gates for the next ring and rollback pass.

### Step 5 — Decide and Record Audit

If PASS, the authorized owner approves promotion. If INCONCLUSIVE, hold and identify needed data. If FAIL, halt expansion and execute the runbook.

### Step 6 — Switch Ring and Start a New Window

Post-promotion, verify live routing/assignments, then reset the observation window for the new ring. Do not merge previous and new ring data into a single metric if load or targets differ.

## 10. Implementing Rings on Kubernetes and Cloud

Kubernetes Deployments lack a built-in high-level audience ring concept. Rings can be constructed using namespaces/clusters, labels, Services, Gateways/Ingress, service meshes, feature flags, or progressive delivery controllers. Pick the mechanism based on the ring unit.

### 10.1. Tenant or User Rings via Gateway/Feature Flags

For multi-tenant SaaS, a Gateway or application layer can route by tenant selector. Ensure:

- Tenant identity is verified server-side.
- Each tenant keeps a stable assignment for the rollout lifecycle.
- Unpromoted rings receive no new traffic.
- Client-supplied headers are never used as the sole source of truth.
- Dashboards separate metrics by ring/variant.

Feature flags can govern logic branches, while a Gateway or service mesh routes to separate workloads. If two rings share a database, schemas must remain compatible with both old and new versions.

### 10.2. Cluster or Namespace Rings

For infrastructure or workload changes, deploy by cluster/cell:

1. Deploy to a canary cluster or test namespace.
2. Shift a group of tenants/regions to that cluster.
3. Observe metrics and dependencies.
4. Promote to the next cluster.
5. Continue across the fleet.

Check differences in configuration, secrets, IAM, network policies, storage classes, DNS, and Kubernetes versions across clusters. Passing in a small cluster does not prove other clusters share identical conditions.

### 10.3. Example Using Argo Rollouts to Control Traffic Within a Ring

Argo Rollouts supports Canary steps, AnalysisTemplates, and pauses. It can run inside each ring while a higher-level orchestrator manages the tenant/region ring order.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
  namespace: ring-1
spec:
  replicas: 6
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
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
  strategy:
    canary:
      stableService: checkout-stable
      canaryService: checkout-canary
      steps:
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 20
        - pause:
            duration: 15m
        - setWeight: 50
        - pause: {}
```

This example illustrates weights and pauses; it is not a complete manifest for every cluster. Configure Services, traffic routing providers, AnalysisTemplates, health checks, and real thresholds. A pause with a duration only waits for time; to gate on metrics, declare an analysis. An indefinite pause waits for manual approval.

Monitor with:

```bash
kubectl argo rollouts get rollout checkout-api -n ring-1 --watch
kubectl get analysisruns -n ring-1
kubectl describe rollout checkout-api -n ring-1
```

Once steps within the ring pass and the owner approves, the orchestrator advances the release to the next ring. Do not treat a Rollout in the Ring 1 namespace as proof that Ring 2 tenants are ready.

### 10.4. Example Region Distribution on Cloud

A cloud system can use load balancers, DNS, API gateways, or global traffic managers to put one region into the first ring:

- Ring 0: internal/staging.
- Ring 1: one region with representative traffic and dependencies.
- Ring 2: two additional regions.
- Ring 3: remainder.

Account for DNS TTL, connection draining, session affinity, data residency, replication lag, and route rollback speed. DNS switches are not instantaneous due to resolver and client caching. For multi-region writes, verify replication and consistency before shifting traffic.

## 11. Observing and Comparing by Ring

A useful dashboard shows not only "green release" but also which rings received the version, how many targets are exposed, and how metrics changed.

### 11.1. Metrics Should Be Stratified

- `release_id`: identifies the release.
- `ring`: the ring processing traffic.
- `version` or `track`: stable/canary.
- `region/cluster`: infrastructure scope.
- `request_type` or `endpoint`: flow type.
- `tenant_tier` or controlled cohort labels.

Avoid using high-cardinality user IDs or tenant IDs as metric labels. Detailed identifiers belong in access-controlled event analytics, while aggregated metrics group by ring/variant.

### 11.2. Track Both Assigned and Actually Exposed Targets

Distinguish:

- **Eligible:** targets qualified to enter the ring.
- **Assigned:** targets assigned to the ring.
- **Exposed:** targets actually receiving or executing the new version.
- **Adopted:** targets using the new behavior/feature as defined by the product.

If 100 tenants are assigned to a ring but only 20 generate requests in the window, you cannot treat 100 as the transaction sample. Reports must state which denominator is used.

### 11.3. Compare Against the Right Baseline

Compare the ring to Stable over the same period, request types, and equivalent target groups. When traffic mixes differ, stratify by endpoint, plan, region, or tenant size. If Stable and the ring suffer different downstream incidents, note the noise and consider extending the window.

## 12. Per-Ring Rollback and Impact Scope

Ring deployment lets you confine rollbacks to groups that received the release, provided architecture and data support it.

### 12.1. Rollback Levels

1. **Ring-scoped rollback:** return targets in one ring to the stable version/flag while keeping other rings in verified states.
2. **Global traffic rollback:** pull all traffic off the new version.
3. **Application rollback:** restore image/config/revision.
4. **Feature rollback:** disable flags for a ring or all targets.
5. **Data recovery:** repair, reconcile, or compensate data and side effects.

### 12.2. Pre-Rollback Ring Checks

- Stable has capacity to absorb the ring's traffic.
- Router/flag provider can accurately identify ring members.
- Old images and configs still exist.
- Databases/APIs/events remain compatible with the old version.
- In-flight requests/jobs are handled per policy.
- No shared data was altered in a way the old ring cannot read.

If rings are regional but share a global database, rolling back a region's routing does not undo committed writes. If one tenant hits an error, you can toggle the flag per tenant, but check jobs/workers touching the same data.

### 12.3. Do Not Keep Other Rings Running If the Bug Is Global

If a defect lives in a shared library, database migration, payment integration, or security boundary, other rings may be impacted even before receiving the new version. Halt promotion globally and evaluate global rollback or forward-fix.

Do not keep opening other rings just because the current ring's metrics haven't turned bad yet when there is evidence of failure in a shared dependency.

### 12.4. Post-Rollback Verification

- Have targets in the ring routed back to Stable?
- Are zero new requests reaching the faulty version?
- Are Stable Pods/instances Ready with valid endpoints?
- Have error rates, latency, and business metrics returned to baseline?
- Are queues, retries, and async jobs handled cleanly?
- Have data/transactions created in the ring been reconciled?
- Were other rings affected via shared dependencies?

Disabling a flag or shifting traffic does not erase existing side effects. Payments, emails, events, and data require dedicated runbooks.

## 13. Practical Scenario: Releasing Checkout by Tenant Ring

**Context:** A SaaS platform has 1,000 tenants. Release checkout-v2 changes promotion calculation and database queries. The release team wants a tenant-based rollout to support isolated rollbacks.

Illustrative plan:

| Ring | Scale | Goal |
|---|---:|---|
| Ring 0 | Staff and test tenants | Verify smoke, contracts, and logs |
| Ring 1 | 5 pilot tenants | Verify multiple plans, integrations, and workflows |
| Ring 2 | 50 tenants (5%) | Verify representative data and load |
| Ring 3 | 250 tenants (25%) | Expand across tenant sizes/regions |
| Ring 4 | 1,000 eligible tenants | Complete release |

Do not pick the 5 smallest tenants at random. Choose pilots representing plans, regions, volumes, payment methods, and integrations. For high-transaction tenants, you can cap the percentage of requests within that tenant to protect capacity.

### 13.1. Ring 0 → Ring 1 Transition Criteria

- Image digest and config match the release.
- Smoke tests creating/reading orders in test tenants pass.
- Zero schema or authorization errors.
- Zero unexpected side effects.
- Metrics and traces distinguish release/ring.
- Rollback to v1 has been rehearsed.

### 13.2. Ring 1 → Ring 2 Transition Criteria

Example gates to configure against real SLOs:

- At least 500 completed orders in the pilot group.
- HTTP 5xx does not increase beyond the agreed margin vs. Stable.
- p95 latency stays within SLO.
- Payment success and discount correctness pass.
- Zero duplicate orders, incorrect amounts, or data corruption.
- Database queries/connections retain headroom.
- v1 can read data written by v2 within the rollback window.
- Business owner and SRE approve.

If order counts are insufficient, the result is INCONCLUSIVE and requires extending the window rather than auto-promoting.

### 13.3. Ring 2 → Ring 3 Transition Criteria

In addition to prior gates, verify:

- The 5% cohort represents multiple plans, regions, and tenant sizes.
- No specific subgroup has a high error rate masked by the average.
- Stable capacity can absorb all traffic upon rollback.
- Workers and consumers process events from both versions.
- Zero alerts or incidents tied to shared dependencies.

### 13.4. Scenario: Detecting a Bug After Opening Ring 3

Suppose a group of tenants in Ring 3 receives miscalculated discounts:

1. Halt promotion to Ring 4.
2. Identify affected tenants, order types, and timestamps.
3. Turn off the v2 flag/route for the impacted group if per-tenant rollback is safe.
4. Verify v1 can read data written by v2.
5. Reconcile orders and payments; do not auto-refund without identifying transactions.
6. Monitor remaining rings to check whether the bug has global impact.
7. Resume only after fixing, testing, and obtaining fresh approval.

## 14. Practice Lab: Designing Promotion Gates for Five Rings

**Context:** Service inventory-api serves 500 tenants. The new version changes inventory reservation algorithms and adds an event field. Old workers continue running during the rollout.

### Tasks

1. Select the ring unit: tenant, region, or cluster; justify by blast radius.
2. Design Ring 0 internal, Ring 1 pilot, Ring 2 5%, Ring 3 25%, and Ring 4 100%.
3. Define representative tenant groups by size, region, and integration type.
4. Set hard gates for negative inventory, duplicate reservations, and invalid events.
5. Set statistical gates for error rate, p95, DB latency, and queue lag.
6. Specify minimum request and business sample counts; calculate observation windows.
7. Verify old consumers handle new events and test rolling back to the old image.
8. Design an approval packet for each promotion.
9. Simulate PASS, FAIL, and INCONCLUSIVE results in Ring 2.
10. Halt promotion, roll back only Ring 2, and reconcile data.
11. Identify scenarios requiring a global stop due to shared dependencies.
12. Record time to detect, decide, and recover.

### Ring Tracking Table Template

| Ring | Targets | Assigned | Exposed | Requests/Transactions | Gate | Owner | Decision |
|---|---|---:|---:|---:|---|---|---|
| 0 | Internal/test | | | | | | |
| 1 | Pilot | | | | | | |
| 2 | Small cohort | | | | | | |
| 3 | Broad cohort | | | | | | |
| 4 | General availability | | | | | | |

### Self-Check Questions

1. **Why doesn't a tenant-based Ring 1 equal 1% of traffic?**  
   *Tenants differ in size and traffic volume; actual traffic must be measured alongside tenant count.*

2. **When is a ring considered PASS?**  
   *When hard gates pass, samples are sufficient, metrics are valid, business logic is correct, and rollback capability is confirmed.*

3. **If 10 minutes have passed but transaction volume is too low, do you promote?**  
   *No. That is INCONCLUSIVE; extend the window or supplement with representative testing.*

4. **Does a ring-scoped rollback always isolate an incident?**  
   *No, if rings share a database, queue, payment service, or globally impacted dependency.*

5. **Why verify Stable capacity before opening a new ring?**  
   *During rollback, Stable must absorb the ring's traffic; insufficient capacity turns a rollback into a second outage.*

6. **Can you proceed to Ring 4 when one tenant in Ring 3 reports incorrect monetary amounts?**  
   *Halt promotion and determine whether the bug is tenant-specific or shared logic. Severe business bugs must be resolved before expanding.*

## 15. Ring Transition Checklist

**Before starting a ring**

- [ ] Selectors and grouping unit are defined.
- [ ] Release ID, image digest, config version, and owner are set.
- [ ] Ring represents the risks requiring verification.
- [ ] Health checks, smoke tests, and per-ring dashboards are ready.
- [ ] API/schema/event and data compatibility plans exist.
- [ ] Stable has capacity and rollback has been rehearsed.

**During the observation window**

- [ ] Minimum duration and minimum sample count are met.
- [ ] Traffic/tenants/regions represent the target business flows.
- [ ] Compared against Stable in the same timeframe and request types.
- [ ] Error rate, latency, saturation, dependencies, and business invariants monitored.
- [ ] Delayed metrics, queues, and batch jobs waited on if relevant.
- [ ] Classified as PASS, FAIL, or INCONCLUSIVE.

**Before promotion**

- [ ] All hard gates pass.
- [ ] Statistical gates have sufficient samples and stay within thresholds.
- [ ] No unassessed incidents or shared changes creating noise.
- [ ] Next ring has capacity and accurate selectors.
- [ ] Approval and audit record captured.

**When halting or rolling back**

- [ ] Promotion halted across all related pipelines.
- [ ] Actually exposed rings and targets identified.
- [ ] Traffic/flags reverted to Stable within the proper scope.
- [ ] Data, queues, payments, and side effects inspected.
- [ ] Endpoints, smoke tests, and business metrics verified post-recovery.
- [ ] Reopen only after root cause is addressed and gates re-evaluated.

**Conclusion:** safe ring deployment depends on three interconnected pillars: well-defined target groups, risk-based promotion gates, and observation windows sufficient in both time and sample size. Advance when all hard gates pass, metrics have representative data, and rollback remains viable. Hold when INCONCLUSIVE; halt and remediate when FAIL. This approach expands releases safely while catching defects by tenant, region, or cell before they affect the entire system.
