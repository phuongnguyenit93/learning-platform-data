# Post-go-live risk closure

In the **Projects and products** chapter, post-go-live risk closure is the process of reviewing, verifying, and deciding the final status of risks logged during a project or product development once the solution enters production. The objective is to ensure risks have been properly addressed, remaining risks have an operational owner, controls, and clear monitoring mechanisms, and records accurately reflect reality.

Within the **SECURITY_GOVERNANCE_RISK** module, post-go-live risk closure links project governance, product governance, change management, operational management, and information security risk governance. Go-live is a state transition milestone for a solution, not an automatic eraser of identified risks. A risk may be closed when its root cause is eliminated or conditions no longer exist with verification evidence; transferred to operations if ongoing oversight is needed; or kept under time-bound acceptance per proper authority. Decisions must rest on agreed criteria, clear accountability, and full traceability.

## 1. What is post-go-live risk closure?

**Go-live** is the moment a system, product, feature, or service enters live production to serve users or business operations. Post-go-live, projects usually enter stabilization, handover, and closure; products continue through operations, maintenance, and ongoing lifecycle evolution.

**Post-go-live risk closure** is the process of inspecting each risk in the project or product risk register, evaluating treatment results, verifying evidence, and recording a decision: close, transfer, continue monitoring, conditionally accept, or reopen.

This activity answers:
- Does the original risk persist after deployment?
- Were treatment measures fully deployed and verified effective?
- Does evidence show risk dropped to target levels?
- Must residual risk move into the operational or product risk register?
- Who takes accountability for monitoring once the project team disbands?
- Which conditions, deadlines, or triggers require re-evaluation?
- Who holds authority to approve closure or residual risk acceptance?

Closing a risk is an evidence-backed governance decision. Updating a status field in a project tool is merely recording a verified determination.

## 2. Why review risks after go-live?

During projects, risks are typically identified at design, build, test, or release prep. Some safeguards can only be fully assessed once running in live production. Other risks surface only under real users, live data, actual load, or operational dependencies.

Post-go-live reviews help:
1. Confirm pre-release mitigation actions completed.
2. Spot emerging risks or severity shifts in live operations.
3. Verify technical controls and workflows functioning in production.
4. Transition accountability to the right operations, product, or business owners.
5. Prevent losing track of risks when projects close or staff rotate.
6. Ensure exceptions, technical debt, and open actions carry clear plans.
7. Supply inputs for post-implementation reviews, audits, and product improvements.
8. Keep the enterprise risk register aligned with actual risk levels.

Skipping this step lets project teams mark every risk "Closed" at project wrap-up while flaws, excess privileges, missing monitoring, or vendor dependencies endure. The organization then loses visibility and clear ownership over follow-up work.

## 3. Distinguishing risk, issue, action, and decision

Differentiate these items so risks are not prematurely closed merely because an event was resolved or a ticket finished.

| Object | Meaning | Example |
|---|---|---|
| Risk | Uncertain event that could impact future objectives | Privileged accounts could be abused due to missing MFA |
| Issue | Problem that has occurred or currently exists | A production account currently lacks MFA |
| Action | Concrete task to address a risk or issue | Enable MFA, revoke unneeded access, and re-verify |
| Decision | Authorized choice on handling approach | Temporarily accept risk until vendor supports MFA |
| Control | Mechanism reducing likelihood or impact | MFA policy, PAM, and periodic access reviews |
| Evidence | Info proving status or effectiveness | IAM configs, auth logs, and verification minutes |

Fixing an issue may lower a risk without erasing it. For instance, a misconfigured account was fixed, yet misconfiguration risk persists if provisioning and monitoring processes remain weak.

## 4. Distinguishing closure, transfer, and risk acceptance

Three decisions are frequently confused:

| Decision | When appropriate | Post-decision status |
|---|---|---|
| Closed | Risk conditions no longer exist or are mitigated to closure criteria with verification evidence | Risk is closed, history retained |
| Transferred / Handover | Risk persists and requires ongoing management in operations or product lifecycles | Risk created/updated in operational register with owner and tracking schedule |
| Accepted | Residual risk accepted by authorized role within allowed appetite | Risk remains tracked under conditions and expiration; does not auto-become Closed |

Transferring does not mean tossing responsibility over the fence and wiping project records. Require a named recipient, confirmation, operational risk ID, and cross-links between both registers.

Risk acceptance also does not mean the risk vanished. If durations, conditions, or compensating measures apply, track them until re-assessment. Internal acceptance never supersedes mandatory legal or contractual obligations.

## 5. Common post-go-live risk categories

For technology and information security projects and products, common categories include:

| Category | Example post-go-live risk |
|---|---|
| Identity and access | Unreviewed privileged accounts, service accounts, or vendor access |
| Vulnerability and patching | Open flaws, undeployed patches, or unverified fixes |
| Secure configuration | Production configs drifting from approved baselines |
| Data protection | Sensitive data written to logs or kept past retention windows |
| Privacy | Live data flows or purposes diverging from pre-launch assessments |
| Logging and monitoring | Incomplete log sources, unhandled alerts, or unstaffed shifts |
| Incident response | Untested runbooks, contacts, or coordination mechanisms |
| Backup and recovery | Backups running without verified restores meeting targets |
| Availability and capacity | Live load exceeding forecasts, single points of failure, or lacking redundancy |
| Third-party dependency | Incomplete due diligence on vendors or subcontractors |
| Change and release | Unstable hotfix, rollback, or change-approval workflows |
| Compliance | Unmapped obligations or missing compliance evidence |
| Operational readiness | Lacking docs, operational access, staffing, or training |
| Technical debt | Lingering interim workarounds or outdated components |

This checklist supports reviews without replacing tailored risk assessments. Phrase each risk by cause, event, and consequence to define controls and closure criteria.

## 6. Prerequisites prior to closing a risk

Before considering closure, verify general prerequisites:
- Risk statement and original scope are clearly written.
- Risk owner and treatment assignees are identified.
- Treatment actions completed or replaced by valid alternative decisions.
- Related controls deployed in the right environment and scope.
- Evidence includes source, timestamp, version, and verification outcome.
- Residual risk has been re-evaluated.
- Acceptance and closure criteria are met.
- No mandatory actions or unresolved dependencies remain.
- Operational stakeholders notified if the risk still affects post-go-live phases.
- Risk Register, issue log, change records, and related files are updated.

Not every risk requires identical evidence types. Verification rigor must match risk severity, control type, obligations, and project goals. Critical risks or key controls warrant appropriate independent reviewers.

## 7. Setting closure criteria early

Closure criteria should be agreed upon when logging a risk or approving treatment plans, rather than waiting until project wrap-up.

Good criteria must:
- Be verifiable via evidence.
- Specify target systems, data, users, or environments.
- Define expected outcomes.
- State observation windows or cycle counts if needed.
- Name verifiers and approvers.
- Distinguish closure criteria from handover criteria.
- Define reopen conditions if triggers fire.

For example, the risk "privileged access logs insufficiently monitored" could define closure criteria:
1. All in-scope production systems ship logs to SIEM.
2. Required privileged events are collected and time-synced.
3. Alert rules tested using approved simulated events.
4. SOC confirms alert receipt and holds handling runbooks.
5. Evidence of log source checks and test outcomes archived.
6. Security owner and operations owner sign off handover.

Merely enabling SIEM connectivity without testing ingestion and alerts fails criteria.

## 8. Post-go-live risk closure workflow

A workflow can proceed through these steps:

~~~mermaid
flowchart TD
    A["Compile project/product risk list"] --> B["Post-go-live review"]
    B --> C["Verify actions and evidence"]
    C --> D["Re-assess residual risk"]
    D --> E{"Meets closure criteria?"}
    E -->|Yes| F["Reviewer verifies and approves closure"]
    E -->|No, needs BAU| G["Transfer risk to operations"]
    E -->|No, needs acceptance| H["Submit risk acceptance for approval"]
    E -->|No, needs further action| I["Open actions and remediation plan"]
    F --> J["Update register and keep audit trail"]
    G --> J
    H --> J
    I --> J
    J --> K["Monitor triggers and post-implementation review"]
~~~

### Step 1: Finalize risk list

Gather risks from Project/Product Risk Registers, security assessments, threat models, privacy reviews, pen tests, vulnerability registers, issue logs, change logs, and delivery decisions.

Inspect IDs, statements, owners, statuses, actions, and links. Deduplicate records only after verifying relationships and preserving history.

### Step 2: Define review scope

Clarify which release went live, environments, business units, user cohorts, data, and observation periods. For phased rollouts, note completed waves versus out-of-scope waves.

### Step 3: Reconcile actions against reality

Check whether each action finished, remains open, slipped, or changed. A closed ticket alone does not prove results; inspect live configs, workflows, or operations.

### Step 4: Collect and verify evidence

Assess source, timeframe, scope, completeness, and traceability. For automated controls, check configs and logs; for manual controls, inspect execution logs and sign-offs; for vendor-reliant controls, review appropriately scoped reports and evidence.

### Step 5: Re-assess risk

Evaluate post-launch threats, flaws, likelihood, impact, and control effectiveness. Update inherent risk if context shifted, and compute residual risk per organizational methodology.

### Step 6: Choose a decision

Select close, transfer, conditional acceptance, continued treatment, or reopen. Record rationale, decision-maker, date, and conditions.

### Step 7: Hand over to operations or product owner

For lingering risks, confirm receiving person, target register, SLAs or deadlines, resources, compensating controls, and review schedules. Recipients must confirm understanding of duties.

### Step 8: Approve and update records

Reviewers verify criteria and evidence. Authorized approvers sign off per risk level. Update registers, linked tickets, change records, and handover files.

### Step 9: Post-decision monitoring

Track triggers, acceptance expirations, operational actions, and risk-increasing events. If conditions shift, reopen the risk or log a linked new risk.

## 9. Re-assessing residual risk post-deployment

Residual risk is remaining risk after deployed controls. Go-live can shift both likelihood and impact: new systems may retire old risks while creating fresh attack surfaces, data, and dependencies.

When re-assessing, inspect:
- Are controls genuinely operating in production?
- Does evidence cover sufficient scope and duration?
- Has the threat landscape or exposure shifted?
- Did telemetry, incidents, or user feedback surface new issues?
- Were vendor dependencies or manual configs overlooked?
- Are compensating measures effective and owned?
- Does residual risk stay within appetite and limits?

For example, pre-launch pen testing found zero critical flaws. Post-launch, logs reveal an admin endpoint accessed from a broader IP range than designed. Re-evaluate unauthorized access risk using live evidence; pre-launch tests cannot justify closing the risk.

## 10. When to close a risk?

Closure applies when one or more conditions are verified:
- Root cause or risk condition is eliminated.
- Linked asset, service, or activity is decommissioned and verified shut down.
- New controls deployed and proven effective against criteria.
- Risk statement became obsolete due to context shifts, with controlled retirement linked to replacement records.
- Duplicate risk merged into a canonical record preserving links and history.

Never close a risk solely because:
- Project budget ran out or vendor contracts ended.
- The project team disbanded.
- A Jira/tracking ticket moved to Done.
- The risk owner left the company.
- Risk was listed in acceptance minutes without proper authority.
- No incident occurred over a brief window.
- Risk was tossed to operations without a confirmed recipient.
- Dashboards need lower open-risk counts.

## 11. When must a risk transfer to operations?

Transferring fits when risks persist post-go-live and require ongoing management as part of routine operations or product lifecycles.

Examples:
- Flaws carrying compensating measures and scheduled operational patching.
- Vendor accounts needing quarterly access reviews.
- SIEM alerts needing continuous monitoring.
- Capacity risks tracked against live load.
- Cloud vendors posing dependency risks needing periodic assurance reviews.
- Approved temporary technical debt needing roadmap remediation.
- Data permissions requiring reviews upon staff turnover.

Minimum handover record:
- Original Risk ID and Operational Risk ID.
- Risk statement, cause, and consequence.
- Scope of systems, products, data, and environments.
- Inherent and residual ratings.
- Current controls and compensating measures.
- Open actions, assignees, and deadlines.
- New risk owner and control owner.
- Triggers, KRIs, alert thresholds, and review schedules.
- Linked acceptance conditions or approvals.
- Evidence, ticket links, and handover decision.

Require recipient confirmation. Without a confirmed owner or target register, handover is incomplete and requires escalation.

## 12. Managing post-go-live risk acceptance

Residual risks may sometimes defy immediate resolution due to vendor dependencies, technical limits, or release schedules. Organizations may consider acceptance if rules and contracts allow, risk sits within authority, and monitoring exists.

An acceptance record requires:
- Risk ID and risk statement.
- Inherent and residual risk levels.
- Why immediate mitigation is infeasible.
- Alternatives evaluated.
- Impacts and affected groups.
- Compensating measures.
- Accountable owner.
- Approving tier and decision date.
- Expiration or re-review date.
- Conditions invalidating the decision.
- Long-term mitigation plan.

Risk acceptance must not enable endless delays. Re-assess prior to expiration before extending. Re-evaluate immediately upon incidents, scope shifts, or rising exposure.

## 13. Handing over risks and controls to BAU

**BAU (Business as Usual)** covers routine operations post-handover. Transferring risks to BAU must accompany transferring controls and operational capability.

Handover contents:
- Risk description and detection signals.
- Control objective and control procedure.
- Execution frequency, triggers, and windows.
- Operator, reviewer, and approver.
- Supporting tools or systems.
- Runbooks and exception-handling guides.
- Required evidence and storage locations.
- SLAs, KRIs, thresholds, and escalation paths.
- Vendor or cross-team dependencies.
- Review schedules and re-assessment triggers.

For instance, a project deploys an anomalous-login alert rule. Handover is not merely emailing a config file. SOC needs the rule's goal, log sources, thresholds, triage steps, false-positive handling, escalation contacts, and evidence logging steps. Without these, controls sit in production yet fail to operate effectively.

## 14. Handing over from project to product management

For continuously evolving products, risks must link to the product backlog and roadmap, not just BAU.

Product owners need visibility into:
- Risks impacting users and product value.
- Risks needing backlog prioritization.
- Risks acting as release gates or feature constraints.
- Risks requiring telemetry monitoring.
- Risks tied to architectural or vendor choices.
- Risks needing review when altering features or data.

A risk may have technical backlog tasks, yet closure happens only when criteria pass verification. Completing a user story does not mean risk dropped without test outcomes or operational evidence.

## 15. Post-implementation review and hypercare

Post-go-live, teams often run a hypercare phase closely watching bugs, performance, incidents, and feedback. A Post-Implementation Review (PIR) evaluates deployment outcomes against initial objectives, assumptions, and criteria.

A PIR may inspect:
- Incidents, defects, and rollbacks.
- Live load and real-world performance.
- Security and privacy control status.
- Backup, restore, and monitoring outcomes.
- SLA compliance and user experience.
- Open project actions.
- New risks or severity shifts.
- Handover quality and operational readiness.
- Lessons learned and improvements for subsequent releases.

A PIR does not replace risk closure workflows. PIR outputs feed into verifying, updating, or creating risks; every decision still needs owners, evidence, and proper approval.

## 16. Tracking risks during stabilization

During hypercare or stabilization, define duration, exit criteria, and transition mechanisms into standard BAU. Indicators may include:
- Incident counts by severity.
- Transaction or request failure rates.
- Rollback or hotfix frequency.
- Log source and alert health.
- Open critical vulnerabilities.
- Post-go-live action completion rate.
- Backup/restore test results.
- Status of privileged and vendor accounts.
- Resource utilization and capacity.
- Third-party service dependency health.

Define hypercare exit criteria upfront—such as zero uncontained severe incidents, assigned alerts, operating runbooks, and BAU owners assigned to remaining risks. Never use a fixed calendar duration as the sole exit gate if operational stability lags.

## 17. Risk closure register and data fields

A Risk Closure Register provides structured tracking for post-go-live decisions.

| Field | Purpose |
|---|---|
| Risk ID | Original risk identifier, kept stable |
| Project/Product ID | Linked project or product |
| Release / Go-live date | Deployed version and date |
| Risk statement | Cause, event, and consequence |
| Risk owner | Risk owner pre-handover |
| Treatment action | Remediation action and status |
| Evidence reference | Evidence links |
| Initial rating | Starting risk level |
| Residual rating | Post-treatment risk level |
| Closure criteria | Agreed closure conditions |
| Decision | Close, Transfer, Accept, Continue, or Reopen |
| Decision rationale | Basis for decision |
| New owner | Operations or product owner if transferred |
| Target date / Review date | Action due date or review date |
| Approval | Approver and authority |
| Trigger / KRI | Conditions prompting re-evaluation |
| Linked operational risk ID | Cross-referenced operational risk ID |
| Closure date | Effective date of closure decision |
| Audit trail | Editor, timestamp, and history |

Never delete original risks upon operational transfer. Preserving original IDs linked to new records maintains traceability from project through operations.

## 18. Risk closure decision record template

The following example illustrates a reference structure:

~~~yaml
risk_closure:
  risk_id: PRJ-SEC-042
  project_id: PAYMENTS-PLATFORM
  product_release: "2.4.0"
  go_live_date: "2026-10-15"
  risk_title: "Insufficient monitoring of privileged access"
  decision: TRANSFERRED
  rationale: "Monitoring deployed, requires continuous operational oversight"
  initial_rating: HIGH
  residual_rating: MEDIUM
  closure_criteria:
    - "Production log sources verified complete"
    - "Alert rules tested"
    - "SOC accepted runbook and on-call schedule"
  evidence:
    - "EV-SIEM-014"
    - "EV-RUNBOOK-009"
  receiving_owner: "Security Operations Manager"
  operational_risk_id: "OPS-SEC-018"
  review_date: "2027-01-15"
  approved_by: "CISO"
  status: TRANSFERRED
~~~

This sample illustrates structure, not a mandatory schema. When applying, follow organizational IDs, role names, and status rules. **CLOSED** decisions require verification rationale and closure dates; **ACCEPTED** decisions require expirations or review triggers.

## 19. Evidence for risk closure decisions

Evidence must substantiate both action completion and control effectiveness. Depending on risk type, gather:

| Risk category | Applicable evidence |
|---|---|
| Access control | Account lists, approvals, IAM/PAM configs, logs, and access review outcomes |
| Vulnerability | Pre/post scan reports, tickets, patch versions, and re-verification |
| Logging | Log source lists, ingestion status, test events, alerts, and SOC confirmation |
| Backup and recovery | Job histories, restore tests, measured RTO/RPO, and drill minutes |
| Privacy/data | Data flows, masking configs, retention rules, deletion checks, and approvals |
| Third party | Due diligence, contracts, assurance reports, remediation proofs, and audit rights |
| Availability | Load tests, capacity reports, failover tests, and monitoring |
| Secure release | Pipelines, test outcomes, release approvals, and change records |

Evidence must match the target environment, version, and period. Current config screenshots may not prove state at go-live. When transforming data or generating reports, preserve source provenance, filters, and processing history.

## 20. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Project sponsor | Ensure risk decisions align with project objectives and authority |
| Project manager | Coordinate risk reviews, actions, handovers, and closure files |
| Product owner | Receive risks tied to roadmap, features, and users |
| Risk owner | Assess risks, propose treatments, and oversee tracking |
| Control owner | Confirm design, deployment, and control effectiveness |
| Security / GRC | Evaluate security risks, criteria, and evidence |
| Operations owner | Receive operational risks, runbooks, monitoring, and SLAs |
| Service manager | Manage service quality, stability, and dependencies |
| QA / Test lead | Supply test outcomes and verify technical criteria |
| Change / Release manager | Confirm versions, approvals, and go-live records |
| Internal audit | Independently assess per approved audit plans and scope |
| Approver | Approve closure, transfer, or acceptance per authority |

Action executors should not self-approve closing critical risks when rules mandate independent checks. Segregation of duties reduces conflicts of interest and strengthens decision credibility.

## 21. Situations requiring reopening a risk

A closed risk may need reopening if original conditions return or closure evidence no longer holds.

Triggers include:
- Similar vulnerabilities emerging in new releases.
- Controls disabled or configurations modified.
- Incidents disproving prior risk assumptions.
- Supplier or subcontractor changes.
- Expanded data, scope, or user groups.
- KRIs breaching thresholds.
- Periodic audits finding inactive controls.
- Unsustainable or recurring remediation gaps.
- New regulations or obligations altering criteria.

When reopening, retain prior decision history and log the trigger, discovery date, owner, and impact. Never erase past closure decisions; keep an audit trail showing why the risk reopened.

## 22. Example: post-go-live risk closure for a payment platform

An online payment platform project just went live. Its project risk register holds the risk: "Vendor privileged accounts may access production outside approved support windows."

### 22.1. Pre-go-live status

Rated High because:
- Vendor held remote admin privileges.
- Some accounts were shared during implementation.
- Session recording lacked full coverage.
- Post-support privilege revocation workflows were unclear.

Pre-go-live actions:
- Migrated to individually named accounts.
- Enabled MFA and PAM.
- Scoped permissions by ticket and time limit.
- Logged sessions and shipped logs to SIEM.
- Established emergency access approval workflows.

### 22.2. Post-go-live verification

The project and security teams inspect:
- Vendor account inventory in IAM/PAM.
- MFA and permission expiration settings.
- Production session access logs.
- Approval tickets reconciled against logs.
- Test alerts for out-of-window access.
- Access revocation workflows and inspection minutes.

Checks show shared accounts are gone, MFA and PAM work, and logs arrive completely within tested scope. However, ongoing vendor account and privilege reviews remain necessary over operational cycles.

### 22.3. Decision

The original risk should not be marked Closed if recurring review and monitoring duties continue. The team executes:
- Close implementation actions for named accounts, MFA, PAM, and SIEM upon passing evidence.
- Transfer remaining residual risk to the Operational Risk Register.
- Designate the Security Operations Manager as owner.
- Schedule periodic access reviews and triggers for vendor staff changes.
- Link the Project Risk ID to the Operational Risk ID.
- Require recipient sign-off and reviewer approval.

If controls operate stably over an operational period and the original risk statement ceases to hold, the operational risk may be evaluated and closed under its own process—backed by evidence from that operational window.

## 23. Metrics for tracking post-go-live risk closure

| Metric | Reference calculation | Meaning |
|---|---|---|
| % of risks reviewed post-go-live | Reviewed risks / total in-scope risks | Measures coverage |
| % of risks with clear decisions | Risks with close/transfer/accept/continue/reopen and rationale / reviewed risks | Measures decision quality |
| % of transferred risks with confirmed owners | Transferred risks with receiving owner and target register / total transfers | Measures handover quality |
| Overdue action rate | Unfinished overdue actions / total open actions | Tracks backlogs |
| % of closures with evidence | Closed risks with verified evidence / total closed risks | Measures reliability |
| Reopened risk rate | Closed risks reopened / total closed in period | Spots premature closures or fragile controls |
| Expired acceptance rate | Expired unreviewed acceptances / total due acceptances | Tracks temporary decisions |
| % of linked operational risks | Transfers carrying linked operational register IDs / total transfers | Measures traceability |
| Closure turnaround time | Time from go-live to final risk decision | Tracks efficiency |
| % of PIRs updating risks | Completed PIRs updating registers / total PIRs due | Measures feedback integration |

Never optimize closure rates by flipping every item to Closed. Report closed, transferred, accepted, active, and unassessed risks separately to accurately reflect remaining accountability.

## 24. Common pitfalls

- **Closing all risks when projects end:** overlooks risks persisting in operations.
- **Treating go-live as proof controls work:** skips production verification.
- **Closing risks because tickets are Done:** fails to check outcomes and effectiveness.
- **Missing closure criteria:** decisions driven by gut feel or schedule pressure.
- **Confusing transfer with closure:** risks lose owners and tracking.
- **Indefinite risk acceptance:** lacking review dates or triggers.
- **Skipping residual risk re-assessment:** ignores post-launch risk levels.
- **Not handing over files and evidence:** operations teams lack context or handling steps.
- **Missing risk ID links:** breaks traceability from project to operations.
- **Executors self-approving:** weakens independence on critical risks.
- **Ignoring emerging risks:** overlooks telemetry, incidents, and live data.
- **Not reopening upon triggers:** relies on stale conclusions.
- **Not updating Product Backlogs:** long-term risks lack prioritization.
- **Neglecting expired acceptances:** temporary measures become permanent defaults.

## 25. Post-go-live risk closure checklist

Before finalizing risk reviews, check:
1. Does the risk list cover project registers, security assessments, testing, flaws, and issue logs?
2. Are go-live version, release, environments, and scope clearly defined?
3. Does each risk hold an owner, risk statement, and closure criteria?
4. Do completed actions hold verification evidence from the target environment?
5. Has residual risk been re-assessed against live state?
6. Do Close, Transfer, Accept, or Continue decisions carry rationale and proper authority?
7. Do transferred risks hold confirmed operational owners and target registers?
8. Do risk acceptances specify rationale, compensating controls, expiration, and triggers?
9. Do open actions carry owners, deadlines, and escalation paths?
10. Have runbooks, monitoring, KRIs, and review schedules been handed over?
11. Are Risk Registers, Product Backlogs, Issue Logs, and Change Records cross-linked?
12. Have appropriate reviewers verified and approved decisions?
13. Are reopen conditions and audit-trail storage defined?
14. Are PIR and hypercare outcomes reflected in the risk register?

## 26. Practical exercise

A customer record management product just went live. Its Project Risk Register holds three risks:

- **R-01:** Vendor support accounts hold production access longer than required.
- **R-02:** Data recovery meeting committed RPO has not been verified.
- **R-03:** A SIEM alert rule lacks tuning and generates excessive false positives.

Determine post-go-live decisions for each risk by:
1. Rewriting the risk statement using cause, event, and consequence.
2. Defining evidence to gather and closure criteria.
3. Evaluating post-check residual risk.
4. Selecting close, transfer, conditional acceptance, or continued treatment.
5. Identifying owner, deadline, KRIs/triggers, and approver.
6. Describing how to link the project risk to the operational register.

Hint: R-01 may close the action pruning legacy access while still transferring an operational risk on recurring vendor access reviews. R-02 cannot close without valid restore test outcomes. R-03 may require transfer to SOC/Security Operations with alert thresholds, runbooks, and tuning deadlines.

Post-go-live risk closure ensures project-stage decisions remain effective in operations. When each risk is verified with evidence, residual risk is assessed, and closure or handover decisions hold clear owners and authority, organizations avoid losing sight of security issues post-release and sustain tracking and accountability across the product lifecycle.
