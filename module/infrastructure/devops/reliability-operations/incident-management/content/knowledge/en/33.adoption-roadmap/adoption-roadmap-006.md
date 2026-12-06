# Prioritizing Repeat Incident Reduction and Resilience Improvements

An organization can close many incidents yet still suffer the same disruption repeatedly. A service may also not avoid every failure, yet still cut impact dramatically by detecting early, isolating the right failure domain, preserving critical journeys, and recovering under control. Therefore, an improvement roadmap must tackle two parallel outcomes: reducing the probability of repeat incidents and increasing fault tolerance and recovery capability when incidents occur.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides learners in building a prioritized roadmap to reduce repeat incidents and improve resilience. Learners will establish baselines, classify recurrence, score risk, identify systemic causes, select appropriate controls, structure 30/60/90-day and quarterly phases, assign ownership, measure effectiveness, and sustain governance so improvements do not stop after a single campaign.

> **Principle:** Prioritize by demonstrable risk reduction, not by the visibility of one incident or the count of closed actions. Every initiative must link to a failure mode, owner, outcome, dependencies, cost, verification milestone, and before/after metrics. Never treat a written postmortem, a closed ticket, or a deployed control as proof that an incident will not recur.

Scores, deadlines, and thresholds in this lesson are training examples. Adjust them to match the organization's criticality, SLOs, risk appetite, regulatory obligations, capacity, and approval processes. Do not substitute illustrative formulas for formal risk acceptance decisions.

## 1. Outcomes the Roadmap Must Deliver

The roadmap should drive four outcomes:

1. **Fewer repeat incidents:** reduce incidents recurring from the same failure mode or control gap;
2. **Lower impact:** limit affected users, services, tenants, regions, and duration;
3. **Faster, safer recovery:** shorten detection/mitigation/recovery time while preserving data integrity and security;
4. **Sustained learning:** convert findings into owned changes that are deployed, tested, and re-measured.

Never optimize a single metric in isolation. For instance, lowering MTTR via hasty rollbacks that cause data loss or trigger a second incident does not improve resilience.

## 2. Distinguishing Recurrence, Repeat Symptoms, and Related Incidents

Two incidents sharing the same alert name do not necessarily share the same root cause. Classify carefully:

| Concept | Meaning | Example |
|---|---|---|
| **Repeat symptom** | Same symptom, potentially different causes | Checkout 5xx caused by DB pool once, payment provider another time |
| **Recurring failure mode** | Same failure mechanism appearing repeatedly | Worker pool exhaustion caused by dependency timeouts |
| **Related incidents** | Incidents sharing a dependency, control gap, or change | Multiple services affected by a DNS provider |
| **Reopened incident** | Incident reopened because resolution criteria were not truly met | Errors drop temporarily then rise again |
| **Repeat after mitigation** | Incident returns after prior action was applied | Queue backlog recurs because only worker count increased without fixing producer bursts |

Group incidents together only when evidence exists of shared failure modes or contributing conditions. If uncertain, mark as related/possible recurrence and maintain a confidence level.

## 3. Establishing a Baseline Before Choosing Work

You cannot prioritize well without knowing which issues are common, cause high damage, or are trending worse.

Collect at least a window representative of seasonality and workload shifts:

- Incident counts by service, severity, type, and failure mode;
- Repeat incident counts over 30/90/180-day windows;
- User/customer impact, affected requests, tenants, and regions;
- Detection, acknowledgement, mitigation, recovery, and resolution durations;
- SLO/error budget burn and degraded duration;
- Data integrity/security impact;
- Reopen rate and mitigation failure rate;
- Postmortem findings, action backlog, and overdue actions;
- Change/deployment correlations;
- Coverage of alerts, runbooks, rollbacks, isolation, and recovery tests.

Include appropriate denominators. For example, incidents per million requests is more useful than comparing raw incident counts between services with different traffic volumes.

## 4. Standardizing Incident Taxonomy and Data

A taxonomy may include:

- Failure domain: application, database, network, identity, provider, queue, region;
- Failure mode: saturation, timeout, capacity exhaustion, data inconsistency, bad config, deploy regression;
- Trigger: traffic spike, change, dependency outage, certificate expiry, human/system interaction;
- Impact: availability, latency, correctness, confidentiality, integrity;
- Detection: alert, customer report, support, synthetic, partner;
- Mitigation: rollback, isolation, failover, load shedding, read-only, manual workaround;
- Recovery: restore, reconciliation, replay, forward fix;
- Contributing conditions: missing guardrail, stale runbook, unclear ownership, insufficient capacity.

Keep the taxonomy stable enough for longitudinal comparison while allowing extra details. Never force an incident into a single category if multiple failure domains are involved.

### 4.1. Data Quality

Before computing recurrence, check:

- Are Incident IDs unique;
- Are duplicate tickets linked rather than double-counted;
- Do severities and timestamps share consistent definitions;
- Does root cause distinguish confirmed from suspected;
- Does impact include denominators and sources;
- Do related incident links include rationale;
- Are incidents with undetermined causes retained in the dataset.

Never exclude incidents with unknown root causes from the baseline; flag uncertainty to avoid making metrics look artificially healthy.

## 5. Analyzing Trends and Repeat Issue Clusters

Group incidents by failure mode, service, dependency, and contributing condition. Weigh both frequency and impact severity.

Questions to answer:

- Which failure modes recur most frequently?
- Which failure modes are rare yet carry high impact?
- Which incidents cause the most degraded user-minutes?
- Do specific services or dependencies trigger cascading failures?
- Do groups of incidents follow the same type of change?
- Which mitigations only make symptoms disappear temporarily?
- Which findings appear repeatedly in postmortems?
- Which actions are overdue or closed without improving metrics?

A Pareto chart can highlight clusters contributing the most incidents or impact, yet rare failure modes with severe consequences must not be overlooked.

## 6. Defining a Risk Score to Support Prioritization

A 1–5 scale across five dimensions can be used:

| Dimension | 1 — Low | 3 — Medium | 5 — Very High |
|---|---|---|---|
| **Impact** | Minor impact, easy workaround | One journey/service degraded | Critical journey, data/security, or multiple services affected |
| **Recurrence** | Rare, no repeats | Repeated a few times in period | Frequent repeats or recurs post-mitigation |
| **Exposure** | Narrow scope, bounded blast radius | Multiple cohorts or one region | Multiple regions/tenants or critical dependency |
| **Detection gap** | Early detection, clear scope | Delayed or alerts lack context | Late detection, customer reports first, no useful signal |
| **Recovery gap** | Fast recovery, tested path | Needs coordination or workaround | No tested recovery path, breaches RTO/RPO, or prolonged risk |

Illustrative formula:

```text
Risk Priority Score =
  0.30 × Impact
+ 0.25 × Recurrence
+ 0.15 × Exposure
+ 0.15 × Detection Gap
+ 0.15 × Recovery Gap

Each dimension ranges from 1–5, so the total score also falls between 1–5.
```

The formula structures comparison without creating false scientific precision. Store every dimension and rationale, not just the total score.

### 6.1. Hard Gates Override Scores

Never let weighted scores deprioritize certain risks. Escalate directly to high-priority review when there is:

- Data loss/corruption or unverified integrity;
- Security/privacy exposure;
- Critical service lacking a recovery path;
- Mandatory regulatory/legal obligations or deadlines;
- Risk exceeding approved risk appetite;
- Incident likely to spread or cause safety impact.

Hard gates mandate review; risk acceptance still belongs to the designated authority.

## 7. Adding Confidence and Effort to Investment Decisions

Risk scores answer "how big is the risk?"—not "is the solution guaranteed effective?" or "how much effort does it take?"

For each initiative, also record:

- **Evidence confidence:** high/medium/low;
- **Expected risk reduction:** projected reduction in recurrence/impact;
- **Effort:** engineering, operations, security, data, and support capacity;
- **Time to benefit:** when the control takes effect;
- **Dependencies:** platform, vendor, architecture, policy, or funding;
- **Reversibility:** ability to roll back the initiative;
- **Residual risk:** risk remaining after completion.

Prioritize initiatives with high risk reduction, solid evidence, and realistic delivery feasibility. For high-risk initiatives with low confidence, prioritize a short discovery/spike to gather evidence before major investment.

## 8. Moving From Incidents to Systemic Causes

Postmortems must uncover the systemic conditions that made an incident possible and hard to detect or recover from. Avoid stopping at descriptions like "operator ran the wrong command" or "developer forgot to check."

Cause classes to examine:

- Architecture: coupling, single points of failure, shared bottlenecks;
- Capacity: headroom, quotas, connection/worker limits;
- Change safety: canaries, compatibility, rollback readiness;
- Observability: missing SLIs, stale telemetry, poor correlation;
- Automation: retry storms, unsafe defaults, overly broad permissions;
- Process: unclear ownership, escalation, approvals, handoffs;
- Data: idempotency, reconciliation, backup/restore;
- People/coverage: training, fatigue, skill gaps, on-call design;
- External dependencies: provider limits, failover contracts, escalation paths.

One incident can have multiple contributing factors. Record both detection gaps and recovery gaps, not solely the initial trigger.

## 9. Selecting Controls Matched to the Failure Mode

Not every repeat incident calls for another alert or another human reviewer.

| Control Type | When Appropriate | Example |
|---|---|---|
| **Prevention** | Can eliminate the failure condition | Schema compatibility, validation, capacity guardrails |
| **Early detection** | Failure hard to prevent completely, but early signals exist | SLI alerts, synthetic journeys, anomaly detection |
| **Containment** | Must limit blast radius | Bulkheads, tenant isolation, canary pauses |
| **Safe degradation** | Preserve critical journeys when dependencies fail | Read-only modes, feature fallbacks, load shedding |
| **Recovery** | Need controlled recovery | Tested rollbacks, restores, reconciliation |
| **Coordination** | Slow handling due to roles/processes | IC coverage, handoffs, escalations, runbooks |
| **Learning** | Gaps recur because actions are untracked | Corrective action governance, game days |

Choose controls based on mechanism and evidence. A new alert does not fix connection-pool exhaustion; raising pool limits does not solve leaks or unbounded concurrency.

## 10. Framing Initiatives by Outcome, Not Activity

An initiative must describe the desired system change and acceptance evidence.

Insufficient example: "Improve checkout monitoring."

Better example: "Detect connection-pool saturation before checkout 5xx breaches SLO, using per-version pool acquisition wait metrics and an alert linked to a runbook; verify via load test and game day."

Every initiative needs:

- Problem/failure mode;
- Baseline;
- Target outcome;
- Control/change;
- Owner and contributors;
- Effort/cost;
- Dependencies;
- Milestones;
- Acceptance criteria;
- Measurement window;
- Residual risk;
- Rollback/exit plan.

## 11. Ranking the Portfolio

After risk scores and hard gates, use these criteria to sequence work:

1. Expected risk reduction;
2. Evidence confidence;
3. Time to benefit;
4. Effort/cost and available capacity;
5. Dependencies/blockers;
6. Reuse across services;
7. Reversibility and operational burden;
8. Alignment with SLO/business/regulatory priorities.

Never add vague "strategic" points to justify a pet project. If priority shifts due to leadership commitment or deadlines, document the rationale explicitly.

### 11.1. Distinguishing Quick Wins From Foundational Work

Quick wins reduce risk early but must not consume all capacity. Foundational work—such as telemetry contracts, service ownership, recovery automation, and platform isolation—takes longer yet reduces risk across many services.

Allocate capacity to both immediate risk reduction and structural improvements. Avoid a roadmap full of easy-to-close tickets that leave underlying failure modes intact.

## 12. Example: Scoring a Failure Mode

Suppose checkout suffers recurring connection-pool exhaustion:

| Dimension | Score | Rationale |
|---|---:|---|
| Impact | 4 | Critical checkout journey is degraded |
| Recurrence | 5 | Recurred three times in 90 days |
| Exposure | 3 | Single region yet multiple tenants |
| Detection gap | 4 | Pool wait lacks useful alerting |
| Recovery gap | 3 | Rollback exists, but config compatibility untested |

Calculation:

```text
0.30×4 + 0.25×5 + 0.15×3 + 0.15×4 + 0.15×3
= 1.20 + 1.25 + 0.45 + 0.60 + 0.45
= 3.95 / 5
```

A score of 3.95 indicates high review priority. Initiatives might include a pool saturation SLI, bounded concurrency, load testing, config validation, canary guardrails, and tested rollbacks. Verify whether the recurring symptom stems from one cause or multiple contributing factors before picking a permanent fix.

## 13. Building a Backlog From Postmortems and Operational Signals

Initiative sources go beyond postmortems:

- Incident recurrence clusters;
- SLO/error budget burn;
- Alert noise and missed detections;
- Runbook gaps;
- Game-day findings;
- Change failure/rollback metrics;
- Capacity forecasts;
- Dependency/provider reviews;
- Security/data risk assessments;
- Customer/support feedback;
- Audit and compliance findings;
- Near misses and controlled failure tests.

Every finding must link back to incident/evidence or a risk assessment. Merge duplicate actions into one initiative with a shared outcome while preserving backward links for traceability.

## 14. Designing a 30/60/90-Day Roadmap

### Days 0–30: Stabilize and Eliminate Urgent Risks

Goal: understand the baseline, close dangerous gaps, and quickly reduce recurrence.

- Standardize incident taxonomy and link recurring failure modes;
- Confirm ownership/on-call/escalation for critical services;
- Address hard-gate risks: data/security/recovery gaps;
- Add missing alerts for critical SLIs and saturation;
- Fix stale runbooks or missing stop conditions;
- Define temporary mitigations, owners, and expiries;
- Pick 3–5 initiatives with high risk reduction and low dependencies;
- Establish baseline dashboards and review cadence.

Deliverables: prioritized risk register, incident baseline, top recurring clusters, critical runbook fixes, and owner-approved roadmap.

### Days 31–60: Address Systemic Causes

Goal: transition from workarounds to durable controls.

- Fix architecture/capacity/config causes of recurrence;
- Add canary/progressive rollouts and compatibility checks;
- Isolate failure domains via bulkheads/circuit breakers/quotas;
- Design graceful degradation for critical journeys;
- Test rollback/restore/reconciliation;
- Improve structured logs, traces, and SLI coverage;
- Train ICs, scribes, service owners, and operations;
- Run tabletops/game days for priority failure modes.

Deliverables: permanent fixes, control tests, runbook/monitoring updates, exercise evidence, and action tracking.

### Days 61–90: Automate and Verify Resilience

Goal: reduce manual toil and prove controls work.

- Automate guardrails, safe rollbacks, and bounded remediation;
- Apply approval policies to mutating automation;
- Verify failovers, recovery, and data reconciliation;
- Measure recurrence and user impact after permanent fixes;
- Verify corrective actions via retesting;
- Review residual risks and accept/mitigate per authority;
- Hand controls over into service ownership and release processes.

Deliverables: verified resilience controls, automation audits, updated SLOs/alerts, residual risk decisions, and next-quarter roadmap.

## 15. Quarterly Roadmap: From Project to Operating Capability

After 90 days, maintain a quarterly cycle:

| Phase | Focus | Outcome |
|---|---|---|
| Q1 | Baseline, taxonomy, hardening critical gaps | Visibility into risk and reduced urgent exposure |
| Q2 | Systemic fixes, dependency isolation, recovery tests | Lower failure recurrence and blast radius |
| Q3 | Automation, resilience/game days, adoption | Controls validated and regularly exercised |
| Q4 | Optimize, retire temporary controls, refresh priorities | Reduced operational debt, refreshed risk-based roadmap |

This is a reference framework. Never force every service onto the same timeline when criticality, architecture, or regulatory deadlines differ.

## 16. Selecting Pilot Services and Scaling

Start with a few services that have strong ownership, incident history, and measurability. Pilots should represent key failure modes while offering a safe enough environment for testing.

Pilot selection criteria:

- User/business criticality;
- Recurring incident volume/impact;
- Data/security/recovery risk;
- Owner and team capacity;
- Telemetry quality;
- Dependency complexity;
- Ability to test in staging/sandbox;
- Reuse potential for other services.

Post-pilot, document which controls are reusable, which are domain-dependent, and what operational overhead emerged. Never replicate a control solely because it worked in a different architecture.

## 17. Ownership and Governance

A reference responsibility model:

| Role | Responsibilities |
|---|---|
| Executive sponsor | Sponsors objectives, capacity, and risk decisions exceeding lower authority |
| Reliability/Incident program owner | Manages portfolio, baselines, governance, and reporting |
| Service owner | Accountable for service reliability outcomes |
| Technical lead | Designs/implements controls and technical validation |
| Operations/on-call lead | Runbooks, monitoring, coverage, and operational adoption |
| Security/Data owner | Reviews controls for security, privacy, and data integrity |
| Product/Business owner | Defines critical journeys and impact tolerances |
| Finance/Platform owner | Capacity, shared platform investment, and cost |
| Risk authority | Accepts residual risk per policy |

Each initiative has one accountable owner. Many contributors may participate, but never diffuse ownership until nobody is accountable for results.

## 18. Capacity, Dependencies, and Funding

The roadmap must reflect realistic capacity:

- Engineering/operations effort;
- On-call load and support capacity;
- Platform/vendor dependencies;
- Maintenance windows/change freezes;
- Data migration/recovery constraints;
- Security/privacy/legal reviews;
- Training and time allocated for exercises;
- Licensing/infra costs;
- Opportunity costs and deferred work.

If an initiative lacks capacity or a dependency owner, mark it blocked and specify the decision required. Never label everything "committed" just to make a roadmap look complete.

### 18.1. Reserve Capacity for Incident Learning

Reserve planned capacity for recurring-risk reduction and postmortem actions. If feature delivery consumes 100% of capacity, corrective actions will pile up and recurrence will continue.

Reserve ratios should be decided by the organization based on incident load, risk, and team capacity—never impose one fixed percentage on every team.

## 19. Measuring Results and Avoiding Vanity Metrics

Metrics should tie to outcomes:

| Metric | What It Shows | Pitfall to Avoid |
|---|---|---|
| Repeat incident rate | Share of incidents from known failure modes | Requires consistent taxonomy and denominator |
| Recurrence interval | Time between repeat occurrences | Requires accurate failure-mode grouping |
| Customer impact minutes | Duration × affected users | Requires clear impact definition/estimation |
| SLO burn | Error budget consumption | Does not replace data/security impact |
| MTTD/MTTA/MTTM/MTTR | Duration of response phases | Define start/end timestamps consistently |
| Mitigation effectiveness | Share of mitigations actually reducing symptoms | Separate applied from effective |
| Reopen rate | Incidents reopened after resolution | Examine resolution criteria |
| Corrective action verification | Actions retested and proven | Never count mere ticket closure |
| Resilience test coverage | Critical failure modes exercised | Test pass counts mislead if scope is narrow |
| Runbook freshness | Runbooks reviewed/tested and still valid | Review dates do not replace functional tests |
| Residual risk age | How long unaddressed risks persist | Requires authority and expiry |
| Change failure rate | Changes causing incidents/rollbacks | Classify by severity and exposure |

Always segment by service, severity, failure mode, and workload. A service whose traffic doubles may see higher incident counts yet a lower incident rate; raw counts are insufficient.

## 20. Using SLOs and Error Budgets to Adjust Priorities

SLOs define required reliability. Error budget burn helps signal when to slow feature delivery temporarily to address reliability risks.

A reference workflow:

1. Review SLOs and error budgets by critical journey;
2. Identify services burning fast or breaching frequently;
3. Link burn to failure modes and incidents;
4. Select initiatives reducing the corresponding risks;
5. Define guardrails when budgets run low;
6. Monitor effectiveness post-change;
7. Relax guardrails only when evidence and authority permit.

Never use availability SLOs to ignore data correctness, security, or privacy. Those dimensions require dedicated controls and risk indicators.

## 21. Governance Cadence

| Cadence | Meeting/Review | Output |
|---|---|---|
| Weekly | Service reliability review | Top risks, incident trends, blocked actions |
| Biweekly | Initiative delivery review | Milestones, dependencies, scope changes |
| Monthly | Reliability steering | Portfolio reprioritization, capacity/risk decisions |
| Quarterly | Roadmap and resilience review | Outcomes, residual risk, next-quarter priorities |
| After major incidents | Postmortem/action review | Findings, owners, verified corrective actions |
| After game days | Exercise/AAR review | Capability gaps and retest plan |

Keep meetings short and decision-oriented. If no decision is needed, use an async report. Every review must record decisions, owners, and due dates/checkpoints.

## 22. Managing the Corrective Action Backlog

A strong action backlog distinguishes:

- Immediate containment;
- Permanent corrective actions;
- Preventive controls;
- Detection improvements;
- Recovery improvements;
- Documentation/training;
- Accepted residual risks.

Each item needs severity/risk, source incident, owner, due date, dependencies, effort, acceptance criteria, verification evidence, and status. Statuses may include: Proposed, Triaged, Approved, In Progress, Blocked, Implemented, Verified, Deferred, or Risk Accepted.

Never close items solely when code or docs finish. Transition to Verified only once tests, metrics, or exercises confirm the outcome. If deferred, log authority, rationale, expiry, and review date.

## 23. Managing Temporary Mitigations and Operational Debt

Temporary mitigations reduce immediate impact yet introduce new costs and risks:

- Feature flags left disabled indefinitely;
- Traffic throttling reducing capacity;
- Temporary retry limits;
- Manual reconciliations;
- Extra alerts/noisy dashboards;
- Break-glass access left open;
- Unupdated runbook workarounds.

Every mitigation needs an owner, scope, state, side effects, expiry/review date, permanent fix, and rollback/removal plan. The roadmap must include initiatives to retire temporary controls so workarounds do not harden into permanent architecture.

## 24. Change Management and Adoption

Resilience controls have value only when embedded into daily workflows:

- Change templates require risk/rollback plans;
- Release pipelines enforce canary guardrails;
- Service catalogs hold owners/on-call/escalation;
- Runbooks are linked directly from alerts;
- Postmortems generate tracked corrective actions;
- Game-day findings feed the roadmap;
- Deployment checklists verify SLIs/telemetry;
- Automation uses approvals/least privilege;
- Onboarding teaches roles, tools, and handoffs;
- Periodic service reviews examine recurrence and residual risk.

Adoption requires training, communication, and feedback. Ask operations teams whether controls are usable during incidents or merely add friction. Adjust based on exercise and incident evidence.

## 25. Example Roadmap for Recurring Checkout Connection-Pool Exhaustion

### 25.1. Problem Statement

Over 90 days, checkout suffered three incidents involving connection-pool exhaustion, occurring after rollouts or traffic bursts. Pool wait rose before 5xx errors surged; current alerts focus on CPU and fail to alert on pool acquisition wait.

### 25.2. Initiative Portfolio

| Priority | Initiative | Outcome | Owner Role | Horizon |
|---|---|---|---|---|
| P0 | Alert on pool wait and saturation by version | Detect before user-facing errors | Observability owner | Days 0–30 |
| P0 | Guardrail pausing canary when pool wait breaches threshold | Reduce blast radius | Release/platform owner | Days 0–30 |
| P1 | Load test concurrency and connection budgets | Determine safe capacity | Service technical lead | Days 31–60 |
| P1 | Bounded concurrency and bulkheads for DB work | Prevent cascading pool exhaustion | Checkout owner | Days 31–60 |
| P1 | Tested config rollback/compatibility | Fast, safe recovery | Service + DBA | Days 31–60 |
| P2 | Automated remediation with approvals/guardrails | Reduce manual toil | Platform automation owner | Days 61–90 |
| P2 | Game day for dependency timeouts/pool exhaustion | Verify response/recovery | Incident program owner | Days 61–90 |

### 25.3. Acceptance Criteria

- Pool wait metric has accurate histograms, labels, and dashboards;
- Alert has scope/version, runbook, and owner;
- Canary pause tested in staging with approved thresholds;
- Load test proves concurrency limits stay within connection budget;
- Rollback configs pass compatibility and validation checks;
- Game day confirms IC, scribe, escalation, and mitigation;
- Repeat incident rate and customer impact reviewed after 1–2 quarters.

Never declare success simply because incidents dropped during one low-traffic month. Compare the same failure mode, exposure, and workload, and verify that controls trigger properly when tested.

## 26. Sample Risk and Initiative Register

```yaml
portfolio: incident-reliability-roadmap
review_period: quarterly

risk_items:
  - risk_id: RISK-CHK-001
    service: checkout-api
    failure_mode: database_connection_pool_exhaustion
    recurrence_window_days: 90
    incident_refs:
      - INC-EX-101
      - INC-EX-114
      - INC-EX-127
    scores:
      impact: 4
      recurrence: 5
      exposure: 3
      detection_gap: 4
      recovery_gap: 3
    weighted_score: 3.95
    confidence: high
    hard_gate: false
    accountable_owner: checkout-service-owner

initiatives:
  - initiative_id: INIT-OBS-001
    risk_ref: RISK-CHK-001
    outcome: detect_pool_saturation_before_checkout_errors
    owner_role: observability-owner
    priority: P0
    horizon: days_0_30
    status: proposed
    acceptance:
      - pool_wait_histogram_available
      - alert_has_runbook_and_owner
      - staging_trigger_test_passed
    measure:
      - time_to_detect
      - pool_wait_before_user_error
    dependencies:
      - metric_instrumentation
```

This is a reference structure. Use schemas, statuses, and naming conventions approved by the organization; never put simulated IDs into production records.

## 27. Sample One-Page Roadmap

```markdown
# Incident Reliability Adoption Roadmap

- Service/portfolio:
- Sponsor:
- Accountable owner:
- Baseline period:
- Last review:
- Next review:

## Outcomes
- Reduce repeat failure modes:
- Reduce user/customer impact:
- Improve safe recovery:
- Improve detection/coordination:

## Top risks
| Risk/failure mode | Score/hard gate | Evidence/confidence | Owner |
|---|---|---|---|

## Initiatives
| Priority | Initiative/outcome | Owner | Horizon | Effort | Dependency | Acceptance |
|---|---|---|---|---|---|---|

## Measures
- Baseline:
- Target:
- Measurement window:
- Segmentation:
- Data source:

## Decisions and residual risks
- Approved:
- Deferred:
- Risk accepted by:
- Expiry/review:
- Escalations:

## Governance
- Weekly review:
- Monthly steering:
- Quarterly replan:
```

## 28. Pre-Approval Roadmap Checklist

- [ ] Baseline specifies period, denominator, severity, and source;
- [ ] Incident taxonomy distinguishes symptoms from failure modes;
- [ ] Recurrence clusters include evidence and confidence;
- [ ] Hard-gate risks are escalated for review;
- [ ] Risk scores include per-dimension rationale;
- [ ] Effort, dependencies, and time-to-benefit are estimated;
- [ ] Initiatives describe outcomes, not just activities;
- [ ] Every initiative has an accountable owner;
- [ ] Acceptance criteria and verification methods are concrete;
- [ ] Roadmap balances prevention, detection, containment, and recovery;
- [ ] Capacity is reserved for corrective actions and resilience work;
- [ ] SLOs/error budgets are used alongside data/security risks;
- [ ] Temporary mitigations have expiry/removal plans;
- [ ] Governance cadence and decision authority are clear;
- [ ] Metrics specify denominators, segmentation, and review windows;
- [ ] Pilots are measurable with clear expansion conditions;
- [ ] Deferred/accepted risks include authority, rationale, and expiry;
- [ ] Results are retested via incidents, tests, or game days.

**Key Takeaway:** A good roadmap starts from incident evidence and comparable risk, then selects controls addressing the exact failure mode. Prioritize hard-gate risks, recurring high-impact failures, and gaps delaying detection or recovery. Break work into phases with owners, dependencies, acceptance criteria, and measurement windows; maintain reviews to prove recurrence and impact actually fell rather than merely counting closed actions.
