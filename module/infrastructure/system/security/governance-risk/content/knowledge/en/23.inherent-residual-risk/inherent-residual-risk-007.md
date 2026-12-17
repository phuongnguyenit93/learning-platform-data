# Residual Risk Review

After an organization deploys controls, risk does not automatically disappear. Some measures may not cover all assets, may not operate consistently, or may not address every path to an incident. Technology environments, attack methods, vendors, and business objectives also continue to change. Therefore, the organization must regularly review whether remaining risk levels are still accurate, remain within acceptable limits, and require new actions.

**Residual risk review** is the activity of re-examining the level of risk that remains after accounting for deployed and effective controls. This activity verifies previous assumptions, evaluates changes in assets, threats, vulnerabilities, and controls, compares the risk level against risk appetite and acceptance thresholds, and determines the next decision.

In the **SECURITY_GOVERNANCE_RISK** module, residual risk review connects risk assessment, control effectiveness, acceptance decisions, treatment, and escalation. Outputs must show what risk remains, who owns it, what the assessment basis is, who holds decision authority, and what conditions will trigger the next review. Reviews must be evidence-based and traceable to support governance, auditing, and accountability.

## 1. What is Residual Risk?

**Residual risk** is the portion of risk that still exists after accounting for controls and treatment measures actually applied. Controls can reduce likelihood, reduce impact, or both, yet typically do not eliminate uncertainty completely.

For example, an organization deploys MFA, privileged account management, and access monitoring to protect a customer data system. These measures can reduce account takeover likelihood or shorten detection time. However, risk may still remain from uncovered service accounts, abuse of valid privileges, application authorization flaws, or vendor compromise. The risk remaining after considering operating controls must be assessed and managed.

Residual risk is not synonymous with accepted risk. It is an assessed risk level; acceptance is a governance decision by an authorized person. A residual risk may:

- Sit within appetite and be maintained with appropriate monitoring.
- Exceed acceptance thresholds and require further treatment.
- Be conditionally accepted for a defined timeframe.
- Be escalated because it exceeds authority or requires higher-level decisions.
- Be inconclusive due to missing evidence and require supplemental assessment.

### Distinguishing Concepts

| Concept | Meaning | Key question |
|---|---|---|
| Inherent risk | Risk level before considering the mitigating effect of controls | Without considering controls, how much risk could the scenario pose? |
| Current risk | Risk level under current operating conditions, accounting for actual controls | With controls currently operating, what is the risk level? |
| Residual risk | Remaining risk after accounting for deployed controls or treatment | After existing measures, what risk still remains? |
| Target residual risk | Expected risk level after completing planned measures | If the plan is deployed effectively, what is the expected remaining risk? |
| Risk acceptance | Authorized decision to retain risk under defined conditions and duration | Who decides to retain this risk level and on what basis? |

Some organizations use "current risk" and "residual risk" almost interchangeably. What matters is that internal methodology defines them consistently, records assessment timing, and credits only controls actually deployed with appropriate evidence. Newly proposed or in-progress controls cannot yet be credited as reducing current risk.

## 2. Why Review Residual Risk?

Point-in-time risk assessments reflect only the information and assumptions at that moment. When conditions change, old conclusions may no longer hold. Reviewing residual risk helps the organization:

- Confirm controls remain active and continue covering the right assets, users, data, and environments.
- Detect rising risk from changes in technology, access rights, vendors, or the threat landscape.
- Check whether treatment actions achieved the expected risk reduction.
- Identify invalid assumptions and newly emerging risks.
- Ensure risk acceptance decisions remain within authority and valid.
- Identify risks exceeding appetite for escalation or resource prioritization.
- Provide evidence of management accountability and decision-making processes.
- Help leadership see concentration risk and shared dependencies across multiple systems.

Without reviews, an organization may keep relying on a disabled control, an expired exception, or an outdated vendor assumption. This creates a gap between reported risk and actual risk.

## 3. When Should Reviews Occur?

Residual risk reviews should combine periodic schedules with trigger events. Schedule-only reviews can miss critical changes occurring right after an assessment; incident-only reviews can cause the organization to react too late.

### Periodic Reviews

Frequency should be based on asset criticality, risk level, rate of change, and legal or contractual requirements. Reference examples:

| Risk level or characteristic | Suggested review frequency |
|---|---|
| Critical or above-threshold risk | Continuous or monthly monitoring; formal review on short cycles defined by authority |
| High risk | Quarterly or upon material changes |
| Medium risk | Semi-annually or per approved governance cycle |
| Low risk, infrequent change | Annually or upon trigger events |

These frequencies are illustrative, not mandatory standards for every organization. Organizations must define specific timelines, executors, and reminder or escalation mechanisms for overdue reviews. Critical assets may require higher frequency even when current risk scores are not high.

### Trigger-Based Reviews

Off-cycle reviews must occur when changes could alter likelihood, impact, or control effectiveness. Common triggers include:

- Deployment of new systems, applications, processes, or services.
- Changes in architecture, API integrations, network zones, cloud platforms, or data flows.
- Collection of new data types or increases in data sensitivity, volume, or scope.
- Changes in admin privileges, access models, or connected vendors.
- Discovery of critical vulnerabilities, new attack techniques, or relevant threat intelligence.
- Incidents, signs of intrusion, control failures, or near misses.
- Controls disabled, reconfigured, or failing to run on schedule.
- Remediation actions overdue or failing completion criteria.
- Exceptions or risk acceptance decisions nearing expiration or no longer meeting conditions.
- Vendors changing services, suffering incidents, migrating data, or changing contract terms.
- Changes in laws, contracts, risk appetite, or business objectives.
- Audit, testing, exercise, or independent assessment findings indicating higher risk than previously thought.

Do not wait until the next scheduled review if an event could push risk above thresholds or impact critical services, sensitive data, or mandatory obligations.

## 4. Scope and Inputs of a Review

Before starting, the lead must define the scope and questions the review must answer. A review may focus on one risk, one system, an asset group, a vendor, or a unit's entire risk portfolio.

Scope should specify:

- Risk ID and scenario statement under review.
- Relevant objectives, assets, services, and units.
- Controls credited in the prior assessment.
- Time period and data cutoff timestamp.
- Changes since the previous review.
- Dependencies, vendors, and stakeholders to consult.
- Exclusions and reasons for exclusion.

### Input Records

Reviewers may need to collect:

- Risk register and most recent risk assessment results.
- Records of inherent risk, current risk, and target risk.
- Related risk acceptance decisions, exceptions, and durations.
- Treatment plans, action status, and completion evidence.
- Asset inventories, data classifications, architecture diagrams, and dependencies.
- Control inventories, owners, and effectiveness evaluation results.
- Logs, alerts, incidents, test results, and operational reports.
- Vulnerability info, threat landscape, and vendor updates.
- Applicable legal, contractual, policy, and risk criteria requirements.

Do not simply copy old scores into new records. Verify updated data and evidence, and note sources, timestamps, and information limits.

## 5. Key Questions During a Residual Risk Review

A review must examine both the risk scenario and the measures used to reduce risk. Questions can be organized into six groups.

### Are Scenario and Context Still Accurate?

- Have assets, processes, data, and objectives changed?
- Does the risk event description still reflect how the system operates?
- Are there new threat sources, vulnerabilities, or attack paths?
- Have impact scope, user counts, or sensitivity increased?
- Are there new dependencies or single points of failure not yet accounted for?

### Do Controls Still Exist and Fit?

- Are controls maintained, properly configured, and covering sufficient scope?
- Does design still address the right root cause or event step to prevent?
- Have any controls been modified, disabled, or left dependent on a degraded component?
- Are compensating controls still operating and adequately justified?

### Are Controls Operating Effectively?

- Are activities executed at the right frequency, deadline, and by accountable staff?
- Is evidence complete, accurate, and reflective of the right period?
- Are deviations detected, remediated, and verified?
- Have controls been bypassed or failed to prevent an event?

### Has Residual Risk Changed?

- Do current likelihood and impact differ from the previous review?
- Does the risk level accurately reflect control effectiveness and assumptions?
- Are there new risks, cumulative risks, or shared dependencies to assess?
- Has uncertainty increased due to missing data or environmental shifts?

### Are Governance Decisions Still Valid?

- Is residual risk within appetite and acceptance thresholds?
- Does the approver hold proper authority, and is the decision within its term?
- Have conditions, limits, and compensating measures been maintained?
- Is escalation, additional resources, or a treatment change needed?

### Does the Monitoring Schedule Need Changes?

- Should review or monitoring frequency increase?
- What events will trigger the next re-assessment?
- Who is accountable for monitoring and what is the completion deadline?

## 6. Verifying Controls Before Concluding Residual Risk

Residual risk reviews must distinguish controls actually operating from controls merely described in documents or sitting in plans. If a measure is undeployed, lacks evidence, or does not cover the asset, risk reduction should not be credited as if the measure were effective.

### Three Verification Dimensions

| Dimension | What to verify | Example |
|---|---|---|
| Design | Does the control address the right cause, event, or consequence? | Does MFA protect the right account types and access methods in the scenario? |
| Implementation | Has the control been applied to required assets and scope? | Are all admin accounts and vendor accounts within scope? |
| Operating effectiveness | Is the control executed consistently with evidence during the period? | Are permissions reviewed on schedule and inappropriate permissions revoked? |

A well-designed control covering only part of a system will not reduce risk for the entire scope. A widely deployed control operating inconsistently also cannot be considered fully effective.

### Evidence to Examine

Depending on the scenario, evidence may include:

- Current configurations, asset inventories, and coverage reports.
- Access logs, change logs, alerts, and privileged access usage logs.
- Approval, review, revocation, and exception handling records.
- Vulnerability scan results, penetration tests, and configuration reviews.
- Backup reports, test restore results, and actual recovery times.
- Exercise results, response tests, and incident handling records.
- Vendor records, contract terms, and monitoring evidence.
- Inspection minutes, owner sign-offs, and independent assessment results.

Evidence reliability must be evaluated by source, timestamp, completeness, scope, and tamper resistance. A configuration snapshot shows state only at capture time; it does not by itself prove continuous operation over the period.

### Handling Missing Evidence

If a critical control cannot be verified, explicitly record "insufficient evidence," identify missing information, and assign an accountable person to supplement it. Do not automatically assume the control operates well. Depending on risk level, the organization may temporarily keep or raise the rating, apply compensating measures, increase monitoring, or escalate for decision.

## 7. Re-Assessing Likelihood and Impact

After verifying context and controls, re-assess the two core risk components. Do not retain old scores merely because no incident has occurred.

### Likelihood

Likelihood must consider exposure, actor activity and capability, vulnerabilities, event paths, preventive controls, and operating evidence. Changes that can increase likelihood include:

- Assets exposed to the Internet or given new connections.
- Exploitable vulnerabilities emerging in components in use.
- Expanded access rights or unreviewed privileged accounts.
- Disabled preventive controls or numerous exceptions.
- Vendors or dependent services showing signs of security degradation.
- New attack methods reducing the effectiveness of existing controls.

Likelihood may decrease if the organization proves attack paths were removed, controls improved, coverage expanded, and effectiveness verified during the period. Having no incidents over a short time is insufficient to conclude likelihood dropped.

### Impact

Impact must be re-assessed when asset value, data volume, customer counts, service scope, obligations, or business objectives change. A system may remain technically unchanged yet incident impact grows because it starts processing more sensitive data or becomes a critical process component.

Dimensions to consider include:

- Operational impact and outage duration.
- Direct and indirect financial loss.
- Effects on customers, staff, and partners.
- Legal, privacy, and contractual obligations.
- Reputation, trust, and strategic objectives.
- Human safety or environmental impact where digital systems connect to physical operations.

### Uncertainty Levels

If new data increases or decreases assessment confidence, document it. Missing data does not mean low risk. Ranges, multiple scenarios, or qualitative assessments may be needed until sufficient evidence exists.

## 8. Residual Risk Review Methods

Organizations may use qualitative, semi-quantitative, or quantitative methods, provided criteria are consistent and fit available data.

| Method | Usage in review | Notes |
|---|---|---|
| Qualitative | Compare likelihood and impact levels on descriptive scales | Define levels and record rationale; do not merely pick labels |
| Semi-quantitative | Use scores or matrices to compare before and after controls | Do not treat score products as exact probabilities |
| Quantitative | Update models for frequency, loss, distributions, or exceedance probability | Requires data, assumptions, validation, and model governance |
| Scenario-based | Compare baseline, adverse, and post-treatment conditions | Clearly state differences among assumptions |

### Before and After Control Comparison

A tracking table may record:

| Component | Before controls | Current after controls |
|---|---|---|
| Scenario | Event and consequence description | Confirm whether scenario remains suitable |
| Likelihood | Estimated under pre-control conditions | Assessed per actual exposure and controls |
| Impact | Potential consequences per asset and objective | Re-assessed when scope or value changes |
| Controls | Control effects not credited | Credit only deployed controls with rationale |
| Risk level | Inherent risk | Current/residual risk |

Do not subtract an arbitrary percentage from inherent risk to produce residual risk. When using a matrix, re-score likelihood and impact per defined criteria, state which control changed which component, and explain the rationale.

### Target Risk vs. Actual Risk

If treatment plans are incomplete, distinguish:

- **Current residual risk:** based on controls actually operating.
- **Target residual risk:** expected level after completing the plan.

For example, the organization plans to deploy PAM next quarter. Before PAM is deployed and verified, target risk must not be used as current residual risk. Records must separately log in-progress actions, deadlines, and expected risk levels.

## 9. Comparing Residual Risk Against Appetite and Thresholds

Review results must be compared against approved risk appetite and thresholds. Appetite describes the type and amount of risk the organization is willing to pursue or retain to achieve objectives; acceptance thresholds define concrete boundaries for decisions and escalation.

Results can be categorized as follows:

| Result | Meaning | Governance action |
|---|---|---|
| Within threshold | Residual risk sits within approved limits and control conditions are maintained | Continue monitoring, record decision and review schedule |
| Near threshold | Risk remains within limits yet trends upward or has a thin safety margin | Increase monitoring, set alert indicators, and prepare treatment options |
| Exceeds threshold | Residual risk is higher than permitted | Create treatment plan, escalate, and request decision per authority |
| Indeterminate | Insufficient evidence or unreliable data | Supplement assessment, apply prudent measures, and set deadline |
| Unmet mandatory obligation | Legal, contractual, or policy requirements are not met | Escalate via compliance process and treat per applicable requirement |

Do not use a composite score to mask severe impacts or mandatory obligations. A low-probability risk capable of causing unacceptable consequences may still require escalation. Decisions must consider severity, nature, timeframe, and context.

## 10. Post-Review Options

A review does not end with updating scores. Results must lead to appropriate decisions.

### Maintain Controls and Accept Residual Risk

If risk sits within threshold, an authorized person may decide to maintain controls and accept the remaining level. Records must state risk level, rationale, approver, duration or review cycle, monitoring conditions, and events invalidating the decision.

### Add or Improve Controls

If risk exceeds threshold, the organization can increase coverage, improve design, raise frequency, automate, add protective layers, or enhance detection and response capabilities. Plans must specify owners, resources, deadlines, and completion evidence.

### Avoid or Alter Activity

If risk cannot be reduced to a suitable level, the organization can halt, narrow, or change the risk-creating activity. For example, retire a public admin interface or stop processing a data type if protective requirements cannot be met.

### Share or Transfer Part of Risk

Contracts, insurance, or vendor agreements can allocate part of liability or loss. However, transfer does not eliminate the organization's own accountability to data, customers, or legal duties. Vendor dependency risks must also be assessed.

### Escalate

If risk exceeds authority, has cross-unit impact, or requires budget, priority, or exception approval decisions, the risk owner must escalate. Escalation must state the required decision, deadline, and impact of inaction.

## 11. Residual Risk Acceptance Decisions

Risk acceptance is an accountable decision, not a status toggle in a tool. The approver must understand remaining risk, treatment options, potential consequences, and evidence limitations.

### Required Contents of Acceptance Records

- Risk ID and scenario statement.
- Assets, services, data, and objectives potentially affected.
- Residual risk level and assessment methodology.
- Operating controls, limits, and evidence.
- Rationale for accepting rather than treating further or avoiding.
- Options considered and the impact of each option.
- Risk owner and approver per authority.
- Acceptance duration, next review date, and expiration conditions.
- Alert indicators, compensating measures, and contingency plans.

### Acceptance Authority

Authority must be defined by risk level, asset type, impact, and appetite. Risk owners may propose and monitor; leadership or delegated governance bodies decide within approved limits. Information security and risk governance teams advise, challenge assumptions, and oversee. They do not automatically hold authority to accept risk on behalf of risk owners.

Internal audit independently evaluates processes and evidence; it should not assume approval or management roles over risks it must later audit.

### Time-Bound Acceptance

Risk may be accepted for a limited time when long-term measures take time to deploy or clear operational reasons exist. Record expiration date, maintenance conditions, compensating measures, and accountable owner. Upon expiration without a new decision, escalate or treat per approved rules; do not renew automatically.

An acceptance decision does not alter the nature or severity of the risk. It only confirms that the organization, through an authorized person, decides to retain the risk under the stated conditions.

## 12. Responsibilities During Review

Residual risk reviews require coordination among those who understand assets, control operators, risk owners, and decision-makers.

| Role | Responsibility |
|---|---|
| Risk owner | Initiates or coordinates review, confirms scenario, assesses residual risk, and proposes decisions |
| Asset/service owner | Confirms value, scope, changes, and operational impact |
| Control owner | Supplies evidence, confirms design/implementation/operation, and reports deviations |
| Operations unit | Supplies technical data, logs, incidents, and remediation status |
| Information security | Supports assessing threats, vulnerabilities, controls, and technical measures |
| Risk governance function | Maintains methodology, checks consistency, tracks thresholds, and aggregates reports |
| Legal/compliance/privacy | Assesses legal, contractual, and privacy obligations and impacts |
| Authorized leadership | Approves plans, resources, and acceptance decisions within delegated scope |
| Internal audit | Independently assesses quality of processes, records, and decision execution |

In the three-lines model, the first line manages operational risks and maintains controls; the second line supports, monitors, and challenges risk management; the third line provides independent assurance. Specific assignments may vary, yet avoid letting oversight or audit functions become risk owners in place of business units.

## 13. Residual Risk Review Process

A review process can follow these steps:

### Step 1: Initiate and Define Scope

Identify whether the review is periodic or trigger-driven. Select risk ID, assets, scenario, assessment period, and participants. Define questions or decisions to support.

### Step 2: Collect New Information

Gather data on changes in systems, assets, vendors, threats, incidents, controls, remediation actions, and obligations. Compare against the prior assessment to spot changes.

### Step 3: Verify Controls

Inspect design, coverage, and operating effectiveness of credited controls. Separate operating controls from in-progress, planned, or under-evidenced controls.

### Step 4: Re-Assess Scenario

Confirm assets, threat sources, vulnerabilities, event, and consequences. Add or split scenarios if new event paths emerge or impact scope changes substantially.

### Step 5: Assess Likelihood and Impact

Use current criteria to assess likelihood and impact. State evidence, assumptions, uncertainty, and reasons for changes from the previous review.

### Step 6: Determine Residual Risk

Combine assessment results with actual control effectiveness. Do not credit undeployed measures as effective. Record current and target levels separately if actions remain in progress.

### Step 7: Compare with Appetite and Thresholds

Determine whether risk is within threshold, near threshold, exceeds threshold, or inconclusive. Verify mandatory obligations and prior acceptance conditions.

### Step 8: Propose and Approve Decision

Propose maintain, treat, avoid, share, or conditionally accept. Submit to proper authority along with options, resources, timelines, and consequences of inaction.

### Step 9: Update Records and Assign Accountability

Update the risk register, decision, owner, actions, deadlines, evidence, and next review schedule. Notify relevant stakeholders per information classification.

### Step 10: Monitor and Re-Assess

Monitor indicators, acceptance conditions, treatment progress, and triggers. Reopen the assessment if assumptions fail, controls break, or risk breaches thresholds.

```mermaid
flowchart TD
    A[Scheduled date or trigger event] --> B[Define scope and collect new information]
    B --> C[Verify controls and evidence]
    C --> D[Re-assess scenario, likelihood, and impact]
    D --> E[Determine current residual risk]
    E --> F{Compare with appetite and thresholds}
    F -->|Within threshold| G[Propose maintain and monitor]
    F -->|Exceeds threshold| H[Propose treatment or escalate]
    F -->|Insufficient basis| I[Supplement evidence and prudent measures]
    G --> J[Approve per authority]
    H --> J
    I --> J
    J --> K[Update risk register and assign actions]
    K --> L[Monitor conditions and triggers]
    L --> A
```

## 14. Records and Evidence to Maintain

Review records must allow others to understand how risk changed, based on what information, and who decided. A record may include:

| Field | Content |
|---|---|
| Risk ID | Identifier in the risk register |
| Review date and reason | Periodic or trigger-driven |
| Owners | Related risk, asset, and control owners |
| Scenario and scope | Assets, event, consequences, and assessment boundaries |
| Changes since last review | Assets, threats, vulnerabilities, vendors, obligations, or controls |
| Verified controls | Design, implementation, operation, scope, and evidence |
| Likelihood and impact | Current levels, criteria, rationale, and assumptions |
| Inherent and residual risk | Inherent level, remaining level, and assessment timestamp |
| Appetite comparison | Within threshold, near threshold, exceeds threshold, or indeterminate |
| Decision | Maintain, treat, avoid, share, accept, or escalate |
| Approver | Authorized person and decision date |
| Actions | Assignee, deadline, resources, and completion criteria |
| Monitoring conditions | Indicators, alert thresholds, and triggers |
| Next review schedule | Expected date or early review conditions |

Evidence may include control reports, configurations, logs, test results, meeting minutes, approvals, exception logs, incident reports, and completion sign-offs. Records require timestamps, provenance, appropriate access controls, and change history.

Do not save only the new risk score. Retain reasons for changes, updated assumptions, supporting evidence, and approvers to allow cross-period comparisons.

## 15. Example: Residual Risk Review of Vendor Access

An enterprise allows a vendor to remotely support a customer management system. The risk scenario is support account compromise or misuse to access customer data.

### Previous Assessment

The organization deployed MFA, individual accounts per technician, system owner approval, and session logging. Residual risk was rated medium because access could still be used during support windows and data export activity was not fully monitored.

### Changes Since Last Review

The vendor changed support staff and added a new management service. Some support sessions were still granted privileges via a shared group; records showed two accounts were not revoked on time after tickets closed. An anomalous login alert fired, yet there was no evidence confirming the operations team handled it.

### Control Verification

The review team confirmed MFA remained enabled for most accounts, yet coverage was incomplete. Approvals still existed, though the support closure process did not automatically revoke privileges. Session logs were retained, yet alerts lacked clear assignees. Thus, design had gaps, implementation had incomplete coverage, and operating effectiveness was inconsistent.

### Residual Risk Re-Assessment

Likelihood was assessed as increased due to unrevoked accounts and unhandled alerts. Impact remained severe because the system holds customer data. Residual risk was re-assessed as high and exceeded internal thresholds in this example.

### Decision and Monitoring

The risk owner escalated to require:

- Immediate revocation of unneeded accounts and verification of all technician privileges.
- Per-request privilege granting, time limits, and automatic revocation upon session close.
- Assigning alert handlers and handling SLAs.
- Restricting data export capability and reviewing session logs.
- Re-assessing after completion and verifying evidence.

During remediation, authorized leadership may require compensating measures such as suspending non-essential access or requiring additional per-session approval. Risk is rated lower only after controls are deployed and backed by operating evidence.

## 16. Example: Residual Risk Review of Backup and Recovery

An order processing service carries risks of data loss or disruption from malware. The organization deployed daily backups, isolated copies, and recovery procedures. The previous assessment concluded residual risk was low to medium.

During the review period, backup reports showed daily jobs still succeeded. However, the last restore test occurred over a year ago; a new architectural change made the transaction database depend on an encryption key service not yet included in recovery procedures. Additionally, actual recovery time during a minor incident exceeded the RTO target.

This information alters the control effectiveness assessment. Successful backup jobs do not prove the entire service can recover. The organization must run end-to-end restore tests, add the key service to recovery procedures, verify data integrity, and update RTO/RPO if business objectives changed.

While awaiting verification, residual risk must be assessed conservatively. Improvement plans and target residual risk must be recorded separately. Only after successful representative recovery testing and dependency handling does the organization have a basis to review adjusting residual risk.

## 17. Metrics for Monitoring Residual Risk Review Quality

Metrics help leadership evaluate whether the organization reviews risks on time, with substantiation, and addresses threshold breaches.

| Metric | Meaning | Interpretation notes |
|---|---|---|
| Percentage of critical risks reviewed on time | Review activity coverage | Define denominator and approved exemptions |
| Percentage of records with updated control evidence | Degree of evidence-based assessment | Check quality, scope, and timestamps of evidence |
| Count of above-threshold risks lacking decisions or plans | Governance gaps to prioritize | Analyze age and accountable level |
| Count of acceptance decisions expiring or overdue | Risks potentially retained without fresh review | Alert ahead of expiration and escalate upon expiry |
| Verified treatment action rate | Degree of gap closure backed by evidence | Do not rely solely on self-reported status |
| Count of assessments reopened due to changes or incidents | Volatility and responsiveness | Increases may reflect better monitoring or worsening risk environment |
| Percentage of risks with assigned owners and next review dates | Clarity of accountability | Verify owners actively accept responsibility |
| Count of recurring or escalating risks across cycles | Sign controls have not addressed root cause | Examine root causes and shared dependencies |

Each metric needs a definition, data source, frequency, owner, and action threshold. Do not use review completion rate as the sole proxy for quality. A record updated on time without fresh evidence or without reviewing acceptance decisions may still fail to reflect actual risk.

## 18. Common Mistakes

- **Treating residual risk as accepted risk:** residual risk is an assessment result; acceptance is an authorized decision.
- **Crediting undeployed controls:** plans or commitments do not create current risk reduction.
- **Keeping old scores because no incident occurred:** short-term absence of incidents does not prove likelihood decreased.
- **Reviewing only on schedule:** can miss new vulnerabilities, architectural changes, or vendor incidents.
- **Reviewing only technical controls:** processes, people, contracts, and dependencies can also alter risk.
- **Failing to verify evidence:** verbal confirmations or policy documents do not prove controls are operating.
- **Confusing current residual risk with target residual risk:** expected post-action levels are not current levels.
- **Accepting risk indefinitely:** decisions need an approver, conditions, duration, and review triggers.
- **Not escalating when exceeding thresholds:** risks may sit at levels lacking authority.
- **Closing risks when actions are only done on paper:** verify effectiveness and re-assess remaining levels.
- **Not saving reasons for changes:** missing rationale prevents others from understanding or checking conclusions.

## 19. Executing a Review in Practice

When a scheduled date arrives or a trigger occurs, the accountable lead can follow this sequence:

1. **Select risk and scope:** identify risk ID, assets, scenario, timeframe, and review reason.
2. **Gather changes:** check new incidents, vulnerabilities, architecture, data, vendors, requirements, and objectives.
3. **Verify controls:** examine design, coverage, operation, exceptions, and evidence.
4. **Re-assess likelihood and impact:** use the same approved criteria, stating rationale and uncertainties.
5. **Determine current residual risk:** credit only controls actually operating; separate target residual risk.
6. **Compare with appetite:** classify as within threshold, near threshold, exceeds threshold, or insufficient basis.
7. **Propose decision:** maintain, treat, avoid, share, conditionally accept, or escalate.
8. **Approve per authority:** record decision-maker, rationale, conditions, and duration.
9. **Update records:** save evidence, actions, owners, indicators, and next review schedule.
10. **Monitor and reopen as needed:** conduct early review upon events altering assumptions or control effectiveness.

Residual risk review helps the organization maintain a risk picture aligned with current operating conditions. When controls are verified with evidence, changes are examined, risk levels are compared with appetite, and decisions are assigned to proper authority, the organization knows which risks need further treatment, which can be accepted, and when re-assessment is required. This forms the basis for managing remaining risk continuously, transparently, and accountably.
