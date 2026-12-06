# Rolling Out in Rings Across Multiple Groups and Halting the Campaign When One Group Fails

**Chapter: Capstone Practice**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. This capstone combines selecting among Recreate, Rolling Update, Blue-Green, and Canary with orchestrating a release campaign across multiple workload groups, clusters, regions, or user cohorts. Learners prepare a release, define rollout order, deploy ring by ring, validate health and business signals, and halt the entire campaign immediately when any group fails a gate.

A multi-group campaign is more than running the same command multiple times. Groups may differ in load, capacity, dependencies, traffic routing, data locality, and recoverability. When one group detects a fault, the orchestration system must block the next group from starting, freeze exposure increases in active groups, collect actual state, and apply an appropriate containment decision.

**Halting the campaign** means stopping all further progression of the release campaign and bringing active groups to a defined safe state. It does not automatically mean rolling back every already-deployed group. Rollback scope must follow failure scope, data compatibility, and the actual state of each group.

## 1. Capstone Objectives

After this exercise, learners can:

- Plan a single artifact release across multiple groups with ordering and concurrency limits.
- Select an appropriate deployment strategy per group based on downtime, risk, capacity, and recovery.
- Build a campaign state machine with checkpoints and traceable states.
- Define health gates, business gates, sample sizes, and observation windows per group.
- Halt the entire campaign when one group fails, even if a pipeline runner or controller is interrupted.
- Prevent new groups from starting and block subsequent waves from increasing traffic after a halt command.
- Handle in-flight requests, connections, workers, queues, and migrations at halt time.
- Decide whether to roll back one group or all deployed groups.
- Maintain image, config, schema, and event compatibility across the entire campaign.
- Reconcile results, halt duration, recovery duration, and evidence after drills.

## 2. Exercise Context

A `catalog-api` service is preparing to release version `4.9.0` across multiple environments and user groups. The release modifies search logic, cache keys, and parts of API responses. Background workers update the search index. Production groups span multiple clusters/regions; some share databases and message brokers.

The release team must roll out in rings to bound blast radius. Campaign groups:

| Group | Scope | Goal | Illustrative Strategy |
|---|---|---|---|
| G0 | Staging and internal users | Verify artifact, config, smoke tests | Blue-Green |
| G1 | Small pilot tenant group | Observe live traffic at low share | Canary |
| G2 | Production cluster A | Validate rollout on one cluster | Rolling Update |
| G3 | Production cluster B | Cutover with standby pool | Blue-Green |
| G4 | Remaining clusters/tenants | Expand after prior rings pass | Waved Rolling Update |

Group names and traffic percentages are lab data. In real environments, owners must define exact cohorts, regions, tenants, clusters, and data residency. Never put personal data into campaign manifests.

## 3. Distinguishing Campaign, Ring, Group, and Wave

Standardize these concepts before designing orchestration:

- **Campaign:** the complete release effort for one release ID across a set of groups.
- **Ring:** a risk-tiered rollout stage, typically moving from internal/test toward broader production.
- **Group:** an independently deployable and evaluable unit, such as a cluster, region, tenant cohort, or node pool.
- **Wave:** a batch deployment or traffic-ramp step inside a group.
- **Checkpoint:** a state backed by recorded evidence allowing a proceed, hold, or rollback decision.
- **Promotion:** the decision authorizing transition to the next wave/group.
- **Global halt:** stopping progression across the entire campaign when failures or untrustworthy signals occur.

Do not conflate rings with groups. A ring can contain multiple groups, yet concurrency limits must cap how many groups run simultaneously. If a campaign must stop when any group fails, enforce that policy at the campaign level rather than inside isolated per-group pipelines.

## 4. Campaign Orchestration Principles

A reliable campaign follows these principles:

1. **One release identity:** all groups deploy the exact same approved artifact digest and release metadata.
2. **Ordered progression:** a group starts only once prerequisites and prior ring promotion gates pass.
3. **Bounded concurrency:** limit concurrent groups/waves to stay within capacity and monitoring bandwidth.
4. **Fail-fast:** a hard failure in one group triggers a global halt.
5. **No implicit rollback:** halting does not auto-delete or roll back every workload; recovery decisions follow policy.
6. **Idempotent control:** resending halt/pause creates no invalid states or dangerous duplicate actions.
7. **Observed state wins:** before resuming or rolling back, read live cluster, routing, and dependency states rather than trusting pipeline logs alone.
8. **Evidence before promotion:** never promote when health, business, or telemetry gates are UNKNOWN/STALE.

The campaign controller needs a single authoritative state store. Pipelines, Kubernetes controllers, GitOps controllers, and routing controllers may report separate statuses; the campaign coordinator must reconcile them before advancing.

## 5. Campaign State Machine

Sample state machine:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATING
    VALIDATING --> READY: preflight pass
    VALIDATING --> REJECTED: preflight fail
    READY --> RUNNING
    RUNNING --> HALTING: group hard failure
    RUNNING --> PROMOTING: group gates pass
    PROMOTING --> RUNNING: next group eligible
    PROMOTING --> COMPLETED: all groups promoted
    HALTING --> HALTED: no new work and active work reconciled
    HALTED --> RECOVERY_DECISION
    RECOVERY_DECISION --> RESUMING: issue fixed and gates fresh
    RECOVERY_DECISION --> ROLLING_BACK: rollback approved
    RECOVERY_DECISION --> ABORTED: campaign abandoned
    RESUMING --> RUNNING
    ROLLING_BACK --> VERIFYING_RECOVERY
    VERIFYING_RECOVERY --> HALTED: recovery incomplete
    VERIFYING_RECOVERY --> ABORTED: campaign closed after rollback
    COMPLETED --> [*]
    ABORTED --> [*]
    REJECTED --> [*]
~~~

State meanings:

| State | Meaning |
|---|---|
| DRAFT | Plan under preparation |
| VALIDATING | Checking artifacts, configs, groups, capacity, and policy |
| READY | Eligible to start |
| RUNNING | Campaign progressing |
| PROMOTING | Evaluating gates and authorizing the next group/wave |
| HALTING | Halt issued; blocking new dispatches and reconciling active workloads |
| HALTED | Zero new progression; active states verified or marked UNKNOWN |
| RECOVERY_DECISION | Owner chooses resume, roll back, or abort |
| RESUMING | Continuing from checkpoint after re-running gates |
| ROLLING_BACK | Executing approved recovery |
| VERIFYING_RECOVERY | Verifying traffic, workloads, data, and business state |
| COMPLETED | All groups passed promotion/final gates |
| ABORTED | Campaign terminated without further rollout |

Never transition from HALTING to HALTED merely because a pipeline returned success. Confirm zero new groups were dispatched, controllers are not auto-advancing waves, and active workloads have been handled or explicitly marked undetermined.

## 6. Group Design and Rollout Ordering

Groups should align with observable, controllable boundaries:

- Clusters or regions with independent health signals.
- Separately routable tenant cohorts.
- Node pools or workload pools with dedicated capacity.
- Business domains with clear blast radius and owners.

Ordering criteria:

- Start with low-risk, easily recoverable groups.
- Include groups with representative enough traffic for validation.
- Avoid putting all groups sharing one database into the same wave where possible.
- Limit how many regions/clusters change simultaneously.
- Place groups with special dependencies or data residency into waves with matching owners.
- Allow stopping between rings without leaving dependencies in an incompatible state.

Example ordering:

| Ring | Group | Target Exposure | Start Condition |
|---|---|---:|---|
| 0 | G0 staging/internal | Synthetic and internal | Artifact/config/security gates |
| 1 | G1 pilot tenants | 1–5% | G0 passes smoke and data checks |
| 2 | G2 cluster A | Cluster traffic | G1 passes observation window |
| 3 | G3 cluster B | Cutover after warm-up | G2 passes and capacity suffices |
| 4 | G4 remaining groups | Wave ramp-up | G3 passes and campaign owner promotes |

Exposure ratios must reflect how routing actually behaves. 5% of requests at the gateway does not equal 5% of background queue jobs, database writes, or internal service-to-service traffic.

## 7. Selecting Strategies per Group

Not every group must use the same strategy. Unify the artifact and release objective, while adapting the strategy to each group's constraints.

| Group Condition | Candidate Strategy | Rationale |
|---|---|---|
| Staging can stop and rebuild | Recreate | Simple, suits test environments with maintenance |
| Stateless service, solid readiness, surge headroom | Rolling Update | Replaces Pods in batches with bounded unavailability |
| Spare capacity available and fast cutover needed | Blue-Green | Prepares new pool before switching traffic |
| Need to observe Candidate under live traffic | Canary | Limits exposure and ramps by waves |
| Workers with complex ordering/leases | Staged consumer rollout | Controls group/partition ownership explicitly |
| Schema lacks mixed-version compatibility | Do not promote | Must resolve expand-contract first |

Each group must document its strategy, routing mechanism, rollback target, capacity reserve, and owner. Never switch a group's strategy mid-campaign without creating a checkpoint and updating the approved plan.

## 8. Campaign Manifest and Release Metadata

Illustrative campaign configuration:

~~~yaml
apiVersion: delivery.example.io/v1
kind: ReleaseCampaign
metadata:
  name: catalog-4-9-0
spec:
  release:
    id: catalog-4.9.0
    image: registry.example.com/catalog-api@sha256:0123456789abcdef
    configRevision: catalog-config-219
    schemaVersion: migration-52-expand
  policy:
    failureMode: halt-all
    maxConcurrentGroups: 1
    requireFreshTelemetry: true
    requirePromotionApproval: true
  gates:
    minimumObservation: 10m
    minimumRequests: 1000
    errorRateHardLimit: 2%
    p95LatencyHardLimit: 300ms
  groups:
    - id: G0
      ring: 0
      target: staging
      strategy: blue-green
    - id: G1
      ring: 1
      target: tenant-cohort-a
      strategy: canary
      trafficSteps: [1%, 5%]
    - id: G2
      ring: 2
      target: production-cluster-a
      strategy: rolling-update
    - id: G3
      ring: 3
      target: production-cluster-b
      strategy: blue-green
~~~

This is a hypothetical schema illustrating concepts, not a standard Kubernetes CRD. In real implementations, translate fields into configs supported by your orchestration platform.

The manifest must store:

- Release ID and immutable image digest.
- Config/Secret reference versions (no plaintext secrets).
- Database schema and event schema versions.
- Group list, rings, ordering, and owners.
- Strategy and per-group traffic/routing policies.
- Health/business gates and observation windows.
- Max concurrency and failure policy.
- Rollback targets and data recovery references.
- Campaign timeout, halt reason, and approval records.

## 9. Per-Group Promotion Gates

A group promotes only when all mandatory gates pass:

| Gate | Evidence | Condition |
|---|---|---|
| Artifact | Image digest, signature/provenance | Matches approved release |
| Config | Config revision and secret references | Correct version, zero leaked secrets |
| Capacity | Ready replicas, node headroom, dependency quotas | Sufficient for load and rollback |
| Health | Startup/readiness/restarts | Within thresholds |
| Traffic | Actual route weights/request share | Matches plan |
| SLI | Availability, errors, p95/p99 | Within thresholds across observation window |
| Business | Synthetic transactions and business invariants | Succeeding |
| Async | Queue lag, oldest age, in-flight, DLQ | Within SLA |
| Data | Schema/event compatibility and reconciliation | Zero divergence |
| Telemetry | Freshness, coverage, sample count | Sufficiently trustworthy |
| Recovery | Rollback target and RTO | Executable |

Gates carry states PASS, FAIL, UNKNOWN, STALE, or INCONCLUSIVE. Only PASS authorizes promotion. UNKNOWN/STALE must never be treated as cleared errors; keep the campaign on hold until fresh evidence arrives.

## 10. Defining Failure Policies and Halt Thresholds

Campaigns must distinguish hard failures, soft warnings, and untrustworthy signals.

| Type | Examples | Action |
|---|---|---|
| Hard failure | Data corruption, duplicate charges, security incident, business invariant fail | Trigger global halt immediately |
| SLO failure | Errors/latency exceed hard threshold across consecutive defined windows | Global halt |
| Capacity failure | Pending Pods, OOM/restarts, or dependency saturation above threshold | Halt group/campaign per policy |
| Async failure | Oldest message age breaches SLA, DLQ spikes abnormally | Halt promotion and investigate |
| Soft warning | Metrics worse than baseline yet below hard limit | Hold wave, increase observation |
| Unknown/stale | Missing metrics, low samples, or stale telemetry collectors | Do not promote; hold and restore evidence |

Illustrative lab thresholds: Candidate error rate above 2% across two 5-minute windows, p95 above 300 ms across two windows, or consecutive synthetic transaction failures. Values must be calibrated to each service's SLO, traffic, and business criticality.

Hard failures like bad data or duplicate side effects can trigger an immediate halt without waiting for a metric window to finish. Never apply one generic threshold across all services.

## 11. Global Halt: Stopping the Campaign Across All Groups

When one group fails:

1. Log a failure event with campaign ID, group ID, release ID, and timestamp.
2. Transition the campaign to HALTING atomically or via compare-and-set.
3. Block the scheduler from dispatching new groups/waves.
4. Send halt signals to active pipelines/controllers.
5. Freeze promotions and traffic ramps across all groups.
6. Bring the failing group's Candidate exposure to a safe state per policy.
7. Handle in-flight requests, connections, and jobs.
8. Read actual state from each group and routing controller.
9. Record which groups halted, which are reconciling, and which are UNKNOWN.
10. Transition to HALTED only once zero new progression exists and active states are reconciled.

If multiple groups report failures nearly simultaneously, only the first transition wins to set the primary halt reason; subsequent failure events are still saved as evidence. Never discard the second failure because it may reveal a wider blast radius.

Illustrative coordinator pseudocode:

~~~text
on_group_failure(event):
    record_failure_event(event)

    changed = compare_and_set_campaign_state(
        campaign_id=event.campaign_id,
        expected_state="RUNNING",
        new_state="HALTING"
    )

    if changed:
        generation = increment_campaign_generation(event.campaign_id)
        cancel_pending_dispatches(event.campaign_id, generation)

    generation = read_current_generation(event.campaign_id)
    for group in list_active_groups(event.campaign_id):
        issue_idempotent_halt(
            group_id=group.id,
            generation=generation,
            idempotency_key=f"{event.campaign_id}:{group.id}:{generation}:halt"
        )

    reconcile_actual_state(event.campaign_id, generation)
~~~

This is illustrative logic, not a product API. Sending halt signals can fail or time out; the coordinator must retry idempotently, read actual state, and keep groups in UNKNOWN until confirmed. Never enter HALTED merely because dispatch calls finished sending.

## 12. Halting a Campaign Does Not Mean Rolling Back Everything

After a global halt, classify each group's state:

| Group State at Halt | Initial Action |
|---|---|
| Not started | Keep PLANNED, do not dispatch |
| In preflight | Stop before creating workloads if safe |
| Candidate created, 0% traffic | Hold or clean up per policy, do not promote |
| Mid-rollout/traffic shift | Halt next wave, reconcile routes and workloads |
| Already promoted and healthy | Hold current state, do not advance campaign |
| Already promoted, shares dependency with failing group | Assess blast radius; may require global containment |
| Unknown state | Block progression, gather state; never auto-resume |

Per-group rollback may suffice when the bug is isolated to one cohort with isolated data/dependencies. If the fault lies in a shared artifact, shared schema, or shared dependency, multiple promoted groups may be impacted and require campaign-wide rollback or roll-forward.

Never auto-roll back every group just because one group failed. Equally, never leave promoted groups untouched if evidence shows system-wide impact. Decisions require an incident/release owner and evidence.

## 13. Controlling In-Flight Workloads and Avoiding Race Conditions

A halt signal may arrive while a pipeline is creating resources, a controller is scaling replicas, or routing is updating. Handle these race conditions:

- A group is dispatched right before the campaign flips to HALTING.
- A pipeline retries after a timeout and recreates resources.
- A controller auto-continues because desired state still specifies Candidate.
- GitOps reconciliation re-applies Candidate after a manual rollback.
- A traffic weight update was sent, yet the routing API response was lost.
- A worker holding a lease keeps writing after the campaign halts.
- A group reports a delayed PASS after the campaign is already HALTED.

Safe design:

- Each campaign carries a generation/epoch that increments on halt or resume.
- Every action carries campaign ID, group ID, generation, and an idempotency key.
- Controllers reject actions carrying stale generations.
- Schedulers re-check campaign state right before dispatch.
- Each group persists actual state and last acknowledged action.
- Reconciliation loops converge resources to a HALTED-safe desired state.
- Late-arriving events are logged but never auto-trigger promotion.

If routing state is uncertain after a timeout, read back the live route before issuing the next command. Never blindly resend weight increments or decrements.

## 14. Handling Traffic, Sessions, and Connections During a Halt

Halting a campaign does not necessarily halt traffic. Separate these actions:

- Stop promotion: do not advance to the next wave/group.
- Freeze routing: keep current weights unchanged.
- Remove exposure: set Candidate weight to 0 if Candidate is unsafe.
- Drain: stop accepting new requests and wait for active connections.
- Roll back route: switch traffic back to verified Stable/Blue.
- Isolate: block Candidate from dangerous dependencies or egress.

For HTTP, inspect keep-alives, HTTP/2, gRPC, WebSockets, and sticky sessions. For internal service-to-service traffic, verify inter-service routing. For workers, manage consumer ownership separately; zeroing HTTP weight does not stop queue consumers.

Never drop Candidate weight to 0 if doing so aborts critical in-flight transactions without a drain path. Align graceful shutdown, timeouts, and retries.

## 15. Data Compatibility, Migrations, and Shared Dependencies

Multi-group campaigns often share databases, brokers, caches, or event schemas. One group can write data that another group reads.

Before the campaign:

- Apply Expand-Contract so old and new code work together.
- Verify producer/consumer schema compatibility.
- Decide whether migrations run once globally or per group.
- Use locks/leader election so migrations never run twice.
- Make backfills checkpointed and idempotent.
- Track which version wrote which records.
- Verify rollback compatibility so old code reads new data.
- Maintain compensation, roll-forward, or restore plans for irreversible steps.

If a destructive migration ran on a shared database, rolling back a single group may be unsafe even after routing that group back to Stable. Assess system-wide schema/data state before picking a recovery path.

Never mirror production messages to Candidate workers with side effects. Use sandbox streams, read-only consumers, or synthetic jobs for testing.

## 16. Capacity and Concurrency Across Groups

Running multiple groups concurrently can push peak resources beyond single-group estimates:

- Per-region node/VM capacity and quotas.
- Total database connections and query rates.
- Cache warm-up and memory.
- Broker consumers, partitions, and lag.
- Network egress and cross-zone bandwidth.
- Load balancer targets and connections.
- Telemetry ingestion and cardinality.
- Licensing and external API quotas.

A campaign should define:

- `maxConcurrentGroups`.
- `maxConcurrentWavesPerGroup`.
- Global resource budget.
- Per-region/per-cluster capacity reserves.
- Dependency concurrency limits.
- Rollback reserves.
- Warm-up and observation windows.

If all groups share one database, concurrency caps must account for aggregate connections and write load rather than just per-cluster CPU. During a global halt, do not blindly scale all Candidates to 0 if doing so drops in-flight jobs; follow workload shutdown semantics.

## 17. Observability at Group and Campaign Levels

Dashboards must drill down from campaign to ring, group, and version.

| Level | Metrics/Evidence |
|---|---|
| Campaign | State, halt reason, active groups, dispatch queue, elapsed time |
| Ring | Groups promoted/held/failed, ring observation duration |
| Group | Desired/ready/available replicas, Pod conditions, route weights |
| Version | RPS/job rate, errors, p95/p99, CPU/memory, restarts |
| Dependency | DB pool/latency, cache, broker lag, external APIs |
| Business | Synthetic transactions, invariants, order/payment/search success |
| Data | Schema version, migration state, reconciliation results |
| Recovery | Rollback targets, RTO, drain, in-flight work |
| Telemetry | Freshness, coverage, sample counts, alert delivery |

Include group and release/version dimensions on key metrics while controlling cardinality. Never put user IDs or personal data into labels.

An aggregate dashboard can hide a failing group. Promotion must rely on both group-level gates and campaign-wide gates, never solely on campaign averages.

## 18. Example Walkthrough: G2 Fails and the Whole Campaign Halts

Suppose the campaign runs sequentially:

| Time | Group | State | Outcome |
|---|---|---|---|
| T0 | G0 | Completed | Smoke tests and synthetics pass |
| T1 | G1 | Promoted | Canary 1% then 5%, sufficient samples |
| T2 | G2 | Deploying | Rolling Update on cluster A |
| T3 | G2 | Verifying | p95 breaches hard limit and error rate rises |
| T4 | Campaign | HALTING | Blocks G3/G4 dispatch, freezes promotions |
| T5 | G1 | Held | Exposure capped; assess shared dependency impact |
| T6 | G2 | Recovery | Route/rollout handled per rollback decision |
| T7 | Campaign | HALTED | All groups reconciled or marked UNKNOWN |

Concrete actions:

1. G2 detects a hard SLO failure in its gate.
2. Campaign coordinator logs the halt event and moves state to HALTING.
3. Scheduler rejects dispatching G3.
4. G1 at 5% does not advance to the next wave; route is held or reduced per policy.
5. G2 halts rollout progression, freezing/withdrawing Candidate exposure if required.
6. Check whether G0/G1 share the database/cache/API overloaded by Candidate.
7. Incident owner decides whether to roll back G2 alone or all affected groups.
8. Run recovery gates and record RTO.
9. Campaign resumes only after fresh approvals and fresh gates.

If G2 failed due to a cluster-A-specific bug while G1 stays healthy and isolated, G2 can roll back while G1 remains in a known-safe state. If the failure stems from a shared schema migration or shared dependency, all promoted groups must be evaluated.

## 19. Scope-Based Rollback Decision Matrix

| Root Cause | Possible Scope | Condition |
|---|---|---|
| Bad Candidate config in one group | Group rollback | Scoped config/secret, zero cross-group impact |
| Single-group node/zone failure | Group failover or rollback | Shared services and data remain healthy |
| Bug in shared artifact | May roll back all groups running artifact | Old version compatible with current data |
| Destructive schema migration | Never roll back code blindly | Choose roll-forward, compensation, or restore |
| Shared DB overload from Candidate | Global containment; may roll back multiple groups | Inspect connection/query load and data state |
| Security issue in image/dependency | Halt entire campaign and isolate groups | Assess exposure and credential scope |
| Stale telemetry in one group | Hold campaign | Restore evidence before promotion |
| Duplicate/lost jobs in worker group | Stop consumers and reconcile data | Verify ack/lease/idempotency/side effects |

Rollback scope is a decision driven by the dependency graph and data compatibility. "One group fails" always triggers a global halt under fail-fast policy, yet does not automatically dictate rollback scope.

## 20. Global Halt Runbook When One Group Fails

**Step 1 – Confirm Failure**

- Record campaign ID, release ID, group ID, and timestamp.
- Determine hard failure, SLO failure, or telemetry UNKNOWN.
- Capture relevant dashboards, alerts, logs, and events.

**Step 2 – Trigger Global Halt**

- Transition campaign state to HALTING.
- Block dispatch of new groups/waves.
- Send halt signals to pipelines and rollout controllers.
- Block promotions/traffic increases in other groups.
- Record action ID and generation.

**Step 3 – Reconcile Each Group**

- Unstarted groups: remain PLANNED.
- Active groups: halt progression and inspect workloads.
- Exposed groups: freeze or withdraw Candidate traffic per policy.
- Promoted groups: hold and evaluate dependency impact.
- Unresponsive groups: mark UNKNOWN, never assume halted.

**Step 4 – Protect Data and Side Effects**

- Inspect in-flight requests/jobs.
- Drain connections and consumers per semantics.
- Verify migrations, schemas, events, and checkpoints.
- Check for duplicate or missing side effects.
- Never reset offsets or purge queues merely to clear dashboards.

**Step 5 – Choose Recovery Scope**

- Roll back the failing group if blast radius is isolated.
- Roll back groups affected by a shared dependency/artifact.
- Roll forward or compensate if data is incompatible with old code.
- Abort the campaign if safe continuation is impossible.

**Step 6 – Verify Recovery**

- Health/readiness and synthetic transactions.
- Actual traffic share and serving version.
- Queue lag, oldest age, retries, and DLQ.
- Data invariants and reconciliation.
- Capacity, SLOs, and observation windows.
- Actual RTO and approvals.

**Step 7 – Close or Resume Campaign**

- Resume only with a new generation and fresh approval.
- Re-run stale gates.
- Record completed vs. remaining group checkpoints.
- Mark ABORTED/COMPLETED only with full evidence.

## 21. Capstone Exercise: Deploying 5 Groups and Halting When G2 Fails

Execute in staging/lab using simulated services, synthetic data, and sandbox dependencies. Never run fault injection on production.

### Part A — Prepare Campaign

1. Build Stable `4.8.2` and Candidate `4.9.0` with distinct image digests.
2. Record config revision, schema version, and event version.
3. Define campaign G0–G4 per the table in Section 2.
4. Select a strategy per group and record rollback targets.
5. Set `maxConcurrentGroups = 1` for clear observation.
6. Configure fail-fast: a hard failure in one group halts the entire campaign.
7. Build dashboards broken down by campaign/group/version.
8. Verify Candidate lacks permissions to trigger production side effects.

### Part B — Run Initial Rings

1. Deploy G0 via Blue-Green in staging.
2. Run health, smoke, and synthetic transactions.
3. Promote G0.
4. Deploy G1 via Canary at 1%, then 5%.
5. Wait for sufficient samples and observation window.
6. Promote G1 while keeping the campaign open.
7. Start G2 via Rolling Update.
8. Record ReplicaSet mix, surge, ready Pods, and traffic.

### Part C — Inject Fault at G2

1. In the sandbox, inject elevated Candidate latency or readiness failure.
2. Verify hard gates catch the fault.
3. Trigger global halt.
4. Verify campaign moves from HALTING to HALTED.
5. Verify G3 and G4 were never dispatched.
6. Verify G1 did not ramp traffic/waves.
7. Verify G2 stopped advancing rollout or gaining exposure.
8. Reconcile actual state across all groups.

### Part D — Choose and Execute Recovery

1. Determine whether the fault is local to G2 or hits a shared dependency.
2. Check schemas, events, workers, and side effects.
3. Decide whether to roll back G2 or a wider scope.
4. Execute route/workload recovery matching G2's strategy.
5. Run health, business, and data gates.
6. Record RTO and recovery evidence.
7. Choose to resume the campaign under a new generation or abort.

### Part E — Repeat Drill with Shared Dependency Fault

1. Reset the lab to baseline.
2. Run the campaign again through G1.
3. Inject shared database latency as G2 begins.
4. Check whether already-promoted groups are impacted.
5. Trigger global halt as soon as gates confirm.
6. Determine rollback/containment scope from the dependency graph.
7. Compare against the single-group failure run.

### Recording Sheet

| Item | Evidence to Record |
|---|---|
| Campaign | ID, generation, release digest |
| Group plan | G0–G4, rings, targets, owners, strategies |
| Concurrency | Max active groups/waves |
| Gates | Thresholds, samples, observation windows |
| Failure | Group, signal, severity, timestamp |
| Halt | State transitions, generation, action ID |
| Dispatch | Groups/waves executed vs. blocked |
| In-flight | Requests, connections, workers, jobs |
| Routing | Weights/targets before and after halt |
| Data | Schema/event versions, migrations, invariants |
| Recovery | Group/global scope, rollback/roll-forward |
| Timing | Detection, halt, reconcile, RTO |
| Result | PASS / FAIL / INCONCLUSIVE and action items |

## 22. Capstone Evaluation Rubric

| Competency | Weight | Passing Evidence |
|---|---:|---|
| Campaign/group model | 10% | Distinguishes campaign, ring, group, wave, and checkpoint |
| Strategy selection | 10% | Picks appropriate strategy for each group's constraints |
| Promotion gates | 15% | Gates enforce thresholds, samples, freshness, and business signals |
| Global halt | 20% | Blocks dispatches/promotions and reconciles all groups |
| In-flight handling | 10% | Safely handles traffic, connections, workers, and jobs |
| Data compatibility | 10% | Schemas/events/migrations and idempotency checked |
| Recovery decision | 10% | Rollback scope grounded in dependencies and evidence |
| Observability/audit | 5% | Timeline, action IDs, generation, and evidence present |
| Runbook/communication | 10% | Roles, decisions, RTO, and sign-offs clear |

Scores evaluate lab mastery. Hard-gate breaches such as data loss, uncontrolled duplicate side effects, failure to halt new groups, or unverified routing states are serious defects that must be remediated before passing.

## 23. Completion Criteria

The capstone passes when learners demonstrate:

- Campaign records release identity, group list, order, concurrency, and owners.
- Recreate, Rolling Update, Blue-Green, and Canary are applied appropriately per group.
- Each group has dedicated health, SLI, business, data, and recovery gates.
- One group hard failure triggers global halt under fail-fast policy.
- Zero new groups/waves dispatch once the campaign enters HALTING.
- Running groups neither increase traffic nor continue promotions.
- Traffic, sessions, connections, and workers are handled according to actual state.
- Promoted groups are evaluated for dependency impact rather than rolled back blindly.
- Schemas, events, queues, migrations, and side effects are protected.
- Campaign controller handles idempotency, stale generations, and race conditions.
- UNKNOWN/STALE telemetry is never treated as PASS.
- Group vs. global rollback decisions include evidence and approvals.
- Recovery gates, RTO, data reconciliation, and observation windows are verified.
- Post-drill runbooks, timelines, audit records, and action items exist.

A multi-group rollout campaign is safe only when progression is governed by checkpoints and evidence at both group and campaign levels. When one group fails, fail-fast must halt all new progression, while recovery still requires understanding each workload's traffic, dependencies, and data state. Separating global halt from rollback scope lets operations stop the campaign quickly, preserve critical state, and select targeted recovery instead of introducing uncontrolled changes.
