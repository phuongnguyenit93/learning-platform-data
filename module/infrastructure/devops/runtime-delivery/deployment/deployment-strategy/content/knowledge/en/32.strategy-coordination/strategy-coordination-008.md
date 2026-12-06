# Comparing Options by Objectives, Constraints, Cost, and Recoverability

**Chapter: Strategy Coordination**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. It synthesizes how to select and coordinate Recreate, Rolling Update, Blue-Green, and Canary based on downtime, resources, risk, and recoverability. Learners operate on Kubernetes or cloud, shift traffic, check health, observe releases, maintain data compatibility, and roll back.

There is no single best deployment strategy for every system. Recreate reduces complexity and the need to run two pools long-term, but typically incurs downtime. Rolling Update gradually replaces workloads and generally suits stateless services with reliable readiness checks. Blue-Green maintains two environments for rapid traffic switching, but demands additional capacity and data discipline. Canary limits initial exposure to observe real-world impact, in exchange for requiring reliable routing, telemetry, and evaluation processes.

Selection must start with serving and recovery objectives, and only then move to tooling. A strategy is safe only when workloads, databases, queues, configs, identities, traffic routing, and monitoring all support that transition model. This lesson provides a framework for decision-making, evaluating full-lifecycle release costs, and validating chosen approaches through rehearsals.

## 1. Start from operational objectives

Before selecting a strategy, clarify what matters most for the service:

- **Availability:** is downtime acceptable, or must requests be served continuously?
- **Recovery time:** how quickly must the service return to a stable state?
- **Blast radius:** must the number of affected users or workloads be bounded?
- **Change confidence:** to what extent must the Candidate be observed under live traffic?
- **Capacity:** is there enough compute, database connections, IPs, and quotas for coexisting versions?
- **Data safety:** can old and new code read/write the same schemas, events, and data?
- **Operational simplicity:** how much routing, controller, and runbook complexity can the team operate?
- **Cost:** what is the budget for overlap capacity and retaining a rollback reserve?

Set quantitative objectives. For example: max downtime 2 minutes, rollback RTO under 5 minutes, zero lost accepted jobs, Candidate starting at 5% traffic, keeping Stable sized for 100% load, and staying within the approved node-hour budget.

Where objectives conflict, document the trade-offs. For instance, wanting sub-second traffic rollback without keeping spare capacity demands ultra-fast autoscaling—which must be benchmarked, never assumed.

## 2. Four strategies solve different problems

| Strategy | Replacement method | Typical downtime | Overlap resource demand | Primary recovery mechanism |
|---|---|---|---|---|
| Recreate | Stop old version, then create new version | May incur downtime during transition | Lower if only one pool runs at a time | Rebuild old version or fail over |
| Rolling Update | Replace Pods/instances in batches | Potentially near zero with sufficient capacity and readiness | Increases by surge and terminating Pods | `rollout undo` or re-apply old manifests |
| Blue-Green | Spin up new pool in parallel, then switch routes | Typically very low when cutover is well prepared | High; typically keeps nearly two full-load pools | Switch routes back to old pool |
| Canary | Shift a portion of traffic/jobs to Candidate and ramp up | Typically very low while Stable serves | Depends on traffic share, min replicas, and rollback reserve | Drop Candidate exposure to 0 and restore Stable |

These descriptions are typical traits, not absolute guarantees. Downtime also depends on startup, readiness, sessions, database migrations, routing propagation, DNS caches, connection draining, and dependencies.

## 3. Recreate: choosing simplicity when downtime is acceptable

Recreate stops old workloads before creating new workloads. It often fits when:

- Internal applications have approved maintenance windows.
- Batch workloads can pause between cycles.
- Services have failover at another layer.
- Two versions cannot run concurrently due to licensing, hardware, or exclusive locks.
- Runtime/OS changes require stopping old instances completely.
- Capacity is too constrained to sustain two pools.

Advantages:

- Simple workflow with fewer coexisting version states.
- No need to maintain two full pools throughout rollout.
- Avoids some mixed-version issues when old and new applications are incompatible.

Costs and risks:

- Potential downtime during shutdown, startup, warm-up, and health checks.
- In-flight requests/sessions may break if not drained.
- Workers may drop in-flight jobs or lose leases.
- Rollback requires rebuilding the old version, not necessarily instantaneous.
- If database migrations were destructive, restarting old code may still fail.

Recreate does not mean skipping a rollback plan. Retain old images/configs, rebuild capacity, a data recovery plan, and traffic/failover procedures.

## 4. Rolling Update: balancing availability and cost

Rolling Update replaces Pods or instances in waves. Old and new versions coexist briefly without necessarily keeping two full-load independent pools long-term.

Best suited when:

- Services are stateless or externalize session state.
- Readiness probes accurately reflect ability to serve traffic.
- Old and new versions remain compatible during overlap.
- Clusters have enough capacity for surge.
- Health is observable per Pod/ReplicaSet.

Advantages:

- Typically keeps services running during replacement.
- Overlap cost can be lower than Blue-Green.
- Deployment controllers natively manage progression and Pod template rollback.
- Suits many standard Kubernetes services.

Risks:

- Old and new Pods can process requests simultaneously; schemas/configs must be compatible.
- `maxSurge` increases placement demand; `maxUnavailable` can reduce serving capacity.
- `Terminating` Pods may still hold resources and connections.
- Poor readiness checks can admit unready Pods into Services.
- Deployment rollback does not undo database changes or side effects.

Sample Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 8
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
~~~

With 8 replicas, `maxSurge: 25%` equals at most 2 surge Pods after rounding up. Setting `maxUnavailable: 0` preserves serving availability during rollout, but requires scheduling room for new Pods. Also account for terminating overlap, sidecars, and node constraints.

## 5. Blue-Green: switching environments with a single route change

Blue-Green maintains two environments:

- Blue serves production.
- Green is deployed, verified, and warmed up independently.
- Once Green passes gates, traffic switches from Blue to Green.
- Blue is retained during the rollback window in case traffic must switch back.

Best suited when:

- Fast cutover and fast traffic rollback are required.
- Capacity exists to run two pools.
- Routing can cleanly switch between two targets.
- Candidate needs testing in a production-like environment before cutover.
- You want to decouple workload creation from traffic switching.

Advantages:

- Green can be verified before receiving production traffic.
- Traffic cutover is straightforward once routing is prepared.
- Blue serves as a rollback target if still healthy and adequately sized.
- Reduces sensitivity to per-Pod rollout timing at cutover.

Risks and costs:

- Compute nearly doubles during overlap.
- Two pools can increase database connections, cache, queue, and telemetry load.
- Sessions, sticky routing, and long-lived connections may keep hitting Blue post-cutover.
- Blue may be incompatible with data written by Green.
- Scaling down Blue too early eliminates instant rollback.

Blue-Green provides fast rollback only at the traffic layer when data and dependencies remain compatible. If Green altered schemas or emitted events Blue cannot understand, routing back to Blue can break the service or corrupt data.

## 6. Canary: limiting exposure to learn from production

Canary routes a portion of traffic or a workload group to the Candidate. If metrics and business checks pass, weights increase across waves; otherwise, exposure is reduced or rolled back.

Example waves:

~~~text
0% -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Best suited when:

- Releases carry uncertain behavioral or performance risks.
- Version/cohort-based traffic routing exists.
- Metrics distinguish Stable from Candidate.
- Sufficient samples exist for evaluation.
- Stable retains capacity to re-absorb traffic on rollback.
- On-call staff and decision authority cover the observation window.

Advantages:

- Bounds initial blast radius.
- Observes Candidate under real traffic.
- Can halt exposure increases on early warning signs.
- Valuable for query, cache, runtime, API, and business logic changes.

Risks and costs:

- Requires routing controls and versioned telemetry.
- Small candidate traffic may lack samples to catch rare defects.
- Traffic cohorts may not represent all users.
- Stable and Candidate may write to shared databases/queues concurrently.
- Stable needs a rollback reserve or sufficiently fast scale-up.
- Long observation windows raise overlap costs.

Canary is more than deploying 2 Pods and assigning 5% traffic. Define which requests are selected, sample sizes, observation durations, ramp/hold criteria, and how in-flight requests are handled.

## 7. Selecting by downtime and recovery objectives

| Need | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Maintenance window available | Highly suitable | Usable | Likely excessive | Likely excessive |
| Very low downtime | Needs external failover | Suitable with good probes/capacity | Suitable with clean cutover | Suitable while Stable keeps serving |
| Fast cutover | Not a strength | Pod by Pod | Clear strength | Incremental waves |
| Seconds-level traffic rollback | Not if rebuild required | Depends on rollout | Possible if old pool ready | Can drop weight rapidly |
| Observe Candidate by exposure | Limited | Per Pod | Pre-cutover testing possible | Clear strength |
| No spare capacity | Suitable if downtime accepted | Requires surge or unavailable budget | Usually difficult | Needs Candidate min and Stable reserve |

Define RTO per layer:

- **Traffic RTO:** time to route back to the stable version.
- **Application RTO:** time for stable workloads to reach sufficient replicas.
- **Data RTO:** time to restore data integrity.
- **Business RTO:** time until business operations truly resume.

Do not let route-switching time stand in for total RTO.

## 8. Selecting by risk and blast radius

Risk can be analyzed by probability, impact severity, and early detectability.

| Risk | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Startup-failure downtime | Higher without failover | Lower if Pods remain available | Low while Blue keeps traffic | Low while Stable keeps traffic |
| Mixed-version compatibility | Minimal app overlap | Needs strict control | Needs control between two pools | Needs control over longer duration |
| Logic-bug blast radius | Potentially entire service after cutover | Grows with rollout pace | Potentially entire service after cutover | Bounded initially by exposure |
| Routing complexity | Low | Low to moderate | Moderate | Higher |
| Capacity pressure | Lower | Controlled surge | High | Depends on reserve and Candidate size |
| Rollback data risk | Present | Present | Present | Present |

Canary typically reduces the blast radius of defects observable in metrics. It does not guard against bugs triggered only by rare data inputs, delayed jobs, or irreversible side effects if samples do not encounter them.

Blue-Green speeds traffic switches without making databases inherently reversible. Rolling Update preserves availability while potentially prolonging mixed-version exposure. Recreate shortens mixed-version periods at the expense of downtime.

## 9. Selecting by workload: stateless API, stateful service, and worker

| Workload | Primary considerations | Commonly suitable options |
|---|---|---|
| Stateless HTTP API | Readiness, capacity, schema compatibility | Rolling Update; Canary if behavior needs verification |
| High-risk API | Versioned routing, metrics, and rollback reserve | Canary or Blue-Green |
| Long-lived WebSocket/gRPC | Connection draining, session affinity, graceful shutdown | Rolling with careful drain, or Blue-Green with connection migration |
| Stateful service | Volumes, leaders, quorum, data migrations | Ordered stateful rollout; may need maintenance |
| Queue consumer | Partitions, leases, ack/commit, idempotency | Rolling with drain; Canary via stream/partition isolation |
| Batch job | Schedules, checkpoints, duplicate jobs | Recreate between cycles or versioned jobs |
| Database/schema | Expand-contract, backward compatibility, restore | Separate gated migration; not a simple app rollout |
| Node/OS/runtime upgrade | Evictions, disruption budgets, capacity | Node pool replacement or staged drain |

Strategies can differ between APIs and workers within the same release. APIs use 5% Canary, workers use staged consumer-group migration, and schemas use expand-contract. Release plans must coordinate them in dependency order.

## 10. Data and schema prerequisites

Every strategy with version overlap demands data compatibility. Even Recreate can roll back code onto an altered schema.

Use Expand-Contract:

1. **Expand:** add new columns/tables/indexes while old code still works.
2. **Compatible release:** deploy code reading/writing compatibly with old and new schemas.
3. **Backfill:** migrate data in checkpointed batches.
4. **Switch:** transition reads/writes to the new structure and check invariants.
5. **Retire old version:** verify zero Pods, workers, or consumers still require the old schema.
6. **Contract:** drop legacy structures in a separate release after the rollback window.

Before rolling back, ask:

- Has Candidate written data under new semantics?
- Can old code read current data?
- Can old consumers understand newly emitted messages/events?
- Is the migration genuinely reversible, or merely a nominal down script?
- Are there external transactions or side effects requiring compensation?
- Have backups/PITR been restore-tested with a reconciliation plan?

If old code is incompatible, roll-forward or compensation may be safer than application rollback.

## 11. Traffic routing and session prerequisites

Rolling Update can rely on Service selectors to direct traffic to Ready Pods. Blue-Green and Canary typically require pool/version routing via ingress, gateways, or service mesh.

Verify:

- Route weights update consistently.
- DNS TTLs and client caches do not keep pinning traffic to old endpoints.
- Sticky sessions do not trap users on old versions.
- HTTP keep-alive, HTTP/2, gRPC, and WebSockets drain cleanly.
- In-flight requests complete or are safely interrupted.
- Internal service-to-service traffic obeys the same policy.
- Background workers are managed separately.

Setting Candidate weight to 0 stops new requests per routing policy, but does not automatically terminate existing connections, running jobs, or lease-holding consumers.

## 12. Health check and observability prerequisites

A strategy can only advance automatically if health gates are trustworthy.

| Check type | Question to answer |
|---|---|
| Startup | Has the application finished initializing? |
| Readiness | Can the Pod accept requests/jobs? |
| Liveness | Does the process need restarting? |
| Dependency | Are DBs, caches, brokers, and APIs within thresholds? |
| Synthetic | Do critical business flows succeed? |
| SLI/SLO | Are availability, latency, errors, and saturation met? |
| Data integrity | Are records, events, ordering, and invariants valid? |
| Telemetry | Are metrics/logs/traces fresh with sufficient samples? |

Do not put every dependency check inside liveness probes, as a flaky dependency can trigger a restart storm. Readiness can pull a Pod from traffic when mandatory dependencies fail, while avoiding taking all replicas unready simultaneously over a shared dependency hiccup.

For Canary, metrics must split by version. For Blue-Green, verify Green before cutover and observe Blue/Green after cutover. For Rolling, monitor ReplicaSet mixes and Pod conditions. For Recreate, run synthetic checks before reopening traffic.

## 13. Full-lifecycle cost comparison

Strategy costs encompass compute, dependencies, operations, and risk.

| Cost component | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Overlap compute | Usually low | Moderate, by surge | High, often near two pools | Moderate to high depending on reserve |
| Network/LB | Low to moderate | Low to moderate | Extra targets/routing | Extra policies/telemetry |
| Database/cache | Warm-up and startup | Mixed-version load | Both pools may add load | Candidate plus Stable |
| Tooling | Simpler | Kubernetes native often suffices | Needs pool and switch controls | Needs progressive delivery/analysis |
| On-call staffing | Concentrated around downtime/cutover | Monitor rollout | Monitor cutover/rollback | Needs observation across waves |
| Failure cost | Potentially high from downtime | Grows with rollout | Potentially high if failing post-cutover | Usually limits initial exposure |

Account for costs over the overlap duration:

~~~text
C_rollout =
  C_compute
  + C_storage
  + C_network
  + C_load_balancer
  + C_database_cache_broker
  + C_observability
  + C_license
  + C_operations
~~~

Do not multiply Pod unit cost by replica count and call it the bill. Cloud billing reflects node-hours, instance-hours, IOPS, egress, LB rules, telemetry ingestion, and licenses. Surge Pods may cost nothing extra if node spare capacity exists; conversely, a single Pending Pod can trigger provisioning a new node.

Also compare expected costs of downtime and incidents. The cheapest compute strategy is not necessarily the cheapest for the business.

## 14. Quick selection condition matrix

| Primary condition | Priority option to evaluate | Rationale |
|---|---|---|
| Downtime accepted, severely constrained capacity | Recreate | Simple and minimal overlap |
| Stateless service, solid readiness, cluster surge headroom | Rolling Update | Balances availability and operations |
| Need fast traffic cutover/rollback, spare capacity exists | Blue-Green | Two separated pools |
| High-uncertainty change, need bounded exposure | Canary | Ramps traffic based on evidence |
| Need to test Candidate before production traffic | Blue-Green or 0% Canary | Independent health/smoke testing |
| Bugs detectable only via traffic cohorts | Canary | Controlled observation on a small group |
| Two versions cannot run simultaneously | Recreate or staged maintenance | Avoids mixed-version execution |
| Workers with complex ordering/leases | Staged consumer migration | Independent ownership control |
| Compatibility-breaking schema change | Never pick a strategy to mask it | Needs expand-contract or data recovery |

This matrix is a starting point. Verify actual service constraints before finalizing.

## 15. Combining strategies rather than forcing one pattern across an entire release

A large release can mix approaches:

- Use Blue-Green for gateways or control planes to prepare new environments.
- Use Canary for high-traffic APIs to evaluate behavior.
- Use Rolling Update for stateless internal services.
- Migrate workers by consumer group/partition with draining and checkpoints.
- Run schema expansion before deploying code.
- Contract schemas only after rollback windows close.

Example catalog release:

~~~mermaid
flowchart TD
    A["Expand database schema"] --> B["Deploy Candidate API at 0%"]
    B --> C["Health and synthetic checks"]
    C --> D["Canary 5% then 20%"]
    D --> E["Promote API to 100%"]
    E --> F["Roll workers in controlled waves"]
    F --> G["Observe data and queue invariants"]
    G --> H["End rollback window"]
    H --> I["Contract old schema"]
~~~

Ordering must mirror dependencies. If the Candidate API requires new fields, expand the schema first. If new workers emit events old APIs cannot parse, resolve consumer/producer compatibility before enabling write paths.

## 16. Repeatable decision process

Use this sequence of questions:

1. Is downtime allowed? If yes, Recreate may be an option.
2. Is the workload stateless and mixed-version compatible? If yes, Rolling Update is a strong candidate.
3. Is there enough capacity for two pools and a need for rapid cutover? Evaluate Blue-Green.
4. Do you need to observe the Candidate on live traffic and bound blast radius? Evaluate Canary.
5. Can health, SLIs, and business outcomes be measured by version? If not, do not auto-promote waves yet.
6. Are data/schemas compatible and rollback-safe? If not, address migration first.
7. Does Stable have capacity to take traffic back? If not, account for scale-up time and RTO.
8. Can the team operate the routing/controllers and incident runbooks? If not, reduce complexity or invest in automation.

~~~mermaid
flowchart TD
    A["Define SLO, RTO, downtime, and data constraints"] --> B{"Downtime acceptable?"}
    B -->|Yes| C{"Can two versions coexist?"}
    C -->|No| R["Recreate"]
    C -->|Yes| D{"Need live-traffic validation?"}
    D -->|No| W["Rolling Update"]
    D -->|Yes| K["Canary"]
    B -->|No| E{"Capacity for two pools?"}
    E -->|Yes| F{"Fast cutover or gradual exposure?"}
    F -->|Fast cutover| G["Blue-Green"]
    F -->|Gradual exposure| K
    E -->|No| H{"Can provide surge or reserve?"}
    H -->|Yes| W
    H -->|No| I["Redesign capacity/failover or maintenance window"]
    R --> J["Verify data, health, and recovery gates"]
    W --> J
    G --> J
    K --> J
    I --> J
~~~

If observability or data compatibility is missing, the answer is not picking another strategy to bypass that requirement; resolve the prerequisite before releasing.

## 17. Example objective-based scoring

Suppose a service requires:

- Near-zero downtime.
- Release contains new business logic changes.
- Traffic can be split by version.
- Capacity can retain Stable for 100% traffic.
- Versioned SLIs and synthetic transactions exist.
- Database migration uses expand-contract.

A 1–5 scoring matrix can be used, where 5 indicates better alignment with objectives. Weights must be approved by the owner.

| Criterion | Weight | Recreate | Rolling | Blue-Green | Canary |
|---|---:|---:|---:|---:|---:|
| Low downtime | 25% | 1 | 4 | 5 | 5 |
| Bounded blast radius | 25% | 1 | 3 | 3 | 5 |
| Capacity cost | 15% | 5 | 4 | 2 | 3 |
| Operational simplicity | 10% | 5 | 4 | 3 | 2 |
| Fast traffic rollback | 15% | 2 | 3 | 5 | 4 |
| Wave-based Candidate observation | 10% | 1 | 2 | 3 | 5 |

Compute weighted total as: total score = Σ(weight_i × score_i) / Σ(weight_i). With a 1–5 scale and weights totaling 100%, the result stays within 1–5. This is solely an illustrative example; scores never override prerequisite checks. Constraints like data compatibility, minimum capacity, rollback targets, and observability are hard gates: if any mandatory gate fails, disqualify that option or hold the release regardless of high total score. If Candidate is schema-incompatible, Canary can still corrupt data despite scoring highest.

## 18. Missteps and lessons learned

| Misstep | Consequence | What to check upfront |
|---|---|---|
| Recreate for a 24/7 API without failover | Downtime breaches SLO | Maintenance windows, failover, and RTO |
| Rolling with process-only readiness | Broken Pods still receive traffic | Readiness reflecting true serving ability |
| Rolling surge without node room | Pending Pods, stalled rollout | Allocatable resources, quotas, topology, and image pulls |
| Blue-Green scaling down Blue early | Rollback is no longer fast | Keep reserve until rollback window ends |
| Blue-Green with destructive schemas | Blue fails to read Green writes | Expand-contract and compatibility |
| Canary with too few samples | Rare bugs escape detection | Sample size, observation window, and cohorts |
| Canary watching only aggregate CPU | Failing Candidate masked by Stable | Release/version-segmented metrics |
| Canary worker using separate group on prod topic | Two groups process the same messages | Sandboxes, stream copies, and side-effect isolation |
| Code rollback ignoring queues | Duplicate or lost jobs | Ack/commit, leases, idempotency |
| Auto-promoting waves on stale telemetry | Expanding failures blindly | Gate freshness and `UNKNOWN` state |

## 19. Universal release gates across all strategies

Every release should enforce minimum gates:

| Gate | Passing condition |
|---|---|
| Artifact | Immutable image/package digest, verified provenance |
| Config | Correct config revision, valid Secret references |
| Capacity | Sufficient peak overlap, nodes/quotas, and dependencies |
| Health | Startup/readiness and dependency checks pass |
| Routing | Traffic/targets match checkpoint |
| Observability | Fresh metrics/logs/traces split by version |
| Data | Schemas/events compatible, invariants checked |
| Async work | Queues, workers, leases, and in-flight jobs managed |
| Recovery | Clear rollback target, RTO, and data recovery plan |
| Approval | Owner and on-call sign off on required gates |

Never treat a single `rollout status` command as proof of all gates. A controller can report completion while business transactions, queues, or data integrity are failing.

## 20. Recovery and rollback by strategy

| Strategy | Recovery action | Conditions to verify |
|---|---|---|
| Recreate | Rebuild old image/config or fail over | Capacity, data/schema compatibility, startup time |
| Rolling Update | `rollout undo` or re-apply old manifests | Revision still exists, GitOps state, configs, and schemas |
| Blue-Green | Route back to Blue | Blue remains healthy/sized, connection and data compatibility |
| Canary | Set Candidate weight to 0, restore Stable | In-flight requests/jobs, Stable reserve, side effects |

General procedure:

1. Freeze exposure increases.
2. Record release ID, image digest, config, and schema versions.
3. Determine how much traffic/work Candidate received.
4. Inspect writes, events, transactions, and external side effects.
5. Choose code/route rollback, roll-forward, compensation, or data recovery.
6. Execute traffic shift and drain connections/workers.
7. Run synthetic transactions, verify SLI/SLOs, and check data invariants.
8. Hold an observation window before closing the incident.
9. Release the old pool only after the rollback window expires with sign-off.

Traffic rollback is not data rollback. If Candidate wrote new schemas or events, the old version must understand the current state or a separate recovery method is needed.

## 21. Strategy selection and execution runbook

**Step 1 – Document release objectives**

- Record SLOs, downtime budget, RTO/RPO, and blast radius.
- Classify workloads as stateless/stateful/worker.
- Record capacity budgets and maximum overlap duration.

**Step 2 – Verify prerequisites**

- Mixed-version compatibility.
- Database expand-contract and event schemas.
- Health/readiness and synthetic tests.
- Routing, sessions, and connection draining.
- Queue/job ownership and idempotency.
- Versioned observability.

**Step 3 – Select strategy**

- Recreate if downtime is allowed and a recovery plan exists.
- Rolling Update if service supports mixed-version and surge.
- Blue-Green if fast cutover is needed and two pools are available.
- Canary if exposure bounds and sufficient samples/telemetry exist.

**Step 4 – Calculate capacity and cost**

- Replica/VM overlap.
- Node allocatable capacity, IPs, and quotas.
- Database connections, caches, brokers, and storage.
- Rollback reserve and autoscaling latency.
- Cost over old-pool retention duration.

**Step 5 – Execute by checkpoints**

- Deploy Candidate.
- Run health/smoke tests.
- Shift traffic or roll out waves.
- Observe SLIs, dependencies, and data.
- Advance/hold/stop/roll back by gates.

**Step 6 – Recover if needed**

- Freeze exposure.
- Verify target and data compatibility.
- Roll back/roll forward/compensate.
- Drain requests/jobs and verify side effects.

**Step 7 – Close release**

- Verify business flows and data integrity.
- Hold rollback window per policy.
- Scale down old pool after sign-off.
- Record actual downtime, peak capacity, cost, and lessons learned.

## 22. Practice exercise: choosing strategies for three workloads

Perform in staging/lab with sample workloads and mock data.

**Scenario A – Internal API with maintenance window**

- Service can stop for 5 minutes.
- Zero external traffic during the window.
- Constrained capacity.
- Select a strategy and explain why Recreate may fit.
- Write a rollback plan if startup fails.

**Scenario B – Continuous catalog API**

- Requires near-zero downtime.
- Uses Kubernetes Deployment, readiness probes, and moderate spare cluster capacity.
- Schema changes follow expand-contract.
- Compare Rolling Update and Blue-Green on surge, peak nodes, and rollback time.
- Pick a strategy fitting the budget.

**Scenario C – Order-processing consumer**

- Messages are ordered by order ID.
- Candidate changes order-state calculation logic.
- Queue lag, DLQs, and database side effects exist.
- Design a staged consumer rollout or Canary via stream/partition isolation.
- Verify idempotency, group ownership, ack/commit, and data compatibility.

**Common execution steps**

1. Document objectives, SLOs, RTO, and data constraints.
2. Score the four-strategy matrix using agreed weights.
3. Calculate peak capacity and overlap cost.
4. Diagram traffic/data flows and checkpoints.
5. Define health, telemetry, and business gates.
6. Rehearse pause, resume, and rollback.
7. Measure recovery time and save evidence.
8. Explain the selection and conditions that would change it.

### Record sheet

| Item | Details to record |
|---|---|
| Workload | API, stateful service, worker, or batch |
| Objectives | Downtime, SLOs, RTO/RPO, blast radius |
| Data constraints | Schemas, events, compatibility, side effects |
| Capacity | Steady, overlap, rollback reserve, quotas |
| Routing | LB/gateway/Service/partitions/cohorts |
| Observability | Health, SLIs, business metrics, sample window |
| Strategy scores | Scores, weights, and rationale |
| Recovery | Rollback/roll-forward/compensation |
| Cost | Compute, dependencies, tooling, and operations |
| Decision | Selected strategy and any missing prerequisites |

## 23. Completion criteria

A deployment decision meets standards when the operations team proves:

- Downtime, SLOs, RTO/RPO, and blast radius objectives are quantified.
- Recreate, Rolling Update, Blue-Green, and Canary mechanisms are accurately distinguished.
- Trade-offs across availability, overlap capacity, complexity, and cost are explained.
- Stateless, stateful, long-lived connections, and background workers are evaluated separately.
- Readiness, health, routing, and observability satisfy the chosen strategy.
- Peak capacity and rollback reserves are calculated, including dependencies and node quotas.
- Databases/schemas/events remain compatible during version overlap.
- Sessions, queues, leases, in-flight jobs, and side effects have handling plans.
- Traffic rollback and data recovery are clearly separated.
- Checkpoints, release gates, runbooks, and accountable owners exist.
- Decisions adapt when capacity, SLOs, or data compatibility conditions change.
- Rehearsal results feed back to update strategies, capacity models, and recovery objectives.

Choosing a deployment strategy is a coordinated decision balancing service goals, workload traits, data, traffic, capacity, cost, and operational capability. Recreate prioritizes simplicity when downtime is allowed; Rolling Update balances availability with surge; Blue-Green prioritizes fast cutover given two pools; Canary prioritizes bounding exposure and observing wave by wave. Safe releases also demand compatible schemas, trustworthy health gates, rollback reserves, and data recovery procedures. When these conditions are explicitly documented and rehearsed, teams can select the right approach per service rather than forcing one universal strategy across an entire system.
