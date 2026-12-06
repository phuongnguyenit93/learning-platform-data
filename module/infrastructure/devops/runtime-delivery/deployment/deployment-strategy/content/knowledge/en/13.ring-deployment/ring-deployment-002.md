# Organizing Internal, Opt-In, Representative, and General User Rings

> **Chapter: Ring Deployment.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud. This lesson guides organizing progressive release rings from internal users, opt-in groups, and representative groups to all users. The goal is to **expand scope in controlled steps, learn from each ring, and advance only when evidence is sufficiently reliable**.

## 1. What Is Ring Deployment?

Ring deployment is a method of releasing a new version sequentially to predefined groups of users, devices, tenants, sites, or workloads. Each ring has its own impact scope, entry conditions, and acceptance criteria. Only when the current ring operates stably does the release team expand to the next ring.

A common structure:

```text
Ring 0 — Internal / dogfood
       |
       v
Ring 1 — Opt-in / early adopters
       |
       v
Ring 2 — Controlled representative group
       |
       v
Ring 3 — Broad scope / majority of users
       |
       v
Ring 4 — All users / fleet
```

Ring names and counts vary by organization. Some teams combine internal and opt-in groups; others have dedicated rings for regions, large tenants, specialized devices, or critical workloads. What matters is not a fixed number of rings, but that each ring defines:

- Included targets and the rationale for selection.
- Scope of affected traffic/resources.
- Applicable version, configuration, and flag policies.
- Required metrics and guardrails.
- Observation duration and minimum sample size.
- Owner responsible for deciding to continue, pause, or roll back.
- Plan to revert to a stable state if a defect is detected.

Ring deployment is commonly used for desktop/mobile applications, operating systems, agents, IoT devices, multi-tenant SaaS, and cloud services. For client software, rings can be based on device or user groups. For backends, rings can be based on clusters, regions, tenants, shards, or traffic cohorts.

## 2. Why Release by Rings?

A release may pass unit tests, integration tests, and staging yet still run into problems in production: varying devices, legacy data, custom configurations, traffic spikes, heterogeneous dependencies, or unpredictable user behavior.

Releasing to everyone at once means an undetected bug can cause widespread impact. Ring deployment creates checkpoints to:

1. Validate functionality under real-world usage at a small scale.
2. Collect bugs and feedback before expanding.
3. Test groups with distinct characteristics such as region, device, service tier, or workload.
4. Reduce the blast radius when a new version is faulty.
5. Confirm support, monitoring, and rollback capabilities before broad release.
6. Adjust rollout speed based on evidence rather than a fixed calendar.

Ring deployment does not automatically make a release safe. If the first ring contains the wrong audience, metrics are insufficient, or rollback fails to work, errors can still propagate to subsequent rings.

## 3. Designing the Release Rings

### 3.1. Ring 0 — Internal and Dogfooding

Ring 0 is a small group controlled by the organization, typically comprising engineers, QA, SREs, product owners, support, or internal staff. It can be deployed to pre-production first, followed by an internal group in production if real dependencies and data must be verified.

Objectives:

- Verify installation, startup, upgrade, and configuration.
- Confirm core business flows.
- Verify logs, metrics, tracing, alerts, and runbooks.
- Catch easily reproducible bugs before external users are exposed.
- Test rollback and support readiness.

Limitations:

- Internal staff generally have technical knowledge and behaviors different from customers.
- Internal data may be cleaner or less diverse than production data.
- Load and devices may not represent the entire user base.

Therefore, Ring 0 passing does not mean the release is ready for all customers. It only confirms the initial baseline conditions.

### 3.2. Ring 1 — Opt-In Group and Early Adopters

Ring 1 consists of users or tenants who voluntarily join a preview/early access program, or a group of customers who have agreed to participate in testing.

Objectives:

- Gather feedback from real users.
- Verify real-world workflows and data within a supportable scope.
- Detect issues related to usability, integrations, and custom configurations.
- Confirm documentation, support, and communication processes when bugs arise.

Opt-in groups typically have the advantage of being collaborative and quick to give feedback. However, they may be tech-savvy users with higher risk tolerance who do not represent the majority. Ring 1 results must be interpreted carefully: positive feedback from early adopters does not prove mainstream users will have the same experience.

There must be a mechanism to opt in/opt out of the program, clear notice of the preview scope, a way to submit feedback, and a way to return to the stable version if needed.

### 3.3. Ring 2 — Controlled Representative Group

Ring 2 is selected to reflect the user demographic and real-world operating conditions. Group selection should be based on attributes likely to affect outcomes:

- Region, network, timezone, and language.
- Device type, operating system, client version, and hardware specs.
- Product tier, tenant size, and usage level.
- Workflow types, permissions, and external integrations.
- Traffic volume, transaction counts, and peak hours.
- Legacy/new data characteristics or migration state.

The goal is not to pick a single "average" group. High-risk segments must be represented while still containing the blast radius. Ring 2 can be split into smaller waves by region or device group for easier observation.

### 3.4. Ring 3 — Broad Scope

Ring 3 expands to the majority of users or workloads once earlier rings pass criteria. At this stage:

- Load and diversity increase significantly.
- Metrics become clearer due to larger sample sizes.
- Rare bugs or scale-dependent issues start to surface.
- Capacity, rate limits, support, and downstream dependencies experience higher pressure.

Do not skip capacity checks just because Ring 2 was stable. As traffic grows, queue lag, database connections, caches, API quotas, and costs can scale non-linearly.

### 3.5. Ring 4 — All Users

The final ring delivers the version to the entire target scope. Before entering this ring, verify:

- Earlier rings passed guardrails with no critical blockers remaining.
- Critical segments have been tested or have approved exceptions.
- Support systems, monitoring, and capacity meet full-scale demands.
- Rollback/forward-fix plans are ready with an assigned owner.
- Data, API, client, and dependency compatibility are verified.
- The expansion decision is recorded and auditable.

"100% rollout" only describes policy deployment scope. It does not guarantee every device has finished installing, every client has restarted onto the new version, or every cache has expired. Define completion states clearly per workload type.

## 4. Not Every Ring Is a Percentage

Ring deployment can be organized by operationally or business-meaningful groups rather than strictly 1%, 5%, 10%, 50%, 100%.

| Ring Partitioning | Example | Benefits | Things to Watch |
| --- | --- | --- | --- |
| By user cohort | Employees → opt-in → representative → all users | Easy to manage experience and feedback | User share does not equal traffic share |
| By tenant | Internal tenants → preview tenants → representative tenants → all tenants | Keeps workflows consistent within an organization | Large tenants can account for most of the load |
| By region/site | One site → one region → multiple regions → global | Isolates incidents and validates local infrastructure | Regions may differ in load and dependencies |
| By device/fleet | Lab devices → pilot group → representative models → entire fleet | Fits agents, OS, firmware, and IoT | Offline devices may update late |
| By workload | Low-criticality services → representative services → core flows | Reduces infrastructure risk | Workloads sharing a database can affect each other |
| By traffic weight | 1% → 5% → 25% → 50% → 100% | Controls gradual load increase | Does not automatically guarantee stable user cohorts |

Multiple dimensions can be combined. For example, Ring 2 might include only 5% of tenants, but must include small/large tenants, multiple regions, and multiple service tiers. Clearly describe eligibility criteria to avoid picking a convenient but unrepresentative group.

## 5. Selecting Representative Groups and Avoiding Selection Bias

The representative group must reflect factors capable of altering outcomes. It does not need to match every demographic detail; prioritize attributes tied to technical risk and business behavior.

### 5.1. Building a Segmentation Matrix

Example for a SaaS application:

| Segment | Why Representation Matters | Evidence to Collect |
| --- | --- | --- |
| Small tenants | High count, simple workflows | Error rate, onboarding, latency |
| Large tenants | Many users, high request volume, and large datasets | Saturation, concurrency, query performance |
| High-latency regions | Differing network and dependencies | p95/p99 latency, timeouts, retries |
| Older client versions | May rely on older API contracts | Contract tests, compatibility errors |
| Tenants with external integrations | Partner webhooks/APIs may vary | Delivery rate, schema, rate limits |
| Long-lived data | Contains legacy states/records | Migration compatibility, data invariants |

### 5.2. Selection Bias in Opt-In Groups

Volunteers often differ from typical users in motivation, technical proficiency, and error tolerance. Relying solely on them can cause the release team to miss:

- Less technically skilled users.
- Older devices or slower networks.
- Less common but critical workflows.
- Tenants with complex integrations.
- Users who are only active during peak hours or end-of-period cycles.

Therefore, the opt-in group should be its own separate ring. The representative ring must be chosen using predefined criteria, optionally using stratified random sampling, and bounded by blast radius limits.

### 5.3. Balancing Representativeness and Risk

A highly representative group can be large and increase the impact scope. A very small group may be safe but lack sufficient samples to detect bugs. Balance:

- Number of independent units (users/tenants/devices/sites).
- Traffic volume and transaction counts.
- Workflow criticality.
- Monitoring and support capacity.
- Per-group rollback capability.

If there are only a few large tenants, deploy to them intentionally one by one and observe separately. Do not let one large tenant accidentally account for 40% of pilot ring traffic when the plan only budgeted 5%.

## 6. Promotion Criteria Between Rings

Each ring requires a release gate. Do not advance a ring merely because a wait timer expired or because nobody reported a bug.

### 6.1. Criteria Categories

| Category | Example Metrics/Checks | Conditions to Review |
| --- | --- | --- |
| Health | Startup/readiness, crash loops, restarts, heartbeat | No prolonged startup failures |
| Reliability | 5xx, timeouts, connection resets, retries | Within SLO and not worse than baseline beyond threshold |
| Performance | p95/p99 latency, CPU, memory, queue lag | Sufficient capacity at the next ring's scale |
| Business | Orders, payments, approvals, sync | Success rates and invariants pass |
| Compatibility | API, schema, client, event, session | Coexisting versions operate properly |
| Security | Permissions, secrets, audit, policy | No critical violations |
| Support | Tickets, feedback, documentation, runbooks | Support team can handle emerging issues |
| Recovery | Rollback time, data recovery, feature kill switch | Recoverable within defined RTO/RPO |

### 6.2. Continue, Pause, and Rollback Rules

- **Continue:** sufficient metric samples, guardrails met, no blockers, capacity and rollback ready.
- **Pause:** insufficient samples, unreliable telemetry, anomalous signals needing investigation, or support not ready.
- **Rollback/Abort:** severe bugs, data corruption, security violations, SLO threatened, or inability to guarantee safety for the next ring.

A severe security or data integrity bug requires an immediate stop without waiting for two consecutive metric windows. Conversely, a small variance in a low-sample ring may warrant a pause for verification rather than a hasty rollback.

### 6.3. Observation Windows Must Match Usage Cycles

Observing a ring for only 30 minutes may miss bugs that occur at end-of-day, weekends, or billing cycle close. Choose the window based on:

- Feature usage frequency.
- Batch and scheduler cycles.
- Data synchronization intervals.
- Cache/credential/token lifecycles.
- Peak load bursts and critical business moments.

If a bug only triggers when tenants close books at month-end, test or observe through an appropriate cycle before expanding. "Zero errors in 1 hour" is not enough if a critical workflow only runs once a week.

## 7. Designing Per-Ring Telemetry

Every request, device, or workload needs sufficient metadata to distinguish:

- Running release/version.
- Ring and cohort.
- Environment, region/site, and device/workload type.
- Rollout start time and config revision.
- Health status and update outcome.

Metrics must be segmented by ring so errors in a small group are not hidden. For example, if Ring 1 has 2% of traffic and a 50% error rate while the rest has zero errors, the aggregate metric might only be around 1%. That aggregate figure can cause an incident in a small ring to be underestimated.

### 7.1. Minimum Metrics

| Metric | Purpose |
| --- | --- |
| Eligible / assigned / installed / active | Distinguish who is eligible, assigned, installed, and actually running the version |
| Request count by ring | Measure actual traffic, not just user count |
| Errors/timeouts by ring | Detect group-specific degradation |
| p95/p99 latency | Detect tail latency |
| CPU/RAM/disk/network | Check resource impact |
| Update success/failure | Percentage of devices/workloads updated successfully |
| Rollback count and duration | Assess recovery capability |
| Business outcomes | Measure core business flows |
| Support tickets/feedback | Catch issues not yet visible in technical metrics |

### 7.2. Distinguishing Deployment State from Usage State

A device may have downloaded a package without installing it; a Pod may be running the new image without passing readiness; a user may be assigned to a ring without using the feature yet.

Track separately:

1. **Eligible:** within the scope allowed to receive the release.
2. **Assigned:** selected into the ring.
3. **Delivered:** artifact/config has been sent or downloaded.
4. **Installed/deployed:** new version is installed or rolled out.
5. **Healthy:** passes health checks.
6. **Active/exposed:** actually handling traffic or being used by users.

Simply reporting "95% rollout" without stating whether the denominator is eligible, assigned, installed, or active is misleading.

## 8. Orchestrating Rings by System Type

### 8.1. SaaS/Backend

Rings can be partitioned by tenant, region, cluster, or cohort:

- Create a set of internal tenants.
- Route preview tenants to the new cluster/version.
- Expand across tenant strata and regions.
- Use feature flags or a gateway to control cohorts.
- Keep Stable provisioned with enough capacity for rollback.

When multiple tenants share a database, ensure schema and data compatibility across tenants in different rings. If a migration alters a shared structure, do not assume tenants in older rings are unaffected.

### 8.2. Desktop/Mobile Clients

Rings can be based on user, device ID, OS version, or distribution channel:

- Internal build.
- Beta/preview opt-in.
- Representative group by device/OS/region.
- Progressive store rollout.
- Full availability.

Offline devices or users who do not open the app may receive updates late. Define how long older versions remain supported, whether APIs remain compatible, and whether a safe rollback/downgrade path exists. Some app stores or platforms do not support direct downgrades; in those cases, rollback may require a hotfix or server-side feature disablement.

### 8.3. IoT/Agent/Firmware Fleets

Rings should account for device type, site, network, power, current firmware, and remote recovery capability. For hard-to-reach devices, ensure:

- Signed artifacts and integrity verification.
- A/B partitions or boot fallback if hardware supports it.
- Post-update watchdogs and health signals.
- Rate limiting per site/network.
- Staged downloads to prevent load storms.
- Management channels to halt waves and collect status.

Do not place all devices of the same model in the first ring if they share a dependency or firmware bug that could break remote connectivity.

### 8.4. Kubernetes/Cloud Workloads

A ring can be a namespace, cluster, region, or set of tenants routed to the new version. Options include:

- GitOps promotion across environments/clusters.
- Deployments/Argo Rollouts for progressive delivery within a cluster.
- Gateway/service mesh for tenant/cohort routing.
- Feature flags to control functionality after deployment.

Distinguish cluster-level rings from request-level Canary. A pilot cluster might handle 100% of traffic for a group of tenants; Canary within a cluster splits requests between Stable and the new version. Both levels can work together, but must be measured and governed separately.

## 9. Example Ring Deployment Plan for a SaaS Service

Suppose `billing-api` is releasing version 4.3, modifying invoice workflows and database queries. The service has 1,000 tenants across three regions, spanning multiple plans and sizes.

| Ring | Audience | Planned Scope | Goals and Advancement Criteria |
| --- | --- | --- | --- |
| Ring 0 | Internal staff and test tenants | 5 internal tenants | Smoke tests, migration, permissions, logs/alerts, rollback rehearsal |
| Ring 1 | Opt-in preview tenants | 20 tenants | Workflow feedback, contracts, integration bugs, and support |
| Ring 2 | Representative tenants by region/plan/size | 100 tenants | Diverse data validation, p95, queues, capacity, and business logic |
| Ring 3 | Expansion group | 400 tenants | Validate high load, support, and stable metrics over a usage cycle |
| Ring 4 | All remaining tenants | 1,000 tenants | Complete rollout, monitor system-wide, and close rollback window |

These numbers are examples only. Do not assume 5, 20, 100, and 400 tenants produce proportional traffic percentages. Measure actual request volume and activity levels for each group.

### 9.1. Illustrative Guardrails

| Metric | Continue Threshold | Stop/Rollback Condition |
| --- | --- | --- |
| HTTP 5xx | Within threshold compared to baseline and inside SLO | Exceeds hard threshold or sustained increase |
| p95 latency | Within SLO with remaining capacity headroom | Breaches SLO or degrades dependencies |
| Invoice completion | Does not drop beyond agreed margin | Failed/duplicate transactions exceed hard guardrail |
| Data integrity | Zero invariant violations | Any severe violation triggers immediate stop |
| Queue lag | Stable within threshold | Sustained growth or dead-letter messages appear |
| Support | Tickets within support team handling capacity | Widespread incident or no viable support workaround |

Each threshold requires a measurement window, minimum sample size, owner, and action. Do not merely write "stable" without defining how it is verified.

## 10. Ring-Based Rollback

Rollback may affect only the currently deploying ring or require halting all rings that have received the new version. Scope depends on the fault:

- Bug occurring only on one device type: halt that device ring and keep others if there is no shared dependency.
- Shared schema bug: may impact all rings even if only one group runs the new code.
- Severe security bug: usually requires halting or disabling the feature across all potentially affected rings.
- Capacity bug: may slow promotion speed, reduce traffic, or scale infrastructure before continuing.

### 10.1. Rollback Procedure

1. Halt promotion so no new rings receive the release.
2. Identify affected scope by version, ring, region, tenant, and device.
3. Choose rollback, feature flag disablement, routing back to Stable, or forward-fix.
4. Confirm data and migrations are compatible with the previous version.
5. Drain traffic or stop updates in the affected ring.
6. Restore appropriate artifacts/configs and verify health.
7. Verify business transactions, queues, sessions, and data.
8. Notify support/customers according to the identified scope.
9. Record time to detect, time to halt promotion, and time to recover.

### 10.2. Do Not Assume Downgrade Is Always Possible

For desktop/mobile/firmware, downgrades may be unsupported or cause local data loss. For backends, database migrations may prevent the old version from reading the new schema. For clients, server APIs may have retired old contracts.

Before opening a ring, determine:

- Can the artifact be rolled back?
- Can configs/flags be restored?
- Can the old version read/write current data?
- If downgrade is impossible, what hotfix/forward-fix is ready?
- Do RTO/RPO meet business requirements?

## 11. State Management and Promotion

Each ring should have an explicit status:

| Status | Meaning |
| --- | --- |
| Planned | Targets and plan defined, not yet deployed |
| Ready | Passed preflight, ready to start |
| Deploying | Distributing artifacts/configs |
| Observing | Deployed, collecting evidence |
| Paused | Promotion paused for verification or waiting for samples |
| Approved | Passed gate, authorized to expand |
| Rejected/Aborted | Failed criteria, ring halted |
| Rolled back | Reverted to stable version/state |
| Completed | Ring finished and results recorded |

Do not jump from Planned straight to Approved just because no alerts fired. Approved status must have metric evidence, sample counts, an approver, and a timestamp.

### 11.1. Controlled Promotion

A promotion record should capture:

- Release ID, artifact digest, and config revision.
- Source ring and target ring.
- Eligible, assigned, and actually updated targets.
- Observation window and sample count.
- Guardrail and business metric results.
- Accepted blockers/exceptions.
- Human or automated approver.
- Promotion timestamp and rollback method.

This record enables operations teams to answer "why did we advance to the next ring?" with evidence rather than relying on memory or a chat message.

## 12. Common Mistakes When Organizing Rings

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Ring 0 has only engineers | Misses mainstream user behavior | Add opt-in and representative rings |
| Treating volunteers as representative of all | Selection bias | Create a stratified representative ring |
| Splitting by user % while ignoring traffic | One large tenant generates most of the load | Track both user/tenant share and request/resource share |
| Opening rings on a fixed schedule | Undetected bugs spread further | Promote based on release gates |
| Observing for too short a window | Misses batch, weekend, or billing cycles | Size windows to match workflows |
| Looking only at aggregate metrics | Bugs in small rings are masked | Build dashboards and alerts per ring/version |
| Not keeping Stable capacity | Rollback overloads Stable | Reserve capacity and rehearse taking traffic back |
| Ignoring shared schemas | Old rings are broken by new ring migrations | Use expand-contract and compatibility tests |
| No ring owner | Nobody decides to pause/abort | Assign accountable owners and escalation paths |
| Treating 100% assigned as 100% installed | Inaccurate rollout reporting | Track eligible/assigned/delivered/installed/healthy/active |

## 13. Practice Lab: Building a Ring Release Plan

### Context

A company is preparing to release a new monitoring agent to 10,000 servers across multiple regions. The new agent changes how metrics are collected and adds batched data transmission. Some servers run critical workloads, have constrained resources, and experience unstable network connections.

Information:

- 100 lab/internal servers.
- 300 servers belonging to an opt-in operations group.
- 1,000 representative servers across OS, region, and workload types.
- 3,000 expansion servers.
- 10,000 servers fleet-wide.

### Tasks

1. Construct five rings and selection criteria for each ring.
2. Explain why Ring 0 and Ring 1 are not yet representative enough.
3. Define health, resource, data delivery, and support metrics.
4. Set Continue/Pause/Rollback conditions for each ring.
5. Specify how to halt the rollout if the agent spikes CPU or network usage.
6. Propose a rollback or forward-fix mechanism if the agent does not support downgrades.
7. Design a report distinguishing assigned, installed, healthy, and active states.

### Solution Guidelines

Ring 0 uses the 100 lab/internal servers to test installation, upgrades, artifact signatures, connectivity, and telemetry. Ring 1 uses the 300 opt-in servers to gather operational feedback while noting this group may not be representative. Ring 2 selects 1,000 servers stratified by OS, region, workload, capacity, and network; avoid purely random selection if critical servers require separate controls. Ring 3 opens 3,000 servers once metrics and support pass; Ring 4 opens fleet-wide only after checking telemetry-ingestion backend load and recovery readiness.

Track CPU/memory overhead, network egress, batch delivery success, queue lag, agent crash/restart, missing telemetry, and rollback duration. If CPU/network exceeds hard thresholds, pause promotion and halt the wave; if the agent causes loss of management connectivity or disrupts critical workloads, abort per the incident plan. If downgrade is unsafe, rely on a server-side kill switch, config rollback, or a signed forward-fix agent; never force a downgrade if it risks losing local state.

## 14. Pre-Expansion Checklist for a Ring

### Audience and Scope

- [ ] Ring has clear goals and an owner.
- [ ] Targets are selected using explainable criteria.
- [ ] Segments represent key regions, devices, tenants, and critical workloads.
- [ ] User share, traffic share, and blast radius have been calculated.
- [ ] Eligible/assigned target list and actual status are tracked.

### Technical and Operational

- [ ] Artifact digest, config revision, and release ID are recorded.
- [ ] Health checks, telemetry, and alerts work per ring.
- [ ] Capacity for the current and next rings is sufficient.
- [ ] API/schema/session/event compatibility holds during rollout.
- [ ] Support, runbooks, and on-call staff are ready.
- [ ] Rollback/forward-fix is verified with defined RTO/RPO.

### Promotion Gate

- [ ] Sufficient observation duration and sample count.
- [ ] Error rate, latency, resource, and business metrics pass.
- [ ] No critical data/security defects.
- [ ] Bugs and user feedback have been triaged.
- [ ] Human or automated approval granted for the next step.
- [ ] Decision and evidence saved in the promotion record.

## Key Takeaways

Ring deployment structures releases from **internal → opt-in → representative → broad scope → all users**. Each ring validates a distinct layer of risk: installability, real-world experience, representativeness, large-scale load, and system-wide readiness.

Do not expand solely because the previous ring's timer expired. Require sufficient metric samples, passing guardrails, compatible data, ready support, and viable rollback. Distinguish assigned users from actual traffic and updated devices; maintain per-ring state so you know exactly where each version lives and why it was cleared to proceed.
