# Testing a New Version with a Subset of Users Before Expanding

Within the DEVOPS_INTERNAL_DEVELOPER_PLATFORM module, an Internal Developer Platform (IDP) helps developers create services, provision resources, and deploy through standardized paths. When a new version of an application, template, adapter, or platform capability is ready, exposing it to all users simultaneously can introduce significant risk. A minor defect in configuration, dependencies, or new behavior can affect hundreds of services, multiple teams, and multiple environments.

Progressive rollout is the practice of releasing to small groups first and expanding only when sufficient evidence shows the new version is performing well. Instead of shifting all traffic or all users immediately, the release team starts with a clearly scoped cohort, observes technical and business metrics, stops if anomalies appear, and only then increases scope. This limits blast radius and surfaces defects under real usage conditions.

Testing a new version with a subset of users is not merely setting a rollout percentage to 5%. You must define who belongs in the test cohort, which version is being tested, which features they are exposed to, what data is recorded, what criteria permit expansion, and who holds authority to halt. A strong rollout has a representative cohort, stable assignment, measurable guardrails, an appropriate observation window, and a verified rollback plan.

## What Is Progressive Rollout?

Progressive rollout is the gradual increase of exposure to a new version across stages. Each stage has its own goal, cohort, observation window, and continuation criteria. The version expands only when predefined conditions are met.

A common flow:

1. Validate artifacts, configs, migrations, and dependencies prior to release.
2. Deploy to an internal group or test environment.
3. Open to a small pilot cohort with owners and feedback channels.
4. Expand by percentage or ring as long as guardrails hold.
5. Expand to the entire target population.
6. Monitor post-release and retire temporary rollout mechanisms.

Progressive rollout can apply across multiple layers:

- **Application version:** running a new binary or container image on a subset of instances.
- **Traffic routing:** directing a fraction of requests to the new version.
- **Feature flag:** enabling new behavior for a group of users, teams, or tenants.
- **Platform capability:** opening an IDP capability to a few teams first.
- **Template/version:** allowing pilot teams to use a new template before making it default.
- **Adapter/provider:** trialing a new integration with select services or projects.

These layers can be combined. For example, deploy a new version of `order-api` onto a canary pod group while enabling the new checkout behavior only for a small cohort. That separates code deployment risk from product behavior risk.

## Distinguishing Rollout, Canary, and Experiment

These terms are often used closely together yet answer different questions.

| Practice | Primary question | How groups are chosen | Expected outcome |
| --- | --- | --- | --- |
| Progressive rollout | Is the version safe to expand? | Gradually by ring, percentage, or tenant | Expand or pause/rollback |
| Canary release | Is the new version stable under real traffic? | A fraction of instances or traffic | Compare health between canary and baseline |
| Feature rollout | Can new behavior be enabled for a small group? | Users, teams, tenants, or allowlists | Expand feature exposure |
| A/B experiment | Which variant produces better outcomes? | Statistically assigned treatment/control groups | Estimate causal impact via metrics and statistical methods |
| Ring deployment | Can we deploy through rings of increasing confidence? | Internal, pilot, early adopters, broad | Each ring validates before advancing to the next |

Canary releases focus on the technical health of the new version. A/B experiments focus on the causal effect of a variant on behavior or business outcomes. A rollout can use canarying without being an experiment; an experiment can run on the same binary using two feature flag variants.

Never conclude a feature is better simply because a canary did not raise error rates. Stable error rates show no technical degradation was observed; they do not prove the feature improved conversion or user experience.

## Defining Rollout Targets and Units

Before picking cohorts, identify exactly what is being expanded:

- An application version or image digest.
- A feature flag or group of flags.
- A template or API version.
- An adapter or provider integration.
- A tenant, team, service, or environment.
- A slice of traffic, pods, nodes, or regions.

The rollout unit must match how the system isolates risk. If a release alters a shared schema, splitting traffic by pod may not suffice since all pods access the same database. If changing an IDP capability, splitting by tenant/team can establish cleaner boundaries. If a feature only affects one route, routing by request or user may be appropriate.

A rollout plan should record:

| Attribute | Question to answer |
| --- | --- |
| Release ID | Which version or change is being released? |
| Artifact | Which immutable digest/build will run? |
| Target population | Which users or resources will be exposed? |
| Excluded population | Who must be excluded and why? |
| Assignment key | Keyed by user, tenant, service, instance, or request? |
| Exposure point | At which step do users actually experience the new behavior? |
| Guardrails | Which metrics force the rollout to halt? |
| Observation window | How long and how much traffic must be observed? |
| Decision owner | Who has authority to expand, pause, or roll back? |
| Recovery | Disable flag, shift traffic, roll back image, or roll forward? |

Each rollout needs a release identifier and correlation context linking deployments, flag evaluations, telemetry, and incidents.

## Selecting Test Cohorts

A cohort is the group of users, tenants, teams, services, or instances selected to receive the new version. Good cohort selection bounds impact while generating sufficiently representative data.

### Cohort Selection Approaches

**Internal group (internal ring):** employees or the platform team use it first. This group is easy to reach and gives fast feedback, though it may not represent customer behavior or developers in other teams.

**Allowlist:** explicitly specifies particular users, teams, tenants, or services. Suited for pilots with owners, close support, and fast rollback.

**Percentage-based:** picks a fraction of the population, such as 1%, 5%, or 10%. Suited when populations are large and allocation is stable. Small percentages do not guarantee sufficient volume or diversity.

**Ring-based:** expands across predefined rings—such as the platform team, a few early adopter teams, a representative service group, and then all eligible tenants.

**Region- or environment-based:** trials in one region, cluster, or environment first. Suited for changes tied to geographic infrastructure or runtimes.

**Business-attribute-based:** selects services sharing similar traffic, runtimes, criticality, or dependencies. This exercises critical technical edge cases.

### Cohorts Must Be Representative

Avoid picking only the easiest-to-support team if its architecture differs sharply from the rest. A pilot cohort might include:

- One low-traffic service and one high-traffic service.
- One stateless service and one stateful workload if the change affects both.
- Several supported runtimes or languages.
- A team well-versed in Golden Paths and a newly onboarded team.
- Environments with differing configs within the release scope.
- One tenant with common dependencies and one with custom integrations.

For high-risk changes, prioritize groups with engaged owners and clear recovery paths. Representativeness must balance against blast radius; you do not need every variant in the very first stage.

### Stable Assignment

If cohorts are randomized anew on every request, the same user may flicker between the new and old versions. This degrades UX and corrupts data analysis.

Deterministic assignment can be used:

\[
\text{bucket} = H(\text{stable key}, \text{flag key}, \text{salt}) \bmod 100
\]

For instance, buckets 0 through 4 place the user in the 5% cohort. The stable key can be a tenant ID or user ID depending on feature isolation. Salt separates assignments across different rollouts or flags.

Assignments should be:

- Stable throughout the rollout duration.
- Free of raw emails or PII as keys unless necessary.
- Reproducible for investigation.
- Free from unexpectedly reshuffling existing cohorts when percentages increase.
- Consistent for a user/tenant across related steps requiring continuity.
- Overridable via allowlists and emergency exclusions.

When increasing from 5% to 10%, buckets 0–4 can stay in treatment while buckets 5–9 are added. This keeps the initial group stable. Changing the salt mid-rollout reassigns users and introduces measurement noise.

## Using Feature Flags to Control Exposure

A feature flag is a configuration deciding whether a behavior or capability is enabled for a given context. Flags decouple code deployment timing from feature activation timing.

Common flag types:

| Flag type | Purpose | Lifecycle |
| --- | --- | --- |
| Release flag | Toggle new features by cohort | Temporary; removed after rollout finishes |
| Experiment flag | Split treatment/control to measure impact | Time-boxed for running and analysis |
| Operational flag | Disable behavior during system incidents | Longer-lived, but still requires an owner |
| Permission flag | Control entitlements or access rights | Must tie into the authorization model |
| Migration flag | Gradually shift traffic or data to a new implementation | Temporary; needs a retirement plan |

Never use feature flags as a substitute for authorization. A flag enabled for a user does not prove the user is authorized to access a resource. The backend must still enforce permissions on every request.

### Evaluate Flags on the Appropriate Side

Flags can be evaluated on the frontend or backend. When behavior affects security, data, or resources, final enforcement must happen on the backend. Frontend flags only control UI presentation and cannot act as a security boundary.

In multi-tenant IDPs, define contexts including tenant, team, service, environment, and user. If a flag evaluates per user while resources are shared per tenant, members of the same tenant may hit inconsistent states. Match the assignment key to the impacted unit.

### Illustrative Flag Configuration

~~~yaml
apiVersion: platform.example/v1
kind: FeatureFlag
metadata:
  key: order-api.new-checkout-flow
  owner: team-commerce
  expiresAt: "2027-01-31"
spec:
  enabled: true
  targeting:
    allowTenants:
      - tenant-pilot-01
      - tenant-pilot-02
    percentage: 5
    assignmentKey: tenantId
  fallback: false
  prerequisites:
    minimumAppVersion: "4.8.0"
  rollout:
    releaseId: rel-2026-1201
    stage: pilot
~~~

This is an illustrative config, not the schema of a specific feature flag product. Flags need owners, purposes, expiration dates, fallback behavior, contexts, and release references. Never store secrets or PII in targeting rules.

### Fallbacks Must Be Safe

If the flag service is unreachable, the application needs a defined default behavior. For unlaunched features, fallback is typically old behavior or disabled. For operational kill switches, flag caches and TTLs must be tuned so turning a flag off during an incident propagates fast enough.

Do not use the same fallback for every flag. A UI flag can fail closed to disabled; a data-routing flag requires explicit safety and consistency rules.

## Traffic- and Instance-Based Deployment Strategies

Feature flags control behavior; deployment strategies control which code versions or instances receive traffic. Both mechanisms can work together.

### Rolling Deployment

Replaces old instances with new ones in batches. Advantage: no need to double total capacity. Risk: two versions run concurrently for a window, requiring cross-version compatibility across APIs, schemas, messages, and caches.

### Blue-Green Deployment

Runs two parallel environment groups. Traffic shifts from blue to green after verification. Rollback shifts traffic back to blue if blue remains live and data stays compatible. Resource costs can be higher due to parallel capacity.

### Canary Deployment

Runs the new version on a slice of instances or traffic. Compares canary metrics against baseline. If guardrails pass, traffic increases; otherwise, halt or route traffic back to the old version.

### Ring Deployment

Deploys across organizational or environment rings of growing trust. Early rings have small scope and hands-on support; later rings are larger. Each ring starts only after the previous gate passes.

### Traffic Splitting

Load balancers, service meshes, or ingresses divide requests between old and new versions. Account for sticky sessions, connection pooling, WebSockets, long-lived requests, and stateful workflows. Traffic share does not always equal instance share.

~~~mermaid
flowchart LR
    U[Incoming traffic] --> G[Traffic router]
    G -->|95%| O[Stable version]
    G -->|5%| C[Canary version]
    O --> M[Metrics and traces]
    C --> M
    M --> D{Guardrails pass?}
    D -->|Yes| P[Increase canary share]
    D -->|No| R[Pause or route back]
    P --> G
~~~

Routing 5% of traffic to canary does not require 5% of pods to be canary. If canary pods receive uneven traffic or requests vary in cost, measure actual exposure and resource load.

## Defining Rollout Stages and Gates

Every stage needs entry criteria, an observation window, exit criteria, and a decision owner.

| Stage | Example scope | Goal | Expansion criteria |
| --- | --- | --- | --- |
| Preflight | CI, staging, test environments | Verify artifacts, migrations, configs, and policies | All mandatory checks pass |
| Internal | Platform team or employees | Catch basic bugs and integration issues | Zero severe errors; feedback addressed |
| Pilot | 1–2 teams or tenants | Validate behavior with supported real users | Technical and business guardrails pass |
| Canary | 1–5% traffic or instances | Measure health under live load | Canary/baseline comparison passes across observation window |
| Early expansion | 10–25% | Confirm no issues emerge as load climbs | Errors, latency, saturation, and support signals pass |
| Broad rollout | 50–100% | Expand to remaining population | Prior gates pass; sufficient capacity exists |
| Post-rollout | Entire target population | Watch for regressions and clean up flags | Stable over specified window |

These percentages are examples. Tiny, low-risk changes can use fewer stages. Changes touching identity, secrets, databases, or the control plane require stricter rings and extra approvals.

### Gates Must Be Measurable

A strong gate specifies:

- Specific metrics or check conditions.
- Baseline or acceptable thresholds.
- Time window.
- Minimum sample size.
- Cohort scope and segmentation.
- Action upon threshold breach.
- Accountable decision owner.

Avoid vague criteria like "looks fine." Define exact limits on error rate deltas, p95 latency increases over baseline, maximum job failure rates, and observation durations.

## Choosing Metrics and Guardrails

Rollout evaluation should combine technical metrics, developer experience, and business outcomes. Relevant metrics depend on the type of change.

### Technical Metrics

- Request success/error rates.
- P50/P95/P99 latency.
- CPU, memory, network, and connection saturation.
- Pod restarts, crash loops, and startup duration.
- Queue depth, consumer lag, and retry rates.
- Database connections, locks, query latency, and replication lag.
- Dependency timeouts and provider errors.
- Deployment failures, rollback frequency, and time to recover.

### Developer Experience Metrics

- Self-service operation completion rate.
- Time from request to resource ready.
- Template generation success rate.
- Pipeline pass rate after service creation.
- Frequency of developers needing platform team help.
- Workflow abandonment rate.
- Release-related support tickets and feedback.

### Business Metrics

- Conversion or completion rates.
- Checkout/payment success rates.
- Duplicate or abandoned transaction rates.
- Workflow completion rates.
- Revenue or cost if approved as a metric.

Not every change requires every metric. Select guardrails capable of catching primary failure modes alongside metrics validating expected value.

### Comparing Against Baseline

Baselines must be measured over matching traffic types, time windows, and measurement methods. If traffic varies by hour, comparing a peak-hour canary against an off-peak baseline produces misleading conclusions.

You can track differences:

\[
\Delta_{\text{error}} =
\text{ErrorRate}_{canary} - \text{ErrorRate}_{baseline}
\]

\[
\text{RelativeLatencyChange} =
\frac{P95_{canary} - P95_{baseline}}{P95_{baseline}}
\times 100\%
\]

Interpret deltas alongside traffic volume and composition. If a canary receives only 10 requests, a 0% error rate is weak evidence. If a canary receives harder requests than baseline, segment by route or workload.

### Illustrative Guardrails

| Metric | Illustrative gate | Action |
| --- | --- | --- |
| HTTP 5xx | Rises >1 percentage point over baseline for 10 minutes | Pause rollout |
| P95 latency | Rises >20% across two consecutive windows | Pause and investigate |
| Pod restarts | Exceeds threshold or spikes abruptly | Stop increasing traffic |
| Provision failures | Error rate exceeds threshold per operation type | Pause adapter rollout |
| Database saturation | Exceeds capacity guardrail | Do not expand further |
| Business completion | Drops noticeably vs. control in sufficient sample | Halt experiment/rollout and investigate |
| Support signals | High-severity incident linked to release | Immediately halt rollout |

These numbers are examples illustrating how gates are written. Each service must choose thresholds grounded in its SLOs, baseline, volume, and risk. Never apply one threshold across every API and batch job.

## Automated Pausing and Expansion Decisions

Progressive delivery can automatically pause rollouts when metrics cross thresholds. However, automation must understand data quality and avoid reacting to tiny samples or unrelated outages.

Automated decisions should check:

- Did the canary receive enough requests/samples in the window?
- Is telemetry fresh with sufficient coverage?
- Is the baseline stable?
- Are metrics skewed by another deploy or shared dependency?
- Did the breach occur in one window or consecutive windows?
- Is this a technical defect, data error, or traffic shift?
- Is an unrelated incident or maintenance ongoing?

If telemetry is stale or missing, never automatically treat the canary as healthy. Transition to `UNKNOWN` and pause the rollout until adequate evidence arrives. For severe guardrails like crash loops or widespread auth failures, halt immediately without waiting for full windows.

### Decision Authority

Responsibilities can be divided:

- Pipelines auto-pause when technical guardrails breach.
- Service owners decide whether to resume or roll back within service scope.
- Platform owners approve expanding shared capabilities.
- Security/operations approve changes affecting identity, secrets, or production boundaries.

Never allow release authors to bypass all guardrails without auditing. Overrides require justification, expiration, and policy-defined approvers.

## Distinguishing Rollout from A/B Testing

When the goal is measuring product impact, design a dedicated experiment:

- State hypotheses and primary metrics before running.
- Define treatment and control groups.
- Allocate randomly or via predefined assignment rules.
- Maintain stable assignments throughout the experiment.
- Avoid placing the same user in both arms across connected steps.
- Define guardrails such as latency, errors, refunds, or complaints.
- Determine sample sizes, duration, and analysis methods.
- Do not stop early on a favorable random swing without a sequential testing plan.
- Log actual exposure, not merely flag evaluation.

A technical canary may compare only errors and latency. An A/B test must control confounders and statistical rigor. Both can run in parallel, but separate release safety decisions from product impact decisions.

## Version Compatibility During Rollout

During progressive rollouts, old and new versions commonly coexist. Components communicate via APIs, messages, databases, caches, or resource metadata. Changes must therefore remain compatible throughout transition.

### API Compatibility

- Add optional fields instead of changing meanings of existing fields.
- Old consumers ignore unknown fields if contracts allow.
- New producers keep supplying old fields during migration.
- Never alter enums or validation in ways that break old clients.
- Use API versioning for breaking changes.
- Track client versions and deprecation windows.

### Database Expand-Contract

When changing schemas:

1. Expand: add new columns/tables/indexes so old code still runs.
2. Deploy code reading/writing compatibly across old and new schemas.
3. Backfill data in checkpointed batches.
4. Shift read paths to the new schema.
5. Verify zero old consumers remain.
6. Contract: drop old fields in a later release once safe.

Never drop or change column types in the same deploy while old versions still run. Rolling back a binary may not rescue a database schema altered incompatibly.

### Event and Message Compatibility

- Keep event types and semantics stable.
- Add optional fields with sensible defaults.
- Ensure consumers tolerate unknown fields.
- Maintain schema versions and contract tests.
- Never publish new events before required consumers are ready.
- Use event versioning or upcasters when supporting legacy payloads.

### Template and Adapter Compatibility

IDPs must also manage template, adapter, and control-plane API versions. A new template might emit configs that an older adapter cannot parse. Maintain a compatibility matrix:

| Component | Example version | Compatible with |
| --- | --- | --- |
| IDP API | v2 | Portal v2, adapters supporting contract v2 |
| Service template | 3.4 | Tested runtime baseline and CI templates |
| Kubernetes adapter | 1.8 | Supported cluster API versions |
| CI adapter | 2.1 | Provider API and workflow contract |
| Resource schema | 5 | Compatible reconcilers and catalog projections |

Never assume all adapters upgrade simultaneously. Release plans must specify upgrade order, compatibility windows, and handling of unready consumers.

## Rollback, Roll-Forward, and Kill Switches

Rollback reverts to a prior version or configuration. Roll-forward ships a new change to fix a defect. A kill switch rapidly disables a behavior or capability.

| Mechanism | When to use | Conditions |
| --- | --- | --- |
| Disable feature flag | New behavior fails while old code remains | Flag toggles quickly; fallback is safe |
| Route traffic back | Canary version fails | Old version still running; data compatible |
| Roll back artifact | New binary/image fails | Schema/config lets old version keep running |
| Roll forward fix | Migration or state progressed past safe rollback | Tested fix and fast deployment plan exist |
| Disable integration | Adapter/provider causes outage | Alternative operational workflow exists without data loss |
| Pause rollout | Insufficient evidence or untrusted telemetry | Hold current state and investigate |

### Rollback Must Be Prepared Upfront

Before rolling out, verify:

- Which old artifacts remain available?
- Can two versions run in parallel?
- How fast can traffic routers shift back?
- What is the feature flag cache and propagation delay?
- Are database migrations backward-compatible?
- Can old consumers read messages emitted under the new schema?
- Can provisioned resources stay or do they need cleanup?
- Who holds rollback authority and who gets notified?

Never assume rollback is always safe. For destructive migrations, new data formats, or external side effects, roll-forward may be more appropriate. Rehearse rollbacks in staging before high-risk releases.

## Rollout for IDP Components

Progressive rollout is not limited to end-user applications.

### Portal and Control Plane

Enable UI capabilities for a pilot group while keeping backend authorization enforced. When API contracts change, keep compatibility with older portals during rollout.

### Golden Paths and Templates

Release new template versions as opt-in for a few teams first. Track generation success, build passes, deployment success, and support requests. Never swap the default template for all services until migration and upgrade paths are verified.

### Adapters and Integrations

Enable new adapters for select provider projects or services. Monitor API errors, rate limits, timeouts, duplicate operations, and reconciliation drift. Keep the old adapter running during transition if possible.

### Policy and Identity

Policy changes affect many workflows. Trial in audit/shadow mode or for one tenant group first; compare allow/deny decisions against the old policy. For security-critical policies, test deny behavior and clear rollback procedures.

### Runtime Platform

Canary node pools or clusters before expanding. Check scheduling, networking, storage, autoscaling, and workload disruption. Do not monitor node health alone; track service-level SLIs.

## Risks of Percentage-Based Rollouts

Percentages do not automatically produce safe cohorts:

- 1% of a massive tenant can represent lots of users and traffic.
- 5% of traffic may capture most heavy requests or a critical route.
- User assignment may not reflect tenant-level shared state.
- A shared dependency can be impacted by a canary even if only one pod takes traffic.
- Sticky sessions can skew actual ratios away from configured weights.
- A small cohort may lack sample volume to catch rare bugs.
- Privileged users or specialized workflows may never appear in random samples.

In multi-tenant systems, combine tenant caps and traffic caps simultaneously. For instance, allow at most two pilot tenants and no more than 5% of requests initially. Dual caps limit exposure if a tenant sends unexpectedly high volume.

## Operational Workflow for a Rollout

A practical workflow includes:

1. **Propose release:** record goals, scope, owner, artifact digest, and key changes.
2. **Assess risk:** identify blast radius, dependencies, data migrations, security, and rollback.
3. **Preflight checks:** tests, scans, policies, compatibility, and capacity.
4. **Select cohort:** establish allowlist/ring/percentage, stable assignment, and exclusions.
5. **Capture baseline:** record pre-release metrics over an equivalent comparison window.
6. **Initial deployment:** deploy artifact or toggle flag for pilot cohort.
7. **Observe:** check health, telemetry freshness, volume, and feedback.
8. **Evaluate gates:** advance, pause, roll back, or roll forward.
9. **Expand:** increase scope stepwise while retaining earlier cohorts.
10. **Complete:** mark release stable, update defaults, and notify owners.
11. **Clean up:** remove temporary release flags, old code paths, and rollout overrides after expiry.
12. **Review:** document outcomes, incidents, recovery times, and lessons.

### Rollout States

A simple state model:

| Status | Meaning |
| --- | --- |
| DRAFT | Preparing release plan |
| PRECHECK | Running pre-release checks |
| INTERNAL | Open to internal group |
| PILOT | Testing with limited cohort |
| CANARY | Comparing new version against baseline |
| EXPANDING | Increasing percentage or ring |
| PAUSED | Halted to investigate or await decision |
| ROLLED_BACK | Reverted to prior version/config |
| ROLL_FORWARD | Deploying subsequent fix |
| STABLE | Fully expanded and passing criteria |
| ABORTED | Release canceled |

Every state transition should log actor, timestamp, reason, metric snapshot, and release reference. Never allow transitioning from `PAUSED` to `EXPANDING` without re-evaluating guardrails.

## Example Rollout Configuration

~~~yaml
apiVersion: platform.example/v1
kind: ProgressiveRelease
metadata:
  releaseId: rel-2026-1201
  serviceId: svc-7f31
  owner: team-commerce
spec:
  artifact:
    image: registry.example/order-api
    digest: sha256:8f1c-example
  strategy: canary
  target:
    environment: production
    assignmentKey: tenantId
    allowTenants:
      - tenant-pilot-01
  stages:
    - name: pilot
      trafficPercent: 1
      minObservation: 15m
    - name: canary
      trafficPercent: 5
      minObservation: 30m
    - name: expand
      trafficPercent: 25
      minObservation: 30m
    - name: broad
      trafficPercent: 100
      minObservation: 60m
  guardrails:
    max5xxIncreasePercentagePoints: 1
    maxP95LatencyIncreasePercent: 20
    requireFreshTelemetry: true
    minRequestsPerStage: 1000
  actions:
    onGuardrailBreach: pause
    onCriticalIncident: route-to-stable
~~~

This is an illustrative configuration. Digests must point to real immutable artifacts; percentages, durations, and thresholds must align with the service's SLOs and traffic. When combining a pilot allowlist with `trafficPercent`, define exact intersection/union semantics clearly.

## End-to-End Example: Testing a New Version of `order-api`

`team-commerce` is releasing `order-api` v4.8 with checkout flow changes. They want to validate error rates and latency before broad expansion.

1. Pipeline builds the image and attaches an immutable digest.
2. Preflight validates unit/integration tests, vulnerability scans, schema compatibility, and deployment policies.
3. The IDP creates a release record with owner, artifact, target environment, and rollback reference.
4. A feature flag enables the flow for two pilot tenants; assignment keys on `tenantId` so all users within a tenant see consistent behavior.
5. The deployment controller launches a canary instance and the router directs up to 1% of traffic to the new version.
6. Dashboards render canary and stable metrics separately while verifying telemetry freshness.
7. After 15 minutes and sufficient samples, error rates and p95 latency remain inside guardrails; the owner approves scaling to 5%.
8. At 5% traffic, database connection saturation climbs. Automation pauses the rollout and alerts the owner.
9. The team inspects connection pools, applies a tested configuration fix, and redeploys the canary.
10. Once subsequent windows clear guardrails, rollout expands to 25% and then 100%.
11. After a stability period, the release is marked `STABLE` and the temporary flag is scheduled for removal.

~~~mermaid
sequenceDiagram
    participant T as Team
    participant I as IDP Release Control
    participant P as CI/CD Pipeline
    participant R as Traffic Router
    participant C as Canary
    participant S as Stable
    participant M as Metrics Evaluator
    T->>I: Create release plan
    I->>P: Build and verify artifact
    P-->>I: Immutable image digest
    I->>R: Route 1% to canary
    R->>C: Pilot traffic
    R->>S: Remaining traffic
    C-->>M: Canary metrics
    S-->>M: Baseline metrics
    M-->>I: Guardrails pass
    I->>R: Increase to 5%
    M-->>I: Connection saturation breach
    I->>R: Pause rollout
    I-->>T: Notify owner with evidence
    T->>I: Approve resumed rollout after fix
~~~

This example demonstrates that a rollout can halt even when error rates have not climbed if another guardrail such as database saturation degrades. Release teams must monitor all dependencies and capacity, not just a single metric.

## Measuring Progressive Delivery Effectiveness

Metrics evaluate both release safety and delivery velocity:

| Metric | Meaning |
| --- | --- |
| Rollout success rate | Percentage of releases reaching `STABLE` without rollback |
| Change failure rate | Percentage of releases causing incidents or remediation |
| Time to detect regression | Time from defect emergence to rollout pause/alert |
| Time to rollback/mitigate | Time from decision to impact reduction |
| Rollout duration | Time from initial stage to stable |
| Canary-to-baseline delta | SLI difference between new version and stable |
| Guardrail breach count | Number of threshold violations by release/stage |
| Pause frequency | How often rollouts pause and why |
| Cohort coverage | Percentage of target population actually exposed |
| Assignment stability | Percentage of users/tenants staying in the same cohort |
| Feature flag age | Age of uncleaned flags |
| Rollback rehearsal success | Percentage of successful rollback drills |
| Developer adoption | Percentage of teams adopting new capabilities/templates |
| Support burden | Tickets or manual interventions triggered by releases |

Do not optimize solely for rollout duration. Expanding fast at the cost of higher change failure rates erodes reliability. Track speed, quality, detection time, and recovery capability together.

## Common Design Mistakes

- **Expanding by percentage without defining cohorts:** no visibility into who is affected.
- **Testing only with internal groups:** cohorts fail to represent external runtimes or workloads.
- **Unstable assignment:** users switch treatments across requests.
- **Using feature flags for authorization:** flagged users gain access to unauthorized resources.
- **Not measuring actual exposure:** counting flag evaluations as actual feature usage.
- **Tracking only error rates:** ignoring latency, saturation, queues, dependencies, and business guardrails.
- **No baseline:** inability to separate regressions from natural traffic variation.
- **Samples too small:** treating zero errors across a handful of requests as proof of safety.
- **Expanding despite stale telemetry:** missing data gets interpreted as healthy.
- **Incompatible old and new versions:** halting mid-rollout breaks communication.
- **Destructive migrations:** rolling back binaries cannot restore altered schemas or data.
- **Untested kill switches:** toggling the flag off leaves new behavior active due to caching or propagation lag.
- **Keeping feature flags indefinitely:** branching logic inflates complexity and test burden.
- **Auto-rolling back on every error:** can disrupt systems when faults stem from shared dependencies or noisy metrics.
- **Unrecorded rollout decisions:** unclear who expanded or bypassed guardrails.

## Implementation Roadmap

1. **Standardize release metadata:** release ID, artifact digest, owner, target, dependencies, and rollback reference.
2. **Define rollout units:** service, tenant, user, traffic, pod, region, or capability.
3. **Build cohort assignment:** allowlists, rings, and deterministic percentage bucketing.
4. **Deploy a feature flag service:** owners, expirations, fallbacks, audits, and targeting context.
5. **Add traffic strategies:** rolling, blue-green, canary, or ring tailored to runtimes.
6. **Define guardrails:** SLIs, baselines, sample sizes, observation windows, and actions.
7. **Integrate progressive delivery into CI/CD:** preflights, approvals, pause/resume, and rollback.
8. **Verify compatibility:** APIs, databases, events, templates, adapters, and configs.
9. **Rehearse recovery:** flag disable, traffic route-back, artifact rollback, and roll-forward.
10. **Pilot a few services:** monitor cohorts, telemetry, and feedback.
11. **Scale via Golden Paths:** default templates include suitable rollout policies.
12. **Clean up and review:** remove temporary flags, close release records, and document lessons.

Start with a service that has an engaged owner, solid telemetry, and a clear rollback path. Once the workflow stabilizes, extend it to shared IDP adapters, templates, and capabilities.

## Checklist Before Expanding a New Version

1. Have the release ID and immutable artifact digest been established?
2. Are the rollout unit and target population clear?
3. Does the cohort have an owner, represent target workloads, and bound blast radius?
4. Is assignment stable by user, tenant, or service?
5. Are allowlists, excluded groups, and emergency overrides defined?
6. Does the feature flag have an owner, expiration, fallback, and audit trail?
7. Is the feature flag kept strictly separate from authorization?
8. Are old and new versions compatible across APIs, databases, events, and configs?
9. Are baselines and metric guardrails properly defined?
10. Are sample sizes and observation windows sufficient?
11. Is telemetry fresh, complete, and segmented by cohort?
12. Does automation pause on guardrail breaches or insufficient observation data?
13. Who holds authority to advance, pause, roll back, or roll forward?
14. Have kill switches and rollbacks been tested?
15. Do migrations support rollback or have an explicit roll-forward plan?
16. Are business metrics tracked separately if running an experiment?
17. Are release decisions, overrides, and metric snapshots audited?
18. Is there a cleanup plan for temporary feature flags and old code paths post-rollout?

## Conclusion

Testing a new version with a subset of users before expanding shrinks blast radius and gathers live evidence under real conditions. An IDP must establish rollout units, select representative owned cohorts, enforce deterministic assignment, separate feature exposure from authorization, and define gates grounded in baselines, metrics, sample sizes, and observation windows.

Progressive rollout is safe only when old and new versions remain compatible during transition, telemetry is fresh enough to evaluate, automation pauses on guardrail breaches, and operators have prepared rollback or roll-forward paths. When integrated into CI/CD, feature flags, service catalogs, and Golden Paths, teams can release more frequently while keeping impact controlled and recovery deliberate.
