# Triggering Reassessment on Architecture, Load, Ownership, or Dependency Changes

A service may have passed its Operational Readiness Review (ORR) and operated steadily for months, yet readiness conclusions do not hold indefinitely. Architecture may shift from a single database to sharding; traffic may multiply; on-call teams may reorganize; providers may change APIs or deprecate versions; or a new region may launch. These shifts alter the assumptions the previous ORR rested upon. Old runbooks may break, capacity may fall short, alerts may miss the right responders, and recovery plans may fail new RTO/RPO targets.

Readiness reassessment is a deliberate review to determine how a change impacts safe operational capability, whether prior evidence remains valid, and whether additional tests, controls, or go/no-go decisions are needed. Not every change demands a full ORR rerun. Review depth must scale with impact, blast radius, uncertainty, and affected mandatory requirements.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, readiness spans ownership, SLIs/SLOs, system capacity, alerting, runbooks, security, and incident response. When architecture, load, ownership, or dependencies change, relationships across these domains shift too. For example, adding a message broker alters not just the architecture diagram, but also retries, queue monitoring, incident ownership, data consistency, and recovery drills. Service teams must define clear reassessment triggers, assign a coordinator, and store evidence supporting ongoing operation decisions.

## 1. Why Readiness Conclusions Must Be Reassessed

### 1.1. Readiness rests on a specific set of assumptions

An ORR conclusion reflects the state verified at a specific point in time within a defined scope. That scope typically covers:

- Architecture, topology, data flows, and failure domains.
- Traffic profiles, workload mix, capacity, and quotas.
- Service owners, operations teams, on-call coverage, and escalation paths.
- Internal dependencies, providers, contracts, and network paths.
- SLIs/SLOs, alert thresholds, dashboards, and runbooks.
- Data ownership, backup, restore, failover, and security controls.
- Release processes, deployment strategies, and rollback compatibility.

When a key assumption changes, related evidence can become stale or unrepresentative. For instance, load tests run before adding a synchronous call do not prove post-change latency; failover drills run before switching databases do not prove recovery for the new topology.

### 1.2. Readiness is a continuous state, not a one-time certification

Services keep evolving after go-live: adding features, changing configs, opening regions, onboarding tenants, switching vendors, or transferring operations teams. Therefore, readiness must be sustained through change management, observability, incident reviews, and trigger-driven reassessment.

Teams need not run a full ORR for every minor change. However, any change capable of invalidating operational safety assumptions must be screened to pick the right review level.

### 1.3. Consequences of skipping reassessment

Ignoring impactful changes can lead to:

- Insufficient capacity or quotas as traffic climbs.
- SLOs/alert thresholds misaligned with new journeys or loads.
- Runbooks referencing wrong components, commands, or contacts.
- New on-call teams lacking permissions or knowledge to respond.
- New dependencies adding failure modes or single points of failure.
- Backups/restores failing to cover new data stores or event flows.
- Security boundaries, secret access, or compliance scopes shifting unreviewed.
- Rollbacks incompatible with new schemas, events, or data.

A service may run smoothly under normal conditions yet lose recoverability during an incident. Reassessment must verify both steady-state paths and relevant failure scenarios.

## 2. Changes That Should Trigger Reassessment

### 2.1. Architecture and topology changes

Trigger an impact assessment upon changes such as:

- Splitting or merging services, moving to microservices, or changing service boundaries.
- Adding/removing databases, caches, brokers, queues, search engines, or storage.
- Switching between synchronous and asynchronous processing.
- Changing data flows, sources of truth, replication, or consistency models.
- Adding regions/zones or changing active-active/active-passive or failover topologies.
- Changing ingress, gateways, service meshes, DNS, routing, or network segmentation.
- Migrating cloud accounts, clusters, runtimes, platforms, or hosting providers.
- Changing deployment models, container base images, orchestration, or control planes.
- Altering trust boundaries, identity providers, authentication flows, or secret distribution.

Do not assess new components in isolation. Inspect inter-component relationships, startup ordering, failure propagation, retry amplification, data ownership, and fault isolation.

### 2.2. Load and workload profile changes

Common triggers:

- Substantial increases in request rates, concurrent users, or transaction volumes.
- Adding new tenants, regions, customer segments, or workloads.
- Shifts in traffic bursts, seasonality, or peak concentration.
- Larger payloads, heavier queries, or more processing steps.
- More consumers, scheduled jobs, larger batch sizes, or wider event fan-out.
- Growing storage, retention, or data cardinality.
- Queue age, retry rates, connection pools, or resource saturation nearing limits.
- Revised SLOs, latency targets, or business throughput targets.
- Changes in provider quotas, rate limits, or pricing tiers.

Load is not merely requests per second. Examine workload mix, read/write ratios, fan-out, payload sizes, concurrency, burst duration, background jobs, and retry behavior. Two systems at identical request rates can consume vastly different resources.

### 2.3. Ownership and support model changes

Reassess when:

- Service owners, technical owners, or accountable teams change.
- Development and operations teams split, merge, or hand over services.
- On-call rotations, primary/secondary coverage, or escalation paths change.
- Support contracts, shifts, or after-hours coverage levels change.
- Teams managing databases, networking, security, or platforms change.
- Vendor support contacts or service managers change.
- Production access, break-glass, JIT access, or approval authorities adjust.
- Operational knowledge concentrated in departing key individuals leaves the team.

Renaming a team does not necessarily alter readiness, whereas changing decision rights, capability, coverage, or actual accountability does. Confirm incoming owners have received runbooks, access, dashboards, backlogs, and incident responsibilities.

### 2.4. Dependency and provider changes

Dependencies include internal services, database platforms, identity providers, DNS, certificate authorities, message brokers, cloud control planes, payment providers, SaaS tools, or integration partners. Triggers include:

- API/schema/contract version changes or upcoming deprecations.
- SLA, support window, quota, rate limit, or region availability changes.
- Provider changes to endpoints, certificates, authentication, or callback behavior.
- Adding a new dependency onto the critical path.
- Existing dependencies experiencing recurring incidents, rising latency, or abnormal errors.
- Provider changes to data residency, security controls, or subprocessors.
- A dependency becoming a shared service, widening blast radius.
- Contract tests, health checks, or reconciliations failing.

Evaluate both directions: your service calling providers, and providers sending callbacks/webhooks into your system. Verify timeouts, retries, idempotency, circuit breakers, fallbacks, data consistency, and vendor escalation.

### 2.5. Incident, security, and objective-change triggers

Change requests are not the only triggers. Reassess after:

- Severe incidents, near misses, or recurring faults.
- Abnormal SLO burn or repeated error budget exhaustion.
- Security findings, credential exposures, or threat-model shifts.
- Audit/compliance findings or revised contractual obligations.
- Failed DR/restore/failover exercises.
- Changes to RTO/RPO, SLOs, criticality, or business operating hours.
- Missed alerts, paging failures, or unexecutable runbooks.
- Vendor outages invalidating dependency assumptions.

Incident reviews must generate actions identifying which readiness areas were impacted and whether current ORR conclusions remain valid.

## 3. Defining Triggers and Thresholds

### 3.1. Event-based triggers

Event-based triggers fire when a change is proposed or completed—for example, an approved architecture change, ownership transfer, provider deprecation notice, new region addition, or scheduled database migration.

Integrate these triggers into change/release workflows, architecture reviews, service catalogs, vendor management, and team handovers so reassessment occurs before changes hit production.

### 3.2. Threshold-based triggers

Threshold-based triggers fire when metrics or trends breach defined limits. Examples:

- Peak traffic exceeds the validated workload envelope.
- CPU, memory, storage, connection pools, or quotas remain near saturation.
- Queue oldest age or backlog growth exceeds operational limits.
- Dependency error rates/latencies exceed baselines over a defined window.
- SLO burn rates exceed warning thresholds across multiple windows.
- Tenant counts or data volumes exceed capacity forecast boundaries.
- On-call acknowledgement or escalation times degrade.

Thresholds must reflect baselines, SLOs, capacity models, and business impact. Never apply one uniform percentage across all services. Define duration, aggregation windows, denominators, scopes, and missing-data handling.

### 3.3. Periodic triggers

Some assumptions need scheduled checks even when no obvious change occurred. Examples:

- Service ownership and on-call contacts.
- Dependency inventories and vendor contacts.
- Backup/restore evidence and DR exercises.
- Access reviews and secret/certificate lifecycles.
- SLOs, alert routing, and runbook links.
- Capacity forecasts and quotas.

Cadence depends on criticality, policy, and rate of change. Periodic reviews do not replace event-based reassessment; they catch drift and unrecorded changes.

### 3.4. Immediate reassessment vs. watch thresholds

Distinguish:

- **Immediate reassessment:** changes risking loss of mandatory controls or affecting critical journeys, data integrity, security, or recovery paths.
- **Planned reassessment:** changes with lead time allowing evaluation prior to release/cutover.
- **Watch threshold:** trends nearing limits requiring heightened monitoring or planning before breach.
- **Periodic confirmation:** scheduled assumption verification.

If a trigger reveals active risk right now, invoke incident/change control immediately; do not wait to complete an ORR before acting.

### 3.5. Example trigger register

| Trigger | Signal | Initial action | Typical owner |
|---|---|---|---|
| Add database/shard | Architecture change approved | Data flow, backup, migration, monitoring, and failover impact review | Service/data/platform owner |
| Traffic growth | Forecast or observed peak exceeds workload envelope | Capacity review and load test | Service/SRE/platform owner |
| Team handover | Ownership/on-call record changes | Handover, access, training, and incident tabletop | Service owner/receiving lead |
| API provider deprecation | Notice or contract date | Compatibility, migration, fallback, and vendor escalation review | Integration owner |
| New region | New deployment/failure domain | Capacity, data residency, routing, DR, and on-call coverage review | Platform/network/data owner |
| Recurring incidents | Repeated incident pattern or SLO burn | Problem review and focused readiness reassessment | Service owner/SRE |
| RTO/RPO change | Business continuity target revised | Restore/failover evidence and recovery capacity review | Business/data/platform owner |

## 4. Impact Screening Before Choosing Reassessment Scope

### 4.1. Describe the change and rationale

Each trigger needs a change/event record covering:

- What changed, why, and effective date.
- Related components, services, environments, regions, tenants, and journeys.
- Before/after states and altered assumptions.
- Proposing owner and approving owner.
- Dependencies or teams requiring coordination.
- Existing evidence and open questions.

Do not open by asking "do we need another ORR?" before understanding the change. Start by identifying which readiness assumptions are impacted.

### 4.2. Use dependency graphs and service maps

Cross-check the change against current service maps, architecture diagrams, data flows, runtime inventories, and dependency catalogs. Identify:

- Upstream and downstream services.
- Synchronous calls, events, batches, and callbacks.
- Data stores, caches, queues, and sources of truth.
- Identities, secrets, certificates, and network paths.
- Monitoring, paging, and control planes.
- Failure domains, shared infrastructure, and common-mode risks.

If the service map is incomplete or out of sync with production, log that as a gap. Never assume a change affects only the directly modified component.

### 4.3. Blast radius analysis

Assess potential impact across services, tenants, regions, user journeys, data, and time. A shared dependency can spread blast radius across multiple services. An ownership change can disrupt all incident response even when zero code changed.

Document worst credible impact, detectability, isolation capability, and recovery options. Raise review depth for hard-to-reverse or rollback-free changes.

### 4.4. Identify affected readiness domains

| Domain | Impact questions |
|---|---|
| Ownership/support | Who holds new accountability? Do coverage and escalation change? |
| Architecture | Which components, data flows, failure modes, or trust boundaries change? |
| SLI/SLO | Do journeys, denominators, latency/error profiles, or targets change? |
| Capacity | Do workload envelopes, quotas, headroom, and saturation still hold? |
| Dependency | Do contracts, timeouts, retries, availability, or support models change? |
| Observability | Are metrics, logs, traces, alert routes, and dashboards still accurate? |
| Runbook/incident | Do triggers, commands, contacts, roles, or recovery steps change? |
| Security/data | Do identities, access, secrets, classification, residency, or retention change? |
| Release/change | Do rollouts, compatibility, rollbacks, or approvals change? |
| Recovery/continuity | Do backup, restore, failover, failback, and RTO/RPO still pass? |

### 4.5. Record unaffected domains

Explicitly record domains reviewed and found unaffected, with rationale. This avoids repeating full reviews unnecessarily and proves reassessment scope was deliberate. N/A requires rationale; never leave critical domains blank.

## 5. Selecting the Reassessment Depth

### 5.1. Delta assessment

A delta assessment focuses strictly on directly affected assumptions and evidence. Suitable when blast radius is narrow, easily reversible, and leaves other mandatory controls intact.

Example: changing a dashboard label without altering query/alert semantics may only need dashboard and runbook link checks. However, if that label routes alerts by tenant, paging and alert coverage must be tested.

### 5.2. Focused readiness review

A focused review examines one or a few interconnected readiness domains. Suitable when adding a dependency, shifting ownership, scaling load significantly, or modifying data flows while the rest of the service stays unchanged.

Example: adopting a new broker requires reviewing contract/event semantics, queue capacity, observability, retries/DLQ, on-call runbooks, and recovery/replay. Repeating the full security assessment may be unnecessary if trust boundaries and identities stay unchanged, provided rationale is documented.

### 5.3. Full ORR or re-certification

Consider a full ORR when changes substantially overhaul the operating model or shift multiple core assumptions at once, such as:

- Major re-architecture or platform/cloud/provider migration.
- Changing data stores/sources of truth and recovery architecture.
- Transferring service ownership alongside new support/on-call models and operational processes.
- Launching in a new region or market with different data residency/security/compliance rules.
- Changing criticality, SLOs, RTO/RPO, or business operating models.
- Severe incidents proving multiple readiness controls failed.

A full ORR can also be mandated by policy or authorized leadership even when initial screening looks narrow.

### 5.4. Review selection rules

| Condition | Recommended review level |
|---|---|
| No readiness assumptions affected; minor change with clear evidence | Standard change verification; log rationale |
| Single assumption affected; small blast radius; clear rollback | Delta assessment |
| One or a few linked domains affected; notable dependency or ownership shift | Focused readiness review |
| Multiple domains/core assumptions shifted or major operating model change | Full ORR/re-certification |
| Impact unclear or service maps/evidence missing | Default to broader scope until uncertainty narrows |

Never pick a lighter review merely to hit a deadline. When missing information obscures impact, uncertainty itself is a risk factor.

## 6. Reassessing When Architecture Changes

### 6.1. Update architecture and data flows

Verify diagrams reflect the new topology, protocols, sync/async paths, sources of truth, trust boundaries, and failure domains. Record new components, retired components, shared services, and sensitive data paths.

Check:

- Were new hops or synchronous dependencies added to critical paths?
- Did retry, timeout, ordering, or idempotency semantics change?
- Were caches or replicas added that alter consistency?
- Did any component become a single point of failure?
- Did network egress, DNS, TLS, or service identities change?
- Does any data cross into a different region/account/provider?

### 6.2. Update failure modes and resilience controls

Evaluate timeout budgets, retry amplification, circuit breakers, bulkheads, rate limits, load shedding, fallbacks, and degraded modes. A new dependency can trigger cascading failures even if it rarely errors.

When modifying topologies or stateful components, re-verify backup/restore, replication, failover/failback, fencing, and data reconciliation. Never treat an old DR drill as sufficient if data paths or recovery order changed.

### 6.3. Update SLIs/SLOs and observability

Verify metrics still represent user journeys. Splitting one service into two components may require SLIs for both end-to-end completion and component diagnosis. Update labels, dashboards, alert thresholds, log/trace propagation, and runbook links.

Avoid adding unowned metrics or alerts without recipients. Verify telemetry does not leak sensitive data in labels or span attributes.

### 6.4. Update release and rollback

Check schema/event/API compatibility between old and new versions, migration ordering, canaries, rollback/roll-forward paths, and points of no return. If the new topology cannot roll back to the prior version, document forward recovery and go/no-go conditions.

### 6.5. Minimum evidence for architectural changes

- Reviewed architecture/data flow diff.
- Dependency/failure mode and blast radius analysis.
- Contract/compatibility tests.
- Capacity/load evidence if latency or resource profiles change.
- Updated dashboards/alerts and runbooks.
- Recovery/rollback evidence for stateful changes.
- Security/data review if trust boundaries or data flows change.

## 7. Reassessing When Load Changes

### 7.1. Update the workload envelope

The workload envelope defines the validated load range: request rate, concurrency, payload sizes, read/write ratio, burst duration, tenant distribution, batch/event rate, and peak profile. When traffic grows, update forecasts and compare against the current envelope.

Do not rely on daily averages alone. Short bursts, large tenants, or resource-heavy requests can saturate the system even when average traffic looks low.

### 7.2. Capacity and headroom

Evaluate compute, memory, storage, network, connection pools, thread pools, database IOPS, queue throughput, provider quotas, and autoscaling limits. Check capacity when losing a node/zone/region and when dependencies slow down.

Headroom must align with policy/criticality. If target load passes only when every replica is healthy, the service may not survive routine failure modes.

### 7.3. Load, stress, spike, and soak tests

Select tests matching the change:

- Load tests verify expected traffic.
- Stress tests locate saturation points and over-capacity behavior.
- Spike tests check sudden bursts.
- Soak tests expose leaks, storage growth, and slow degradation.
- Failover-under-load tests check capacity when a failure domain drops.

Record workload profiles, datasets, environments, versions, warm-up phases, durations, metrics, and extrapolation limits.

### 7.4. SLIs/SLOs and alert thresholds

Higher traffic can shift baselines and error budget burn. Check SLI denominators, aggregation windows, percentiles, queue ages, and journey completion. Never relax alert thresholds merely to cut noise if doing so hides real degradation.

### 7.5. Automated metric-based triggers

Configure triggers when observed/forecast load nears the workload envelope, storage runway shrinks below scaling lead time, or quotas fall short of peaks. Triggers need duration, owners, actions, and escalations. A brief spike requires different triage than sustained upward growth.

## 8. Reassessing When Ownership Changes

### 8.1. Verify ownership and decision rights

When transferring owners/teams, update:

- Service owner and accountable team.
- Domain-level operational responsibilities.
- Decision authority for releases, rollbacks, failovers, and risk acceptances.
- Incident Commander, primary/secondary on-call, and escalations.
- Support hours, customer communication, and vendor coordination.
- Owners of dashboards, alerts, runbooks, backups, secrets, and access.

Do not merely rename the team in the catalog. Verify the incoming team understands responsibilities, holds access, and can execute critical operations.

### 8.2. Access and separation of duties

Audit JIT/least privilege, production access, break-glass, audits, approvals, and departing members' permissions. Revoke obsolete access; grant new access scoped by role and duration. Ensure responders have sufficient permissions to diagnose/mitigate without handing out broad admin rights as a shortcut for missing procedures.

### 8.3. Knowledge transfer and capability

Hand over dashboards, runbooks, known issues, dependency maps, incident histories, change calendars, recovery procedures, and open backlogs. Recipients should run tabletops or supervised operations to prove comprehension.

If only one person knows how to restore or fail over, log a key-person risk and a plan to eliminate the single-person dependency.

### 8.4. On-call and escalation tests

Test paging to primary/secondary, acknowledgements, escalations, and bridge access. Confirm schedules, timezones, holiday coverage, and backup rotations. Verify new responders can locate the right runbooks and reach dependency owners.

### 8.5. Receiving team acceptance

The receiving team confirms scope, ownership, access, open findings, support expectations, and incomplete items. If they decline a responsibility or lack capability to support it, escalate before marking handover complete.

## 9. Reassessing When Dependencies Change

### 9.1. Contracts and compatibility

Check API/schema/event versions, required/optional fields, enum expansions, ordering, idempotency, and deprecation schedules. Update consumer-driven contract tests or integration tests. Define handling when providers return invalid responses or alter semantics.

### 9.2. Reliability behavior

Review latency distributions, timeout budgets, retries/backoff/jitter, circuit breakers, rate limits, bulkheads, fallbacks, and unknown outcomes. New dependencies need error classifications and stop conditions; never retry every error by default.

### 9.3. Security and trust

Check authentication, authorization, certificates, secret rotation, network allowlists, data residency, encryption, and audits. A provider switching regions or changing identity models can shift threat boundaries.

### 9.4. Observability and support

Confirm health/status signals, provider error mappings, request correlation, dashboards, alert owners, vendor support contacts, SLAs, and escalations. Maintain runbooks for when providers slow down, rate-limit, go unavailable, or return indeterminate results.

### 9.5. Exit and contingency plans

For critical dependencies, identify whether you can switch providers, disable capabilities, queue requests, or enter degraded mode. Check data export, portability, contract termination, credential revocation, and reconciliation during transitions.

## 10. End-to-End Reassessment Process

### Step 1: Receive trigger and open record

Log the triggering event/change/metric/incident, timestamp, service, and proposer. Determine whether immediate containment is required.

### Step 2: Confirm the change and affected assumptions

Compare before/after states, dependency maps, and ownership. List readiness assumptions that may no longer hold.

### Step 3: Assess impact and blast radius

Identify affected journeys, data, regions, tenants, security boundaries, failure modes, and operational teams.

### Step 4: Select review depth

Choose delta assessment, focused review, or full ORR based on scope, criticality, uncertainty, reversibility, and policy.

### Step 5: Assign owners and reviewers

Service owner coordinates; domain owners assess their areas; independent reviewers inspect evidence in critical domains. Confirm who holds decision authority.

### Step 6: Collect and verify evidence

Check freshness, scope, provenance, and reproducibility. Run new tests where old evidence is no longer representative.

### Step 7: Evaluate gaps and risks

Classify as Pass, Fail/Blocker, Conditional, Improvement, Inconclusive, or Not Applicable. Record mitigations, owners, deadlines, and risk acceptances where permitted.

### Step 8: Decide and update operational documentation

Decide Go, Conditional Go, Defer, or No-go for the change scope. Update the service catalog, architecture maps, SLIs/SLOs, alerts, runbooks, recovery plans, and ownership records.

### Step 9: Monitor post-change

Heighten monitoring during hypercare, check metrics and incident signals, verify mitigations, and close actions against evidence. If conditions shift or stop thresholds breach, reassess or trigger incident/change processes.

## 11. Practical Examples

### 11.1. Example A – traffic doubles ahead of peak season

Order API traffic is forecast to rise from 2,000 to 4,000 requests/second. Prior workloads were tested at 2,500 requests/second; database connection pools and payment provider quotas are nearing limits.

**Trigger:** forecast exceeds validated workload envelope.

**Impact review:** inspect request mix, tenant skew, write ratio, provider rate limits, queue growth, database IOPS, autoscaling, and capacity upon losing a zone.

**Reassessment:** focused review covering capacity, SLIs/SLOs, dependency behavior, alert thresholds, and load-shedding runbooks. Run load/spike/failover-under-load tests.

**Decision:** ramp traffic in phases only once headroom, provider quotas, and queue drain meet thresholds; otherwise cap traffic or defer the campaign. Store load test results and stop thresholds in the readiness record.

### 11.2. Example B – migrating from a single database to a sharded database

A service moves from one database to multiple shards to scale. Query routing, migrations, backups, restores, and data ownership change.

**Trigger:** architecture/data topology change.

**Impact review:** check shard keys, cross-shard queries, hot partitions, transaction semantics, replication, backup consistency, restore order, connection pools, and observability.

**Reassessment:** focused review or full ORR depending on scope. Requires migration rehearsals, rollback/roll-forward compatibility, per-shard restores, and business reconciliation.

**Decision:** do not enable production writes until data recoverability and partial migration handling are proven. Runbooks must state per-shard owners and recovery sequence.

### 11.3. Example C – transferring ownership to a new SRE team

The engineering team previously handled on-call directly; the organization shifts first-line operations to SRE.

**Trigger:** ownership and on-call model change.

**Impact review:** check RACI, paging, access, runbooks, escalations, incident command, vendor contacts, backlogs, and rollback decision rights.

**Reassessment:** focused operational handover review. SRE executes tabletops, accesses dashboards, triages a test alert, and verifies JIT access.

**Decision:** transfer primary on-call only when SRE accepts scope, holds permissions, and completes knowledge transfer. Engineering retains escalation for code-level diagnosis during the transition window.

### 11.4. Example D – payment provider changes API version

A provider announces the current API version sunsets in 90 days and introduces a new payment status enum.

**Trigger:** dependency contract/deprecation change.

**Impact review:** inspect consumer parsing, unknown enum handling, webhook ordering, idempotency, timeouts/retries, reconciliation, sandbox tests, and vendor escalation.

**Reassessment:** focused dependency review; requires contract tests, canaries, and runbooks when the provider returns new statuses or indeterminate responses.

**Decision:** do not cut over full traffic until consumer compatibility and reconciliation are verified. Track the deprecation deadline as a hard time-bound trigger.

### 11.5. Example E – launching a new region

A service adds a second region to cut latency and boost resilience.

**Trigger:** opening a new failure domain and data location.

**Impact review:** capacity, data residency, replication, consistency, DNS, certificates, identity, secrets, on-call timezones, vendor endpoints, and failback.

**Reassessment:** typically requires a broad focused review or full ORR because multiple domains shift together. Rehearse failover/failback and check data integrity.

**Decision:** open traffic by cohort once fencing, recovery, and business journeys pass criteria; document which region serves as source of truth per data type.

## 12. Sample Trigger Register and Reassessment Record

### 12.1. Sample trigger register

```yaml
readiness_trigger:
  id: <trigger-id>
  service: <service-name>
  trigger_type: <architecture-load-ownership-dependency-incident-security-periodic>
  source: <change-record-metric-alert-incident-vendor-notice>
  detected_at: <timestamp-with-timezone>
  detected_by: <role-or-system>
  change_summary: <what-changed>
  affected_scope:
    components: <component-list>
    regions: <region-list>
    tenants_or_journeys: <scope>
  assumptions_to_review:
    - <readiness-assumption>
  initial_impact: <impact-summary>
  immediate_action_required: <yes-no-and-reference>
  coordinator: <service-owner-or-delegate>
  review_due: <date-or-event>
```

### 12.2. Sample reassessment record

```yaml
readiness_reassessment:
  id: <reassessment-id>
  service: <service-name>
  trigger_reference: <trigger-id-or-change-id>
  scope: <delta-focused-full-orr>
  baseline_readiness_reference: <previous-orr-id>
  coordinator: <service-owner>
  reviewers:
    - <operations-platform-security-data-business-owner>
  impact:
    architecture: <affected-not-affected-unknown>
    workload_capacity: <affected-not-affected-unknown>
    ownership_support: <affected-not-affected-unknown>
    dependencies: <affected-not-affected-unknown>
    observability_runbooks: <affected-not-affected-unknown>
    security_data_recovery: <affected-not-affected-unknown>
  evidence:
    - criterion: <criterion-id>
      reference: <evidence-id-or-link>
      freshness: <current-stale-needs-refresh>
      result: <pass-fail-conditional-inconclusive-na>
  findings:
    - id: <finding-id>
      risk: <risk-description>
      owner: <accountable-owner>
      due_date: <date>
      mitigation: <control-or-none>
  decision:
    status: <go-conditional-go-defer-no-go>
    approver: <authorized-role>
    scope_constraints: <limits>
    stop_conditions: <measurable-triggers>
    next_review_trigger: <date-or-event>
```

### 12.3. Sample impact matrix

| Readiness domain | Before change | After change | Evidence to update | Owner |
|---|---|---|---|---|
| Architecture | `<baseline>` | `<new-state>` | Diagrams/data flows/failure analysis | `<owner>` |
| Workload/capacity | `<baseline envelope>` | `<new workload>` | Forecasts/load/capacity tests | `<owner>` |
| Ownership/on-call | `<old team/model>` | `<new team/model>` | RACI/paging/tabletop/access | `<owner>` |
| Dependency | `<old contract>` | `<new contract>` | Contract tests/SLAs/fallbacks | `<owner>` |
| SLI/SLO/alerts | `<current signals>` | `<new signals/thresholds>` | Dashboards/alert tests | `<owner>` |
| Runbook/recovery | `<old procedure>` | `<new procedure>` | Tabletop/restore/failover evidence | `<owner>` |

## 13. Evidence for Operational Readiness Reviews

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Trigger coverage | Trigger register, event sources, and thresholds | Tabletop simulating architecture/load/ownership/dependency changes |
| Impact analysis | Before/after, dependency map, blast radius, and assumptions | Reviewers trace affected domains |
| Review scope | Rationale for choosing delta/focused/full ORR | Check scope matches impact and uncertainty |
| Architecture | Diagrams, data flows, failure modes, and trust boundaries | Technical/platform/security owner review |
| Capacity | Workload envelope, forecasts, quotas, and load evidence | Compare new load against headroom and failure conditions |
| Ownership | Service catalog, RACI, on-call, access, and acceptance | Receiving team runs tabletop and confirms accountability |
| Dependency | Contracts/versions, SLAs, vendor notices, and fallbacks | Contract tests and dependency failure exercises |
| Observability | SLIs/SLOs, dashboards, alert routes, and runbooks | Synthetic alerts/test events reach the right recipients |
| Recovery | Backup/restore, failover/failback, RTO/RPO | Rehearse on the new topology/data |
| Decision | Reassessment records, findings, risk acceptances, and approvals | Reconstruct decision rationale and scope |
| Follow-up | Backlogs, owners, due dates, and next review triggers | Verify action closure and trigger monitoring |

### 13.1. Readiness criteria

The reassessment triggering process can be considered ready when:

- A trigger list exists covering events, thresholds, periodic reviews, and incidents.
- Triggers have sources, owners, scopes, actions, and escalations.
- Changes are cross-checked against service/dependency maps and readiness assumptions.
- Blast radius, uncertainty, and affected domains are recorded.
- Delta/focused/full review depth is chosen with documented rationale.
- Existing evidence is checked for freshness and scope; stale evidence is regenerated.
- Architecture, capacity, ownership, and dependency changes undergo domain owner review.
- Runbooks, alerts, SLIs/SLOs, access, and recovery plans are updated as needed.
- Decisions include approvers, scope, constraints, and stop conditions.
- Action items have accountable owners, deadlines, and acceptance criteria.
- Post-change monitoring and next reassessment triggers are in place.
- Results link to official ORR/change/incident records.

If a change has entered production before affected readiness assumptions were identified, open a reassessment and risk review immediately; never assume the prior ORR stays valid.

## 14. Reassessment Trigger and Completion Checklist

### On trigger receipt

- [ ] Trigger source, timestamp, and detector are recorded.
- [ ] Change and rationale are clearly described.
- [ ] Whether immediate containment/incident action is needed is determined.
- [ ] Service owner/coordinator is assigned.
- [ ] Scope, components, regions, tenants, and journeys are defined.

### During impact analysis

- [ ] Before/after architecture, workload, ownership, or dependencies are compared.
- [ ] Dependency graph and blast radius are checked.
- [ ] Affected and unaffected readiness domains are recorded.
- [ ] Existing evidence is evaluated for freshness/representativeness.
- [ ] Uncertainties and unverified assumptions are recorded.
- [ ] Delta/focused/full review level has rationale.

### During assessment and decision

- [ ] Appropriate domain owners and reviewers participate.
- [ ] New evidence is collected with source/time/scope.
- [ ] Findings are classified with owners/deadlines.
- [ ] Mitigations, risk acceptances, and expiries are defined where needed.
- [ ] Go/Conditional Go/Defer/No-go is approved by proper authority.
- [ ] Stop conditions and next review triggers are documented.

### Post-change

- [ ] Service catalog, architecture maps, and dependency inventories are updated.
- [ ] SLIs/SLOs, dashboards, alerts, and runbooks are updated.
- [ ] Ownership, on-call, access, and escalations are confirmed.
- [ ] Recovery/rollback evidence fits the new topology.
- [ ] Hypercare/monitoring verifies metrics and business journeys.
- [ ] Action items are tracked and closed with evidence.

## 15. Common Mistakes

**Treating ORR as permanent certification.** Architecture, load, and ownership shifts invalidate old evidence. Set triggers and check assumptions across the lifecycle.

**Reassessing only on code releases.** Provider deprecations, team restructurings, traffic growth, or incidents also shift readiness. Connect triggers across operational processes.

**Running full ORR for every minor change.** Causes review fatigue and slows delivery. Choose delta/focused/full based on impact, uncertainty, and policy.

**Picking a light review when impact is unclear.** Missing information does not mean low risk. Broaden the assessment until uncertainty shrinks.

**Inspecting only the directly modified component.** Downstream dependencies, data flows, alerts, and runbooks may break. Use service maps and blast radius analysis.

**Using average traffic as capacity evidence.** Peaks, bursts, tenant skew, and failover loads can breach limits. Test the full workload envelope.

**Only renaming owners in the catalog.** The new team may lack access, knowledge, or decision rights. Require acceptance, paging tests, and tabletops.

**Skipping provider contract reviews.** APIs still respond, yet semantics, enums, or rate limits changed. Use contract tests and track deprecations.

**Failing to refresh evidence.** Old dashboards, restore reports, or access reviews may not reflect new state. Set per-domain freshness rules.

**Not updating runbooks and alerts after changes.** Responders receive signals and follow obsolete steps. Put docs/observability into acceptance criteria.

**Closing reassessment right after deployment.** Queues, replication, or user journeys may surface faults later. Maintain hypercare and post-change validation.

## 16. Maintaining Triggers and Improving the Process

Service owners must maintain the trigger register alongside the service catalog, dependency map, change management, capacity planning, vendor management, and incident/problem management. Each trigger needs an owner, signal source, priority, initial action, and reassessment deadline. For automated triggers, verify data quality and prevent alert fatigue; a noisy metric or missing label should not flood teams with unnecessary reviews.

Periodically audit whether triggers catch real-world changes. Compare deployed changes against reassessment records to spot missed items. After incidents, examine whether triggers could have detected the shift earlier. If a change type routinely invalidates runbooks or capacity, make reassessment a mandatory gate in that workflow.

Track metrics such as time from trigger to triage, percentage of triggers assessed on time, production changes lacking needed reassessment, stale evidence rates, recurring findings, and rollbacks caused by invalid readiness assumptions. Use data to improve trigger coverage, service maps, ownership, and automation—never optimize by mechanically cutting review counts.

Upon completing a reassessment, update the readiness baseline version: review date, scope, architecture, workload envelope, owners, dependencies, SLIs/SLOs, and evidence references. The updated baseline lets future changes see what was verified and what shifted. Keep links to prior ORRs, change records, incidents, and action backlogs so decision history stays traceable.

Service owners coordinate reassessments; architecture/platform owners evaluate topology and failure domains; SRE/operations confirm capacity, observability, and runbooks; data/security owners review data and trust boundaries; team owners confirm on-call and handovers; integration/vendor owners verify contracts and support; and business owners confirm critical journeys and degraded-mode tolerances. Authorized decision-makers decide continue or halt scopes per policy.

Timely reassessment keeps services in a verifiable operational state as environments evolve. When triggers connect to changes, metrics, ownership, and dependencies; impacts are screened by blast radius; evidence refreshes within scope; and decisions carry clear owners and conditions, ORR becomes part of continuous improvement rather than a pre-go-live formality.
