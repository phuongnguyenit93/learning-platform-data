# Decision evidence

Risk acceptance is a governance decision: the organization agrees to continue operations while knowing a portion of risk remains. This decision can affect data, services, customers, contractual obligations, and achievement of business objectives. Therefore, approvers need sufficient information to understand the risk, weigh options, identify the remaining risk, and take accountability within their delegated authority.

Decision evidence is the collection of verifiable information used to explain why a risk was accepted, who decided, under what conditions the decision applies, and when it must be reviewed. Evidence helps decision-makers decide on a sound basis, helps risk owners track committed conditions, and enables auditors or regulators to trace the approval process.

In information security risk governance, the evidence record must link objectives and assets to the risk scenario, assessment results, existing controls, treatment options, approval authority, and monitoring plan. A signature or an “accepted” status line is insufficient to prove the decision was made on an appropriate basis.

## Learning objectives

After this lesson, learners can:

- Explain the role of evidence in risk acceptance decisions.
- Distinguish risk-descriptive evidence, control effectiveness evidence, and approval evidence.
- Identify minimum information required in a risk acceptance request record.
- Evaluate quality, provenance, currency, and limitations of evidence.
- Clearly document the decision-maker, rationale, conditions, duration, and reassessment plan.
- Prepare traceable records supporting governance, audit, and residual risk monitoring.

## 1. Why do risk acceptance decisions require evidence?

Risk is the effect of uncertainty on objectives. In information security, risk may involve data disclosure, modification, or unavailability; service disruption; privilege abuse; or failing to meet legal and contractual obligations. After deploying controls, organizations often retain a portion of risk needing treatment or acceptance.

Accepting risk does not mean the risk has disappeared. It is an intentional decision that the residual risk is permitted to persist within defined scope, timeframe, and conditions. The decision may be reasonable when the cost or operational impact of treatment outweighs expected benefits, when no immediate feasible solution exists, or when operations must continue while awaiting long-term measures. However, rationale must be examined against risk appetite, acceptance thresholds, applicable obligations, and approver authority.

Evidence helps answer the questions:

- Which risk is proposed for acceptance and which objectives does it affect?
- Which data, assumptions, and methodology underlie the assessment?
- Which controls exist, which are ineffective, and what residual risk remains?
- Which treatment options were considered? Why was acceptance chosen?
- Who holds decision authority and what information was provided to them?
- What conditions, scope bounds, or time limits apply to the decision?
- Who tracks conditions and which signals trigger reassessment?

When evidence is lacking, the organization struggles to prove an authorized party understood the risk level and weighed suitable options. Missing records also make decisions hard to hand over during staff changes, hard to reassess when context shifts, and hard to defend after an incident.

## 2. Types of evidence in a decision record

A risk acceptance record typically requires multiple evidence types. Each type answers a different question and must link to the same Risk ID or record ID.

| Evidence type | What it demonstrates | Example |
|---|---|---|
| Context evidence | Assets, processes, objectives, scope, and dependencies | Asset inventory, data flow diagram, process description |
| Risk identification evidence | Causes, events, consequences, and related threat sources | Risk scenario, interview notes, incident reports |
| Assessment evidence | Likelihood, impact severity, risk level, and assessment method | Scoring sheet, incident data, business impact analysis |
| Control evidence | Design, scope, operation, and test results of controls | Configurations, logs, access review reports, recovery test results |
| Options evidence | Treatment choices, costs, benefits, limits, and selection rationale | Options analysis, resource estimates, remediation plan |
| Authority evidence | Proposer, reviewers, and approver | Delegation matrix, delegation charter, approval minutes |
| Decision evidence | Acceptance terms, rationale, conditions, and duration | Signed decision form or electronic approval |
| Monitoring evidence | Fulfillment of conditions and post-decision risk status | Monitoring reports, review minutes, action completion evidence |

Not every record needs every raw document attached. Links or reference IDs to controlled repositories suffice, provided authorized parties and examiners can access them with granted permissions, identify exact versions, and see which claim each document supports.

### 2.1. Risk evidence

Risk evidence explains what situation may happen and why the organization cares. Records must identify assets, owners, objectives, causes or conditions, risk events, and potential consequences.

For instance, stating “risk of data loss exists” is too vague to support a decision. A useful description states that the customer data store syncs with an external service; when that service goes down or syncs inaccurately, operations may fail to retrieve accurate records, slowing request handling and impacting customer commitments. Records must cite information sources and distinguish what is verified.

### 2.2. Control evidence

Control evidence shows which measures are designed and operating to reduce likelihood or impact severity. Distinguish:

- **Control design:** how a measure addresses causes or consequences, applicable scope, and accountable owner.
- **Control operation:** whether the measure actually executes in practice at the right cadence and across the right scope.
- **Control effectiveness:** test results showing whether the measure reduces risk as expected, along with known limitations.

For example, a policy requiring quarterly access reviews is design or governance evidence. A review report listing accounts, approvers, execution dates, and remediation outcomes provides operating evidence. If the report excludes service accounts or privileged accounts, the record must explicitly note that scope gap.

### 2.3. Approval evidence

Approval evidence captures the action of the authorized party. At minimum, it must show the approver’s identity or role, decision content, decision date, scope, duration, conditions, and the exact record version reviewed. Where approved under delegation, include basis showing the approver is empowered for that risk level.

Meeting minutes can serve as supporting evidence yet must specify the final decision and accountable owner. That someone attended a meeting or was copied on an email does not automatically mean they approved.

## 3. Building a risk acceptance request record

Request records must help decision-makers understand the issue without assembling fragments from scattered sources. Keep the main narrative concise while providing appendices or links for detailed inspection.

### 3.1. Identification and scope information

Record:

- Risk ID and Risk Name consistent with the risk register.
- Related business units, systems, services, assets, and processes.
- Asset owner, risk owner, and proposer.
- Scope of data, users, environments, locations, and third parties involved.
- Business objectives and confidentiality, integrity, availability, or compliance requirements potentially affected.
- Scope proposed for acceptance and out-of-scope exclusions.

Specific scope descriptions prevent an acceptance for one application or dataset from being misconstrued as accepting risk across the entire system or enterprise.

### 3.2. Scenario description and assessment results

Records must describe causes, events, and consequences in plain language. Next, note assessment methodology, criteria, input data, timestamp, and pre-/post-control results if required by organizational methodology.

| Element | Question to answer |
|---|---|
| Cause / condition | What creates the possibility of the event occurring? |
| Risk event | What could happen to the asset or process? |
| Consequence | Which data, services, customers, finances, or obligations are affected? |
| Pre-control risk | What is the risk level without considering relevant controls under the applied method? |
| Existing controls | Which measures are deployed and what evidence proves them? |
| Residual risk | After considering controls, how is remaining risk rated? |
| Confidence | What data is verified, what assumptions remain, and what limits affect results? |

Do not present a standalone score without explaining how it was derived. If qualitative or quantitative scales are used, reference organizational criteria and explain input data sufficiently for others to reproduce or understand the result.

### 3.3. Options analysis

Before proposing acceptance, demonstrate options considered and selection rationale. Depending on context, these may include:

- **Avoid risk:** halt or change the activity creating risk.
- **Reduce risk:** add or improve controls to lower likelihood or impact.
- **Share or transfer part of risk:** use insurance, contracts, or external services within transferable bounds; ultimate enterprise accountability may still remain.
- **Accept risk:** allow remaining risk to persist within approved scope and conditions.

For each option, examine expected effectiveness, cost, duration, resources, operational impact, dependencies, and new risks introduced. Do not merely compare control implementation cost against estimated loss while ignoring mandatory obligations, customer rights, or authority limits.

### 3.4. Rationale for proposing acceptance

Rationales must be concrete and verifiable. Situations that may lead to temporary acceptance proposals include:

- Long-term measures are approved yet require deployment time.
- An additional control carries cost or operational impact disproportionate to expected risk reduction.
- Operations must continue briefly to sustain essential services while mitigation executes.
- Alternative measures were applied and residual risk sits within permitted bounds.

Rationales must rely on data and context. “No budget yet” or “never happened before” alone does not prove risk is acceptable. If proposals rely on awaiting budget or vendor fixes, record deadlines, interim measures, and accountable owners.

## 4. Criteria for evaluating evidence quality

Evidence has value when it matches the claim, has clear provenance, is current, fits scope, and is verifiable. A document’s existence does not mean it proves every assertion in the file.

| Criterion | How to examine | Red flag requiring clarification |
|---|---|---|
| Relevance | Does evidence support the exact risk, control, or decision under review? | Document covers another system or different audit period |
| Provenance | Who created it, who verified it, and from which system was it extracted? | Missing owner, creation date, or extraction source |
| Integrity | Is content protected against unauthorized alteration? | Copy lacks clear source or version history |
| Currency | Does evidence reflect state at decision time? | Outdated config or report predating multiple changes |
| Coverage | Does evidence include the right assets, accounts, locations, and timeframe? | Small sample tested yet generalized to entire scope |
| Verifiability | Can reviewers reproduce or verify results? | Mere assertions lacking methodology and supporting data |
| Consistency | Does evidence conflict with other sources? | Operational report contradicts logs or test results |
| Limitations | Are assumptions, exceptions, and unknowns explicitly stated? | No mention of missing data or untested controls |

### 4.1. Reliability and sufficiency

Reliability depends not just on document type, but also on collection method. Logs extracted from access-controlled systems with timestamps and retention rules are usually more verifiable than unattributed screenshots. Yet even system logs can drop events, suffer clock drift, or omit portions of the environment.

Evidence quality must tie to the specific question. A backup report proves the job ran, not necessarily that data can be restored. Assessing recoverability requires restore test results, data scope, execution duration, and errors found.

### 4.2. Qualitative and quantitative evidence

Quantitative evidence includes incident counts, outage duration, account counts, record counts, costs, or control completion rates. Qualitative evidence includes expert judgment, interview notes, impact analyses, contract terms, and impact assessments.

Both evidence types complement each other. Low incident counts do not prove low likelihood if detection is weak or historical data is incomplete. Conversely, expert judgment helps explain novel situations lacking statistical history, yet must state assumptions and uncertainty.

### 4.3. Handling evidence gaps

If evidence is missing, records must:

1. Explicitly state what remains unverified.
2. Explain how the gap affects assessment.
3. State interim assumptions and rationale for using them.
4. Designate an owner to collect supplemental evidence.
5. Set a deadline and reassessment conditions.
6. Propose interim measures if the gap raises uncertainty.

Never mask gaps behind seemingly precise conclusions. If missing info could materially shift the risk level, approvers must know prior to deciding; they may demand further analysis or reject acceptance until sufficient basis exists.

## 5. Linking decisions to appetite and authority

Risk appetite expresses the level and type of risk an organization is willing to pursue or retain to achieve objectives. Acceptance thresholds or criteria translate limits to compare an individual risk. Acceptance decisions must align with these limits and the organization’s delegation framework.

Records must demonstrate:

- Residual risk level versus appetite and acceptance thresholds.
- Legal, contractual, or policy rules potentially limiting acceptance rights.
- Designated approval tier for that risk level or asset category.
- Whether consultation with legal, privacy, information security, or service owners is needed.
- How breaches or authority disagreements are handled.

A unit manager may own a process yet lack authority to accept risks exceeding organizational thresholds. Nor should a file author self-approve their own proposal where segregation of duties requires independent review.

### 5.1. Distinguishing proposal, review, and approval

| Role | Typical responsibility |
|---|---|
| Proposer | Describes risk, supplies rationale, and recommends option |
| Risk owner | Confirms context, monitors risk level, and accounts for actions in assigned scope |
| Control owner | Supplies evidence of control design, operation, and limitations |
| Subject-matter teams | Reviews technical, legal, compliance, privacy, or operational aspects |
| Authorized party | Decides to accept, reject, or require supplemental conditions |
| Risk governance team | Checks record completeness, preserves trails, and tracks review deadlines |

Specific roles depend on governance structure. Records must identify the exact person or title empowered under active policy.

### 5.2. Conditional decisions

Acceptance may carry conditions, such as:

- Apply solely to a specific environment or dataset.
- Maintain a compensating control throughout the acceptance duration.
- Complete a mitigation action prior to a set date.
- Report metrics or trigger events on schedule.
- Reassess upon changes in architecture, vendors, regulations, or threat levels.

Conditions must be measurable or verifiable. “Heighten monitoring” is too vague; specify which system is monitored, who receives alerts, which metric or event is tracked, and where execution evidence resides.

## 6. Recording decisions and creating audit trails

A decision must be recorded so someone absent from meetings can still understand its content, basis, and accountability. Decision forms, risk management systems, or enterprise electronic approval workflows may be used.

### 6.1. Information fields in a decision form

| Field | Content |
|---|---|
| Record ID and Risk ID | Unique reference IDs linking to the risk register |
| Risk name and description | Scenario of causes, event, and consequences |
| Acceptance scope | Applicable assets, systems, data, units, and environments |
| Assessment results | Risk level, method, criteria, and assessment date |
| Existing controls | Controls, owners, status, and related evidence |
| Residual risk | Outcome after evaluating existing controls |
| Options considered | Avoid, mitigate, share/transfer, or accept |
| Decision rationale | Selection basis and trade-offs weighed |
| Acceptance conditions | Compensating controls, limits, actions, and tracking metrics |
| Proposer and reviewers | Names/roles, units, and execution dates |
| Approver | Authorized person or title, plus delegation basis if applicable |
| Validity duration | Start date, expiration date, or mandatory review date |
| Reassessment triggers | Events, changes, or thresholds requiring reassessment |
| Evidence references | Document IDs, links, versions, and storage locations |

If a decision is rejected or requires additions, record the outcome, rationale, and next steps as well. Retain change history to avoid confusing proposals with approved versions.

### 6.2. Audit trail

An audit trail lets examiners trace key decision steps. Depending on systems and retention rules, trails may include:

- Record version submitted for approval.
- List of reviewers and their comments.
- Timestamps of submission, feedback, approval, or rejection.
- Identity of actor and authentication mechanism for approval actions.
- Conditions added, modified, or closed post-decision.
- Links to evidence relied upon at decision time.
- History of reviews, renewals, revocations, or replacements.

Do not silently edit approved records. When new information arrives, create a new version or update entry per process to preserve the exact basis of the prior decision.

## 7. Tracking conditions and reviewing decisions

Risk acceptance usually carries duration or conditions. Without tracking, temporary decisions persist longer than intended; compensating controls fail unbeknownst to approvers; or context shifts push risk past limits.

### 7.1. Tracking plan

Each condition should specify:

- Description of action or metric tracked.
- Accountable owner and report recipients.
- Frequency or milestone schedule.
- Data source and evidence to retain.
- Warning thresholds or completion criteria.
- Handling when conditions are not met.

For example, if accepting risk while replacing a legacy component, conditions may require restricting network access, reviewing alerts weekly, and finishing replacement by an approved date. Specify who verifies configs, who stores reports, and who is notified if deployment slips.

### 7.2. Reassessment triggers

Decisions require review upon material changes, such as:

- New vulnerabilities or threats increase likelihood.
- Related incidents or near misses occur.
- Assets, data, processes, or user scope change.
- Vendors, architecture, or data flows change.
- Compensating controls stop working or evidence shows degraded effectiveness.
- Regulations, contracts, appetite, or acceptance thresholds shift.
- Approval conditions or duration near expiry.

Periodic reviews remain necessary even without triggers. Cadence must suit risk severity, decision duration, and organizational policy.

### 7.3. Review outcomes

After review, the organization may:

- Continue acceptance within new scope and duration if basis remains valid.
- Renew conditionally upon authorized approval and recorded rationale.
- Add controls or transition to risk reduction options.
- Revoke acceptance if conditions are unmet or risk exceeds limits.
- Escalate to higher authority when risk level or impact exceeds current tier’s power.

Every outcome must update the record and risk register per organizational workflow.

## 8. Example: temporary risk acceptance for a legacy system

A unit operates a legacy internal application processing business records. The vendor ceased security updates for the current version. The app cannot be replaced immediately because data requires migration and integration workflows are unready.

Risk governance prepares a temporary acceptance request. Rather than stating only “legacy system has risk,” the record details:

- **Assets and objectives:** records-processing application and associated data; objective is sustaining operations while protecting data confidentiality, integrity, and availability.
- **Cause / condition:** unsupported version, unable to upgrade immediately, and necessary remaining connections.
- **Event:** unpatched vulnerabilities could be exploited or security flaws used for unauthorized access.
- **Consequences:** data viewed or altered, record processing disrupted, and remediation costs incurred.
- **Existing controls:** network access restrictions, limited to required user groups, log monitoring, and data backups.
- **Residual risk:** exploitation possibility persists via permitted connections or abuse of valid accounts.

### 8.1. Required evidence

| Assertion in record | Usable evidence |
|---|---|
| Version is out of support | Product lifecycle notice or vendor confirmation |
| Cannot replace immediately | Migration plan, integration dependencies, and deployment milestones |
| System scope defined | Architecture diagram, server inventory, data flows, and user lists |
| Access restricted | Network configs, firewall rules, privilege lists, and review results |
| Monitoring active | Alert configurations, log samples, alert-handling reports |
| Data recoverable | Backup reports and restore test results |
| Long-term treatment plan exists | Replacement plan, owner, budget/resources, and completion milestones |

### 8.2. Illustrative decision content

An authorized party may consider accepting for a set period subject to: restricting app connections, periodically reviewing access rights, monitoring critical events, verifying recoverability, and reporting replacement progress. The record must designate owners per condition, deadlines, and proof of execution.

If the system shows signs of exploitation, compensating controls halt, or replacement slips past allowed thresholds, the decision must undergo immediate reassessment. Approvers must understand remaining risk and limits of interim measures before signing.

This example does not imply every unsupported system can be accepted. If mandatory obligations forbid continued operation or risk exceeds authority, the organization must comply and shift to an appropriate option.

## 9. Common errors when assembling decision evidence

- **Signature only:** lacking risk description, assessment results, options, or acceptance rationale.
- **Out-of-scope evidence:** using one environment’s report to draw conclusions for another environment.
- **Confusing policy with operation:** having a control rule without evidence the control executed.
- **Omitting data limits:** presenting incomplete data, small samples, or short observation windows as certain outcomes.
- **Not comparing options:** proposing acceptance without demonstrating consideration of avoiding, reducing, or sharing risk.
- **Wrong authority:** signatory lacks power to accept that risk level or exception type.
- **Missing conditions and duration:** decisions lack review milestones, monitors, or revocation criteria.
- **Unlinked records:** referenced documents lack clear IDs, versions, or access permissions.
- **Failing to update when context shifts:** old decisions stay active despite changed assets, vendors, controls, or threats.
- **Incompletely recording disagreements:** differing expert views omitted, hiding uncertainty from approvers.

These errors erode accountability and cause organizations to misunderstand decision scope. Design review workflows to catch gaps before records reach approvers.

## 10. Request record summary template

The following structure can serve as a cover summary, with detailed documents attached:

```text
RISK ID:
RISK NAME:
UNIT / SYSTEM / ASSET:
RISK OWNER:

1. SCENARIO
   Cause / condition:
   Event:
   Consequence:
   Affected objectives:

2. ASSESSMENT
   Method and criteria:
   Pre-control risk level:
   Existing controls:
   Control evidence:
   Residual risk level:
   Assumptions / limits / gaps:

3. OPTIONS
   Options considered:
   Rationale for choosing acceptance:
   Mitigation or alternative options:

4. PROPOSAL AND DECISION
   Accepted scope:
   Conditions:
   Proposer:
   Reviewer:
   Authorized party:
   Outcome and approval date:

5. MONITORING
   Owner per condition:
   Metrics / evidence to track:
   Frequency:
   Expiration / review date:
   Reassessment triggers:

6. REFERENCES
   Document ID / version / repository location:
```

Tailor the template to organizational policy and management systems. Never enter assumptions as facts; if unknown, clearly mark “unverified,” owner, and supplemental deadline.

## 11. Self-check

### Question 1

A manager emails “I agree to accept this risk,” yet the email omits Risk ID, scope, duration, and assessment basis. Why is that email insufficient as a complete decision record?

**Hint:** impossible to identify exact accepted risk and scope; unclear if sender holds proper authority; lacks basis on residual risk, options weighed, conditions, and duration. Approval must link to a specific record version.

### Question 2

A report shows backup jobs succeeded for 30 consecutive days. What does this report prove and what does it fail to prove?

**Hint:** proves jobs were logged as succeeding within report scope. Fails to prove data completeness, unaltered backups, available decryption keys, or data recoverability within target time. Also examine backup scope and restore test results.

### Question 3

A risk acceptance decision has a six-month duration. After two months, the vendor changes architecture and compensating controls no longer cover a new data flow. What should the governance team do?

**Hint:** log the change, assess impact on scenario and controls, notify risk owner and authorized party, then review the decision. May need to pause acceptance, add controls, or switch treatment options per policy.

### Practical exercise

Select a residual risk in a hypothetical system or process. Draft an acceptance proposal summary page using the template above. Ensure the record includes:

| Item | Requirement |
|---|---|
| Scenario | Clearly state assets, causes, event, and consequences |
| Assessment | Record method, criteria, residual risk level, and assumptions |
| Evidence | Cite at least three verifiable documents or sources, stating which claim each supports |
| Options | Compare at least two choices and explain rationale for proposal |
| Authority | Identify proposer, reviewer, and approver roles |
| Conditions | Set duration, monitoring owner, and reassessment triggers |

After drafting, ask someone else to read and answer: can they identify exactly which risk is accepted, based on what evidence, by whom, for how long, and under what conditions? If not, add details until the decision is traceable and verifiable.

## Key takeaways

Decision evidence proves risk acceptance was performed with sound rationale, proper authority, and defined scope. Good records link risk scenarios, assessment results, controls, options, rationale, approvers, and monitoring conditions. Evidence requires clear provenance, proper scope, currency, and explicit limits. Once a decision is issued, organizations must monitor conditions, preserve audit trails, and review when duration expires or context shifts.
