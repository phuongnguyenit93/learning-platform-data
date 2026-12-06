# Handling Customers Requiring Deployment Windows or Pinned Versions

> **Chapter:** Ring Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

In a multi-tenant SaaS product, not every tenant can upgrade at the same time. Some customers accept new versions immediately upon release; some want early access; some require advance notice and agreed maintenance windows; and customers with dedicated environments may require holding a specific version for contractual periods or certification processes.

Ring Deployment partitions the fleet into deployment rings. Each ring is a group of tenants, clusters, or environments with defined release policies and upgrade schedules. New builds progress sequentially through rings, gated by health checks and approvals before expanding. This shrinks the blast radius of defects and accommodates varying customer deployment schedules.

The challenge lies in operating multiple versions simultaneously. While later rings remain on older versions, the system must preserve API, schema, event, control plane, and dependency compatibility throughout the version-skew period. If customers stay pinned to custom versions too long, support costs and security risks rise as well.

After this lesson, learners will be able to:

- Design rings by risk level, customer tier, deployment region, and contractual requirements.
- Handle tenants requiring maintenance windows, custom deployment schedules, or pinned versions.
- Establish promotion, hold, freeze, and emergency rollout policies across rings.
- Manage version skew and compatibility across control plane, data plane, APIs, schemas, and events.
- Schedule across timezones, cap concurrency, and track per-tenant progress.
- Define version support windows, mandatory upgrade procedures, and controlled exceptions.
- Roll back or return customers to a safe state without corrupting data.

## 1. What Problem Does Ring Deployment Solve?

A release can be rolled out by rings as follows:

```mermaid
flowchart TD
    A[Build and verify artifact] --> B[Ring 0: internal / staging]
    B --> C{Health and release gates pass?}
    C -->|No| X[Hold / roll back / investigate]
    C -->|Yes| D[Ring 1: pilot / opt-in customers]
    D --> E{Gates and customer feedback pass?}
    E -->|No| X
    E -->|Yes| F[Ring 2: standard customer group]
    F --> G{Gates and capacity pass?}
    G -->|No| X
    G -->|Yes| H[Ring 3: customers with custom schedules]
    H --> I[Ring 4: remaining fleet / completion]
```

Rings define **release scope and ordering**. Inside each ring, the system can still use Rolling Update, Blue-Green, or Canary to deploy versions to Pods/instances. Both concepts address distinct layers:

- Rings determine *which customers or environments upgrade, and when*.
- In-ring deployment strategies determine *how workloads are replaced and traffic is shifted*.

For example, Ring 1 may contain 10 pilot tenants where each tenant upgrades via dedicated Blue-Green; Ring 2 may contain 100 tenants upgraded via Rolling Update within a shared window. Every ring does not need the same workload-layer strategy, though differences must be documented and tested.

### 1.1. Common Rings

| Ring | Composition | Purpose | Typical Policy |
|---|---|---|---|
| Ring 0 — Internal | Dev, staging, internal tenants | Verify artifacts, migrations, and operations | Early deploy, automated tests, and smoke tests |
| Ring 1 — Pilot | Opt-in customers, fast-feedback groups | Test behavior on real workloads at small scale | Opt-in, close support, fast rollback capability |
| Ring 2 — Early access | Representative customer group across industry/region/size | Test workload and dependency diversity | Expand after release gates, includes bake time |
| Ring 3 — Standard | Majority of standard tenants | Controlled fleet expansion | Scheduled by region/tenant shard, concurrency caps |
| Ring 4 — Scheduled / Regulated | Customers requiring maintenance windows, notice, or approval | Honor operational schedules and contract terms | Maintenance windows, pre-confirmation, dedicated runbooks |
| Ring 5 — Dedicated / Pinned | Dedicated environments or tenants needing separate version support | Manage upgrade schedules and longer version skew | Release channels, time-bound pins, planned upgrades |

Ring names and counts are conventions. They can be merged or split by architecture, but every ring must have clear membership criteria, an owner, policies, and promotion conditions.

### 1.2. When Is a Dedicated Ring Necessary?

Consider a separate schedule/ring when customers have:

- Maintenance windows restricted to specific days/hours.
- Change approval processes, UAT testing, or pre-upgrade sign-off.
- Significantly different timezones and business hours.
- Dedicated environments, private clouds, on-premises, or isolated clusters.
- Integration dependencies requiring coordinated upgrades with their systems.
- Compliance or contractual mandates governing notice, downtime, and version support.

Do not create a dedicated ring for an unanalyzed one-off request. Each additional ring increases operational branches, configurations, dashboards, schedules, and test version combinations. First verify whether the requirement can be met via maintenance windows, release channels, or feature configuration within existing rings.

## 2. Defining Ring Membership and Customer Policies

### 2.1. Selecting Ring Partitioning Criteria

A tenant can be assigned to a ring using multiple attributes:

- Readiness tier: internal, opt-in pilot, standard, or scheduled.
- Region, cloud account, cluster, cell, or tenant shard.
- Contract type, notice period, and maintenance window requirements.
- Business criticality, traffic volume, or supportability.
- Current version, compatibility state, and migration status.

Never use a single attribute like revenue to determine release risk. Pilot rings must represent diverse workloads and integrations, not merely the easiest customers to contact.

### 2.2. Separating Ring, Release Channel, and Version Pin

Three related but distinct concepts:

| Concept | Question Answered | Example |
|---|---|---|
| Ring | Which wave/batch upgrades this tenant? | Pilot, Standard, Scheduled |
| Release channel | What type of release does this tenant receive? | Stable, Long-term support, Preview |
| Version pin | Which artifact/version is the tenant held at, and until when? | `2026.11`, pinned until agreed date |

A tenant might sit in the Scheduled ring, follow the Long-term support channel, and currently pin version `2026.08`. Store these three attributes separately rather than overloading a single `ring` field to govern multiple policies.

### 2.3. Tenant Rollout Profile

Fleet management systems should maintain a release profile per tenant or deployment target. Example fields:

| Field | Meaning |
|---|---|
| `tenant_id` | Tenant or customer environment identifier |
| `deployment_target` | Target cluster, cell, region, or environment |
| `ring` | Current deployment group |
| `release_channel` | Stable, preview, or LTS |
| `current_version` | Currently running version |
| `target_version` | Planned upgrade version |
| `pinned_until` | Pin expiration timestamp, if any |
| `maintenance_window` | Customer-approved schedule and timezone |
| `approval_state` | Pending, approved, rejected, or not-required |
| `last_successful_release` | Most recent successful release |
| `compatibility_state` | Schema/API/event compatibility status |
| `owner` | Accountable internal team |

Sensitive contract details or customer contacts should live in appropriate CRM/governance systems. The release orchestrator only needs normalized policies and required permissions.

### 2.4. Ring Rules Must Be Deterministic and Audited

Do not allow tenants to switch rings via request headers. Changing rings is an authenticated administrative operation with audit logging and an owner.

Rules should ensure:

- One tenant has one effective ring state per deployment target.
- Pinned tenants are not automatically promoted by general schedules.
- Ring changes carry explicit effective timestamps and release targets.
- Changes to schedules, channels, pins, or approvals record actor and rationale.
- Ring membership does not mutate mid-rollout without a defined procedure for in-flight state.

## 3. Handling Customers Requiring Maintenance Windows

### 3.1. Collecting and Normalizing Maintenance Windows

A maintenance window is the timeframe a customer permits service-impacting operations. Never store only a string like "Saturday 01:00" because it lacks timezone, recurrence rules, and holiday handling.

Minimum information:

- IANA timezone, e.g., `Asia/Ho_Chi_Minh` or `America/New_York`.
- Start and end date/time, or weekly recurrence rules.
- Blackout/freeze dates when deployments are prohibited.
- Minimum advance notice period and approval deadline.
- Expected duration, maximum duration, and allowed downtime.
- Window confirmation contacts and incident communication channels.
- Deferral conditions if health gates, backups, or dependencies are unready.

Store timestamps in UTC for scheduling and auditing while preserving the original timezone for local calendar display. For recurring rules, compute occurrences using the IANA timezone to handle daylight saving time; never blindly add 24 hours per local day.

### 3.2. Pre-Window Verification

A standard workflow may include:

1. Identify target version, scope of changes, expected downtime, and risks.
2. Send notice per contractual terms or service policies.
3. Collect customer approval if required.
4. Confirm the window remains valid and does not overlap a blackout.
5. Verify capacity, backup/restore, schema compatibility, and dependency health.
6. Confirm support team, on-call staff, and communication channels during the window.
7. Lock the schedule or create a change record to prevent overlapping releases on the same target.

Notices must state start/end times in the customer's timezone, maximum downtime, potentially impacted features, required customer prep actions, and incident contact methods.

### 3.3. Decisions Inside the Window

During the maintenance window, the orchestrator must re-verify conditions immediately before execution. Customer approval of a calendar slot does not oblige the system to deploy if dependencies are failing or release gates have failed.

Suggested states:

| State | Meaning | Action |
|---|---|---|
| Scheduled | Slot reserved | Wait until valid start time |
| Awaiting approval | Needs customer confirmation | Do not start without required approval |
| Preflight | Checking readiness, backups, quotas, and dependencies | Proceed only when all mandatory gates pass |
| In progress | Deploying | Monitor health and progress |
| Paused | Conditions temporarily unmet | Hold safe state, notify owner |
| Completed | Target version verified | Write release record and notify outcome |
| Rolled back | Reverted to prior state or fallback | Reconcile data, log root cause, and plan retry |
| Rescheduled | Window deferred | Book new slot and re-notify |

If preflight fails, defer cleanly and notify per runbook. Never stretch a maintenance window indefinitely or push through just to hit a deadline when safety conditions no longer hold.

## 4. Handling Customers Requiring Custom Versions or Version Pins

### 4.1. Distinguishing Short-Term Pins from Long-Term Release Channels

Version pinning can be justified when a customer needs to finish UAT, integration certification, or coordinate upgrades of dependent systems. However, pins must never become permanent states without owners or expiration dates.

| Requirement | Appropriate Handling | Required Controls |
|---|---|---|
| Defer one release for testing | Time-bound pin | Expiration date, owner, and next target release |
| Upgrade on a less frequent cycle | Release channel/LTS | Release schedule, patch scope, and support policy |
| Need an isolated environment | Dedicated deployment target | Standard IaC, capacity, security patches, and dedicated runbook |
| Need contract-specific configuration | Tenant configuration/feature policy | Config schema, test matrix, and audit |
| Want to maintain a separate code branch | Consider only as an approved exception | Maintenance cost, security backports, and end date |

Prefer a single shared artifact configured via per-tenant policies or feature flags. Forking custom code branches multiplies the variants that must be built, tested, security-scanned, supported, and rolled back. If a custom build is genuinely unavoidable, treat it as a formal release channel with a dedicated owner and lifecycle.

### 4.2. Pin Policies Must Be Time-Bound

A pin record should contain:

- Pinned version and target scope.
- Business/technical justification and approver.
- Start date, expiration date, and next review date.
- Mandatory security patches that must be applied.
- Next supported version and migration requirements.
- Conditions to unpin or transition to LTS/dedicated channels.

When a pin nears expiration, notify the internal owner and customer per procedure. Do not automatically lift a pin if customer approval is required; nor should you let a pin expire and force an abrupt upgrade without compatibility checks.

### 4.3. Version Support and Version Skew Budget

Version skew is the state where components or tenants across the fleet run different versions. Define how many versions are supported concurrently and the maximum duration a tenant may lag behind the stable channel.

Example policy:

- Stable channel: current version and one prior version fully supported.
- LTS channel: receives security/critical patches on a longer schedule with an explicit end-of-support date.
- Pinned release: time-bound exception; retained only within compatibility and security policy limits.
- Unsupported: no longer receives patches; requires an upgrade plan or contractual service termination terms.

Exact figures must reflect team capacity and service commitments. Never promise indefinite support for every version, as each added version multiplies test combinations and backport overhead.

## 5. Ensuring Compatibility Across Mixed-Version Rings

### 5.1. API and Control Plane Compatibility

In multi-tenant SaaS, the control plane may upgrade ahead of data planes or agents in customer clusters. During version skew, the new control plane must communicate with older agents within published bounds.

API design should favor:

- Additive changes: adding optional fields, endpoints, or new capabilities.
- Clients/servers ignoring unknown fields where contracts allow.
- Version negotiation or capability discovery when behavior depends on features.
- Clear deprecation windows before removing old APIs or fields.
- Contract tests between the control plane version and all supported agent versions.

Avoid simultaneously renaming fields, changing types, or altering semantics in ways older rings cannot parse. When breaking changes are unavoidable, deploy adapters or two-phase migrations.

### 5.2. Database Schemas and Migrations

When tenants upgrade at different times, schemas may be shared per cluster or isolated per tenant. Both models require compatibility policies.

For shared databases:

- Migrations must remain compatible with all application versions running within the version skew budget.
- Avoid dropping or renaming fields while older rings still use them.
- Use expand–migrate–contract: add new structures, deploy compatible code, backfill/reconcile, and drop old structures only after the rollback window closes and old consumers are gone.
- Measure duration, load, and cross-tenant impact of migrations involving locks or large scans.

For per-tenant databases:

- Track schema version in each deployment target's profile.
- Test migrations before opening customer windows.
- Run migrations in batches with concurrency caps to avoid overloading the control plane or database service.
- Define backups, restores, and roll-forward options if migrations cannot safely roll back.

Rolling back a binary does not roll back a schema. Release plans must state which prior version the schema remains backward-compatible with and the conditions permitting binary downgrade.

### 5.3. Events, Queues, and Background Workers

During ring version skew, new producers may emit events old consumers do not understand. Ensure:

- Event schemas remain compatible via additive fields.
- Events are versioned when semantics change.
- Consumers safely ignore unknown fields.
- Dead-letter queues, replay, and poisoned-message handling exist.
- New and old workers can process shared queues without creating duplicate side effects.
- Concurrency is controlled when multiple rings share a broker.

If an event is not backward-compatible, upgrade consumers before producers or use a time-bound adapter/dual-publish mechanism. Never emit new events to old tenants/workers before verifying readability.

### 5.4. Configuration and Feature Flag Compatibility

Do not use feature flags to hide an incompatible schema or API. Flags can toggle code paths, but they cannot fix an old binary unable to parse a new config format.

Manage configuration via:

- Versioned config schemas with validation.
- Safe defaults for new fields.
- Capability checks before pushing configs to agents/tenants.
- Feature flags with owners, targets, expiration dates, and rollback states.
- Per-ring config diff checks prior to promotion.

## 6. Scheduling Rollouts Across Rings and Maintenance Windows

### 6.1. Decouple Release Orchestration from Per-Tenant Schedules

A fleet orchestrator should manage the system-wide release campaign, while a scheduler handles each tenant's individual windows. The campaign defines target version, gates, ring order, and rollout caps. The scheduler determines which tenants are eligible to run at the current time.

Reference flow:

1. Create a release campaign with artifact digest, target version, migrations, and release notes.
2. Select the first ring and eligible tenant set.
3. Filter out tenants that are pinned, frozen, outside their maintenance window, or experiencing incidents.
4. Run preflight checks per tenant/target.
5. Schedule by region/timezone within concurrency limits.
6. Deploy using the chosen workload strategy.
7. Wait for bake time and evaluate tenant, ring, and fleet gates.
8. Promote to the next ring once gates pass.
9. Hold scheduled/pinned tenants according to their individual schedules or policies.
10. Close the campaign when all targets finish or have an explicit disposition.

### 6.2. Limiting Concurrency and Blast Radius

Do not upgrade all eligible tenants at once. Cap concurrent deployments based on:

- Capacity of the control plane, registry, artifact store, and pipelines.
- Migration load on databases, queues, and networks.
- On-call staffing available to handle incidents.
- Number of tenants in the same region/cell or sharing dependencies.
- Criticality and integration complexity.

For instance, cap at 5 tenants per cell per wave and at most 2 heavy database migrations simultaneously. Calculate limits from real load rather than universal defaults.

### 6.3. Handling Overlapping Schedules and Blackouts

The scheduler must resolve:

- Two release campaigns targeting the same tenant.
- Maintenance windows colliding with backups, batches, or major business events.
- Customers modifying or canceling windows last minute.
- Local calendars with DST transitions or public holidays.
- Quarterly, year-end, or audit freeze periods.

Place locks by deployment target and operation type to prevent concurrent releases. If a window is canceled before rollout starts, reschedule. If rollout already began, follow the runbook to bring the deployment to a safe state before releasing the lock.

## 7. Release Gates at Tenant, Ring, and Fleet Levels

A ring promotes only when both technical gates and customer conditions pass.

### 7.1. Tenant-Level Gate

- Artifact digest and target version match the campaign.
- Cluster/instances, quotas, and dependencies have capacity.
- Backups/snapshots or recovery mechanisms verified if required.
- Schema/API/events compatible with current version and rollback target.
- Maintenance window and approval remain valid.
- Health checks, readiness, smoke tests, and business metrics pass.
- No active incidents or change freezes blocking rollout.

### 7.2. Ring-Level Gate

- Tenant completion and success rates meet thresholds.
- Error rate, latency, restarts, queue lag, and dependency saturation stay within guardrails.
- No common fault appearing across multiple tenants on the same version.
- Support tickets/feedback and UAT results show no severe regressions.
- Sufficient bake time and representative tenant/traffic coverage.
- Adequate support capacity for the next ring.

### 7.3. Fleet-Level Gate

Before closing a release campaign, verify:

- All tenants are on the target version or hold a valid disposition: pinned, scheduled, deferred, failed, or unsupported.
- No rollouts remain in an ambiguous state.
- Version skew remains inside support policy.
- Control plane, APIs, schemas, and events remain compatible with tenants still on older versions.
- Release notes, customer communications, and incident records are updated.

Do not mark a campaign complete just because most tenants upgraded if any tenant remains in a failed state without an owner or remediation plan.

## 8. Example Ring and Maintenance Window Policy

Example of a multi-region order management SaaS:

| Ring | Scope | Schedule | Promotion |
|---|---|---|---|
| R0 | Staging and internal tenants | Immediately after build | Smoke, migration, and contract tests pass |
| R1 | 5 pilot tenants across varied workloads | Day 1, internal schedule | 24-hour bake with zero critical regressions |
| R2 | 20 early-access tenants | By region, capped concurrency | Metrics pass, support sees no systemic errors |
| R3 | Standard tenants | Per-cell waves over 2–3 days | Each wave passes before opening next wave |
| R4 | Tenants requiring maintenance windows | Confirmed local timezone schedule | Preflight and approval pass within each window |
| R5 | Dedicated/LTS/pinned | Per contract or custom schedule | Version within support window, security policy passes |

Numbers and durations illustrate workflow design. An R4 tenant may upgrade after R3; that does not mean R4 remains on old artifacts forever. An R5 tenant may receive dedicated LTS security patches while still complying with version support and compatibility policies.

### 8.1. Example Tenant Schedule

| Tenant | Region/Timezone | Ring | Window | Current Version | Target |
|---|---|---|---|---|---|
| `tenant-a` | APAC / Asia-Ho_Chi_Minh | R3 | Tuesday wave 02:00 UTC | 2026.10 | 2026.11 |
| `tenant-b` | EU / Europe-Berlin | R4 | Sunday 01:00–02:00 local | 2026.09 | 2026.11 |
| `tenant-c` | US / America-New_York | R4 | Saturday 23:00–00:30 local | 2026.10 | 2026.11 |
| `tenant-d` | Dedicated / Asia-Singapore | R5 | Per change approval | 2026.08 LTS | 2026.11 LTS patch |

Illustrative local times must convert to UTC when stored as concrete schedules. For local schedules, the scheduler must handle DST and verify the window remains valid on the execution date.

## 9. Example Ring Policy and Release Campaign Configuration

The YAML below illustrates a conceptual policy for a fleet orchestrator. This is not a standard Kubernetes API resource; field names should match your organization's release management system.

```yaml
releaseCampaign:
  id: orders-2026-11
  targetVersion: "2026.11"
  artifactDigest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  compatibility:
    minimumControlPlane: "2026.08"
    supportedDataPlaneRange:
      - "2026.08"
      - "2026.11"
    schemaStrategy: expand-migrate-contract
  rollout:
    maxConcurrentTargets: 5
    maxConcurrentMigrationsPerCell: 2
    bakeTime: 24h
    failurePolicy: pause-ring
  rings:
    - name: internal
      order: 0
      selector:
        environment: internal
      approval: automatic
    - name: pilot
      order: 1
      selector:
        releaseOptIn: true
      approval: automatic-after-health-gate
    - name: standard
      order: 2
      selector:
        releaseChannel: stable
      approval: automatic-after-ring-gate
    - name: scheduled
      order: 3
      selector:
        maintenanceWindowRequired: true
      approval: customer-confirmation
    - name: dedicated
      order: 4
      selector:
        deploymentType: dedicated
      approval: change-record
```

Production policies must validate that selectors do not overlap unintentionally, no tenants are orphaned, `supportedDataPlaneRange` reflects actually tested versions, and every exception has an owner. Never use placeholder digest strings in production.

### 9.1. Example Pin Record

```yaml
tenantReleasePolicy:
  tenantId: tenant-d
  releaseChannel: lts
  pinnedVersion: "2026.08"
  pinReason: "Customer integration certification"
  approvedBy: "release-governance"
  effectiveFrom: "2026-11-01T00:00:00Z"
  expiresAt: "2026-12-15T00:00:00Z"
  requiredSecurityPatches:
    - "2026.08.4"
  nextTargetVersion: "2026.11"
```

This is a structural example, not real customer data. Pins must carry expiration dates, security patch policies, and next target versions. Never leave a tenant stranded on an old version simply because `pinnedVersion` is set.

## 10. Promotion, Hold, Freeze, and Emergency Rollout

### 10.1. Promotion

Promotion opens the next ring once the current ring has sufficient evidence:

1. Target completion rate meets threshold.
2. Zero severe errors or unexplained systemic incidents.
3. Technical and business metrics pass across bake time.
4. Dependencies and capacity retain headroom.
5. Tenants requiring approval confirmed on schedule.
6. Version skew stays within budget.

Promotion can be automated in low-risk rings and require manual approval before large or regulated rings. Record the decision-maker, timestamp, metrics, and campaign version.

### 10.2. Hold and Freeze

A hold pauses ring expansion or pauses a target awaiting conditions. A freeze is a policy prohibiting starting releases during a timeframe, usually set by customers or the organization.

Distinguish:

- Metric hold: requires investigation and explicit resume criteria.
- Capacity hold: waits for load reduction or resource scaling.
- Scheduled freeze: deployments barred during declared blackout periods.
- Customer hold: customer requested deferral or pending approval.
- Security hold: vulnerability or advisory requires re-evaluating the release artifact.

Each hold needs a reason code, owner, next review time, and lift conditions. Never clear a hold just to let the scheduler keep moving.

### 10.3. Emergency Security Rollout

When a critical vulnerability arises, normal ring schedules may not meet remediation timelines. Maintain a dedicated emergency process:

- Identify affected versions and tenants.
- Verify the patch, compatibility, and blast radius.
- Notify per contract and applicable regulations; if urgent deployment is required, document justification and approvers.
- Prioritize high-exposure tenants while still checking health and rollback readiness.
- Monitor wave by wave with controlled concurrency.
- Track tenants unable to upgrade immediately, interim mitigations, and deadlines.

Emergency does not mean skipping all release gates. Bake times may be shortened with authorized approval, but minimum guardrails, test evidence, and a plan for pinned tenants are still required.

## 11. Rollback in a Multi-Ring Environment

Rollback can apply at tenant, wave, ring, or fleet scope. Do not assume an error in one tenant requires rolling back every tenant; nor should you ignore a systemic bug just because it appeared in a small ring.

### 11.1. Choosing Rollback Scope

| Scope | When Appropriate | Conditions |
|---|---|---|
| Single tenant | Bug caused by custom config/integration | Stable version is data-compatible and tenant is isolated |
| Single wave/cell | Bug concentrated in one infrastructure group or region | Other waves lack exposure or can continue safely |
| Single ring | Regression tied to shared cohort or version | Halt promotion and identify tenants in the ring |
| Entire fleet | Systemic, security, or data bug with broad impact | Recovery and compatibility paths exist for all targets |

### 11.2. Rollback Procedure

1. Halt promotion and close new rollout enrollments/queues.
2. Identify affected tenants, rings, regions, and versions.
3. Verify rollback feasibility for binaries, schemas, configs, and events.
4. Shift traffic or workloads to the safe version using the ring's deployment strategy.
5. Monitor health, error rate, latency, and dependencies post-rollback.
6. Reconcile transactions, queue messages, jobs, and side effects.
7. Update release records, notify affected customers, and plan retries.

If schemas already changed incompatibly, binary rollback may be unsafe. Use roll-forward or compensating migrations per runbook; never run down-migrations automatically without knowing data impact.

### 11.3. Tenants Remaining on Old Versions

When rolling back newer rings, un-upgraded tenants can remain on older versions. Verify the control plane and dependencies do not accidentally push new configs/events to those tenants. Maintain compatibility contracts and capability/version-aware routing.

## 12. Fleet Observability and Release Reporting

Dashboards must show progress by both ring and tenant, not just a single fleet-wide percentage.

Suggested metrics:

| Metric | Purpose |
|---|---|
| `release_targets_total{ring,status}` | Total targets by ring and status |
| `release_duration_seconds{ring}` | Deployment duration per ring |
| `release_success_total{ring,version}` | Successful release count |
| `release_failure_total{ring,reason}` | Failures by ring and reason |
| `release_paused_targets{reason}` | Targets currently in hold/freeze |
| `version_skew_targets{current_version}` | Tenant count per version |
| `maintenance_window_missed_total` | Count of missed or canceled windows |
| `rollback_total{scope,reason}` | Rollbacks by scope |
| `migration_duration_seconds` | Migration duration and capacity impact |

Avoid putting raw tenant IDs in metric labels at large scale due to cardinality. Query detailed dashboards from the release database or label by ring/region/cell; look up specific tenants via access-controlled release records.

Release records should store:

- Campaign ID, artifact digest, source commit, and target version.
- Ring, tenant/target, region/cell, and release channel.
- Maintenance window, timezone, approval, and change record.
- Before/after versions, schema version, and migration result.
- Start/end timestamps, health gates, and metric snapshots.
- Human or automated actor performing promote/hold/rollback.
- Failure reason, incidents, customer communications, and follow-up actions.

## 13. Practice Lab: Upgrading Tenants by Ring and Custom Schedule

Execute in staging or a fleet sandbox with simulated tenants. Never alter maintenance schedules or versions of production customers.

1. **Build sample fleet.** Create at least 12 simulated tenants distributed across regions, deployment types, and readiness tiers.
2. **Define rings.** Create Internal, Pilot, Standard, Scheduled, and Dedicated/Pinned; define selectors and owners.
3. **Define customer policies.** Assign maintenance windows with timezones, blackouts, approvals, and release channels per tenant.
4. **Create release campaign.** Pick artifact digest, target version, compatibility range, migration, and concurrency caps.
5. **Run internal ring.** Deploy, verify health, schemas, and API contracts; write release records.
6. **Run pilot.** Select representative tenants, observe metrics and feedback; promote only after bake gates pass.
7. **Run standard waves.** Cap tenants/cell, monitor capacity, and pause on regression.
8. **Handle scheduled tenants.** Simulate a customer canceling a window; verify the scheduler reschedules without deploying outside allowed hours.
9. **Handle pinned tenants.** Pin a tenant with an expiration, apply mandatory security patches, and verify pre-expiration alerts.
10. **Verify version skew.** Run a new control plane with old agents; verify API/config/event compatibility across the supported range.
11. **Rehearse rollback.** Inject a single-tenant fault and a wave-wide fault; choose appropriate rollback scopes, reconcile data, and keep un-upgraded tenants safe.
12. **Close campaign.** Account for completed, scheduled, pinned, deferred, and failed targets; ensure every state has an owner and plan.

Recording table:

| Metric | Result |
|---|---|
| Tenants per ring | … |
| Release channel and version pins | … |
| Maintenance windows/timezones | … |
| Completed/pending approvals | … |
| Max concurrency per cell | … |
| Duration per ring and bake time | … |
| Success/fail/paused/deferred targets | … |
| Maximum version skew | … |
| Control/data plane compatibility test | … |
| Migration and queue/event results | … |
| Reschedules or missed windows count | … |
| Rollback scope and recovery time | … |
| Remaining pinned tenants and expirations | … |
| Release records missing owner/action | … |

**Completion criteria:** learners partition rings with rationale; deploy accurately within maintenance windows and approvals; keep pinned tenants within version support; prove control/data plane and schema compatibility under version skew; enforce concurrency caps; and roll back at the right scope without disrupting un-upgraded tenants.

## 14. Ring Deployment Operational Checklist

- [ ] Rings have clear membership criteria, owners, and ordering.
- [ ] Ring, release channel, and version pin are managed as separate attributes.
- [ ] Tenants needing maintenance windows store timezones, blackouts, and approvals.
- [ ] Scheduler handles DST, overlapping windows, cancellations, and rescheduling.
- [ ] Pins carry justification, approver, expiration, security patch policy, and next target.
- [ ] Version support policy and version skew limits are defined.
- [ ] Control plane, APIs, configs, schemas, and events are compatible with all supported versions.
- [ ] Migrations follow expand–migrate–contract with backup/restore or roll-forward plans.
- [ ] Concurrency is capped by cell, dependencies, and support capacity.
- [ ] Tenant, ring, and fleet gates exist; Pass/Fail/Hold are distinguished.
- [ ] Emergency security rollout process and audited exceptions exist.
- [ ] Rollback scope selection and data/side-effect reconciliation exist.
- [ ] Dashboards track progress, version skew, errors, pins, and maintenance windows.
- [ ] Every incomplete tenant has a status, owner, and remediation plan.

**Operational principle:** rings determine which customers upgrade and when; release channels determine what type of release they receive; version pins hold a specific version within allowed limits. Manage these three decisions independently, preserve compatibility while the fleet runs mixed versions, and promote only when both health gates and customer conditions are satisfied.
