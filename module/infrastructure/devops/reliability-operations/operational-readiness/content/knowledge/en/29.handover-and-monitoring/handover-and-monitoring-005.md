# Planning the Post-Release Enhanced Support Phase (Hypercare)

A release may complete technically while the service is not yet stable in production. Real user workloads begin arriving, data and traffic shift across peak hours, external dependencies behave differently than in staging, and issues that rarely surface in testing may emerge only after several business cycles. If the project team walks away the moment deployment succeeds, operations often inherits incidents without enough context, responders, or access permissions.

**Hypercare** is a time-bound enhanced support phase following a release or major cutover. During this phase, the delivery team and operations team collaborate under a predefined support model, monitor the service more closely, rapidly resolve emerging issues, validate data and workflows, update runbooks, and gradually transition responsibility into routine operations. Hypercare requires clear scope, start/end times, staffing, escalation channels, tracked metrics, and exit criteria.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hypercare bridges the go-live plan and production handover. Because the module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response, this phase must verify operational capability under real load, alert/on-call quality, dependency stability, backlogs, data correctness, and the operations team's ability to handle tasks independently. Hypercare concludes when the service meets stability criteria and the receiving team demonstrates it can assume responsibility under the normal support model.

## 1. Hypercare Objectives and Scope

Hypercare reduces risk during the transition from deployment to operations. The goal is not to maintain a "special" state indefinitely, but to use a controlled window to catch issues early, close gaps, and confirm ownership.

Core objectives:

- Detect regressions in availability, latency, error rates, completion, and data correctness.
- Monitor capacity, saturation, queues/backlogs, and dependencies under production workloads.
- Shorten triage times through the presence of the delivery team and domain specialists.
- Handle incidents, defects, and support tickets per agreed severities/escalations.
- Verify runbooks, alert routing, dashboards, and access permissions work in practice.
- Reconcile data, transactions, and workflows after migration/cutover.
- Update documentation from production observations.
- Transfer knowledge, ownership, and responsibility to routine operations.
- Conclude hypercare based on evidence, not merely a scheduled date.

### 1.1. How Does Hypercare Differ from Related Activities?

| Activity | Focus | Relationship to hypercare |
|---|---|---|
| Go-live/change window | Executing planned deployment and cutover | Hypercare starts immediately upon or after go-live is declared |
| Hypercare | Enhanced support and post-release stability verification | Has its own timeframe, staffing, and exit criteria |
| Incident management | Coordinating and restoring during disruptions | Applies during hypercare like normal incident processes, with added specialist support |
| Warranty/defect period | Contractual or project commitment to fix bugs | May last longer than hypercare and does not automatically mean enhanced operational on-call |
| Operations as usual | Operating per standard rota, SLAs/SLOs, and procedures | The target state entered after hypercare meets exit criteria |
| Post-implementation review | Reviewing results, lessons learned, and post-deploy changes | May occur during or after hypercare |

Hypercare does not replace the incident process, security process, or vendor support obligations. Every incident during this phase still requires severity, an incident commander, timelines, communications, and post-incident follow-up per policy.

### 1.2. Defining Scope

Specify:

- Newly released services, releases/versions, and capabilities.
- Supported environments, regions, tenants, or cohorts.
- Related APIs, workflows, batch jobs, queues, and data pipelines.
- Internal dependencies, cloud platforms, and vendors needing coordination.
- Impacted user/customer groups.
- Components not yet handed over or still held by the project team.
- Open risks/exceptions at the start.

Do not use a blanket declaration of "hypercare for the whole system" if only one service or cohort just entered production.

## 2. Determining Duration and Support Level by Risk

No single hypercare duration fits all services. Duration must be based on criticality, workload cycles, data migrations, scope of change, dependencies, and stability evidence.

### 2.1. Factors Determining Duration

- Service tier and business impact if disrupted.
- Novelty of architecture, platform, or vendor integrations.
- Scope of migrated traffic/cohorts/regions.
- RTO/RPO and data recoverability.
- Volume of transactions requiring reconciliation.
- Load cycles: peak hours, end-of-day, weekly batches, payroll, or billing cycles.
- Complexity of dependencies and external providers.
- Volume and trend of incidents/defects.
- Ability of the receiving team to operate without the project team.

A service with monthly workloads may need observation across a critical business cycle; a stateless API with steady traffic and a minor migration may meet criteria sooner. Do not end simply because planned days elapsed if representative workloads have not been observed.

### 2.2. Reference Support Levels

| Level | Support model | Example application |
|---|---|---|
| High enhanced | Shift coverage or 24/7 within an approved window; project/domain experts ready to join; multiple reviews daily | Critical services, major data migrations, complex cutovers |
| Standard enhanced | Existing on-call plus specialist escalation; daily reviews and close SLI monitoring | Production services with significant changes whose rollback/recovery are proven |
| Limited enhanced | Extended support hours or office hours; standard alerts/on-call remain active | Small releases, narrow blast radius, few new dependencies |

These levels are planning models. On-call schedules, response targets, and support hours must follow service tiers, contracts, and internal policies.

### 2.3. Minimum Duration and Extension Conditions

The plan should state a start date, scheduled review dates, and a target end date. Also document extension conditions, such as:

- Unstable SLIs or abnormal error budget burn.
- Open or recurring high-severity incidents.
- Unmet data reconciliation or remaining unknown transactions.
- Un-drained backlogs or scheduled workloads that have not yet run a cycle.
- Alerts/on-call/runbooks not yet executed independently by the receiving team.
- Unconfirmed capacity headroom or vendor quotas.
- Unfinished critical action items.

Extending hypercare requires an owner, rationale, support scope, cost/resources, and a new review date. Do not extend automatically without assessing risk status.

## 3. Hypercare Entry Conditions

Hypercare needs a clear handoff point. Before starting, verify the following conditions or log authorized exceptions.

### 3.1. Go-Live and Change Status

- Change/deployment has proper records and approvals.
- Release/version/config recorded.
- Actual traffic/cutover scope matches plan or deviations are recorded.
- No remaining deployment steps lack clear owners.
- Rollback/roll-forward decisions and point of no return documented.
- Launch lead confirms deployment phase ended and hypercare begins.

### 3.2. Ownership and Staffing

- Service Owner and Operations Owner designated.
- Primary/secondary on-call scheduled with active contacts.
- Project/engineering specialists committed to escalation during hypercare.
- Incident Commander and decision authorities identified.
- Data Owner/DBA, platform, security, and vendor contacts available when needed.
- Backups designated if key personnel are absent or rotating shifts.

### 3.3. Monitoring and Operational Tooling

- Dashboards display SLIs/SLOs, capacity, dependencies, and cohorts/versions.
- Alerts route to the right team and notifications are tested.
- Synthetic checks and telemetry pipelines operational.
- Incident bridge, ticketing, and change tooling accessible.
- Runbooks, service map, and dependency inventory have valid links.
- On-call holds necessary read/write permissions and break-glass per policy.

### 3.4. Data and Business Validation

- Baselines, migration watermarks, and reconciliation results stored.
- Critical workflows pass smoke/business tests.
- Queues/backlogs/DLQs and scheduled jobs have clear statuses.
- Unknown transactions or mismatches have owners and handling plans.
- Customer/support teams know how to log emerging issues.

### 3.5. Unmet Conditions

If a critical condition is unmet, make an explicit decision: do not start hypercare because go-live is not declared; start conditionally under risk acceptance; or limit scope/traffic. Never use hypercare to bypass approvals or skip mandatory controls.

## 4. Organizing the Hypercare Team

Hypercare requires a simple coordination structure so everyone knows who acts, who decides, and who stays informed.

### 4.1. Key Roles

| Role | Responsibility |
|---|---|
| Hypercare Lead | Coordinates support schedules, reviews, actions, and handoffs |
| Service Owner | Overall accountability for service, SLIs/SLOs, and readiness |
| Operations Owner | Assumes routine operations and confirms independent handling capability |
| Incident Commander | Coordinates incidents, severity, workstreams, and communication |
| Engineering/Project Lead | Provides release context, fixes defects, and supports rollback/roll-forward |
| SRE/Platform Lead | Monitors reliability, capacity, alerting, and platform dependencies |
| Data Owner/DBA | Reconciles data, transactions, replication, and recovery |
| Customer/Service Desk Lead | Triages feedback, tickets, and customer communications |
| Security/Privacy contact | Engages on access, security, or data incidents |
| Vendor Coordinator | Opens/escalates cases and tracks vendor support commitments |
| Scribe/Coordinator | Logs timelines, decisions, action owners, and statuses |

One person may hold multiple roles on small services, but the incident commander and high-impact action executors must adhere to separation of duties per policy.

### 4.2. Reference RACI

| Activity | Hypercare Lead | Service Owner | Operations | Engineering | Business/Data Owner |
|---|---|---|---|---|---|
| Scheduling and coordinating hypercare | A/R | C | C | C | I |
| Monitoring SLIs and alerts | C | A | R | C | I |
| Triaging incidents | C | C | R | R | C |
| Deciding changes/rollbacks | C | A per authority | R/C | R/C | C or A per policy |
| Data reconciliation | I | C | C | R | A/R per data domain |
| Validating business workflows | I | C | C | C | A/R |
| Updating runbooks | C | A | R | R | C |
| Accepting handover | C | A | R | C | C |
| Closing hypercare | R | A | C | C | C |

`A` is ultimately accountable, `R` executes, `C` is consulted, and `I` is informed. Substitute roles according to your organization's authority matrix.

### 4.3. On-Call Schedules and Coverage

The coverage plan must record:

- Dates/hours and timezone for each shift.
- Primary/secondary responders.
- Domain-based specialist escalation.
- Response/acknowledgement targets by severity.
- Shift handoffs and status logging methods.
- Fallback channels if paging/chat/identity platforms fail.
- Windows when vendor support can respond.

Never rely on an engineer "keeping an eye on chat" in place of formal on-call schedules and paging.

## 5. Designing the Support and Escalation Model

Hypercare should not invent a parallel incident process. Use the standard incident process and supplement it with how to summon project/domain specialists.

### 5.1. Support Tiers

- **L1/Service Desk:** receives tickets, verifies details, and categorizes by symptom.
- **L2/Operations:** inspects dashboards/logs, runs approved runbooks, and coordinates on-call.
- **L3/Engineering/Platform/Data:** resolves deep code, architecture, migration, or dependency issues.
- **Vendor support:** handles vendor-owned areas per support contract.
- **Incident leadership:** decides severity, priority, communications, and multi-team coordination.

Support tiers are a reference model; small teams may merge L1/L2, yet accountable responders and escalation points must remain clear.

### 5.2. Severity and Response Targets

Severity should reflect impact, user count, critical workflows, data/security consequences, and SLO degradation. Record response targets per current policy.

| Illustrative level | Impact | Hypercare response |
|---|---|---|
| SEV-1 | Critical service loss, severe data integrity/security issue, or broad impact | Activate incident command, immediate paging, specialist and business escalation |
| SEV-2 | Major degradation, many users/workflows affected | High-priority on-call investigation, stakeholder updates on cadence |
| SEV-3 | Limited impact, workaround available | Log ticket, handle by priority, and monitor recurrence |
| SEV-4 | Minor issue or operational question | Log in backlog/support ticket and handle on schedule |

Do not use this table in place of your severity policy. Security/privacy incidents may require separate classification even when availability looks normal.

### 5.3. Escalation Triggers

Escalate when:

- SLIs breach thresholds or error budget burn spikes.
- An incident is unacknowledged within the response target.
- Runbooks fail to resolve or steps exceed permissions.
- Data mismatches, duplicates, or unknown transactions appear.
- Dependencies/vendors fail or support entitlements fall short.
- Capacity/queues/backlogs exceed guardrails.
- Issues recur after mitigation.
- Decisions are needed to roll back, fail over, disable features, or accept risk.

### 5.4. Incident Bridge and Decision Log

For significant incidents, record:

- Incident ID, severity, and detection timestamp.
- Incident Commander and workstream owners.
- Scope/impact and current SLIs.
- Evidence-backed hypotheses and unknowns.
- Attempted actions, results, and executors.
- Decisions/approvals and authority basis.
- Next stakeholder update timestamp.
- Recovery evidence and follow-up.

## 6. Monitoring During Hypercare

Monitoring must cover both systems and business experience. A consolidated dashboard should show shifts relative to baselines and stable cohorts.

### 6.1. Technical Metric Groups

- Availability, request success, and error rates.
- p50/p95/p99 latency by critical operation.
- CPU, memory, garbage collection, thread/connection pools.
- Storage capacity, IOPS, database locks/replication lag.
- Network errors, DNS/TLS, and connection establishment.
- Queue depth, consumer lag, oldest message age, and DLQ.
- Cache hit/miss, evictions, and warm-up.
- Autoscaling, pod/node restarts, and deployment health.
- Vendor API availability, latency, 429/5xx, and quotas.

### 6.2. Business Metric Groups

- Workflows/orders/payments/jobs created and completed.
- Rates of failed, pending, duplicate, or manual review items.
- Data reconciliation mismatches and unknown transactions.
- Backlog age and backlog clearance time.
- Customer support ticket volume by issue type.
- Impact by tenant, region, customer segment, or operation.

### 6.3. Operational Readiness Indicators

- Alert delivery and on-call acknowledgement time.
- Incident count/severity and time to triage/mitigate.
- Runbook usage and frequency of needing specialist support.
- Overdue action items and expiring exceptions.
- Dashboard/alert coverage and telemetry freshness.
- Percentage of operations executed independently by the operations team.

### 6.4. Comparing Against Baselines and SLOs

Establish a pre-go-live baseline and compare matching workload types/time windows. Do not declare a regression from a single spike if that reflects normal traffic patterns; conversely, do not ignore sustained degradation because overall averages look fine. Use approved SLOs, error budgets, and business thresholds as guardrails.

### 6.5. Checking Telemetry Freshness

Hypercare must also catch broken monitoring. Track collector heartbeats, scrape/ingest lag, dropped events, and alert pipelines. A dashboard lacking fresh data must never be displayed as healthy.

## 7. Review Schedule and Coordination Cadence

Review cadence depends on severity and phase. Use daily reviews during stabilization, and multiple reviews per day in early days or during active incidents.

### 7.1. Daily Hypercare Review

Reference agenda:

1. Service status and SLIs/SLOs vs. baseline.
2. New incidents, open incidents, and recurring issues.
3. Alert noise, missed alerts, and on-call response.
4. Capacity, dependencies, queues/backlogs, and data reconciliation.
5. Customer/support tickets and business workflows.
6. Defects/action items, owners, priorities, and due dates.
7. Active risks/exceptions and re-evaluation triggers.
8. Staffing, vendor support, and upcoming shift schedule.
9. Decision to continue, increase/decrease coverage, or prepare for exit.

### 7.2. Launch-Day Review

On launch day, review at every gate/traffic step rather than waiting until day's end. Record traffic share, cohorts, data state, SLIs, and continue/hold/abort decisions.

### 7.3. Shift Handoff

Handoffs must include:

- Service status and active incidents.
- SLI/capacity/dependency trends.
- Open tickets/actions and next actions.
- Data reconciliation/backlog state.
- Active changes/feature flags/temporary mitigations.
- Risks/exceptions and expiry dates.
- Vendor cases and escalation contacts.
- Recipient confirmation of handover.

Do not just send dashboard links without explaining what to watch and when to act.

## 8. Managing Incidents, Defects, and Support Tickets

Hypercare generates varied issue types. Categorize properly so every ticket does not turn into an incident or vice versa.

### 8.1. Categorization

- **Incident:** service disruption or degradation requiring restoration.
- **Defect/bug:** software bug requiring repair via engineering/change workflows.
- **Data issue:** mismatch, duplicate, missing, or unknown transaction needing Data Owner engagement.
- **Configuration issue:** misconfiguration/feature flag/permission requiring change control.
- **Support request:** user question or request without service degradation.
- **Known issue:** recognized problem with a workaround and owner.
- **Enhancement:** improvement request outside current recovery scope.

A defect can trigger an incident; ticket and incident records must link to preserve timelines and ownership.

### 8.2. Prioritization

Prioritize based on impact, urgency, user count, data/security risk, workarounds, and recurrence likelihood. Do not judge solely by ticket count: a rare bug corrupting a ledger can outweigh many minor UI flaws.

### 8.3. Defect Triage

Every defect requires:

- Symptom description and reproduction steps.
- Version/config/environment.
- Impact and affected cohort.
- Masked logs/traces/request IDs.
- Workarounds and limits.
- Severity/priority and owner.
- Fix version, test plan, and release/change reference.
- Regression checks and post-fix verification method.

Never patch production directly outside change/incident workflows just to close tickets quickly.

### 8.4. Known-Error/Workaround Register

Record symptoms, occurrence conditions, workarounds, workaround risks, authorized appliers, expiry, and defect links. Workarounds can create operational burden or security exposure; review periodically.

## 9. Post-Release Data and Backlog Management

After cutover, data and async work may take time to reach steady state.

### 9.1. Data Reconciliation

- Compare source/target against consistent watermarks.
- Classify matched, missing, extra, duplicate, and mismatched items.
- Cross-check transactions with ledgers/providers where applicable.
- Log unknown transactions and investigation owners.
- Define idempotent replay/repair methods.
- Never delete source data or migration evidence prior to sign-off.

### 9.2. Backlogs and Queue Draining

Monitor queue depth, oldest age, consumer lag, DLQ, and drain rates. Estimate remaining processing time, capacity, and downstream quotas. Do not raise concurrency recklessly if it risks overloading downstream or creating duplicates.

### 9.3. Data Correction

Data corrections require approval per data ownership, an audit trail, and pre/post checks. For financial or critical records, use approved reconciliation/compensating transactions; never edit databases directly without records and review.

## 10. Change Management During Hypercare

Hypercare does not forbid all changes, yet tight control is needed to avoid introducing variables that obscure investigations.

### 10.1. Change Policy

- Keep versions/configs stable post-go-live unless change is warranted.
- Prioritize changes needed for recovery, risk reduction, or completing readiness.
- Routine changes require tickets, impact analysis, testing, approvals, and rollbacks.
- Emergency changes follow emergency change policy and post-reviews.
- Document active feature flags, temporary routes, silences, and mitigations.
- Avoid deploying multiple unrelated changes simultaneously.

### 10.2. Scoped Change Freeze

A freeze may cover a specific component or timeframe to preserve baselines during observation. Freezes must have owners, scope, start/end times, and approved exceptions. Do not freeze critical security fixes or reliability actions if policy mandates immediate action.

### 10.3. Rollback/Roll-Forward

If an incident relates to a release, follow the prepared decision path. Before rolling back, check data writes, side effects, and the point of no return. If rollback is unsafe, apply roll-forward or containment per authority. Record decisions and evidence.

## 11. Customer Support and Communications

Users may detect issues before dashboards do. Support channels must connect to incident/defect triage.

### 11.1. Preparing the Service Desk

- Product/service overview and known issues.
- Symptom intake template and required details to gather.
- How to identify tenant, region, operation, and request references.
- Severity/escalation matrix.
- Approved workarounds.
- What information may be shared with customers.
- Contacts for incident/customer communications leads.

### 11.2. Customer Impact Updates

Updates should state impact scope, affected capabilities, available workarounds, handling status, and next update time. Separate confirmed facts from hypotheses. Never commit to recovery ETAs or data states without evidence.

### 11.3. Internal Stakeholder Updates

Business owners, support, sales/account teams, and management need updates on an appropriate cadence. For severe incidents, follow the formal communications plan and maintain one unified status source.

## 12. Knowledge Transfer and Finalizing Documentation

Hypercare tests documentation against real scenarios. Steps specialists have to explain repeatedly should become runbooks or troubleshooting guides.

### 12.1. Documents to Hand Over

- Service overview, architecture, and dependency maps.
- Ownership, on-call schedules, and escalation contacts.
- SLIs/SLOs, error budgets, and dashboards.
- Alert catalog, routing, and silence policies.
- Runbooks/playbooks and recovery procedures.
- Capacity profiles, quotas, and scaling behavior.
- Data flows, schemas, migration/reconciliation, and backup/restore.
- Vendor contract/support references and renewal owners.
- Access models, privileged workflows, and break-glass processes.
- Known issues, workarounds, open defects, and risk register.
- Deployment, configuration, feature flag, and rollback instructions.
- Customer support FAQs and communication paths.

### 12.2. Testing Documentation Usability

Do not just check that documents exist. An operator from the receiving team should execute a representative task using a runbook—such as checking dependency health, assessing queue backlogs, triaging alerts, or running a safe recovery exercise. Record broken links, missing access, vague steps, and unclear expected results.

### 12.3. Shadow and Reverse-Shadow

- **Shadow:** receiving team watches the project/engineering team execute.
- **Reverse-shadow:** receiving team executes while the project/engineering team observes and supports when needed.

Reverse-shadow provides stronger evidence of independent operational ability. Pick representative tasks and never let learners run high-impact actions beyond granted permissions.

## 13. Exit Criteria and Transitioning to Routine Operations

Hypercare must have exit criteria agreed before or right at kickoff.

### 13.1. Exit Criteria Categories

| Category | Reference criterion |
|---|---|
| Reliability | SLIs remain within guardrails across a suitable observation window; no unresolved critical incidents |
| Performance/capacity | Capacity headroom, latency, and saturation handle representative load |
| Data | Reconciliation meets thresholds; unknown transactions have accepted owners/plans; backlogs within bounds |
| Monitoring | Dashboards/alerts/notifications and telemetry freshness operational; no critical gaps |
| Incident response | On-call receives/acknowledges alerts, triages, and escalates per policy |
| Operations | Receiving team executes representative tasks using runbooks |
| Ownership | Service/Operations Owners, support tiers, and escalation paths confirmed |
| Documentation | Runbooks, architecture, dependencies, and known issues updated |
| Risk/actions | No blocking gaps remain; remaining exceptions have risk owners, authorities, deadlines, and guardrails |
| Business | Critical workflows and customer support meet agreed criteria |

### 13.2. Exit Does Not Mean All Defects Are Closed

Low-level defects may transfer to the operational backlog if they have workarounds, owners, priorities, and deadlines. However, open critical incidents, unresolved data integrity issues, non-functioning alert paths, or missing permissions/on-call ownership usually preclude exiting hypercare for critical services.

### 13.3. Handoff Acceptance

The receiving team confirms:

- Required documentation and access received.
- Understands service boundaries, dependencies, and escalations.
- Can operate under standard on-call schedules.
- Can handle representative alerts/runbooks.
- Knows remaining issues/risks and escalation triggers.
- Accepts ownership per documented scope.

The Service Owner or authorized approver confirms exit per governance. Never force Operations to take responsibility without permissions, documentation, or coverage unless backed by an explicit risk decision.

### 13.4. Extending, Scaling Down, or Concluding

Coverage can step down gradually if evidence shows stability: from dedicated specialist shifts to on-demand escalation, then to standard operational schedules. If exit criteria fail, extend with reasons and a new review date. If risks breach thresholds, restrict features/traffic or invoke the release decision path.

## 14. Metrics to Evaluate Hypercare

Measure trends and operational autonomy, not merely days elapsed in support.

| Group | Metric/indicator | Meaning |
|---|---|---|
| Reliability | Availability, error rate, latency, SLO attainment | Is the service stable? |
| Incident | Incident count/severity, recurrence, time to detect/ack/mitigate | Are issues declining and handled promptly? |
| Alerting | Missed pages, false positives, delivery failures, escalation success | Do alerts reach the right people and prove useful? |
| Capacity | CPU/memory/IOPS/network/pool headroom | Is production load within capability? |
| Data | Reconciliation mismatches, duplicates, unknown transactions | Are data and workflows accurate? |
| Async | Queue depth, oldest age, consumer lag, DLQ | Is background work finishing on time? |
| Support | Ticket volume, categories, reopen rate, customer impact | What problems are users encountering? |
| Operations | Runbook success, specialist dependency, independent responses | Can the receiving team operate autonomously? |
| Actions | Open/overdue actions, remediation lead time | Are remaining gaps being managed? |
| Readiness | Handoff checklist completion, access/doc coverage | Are transfer conditions met? |

### 14.1. Trends Matter More Than Snapshots

Compare figures across days/shifts and workload cycles. Falling tickets could mean users stopped using a feature; cross-check traffic and completions. Falling alerts could stem from a forgotten silence; inspect alert coverage and telemetry. Never infer stability from one metric alone.

### 14.2. Tracking Specialist Dependency

Log how often operations needed project/engineering specialists, the task type, and the reason. The aim is reducing dependency for routine tasks, not eliminating necessary specialist escalation.

## 15. Daily Review Process and Decision Log

A daily review should conclude with clear decisions and actions.

### 15.1. Status Snapshot

Record:

- Report timestamp and scope.
- SLIs/SLOs and trends.
- Incidents/defects/support tickets by severity.
- Capacity, dependencies, and data/backlog state.
- Alert/on-call performance.
- Open risks/exceptions and overdue actions.
- Coverage/staffing and vendor cases.

### 15.2. Decision Log

Each decision needs:

- Decision ID and timestamp.
- Related issue/evidence.
- Options considered.
- Decision: continue, hold, change, roll back, extend hypercare, or exit.
- Proposer and approver per authority.
- Conditions, scope, and next review time.
- Action owner/deadline.

### 15.3. Action Tracking

Separate exit-blocking actions, actions to finish inside hypercare, and actions movable to backlog. Every action needs a priority, owner, due date, acceptance criteria, and closure evidence. Never leave ownerless actions in meeting notes.

## 16. Hypercare Plan Template

```yaml
hypercare:
  id: HC-[service]-[release]
  service: "[service name]"
  release: "[version/change reference]"
  scope:
    environments: [production]
    regions: ["[region list]"]
    cohorts: ["[tenant/cohort] "]
    capabilities: ["[critical workflows]"]
  schedule:
    starts_at: "[UTC timestamp]"
    target_exit_at: "[UTC timestamp]"
    review_cadence: daily
    coverage_model: "[approved coverage model]"
  owners:
    hypercare_lead: "[role/team]"
    service_owner: "[role/team]"
    operations_owner: "[role/team]"
    engineering_escalation: "[team/contact reference]"
    incident_commander: "[role/schedule]"
    business_owner: "[role/team]"
  support:
    primary_on_call: "[schedule reference]"
    secondary_on_call: "[schedule reference]"
    vendor_escalation: "[support reference]"
    incident_bridge: "[channel/reference]"
  monitoring:
    dashboard: "[dashboard reference]"
    sli_slo: ["[SLI/SLO references]"]
    critical_alerts: ["[alert IDs] "]
    data_reconciliation: "[report/query reference]"
  exit_criteria:
    - "[measurable reliability criterion]"
    - "[data/business validation criterion]"
    - "[operations handoff criterion]"
  open_risks:
    - risk_id: "[risk reference]"
      owner: "[risk owner]"
      expiry: "[UTC timestamp]"
  status: planned
```

This is a reference plan template, not a mandatory schema. Replace coverage, severities, cadence, and exit thresholds with actual policy/service tier settings. Never include credentials, customer data, or sensitive personal contacts; use permission-controlled references.

## 17. Daily Hypercare Report Template

| Item | Content to record |
|---|---|
| Report window | Date, time, timezone, and release |
| Service status | Healthy/degraded/at risk and scope |
| SLIs/SLOs | Values, trends, error budget, and deviations |
| Incidents | ID, severity, impact, owner, next update |
| Defects/tickets | Priority, affected cohort, workaround, and due date |
| Data/backlog | Reconciliation, unknown transactions, queue age, and DLQ |
| Capacity/dependencies | Headroom, quotas, saturation, and provider status |
| Alerts/on-call | Missed/false pages, acknowledgement, and escalation |
| Open actions/risks | Owners, deadlines, statuses, and blockers |
| Decisions | Continue/hold/rollback/extend/exit and authority |
| Next shift | Receiver, next actions, and contacts |

## 18. Handoff Acceptance Record Template

```yaml
handover:
  service: "[service name]"
  release: "[version]"
  hypercare_id: "[reference]"
  accepted_scope:
    environments: [production]
    regions: ["[region list]"]
    capabilities: ["[capabilities] "]
  receiving_team: "[operations team]"
  service_owner: "[service owner]"
  accepted_at: "[UTC timestamp]"
  evidence:
    runbook_test: "[exercise reference]"
    alert_oncall_test: "[test reference]"
    sli_stability: "[dashboard/report reference]"
    data_reconciliation: "[report reference]"
    access_verification: "[access review reference]"
  remaining_items:
    - id: "[defect/risk/action ID]"
      priority: "[priority]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      workaround: "[approved workaround or none]"
  acceptance:
    operations_representative: "[role/identity]"
    service_owner: "[role/identity]"
    status: pending
    conditions: ["[handoff condition if any]"]
```

The handoff record must accurately reflect accepted scope and open items. Signing does not automatically transfer the risk owner's or business owner's accountability if governance specifies otherwise.

## 19. Practical Example: Hypercare for an Order-Processing Service

An `order-platform` just shifted traffic for its first tenants onto a new version. The database schema was expanded, CDC is syncing data, and new workers were enabled by cohort.

### 19.1. Day One

- Launch Lead hands over change status, version, traffic share, and decision log.
- Operations confirms dashboards, paging, runbooks, and access permissions.
- Engineering/Data Owner goes on-call per the specialist escalation schedule.
- The team monitors order creation, payment status, p95 latency, error rates, queue age, and reconciliation mismatches.
- Every traffic increase has its own gate review.

### 19.2. When an Issue Emerges

If order creation succeeds yet pending payment statuses rise:

1. Open an incident/ticket per impact and identify the cohort.
2. Inspect traces, provider responses, outbox/consumer lag, and transaction states.
3. Do not blindly retry payments while provider state is unclear.
4. Data Owner reconciles payment references and ledgers.
5. Operations follows approved runbooks; Engineering assists if code/config fixes are needed.
6. Record workarounds, customer impact, and rollout stop conditions.
7. After mitigation, verify order/payment workflows and reconciliation.

### 19.3. Exit Conditions

Exit hypercare only once migrated cohorts run stably across representative workloads, no critical incidents remain, unknown transactions are resolved or covered by a valid risk decision, alerts/on-call are verified, Operations performs representative triage/runbooks, and all open items have owners/deadlines.

## 20. Practical Example: Hypercare for an Internal Platform

An internal platform releases a portal and API to an initial user group. The workload does not require 24/7 specialist coverage yet depends on an identity provider and data warehouse.

The support model might include:

- Extended office hours during the first week.
- Existing primary on-call receiving production alerts.
- Identity/Data Platform specialists joining via escalation.
- Daily reviews of tickets, login success, API latency, and data freshness.
- Tracking user access issues and over-scoped permissions.
- Reverse-shadowing so Operations handles alerts independently, restarts stateless services, and checks pipelines.
- Exiting once core workflows stabilize, docs/access are complete, and remaining tickets move to an owned backlog.

The support level is lighter than for a critical service, yet still requires clear schedules, contacts, and exit criteria.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No start/end dates | Hypercare drags on or ends subjectively | Clear schedules, review dates, and exit criteria |
| Only the project team is on-call | Operations never learns the service | Shadow/reverse-shadow and phased ownership transfer |
| No formal on-call schedule | Alerts get missed | Primary/secondary rotations, paging, and handoffs |
| Monitoring infrastructure only | Business workflow/data issues go unnoticed | Combine technical SLIs with business indicators |
| Not tracking telemetry freshness | Stale dashboards read as healthy | Alert on ingest lag/collector heartbeats |
| Treating every ticket as an incident | Noise and poor prioritization | Classify incidents/defects/data/support requests |
| Fixing production outside change process | Causes regressions and loses audit trail | Change/incident governance and decision logs |
| Skipping data reconciliation | Mismatches/unknown transactions persist post-release | Reconciliation owners and exit gates |
| Workarounds without expiry | Temporary risks become permanent | Known-issue register, owners, and review dates |
| Not testing runbooks with recipients | Docs exist yet cannot be executed | Reverse-shadow and representative tasks |
| Exiting by calendar despite unmet criteria | Operations inherits an unstable service | Extend/reduce scope/escalate based on evidence |
| Not logging open risks/actions | Accountability lost once the project team departs | Handoff record with owners, deadlines, and authority |

## 22. ORR Checklist for Hypercare and Handover

Reviewers must verify:

1. Hypercare scope, target start/end, coverage model, and review cadence are defined.
2. Duration reflects criticality, workload cycles, migrations, and dependencies.
3. Hypercare Lead, Service Owner, Operations Owner, on-call, and specialist escalations are designated.
4. Primary/secondary coverage, timezones, response targets, and vendor contacts are operational.
5. Incident process, severities, bridge, decision log, and communication paths are agreed.
6. Dashboards cover SLIs/SLOs, capacity, dependencies, data, queues, and business workflows.
7. Alert routing, notifications, telemetry freshness, and runbooks are tested.
8. Incidents/defects/support tickets have classification, priorities, owners, and escalation.
9. Data reconciliation, unknown transactions, backlogs, and DLQs have owners/exit criteria.
10. Change policies, freeze scope, emergency changes, and rollback/roll-forward paths are clear.
11. Customer support has intake templates, known issues, and escalation contacts.
12. Runbooks, architecture, dependencies, access, and known-error docs are updated.
13. Operations has completed shadow/reverse-shadow or appropriate representative tasks.
14. Measurable exit criteria exist for reliability, data, monitoring, operations, ownership, and business.
15. Open defects/risks/actions have owners, deadlines, workarounds, and acceptance authority.
16. Handoff acceptance record captures scope, evidence, remaining items, and recipients.
17. Evidence-based processes exist to extend, scale down coverage, or conclude hypercare.

Gaps that can block hypercare exit include: missing Operations Owner or on-call schedule; critical alerts misrouting; open critical incidents/data integrity issues; receiving team unable to access runbooks/tooling; inability to handle routine tasks independently; or residual risks lacking owners/acceptance authority. If conditional transfer is necessary, document scope, mitigations, expiry, and approver.

## 23. Completion Criteria

The hypercare phase is ready to conclude when the team can demonstrate:

- The service has stabilized across representative workloads and business cycles.
- SLIs/SLOs, capacity, and dependencies stay within agreed guardrails.
- Critical incidents are resolved; remaining issues are classified, owned, and planned.
- Data, backlogs, and transactions are reconciled or covered by valid risk decisions.
- Alerts, notifications, on-call, and escalations work properly.
- The operations team has the permissions, documentation, and skills to handle routine tasks.
- Service Owner and Operations Owner confirm handover scope.
- Open risks/exceptions have risk owners, authorities, guardrails, and expiry.
- Handoff records, dashboards, runbooks, and decision logs are accessible.
- Post-hypercare support model and deep escalation paths are confirmed.

Hypercare proves its value when it concludes with an evidence-backed handover. Only when the service is stable, operations can handle standard procedures independently, remaining issues have clear owners, and post-release responsibilities are accepted by the proper authority is the service truly ready for routine operations.
