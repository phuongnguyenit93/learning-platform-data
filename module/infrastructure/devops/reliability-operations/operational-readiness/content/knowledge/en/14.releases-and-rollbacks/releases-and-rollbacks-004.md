# Choosing Rolling, Canary, or Blue-Green Deployment by Context

A deployment strategy determines how a new version enters production, how traffic shifts to that version, and how the team responds when signs of degradation appear. Rolling, canary, and blue-green deployments can all reduce release risk, yet each introduces a different coexistence pattern, infrastructure requirement, and rollback capability. Choosing the right strategy depends on service criticality, architecture, data compatibility, traffic volume, spare capacity, fault detection time, and rollback feasibility.

In Operational Readiness, the question is not just "which strategy does the tool support?" but "can the service deploy that way while maintaining SLIs/SLOs, data integrity, and safe operations?". Even a small rollout can cause widespread failures if all versions write to an incompatible schema. Blue-green can shift traffic quickly, yet it cannot enable safe rollback if the new version has written data the old version cannot read. Rolling saves resources, yet it prolongs the period where two versions coexist.

This lesson belongs to the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module and guides choosing between rolling deployment, canary deployment, and blue-green deployment by real-world context. It connects release strategies with capacity, data compatibility, observability, SLOs, rollbacks, runbooks, and Go/No-Go decisions.

## What Problem Do the Three Strategies Solve?

All three strategies change running versions without necessarily taking down the entire service. The differences lie in how instances are replaced and how traffic reaches the new version.

| Strategy | Deployment Method | Traffic Shifting | Key Characteristics |
|---|---|---|---|
| Rolling deployment | Replaces old instances with new ones in batches | Traffic continues flowing through the endpoint/service; the pool of healthy instances shifts gradually | Sequential rollout, does not require two full environments, but includes a coexistence period |
| Canary deployment | Deploys the new version to a small separate group | Only a small percentage of traffic or a user cohort is routed to canary, then increased gradually | Limits initial blast radius and evaluates with real production traffic |
| Blue-green deployment | Provisions a new environment parallel to the current one | Shifts partial or all traffic from blue to green via router/load balancer | Clean cutover, can route traffic back to the old environment if data state is compatible |

Strategies can be combined. For example, a team can perform rolling deployments within each blue/green environment, or use a canary to test green before shifting full traffic. Labels matter less than actual mechanics: which version receives traffic, where data is written, how many versions run concurrently, and what conditions halt the rollout.

## Rolling Deployment: Replacing Instances in Batches

Rolling deployment updates a subset of instances at a time. The orchestrator creates new instances, waits for health/readiness checks to pass, and then terminates old instances per rollout configuration. This repeats until all instances run the new version.

### When Is Rolling Appropriate?

Rolling is generally appropriate when:

- The service is stateless or session state resides in a shared store with a stable contract.
- Old and new versions can coexist, reading and writing the same schema and protocol during rollout.
- Sufficient capacity exists to replace instances while serving load, even while some instances are starting up.
- Readiness probes accurately reflect traffic-handling capability and shutdown supports request draining.
- The team wants to avoid duplicating the entire environment.
- The rollout can be divided into small batches and halted when guardrails breach thresholds.

Rolling is typically a sensible choice for stateless APIs with backward-compatible changes, workers with proper drain procedures, and services able to scale replicas temporarily. It is also practical when the platform provides reliable rolling updates and the team understands orchestrator behavior.

### Risks and Limitations

For a period of time, both old and new versions receive traffic simultaneously. Therefore, check the compatibility matrix across application/schema, producer/consumer, cache/session, and configuration. If the new version writes values the old version cannot parse, rolling back or continuing processing on old instances can fail.

Rolling can also reduce available capacity during updates. If new instances take several minutes to boot or warm caches, ready instance count may drop below normal. Setting `maxUnavailable` too high reduces serving capacity; setting `maxSurge` too low prolongs the rollout; setting surge too high can overload databases, brokers, or quotas due to concurrent connections.

For workers, rolling can result in two versions consuming from the same queue concurrently. Ensure payloads, checkpoints, locks, leases, and idempotency remain compatible. If workers cannot run concurrently, implement pause/drain mechanisms or a separate ordered rollout.

### Conditions to Verify

- Readiness succeeds only when the instance can actually handle new requests.
- Old instances drain before termination; in-flight requests have safe timeouts and retries.
- `maxUnavailable`, `maxSurge`, batch size, and wait times are grounded in real capacity.
- Pod disruptions, autoscaling, and the rollout controller do not induce excessive concurrent churn.
- Old versions can read newly written data during coexistence, or new writers refrain from emitting incompatible formats.
- Database migrations follow expand-contract; destructive operations are separated from binary rollouts.
- Stop criteria and rollout pause capability exist when SLIs/SLOs degrade.

## Canary Deployment: Testing the New Version on a Slice of Traffic

Canary routes the new version to a small slice of traffic or users before expanding. The team compares canary behavior against a baseline or control group, then decides whether to proceed, hold percentage, halt, or roll back.

Canary routing can be based on traffic percentage, tenant, region, user cohort, headers, cookies, or a selected instance group. Cohort assignment must be stable and intentional; if the same user continuously bounces between old and new versions, sessions or user experiences may become inconsistent.

### When Is Canary Appropriate?

Canary is especially useful when:

- Changes carry behavioral or performance risks that pre-production tests cannot fully eliminate.
- Traffic volume is sufficient for canary samples to reflect real behavior and detect anomalies quickly.
- Infrastructure supports routing a slice of traffic to the new version.
- Telemetry distinguishes versions, cohorts, or traffic groups.
- Expansion can be halted and traffic reverted to the stable version quickly.
- Changes can be scoped by tenant, region, endpoint, or request type.

Canary fits business logic changes, performance optimizations, dependency changes, or configurations affecting specific journeys. It is also valuable when teams want to validate real production load and behaviors difficult to reproduce in staging.

### Choosing Canary Cohorts and Percentages

No single canary percentage fits every service. Starting percentages depend on blast radius, total traffic, variance, criticality, and isolation capability. High-traffic services can gather large enough samples at small percentages; low-traffic services may need longer observation windows or supplemental synthetic traffic.

When choosing cohorts, consider:

- Are internal users or pilot tenants representative of real workloads?
- Do large tenants or special customers generate distinct traffic patterns?
- Can assignment remain sticky so related requests from the same user reach the same version?
- Does the canary access dependencies and network zones equivalent to production?
- Is there a risk of selecting an easy or lightly used group, causing bugs to surface only in the remaining population?
- Should a control group running the old version be maintained for comparison over the same timeframe?

Tenant-based canaries offer stronger isolation, but avoid picking a single tenant if their usage is unrepresentative. Request-percentage canaries distribute widely, though multi-request transactions may cross both versions unless routing is sticky.

### Progressive Delivery and Canary Analysis

A canary rollout typically increments traffic in steps, e.g., 1%, 5%, 10%, 25%, 50%, then 100%. These percentages are illustrative; ramp speed must reflect sample volume, observation duration, and risk. Do not advance percentages solely because a timer elapsed if telemetry is insufficient or unexplained alerts remain active.

At each step, compare:

- Availability and error rates per endpoint/operation.
- Latency p50, p95, p99, and timeouts.
- Throughput, concurrency, queue age, and saturation.
- Retry rates, circuit breakers, dependency errors, and fallbacks.
- Business metrics such as payment success rate, completed orders, or duplicate transactions.
- Error logs/traces segmented by release version and cohort.
- Resource cost, cache hits, and database load.

Analysis must account for time-of-day baselines. Peak-hour traffic naturally exhibits higher latency than off-peak hours even without a release fault. Compare canary and control within the same time window or adjust for request mix, region, and tenant where appropriate.

### Limitations of Canary

Canary does not guarantee catching every bug. A rare bug occurring only for one large tenant or manifesting after several hours might not appear in a small cohort. Data corruption can accumulate silently even without rising error rates. Canaries also require extra capacity because the new version runs in parallel and may increase connection counts or cache footprint.

If both versions write data simultaneously, canaries require compatible schemas and semantics. Never use a small traffic percentage to justify destructive migrations or irreversible changes. If the new version produces data unreadable by the old version, prepare a forward fix or recovery plan before starting the canary.

## Blue-Green Deployment: Parallel Environments and Cutover

Blue-green maintains two environments capable of serving the same service. One currently serves traffic (blue), while the other is updated and tested (green). Once green meets criteria, a router or load balancer shifts traffic to green. Blue can be retained for a period to enable reverting if data state and dependencies permit.

### When Is Blue-Green Appropriate?

Blue-green is generally appropriate when:

- A clean cutover and brief traffic-switching window are needed.
- Compute capacity permits provisioning or maintaining two parallel environments.
- Traffic can be routed between environments without major disruption.
- Green can be verified prior to receiving user traffic.
- Data state is shared or synchronized compatibly.
- The team needs to retain the old environment during a post-cutover observation window.

Blue-green helps services requiring full-stack verification, major platform or runtime upgrades, or transitions with a clearly identifiable cutover point. It can shorten traffic-switching time compared to rolling deployments, but it does not automatically make data migrations faster or data rollbacks safe.

### Risks and Limitations

Compute costs may nearly double while both environments coexist. Shared databases, caches, brokers, and dependencies can still become bottlenecks. If both blue and green run workers or schedulers simultaneously, jobs might run twice or duplicate events may be emitted.

Cutover requires checking DNS TTLs, connection draining, sessions, cookies, WebSockets, long-running requests, and external endpoints. If users have environment-bound sessions, shifting traffic may demand a shared session store or session forwarding. If green writes to a shared database, blue must be able to read those changes if traffic needs to roll back.

Blue-green can also foster false confidence when green only passes smoke tests without real traffic or request mixes. After cutover, monitor guardrails and preserve switch-back capability for the defined window.

### Conditions to Verify

- Do blue and green have the right configuration, secrets, certificates, networks, and dependency versions?
- Has green passed smoke tests and readiness checks before receiving production traffic?
- Can traffic shift incrementally or via full cutover? Who has authority to execute?
- How are sessions, tokens, caches, connections, and long-lived requests handled?
- Do workers, schedulers, and consumers run concurrently in both environments? If so, what is the ownership mechanism?
- Are database and event schemas compatible while blue and green coexist?
- Are capacity and quotas sufficient for both environments running concurrently?
- How long is blue retained, what allows decommissioning it, and what forces a rollback?
- If green has written new data, can blue continue operating safely?

## Comparing and Choosing by Context

| Criterion | Rolling | Canary | Blue-Green |
|---|---|---|---|
| Blast radius limitation | By batch of instances replaced each wave | By traffic percentage/cohort receiving new version | By environment scope and traffic level shifted to green |
| Infrastructure demand | Typically lower than blue-green; may need surge capacity | Requires running a canary group alongside baseline | Typically highest due to maintaining two environments |
| Version coexistence | Present during instance replacement | Present throughout canary phase | Present before and after cutover while blue is retained |
| Production observability | Version-based, though new traffic grows with instance count | Requires separate canary/control analysis and guardrails | Requires monitoring green post-cutover and comparing against blue/baseline |
| Full traffic switch speed | Generally gradual | Incremental across stages | Can be fast at cutover |
| Traffic rollback capability | Relies on redeploying old instances or rollout controller | Reduce percentage to 0 or route back to baseline | Switch router back to blue if data is compatible |
| Best suited for | Compatible changes, stateless services, frequent rollouts | Changes needing real-traffic verification with segmentation | Major stack changes, clean cutovers, sufficient parallel capacity |
| Specific risks | Old/new versions accessing shared schema; capacity shifts per batch | Unrepresentative samples, weak signals, wrong cohorts, or canary side effects | Cost, environment drift, shared state, and rollback after green writes data |

### Quick Decision Matrix

| Context | Often Suitable Strategy | Critical Conditions |
|---|---|---|
| Stateless API, additive changes, multiple replicas, solid readiness | Rolling | Compatible schema/API and calculated surge/unavailable limits |
| Algorithmic or logic change risking specific user journeys | Canary | Representative cohorts, versioned telemetry, and rapid halt capability |
| Runtime or platform upgrade requiring full-stack verification before cutover | Blue-green | Sufficient capacity, synchronized environment configs, and compatible shared data |
| Low-traffic service unable to gather rapid canary samples | Rolling or blue-green with synthetic/functional validation | Do not conclude from tiny statistical samples; ensure adequate observation time |
| Long-running message workers unable to run two versions concurrently | Batched rolling with drain or blue-green with separate ownership | Prevent two consumers from processing identical work outside design |
| Destructive database migration | No strategy makes it safe on its own | Expand-contract, backup/restore, rollback boundary, and separate data transition plan |
| System needing two versions ready for instant traffic rollback | Blue-green or canary with dedicated baseline | Old version must read new data with no irreversible side effects |
| Infrastructure constrained by quota or cost | Rolling | Adequate minimum headroom and throttled instance replacement rate |
| Change impacting only one region or tenant | Region/tenant-scoped canary | Grouping reflects true risk without skewing overall SLOs |

This matrix offers initial guidance. Final decisions must account for specific dependencies, data, traffic, and recovery targets. A service might use rolling for application updates, canary for traffic validation, and blue-green for platform changes; document the actual mechanism in the release plan.

## Key Decision Factors to Evaluate

### Criticality and Blast Radius

Services supporting core journeys, financial data, or cross-region operations typically require slower rollouts, tighter guardrails, and clearer stop mechanisms. Yet even a low-criticality service can be a shared dependency; an outage there may cascade across many systems.

Assess affected users, tenants, regions, data, and dependencies. If a canary limits HTTP traffic but still writes to a shared database, the data blast radius can exceed the traffic percentage. If a worker runs global reconciliation, a single canary instance could modify data for every tenant. Analyze along real impact paths, not just request percentages.

### Data Compatibility

Before picking a strategy, verify whether old and new versions can concurrently read/write schemas, events, caches, and sessions. For rolling and canary, coexistence is usually an immediate requirement. For blue-green, both environments may also share a database and write concurrently during traffic transitions.

Apply expand-and-contract to schemas: expand first, deploy compatible versions, backfill and reconcile, switch readers/writers, and contract only after the compatibility window closes. Do not bundle destructive migrations into binary rollouts if rollback might still be needed.

### Capacity and Scaling Time

Calculate capacity when old and new versions run simultaneously. Rolling can lower available instance counts; canary adds instances and extra connections; blue-green requires capacity for nearly two full environments. Check database connections, cache memory, broker consumers, API quotas, IPs/ports, and cloud limits.

If autoscaling takes several minutes, do not rely on scale-out to absorb bursts appearing within seconds. Maintain headroom, pre-warm pools, or throttle rollouts. Prevent green or canary environment creation from saturating shared dependencies.

### Observability and Detection Capability

A strategy only reduces risk if the team detects faults before the blast radius expands. Maintain version-labeled metrics, logs/traces, SLI/SLO dashboards, business KPIs, and alert routing. Canary requires cohort comparison; blue-green requires tracking what traffic green receives; rolling requires identifying whether errors cluster on new instances.

Choose observation windows based on traffic and behavior. A fault occurring once per 10,000 transactions cannot be reliably evaluated after a few dozen requests. A daily job must be observed over at least one relevant cycle or tested separately. Never shorten observation windows just to make the rollout pipeline finish faster.

### Rollback and Forward Recovery Capability

Rollback can mean shifting traffic to the old version, redeploying the previous artifact, toggling a feature flag, or issuing a forward fix. However, binary rollback does not reverse written data. For data changes, define rollback boundaries and how new data will be handled.

If operations produce external side effects like payments, emails, webhooks, or hardware commands, reverting traffic cannot recall already executed side effects. Design idempotency, outboxes, compensation, or separate business reconciliation workflows. Release plans must distinguish traffic rollback, application rollback, and data recovery.

## Process for Selecting and Approving a Deployment Strategy

```mermaid
flowchart TD
    A[Assess change and blast radius] --> B[Verify data/API/message compatibility]
    B --> C[Evaluate capacity and routing capability]
    C --> D[Assess telemetry, guardrails, and rollback]
    D --> E{Need cohort-based production traffic validation?}
    E -- Yes --> F[Select Canary or cohort rollout]
    E -- No --> G{Need full parallel stack provisioned?}
    G -- Yes --> H[Select Blue-Green]
    G -- No --> I[Select Rolling]
    F --> J[Rehearse and approve release plan]
    H --> J
    I --> J
    J --> K[Deploy in steps and monitor SLIs/SLOs]
    K --> L{Guardrails met?}
    L -- Yes --> M[Continue expanding or finalize cutover]
    L -- No --> N[Halt, roll back traffic, or forward fix]
    N --> O[Reconcile data and record findings]
```

### Step 1: Describe the Change

Record artifacts/versions, schema migrations, API/event changes, configuration, feature flags, dependencies, and impacted user journeys. Distinguish code changes, data changes, and infrastructure changes. Identify operations with side effects or irreversible consequences.

### Step 2: Build a Compatibility Matrix

List combinations of application versions, schemas, producers/consumers, caches/sessions, and external clients that may coexist. Identify permitted combinations, forbidden combinations, and test evidence. If compatibility is unproven, adjust rollout ordering or create separate migration steps.

### Step 3: Evaluate Capacity and Topology

Calculate instance counts at each stage, capacity upon losing an instance/zone, connection pools, cache footprint, queue throughput, and quotas. For blue-green, calculate cost and resources for both environments. For canary, account for dual-version load and overhead. For rolling, determine minimum capacity while a batch is unavailable.

### Step 4: Define Guardrails and Success Criteria

Set thresholds for error rate, latency, availability, business success, retries, queue age, saturation, and key dependencies. Specify measurement windows, traffic groups, monitors, pause conditions, and rollback conditions. If data is missing or telemetry fails, do not automatically treat it as healthy.

### Step 5: Rehearse in an Appropriate Environment

Run deployment rehearsals, migrations, rolling/canary/blue-green routing, readiness, draining, and rollback in staging or a production-like environment. Check permissions, secrets, DNS, certificates, quotas, pipelines, and runbooks. For changes verifiable only in production, use a small canary or an approved conditional cutover.

### Step 6: Approve and Deploy

The release manager or authorized approver confirms scope, timing, on-call personnel, dependencies, stop conditions, and contact details. Execute steps as defined; never expand scope if guardrails fail or sample size is insufficient.

### Step 7: Close Rollout and Update Readiness

Once rollout completes, verify actual running versions, schemas, workers, jobs, and clients. Close or maintain the compatibility window based on evidence. Update runbooks, dashboards, capacity models, and action registers. Decommission old environments only after the rollback retention period ends and approval is granted.

## Guardrails, Pauses, and Rollbacks

A deployment strategy requires explicit actions when faults appear. Guardrails should include both technical signals and business outcomes.

| Signal | Example Actionable Condition | Common Action |
|---|---|---|
| Error rate | Increases above threshold relative to baseline or control | Pause rollout, reduce canary traffic, or revert to stable version |
| Latency | p95/p99 increase breaching SLO | Halt percentage ramp, inspect dependencies and saturation |
| Business KPI | Completion rate or payment success rate drops | Halt rollout, inspect data and business journeys |
| Data integrity | Duplicate, missing, mismatch, or invariant violation | Stop relevant writers/consumers, preserve evidence, and run data recovery procedure |
| Dependency saturation | Connection pool, quota, queue age, or I/O exceeds threshold | Slow rollout rate, shed load, or scale per plan |
| Retry amplification | Retry ratio and attempts/request surge rapidly | Reduce/disable non-essential retries, open breakers, protect dependencies |
| Observability gap | Metrics/traces or alerts lack reliable data | Pause expansion until evaluation capability is restored |

Never apply a single threshold across all services. Calibrate thresholds to SLOs, baselines, traffic volume, and impact severity. If a canary has too little traffic to evaluate, extend observation windows or run supplemental tests—never interpret "no errors seen" as "proven safe."

### Distinguishing Pause, Rollback, and Roll-Forward

- **Pause:** halt rollout expansion to hold the current state and investigate. Useful when signals are ambiguous or faults are not yet critical.
- **Traffic rollback:** route requests away from the new version or revert router to the old environment. Verify the old version can read newly written data.
- **Application rollback:** redeploy the previous artifact or restore the old version. May be unnecessary or unsafe if the schema has changed.
- **Roll-forward:** release a subsequent fix when reverting to the old version is unsafe or does not resolve the root cause.
- **Data recovery/compensation:** restore or repair data and reverse business transactions via controlled workflows. This is a separate step, not synonymous with binary rollback.

Plans must designate decision-makers and incident communication paths. Never let pipelines automatically roll back data or execute destructive down migrations simply because a health check failed.

## Strategy Selection Examples Across Three Scenarios

### Scenario 1: Stateless Profile API with Additive Changes

A profile API runs multiple replicas, session data lives in a shared session store, and the release merely adds an optional response field. The database schema is expanded compatibly; legacy clients ignore unknown fields. The service features readiness probes, graceful shutdown, and versioned dashboards.

Rolling is suitable because it replaces instances in batches without duplicating the entire environment. The team configures low `maxUnavailable`, ensures surge capacity, tracks errors by version, and keeps the schema compatible throughout the rollback window. If telemetry shows errors appearing solely on new instances, halt the rollout and return updated batches to the stable artifact.

### Scenario 2: Pricing Algorithm Change

A release modifies the pricing algorithm, potentially affecting specific order types and tenants. Bugs may not cause HTTP failures; they might compute wrong prices while still returning HTTP 200. A tenant- or cohort-based canary lets the team compare pricing outcomes between the new version and baseline while tracking business invariants and order adjustment rates.

The team starts with internal users or selected pilot tenants, then ramps up as sample size and metrics pass. Use shadow comparisons or reconciliation before permitting real side effects if possible. If discrepancies appear, stop the canary and disable the feature flag or route back to old logic. Never rely solely on error rates to decide.

### Scenario 3: Full-Stack Runtime and Configuration Upgrade

A service needs to upgrade its runtime, base image, security agent, and ingress configuration. The team wants to validate the entire new stack in an isolated environment before shifting traffic. Blue-green fits if compute, databases, and shared quotas can sustain parallel operation, and green can be safely smoke-tested.

Before cutover, verify networking, certificates, identity, observability, migrations, and sessions. Shift traffic incrementally if supported by the router. Retain blue throughout the observation window; if green fails while data remains compatible, revert traffic to blue. If green has written data in a new format, follow the rehearsed compatibility plan rather than simply flipping the router.

## Release Plan Template

The YAML below illustrates how to document strategy, conditions, and evidence. It is not a mandatory schema for a specific tool; organizations can map it into their release management or pipeline system.

```yaml
release:
  service: example-api
  version: "2026.12.0"
  owner: "service-owner"
  strategy: canary
  scope:
    regions:
      - region-a
    initial_traffic_percent: 5
    progression:
      - 5
      - 10
      - 25
      - 50
      - 100
  compatibility:
    old_app_with_new_schema: verified
    new_app_with_old_data: verified
    rollback_after_new_writes: verified
  capacity:
    surge_available: true
    dependency_quota_verified: true
  guardrails:
    error_rate: "approved-threshold"
    latency_p95: "approved-threshold"
    business_success_rate: "approved-threshold"
    observation_window: "defined-per-step"
  actions:
    on_guardrail_breach: pause_and_assess
    rollback_owner: "release-manager"
    data_recovery_runbook: "runbook-reference"
  evidence:
    compatibility_test: "test-report-reference"
    load_test: "capacity-report-reference"
    rollback_rehearsal: "exercise-reference"
```

Thresholds and paths in the example are placeholders. Real release plans must specify quantitative thresholds, observation windows, cohorts, decision-makers, rollback conditions, and accessible evidence links. Use `verified` only when backed by corresponding test results.

## Integrating Strategy Selection into Operational Readiness Review

ORR must evaluate the deployment strategy within the service's architectural and risk context. Reviewers should verify:

1. Why does the chosen strategy fit the blast radius, traffic profile, topology, and current capacity?
2. Are old/new versions, schemas, APIs, messages, caches, and sessions compatible throughout the entire coexistence window?
3. Are capacity, quotas, and networking sufficient for rolling surges, canary, or blue-green?
4. Do readiness, liveness, startup, and graceful shutdown support the strategy?
5. Does canary have representative cohorts, versioned telemetry, and reliable baseline/control groups?
6. Does blue-green control sessions, workers, schedulers, shared databases, and cutover?
7. Does rolling define `maxUnavailable`/surge limits, batch size, and drain timeouts?
8. Do technical and business guardrails specify thresholds, windows, and monitors?
9. Can the team pause, roll back traffic, roll back applications, or roll forward per runbook?
10. Has rollback after new-version data writes been rehearsed?
11. Are rollback boundaries and contract/destructive migration conditions clearly defined?
12. Is there a plan for retaining or decommissioning old environments, cleaning up resources, and updating capacity models?

Evidence can include deployment rehearsals, compatibility matrices, migration plans, canary analyses, blue-green cutover tests, rolling update reports, capacity calculations, dashboards, rollback exercises, and runbooks. Each artifact of evidence must link to the release candidate, environment, configuration, and test scope.

If a strategy works only when all instances swap simultaneously while production cannot guarantee that, or if rollback is merely described without verifying data, that constitutes a readiness gap. The team must adjust the plan, add tests, or limit release scope under authorized approval.

## Selection and Verification Checklist

- [ ] Described changes, blast radius, business journeys, and impacted dependencies.
- [ ] Identified versions and components that may coexist during rollout.
- [ ] Verified compatibility matrix across application, schema, API, messages, cache, and sessions.
- [ ] Assessed capacity, surge, quotas, and shared dependencies for each stage.
- [ ] Selected rolling, canary, or blue-green based on specific requirements with documented rationale.
- [ ] Rolling includes proper readiness, draining, batch size, and unavailable/surge limits.
- [ ] Canary includes cohorts, percentages, observation windows, baseline/control, and business KPIs.
- [ ] Blue-green includes green validation, cutover, sessions, workers, shared state, and blue retention time.
- [ ] Data migrations follow expand-contract; destructive steps are separated and approved.
- [ ] Technical/business guardrails and pause/rollback conditions are quantified.
- [ ] Traffic/application/data rollbacks are distinguished and assigned owners.
- [ ] Rollback after new-version writes has been tested or has a forward-recovery plan.
- [ ] Dashboards, alerts, runbooks, on-call personnel, and escalation contacts are in place.
- [ ] Plan exists to close compatibility window, clean up resources, and update documentation post-release.

Non-applicable items must state a rationale. Passing items require release-linked evidence. Do not mark a strategy safe simply because a pipeline completed; data, business journeys, SLIs/SLOs, and recovery capabilities must be verified.

## Common Mistakes

- **Choosing strategies by habit:** one deployment pattern does not fit every topology and risk level. Assess blast radius, data, capacity, and observability first.
- **Assuming rolling means zero downtime by default:** faulty readiness, insufficient capacity, or non-draining shutdowns cause failures. Test lifecycle and batch limits.
- **Assuming a 5% canary is always safe:** 5% traffic can still write shared data or hit a global dependency. Analyze blast radius along data and side-effect paths.
- **Advancing canary by the clock without checking sample size:** short windows may lack sufficient requests or miss periodic jobs. Base progression on sample size, behavior, and guardrails.
- **Treating blue-green as instant data rollback:** routers only shift traffic; they do not undo transactions or schemas. Test compatibility and data recovery.
- **Omitting dual-environment capacity calculations:** blue-green or canary can overload databases/quotas. Account for shared dependencies and connections.
- **Running workers in both blue and green:** jobs or messages may be processed twice. Manage ownership, leases, and idempotency.
- **Monitoring only HTTP errors:** business or data errors can still return 200. Track business KPIs and invariants.
- **Rolling back binaries while keeping incompatible data:** old versions fail to read new data. Use expand-contract and define rollback boundaries.
- **Deleting the old environment too early:** loses the ability to revert traffic when late errors emerge. Retain according to observation window and policy.
- **Lacking clear decision-makers:** pipelines auto-proceed or execute inappropriate rollbacks. Designate release owners, incident commanders, and explicit authority.
- **Failing to update runbooks after rehearsals:** production procedures remain tied to outdated assumptions. Log findings and re-verify after fixes.

Choosing between rolling, canary, or blue-green is a decision about how to bound risk throughout a version transition. When the team understands coexistence duration, required capacity, data compatibility, observability methods, and rollback conditions, the deployment strategy becomes a verifiable pillar of Operational Readiness. A release should expand only when evidence at every step shows the service continues to meet quality objectives and clear remediation paths exist if results fall short.
