# Control health

Control health is a structured assessment of how controls are designed, implemented, and operated to address identified risks. Control health reporting helps leadership and risk owners understand which controls operate effectively, which are degrading, what evidence is missing, which risks exceed thresholds, and which actions take priority.

In information security risk governance, controls can be policies, procedures, approvals, technical configurations, automated monitoring, periodic reviews, or response measures. Examples include MFA for privileged accounts, access reviews, patch management, backups, log monitoring, change approvals, and supplier assessments.

Control health does not merely ask whether a control exists. It examines whether the control fits the risk, is deployed across the right scope, operates at the right cadence, achieves desired outcomes, and produces reliable evidence. An approved policy that is unenforced, a tool installed without covering assets, or a workflow marked complete without evidence can all produce weak control health.

## Purpose of control health reporting

Control health reporting translates control data into decision-making intelligence. Reports should help the organization:

- understand control coverage against material risks;
- identify improperly designed or improperly operating controls;
- detect degradation before incidents happen;
- distinguish missing evidence from actual control failures;
- track findings, exceptions, remediation actions, and deadlines;
- prioritize resources by risk level and impact;
- evaluate trends across multiple periods;
- pinpoint issues requiring escalation or risk acceptance;
- provide evidence for governance, assurance, audit, and compliance.

A good report does more than list counts of passing or failing controls. It explains what results mean for risks, services, data, and organizational objectives. Leadership needs to know which issues carry major impact, who is accountable, which actions are delayed, and what decisions are needed.

## How does control health differ from control testing and risk reporting?

These activities are related yet distinct:

| Activity | Core question | Output |
|---|---|---|
| Control health reporting | What is the posture and trend of controls? | Holistic view of design, operation, evidence, exceptions, and actions |
| Control testing | Is the control designed and operating properly within a sample or test period? | Test outcomes, findings, and evidence |
| Risk reporting | How do current and residual risks affect objectives? | Risk levels, trends, appetite, owners, and treatment decisions |
| Compliance reporting | To what extent are applicable obligations and requirements met? | Obligation status, gaps, and compliance actions |
| Audit reporting | What does independent evidence show about governance and control effectiveness? | Conclusions, findings, root causes, and recommendations |

Control testing is a major data input for control health, though not the sole input. Operational data, configurations, tickets, logs, incidents, access reviews, supplier reports, and audit results can all be used. Conversely, a green dashboard indicator does not replace testing when direct evidence is needed.

## Audience and reporting scope

Before measuring control health, define what the report covers. Scope may be structured by:

- business unit, department, or location;
- data domain, business process, or service;
- system, application, cloud account, subscription, or environment;
- risk domain such as IAM, data, operations, suppliers, or software development;
- control sets under a policy, standard, or obligation;
- program, project, or assessment period.

Every report must state the data period, cut-off date, coverage scope, sources, limitations, and exclusions. If a dashboard pulls data only from integrated systems, do not describe it as enterprise-wide when assets or units sit outside those feeds.

### Inventory and the risk-to-control relationship

The control inventory serves as the central management record. A control record should link to:

- control ID and name;
- control objective;
- risks or scenarios the control addresses;
- related policies, standards, or obligations;
- applicable assets, services, processes, and scope;
- control owner and control operator;
- control type and execution method;
- operating frequency and criteria;
- required evidence and storage location;
- testing method and latest results;
- findings, exceptions, and remediation actions;
- status, review dates, and change history.

One risk may require multiple controls; one control may support multiple risks. Organizations must maintain this mapping to understand the impact when a control fails or changes.

## Control design and operating effectiveness

Control health must evaluate at least two dimensions: design effectiveness and operating effectiveness.

### Design effectiveness

A control is effectively designed when it is suited to treat the risk or achieve the control objective under defined conditions. Examine:

- the risk and root causes targeted by the control;
- objective and desired outcome;
- scope of assets, users, transactions, or processes;
- execution method and cadence;
- roles, authority, and segregation of duties;
- exception conditions and failure handling;
- capability to prevent or detect deviations;
- ability to generate evidence;
- alignment with policies and applicable obligations.

For example, a quarterly access review procedure may be inadequately designed if it omits service accounts, privileged accounts, approvers, or removal procedures for unneeded privileges. Even if teams complete reviews on schedule, the control may still fail to cover key risks.

### Operating effectiveness

A control is operationally effective when executed as designed, across the required scope, at the required cadence, yielding appropriate outcomes during the period. Verify whether:

- the control is actually executed;
- it covers the entire required scope;
- executors hold proper roles and authority;
- timing and cadence meet requirements;
- outputs are reviewed and acted upon;
- evidence is complete, accurate, and traceable;
- deviations are logged, escalated, and remediated;
- the control functions during exceptions or incidents.

A well-designed control can still operate poorly due to staffing shortages, automation failures, incomplete inputs, configuration changes, or unaddressed alerts. Hence, assess both dimensions separately.

## Control health evaluation dimensions

Depending on control type, evaluate across these dimensions:

| Evaluation dimension | Question to answer | Example evidence |
|---|---|---|
| Design adequacy | Does the control address the target risk and objective? | Control narrative, policy, risk mapping, design, and approvals |
| Coverage | Does the control cover all required assets, users, and transactions? | Inventory, configurations, asset lists, and scope |
| Execution | Is the control performed properly and on time? | Logs, workflows, tickets, job results, and minutes |
| Timeliness | Does the control meet cadence or deadlines? | Timestamps, run schedules, SLAs, and overdue reports |
| Evidence quality | Is evidence complete, reliable, and traceable? | Source records, controlled logs, signatures, and change history |
| Exception handling | Are exceptions assessed, approved, and time-bound? | Exception register, risk acceptances, and expiration dates |
| Remediation | Are findings resolved and verified? | Action plans, tickets, retest outcomes, and closer identity |
| Sustainability | Can the control hold up amid changes or scaling? | Trend monitoring, capacity, automation, and periodic testing |

Not every dimension carries equal weight for every control. For backups, recoverability and restore test results may outweigh policy documentation. For access approvals, account scope, approvers, and revocation evidence may be paramount.

## Control health statuses

Organizations must define clear, consistent statuses. A reference model:

| Status | Meaning | Governance action |
|---|---|---|
| Effective / Healthy | Suitable design, satisfactory operation, and complete evidence in period | Maintain monitoring and scheduled testing |
| Needs improvement | Deficiencies exist without severe control failure; improve within deadline | Assign actions, track, and verify |
| Partially effective | Covers partial scope or operates inconsistently | Assess impact, compensating controls, and prioritized remediation plan |
| Ineffective / Failed | Unsuitable design or control misses critical objectives | Escalate, assess risk, and remediate urgently per severity |
| Not assessed | No substantiated assessment in period | Identify cause, assessor, and completion deadline |
| Not applicable | Control does not apply to evaluated scope, with justification | Document rationale and exclusion approver |
| Evidence pending | Insufficient evidence received to conclude | Track evidence request; do not assume passing |

Status definitions must separate unassessed, not applicable, and missing evidence. Rolling these into green status masks actual gaps. Marking a control "not applicable" must be grounded in scope, never used to drop hard-to-meet controls.

### Do not equate control status with risk level

A control may be ineffective while residual risk remains mitigated by other controls. Conversely, an effective control may guard a very high inherent risk, leaving residual risk above appetite. Reports should separately display:

- control status;
- finding severity;
- residual risk;
- exception status;
- urgency and remediation deadlines.

A health score does not replace risk assessment. Explain the link between the control and the risk scenarios it mitigates.

## Building scoring scales and rating rules

Some organizations use qualitative statuses; others use numerical scores to track trends and aggregate. Whichever approach is chosen, definitions must be published beforehand, repeatable, and suited to the control type.

Example qualitative scale:

| Level | Description | Handling |
|---|---|---|
| 4 – Strong | Suitable design, full coverage, consistent operation, reliable evidence | Maintain and monitor periodically |
| 3 – Adequate | Meets primary objectives, minor gaps have remediation plans | Track improvement actions |
| 2 – Weak | Significant gaps in scope, cadence, or evidence | Prioritize remediation and review compensating controls |
| 1 – Ineffective | Fails critical objectives or exhibits systemic failure | Escalate and reassess risk |
| N/A | Justifiably not applicable | Document rationale and approval |
| N/E | Insufficient evidence to assess | Collect evidence; do not count as passing |

Do not auto-assign average scores to N/A or N/E. Report them separately to avoid skewing denominators and creating false effectiveness impressions. When computing rates, explicitly disclose exclusions and unassessed counts.

### Weights and composite scores

If using composite scores, base weights on objective and risk importance. Never assume all controls carry equal importance. MFA for admin accounts or backups for critical systems may outweigh low-impact documentation controls.

A reference formula:

\[
\text{Control health score} =
\frac{\sum (w_i \times s_i)}{\sum w_i}
\]

Where \(w_i\) is the weight of the evaluation dimension or control and \(s_i\) is the normalized score. The formula is meaningful only when the organization defines scoring rules, weights, scope, and handling of N/A and N/E. Never let an average score mask a failing critical control; enforce separate blocking rules or alerts for critical findings.

## Metrics and evidence for control health

Metrics should reflect coverage, effectiveness, timeliness, evidence quality, and issue resolution. Examples:

| Metric | Interpretation | Data source |
|---|---|---|
| Control coverage | Percentage of in-scope assets or population covered | Asset inventory, control mapping, configurations |
| Test pass rate | Percentage of test samples meeting criteria | Control testing outcomes |
| Evidence completeness | Percentage of executions with sufficient evidence | GRC workflow, evidence repository |
| Overdue control activities | Count of overdue control executions | Control schedules, tickets, and workflows |
| Open control findings | Count of open findings by severity | Finding register |
| Repeat findings | Findings recurring across periods | Testing and audit history |
| Exception aging | Duration exceptions exist and count overdue | Exception register |
| Remediation on-time rate | Percentage of remediation actions completed on time and verified | Action tracker, retest evidence |
| Automation success rate | Percentage of automated control runs succeeding validly | Pipelines, job logs, monitoring |
| Control owner attestation | Percentage of timely, substantiated owner attestations | Attestation workflow |

Metrics require definitions, formulas, denominators, scope, measurement periods, data owners, and evidence sources. For instance, test pass rate is meaningful only alongside total sample size, sampling methodology, pass criteria, and representativeness. A 100% pass rate on a tiny sample or easy-to-test assets does not prove the entire scope is controlled.

## Evidence quality and reliability

Evidence underpins conclusions about how controls are designed or operating. Evidence must relate to the control objective, cover the right period and scope, have clear provenance, and be complete, accurate, and protected against unauthorized modification.

Example evidence by control domain:

- IAM: account lists, MFA configuration, current privileges, approvals, grant/revoke history, and review outputs.
- Vulnerability management: inventory, scan results, triage, remediation tickets, fix dates, and rescan results.
- Backup: run schedules, job logs, failure alerts, restore test outcomes, data scope, and exception approvals.
- Change management: change requests, risk assessments, approvals, test outcomes, deployment logs, and PIRs.
- Logging: log source lists, collection configurations, pipeline status, retention periods, alerts, and retrieval checks.
- Third-party risk: due diligence, contracts, assurance reports, findings, remediation plans, and reassessments.

### Evidence quality criteria

Quality evidence should satisfy:

1. **Relevance:** directly tied to control objectives and criteria.
2. **Completeness:** covers full scope, period, samples, and mandatory fields.
3. **Accuracy:** reflects actual posture without misinterpretation.
4. **Authenticity:** identifies origin, creator, or generating system.
5. **Integrity:** protected against unauthorized alteration or deletion.
6. **Timeliness:** generated within the evaluation period or justified if extracted later.
7. **Traceability:** linked to control ID, asset, period, tester, and conclusion.

Screenshots can be useful yet often fall short without timestamps, scope, source, account IDs, or context. Tool exports also require verifying query configuration, filters, and data scope. Self-reported operator evidence may require cross-checking against system logs or independent testing.

### Evidence storage and management

Organizations must specify:

- approved storage repositories;
- role-based, least-privilege access controls;
- retention periods and deletion requirements;
- versioning and cut-off date labeling;
- linkage between evidence and control records;
- handling of sensitive data within evidence;
- preservation holds for investigations or audits;
- individuals accountable for providing and updating evidence.

Do not place passwords, private keys, tokens, excessive personal data, or sensitive customer data inside reports. Use redacted extracts, references to controlled repositories, or access-controlled evidence sharing.

## Process for assessing and updating control health

A periodic process may include:

1. **Define scope:** lock control inventory, assets, services, period, and criteria.
2. **Collect data:** pull automated results, evidence, tickets, logs, findings, and attestations.
3. **Check data quality:** deduplicate records, check missing items, stale dates, sources, and scope.
4. **Assess design:** verify whether controls fit risks and objectives.
5. **Assess operation:** inspect cadence, samples, scope, outputs, and deviation handling.
6. **Determine status:** apply approved criteria; separate N/A, unassessed, and missing evidence.
7. **Assess impact:** map findings to risks, assets, services, and obligations.
8. **Assign actions:** set owners, executors, deadlines, priority, and closure evidence.
9. **Review and confirm:** control owners validate data; assurance reviews as required.
10. **Report and escalate:** present trends, material issues, required decisions, and action status.

~~~mermaid
flowchart TD
    A[Control inventory and scope] --> B[Collect evidence and data]
    B --> C[Check quality and coverage]
    C --> D[Assess design]
    D --> E[Assess operation]
    E --> F[Rate control health]
    F --> G[Link findings to risks]
    G --> H[Actions, owner and deadline]
    H --> I[Dashboard and management reporting]
    I --> J[Monitor, retest and update]
    J --> B
~~~

Assessment cadence should align with risk severity, rate of change, and automation potential. Critical controls or controls showing anomalies may require continuous monitoring or frequent testing; stable, low-risk controls may follow longer cycles if policy permits.

## Designing a control health dashboard

The dashboard must answer governance questions quickly and enable drill-down to evidence. A structure may cover:

### Executive view

- count of in-scope controls;
- percentage by status (effective, needs improvement, partially effective, ineffective);
- count of failed critical controls;
- count of unassessed or evidence-missing controls;
- residual risk breaching appetite;
- overdue exceptions;
- overdue remediation actions;
- multi-period trends;
- decisions needing leadership support.

### Unit or domain view

Enables comparison across units, services, data domains, systems, suppliers, and control groups. Apply identical definitions, data periods, and scoping rules when comparing. Do not rank units by average scores alone when risk exposure and complexity differ.

### Risk-to-control view

Shows relationships from risk ID to control ID, assets, findings, exceptions, and actions. Viewers must see which risks a failed control impacts, what compensating controls remain, who the risk owner is, and when a decision is needed.

### Trend and action view

Tracks:

- controls degrading or improving across periods;
- new, repeat, and overdue findings;
- expiring and renewed exceptions;
- completed actions awaiting retest;
- controls with stale or missing evidence;
- issues concentrated at a supplier or platform;
- incidents linked to failed controls.

The dashboard must display last update timestamp, data refresh status, and warnings when sources are unavailable. Stale data must never be presented as current state.

## Aggregating results and avoiding reporting distortion

When aggregating many controls, avoid calculations that obscure critical insights.

### Selecting the right denominator

Control pass rates must state their denominator. For example:

\[
\text{Effective rate} =
\frac{\text{Controls assessed as effective}}
{\text{Total in-scope and eligible controls}}
\times 100\%
\]

If N/A, unassessed, or evidence-missing controls are excluded from the denominator, report counts and percentages for each group separately. Otherwise, organizations can inflate rates by skipping hard controls or over-excluding scope.

### Do not average away differences in criticality

One failed critical control must not be buried under hundreds of passing low-impact controls. Reports should include dedicated alert rules for:

- critical controls or controls tied to mandatory obligations;
- severe findings;
- residual risk breaching appetite;
- overdue exceptions;
- lack of compensating controls;
- unreliable evidence;
- repeat findings or chronically overdue actions.

### Distinguish count from impact

Finding counts do not fully convey risk severity. One finding may expose many assets or services; many minor findings may trace back to one systemic root cause. Analyze root causes, exposure, assets, scope, and compensating controls.

### Tracking trends

Period-over-period comparisons require consistent definitions and scope. If scoring rules, test samples, inventories, or data sources change, annotate them so readers do not mistake data shifts for actual improvement or degradation.

## Linking control health to risk appetite and the risk register

Control health must help decision-makers understand whether controls bring risk down to acceptable levels. Link outcomes to:

- risk ID and risk scenarios;
- inherent and residual risk;
- appetite, thresholds, and escalation criteria;
- risk owners;
- primary and compensating controls;
- findings, exceptions, and actions;
- risk acceptance decisions and review dates.

When a control fails, assess whether scenario likelihood or impact shifted, whether other controls remain effective, and whether residual risk breaches appetite. If so, escalate per the risk management process rather than merely opening a control-repair ticket.

Conversely, when a control improves, do not automatically lower risk ratings without verifying effectiveness and checking other drivers such as threats, exposure, data, and dependencies. Newly deployed controls may require observation or testing before being credited as effective.

## Findings, exceptions, and remediation actions

Control health reporting must distinguish:

- **Finding:** deviation or deficiency uncovered via testing, monitoring, incidents, or audits.
- **Exception:** approved deviation following formal process, carrying scope, expiration, approver, and compensating controls.
- **Remediation action:** task aimed at fixing root causes or reducing risk.
- **Risk acceptance:** formal decision by an authorized party to accept residual risk.

A finding does not automatically become an exception. Items that cannot be fixed immediately must be assessed and submitted for decision; never relabel findings as exceptions merely to hide failures.

Each remediation action should capture:

- issue description and root cause;
- linked risks, assets, and controls;
- desired outcome;
- accountable owner and supporters;
- priority and due date;
- dependencies and resources;
- completion evidence;
- validator and retest outcomes;
- escalation status if overdue.

Closing a ticket does not mean the control is restored. Verify implemented changes, covered scope, and test criteria. For recurring issues, investigate systemic causes such as weak ownership, poor process design, unsuitable tools, or insufficient capacity.

## Governance and reporting accountability

Control health requires clear accountability from operators up to leadership. A reference model:

| Role | Responsibility |
|---|---|
| Control owner | Accountable for control meeting objectives, maintaining design, resourcing, and remediation |
| Control operator | Executes control activities, generates evidence, and reports deviations |
| Risk owner | Assesses risk impact and decides treatment or acceptance within authority |
| Control assessor/tester | Evaluates design and operation per defined methodology, samples, and criteria |
| GRC/control office | Maintains taxonomy, assessment schedules, workflows, aggregation, and reporting |
| Information Security | Advises on standards, technical risks, and infosec control monitoring |
| Compliance/Legal/Privacy | Interprets obligations and applicable requirements within specialist domain |
| Senior management/Risk Committee | Reviews trends, threshold-breaching risks, resourcing, and escalatable decisions |
| Internal audit | Independently assesses governance, evidence quality, and control effectiveness |

Control owners should not independently certify the effectiveness of their own controls without appropriate testing. For automated controls, specify who owns tool logic, configuration, changes, access permissions, and failure monitoring.

### Reporting cadence

Reporting frequency depends on risk severity and pace of change:

- critical controls may be monitored continuously or monthly;
- medium-risk controls may be assessed quarterly;
- stable, low-risk controls may follow longer cycles;
- critical incidents, severe findings, or overdue exceptions require immediate reporting per escalation thresholds.

These are examples, not mandatory cadences for all organizations. Policy must set schedules, recipients, reporting thresholds, and off-cycle triggers.

## Reporting data quality

Dashboards are trustworthy only when source data is accurate, complete, timely, and traceable. Common issues include incomplete asset inventories, duplicate control IDs, inconsistent statuses, evidence untied to periods, stale tickets, or tool feeds missing environments.

Apply data quality checks:

- validate mandatory fields and ID formats;
- reconcile scope against asset inventory;
- detect duplicates or missing links;
- check timestamps and data periods;
- reconcile workflow status against evidence;
- check sample and criteria completeness;
- designate authoritative sources per metric;
- log data errors and assign owners to fix them.

When data lacks sufficient reliability, disclose limitations and coverage. Never infer that zero findings means healthy controls if the organization lacks testing capability.

## Management control health report structure

Periodic reports should open with context helping readers grasp scope and period, followed by items requiring decisions.

### 1. Executive summary

State count of in-scope controls, status distribution, notable changes from prior period, failed critical controls, out-of-appetite risks, and decisions needing leadership support. Answer what is working, what is deteriorating, potential consequences, and who is addressing it.

### 2. Scope and methodology

State units, services, assets, control domains, data period, sources, sampling method, rating criteria, and limitations. Explain any scope or calculation shifts from prior periods.

### 3. Overall results and trends

Present counts and percentages by status, criticality, unit, and risk category. Show multi-period trends when data is consistent. Avoid single composite scores lacking counts and denominators.

### 4. Material issues

Detail failed controls, critical findings, overdue exceptions, missing evidence, and residual risks breaching thresholds. For each, describe impact, cause, owner, action, and target completion date.

### 5. Actions and decisions

Summarize overdue actions, additional resources needed, dependencies, risk acceptance decisions, and escalations. Separate implementation completion from independent verification.

### 6. Evidence appendix

Link to control inventory, assessment methodology, test outcomes, evidence, finding register, exception register, and action tracker. Appendices enable traceability without overloading the executive body.

## Example: IAM control health report

An organization evaluates privileged access controls on critical systems. The control objective is ensuring only individuals with valid business need hold administrative privileges, with all privileges approved, reviewed, and revoked on time.

In-period inventory identifies 240 in-scope privileged accounts. Reporting shows 228 accounts have owners and valid review evidence; 7 lack refreshed attestation; 3 service accounts are outside the workflow; and 2 accounts hold excess privileges. Operations revoked one account while the other awaits owner confirmation.

Reporting solely "95% of accounts have evidence" can downplay the issue. Management reporting must highlight the 12 gap accounts, including 3 unmanaged service accounts and 2 over-privileged accounts. Given privileged access sensitivity, the risk owner must evaluate scope, recent activity, monitoring controls, and remediation deadlines. The control owner brings service accounts into inventory and completes reviews; the security team verifies privileges post-remediation.

After updates, the team re-audits the full account list, reconciles identity sources, and verifies logs. Only when in-scope accounts are managed, excess privileges resolved, and evidence meets criteria does control status improve.

## Example: backup control health

A customer-data service operates daily backups and periodic restore tests. The dashboard reports 99.5% backup job success in the period. Yet deeper inspection reveals a critical configuration dataset sits outside backup policies and the latest restore test excluded that component.

High job success rates reflect only configured jobs—they do not prove all critical data is backed up. Control health must log a coverage and design effectiveness gap; assess impact if configuration cannot recover; define supplemental backups; execute end-to-end restore tests; and update inventory and control criteria.

Post-remediation, verify not only job success but also configuration data coverage, copy protection, restricted deletion rights, and restore meeting recovery targets. Reports must reflect technical results and service recoverability alike.

## Example: executive control health synthesis

A GRC team compiles a quarterly report across three control domains: IAM, vulnerability management, and backup. Overall effective rate increased versus last quarter. However, patching controls on several critical servers are overdue, an MFA exception nears expiration, and restore test evidence for one service remains unrefreshed.

The executive section must clarify that overall improvement does not eliminate three decision items:

- unpatched critical servers carry exploitation risk and require prioritized remediation plans;
- the expiring MFA exception must be remediated or submitted for renewal with fresh risk assessment;
- the service lacking restore test evidence must execute testing and assess recoverability;
- assigned owners, deadlines, and verification criteria;
- which residual risks require Risk Committee review.

Executive leadership can prioritize resources, require escalation, or accept risk within authority. Reports must make clear who is accountable and when updates return.

## Common mistakes

- **Reporting red/green status only:** lacks scope, denominators, basis, and risk significance.
- **Equating control existence with effectiveness:** policies or tools exist without proven operation.
- **Measuring successful job runs only:** ignores asset coverage, output quality, and exception handling.
- **Counting unassessed as passing:** artificially inflates effectiveness rates.
- **Failing to separate design and operation:** unclear whether to fix control design or execution.
- **Equal weighting across all controls:** masks failures in critical controls.
- **Unlinked from the risk register:** unclear which risk scenarios weak controls affect.
- **Relying solely on self-attestation:** lacks independent checks and source reconciliation.
- **Closing findings upon ticket completion:** skips retesting and effectiveness verification.
- **Ignoring exceptions and overdue actions:** control posture looks healthy while residual risk accumulates.
- **Comparing units with mismatched scopes:** erroneous conclusions due to differing risk, samples, and sources.
- **Omitting update dates:** stale data mistaken for current posture.
- **Reporting numbers without decisions:** leadership cannot tell what needs support or acceptance.

## Self-checking a control health report

Before releasing a report, confirm scope and data period are clear; control inventory has owners and risk links; design and operation criteria are defined; healthy, weak, failed, not assessed, not applicable, and evidence pending statuses are separated; metrics have formulas, denominators, and sources; evidence covers the right period and scope; findings link to risks and assets; exceptions carry authority and expiration; remediation actions have owners, milestones, and retests; the dashboard shows refresh dates and data limits; trends use consistent definitions; critical controls are not masked by averages; and the executive section clearly states impacts, accountability, and required decisions. If readers cannot trace a conclusion back to controls, risks, evidence, and actions, the report lacks sufficient foundation to support governance.
