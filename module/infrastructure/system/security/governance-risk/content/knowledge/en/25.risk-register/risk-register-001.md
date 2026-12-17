# What is a Risk Register

## Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose, scope, and role of a risk register in information security risk governance.
- Distinguish the risk register from an asset inventory, incident log, risk matrix, and risk treatment plan.
- Identify the required information fields to record a risk completely, consistently, and traceably.
- Describe the lifecycle of a risk record from identification, assessment, and treatment to monitoring and closure.
- Delineate responsibilities among the risk owner, asset owner, control operator/implementer, and approval authorities.
- Use the risk register to aggregate, prioritize, report, and support governance decisions.

## 1. What is a Risk Register?

A **risk register** is a structured record used to document, manage, and track the risks an organization has identified. Each risk is stored as a record with an identifier, scenario description, affected scope, assessment, owner, control measures, treatment decision, and current status.

In information security risk governance, the risk register brings together scenarios that can affect the confidentiality, integrity, and availability of information and systems, as well as business objectives, legal obligations, contracts, privacy, and reputation. It helps the organization see where risks exist, who is accountable, what priority level is needed, how treatment is progressing, and what decisions remain pending.

A risk register is not merely a list of technical issues. A good record describes the relationship between cause, event, and consequence. For example, “unpatched server” is a technical weakness or finding. A more complete risk scenario would be: “Because the remote access gateway server is running a vulnerable version and is exposed on the Internet, an external actor could exploit it to gain control, then access internal data and services, leading to operational disruption and information disclosure.”

The risk register serves as a governance information source to support decision-making. Leadership can use it to understand risk trends, identify issues exceeding risk appetite, allocate resources, review exceptions, and track treatment progress. The information security team and business units can use it to coordinate, avoid duplicate assessments, and ensure risks are not forgotten when personnel or systems change.

## 2. Why Does an Organization Need a Risk Register?

Without a unified management record, risk information is often scattered across emails, meeting minutes, test reports, vulnerability trackers, project records, and incident management systems. Different teams may use different naming conventions, scoring methods, and descriptions. One issue might be recorded multiple times by different teams, while another significant risk has no accountable person.

A risk register creates a shared reference point for the organization to:

- **See the overall risk picture:** aggregate risks by unit, asset, process, risk type, or materiality level.
- **Establish accountability:** clearly record who is accountable for the risk, who executes actions, and who has approval authority.
- **Prioritize resources:** focus on risks exceeding risk appetite, having major impact, persisting for a long time, or trending upward.
- **Track treatment:** link risks to plans, deadlines, metrics, evidence, and acceptance decisions.
- **Support coordination:** allow units to understand dependencies and cross-departmental risks.
- **Maintain continuity:** preserve assessment and decision history when owners, staff, or vendors change.
- **Provide governance evidence:** support management reviews, audits, and appropriate oversight activities.

A risk register is only useful when its information is maintained and used in actual decisions. A table with many rows but no owners, no reviews, or no reflection of current control status creates a false sense of security.

## 3. Distinguishing the Risk Register from Other Records

The risk register relates to many management records, but each record answers a different set of questions.

| Record / Tool | Primary Content | Questions Answered |
|---|---|---|
| Risk register | Risk scenarios, assessments, owners, controls, treatment, and status | What risks is the organization facing and how are they being managed? |
| Asset inventory | Information assets, systems, services, owners, locations, and criticality | What assets does the organization have to protect? |
| Incident log | Occurred incidents, timestamps, scope, handling, and outcomes | What happened and how did the organization respond? |
| Vulnerability list | Technical weaknesses, versions, severity, and remediation status | Which components have vulnerabilities that need fixing? |
| Risk matrix | How likelihood and impact are combined to classify risk levels | What level is the risk rated at according to the assessment methodology? |
| Risk treatment plan | Treatment actions, assignees, resources, deadlines, and completion criteria | What needs to be done to modify the risk and who will do it? |
| Risk report | Summary of trends, material issues, required decisions, and status | What does leadership need to know and what decisions are needed? |

Records can be linked together. A vulnerability finding can serve as evidence for a risk; an incident can change likelihood or impact; an asset can relate to multiple scenarios; a treatment plan can address one or more risks. Linking via stable identifiers or references avoids duplicating information and preserves provenance.

Not every technical finding needs to become a separate risk record. It is necessary to evaluate whether the finding represents a scenario that could affect objectives, overlaps with an existing risk, or should be managed within a specialized operational process. Conversely, a single risk may encompass multiple related vulnerabilities, assets, and controls.

## 4. Structure of a Risk Record

The organization needs to define a template and field set appropriate for its size, assessment methodology, and reporting needs. A record typically includes the following information groups.

### 4.1. Identification and Description

- **Risk ID:** unique, stable identifier that is never reused for another risk.
- **Risk title:** concise, conveying the main topic or consequence.
- **Scenario description:** cause, event, and potential consequence.
- **Risk category:** groups such as people, process, technology, data, vendor, compliance, or environment.
- **Date identified and source:** time of discovery and the person or activity providing the information.

Descriptions should use clear language understandable by both business and technical stakeholders. Avoid overly generic titles such as “IT risk,” “security risk,” or “weak system.”

### 4.2. Scope and Context

Record the relevant assets, services, processes, units, locations, data, and third parties. Link to asset IDs or service IDs in the corresponding inventory where applicable. State the affected business objectives so readers understand why the risk matters.

A risk may affect multiple assets or multiple units. In such cases, the record should specify the primary scope, key dependencies, and coordinating parties. If the scope is too broad or encompasses multiple scenarios with different causes, impacts, and owners, split them into separate records and link them through a shared relationship.

### 4.3. Risk Assessment

Assessment fields typically include:

- Likelihood and rationale for selecting the level.
- Impact across relevant dimensions such as confidentiality, integrity, availability, financial, legal, customer, and reputation.
- Inherent, current, and residual risk levels if the organization's methodology uses these states.
- Confidence level, assumptions, missing data, and assessment date.
- Comparison against risk appetite, tolerance, or risk limits.

Do not record only a composite score while omitting the rationale. Reviewers need to understand why likelihood was rated at that level, which consequences determined the impact level, and which controls were taken into account.

### 4.4. Ownership and Accountability

Every risk must have a clearly designated **risk owner**. The risk owner is accountable for monitoring, proposing treatment, reporting changes, and escalating risk acceptance decisions according to authority. This person does not necessarily implement technical measures directly.

In addition to the risk owner, records may capture the asset or process owner, plan coordinator, action owner, approver, and advisory unit. If a delegate or backup exists, document it clearly so tracking is not disrupted when the primary owner is absent or leaves the organization.

### 4.5. Controls and Treatment

Document existing controls, implementation status, effectiveness evidence, and remaining gaps. Link to the treatment plan including the treatment option, specific actions, responsible person, resources, deadlines, metrics, and verification criteria.

Distinguish current controls from proposed measures. A purchased tool or an approved plan does not yet prove the risk has been reduced. Only update the risk level after the measure has been implemented and verified according to the established methodology.

### 4.6. Status and History

Status indicates which stage the record is in—for example, newly identified, under assessment, awaiting decision, in treatment, pending verification, accepted with a time limit, under monitoring, or closed. Status names must be clearly defined so all units use them consistently.

Record the last updated date, updater, next review date, rating change history, approval decisions, and closure reason. Do not overwrite critical history in a way that prevents the organization from explaining why the risk level or decision changed.

## 5. Example of a Risk Record

The following table illustrates a simplified record. Names, IDs, and ratings in the example are purely illustrative of structure; organizations must use their own identifiers and criteria.

| Field | Illustrative Content |
|---|---|
| Risk ID | RSK-024 |
| Title | Unauthorized access to the customer data warehouse |
| Category | Technology and data |
| Scenario description | Because service accounts have broad privileges and credentials have not been rotated on time, an actor could compromise an account, access customer data, and expose personal information |
| Affected objectives | Protect customer data, maintain trust, and meet information protection obligations |
| Scope | Cloud customer data warehouse and applications consuming the data |
| Risk owner | Head of unit responsible for customer data |
| Existing controls | Identity management, access logging, authorization, and secrets management process |
| Gaps | Some accounts hold privileges exceeding operational need; credential review and rotation are overdue |
| Current assessment | Likelihood: 4; Impact: 5; Overall rating per approved matrix: High |
| Treatment objective | Reduce privileges, eliminate unnecessary accounts, and enhance anomaly detection |
| Treatment | Modify the risk via least privilege, strong authentication, credential rotation, and monitoring |
| Action owner | Platform team and data management team |
| Target completion date | Per approved plan |
| Residual risk | Assess after verifying measures; submit for acceptance if still above limits |
| Status | In treatment |
| Next review | Per risk governance schedule or upon material change |

This example shows that a record needs to connect the scenario description with objectives, assets, controls, assessment, owner, and actions. Writing only “broad access privileges” without describing consequences and accountability makes it hard for readers to know whether the issue needs prioritization or who holds decision authority.

## 6. Risk Register Management Lifecycle

The risk register is maintained through a continuous lifecycle. The steps below describe a reference workflow; organizations may combine certain steps to fit their governance model.

### Step 1: Identify and Create the Record

Risks may be discovered through risk assessments, audits, incidents, penetration testing, vendor reviews, system changes, asset management activities, or reports from business units.

Upon identification, check whether a similar record already exists. If so, update or link to the existing record to avoid duplication. If it is a new risk, assign an identifier and record the scenario description, scope, discovery source, submitter, and identification date.

### Step 2: Verify and Assign Ownership

Verify that the assets, processes, and context are genuinely within scope. Identify the person or role with authority to manage the affected objectives. The risk owner must be confirmed and should not be automatically assigned to Information Security or IT merely because they discovered the issue.

If an owner has not yet been determined, set the status to pending assignment, specify the management level required to decide, and track until completed. For severe risks, designate an interim point of contact to coordinate protective measures while awaiting formal assignment.

### Step 3: Assess the Risk

Describe causes, events, and consequences; gather evidence; assess likelihood, impact, and risk level according to the organization's methodology. Document assumptions, confidence level, existing controls, and assessment date.

If data is insufficient, do not automatically rate the risk as low. Explicitly record information gaps, the person responsible for verification, and the deadline. Interim measures may be applied if potential consequences are severe.

### Step 4: Compare Against Appetite and Prioritize

Compare results against risk appetite, limits, and tolerances. Determine which risks require immediate treatment, which need a monitoring plan, and which must be escalated to an authorized level. Beyond scores, consider mandatory obligations, customer impact, duration of exposure, cross-unit dependencies, and trends.

### Step 5: Develop and Approve the Treatment Plan

Document the treatment option, objectives, actions, assignees, resources, deadlines, dependencies, and required evidence. The risk owner coordinates with relevant units to propose the plan. An authorized approver signs off according to risk level and budget limits.

If the decision is to retain the risk, document the rationale, approver, validity period, monitoring measures, and review conditions. Risk acceptance must not be used to waive legal obligations or mandatory requirements.

### Step 6: Track Implementation and Verify

Update progress against agreed milestones. Record implementation evidence and test results. When measures are completed, the responsible party verifies whether the control operates across the intended scope and achieves its objective.

Do not close an action solely because the assignee reports it is done. Require appropriate evidence such as configurations, test results, logs, access review records, or business owner sign-off.

### Step 7: Assess Residual Risk

After controls are implemented and verified, reassess likelihood and impact. Record the residual risk level, unresolved limitations, and any new risks introduced by the treatment. Compare against risk appetite and escalate for decision if limits are exceeded.

### Step 8: Review, Close, or Reopen

Review periodically and upon trigger events such as incidents, architectural changes, vendor changes, regulatory updates, audit findings, or ownership changes. Close a record only when the risk has been eliminated, the activity has ceased and related obligations have been addressed, or per closure rules approved by the organization.

If changing conditions cause the risk to re-emerge, reopen the record or create a new record linked to the prior history. Do not delete history and erase the trail of past decisions.

## 7. Data Quality Management in the Risk Register

Because the risk register underpins reporting and decision-making, data quality is critical. Organizations must define mandatory fields, naming conventions, rating scales, statuses, linking rules, and update procedures.

### 7.1. Clear Scenario Descriptions

A good description states:

1. **Cause:** the condition or weakness creating the opportunity for the event.
2. **Event:** what could happen.
3. **Consequence:** which objectives, assets, services, or stakeholders could be affected.

Insufficiently clear example: “Data loss risk.”

Clearer example: “Because online backups share credentials with the production environment and lack immutable copies, malware could delete or encrypt both primary data and backups, preventing the organization from restoring services within the target recovery time.”

Descriptions should be specific enough to assess and assign accountability without cramming every technical detail into the title field. Sensitive details can be stored in referenced records with access controls.

### 7.2. Consistent Terminology and Scales

Units must use the same definitions for likelihood, impact, risk level, confidence, and status. If one unit uses “High” to indicate impact while another uses “High” for the composite rating, organization-wide reporting will cause confusion.

Every change to a scoring methodology must have a version and effective date. When the methodology changes, assess its effect on existing records to avoid invalid comparisons across periods.

### 7.3. Avoiding Duplication and Fragmentation

Two records may be duplicates if they describe the same scenario, asset, cause, and consequence. However, do not merge risks merely because they fall under a shared category like “vendor risk.”

When deciding whether to merge or split, consider:

- Are the causes and events the same?
- Are the consequences and affected objectives the same?
- Are the owner and treatment authority the same?
- Can the treatment measures and tracking metrics be managed together?
- Would merging obscure a severe scenario or create tracking difficulties?

If multiple risks stem from a common cause, they can be linked using a root-cause ID or risk group. It is not necessary to collapse everything into one giant record.

### 7.4. Checking Completeness and Currency

An active record should have an owner, assessment date, risk level, status, treatment action or decision, next review date, and supporting evidence. Records missing information need an assigned person to complete them and a deadline.

Validation rules can be established such as:

- Do not allow an active record to lack a Risk ID or scenario description.
- Do not leave High or Very High risks without an owner and an action plan.
- Do not accept a “Treated” status without verification results.
- Do not allow risk acceptance decisions to expire without review.
- Do not allow records to go overdue for review without a documented reason and accountable person.

## 8. Organizing the Risk Register Across Multiple Views

A single risk register can be filtered or aggregated across multiple dimensions while still relying on the same underlying record set.

| View | Purpose of Use | Example Governance Questions |
|---|---|---|
| By unit | Identify accountability and support needs | Which unit has the most risks exceeding appetite or overdue actions? |
| By asset / service | Identify concentration points and assets facing multiple risk scenarios | Which critical systems are exposed to multiple risks simultaneously? |
| By risk type | Analyze trends and common causes | Are vendor, people, or technology risks increasing? |
| By rating level | Prioritize resources and report exceptions | Which high risks lack a treatment plan or approval? |
| By owner | Track accountability and workload | Which owner is managing the most overdue actions? |
| By treatment status | Track progress and treatment effectiveness | How many plans are awaiting verification or delayed? |
| Over time | Analyze trends and duration of exposure | Did the risk level decrease after implementing measures? |
| By vendor | Examine concentration risk and third-party dependencies | Is a single vendor affecting multiple critical services? |

Views must be generated from data with shared definitions. If units maintain separate spreadsheets without synchronizing IDs and fields, enterprise-wide aggregation will not be reliable.

## 9. Reporting from the Risk Register

The risk register holds detailed data; risk reporting must select information appropriate for the audience and the decisions required. Senior leadership typically needs trends, risks exceeding appetite, impact on objectives, pending decisions, and resource needs. Risk owners need action lists, deadlines, evidence, and events requiring review. Operational teams need details specific enough to execute controls.

A periodic report may include:

- Total active risks by rating level and unit.
- High or Very High risks, along with changes compared to the previous period.
- Risks exceeding appetite, limits, or with acceptance decisions nearing expiration.
- Overdue actions, actions pending verification, and reasons for delay.
- Newly identified risks and closed or reopened risks.
- Trends, common causes, and concentrated dependencies.
- Decisions, resources, or support requiring leadership approval.

Do not report only the total count of risks. Counts can increase because the organization improved its identification capability, not necessarily because the posture worsened. Examine changes in severity, data quality, duration of exposure, affected scope, and treatment effectiveness.

### 9.1. Selected Governance Metrics

Reference metrics include:

| Metric | Interpretation | Caveats in Interpretation |
|---|---|---|
| Percentage of risks with valid owners | Records with active owners divided by total active records | Verify authority and confirm that the owner has acknowledged accountability |
| Percentage of risks reviewed on time | Records updated within the prescribed cycle | Perfunctory reviews do not equate to quality assessments |
| Number of risks exceeding appetite | Risks whose current level exceeds appetite or limits | Analyze severity and duration above the limit |
| Percentage of overdue treatment actions | Incomplete actions past deadline divided by total open actions | Categorize by risk level and root cause of delay |
| Percentage of verified plans | Plans with effectiveness confirmation evidence divided by total plans reported complete | Do not rely solely on self-reported status as evidence |
| Number of acceptance decisions nearing expiration | Decisions requiring review in the upcoming period | Notify ahead of expiration and identify the approver |
| Mean time to remediate / age of high risks | Time from identification to rating reduction or closure | Examine distribution and long-standing outliers |

Metrics require definitions, data sources, owners, frequency, scope, and exception-handling rules. A single metric should not become an isolated optimization target that incentivizes units to close risks prematurely or downgrade ratings to improve reports.

## 10. Governance, Access Rights, and Information Protection

A risk register may contain sensitive information such as vulnerabilities, weak configurations, critical assets, single points of failure, exposure levels, and remediation plans. If shared with the wrong audience, the governance record itself can increase risk.

The organization needs to define:

- Who is permitted to create, edit, view, approve, and close records.
- Who can view technical details versus who only needs summary information.
- How data, change logs, and approval histories are protected.
- How records are stored, backed up, shared, and destroyed per retention policies.
- How confidential or restricted information is handled in external reporting.

Role-based access control and the need-to-know principle can be applied. Users may view their own unit's risk register, while the risk management team holds organization-wide aggregation rights. Sensitive technical details can be stored in specialized systems and linked by reference rather than displayed to everyone.

Every significant change must leave an audit trail: who made the change, which field changed, timestamp, reason, and approval basis. This provides traceability if disputes arise over risk ratings, ownership, or acceptance decisions.

## 11. Roles and Responsibilities in Managing the Risk Register

The accountability model should fit the organizational structure, while distinguishing the following core roles:

| Role | Responsibilities |
|---|---|
| Executive leadership / authorized committee | Approves risk appetite, reviews material risks, and decides cases exceeding unit authority |
| Risk owner | Accountable for record content, assessment, treatment plan, reporting, and acceptance proposals |
| Asset / process owner | Confirms asset value, scope, dependencies, and business consequences |
| Risk management / InfoSec team | Maintains methodology, guidance, quality checks, aggregation, and portfolio reporting |
| Control implementer / operator | Implements actions and provides evidence of effectiveness |
| Legal / Compliance / Procurement | Advises on obligations, contracts, third-party requirements, and related constraints |
| Internal audit | Independently evaluates the design, adequacy, and effectiveness of governance mechanisms |

The risk management team may administer the tool and data quality, but should not take ownership of all risks. The risk owner is typically the person accountable for the affected business objective with authority to coordinate decisions. Internal audit must maintain independence and not operate the risk register on behalf of accountable units.

## 12. Example of Risk Register Review in a Governance Meeting

A monthly risk governance meeting reviews three records:

| ID | Risk | Current Level | Status | Decision Required |
|---|---|---|---|---|
| RSK-024 | Unauthorized access to customer data warehouse | High | In treatment, one action overdue | Additional resources needed to complete access review and alert testing |
| RSK-031 | Service disruption due to vendor dependency | High | Pending approval of contingency option | Decision required on budget and fallback service level |
| RSK-042 | Former employee accounts retaining access rights | Medium | Automated revocation deployed, pending verification | Sample test results needed before lowering risk level |

The facilitator does not merely read titles and scores. The meeting needs to clarify:

1. Why is RSK-024 overdue—lack of resources or an unfeasible measure? What support does the owner need, and is the new deadline appropriate?
2. Which services does RSK-031 affect? If contingency is not yet approved, does residual risk exceed limits, and who has decision authority?
3. Does RSK-042 have evidence of access revocation across all systems? Is the test sample representative of the asset scope?

After the meeting, update decisions, responsible parties, completion deadlines, and required evidence. If leadership grants time-bound risk acceptance, the record must reflect the acceptance scope, rationale, approver, expiration date, and review conditions. Meeting minutes and the risk register should be cross-referenced so readers can trace back to the decision.

## 13. Common Mistakes

- **Treating the risk register as a vulnerability list:** omitting scenarios, business objectives, and consequences.
- **Overly generic descriptions:** lacking enough detail to assess, assign, or select treatment.
- **No risk owner:** risks sit in the spreadsheet with no one accountable for follow-up.
- **Assigning all risks to IT or InfoSec:** divorcing risk accountability from the unit owning the business objective.
- **Recording only composite scores:** failing to retain rationale, assumptions, and controls factored into the rating.
- **Confusing plans with results:** lowering the risk rating when a measure is only proposed or approved.
- **Failing to link to assets and plans:** making scope, dependencies, and treatment progress hard to determine.
- **Creating duplicate records:** bloating the register and distorting reports of actual scenario counts.
- **Over-consolidating scenarios:** obscuring distinct accountabilities, consequences, or tailored treatments.
- **Failing to preserve history:** making it impossible to explain why ratings or decisions changed.
- **Closing risks as soon as actions finish:** skipping effectiveness verification or residual risk decisions.
- **Measuring only record counts:** incentivizing inflating or shrinking row counts without improving governance quality.
- **Improper access sharing:** exposing information about organizational weaknesses and exposure levels.

## 14. Self-Check Exercise

**Scenario:** During a review, the information security team discovers a contract management system with administrative accounts that have not been reviewed in nine months. The system is used by the Legal department, operated by the IT team, and stores contract records containing sensitive information. Some access permissions were granted from a project that has already ended. No incidents have been recorded.

Complete the following tasks:

1. Write a risk description structured by cause, event, and consequence.
2. Identify the assets, business objectives, risk owner, and coordinating units.
3. Propose the fields needed in the risk register record.
4. State the evidence required to assess access rights and current control effectiveness.
5. Propose treatment actions, responsible parties, deadlines, and verification criteria.
6. Explain when the residual risk level can be updated and the conditions to close the record.

A sound response should consider both administrative and business-user privileges, identify an owner with authority over the contract records, review ended project accounts, revoke unnecessary access, and retain approval evidence. The absence of recorded incidents is insufficient to conclude that likelihood is zero. The record's rating may only be lowered after controls are implemented, verified, and reassessed under the organization's methodology.

## Conclusion

The risk register is the central record for an organization to document, assess, assign, and track risks throughout the governance lifecycle. A valuable record clearly describes the scenario, links to objectives and assets, and captures an owner, assessment rationale, controls, treatment plan, decisions, and update history. When data is maintained consistently, appropriately protected, and actively used in reviews, the risk register enables the organization to prioritize resources, monitor residual risk, and provide evidence for governance decisions.
