# Re-Evaluating Decisions When Pre-Release Conditions Change

Release decisions are normally made against a snapshot of conditions at a point in time: the software version has been tested, production configuration has been reviewed, dependencies are ready, capacity meets forecasts, alerts and runbooks are verified, access permissions are properly granted, residual risks are accepted, and authorized parties have approved. When any of those conditions shifts before deployment or mid-rollout, the earlier decision may no longer hold.

Decision re-evaluation is the process of determining whether a change invalidates the assumptions, evidence, conditions, or risk acceptances underlying an approval—and then deciding whether to proceed, proceed conditionally, pause, narrow scope, return to verification, or halt the release. Evaluations must rest on actual impact and fresh evidence, with an accountable owner, deadlines, and clear criteria. Initial approval must never be treated as a perpetual license once the conditions supporting that approval have shifted.

Within the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this connects risk governance to production deployment decisions. SERVICE_NAME establishes the learning scope as evaluating pre-production operational readiness; SERVICE_NAME_DESCRIBE emphasizes ownership, SLI/SLOs, system capacity, alerting, runbooks, incident response, and evidence-based Operational Readiness Reviews (ORR). Consequently, every release decision must remain traceable to its prerequisites, reviewed evidence, residual risks, approvers, and re-evaluation triggers.

## Why Release Decisions Can Become Invalid

A Go decision reflects system state and understanding at the time it was issued. Afterward, the system, environment, data, or operating context can change. If a change undermines a major assumption, the basis for the original decision is no longer complete.

Examples:

- The release candidate is replaced by a new build after bug fixes. Old test results do not automatically prove the new build passes.
- The database schema changes after the rollback plan was approved. Ability to revert to the previous version may be affected.
- A vendor announces maintenance or an incident in a region the service depends on. Dependency readiness may no longer hold.
- Peak traffic forecasts surge after a confirmed campaign. Past capacity tests may no longer be representative.
- Alert routes or paging integrations change, preventing responders from receiving rehearsed alerts.
- The primary on-call or service owner changes right before launch without handover or access provisioning.
- A new security finding surfaces in an artifact or dependency. Prior risk acceptances may not cover the new finding.
- Security settings, certificates, keys, or IAM policies change after testing.
- A critical test is discovered to have run in the wrong environment or used non-representative data.
- Recent SLO burn or an incident depletes the error budget and alters release risk.

What matters is not just whether a change looks large or small technically. A tiny edit in a shared component can impact multiple services; a large documentation update with no runtime impact might not require reopening the full decision. Determine whether the change touches approved conditions, its impact severity, and evidence reliability.

### Decisions Tied to Conditions, Not Just Time

Approvals should specify scope and validity conditions, such as:

- Applying to a specific release ID, commit, and artifact digest.
- Applying to a specific environment, account, region, and rollout scope.
- Resting on a specific test run, dataset, workload, and configuration version.
- Remaining valid only while critical dependencies and vendor support routes are ready.
- Requiring alerts, dashboards, runbooks, and on-call coverage to remain in their verified state.
- Carrying an expiration timestamp or re-review trigger.
- Permitting phased traffic expansion only as gates pass.

If a decision records only "approved" without scope, operators struggle to tell whether a subsequent change invalidates approval.

## Distinguishing Changes, New Findings, and Invalidated Assumptions

Not all new information alters the release decision. Distinguish event types to pick the right evaluation depth.

| Type | Description | Example | Initial Handling |
|---|---|---|---|
| Change | A component or condition changed relative to baseline | Build, config, schema, quota, or topology change | Compare baseline, assess impact and affected evidence |
| New finding | Newly discovered pre-existing risk or defect | Security finding, data inconsistency, alert gap | Determine severity, scope, and whether controls pass |
| Assumption invalidation | An assumption used in the decision no longer holds | Traffic forecast, vendor coverage, or ownership changed | Revisit risk analysis and approval conditions |
| Evidence invalidation | Evidence found inaccurate, missing, or untrustworthy | Test ran in wrong environment, report matched wrong build | Re-collect or verify independently |
| External event | External event changing environment or dependencies | Vendor outage, cloud region advisory, regulatory notice | Assess blast radius and contingencies |
| Operational readiness drift | Operational capability changed post-ORR | On-call coverage gap, broken paging route, stale runbook | Assess support capability and handoff conditions |

A single event can span multiple categories. For instance, a vendor changing an API version is both a change and a potential invalidation of contract test evidence. Labeling all relevant categories prevents missing impact.

## Decision Baseline and Release Condition Package

Before re-evaluating, teams must know what the original decision rested on. The baseline is the set of state, conditions, evidence, and assumptions reviewed at approval time.

### Baseline Components

A release decision package should contain:

- Service ID, service owner, and release ID.
- Source commit, build ID, and artifact/image digest.
- Environment, account, region, cluster, and rollout scope.
- Schema, migration, config, and feature flag versions.
- Dependency map and critical dependency statuses.
- SLI/SLOs, error budgets, and capacity assumptions.
- Test plans, test runs, datasets, and workload profiles.
- Security findings, access reviews, and risk assessments.
- Alert rules, dashboards, paging routes, and runbook versions.
- On-call rotas, escalation paths, and vendor support entitlements.
- Backup/restore, failover, rollback, and data reconciliation evidence.
- ORR findings, exceptions, and residual risk acceptances.
- Approval decision, approver, timestamp, conditions, and expiry/review triggers.

The baseline must be detailed enough to pinpoint exactly what was tested. Copying everything into one file is unnecessary; linking to sources of truth works provided references are stable, accessible, and version-pinned.

### Preconditions

A precondition is a condition that must hold true before executing a release step. Examples:

| Category | Pre-Release Condition | Required Evidence |
|---|---|---|
| Release identity | Deployed artifact matches tested build | Build ID, commit, digest, deployment manifest |
| Quality | Critical and regression tests pass | Test runs, reports, defect dispositions |
| Data | Migrations compatible with a recovery plan | Schema version, migration tests, backup/restore evidence |
| Capacity | System handles projected load with headroom | Load tests, capacity forecasts, saturation dashboards |
| Dependency | Critical dependencies healthy with fallbacks | Dependency checks, vendor status/support routes |
| Security | Critical findings fixed or accepted per authority | Scans, reviews, exceptions/risk acceptances |
| Observability | Alerts and dashboards detect critical failures | Alert drills, queries, receiver acknowledgments |
| Operations | Owners, rotas, access, and runbooks in place | Service catalog, on-call schedules, access tests |
| Recovery | Rollback/failover/restore executable | Exercise reports, recovery times, validations |
| Governance | Approvals and change records valid | Change tickets, ORR decisions, approver records |

Preconditions must be phrased verifiably: who checks, how, over what scope, what passes, and by when. "Monitoring ready" is too vague; "checkout error-rate alert fired in test, paged primary within target time, and secondary escalation worked" is verifiable.

### Assumptions and Limitations

Decisions commonly rely on assumptions such as traffic staying within forecast, vendor support coverage, dependency latency staying within a band, migrations preserving backward compatibility, or workarounds being activatable. Record every assumption, source, and confidence level. When assumptions change, re-evaluate related risks.

Never treat an assumption as fact merely because it appeared in past reviews. Without evidence, clearly mark ASSUMED, UNVERIFIED, or the organization's equivalent status.

## Mandatory Re-Evaluation Triggers

Triggers are events requiring teams to check whether prior decisions still hold. Predefine triggers and integrate them with change management, release pipelines, ORR, and incident processes.

### Software and Artifact Changes

- Source commits, builds, or artifact digests change post-test.
- Dependency libraries, base images, runtimes, or toolchains change.
- Feature flags, configs, environment variables, or startup parameters change.
- API contracts, event schemas, database schemas, or migration plans change.
- Releases are cherry-picked, rebuilt, or repackaged in ways that could alter binaries.
- Hotfixes are added after initial approval.

Source edits may differ in impact from comment or doc edits. Yet if the final artifact differs from the tested artifact, verify build provenance and retest scope. Never assume binaries match solely from sharing a version tag; compare digests.

### Infrastructure and Dependency Changes

- Compute classes, node counts, autoscaling, storage, networking, or topology change.
- Regions/zones, routing, DNS, load balancers, firewalls, or service meshes change.
- Database engines/versions, parameters, replicas, backup policies, or storage tiers change.
- Brokers, queues, partitions, retention, or consumer concurrency change.
- Identity providers, KMS, secrets, certificates, IAM policies, or access boundaries change.
- External APIs, vendor versions, support entitlements, quotas, or maintenance windows change.
- New dependencies are added or existing ones lose fallbacks.

An infrastructure change can affect performance, resilience, security, and recovery simultaneously. Consult dependency graphs and shared failure domains to identify blast radius.

### Data and Workload Changes

- Test datasets or data profiles change.
- Production data grows rapidly or develops new skew.
- Traffic forecasts, peaks, bursts, or growth change.
- Workload mixes, retry behavior, background jobs, or batch schedules change.
- Migrations, backfills, replays, or retention operations are added.
- RPO, recovery points, or consistency assumptions change.

If traffic forecasts rise, revisit capacity, autoscaling, quotas, downstream rate limits, and alert thresholds. If data grows larger, revisit query performance, storage, backups, restores, and migration durations.

### Operational Readiness and People Changes

- Service owners, technical owners, primary/secondary on-call, or incident commander coverage changes.
- Rotas are understaffed, responders lack completed onboarding, or production access lapsed.
- Paging integrations, escalation policies, or contact routes change.
- Runbooks, architectures, dependency maps, or rollback instructions change.
- Alerts are muted, receivers change, or dashboards stop reflecting SLIs.
- Backup/restore, failover, or rollback exercises fail.
- Vendor support plans expire or emergency contacts become invalid.

Operational readiness is a point-in-time operational state. If accountable people, permissions, or tooling change, confirm successors can take over prior to release.

### New Events and External Risks

- Severe incidents or near misses occur in the service/dependencies.
- Security advisories, vulnerabilities, or credential compromises are disclosed.
- Vendors/cloud providers announce outages, degradations, or maintenance.
- Policies, contracts, compliance mandates, or risk appetite change.
- A shared service is currently in an incident or degraded state.
- Business priorities or deadlines shift rollout scope beyond initial plans.

### Evidence Triggers

- Test results are invalidated, flaky, or found to have run in the wrong environment.
- Dashboards/queries used wrong filters or metric definitions changed.
- Evidence links become inaccessible, hashes mismatch, or artifacts were altered.
- Approvals expire or approvers withdraw sign-off.
- Findings were closed without meeting criteria.
- Controls marked pass are shown unmet by new evidence.

Evidence invalidation demands strict handling. Never continue relying on a report known to be wrong merely because it backed an earlier approval.

## Assessing Change Impact

Upon receiving a trigger, neither automatically cancel the entire release nor assume the change is trivial. Systematically assess which conditions, evidence, and risk levels are impacted.

### Impact Assessment Workflow

1. **Record trigger:** describe the change/event, source, timestamp, and discoverer.
2. **Retrieve baseline:** pull the release decision package and approved conditions.
3. **Compare states:** identify before/after via diffs, versions, telemetry, or owner confirmation.
4. **Trace dependencies:** identify impacted components, capabilities, controls, and failure domains.
5. **Assess affected conditions:** pass, invalidated, unknown, or not applicable.
6. **Assess business impact:** user journeys, data, SLI/SLOs, RTO/RPO, customer, and support impact.
7. **Assess risk:** likelihood, impact, exposure, detectability, reversibility, and residual risk.
8. **Identify needed evidence:** tests, reviews, drills, vendor confirmations, or production observations.
9. **Propose disposition:** proceed, conditional go, hold, rework, reduce scope, or cancel.
10. **Assign owners and deadlines:** every gap/action needs an accountable person and completion criteria.
11. **Obtain authorized decision:** approvers review evidence, risk, and options.
12. **Update release plan:** record new conditions, rollout gates, monitoring, and rollback triggers.

### Change and Affected Evidence Matrix

| Change | Conditions to Revisit | Evidence Typically Re-Collected |
|---|---|---|
| New build/digest | Quality, security, compatibility | Build provenance, affected tests, scans |
| Config/IAM change | Access, security, runtime behavior | Config diffs, policy tests, access reviews |
| Schema migration | Data compatibility, rollback, consistency | Migration tests, restore/rollback exercises |
| Capacity/topology change | Performance, resilience, cost | Load/failover tests, capacity models |
| Vendor/API change | Dependency readiness, support, contracts | Contract tests, sandbox validation, vendor notices |
| Higher traffic forecast | Capacity, quotas, alert thresholds | Updated load profiles, quota confirmations |
| Alert route change | Detection, escalation, on-call | Paging exercises, acknowledgment evidence |
| On-call owner change | Ownership, access, handover | Rotas, access tests, handover confirmations |
| New security finding | Security risk, exploitability, exposure | Triage, mitigations, retests, risk approvals |
| Invalid test evidence | Confidence in release criteria | Re-runs with right build/environment/data |

This table guides scoping rather than mandating every row for every change. One change may span multiple rows; some evidence may stay valid if proven independent of the changed elements.

### Analyzing Blast Radius

Blast radius is the scope of services, components, tenants, regions, data flows, and users potentially impacted. Identify both direct impacts and transitive impacts via shared dependencies.

Questions to answer:

- Which component changed and who owns it?
- Which services/capabilities depend on it?
- Does the change touch shared infrastructure or control planes?
- Do certain tenants, regions, or cohorts behave differently?
- Which data flows, replications, or event contracts are affected?
- Which external vendors or teams require coordination?
- Can failures amplify via retries, queues, caches, or autoscaling?
- Can rollout be bounded by region, tenant, or percentage?

If blast radius is unclear, treat it as uncertainty requiring resolution. Never score impact low merely because telemetry has not yet shown impact.

## Re-Evaluating Risk and Acceptance Conditions

Risk assessments must reflect the new change and current decision-time context. Organizational qualitative matrices or scoring may be used, provided evaluation remains consistent without creating false precision.

### Risk Evaluation Dimensions

- **Likelihood:** probability of events or failures within rollout scope.
- **Impact:** effects on availability, latency, data integrity, security, customers, and business.
- **Exposure:** volume of traffic, tenants, regions, or time exposed to risk.
- **Detectability:** ability of alerts/monitoring to detect before impact spreads.
- **Recoverability:** ability to roll back, fail over, restore, or enter degraded mode.
- **Reversibility:** whether changes revert safely or leave irreversible side effects.
- **Dependency uncertainty:** unknowns around external vendors, platforms, or uncontrolled components.
- **Evidence confidence:** quality, freshness, scope, and integrity of evidence.
- **Operational capacity:** ability of on-call teams to receive pages, investigate, and recover.

Never just multiply likelihood by impact and ignore other dimensions. A low-probability failure that is unrecoverable or causes data loss may demand strict gates. A high-impact risk bounded by canary, strong detection, and verified rollback may qualify for conditional disposition if policy permits.

### Residual Risk and Risk Owner

Residual risk is what remains after mitigations. Each residual risk requires:

- Description and scope.
- Impact and likelihood per chosen methodology.
- Existing mitigations and effectiveness evidence.
- Unresolved items.
- Risk owner accountable for monitoring.
- Authorized acceptor.
- Duration, review triggers, and acceptance revocation conditions.
- Contingencies if the risk materializes.

Risk acceptance does not shift operational accountability onto approvers and does not replace mandatory controls. Exceptions require narrow scope, explicit expiry, and risk-reducing actions. Never use vague risk acceptance to ignore an ununderstood finding.

### Do Not Use Scores as Automatic Decisions

Scoring aids prioritization without automatically dictating Go/No-Go. Findings involving data loss, unauthorized access, or inability to roll back may demand halting even if total scores are low. Decision makers must examine actual risk nature, evidence, and scoring limits.

## Choosing Disposition After Reassessment

After impact/risk assessment, teams must record a clear outcome. Status names vary by organizational workflow; the options below provide a reference model.

| Disposition | When Used | Next Conditions |
|---|---|---|
| GO | Preconditions still pass; changes do not affect critical conditions or are verified | Execute rollout per plan and guardrails |
| CONDITIONAL GO | Remaining risk is bounded and accepted by proper authority | State conditions, scope, expiry, owner, monitoring, and stop triggers |
| HOLD / DEFER | Insufficient evidence or unmet conditions | Await added evidence, fixes, or vendor confirmation |
| REWORK / REVALIDATE | Changes invalidated part of tests/controls | Fix, re-run affected tests/reviews, and reassess |
| REDUCE SCOPE | Only part of capabilities/regions/tenants qualify | Limit rollout, features, or traffic to approved scope |
| NO-GO / CANCEL | Unacceptable risk, failed mandatory preconditions, or no safe option | Halt release, address gaps, and issue new decision |
| ROLLBACK / ABORT ROLLOUT | Rollout started and guardrails or safety conditions breached | Execute rollback/mitigation per runbook and verify recovery |

### GO

GO holds only within defined scope. If changes are proven non-impacting to verified controls, record rationale and evidence. Re-running an entire suite is unnecessary for a non-runtime doc change, yet non-impact must be justified.

### CONDITIONAL GO

Conditional Go must be concrete. Conditions must never be vague statements like "monitor more closely." Record:

- Permitted deployment scope.
- Maximum initial traffic/tenants/regions.
- Guardrails and alerts to watch.
- Accountable observer.
- Deadlines or checkpoints.
- Stop/rollback conditions.
- Open actions, owners, and deadlines.
- Acceptor of residual risk.
- Conditions invalidating conditional approval.

Never use Conditional Go to evade mandatory policy preconditions or accept out-of-authority risks.

### HOLD / REWORK

Hold fits missing information or pending verification. Rework fits technical changes needing fixes and retesting. Specify exactly what must finish to advance status; avoid ownerless or undated holds.

### NO-GO

No-Go must record rationale, evidence, and conditions to reopen evaluation. Examples: artifact mismatches tested build; migration lacks recovery plan; critical security finding unaddressed; on-call lacks production access; core dependency unavailable without fallback. Halt decisions must reach release owners and relevant teams per internal workflow.

### Rollback After Rollout Starts

If triggers fire after traffic opens, decisions go beyond pre-release Go/No-Go. ICs and release owners must weigh guardrails, impact, rollback safety, data compatibility, and recovery paths. Rollback may be unsafe if migrations altered data or side effects already occurred; in those cases, forward fix or degraded mode per runbook is needed. Decisions require authorized parties and evidence.

## Authority and Accountability for Change Decisions

Reassessment needs clear ownership. Neither let the change discoverer decide everything unilaterally nor build approval bottlenecks delaying urgent risk handling.

| Role | Responsibility |
|---|---|
| Release owner | Maintains release scope, baseline, and coordinates reassessment |
| Service owner | Accountable for overall readiness and accepts risk within authority |
| Technical lead | Analyzes technical impact, dependencies, compatibility, and mitigations |
| SRE/Operations | Evaluates SLI/SLOs, capacity, alerts, runbooks, on-call, and recovery |
| Security/Privacy | Evaluates security/privacy findings, access, and data handling |
| Data owner | Evaluates schemas, consistency, RPO, migrations, and data loss risks |
| Product/business owner | Evaluates business impact, priority, and degraded capabilities |
| Vendor/account owner | Verifies entitlements, vendor incidents, support paths, and external commitments |
| Change/release approver | Approves disposition per policy and scope |
| Incident Commander | Coordinates if incidents or active rollout impacts are underway |
| Risk owner | Tracks residual risks and acceptance conditions |

One individual may hold multiple roles on small releases, yet decision rights and accountability must be explicit. If an original approver leaves the role or is unavailable, use alternates per the approval matrix; never assume the predecessor's approval carries forward blindly.

### Authority to Halt Release

Workflows must establish who can trigger hold or stop upon detecting critical dangers. On-call responders, security responders, or release operators may be empowered to halt rollout per approved guardrails and notify authorities afterward. Never require waiting for a meeting when signs of data loss, security breaches, or threshold-breaching impact appear.

### Handling Disagreements

If technical leads assess high risk while business pushes to keep deadlines, document options, evidence, trade-offs, and the authorized decision maker. Never scrub disagreements from decision records. If policy defines vetoes or mandatory controls, enforce policy and record escalation routes.

## Evidence to Collect During Reassessment

Fresh evidence should focus on affected areas. Re-collecting everything is unnecessary if controls are proven unaffected, provided that conclusion has basis.

### Evidence Categories

- Change records and before/after diffs.
- Release/build provenance and artifact digests.
- Config/schema/feature flag snapshots.
- Re-run test results for impacted scope.
- Dependency health, vendor advisories, or support cases.
- Updated capacity forecasts, load tests, or quota confirmations.
- SLI/SLO/error budgets and dashboard snapshots.
- Alert/paging tests and on-call coverage.
- Runbook/rollback/recovery exercises.
- Security scans, threat reviews, access audits, or exceptions.
- Data integrity, migration, backup/restore, and reconciliation results.
- Updated risk registers, owners, mitigations, and approvals.
- ORR findings, decision logs, and communication records.

### Evidence Quality Criteria

Every evidence item needs:
- Stable ID or reference.
- Source system and collection method.
- Captured time, event time, and timezone where relevant.
- Service, component, environment, region, and release scope.
- Versions of builds, configs, schemas, test suites, or policies.
- Creator/generating system, collector, and reviewer.
- Hash/signature or audit reference where needed.
- Classification, access, and retention.
- Limitations, deviations, and freshness status.

If evidence lacks scope or went stale, note it clearly and re-collect. Never use old dashboard screenshots to assert current state after configs change.

## Retest Scope by Change Type

Retesting must align with impact assessment. The goal is verifying impacted conditions and key interactions, not mechanically re-running every test.

| Change | Minimum Retest/Review to Consider |
|---|---|
| New build without contract changes | Build provenance, regression/affected tests, policy security scans |
| Dependency library/runtime | Compatibility, functional, performance/security per component |
| Timeout/retry/pool config | Integration, resilience, load, and alert behavior |
| Database schema/migration | Migration, backward/forward compatibility, rollback/restore, data integrity |
| Network/DNS/TLS | Connectivity, certificates, failover, latency, and monitoring |
| IAM/secrets/KMS | Authentication, authorization, rotation, audits, and break-glass |
| Autoscaling/nodes/storage | Capacity, scaling behavior, saturation, failover, and cost guardrails |
| Vendor API/version/quota | Contracts, sandboxes, error handling, quotas, support paths |
| Alert/paging changes | Trigger tests, routing, acknowledgment, and escalation |
| On-call/runbook changes | Access tests, tabletops, handovers, and recovery exercises |
| Traffic forecast/workload mix | Load/capacity tests, quotas, downstream limits, and alert thresholds |
| Security finding | Triage, mitigations, retests, and residual risk approvals |

Retest reports must explain why the chosen scope was selected and why other tests were omitted. If dependency graphs or data flows show transitive impacts, expand testing accordingly.

## Managing Approval Duration and Expiration

Approvals can be bounded by time, release scope, or conditions. Durations should reflect volatility and risk rather than applying one uniform number to every service.

### Expiry and Review Triggers

Approvals can lose validity when:
- Expiration timestamps recorded in decisions arrive.
- Releases/builds/configs/schemas drift beyond approved scope.
- Preconditions are breached.
- Foundational evidence becomes invalidated or stale.
- Risk owners withdraw acceptance.
- Vendors/support/dependencies change significantly.
- New incidents or security advisories alter risk.
- Rollout scope exceeds approved limits.

### Conditional Approvals

Conditional approvals should include:
- Decision ID and version.
- Exact release/artifact/environment scope.
- Conditions to proceed.
- Conditions to stop or revoke.
- Residual risk, owner, and approver.
- Expiry/review timestamps.
- Monitoring/guardrails and escalation routes.
- Evidence required to close each condition.

Never extend approvals simply by editing expiry dates without revisiting risk and evidence. If conditions remain incomplete, issue an authorized extension decision or return to Hold.

## Controlling Phased Rollouts

When uncertainty exists yet policy permits controlled rollout, canary, ring, or progressive delivery can bound exposure. This never substitutes for mandatory preconditions; apply only with guardrails, monitoring, rollback/abort readiness, and active observers.

### Rollout Gates

Each phase must define:
- Scope/percentage/tenant/region.
- Minimum observation duration or transaction count.
- SLI/SLOs and business KPIs.
- Error rates, latency, saturation, queue age, and dependency health.
- Alert thresholds and page recipients.
- Criteria to expand, hold, or halt.
- Rollback/forward recovery paths.
- Authority to advance phases.

### Guardrail Examples

- Checkout success stays above approved thresholds.
- p95/p99 latency stays within SLO guardrails.
- Error budget burn stays within release policy bounds.
- Database connections, CPU, memory, and storage keep headroom.
- Queue age and consumer lag do not grow uncontrollably.
- Zero duplicate payments/orders or data integrity mismatches.
- Alerts detect and page the right responders.
- No new security findings exceed acceptance thresholds.

Thresholds must come from approved SLO/capacity plans. Never copy illustrative numbers as defaults.

### Immediate Stop Conditions

Halt rollout or declare an incident when:
- Signs of data loss or corruption appear.
- Security controls are bypassed or credentials exposed.
- Critical user journeys degrade beyond guardrails.
- Error rates/latency breach thresholds over defined windows.
- Dependency outages trigger cascading failures.
- Alerts/paging fail, blinding teams to impact.
- Rollback is unsafe or state cannot be verified.
- Actual traffic exceeds approved scope.

After halting, record actual state, served traffic, pending transactions, side effects, actions, and decisions. Never assume rollback completed merely because deployment tools report success.

## Practical Example: Traffic Forecast Shifts Before Launch Day

An order-processing service passed ORR and received approval to roll out 10% traffic, scaling gradually to 100%. Capacity testing had used last month's peak forecast. Two days before release, marketing confirms a larger-than-expected campaign, pushing peak forecasts significantly higher. The database vendor also notifies that current quotas cannot increase before campaign day.

### Trigger Identification

The release owner logs the updated forecast and vendor notice as two triggers. The baseline includes the prior peak profile, old quotas, load test report, SLO targets, and rollout plan. The team establishes that capacity and dependency quota conditions have shifted.

### Impact Analysis

SRE compares the new forecast against throughput/latency and saturation in load tests. DBAs check connection limits, storage IOPS, and quotas. The application team evaluates retries, pool sizes, and queue behavior. The product owner identifies capabilities that can be throttled early. The vendor owner opens a case confirming quota increase feasibility and effective dates.

The team sees past load tests do not prove the new peak; vendor quotas constrain the critical path. Alert thresholds also need review since higher background load could generate noise or mask saturation.

### Disposition

The release approver shifts the decision from GO to HOLD for 100% rollout. The team evaluates REDUCE SCOPE: opening only a small cohort outside campaign hours, maintaining traffic caps, and disabling auxiliary functions if business owners approve. Criteria to re-evaluate include load tests matching the new workload, quota confirmation, alert validation, and capacity headroom.

### New Evidence and Decision

The new test run links to the updated workload profile, environment manifest, and release digest. Vendor case references, quota confirmations, and capacity models join the package. ORR reviews impacted findings and the approver logs a new decision with scope, expiry, monitoring, and stop conditions.

This illustrates that the prior decision was not wrong when made; underlying conditions shifted, requiring reassessment. Keeping the initial approval unchanged would create an unfounded illusion of safety.

## Practical Example: Artifact Changes After Approval

A release was tested and approved with image digest A. Afterward, the team rebuilds to update a logging library while keeping the same release tag. The new build produces digest B and enters the release pipeline.

The release owner catches the digest mismatch against baseline. The team cannot reuse digest A's report to prove digest B passed tests. The technical lead assesses dependencies and change scope, inspecting SBOMs, scans, and affected regression tests. If the pipeline verifies source and the diff touches only the logging library, impact-based retesting may apply; however, decisions must rest on digest B's evidence. If artifact identity or dependency provenance cannot be verified, transition to HOLD until the build is verified.

Decision records must link both digest A (previously approved) and digest B (new candidate), stating why the prior approval no longer applies and which tests re-ran. Never edit the old report to swap digests.

## Practical Example: On-Call and Paging Route Change

One day before release, operations switches paging providers and updates escalation policies. Earlier ORR tested alert routes to primary and secondary via the old provider. The new change could break page delivery.

The release owner reopens the operational readiness criterion. Operations runs test alerts in the appropriate environment, verifying routing, acknowledgments, escalation timeouts, quiet hours, and fallback contacts. Responders verify dashboard/runbook access. If tests fail to page or lack fallbacks, release goes on Hold until routes are restored or policy-approved compensating measures exist. Never treat the continued existence of alert rules as proof that paging works.

## Example Change Impact and Reassessment Record

A unified record can capture triggers and assessment outcomes. This schema is illustrative; organizations can map it into change/release/ORR platforms.

    reassessment:
      id: RAR-2026-0017
      service: orders-api
      release_id: REL-2026.12.4
      original_decision_id: DEC-ORR-2026-008
      opened_at: 2026-12-01T08:30:00Z
      opened_by: release-owner
      trigger:
        type: traffic-forecast-change
        source_reference: business-forecast-reference
        observed_at: 2026-12-01T08:15:00Z
        summary: peak demand forecast increased
      baseline:
        artifact_digest: sha256:approved-digest-reference
        workload_profile: peak-profile-v2
        environment_manifest: env-manifest-v5
        capacity_evidence: load-test-run-184
        dependency_quota: vendor-quota-reference
      impact:
        affected_conditions:
          - capacity-headroom
          - database-quota
          - alert-thresholds
        unaffected_conditions:
          - source-ownership
          - access-review
        blast_radius: checkout-and-order-processing
        uncertainty: vendor-quota-confirmation-pending
      risk:
        likelihood: reassessed
        impact: high
        residual_risk: pending
        risk_owner: service-owner
      required_evidence:
        - updated-load-test
        - vendor-quota-confirmation
        - alert-threshold-validation
      disposition:
        status: HOLD
        scope: no-production-rollout
        conditions: []
        expiry: null
        approver: release-approver
      actions:
        - id: ACT-001
          owner: performance-test-owner
          due_at: 2026-12-02T12:00:00Z
          status: open
          completion_criteria: updated workload test meets approved capacity criteria

Example values are illustrative. Never enter fake release IDs, digests, timestamps, risk ratings, or approvers into real systems. Statuses and fields must follow organizational schemas/policies; if a value is unknown, mark unknown or pending rather than guessing.

## Example Post-Reassessment Decision Record

Decision records must preserve conclusions and rationale so responders understand current state without reconstructing entire meetings.

    decision:
      id: DEC-2026-019
      reassessment_id: RAR-2026-0017
      service: orders-api
      release: REL-2026.12.4
      decided_at: 2026-12-02T14:00:00Z
      disposition: CONDITIONAL_GO
      scope:
        regions:
          - region-a
        traffic_limit: approved-cohort
        features:
          - core-order-read
          - limited-checkout
      rationale:
        - updated-load-test evidence reviewed
        - vendor quota confirmed for approved scope
        - alert and paging exercise passed
      residual_risks:
        - full campaign peak not yet exercised
      conditions:
        - owner: release-owner
          action: maintain traffic cap
          due_at: 2026-12-03T00:00:00Z
        - owner: sre-oncall
          action: monitor database saturation and checkout SLO
          review_at: 2026-12-02T18:00:00Z
      stop_conditions:
        - checkout success below approved guardrail
        - database saturation above approved limit
        - paging route unavailable
      approved_by:
        - service-owner
        - release-approver
      evidence:
        - updated-load-test-run
        - vendor-case-confirmation
        - paging-exercise-record
      expires_at: 2026-12-03T00:00:00Z

Conditional Go in the example permits only bounded scope. When expiry hits without a fresh decision, traffic must not automatically expand. Conditions must be tracked and closed with evidence.

## Communicating and Handing Over When Decisions Change

When disposition shifts, all relevant teams must see one single, traceable status. Avoid release calendars, chat, tickets, and pipelines displaying conflicting decisions.

Information to communicate:
- Release ID, service, and affected scope.
- Old decision ID and new decision ID.
- Trigger, discovery time, and source.
- Current disposition and rationale.
- Conditions to proceed or halt.
- Owners/actions/deadlines and checkpoints.
- Actual rollout state, opened traffic, and rollback state if any.
- Evidence links and risk owner.
- Authorized approvers.

Pipelines or deployment tools should ingest hold/no-go states where integrable, provided the source of truth and integration-failure handling are defined. Never let a green pipeline status override a newer governance decision.

### Cross-Shift Handover

If reassessment spans across shifts, handovers must state:
- Current trigger and impact assessment.
- Which parts of the prior decision remain valid.
- New disposition and permitted scope.
- Open actions, owners, and deadlines.
- Pending or needed evidence.
- Vendor cases, dependency status, and next update.
- Guardrails, stop conditions, and rollback paths.
- Who holds authority for the next decision.

Recipients must confirm comprehension and accept accountability. Never just drop a chat message or rely on a release calendar entry.

## Closing Reassessment and Updating Records

Reassessment concludes once a clear disposition exists, conditions are logged, and release statuses synchronize. Closing a reassessment does not necessarily mean the release deployed; Hold or No-Go decisions can also close once actions move to backlogs/change records and reopen conditions are explicit.

Before closing:
- Verify trigger and scope are recorded.
- Identify which conditions remain valid vs. invalidated.
- Link new and prior evidence.
- Record retest scope and results.
- Record residual risk, owner, and acceptance.
- Record decision, approver, timestamp, scope, and expiry.
- Update release/change/ORR records.
- Synchronize pipelines/calendars/communications sources.
- Transfer unfinished actions with owners and deadlines.
- Record conditions to reopen reassessment if fresh triggers appear.

Never delete the original decision. Preserve the decision chain so reviewers see how context evolved.

## Integrating into Operational Readiness Review

ORR must confirm the organization can detect and re-evaluate decisions when preconditions change. Reviewers should check:

1. Do release decisions carry baselines, scopes, artifact identities, and evidence references?
2. Are preconditions verifiable with owners and pass criteria?
3. Are assumptions, constraints, and residual risks clearly stated?
4. Do reassessment triggers cover builds, configs, schemas, infrastructure, dependencies, data, traffic, security, and operational readiness?
5. Does change management or the release pipeline detect post-approval changes?
6. Do impact assessment and blast-radius analysis processes exist?
7. Is there a method to determine which evidence stays valid vs. requires re-collection?
8. Does retest scope rest on dependencies and risk?
9. Are GO, CONDITIONAL GO, HOLD, REWORK, REDUCE SCOPE, NO-GO, and ROLLBACK defined?
10. Do conditional approvals carry scope, expiry, owners, monitoring, and stop conditions?
11. Are decision authority, veto/stop authority, and escalation paths clear?
12. Do risk acceptances carry residual risk owners and durations?
13. Do rollout gates enforce SLI/SLO, capacity, data integrity, alert, and recovery guardrails?
14. Do new decision records link to baselines and evidence packages?
15. Do handovers and communications synchronize status across release, operations, and stakeholders?
16. Have both a pre-release change scenario and a mid-rollout change scenario been rehearsed?

Evidence may include release decision packages, precondition checklists, change records, before/after diffs, impact assessments, retest reports, updated capacity/vendor evidence, decision logs, conditional approvals, stop/rollback exercises, handover records, and ORR minutes. Evidence must identify release, environment, timestamp, and authorized individuals.

Without baselines, teams cannot spot what changed. Without triggers, changes go unnoticed. Without accountable individuals, reassessments stall in discussion without reaching decisions. Address these gaps before considering release governance ready.

## Re-Evaluation Checklist for Release Decisions

- [ ] Release decision has ID, approver, timestamp, scope, and validity conditions.
- [ ] Baseline pins exact service, release, commit, build, and artifact digest.
- [ ] Preconditions have owners, pass criteria, and evidence references.
- [ ] Assumptions, constraints, and residual risks are documented.
- [ ] Triggers cover software, configuration, infrastructure, dependencies, data, traffic, security, and operations.
- [ ] A source of truth exists to catch post-approval changes.
- [ ] Triggers are logged with source, timestamp, and discoverer.
- [ ] Impact assessment compares before/after against baseline.
- [ ] Blast radius covers direct dependencies, transitive dependencies, and shared failure domains.
- [ ] Impacts on business capabilities, SLI/SLOs, RTO/RPO, and capacity are examined.
- [ ] Invalid/stale/scope-mismatched evidence is spotted and re-collected.
- [ ] Retest scope has rationale and covers relevant interactions.
- [ ] Risk assessment examines likelihood, impact, exposure, detectability, reversibility, and recoverability.
- [ ] Residual risk has owner, approver, expiry, and review triggers.
- [ ] Disposition has clear status, rationale, and scope.
- [ ] Conditional Go has guardrails, stop conditions, owner, deadline, and expiry.
- [ ] No-Go/Hold has reopen conditions and action owners.
- [ ] Rollback/abort paths are verified within current scope.
- [ ] Decision authority and stop-rollout rights are established.
- [ ] New decisions link prior decisions, new evidence, and invalidated evidence.
- [ ] Release pipelines, calendars, operations, and stakeholder communications are synchronized.
- [ ] Cross-shift handovers confirm ownership and checkpoints.
- [ ] Pre-release triggers and mid-rollout triggers have been rehearsed.
- [ ] Drill findings have owners, deadlines, retests, and closure evidence.

Inapplicable items require rationale. Passing items require traceable records, tests, or evidence. Never mark passing merely because an ORR meeting took place; prove changes are detected, impacts analyzed, authorized parties issue dispositions, and connected systems reflect those decisions.

## Common Mistakes

- **Treating approval as permanent:** underlying conditions changed yet deployment proceeds. Bind approvals to scope, versions, expiries, and triggers.
- **Not saving baselines:** nobody knows which build, config, or tests were approved. Create release decision packages.
- **Limiting triggers to code changes:** misses quotas, vendors, on-call, alerts, traffic, and security. Use broad readiness trigger matrices.
- **Judging changes by diff size:** small edits can hit shared dependencies. Analyze dependencies and blast radius.
- **Canceling entire releases on any change:** causes needless rework. Identify actually affected evidence/controls.
- **Keeping old test reports for new builds:** breaks the link between artifacts and results. Compare digests and run targeted retests.
- **Checking only likelihood and impact:** overlooks recoverability, detectability, and reversibility. Evaluate across dimensions.
- **Using Conditional Go without concrete conditions:** nobody knows when to halt. Record scope, guardrails, expiry, and owners.
- **Accepting risk without authority:** unauthorized people accept organizational risks. Follow approval matrices.
- **No stop-rollout authority:** teams spot risk yet press on due to slow approvals. Define stop authority.
- **Failing to update pipelines and release calendars:** tools still show Go after decisions moved to Hold. Synchronize sources of truth.
- **Confusing vendor response targets with resolution commitments:** misjudges recoverability. Read actual entitlements and contracts.
- **Overlooking on-call changes:** alerts may miss responders after rota/provider swaps. Test paging and handovers.
- **Ignoring data compatibility on rollback:** binaries revert while schemas/data mismatch. Assess forward/backward compatibility.
- **Omitting dissent and assumptions:** rationale gets lost. Archive evidence, trade-offs, and approvers.
- **Closing reassessments while dropping actions:** gaps linger unowned. Transfer actions and define reopen criteria.
- **Deleting or overwriting past decisions:** erases history. Retain decision chains and version links.
- **Treating ORR meetings as evidence:** lacks records, tests, or owners to verify. Archive artifacts and decision logs.

Re-evaluating decisions when pre-release conditions change keeps Go/No-Go tied to the service's real state. When baselines and preconditions are clear, triggers are caught, impacts and risks are analyzed across dependencies, evidence is gathered in-scope, and dispositions carry accountable owners and validity terms, teams can adjust releases safely while preserving decision history. This capability is essential for ORR to support production deployment and handoff on traceable, verifiable evidence.
