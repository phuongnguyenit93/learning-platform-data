# Control Improvement

## Lesson Objectives

After this lesson, learners can:

- Explain control improvement and its role in operating an information security risk governance program.
- Identify improvement opportunities from periodic checks, metrics, incidents, audits, feedback, and contextual changes.
- Distinguish deficiencies in design, implementation, and operation of a control.
- Analyze root causes to select appropriate corrective actions.
- Build improvement plans with priorities, accountable owners, deadlines, resources, and completion criteria.
- Verify post-improvement effectiveness and update records, metrics, and residual risk.

## 1. What is Control Improvement?

**Control improvement is the intentional process of evaluating and adjusting the design, scope, implementation, or operation of a control so that it continues to meet objectives and reduce risk appropriately.** This activity may involve fixing configurations, changing procedures, adding monitoring, improving accountability, upgrading technology, training performers, or replacing an unsuitable control.

In information security risk governance, controls are not components designed once and left unchanged forever. Systems evolve, data grows, staff rotate, vendors update services, and attack methods shift. A control that once fit can lose coverage, operate unstably, or fail to address current risk scenarios.

For example, an organization runs quarterly access reviews. Test results show many transferred accounts retain old permissions and some managers approve lists without reconciling against actual duties. Improvements may include synchronizing HR data with the identity system, automatically revoking permissions upon role changes, requiring data owners to confirm permissions, and tracking overdue cases.

Improvement must target a specific control objective. Buying more tools or adding procedures does not automatically make controls more effective. Organizations must prove that changes resolve root causes, improve outcomes, and do not introduce greater new risks.

## 2. Why Is Continuous Control Improvement Necessary?

Improvement activities help controls sustain effectiveness as conditions evolve and help organizations learn from operational evidence. Common drivers include:

- **Scope changes:** new systems, accounts, data, locations, or vendors emerge that current controls do not yet cover.
- **Degrading effectiveness:** controls do not run at the right frequency, alerts go unhandled, or exceptions accumulate.
- **Incidents and near misses:** an event reveals existing measures failed to prevent, detect, or limit consequences as intended.
- **Audit and assessment findings:** findings of missing design, evidence, unclear accountability, or non-adherence to procedures.
- **Changing requirements:** business goals, regulations, contracts, or risk appetite shift.
- **Opportunities for efficiency:** reducing manual steps, shortening response times, cutting errors, or increasing traceability.
- **Dependencies and new risks:** current controls relying on a single person, system, or vendor can become single points of failure.

Not every finding requires a major project. A configuration flaw can be fixed immediately via standard change management; a recurring process design issue may require adjusting architecture, authorization, and governance.

## 3. Control Improvement Cycle

A practical cycle can incorporate PDCA (Plan–Do–Check–Act) principles: plan, execute, check results, and standardize or adjust further. In control operations, the cycle must start from objectives and evidence, ending with effectiveness confirmation and record updates.

```mermaid
flowchart TD
    A[Identify objectives and current control] --> B[Collect evidence and detect gaps]
    B --> C[Analyze root causes and priorities]
    C --> D[Create improvement plan]
    D --> E[Approve and deploy changes]
    E --> F[Check design, scope, and operation]
    F --> G{Effectiveness criteria met?}
    G -->|Not met| H[Adjust actions]
    H --> E
    G -->|Met| I[Standardize, update records, and monitor]
    I --> B
```

The cycle includes key activities:

1. Identify control objectives and desired outcomes.
2. Collect evidence, detect deviations, or identify improvement opportunities.
3. Analyze root causes and assess risk levels.
4. Select actions, assignees, deadlines, and success criteria.
5. Approve, deploy, and manage changes.
6. Conduct independent checks or appropriate verification to confirm effectiveness.
7. Standardize practices, update documentation, and continue monitoring.

Completing only deployment without verification merely tells the organization an action ran, not whether the control improved.

## 4. Identifying Improvement Opportunities from Evidence Sources

Improvement quality depends on input information quality. Organizations should combine quantitative data, operational observation, and performer feedback.

| Information Source | What to Look For | Example Finding |
|---|---|---|
| Monitoring and control metrics | Trends, error rates, latency, exceptions, and coverage levels. | Rate of unreviewed privileged accounts rose over three periods. |
| Incidents and near misses | Which controls failed, were bypassed, or detected late. | Departed employee account retained system access for two days. |
| Audits and independent evaluations | Missing design, evidence, accountability, or compliance. | Change approval records omit independent reviewer. |
| Testing and exercises | Whether controls work as designed in realistic scenarios. | Alerts were generated yet failed to reach on-call staff. |
| User and operator feedback | Pain points, workarounds, and error causes. | Staff share accounts because access provisioning takes too long. |
| System and contextual changes | New components, new dependencies, or new requirements. | New application not yet onboarded to patch management. |
| Vendor reviews | Commitment effectiveness, third-party incidents, and service changes. | Vendor changed log delivery method without organization updating integration. |

When logging findings, separate verified facts from assumptions. A rising metric may be a signal to investigate rather than proof of cause. For example, rising alerts might mean more attacks, more sensitive detection rules, or misconfigurations generating false positives.

## 5. Classifying Control Gaps

Before choosing a solution, determine which aspect of the control is lacking. Three useful analytical layers are design, implementation, and operating effectiveness.

### Design deficiency

The control is designed unsuitably for the objective, scenario, or context. For example, an access review workflow checks only full-time staff accounts while excluding contractors and service accounts. Even if executed properly, part of the risk remains untreated.

Improvement actions may require modifying objectives, scope, criteria, control mechanisms, or architecture.

### Implementation gap

Design is suitable yet not deployed completely. For example, policy requires MFA for admin accounts, yet some legacy systems remain unconfigured. Actions may include completing configurations, expanding scope, handling exceptions, and verifying all assets.

### Operating deficiency

The control is designed and deployed yet operates inconsistently or improperly. For example, an access review workflow runs quarterly, yet managers frequently approve late or skip checking lists. Actions may include changing responsibilities, deadlines, reminders, quality checks, and overdue escalations.

One finding may span multiple layers. Do not conclude "human error" before examining interfaces, resources, procedures, permissions, and effectiveness measurements.

## 6. Root Cause Analysis

Fixing immediate symptoms may be necessary to cut short-term risk, yet lasting improvement requires addressing causes creating deviations. **Root cause analysis** investigates conditions and mechanisms causing issues to emerge or recur.

Simple methods include:

- **5 Whys:** ask "why?" repeatedly to move from symptom to systemic cause. The number of whys is not fixed; stop once a verifiable, actionable cause is identified.
- **Fishbone diagram (Ishikawa):** group causes by people, process, technology, data, environment, and governance.
- **Event timeline analysis:** reconstruct sequences, decisions, conditions, and checkpoints in an incident.
- **Failure analysis:** identify how controls can fail, consequences, detectability, and remediation priorities.

Example with an active departed account:

| Question | Illustrative Finding |
|---|---|
| Why was the account not revoked? | IT did not receive the termination notice on time. |
| Why did IT not receive the notice? | Information was sent manually via email. |
| Why did the workflow rely on email? | HR and identity systems are not integrated. |
| Why are they not integrated? | Lacked cross-functional owner and approved budget. |
| Why did the issue persist? | Access revocation time metrics were untracked and lacked escalation mechanisms. |

The cause may not solely be lack of integration. Teams must verify data, interview stakeholders, check logs, and inspect similar cases before concluding. Multiple causes may contribute simultaneously.

Do not use root cause analysis to assign blame. The goal is understanding the work system and conditions creating deviations to choose actions likely to prevent recurrence.

## 7. Selecting and Prioritizing Improvement Actions

Actions must address causes, match risk levels, and be verifiable. Consider these action categories:

- **Eliminate causes:** remove error-prone manual steps, drop unnecessary privileges, or retire insecure components.
- **Redesign controls:** expand scope, alter criteria, add independent approval steps, or alter architecture.
- **Automate:** synchronize data, enforce policies, generate alerts, and track deadlines.
- **Increase detection:** add logs, metrics, sample checks, or exception monitoring mechanisms.
- **Improve response and recovery:** shorten handling times, clarify points of contact, run drills, and boost recovery capability.
- **Build competence:** role-based training, operational guides, update workflows, and supply proper tools.
- **Strengthen accountability:** define owners, approval levels, deadlines, and escalation rules.

Prioritize actions based on:

1. Risk level and impact if no action is taken.
2. Scope of affected assets, data, services, and users.
3. Recurrence likelihood and speed at which risk may grow.
4. Legal, contractual, or mandatory obligations.
5. Feasibility, timeline, cost, and resources.
6. Dependencies among actions and potential to introduce new risks.

Issues risking obligation breaches or severe impact on critical services must follow organizational priority and escalation mechanisms, even if full solutions take time. Meanwhile, interim measures can reduce exposure.

Do not prioritize solely by low cost or ease of deployment. A small fix that misses root causes allows issues to recur and consumes more resources later.

## 8. Building Verifiable Improvement Plans

Each action should be described concretely enough for implementers and testers to share the same understanding of expected outcomes.

| Field | Content to Define |
|---|---|
| Finding / Action ID | Identifier linking to risks, controls, and audit records. |
| Issue and evidence | Description of deviation, scope, timing, and evidence source. |
| Root cause | Verified cause and contributing factors. |
| Improvement objective | Control outcome to achieve post-change. |
| Action | Specific tasks required, potentially broken into milestones. |
| Accountable owner | Direct implementer and ultimately accountable person. |
| Resources / dependencies | Budget, staff, vendors, systems, and required approvals. |
| Priority | Based on risk, impact, obligations, and deadlines. |
| Timeline | Start date, interim milestones, and completion date. |
| Acceptance criteria | Measurable conditions confirming action completion. |
| Effectiveness verification | Method, sample, tester, and post-deployment evaluation timing. |
| Residual risk | Post-improvement risk and required decisions. |

For example, acceptance criteria should not merely say "new process deployed." Write: "100% of terminated employees in the test sample have accounts locked within the defined deadline; all exceptions have approvers and justifications; results confirmed via HR data and identity system logs."

Plans must distinguish **action completion** from **achieving effectiveness**. Updated configurations may pass technical acceptance yet still require observation over time to verify errors fall and procedures hold.

## 9. Managing Change During Control Improvement

Improvements can impact operations, access permissions, data, or dependent systems. Therefore, changes must be managed through workflows matching impact severity.

Before deployment, it is necessary to:

- Identify scope and affected systems, users, and vendors.
- Assess change risks, including disruption or accidentally locking legitimate access.
- Obtain approvals, deployment plans, implementers, and testers.
- Test in appropriate environments when feasible.
- Prepare rollback or recovery plans if changes fail.
- Notify and guide affected users or operations teams.
- Retain before/after configurations, change logs, and test results.

Emergency changes can follow approved emergency workflows, yet still require documenting reasons, approvers, post-deployment checks, and retrospective review. Do not let an "emergency" label become a way to bypass normal change controls.

## 10. Verifying Effectiveness After Improvement

Post-deployment, test whether the control meets objectives and resolves causes. Forms to combine include:

- Checking configurations and coverage scope.
- Sampling records or transactions over a representative period.
- Testing controls with safe simulated scenarios.
- Observing workflows and interviewing performers.
- Reconciling before-and-after change logs.
- Monitoring control metrics and risk indicators.
- Independent review by someone not directly deploying the action.

For example, after automating access revocation, teams test samples of terminated staff, department transfers, and temporary leaves. Verify systems receive right events, permissions revoke or adjust to the right scope, logs are retained, and exceptions are approved. Testing only one standard resignation might allow controls to still fail for service accounts or internal transfers.

Verification outcomes may be:

- **Pass:** effectiveness criteria met with sufficiently reliable evidence.
- **Partial pass:** some criteria met yet gaps remain requiring follow-up actions.
- **Fail:** control misses objectives or root cause remains unaddressed.
- **Not enough evidence:** cannot conclude; expand samples, extend observation, or gather more data.

If failing, adjust or supplement actions. Do not close findings merely because a work ticket finished.

## 11. Measuring Improvement Results

Metrics tell organizations whether controls operate as expected and improvements yield lasting change. Combine control activity metrics with risk indicators and real outcomes.

| Metric Type | Meaning | Example |
|---|---|---|
| Activity metric | Measures activity volume or frequency. | Number of access reviews conducted per quarter. |
| Effectiveness metric | Measures extent to which control meets objective. | % of improper permissions revoked within deadline. |
| Key Risk Indicator (KRI) | Warns of rising exposure or threat. | Count of unowned privileged accounts or accounts lacking strong auth. |
| Outcome metric | Measures ultimate impact on operations or incidents. | Count of successful unauthorized accesses, outage time, or recurring incidents. |

Example metrics:

- % of accounts reviewed on time.
- % of exceptions with approvals and expiration dates.
- Average time from staff departure to access revocation.
- % of alerts assigned and resolved within SLA.
- % of backups with passing restore test results.
- Count of recurring findings sharing the same cause.
- % of overdue improvement actions by risk level.

Each metric requires a definition, formula, data source, frequency, owner, alert threshold, and handling upon breach. Avoid setting easy targets that fail to reflect effectiveness. For instance, high training completion rates do not prove learners spot phishing emails in real situations.

## 12. Integrated Example: Improving Access Review Processes

An enterprise reviews HR system access quarterly. Test reports reveal 12% of sampled accounts hold unneeded permissions; some contractor accounts lack expiration dates; many manager confirmations occur in bulk without justification.

### Identifying issues and causes

The evaluation team checks provisioning/revocation logs, HR records, contractor lists, and interviews managers. Verified causes include:

- Role change data from HR does not transfer automatically to identity systems.
- Workflows do not require data owners to confirm sensitive permissions.
- Contractor accounts lack expiration dates and accountable sponsors.
- No metrics track late confirmations and improper permissions.

### Improvement plan

| Action | Assignee | Completion Criteria |
|---|---|---|
| Integrate HR change events with provisioning/revocation workflows | IAM and HR teams | Terminations/transfers processed automatically with logs. |
| Require data owners to confirm sensitive permissions | Application owners | All sensitive permissions have validators and justifications. |
| Add expiration dates and sponsors for contractor accounts | Vendor management and IAM | Accounts lacking expiration dates blocked or escalated per workflow. |
| Track late confirmations and exceptions | Risk / control governance | Monthly metric reports with owners handling threshold breaches. |

### Post-deployment verification

Post-change, teams test samples of terminated staff, transfers, and ending contractor agreements. Teams verify events route accurately, permissions revoke or adjust on time, exceptions have approval, and logs are traceable. After two review cycles, compare improper permission rates and late confirmation rates against pre-improvement baselines.

If improper permission rates drop yet contractor accounts without sponsors remain, findings cannot fully close. Add actions and reassess residual risk. Only when criteria are met and evidence is sufficiently reliable does authorized personnel confirm finding closure.

## 13. Roles and Responsibilities in Improvement

Improvement typically spans multiple departments. Roles must be delineated so actions are not dropped or self-checked without proper oversight.

| Role | Responsibilities in Improvement |
|---|---|
| Risk owner | Sets priorities, reviews impacts, proposes actions, and tracks residual risk. |
| Control owner | Describes control operation, analyzes causes, deploys actions, and supplies evidence. |
| Operations / technical teams | Executes technical changes, tests, retains configs, and sustains operations. |
| Risk governance / InfoSec | Advises criteria, challenges assumptions, tracks findings, and evaluates evidence sufficiency. |
| Audit / independent assessment | Tests independently within assigned scope; does not replace control owner deployment accountability. |
| Authorized leadership | Approves resources, priorities, exceptions, and residual risk acceptance decisions per policy. |

For minor improvements, one person may handle multiple tasks if policy allows. For major or high-risk changes, independent verifiers increase reliability.

## 14. Sustaining Improvements and Knowledge Management

Once an improvement proves effective, organizations must standardize so results hold:

- Update policies, procedures, guides, standard configs, and operational docs.
- Update control inventories, owners, scope, and execution frequency.
- Train users and operations teams on relevant changes.
- Update metrics, alert thresholds, and review schedules.
- Document lessons from incidents, audits, tests, and feedback.
- Consider whether the improvement applies to other systems or units sharing the same cause.
- Monitor side effects and new risks post-change.

Do not copy a solution into another environment without checking context. Automation suited to centralized systems may fail on legacy operational devices or environments with special availability demands.

## 15. Common Mistakes in Control Improvement

- **Fixing symptoms while ignoring causes:** fixing one mis-permissioned account without altering the workflow allows deviations to recur.
- **Adding unnecessary procedures:** increasing approval steps without clarifying accountability or improving evidence.
- **Automating unclear processes:** turning a flawed process into a flawed process that runs faster.
- **Measuring quantity over effectiveness:** check counts rise yet detection and handling quality fails to improve.
- **Not establishing a baseline:** lacking pre-change data makes it impossible to tell if outcomes improved.
- **Not managing change:** new configurations cause disruptions or create unintended access.
- **Closing findings too early:** actions deployed yet lacking operational evidence or testing across a representative cycle.
- **Not assigning owners:** actions lack ultimate accountability and easily go overdue.
- **Ignoring side effects:** improving one control increases manual steps, creates single points of failure, or hurts user experience.
- **Not updating documentation:** systems changed yet procedures and guides still describe old ways.

## 16. Applied Exercise

An online service company has a system change management process. All production changes require approval and a rollback plan. Last quarter's audit revealed 18% of sampled changes lacked testing evidence; some emergency changes completed without post-implementation review. Change logs reside across multiple tools with no consolidated report.

**Requirements:**

1. Classify findings by design, implementation, or operating deficiency.
2. Identify evidence sources to collect to verify issue scope and severity.
3. Perform root cause analysis for at least one finding.
4. Propose improvement actions and prioritize by risk level.
5. Build a plan with assignees, deadlines, resources, and acceptance criteria.
6. Propose change management and post-deployment effectiveness verification approaches.
7. Develop at least three metrics to monitor change control quality.

**Analysis hints:**

- Missing testing evidence may stem from unclear design requirements, tools failing to store evidence centrally, or approvers not checking thoroughly.
- Emergency changes lacking post-implementation review indicate gaps in workflow or workflow adherence.
- Actions may include mandatory record templates, central evidence repositories, auto-linking change IDs with test results, and reminders for post-change reviews.
- Metrics may include % of changes with full pre-deployment evidence, % of emergency changes reviewed on time, and % of changes causing incidents.
- Test across multiple cycles and representative samples before concluding the control improved sustainably.

## Key Takeaways

- Control improvement is the process of adjusting design, scope, implementation, or operation so controls continue to meet objectives.
- Improvement opportunities arise from metrics, incidents, audits, tests, feedback, and contextual shifts.
- Distinguish design deficiencies, implementation gaps, and lacking operating effectiveness before picking solutions.
- Root cause analysis addresses conditions creating issues and reduces recurrence likelihood.
- Improvement plans require actions, accountable owners, deadlines, resources, and success criteria.
- Change management and effectiveness verification are mandatory parts of improvement.
- Close findings only when actions and effectiveness are verified with suitable evidence.
- Track metrics and update documentation to sustain results while detecting new risks.

Control improvement helps information security risk governance programs adapt to change and learn from practical operations. When every finding converts into an owned action, verified, and tracked, organizations can boost control effectiveness, lower residual risk, and build reliable evidence for governance decisions.
