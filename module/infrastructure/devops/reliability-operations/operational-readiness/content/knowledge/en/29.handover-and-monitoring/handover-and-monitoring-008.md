# Setting Exit Criteria for Enhanced Support (Hypercare)

After a service goes live, the delivery team and operations team typically maintain an enhanced support phase (hypercare) to monitor closely, resolve emerging issues quickly, and help the receiving team ramp up on the release. This phase should not end merely because one or two calendar weeks have elapsed. The service may still suffer recurring errors, alerts may remain untuned, the on-call team may not yet handle a critical scenario independently, or post-go-live actions may lack owners. Conversely, dragging hypercare out indefinitely blurs accountability, keeps the delivery team trapped in continuous support, and delays transitioning to normal operations.

Within **DevOps Reliability Operations – Operational Readiness**, concluding hypercare must rest on measurable criteria confirmed by authorized decision-makers. The team must prove the service operates stably across an appropriate observation window, monitoring and escalation function properly, open issues have owners and accepted risk levels, the receiving team can handle routine tasks, and deep support shifts to the agreed L2/L3 model. The exit decision needs evidence, an effective timestamp, approvers, and triggers to reopen enhanced support if conditions deteriorate.

## Hypercare Exit Is an Operational Decision

Hypercare is the post-go-live period during which coordination intensity, specialist mobilization, and monitoring frequency typically exceed Business as Usual (BAU). Its goal is early detection and remediation of issues arising from the release, migration, traffic shifts, or operational handover.

Exiting hypercare does **not** mean:

- The service will never experience another incident.
- Every minor defect or backlog item has been resolved.
- The development team has zero ongoing support duty.
- The service owner is absolved of accountability once operations assumes monitoring.
- All risks have vanished.

Exit means enhanced support is no longer required per approved criteria; the service can run under the standard support model; remaining obligations have clearly transferred; and the receiving team holds the capability, permissions, and information to keep operating.

### Distinguishing Related Milestones

| Milestone | Question answered | What must be confirmed |
|---|---|---|
| Deployment complete | Has the release been deployed? | Targets, artifacts, and rollout status |
| Business go-live | Are users allowed to use it? | Business acceptance and traffic opening scope |
| Monitoring handover | Who is accountable for receiving alerts and triaging? | Roster, alert routes, runbooks, and effective time |
| Hypercare exit | Can enhanced support end? | Stability, operational capability, residual risk, and exit approval |
| BAU support | Which routine support model takes effect? | L1/L2/L3, on-call, escalation, and service ownership |

These milestones may occur on the same day yet do not substitute for one another. A service can have monitoring handed over to operations while still remaining in hypercare. Hypercare can conclude while low-severity defects remain in the backlog, provided they have owners, priorities, deadlines, and appropriate risk dispositions.

## Setting Exit Criteria Before Hypercare Begins

Do not wait until the scheduled end date to debate criteria. Before go-live or before hypercare kicks off, the service owner, release owner, and operations lead must agree on:

- Scope of services, components, environments, regions, and cohorts evaluated.
- Hypercare start time and planned review time.
- Required metrics and business outcomes.
- Minimum observation window and conditions that reset the window.
- Allowable severity/count of open incidents/defects at exit.
- Requirements for alerts, runbooks, access, and on-call competency.
- Status of risks, exceptions, and action items.
- Evidence providers, verifiers, and decision authority.
- Conditions for conditional exit, extension, partial exit, or re-entry.
- Triggers that invalidate the exit decision.

Criteria must reflect the service's criticality, SLOs/SLAs, scope of change, data, dependencies, and recoverability. Never copy-paste an identical checklist for every service. A payment-processing or data-critical service may require deeper transaction correctness and reconciliation evidence than a low-criticality internal tool.

### Exit Criteria Categories

A standard criteria set typically includes:

1. **Service stability:** SLIs, SLOs, error budget, and business metrics stay within thresholds.
2. **Incident and defect control:** no uncontrolled severe issues remain.
3. **Monitoring and alerting:** signals, dashboards, routing, and escalation work.
4. **Operational capability:** receiving team can triage, remediate, and hand over independently.
5. **Runbooks and knowledge:** documentation matches current version, is tested, and is easily accessible.
6. **Capacity and dependencies:** sufficient headroom exists and dependencies have no unhandled degradation.
7. **Recovery readiness:** backup, restore, rollback, or failover have appropriate evidence.
8. **Ownership and support:** L1/L2/L3, vendors, on-call, and decision rights are clear.
9. **Open work and risk:** all open items have owners, deadlines, and dispositions.
10. **Stakeholder acceptance:** service owner, business owner, and operations confirm per role.

Never let a single aggregate score obscure an unmet critical requirement. Some criteria are hard gates; others can be accepted conditionally if the risk authority agrees.

## Evaluating Service Stability

Stability must be assessed from user, business, and system perspectives. Low CPU or Ready pods alone do not prove stability if requests fail, transactions duplicate, or queues fall behind.

### SLIs/SLOs in the Observation Window

Choose SLIs representing critical user experience and functions:

- Availability or request success rate.
- Latency at appropriate percentiles, typically p95/p99.
- Error rate by request type or business journey.
- Business transaction completion rate.
- Queue age, backlog, and processing delay.
- Data correctness, duplicates, lost transactions, or reconciliation gaps.
- Saturation of CPU, memory, disk, network, connection pools, and workers.
- Replication lag, database health, and storage performance.
- Error budget burn rate.

Compare against approved SLOs and pre-release baselines. If SLOs were never defined, do not invent arbitrary thresholds on exit day; have the service owner and business owner define targets, or log this as a readiness gap.

### Choosing an Appropriate Observation Window

The observation window must span key load cycles and behaviors. Consider:

- Daily or weekly peak/off-peak cycles.
- Batches, settlements, billing, reports, or scheduled jobs.
- Backup, replication, and data retention cycles.
- Month-end, quarter-end, or seasonal events if relevant.
- Frequency of rare yet high-impact transactions.
- Time needed for queues to drain and retries to finish.

For instance, 24 hours may suffice for an API with continuous load and predictable cycles; a weekly settlement workflow may need observation across at least one business cycle. This depends on service characteristics, not a universal rule.

### Resetting or Extending the Observation Window

Predefine which events restart or extend the observation window:

- High-severity incidents or SLO burn exceeding thresholds.
- Regressions tied to the new release.
- Data integrity issues or incomplete reconciliation.
- Configuration/feature flag changes that materially alter behavior.
- Traffic failing to reach representative levels.
- Missing telemetry during part of the window.
- An unverified batch, region, or cohort.

Never reset the window and discard past data merely because metrics looked bad. Retain history, explain the cause, and log the start time of the new window. If telemetry is missing, mark inconclusive rather than passing.

### Analyzing Trends Instead of Single Snapshots

A single dashboard screenshot at review time can miss intermittent errors or downward trends. Examine:

- Time series before, during, and after go-live.
- Comparisons by hour, region, tenant, or request type.
- Incident counts and severities over time.
- Queue backlog growth rate and drain times.
- Frequency of restarts, autoscaling, failovers, and retries.
- SLO burn rates over short and long windows.
- Comparisons with baselines and prior releases where possible.

If traffic during hypercare runs well below expected load, supplement with load validation or narrow exit scope. Do not declare production-load stability based solely on a low-traffic period.

## Evaluating Incidents, Defects, and Open Issues

Hypercare commonly uncovers issues absent in staging. Exit reviews must weigh severity, frequency, trend, impact, and independent handling capability.

### Incident Criteria

Verify:

- Zero open Critical/Sev-1 incidents.
- High/Sev-2 incidents resolved or covered by approved mitigations, owners, and review dates.
- No recurring incidents sharing an unaddressed root cause.
- Hypercare incidents have timelines, impacts, decisions, and post-incident actions.
- Alert noise or false positives have been analyzed.
- No incidents sitting in "resolved" without verified business recovery.

Severity labels must follow organizational incident policy. Never go by raw count alone: one data corruption incident outweighs multiple alert-noise incidents.

### Classifying Open Defects

| Type | Example | Handling condition before exit |
|---|---|---|
| Critical | Data loss, payment errors, severe security exposure | Block exit until fixed and verified, or covered by an exceptional authorized decision |
| High | Core feature unstable, awkward workaround | Verified mitigation, clear risk owner and deadline; evaluate as hard gate by service |
| Medium | Edge feature bug with safe workaround | Owner, priority, due date, and support guidance present |
| Low | UI polish or non-operational improvement | Backlog owner and BAU handling plan present |

Classification must reflect actual impact and policy. Never downgrade severity just to achieve exit. For open defects, record impacted users, cohorts, regions, and recurrence likelihood.

### Evaluating Incident Trends

Even with zero open incidents, new incidents may be rising or the same symptom may keep repeating. Check:

- Incidents by severity and component.
- Mean time to detect/acknowledge/mitigate if tracked.
- Rollback or hotfix counts.
- Alert-to-incident conversion and alert noise.
- Issues reopening after closure.
- Ratio of incidents spotted by users vs. monitoring.
- Whether post-incident actions are completed and verified.

Exit should rest on a stable trend across the observation window, not merely ticket status at the moment of the meeting.

## Confirming Monitoring, Alerting, and On-Call Readiness

The receiving team must prove it can detect disruptions and begin responding without continuous reliance on the delivery team.

### Monitoring

- Dashboards display accurate service, version, environment, region, and cohort.
- Critical metrics show complete data and reliable timestamps.
- Logs/traces are accessible under operational permissions.
- Synthetic checks or business transaction tests run cleanly.
- Dashboards surface dependencies and necessary saturation signals.
- Alert rules are enabled and owned.
- No lingering maintenance silences or suppressions lack expiry.

### Alert Routing and Escalation

- Test pages reach the right primary and secondary rosters.
- ACK logging and non-ACK escalation function properly.
- Severities and paging policies reflect impact.
- Alerts include runbook links and initial guidance.
- Vendor/specialist escalations have valid contacts and support tiers.
- Emergency communication channels work.
- No critical alerts route solely to individuals who left the team or lack coverage.

### Alert Quality

During hypercare, evaluate:

- Are alerts actionable or merely noise?
- Do signals detect issues before users feel impact?
- Do alerts distinguish symptoms from causes?
- Do thresholds align with SLOs and business impact?
- Do alert storms occur when dependencies slow or retries spike?
- Are alerts missing for new post-release failure modes?

Imperfect alerts do not automatically block exit, yet critical gaps require mitigations, owners, and deadlines. Never silence noisy alerts without assessing loss of detection.

## Verifying Operations Team Capability

A handover holds value only when the receiving team can carry out its duties. Sending slides or holding a walkthrough does not prove on-call engineers know how to respond.

### Minimum Capabilities

Operations/on-call must know how to:

- Identify service, release, and impact scope.
- Read dashboards, logs, traces, and alert context.
- Perform initial triage per runbook.
- Separate real incidents from non-escalating warnings.
- Engage the right service owner, engineering specialist, and vendor.
- Open incidents, update timelines, and notify stakeholders.
- Execute safe actions within granted permissions.
- Recognize stop conditions, rollbacks, and recovery escalation.
- Hand over shifts and preserve work state.

### Verification Methods

- Tabletop a realistic service incident scenario.
- Shadow/reverse-shadow on-call shifts.
- Send test pages and verify ACK/escalation.
- Execute a read-only task or safe action per runbook.
- Verify access permissions using the receiving team's principals.
- Have on-call locate dashboards, runbooks, and contacts starting from an alert.

Do not force on-call engineers to run dangerous commands just to prove capability. Use staging or simulations; what matters is confirming they know the conditions, permissions, and procedures to follow.

### Reducing Reliance on the Delivery Team

During late hypercare checkpoints, watch operations coordinate first while engineering joins as a specialist when summoned. If release engineers resolve every alert before operations has a chance to triage, independent readiness is unproven.

This does not mean engineering exits support altogether. BAU still includes L3 engineering, yet engaging L3 must go through formal escalation paths rather than relying on private chats or one perpetually available individual.

## Runbooks, Knowledge, and Operational Documentation

Before exit, verify documentation reflects the current release:

- Service overview and dependency map.
- Dashboards and alert definitions.
- Triage, incident response, and escalation runbooks.
- Restart, failover, rollback, and recovery procedures.
- Backup/restore and data validation.
- Known issues, workarounds, and current limits.
- Contact matrix, on-call roster, and vendor support.
- Capacity, quotas, and maintenance info.
- Access procedures and emergency access.
- Release notes and change history.

Each document needs an owner, version, effective date, and review date. Links from alerts or the service catalog must point to the right records. Runbook commands must be verified against live environments; remove stale commands targeting retired resources.

### Testing Usability

Ask an on-call engineer to find information from a concrete scenario:

1. Alert fires for rising error rate.
2. Engineer locates the dashboard and relevant component.
3. Runbook guides checking dependencies and logs.
4. Escalation clarifies when to engage engineering or vendors.
5. Incident template lists fields to capture.
6. Post-mitigation, engineer knows how to update timelines and actions.

If they must ask the document author to interpret each step, the runbook is not clear enough. Log gaps and update before hypercare ends if they affect critical incidents.

## Confirming Capacity and Dependency Readiness

A service may run fine at current load yet degrade when traffic climbs, batches run, or dependencies hit limits.

### Capacity

Check:

- CPU, memory, disk, and network headroom.
- Autoscaling triggers, cooldowns, and max capacity.
- Database connections, IOPS, storage, and query performance.
- Queue throughput, backlogs, and worker concurrency.
- Quotas, licenses, rate limits, and cloud service limits.
- Capacity after losing a node/zone if required for availability.
- Abnormal cost or resource growth post-release.

Compare with traffic forecasts and stress/load tests. If peak load has not been observed yet, record assumptions and cap traffic or cohorts until evidence arrives.

### Dependencies

- Critical dependencies have health signals and owners.
- Timeouts, retries, circuit breakers, and fallbacks work as designed.
- Vendor support contacts and escalation tiers are valid.
- Rate limits, quotas, and certificates are not nearing expiry.
- Data flows and integrations verified post-release.
- No new dependencies remain unmonitored.

If a dependency remains degraded while the service runs via workaround, record the risk, workaround conditions, and who monitors it. Do not call this fully stable if the workaround is unproven.

## Post-Go-Live Recovery and Continuity Readiness

Hypercare exit must confirm the service can recover under the committed support model. Depending on criticality, evidence may include:

- Successful backup jobs and accurate retention.
- Recent restore tests or recovery exercises.
- Recovery runbooks reflecting current topology.
- Measured RTO/RPO results with clear milestone definitions.
- Acceptable replication lag, failover health, and data integrity.
- On-call knowing when to invoke DR or business continuity.
- Ready recovery access permissions and vendor escalation.

If a full DR exercise cannot run during hypercare, previously verified evidence may suffice if architecture and data remained unchanged. Record limits and retest triggers.

Never treat green backup jobs as proof of restore capability. If the release altered schemas, storage, encryption, or data flows, assess whether prior restore evidence still represents the current service.

## Managing Open Risks and Actions

Not every action has to close prior to exit. The requirement is that every item has an appropriate disposition and does not mask a blocker.

### Classifying Open Items

- **Must close before exit:** gaps directly impairing safety, data integrity, security, critical SLOs, or on-call capability.
- **Accepted for BAU:** has a risk owner, treatment plan, deadline, and policy-compliant approver.
- **Transferred to L2/L3:** needs engineering or vendor handling per support agreement; operations has detection and escalation.
- **Deferred improvement:** non-operational improvement with a backlog owner and priority.
- **Cancelled/superseded:** no longer needed, with rationale and approver.

### Minimum Requirements for Actions Transferred to BAU

- Clear ID and description.
- Impact, priority, and linked risk.
- Specific owner and accountable team.
- Due date or review date.
- Workaround and support guidance if any.
- Evidence required for closure.
- Outcome verifier.
- Where tracked after hypercare ends.

Never transfer an open incident to a routine backlog without a decision on severity, mitigation, and ownership. Moving a ticket queue does not mean responsibility was accepted.

### Risk Acceptance

If exit carries residual risks, records must state:

- Risk statement and residual level.
- Why it could not be resolved before exit.
- Active compensating controls.
- Authorized approver.
- Impacted service/cohort scope.
- Expiry, review date, and triggers.
- Monitoring owner and remediation action.

Never use "known and will monitor" as risk acceptance without naming people, signals, and exact thresholds.

## Decisions to Exit, Extend, or Partially Exit

Review outcomes must be unambiguous and actionable.

### Common Outcomes

| Outcome | Meaning | Next action |
|---|---|---|
| Exit approved | All hard gates met; remaining risks within tolerance | Transition to BAU at effective time |
| Exit with conditions | Policy-allowed gaps accepted | Transition with clear scope/guardrails, owners, and expiry |
| Extend hypercare | Insufficient evidence or unmet criteria | Maintain enhanced support until new checkpoint |
| Partial exit | Some cohorts/components stable while others need support | Move passing scope to BAU; keep remaining scope in hypercare |
| Re-entry | Serious trigger occurred post-exit | Reactivate enhanced support per decision |
| No exit | Critical blocker or risk exceeds authority | Continue hypercare or execute mitigation/go-no-go |

### Hard Gates vs. Conditional Criteria

Hard gates typically include:

- Missing monitoring/on-call accountability.
- Critical alerts failing to reach the roster.
- Inability to handle incidents or invoke escalation.
- Uncontrolled data integrity/security issues.
- Service missing agreed SLO/impact levels.
- No viable recovery option for critical data or functions.

Some criteria may pass conditionally—such as dashboard usability polish, low-impact UI defects, or an unautomated operational report—provided detection/response stays intact and owners/deadlines exist.

Decision authority must follow governance. Operations lead confirms takeover capability; service owner is accountable for service health; business owner accepts business impact; risk authority accepts residual risk within delegated bounds.

### Exit Review Process

~~~mermaid
flowchart TD
    A[Collect hypercare evidence] --> B[Check against exit criteria]
    B --> C[Review SLIs, incidents, and business outcomes]
    C --> D[Review monitoring, runbooks, and on-call capability]
    D --> E[Classify open risks/actions]
    E --> F{Hard gates met?}
    F -- No --> G[Extend or No exit]
    F -- Yes --> H{Residual risk accepted?}
    H -- No --> G
    H -- Yes --> I[Decision authority approves]
    I --> J[Lock effective time and BAU ownership]
    J --> K[Monitor post-exit triggers]
    K --> L{Re-entry trigger?}
    L -- Yes --> M[Activate enhanced support]
    L -- No --> N[BAU]
~~~

### Conditions for Partial Exit

Partial exit fits when a service rolls out by region, tenant, feature, or component and parts can be managed independently. Records must state:

- Passing scope and non-passing scope.
- Traffic/tenants/regions cleared for BAU.
- Shared dependencies that could cause cross-impact.
- Owners for each scope.
- Alerts and dashboards able to separate cohorts.
- How incidents in hypercare scope are prevented from spilling into BAU scope.
- Conditions for expanding partial exit.

Do not attempt partial exit if components are too tightly coupled to isolate blast radius or separate accountability.

## Re-Entry and Triggers to Reopen Hypercare

Exit is not permanent. A new change or incident can invalidate stability assumptions.

Re-entry triggers may include:

- Critical/Sev-1 incidents or recurring High incidents tied to the release.
- SLO burn rates breaching thresholds within a defined window.
- Data corruption, duplicate/lost transactions, or reconciliation gaps.
- Emergency rollbacks/hotfixes or new releases altering failure modes.
- Broken alert routing or on-call coverage.
- Dependency/vendor outages disrupting critical functions.
- Insufficient capacity at peak or upon losing redundancy.
- Discovery of severe security vulnerabilities or access issues.
- Operations unable to handle a major incident independently.

Re-entry process:

1. Incident commander or service owner identifies the trigger and impact.
2. Summon release/engineering specialists via escalation.
3. Decide enhanced support scope and duration.
4. Record re-entry decision, owner, and effective time.
5. Define new exit criteria grounded in the failure mode.
6. Re-exit only with matching evidence and approvals.

Do not automatically reopen hypercare for every minor incident. Weigh severity, release linkage, complexity, and specialist need. However, never delay escalation when serious impact signs appear.

## Example: Exiting Hypercare for `orders-api`

An `orders-api` release opened to 100% traffic after canary. Hypercare was planned for seven days. Ahead of exit review, the team gathered:

- Availability and request success rates met SLO over the observation window.
- p95 latency steady with no upward drift.
- Queue age and database replication lag within bounds.
- Zero open Critical/High incidents.
- One open Low UI defect, owned by the product owner with a deadline.
- Test pages reached primary/secondary and ACKs confirmed.
- Operations completed one reverse-shadow shift and successfully triaged a test alert.
- Runbooks, dashboards, and dependency map updated.
- Recent restore test still represents post-release topology and schema.

### Evaluation

The service owner confirms SLIs and business journeys; operations lead confirms roster, runbooks, and triage capability; engineering confirms the remaining defect does not affect critical functions; business owner accepts handling the Low defect in the routine backlog. The risk register logs the defect, owner, and due date.

Decision authority approves exit at an effective timestamp. From that time, operations handles monitoring under BAU, and engineering provides L3 support per support agreement. The hypercare channel closes once open items move into canonical tracking systems.

### Failing Case

If on the final day a High incident strikes from rising queue backlogs delaying transactions, the team must not exit simply because earlier metrics passed. Investigate cause, confirm backlog drains, check for duplicates/retries, and update runbooks. If ongoing specialist help is needed, extend hypercare and set a new checkpoint. Keep old window evidence; never erase history to restart.

## Hypercare Exit Record Template

Results can be managed in YAML or a governance tool:

~~~yaml
hypercare_exit:
  id: HCE-ORDERS-2026-004
  service_id: svc-orders-prod
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  scope:
    environments:
      - production
    regions:
      - ap-southeast-1
    cohorts:
      - all-production-traffic
  hypercare:
    started_at: "2026-12-01T11:00:00+07:00"
    planned_exit_review: "2026-12-08T11:00:00+07:00"
    actual_exit_at: null
  observation:
    from: "2026-12-04T00:00:00Z"
    to: "2026-12-08T00:00:00Z"
    timezone: UTC
    representative_traffic: true
    evidence:
      - EVD-ORDERS-SLO-2026-1208
      - EVD-ORDERS-INCIDENTS-2026-1208
      - EVD-ORDERS-ONCALL-TEST-2026-1207
  criteria:
    - id: stability
      result: pass
      owner: orders-service-owner
    - id: incident_control
      result: pass
      owner: incident-manager
    - id: monitoring_and_paging
      result: pass
      owner: operations-lead
    - id: runbook_and_access
      result: pass
      owner: operations-lead
    - id: open_actions_disposition
      result: conditional
      owner: orders-service-owner
  open_items:
    - id: DEF-ORDERS-208
      severity: low
      owner: product-owner
      due_date: "2026-12-20"
      disposition: transferred_to_bau
  decision:
    outcome: pending
    authority: production-operations-authority
    conditions:
      - "Track DEF-ORDERS-208 in the BAU backlog"
    review_trigger:
      - critical_incident
      - slo_burn_threshold_exceeded
      - data_integrity_issue
  ownership:
    monitoring_team: order-reliability
    service_owner: orders-service-owner
    engineering_l3: commerce-engineering
~~~

This is an illustrative structure, not a mandatory schema. Statuses, metric names, and record IDs must match real systems. Populate `actual_exit_at` and `outcome` only after decision authority approves; never pre-fill them as if the decision already occurred.

## Exit Criteria Evaluation Table Template

| Criterion | Evidence | Verifier | Result | Notes/conditions |
|---|---|---|---|---|
| SLIs/SLOs stable | Dashboards and SLO reports | Service owner/SRE | Pass/Fail/Inconclusive | Representative window and traffic |
| Incidents controlled | Incident list and trends | Incident manager | Pass/Fail | Severities and recurrence |
| Business flows accurate | Transaction/synthetic evidence | Business owner | Pass/Fail | Duplicates/losses/reconciliation |
| Alert routing | Test pages and ACKs | Operations lead | Pass/Fail | Primary/secondary |
| Runbooks usable | Reverse-shadow/tabletop | Operations lead | Pass/Fail | Version and access |
| Capacity/dependencies | Capacity and dependency metrics | Platform owner | Pass/Fail | Peak and failure headroom |
| Recovery readiness | Restore/failover evidence | Recovery owner | Pass/Fail/Conditional | RTO/RPO and data integrity |
| Open risks/actions | Risk/action register | Risk owner | Accepted/Blocked | Owners, deadlines, expiry |
| Support ownership | Handover acceptance | Service/operations owner | Accepted/Rejected | L1/L2/L3 and effective time |

Never leave critical criteria blank. Use Inconclusive when evidence is lacking, Blocked when dependencies are unready, and N/A only with clear rationale.

## Storing Exit Evidence and Decisions

The hypercare exit record must link:

- Service catalog and ownership records.
- Release/change records and deployment timeline.
- SLI/SLO dashboards and business validation.
- Incident lists, postmortems, and defect backlog.
- Alert tests, paging routes, and on-call roster.
- Runbook revisions and training/reverse-shadow records.
- Capacity, dependency, and recovery evidence.
- Risk acceptances, exceptions, and action dispositions.
- Exit decision, approver, and effective timestamp.

Evidence needs sources, timestamps, scope, and versions. Historical decision snapshots do not replace live canonical sources. Retain records per retention policy so anyone can explain why hypercare ended and which conditions were confirmed.

### Data Protection

- Never include secrets, tokens, private keys, or passwords in exit records.
- Use permission-controlled links to incidents, dashboards, and evidence.
- Share contacts and infrastructure details on a need-to-know basis.
- Maintain audit trails for edits to outcome, effective time, and approver.
- Never delete old incidents or actions to make exit reports look cleaner.
- Revoke temporary delivery team access per transition plan while keeping L3 access per support agreement.

## Common Mistakes

- **Calendar-based exit:** ending hypercare because days elapsed despite unmet criteria.
- **Relying on dashboard snapshots:** missing trends, peak traffic, and business cycles.
- **Measuring only infrastructure metrics:** failing to verify transactions and data correctness.
- **No defined hard gates:** re-debating every review and letting critical gaps slip through.
- **Equating zero open incidents with stability:** ignoring recurrence and unverified resolved incidents.
- **Transferring actions without owners:** backlogs lose accountability once hypercare channels close.
- **Not verifying on-call autonomy:** release engineers still handle everything.
- **Silencing alerts to reduce noise:** loses detection instead of fixing rules.
- **Unverified runbooks:** documents exist yet links, access, or commands are stale.
- **Ignoring capacity and dependencies:** service passes at low load yet fails at peak.
- **Risk acceptance without expiry:** exceptions linger forever.
- **No re-entry triggers:** service degrades post-exit with no clarity on when to summon specialists back.
- **Closing hypercare channels too soon:** open incidents and actions not yet moved to systems of record.
- **Missing effective timestamp:** operations and engineering hold conflicting views of when responsibility shifted.

## Evidence Required in the Operational Readiness Review

Reviewers should verify:

- Hypercare has scope, start time, owners, cadence, and planned review.
- Exit criteria were agreed before kickoff and reflect criticality/SLOs.
- Observation window adequately represents traffic and business cycles.
- SLIs/SLOs, business outcomes, capacity, and dependencies have time-series evidence.
- Incidents/defects are classified by severity, recurrence, and residual impact.
- Zero unhandled or unauthorized hard blockers remain.
- Monitoring, alert routing, test pages, ACKs, and escalation are verified.
- Operations proved triage capability via tabletop, shadow, or reverse-shadow.
- Runbooks, dashboards, contacts, access, and dependency maps are current versions.
- Backup/restore/failover evidence remains representative of current topology and data.
- Open risks/actions have owners, due dates, workarounds, verifiers, and dispositions.
- Risk acceptances carry authority, compensating controls, expiry, and review triggers.
- Exit decision states outcome, scope, conditions, effective time, and approver.
- BAU support model defines L1/L2/L3, on-call, and engineering escalation.
- Re-entry triggers and procedures exist for incidents or SLO degradation.
- Evidence index has traceable sources, timestamps, scope, and versions.

If operations has not demonstrated it can receive alerts, perform initial triage, or trigger proper escalation, hypercare is not ready to end. If the service fails SLO stability or holds unmitigated critical risks, extend or issue a no-exit decision per authority.

## Sustaining Responsibility After Hypercare Ends

The service owner remains accountable for service health, SLOs, and lifecycle. Operations/on-call handles monitoring and incident triage per the support model. Engineering retains L3 support and defect fixes under agreed SLAs/escalations. The business owner monitors business outcomes and accepts impact within authority. Risk owners track residual risks; action owners finish BAU-transferred obligations; and the operations lead ensures rosters, runbooks, and dashboards stay current.

Post-exit, monitor recorded triggers, track overdue actions, and check whether new incidents relate to the release. Upon major changes to architecture, dependencies, traffic, SLOs, ownership, or support models, reassess exit assumptions. If a re-entry trigger fires, open an incident/escalation and decide required support levels; never assume the former delivery team is still silently watching.

Setting exit criteria for enhanced support grounds hypercare closure in evidence and clear accountability. Once the service stays stable across a representative window, monitoring works, operations demonstrates capability, open risks/actions have dispositions, and decision authority confirms the effective timestamp, the service can transition to BAU while preserving escalation paths and the ability to re-engage support if conditions shift.
