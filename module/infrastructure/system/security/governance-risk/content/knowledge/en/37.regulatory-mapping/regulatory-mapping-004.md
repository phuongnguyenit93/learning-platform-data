# Gap analysis

Within the **Regulatory mapping** chapter, gap analysis is the process of comparing applicable obligations and requirements against the organization's actual control posture to identify what is missing, incomplete, undeployed, or lacking supporting evidence. The results indicate how well the organization is fulfilling obligations, what requires remediation, who is accountable, and how items are prioritized.

In the **SECURITY_GOVERNANCE_RISK** module, gap analysis connects legal, regulatory, industry, contractual, standard, and policy requirements with information security risk governance. Good mapping helps the organization understand which obligations apply to specific legal entities, services, data, and locations; translate obligations into testable requirements; link them with risks, controls, and evidence; and track gaps until remediated or validly resolved.

## 1. What is gap analysis?

**Gap analysis** is a method for identifying differences between the current state and a target state against a defined set of criteria. In regulatory mapping, the target state consists of effective obligations or requirements applicable to the organization; the current state is determined via policies, procedures, controls, systems, records, and operational outcomes.

For example, an obligation requires controlling access to sensitive data. The organization has an access provisioning process, yet lacks periodic reviews, fails to retain approval evidence, and fails to revoke access when staff transfer roles. This represents a design or operating gap depending on the requirement's content and how controls are specified. Analysis must pinpoint exactly which requirement is unmet, the affected scope, resulting risks, and required actions.

Gap analysis is not merely marking a clause "pass" or "fail." It must explain:
- Which obligation or requirement applies?
- What target outcome is that requirement interpreted to demand?
- To what extent do current controls satisfy the requirement?
- What evidence supports the conclusion?
- Does the gap lie in design, implementation, operation, scope, or evidence?
- What are the consequences and priority of the gap?
- Who is accountable, and what are the deadline and remediation measures?

## 2. Distinguishing regulatory mapping, compliance assessment, and gap analysis

These three activities are closely related yet answer different questions.

| Activity | Primary question | Output |
|---|---|---|
| Regulatory mapping | Which obligations apply and how do they relate to activities, data, systems, and controls? | Catalog of obligations, requirements, and links to controls |
| Compliance assessment | To what extent is the organization fulfilling each obligation? | Assessment results, evidence, and compliance determinations |
| Gap analysis | What is missing relative to requirements and what must be done to satisfy them? | Gap list, priority levels, and remediation plans |

The workflow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Regulatory sources and commitments"] --> B["Identify applicable obligations"]
    B --> C["Translate into verifiable requirements"]
    C --> D["Map to risks and controls"]
    D --> E["Collect and evaluate evidence"]
    E --> F["Identify gaps"]
    F --> G["Assess severity and priority"]
    G --> H["Develop remediation plan"]
    H --> I["Implement and verify"]
    I --> J["Update mapping and monitor changes"]
~~~

Mapping provides the foundation for structured assessment. Gap analysis is the result of comparing obligations with current control capabilities. When regulatory sources or business operations change, mapping and gap assessments must be updated.

## 3. Identifying regulatory sources and obligations

Compliance obligations can originate from many sources. Not every source carries the same binding force, so the basis and nature of each requirement must be recorded clearly.

| Source | Examples | How to determine applicability |
|---|---|---|
| Laws and subordinate legislation | Statutes, decrees, circulars, decisions, or official guidance | Examine legal entity, activity, data, territory, effective date, and transitional clauses |
| Regulatory authority requirements | Licenses, operating conditions, directives, or reporting mandates | Verify competent authority, covered entities, and deadlines |
| Industry regulations | Requirements for finance, payments, telecommunications, healthcare, or specialized sectors | Identify licenses, roles, and service scope |
| Contracts | Confidentiality clauses, SLAs, audit rights, incident notification | Identify signatories, services, data, and contract term |
| Standards or certification programs | Management system standards, control frameworks, or program criteria | Determine whether committed voluntarily or bound by contract/certification |
| Internal policies | Information security, access management, data retention policies | Verify version, approval, scope, and effective status |
| Commitments to customers or partners | Public commitments, service delivery conditions, procurement requirements | Identify commitment content, recipients, and binding nature |
| Professional codes or guidelines | Practice guides, association rules | Determine whether mandatory obligation, commitment, or reference source |

A voluntary standard can become a contractual obligation when referenced in an agreement. An internal policy can create an internal obligation even though it is not legislation. Therefore, sources should not be classified merely by name; identify who issued them, who is bound, and what consequences follow non-fulfillment.

For organizations operating in Vietnam or delivering cross-border services, the source catalog may include Vietnamese laws, regulator requirements, customer contracts, and requirements in relevant markets or regions. Official texts and active versions must be used, with concrete applicability scope evaluated. This lesson presents a governance methodology and does not replace verifying legal validity or advising on a specific situation.

## 4. Determining which obligations actually apply

A source may contain many clauses while only a portion applies to a given legal entity, service, or activity. Perform an applicability assessment rather than copying the entire clause list into a Compliance Register.

Questions to consider:
- Which legal entity performs the activity?
- What licenses or roles does the organization hold in the service chain?
- Does it process, store, transmit, or determine the purpose of processing data?
- What category is the data, and where are the data subjects located?
- In which markets or territories are services delivered?
- Are vendors, agents, or subcontractors used?
- Which contracts reference the requirement?
- During which period is the obligation effective?
- Are there exceptions, thresholds, conditions, or transitional clauses?
- Has an event occurred that triggers an obligation, such as an incident or a request from a competent authority?

An obligation should be marked **Not applicable** only when clear grounds exist. Record rationale, scope, reviewer, and approver per procedure. Never select "Not applicable" merely because the organization lacks evidence or has not yet deployed controls.

Statuses to distinguish:
- **Applicable:** obligation is effective for the scope under review.
- **Not applicable with rationale:** assessed with documented justification.
- **Pending verification:** insufficient information to conclude applicability.
- **Not assessed:** determination has not yet been performed.
- **Expired:** source or clause is no longer effective for the current period; historical retention may still be needed.

## 5. Managing source versions and validity

A common mistake is using outdated versions or overlooking effective dates. This can cause the organization to under-assess or over-assess obligations.

Each source should record:
- Title and source ID.
- Issuing authority or party.
- Number, version, or signature date.
- Publication date and effective date.
- Expiration date, if applicable.
- Amending, supplementing, or superseding clauses.
- Legal or contractual scope.
- Link to the official text or controlled contract copy.
- Verifier and latest verification date.
- Period during which the obligation applies.

When a document is amended, identify which clauses changed, when the changes take effect, and which activities are impacted. Avoid overwriting old versions if the organization may need to prove which requirements applied in a prior period. Version history helps reconstruct obligations at the time of an event or assessment.

## 6. Translating clauses into verifiable requirements

Legal or contractual clauses are often written in general language. For assessment, translate them into specific, testable, and assignable requirements.

A good requirement should:
- Keep a link to the source clause.
- Express one primary obligation, avoiding merging unrelated obligations.
- Identify the accountable subject.
- Identify applicable objects, data, systems, or processes.
- State the target outcome or action to be taken.
- Identify deadlines, frequencies, or triggering events if any.
- Identify evidence capable of demonstrating fulfillment.
- Explicitly state conditions, exceptions, and limitations.

Illustrative examples:

| High-level clause content | Translated verifiable requirement |
|---|---|
| Protect data from unauthorized access | The organization identifies authorized user groups, applies authentication and role-based access controls, logs access, and handles entitlements that are no longer appropriate |
| Notify incidents per applicable deadline | The organization has a process to identify reportable events, a decision point of contact, data to collect, and a method to track deadlines |
| Retain records for the prescribed duration | The organization defines record types, retention periods, storage locations, access rights, and destruction or legal-hold processes upon request |
| Oversee vendors | The organization performs risk-based vendor due diligence, includes requirements in contracts, and monitors execution throughout the service term |

Clauses should not be rewritten in a way that alters the obligation. For clauses with complex legal interpretation, preserve verbatim text, record internal interpretation, and obtain confirmation from Legal or qualified experts before assessment.

## 7. Model for mapping obligations, risks, controls, and evidence

A useful mapping model links the following objects:

1. **Source:** statute, contract, standard, or policy.
2. **Clause:** specific section creating an obligation.
3. **Obligation:** what the organization must do or achieve.
4. **Requirement:** expression of the obligation as assessment criteria.
5. **Risk:** consequences if the obligation is not fulfilled.
6. **Control:** mechanism reducing risk or demonstrating fulfillment.
7. **Evidence:** information proving design and operation.
8. **Owner:** person accountable for the obligation or control.
9. **Assessment:** result of comparing actual state against requirements.
10. **Gap/Action:** unfulfilled portion and remediation plan.

Relationships are typically many-to-many. One obligation may be satisfied by multiple controls; one control may support multiple obligations. Do not force a rigid one-to-one relationship between a clause and a single control.

Example:

~~~text
Regulatory source
  -> Data protection clause
    -> Obligation to restrict access
      -> Authentication and authorization requirement
        -> Risk of unauthorized access
          -> Controls: IAM, MFA, access review
            -> Evidence: configs, tickets, logs, review minutes
              -> Assessment: service accounts uncovered
                -> Gap: missing service account review procedure
                  -> Action: add population and review procedure
~~~

Mapping requires stable identifiers to avoid free-text name linking. When a clause changes, the organization can trace affected requirements, risks, controls, and evidence.

## 8. Gap analysis process

A practical process can be executed in the following steps.

### Step 1: Define objective and scope

State assessment purpose, legal entities, units, services, systems, data, locations, period, and obligation sources. Identify output consumers and approval level.

### Step 2: Collect sources and verify validity

Collect official texts, contracts, standards, and related policies. Record versions, effective dates, amending clauses, and reference sources.

### Step 3: Determine applicability

Evaluate each source by legal entity, activity, role, data, territory, and conditions. Record rationales for non-applicability or pending verification.

### Step 4: Extract obligations

Split clauses into clear obligations. Preserve source references and store confirmed interpretations.

### Step 5: Define target state

Describe target outcomes, scope, frequency, deadlines, responsibilities, and expected evidence.

### Step 6: Map to risks and controls

Link obligations with the Risk Register, Control Register, policies, processes, systems, and owners. Identify portions of obligations lacking corresponding controls.

### Step 7: Collect and evaluate evidence

Examine design documentation, configurations, execution records, logs, transaction samples, and operational results. Verify period, scope, and provenance.

### Step 8: Identify and classify gaps

Compare requirements against actual status. Clearly state missing items, preliminary root causes, scope, evidence, and gap type.

### Step 9: Assess severity and priority

Examine mandatory nature, deadlines, consequences, probability, impact scope, recurrence likelihood, and exposure level. Identify interim measures when needed.

### Step 10: Develop and approve remediation plans

Assign owners, actions, resources, deadlines, completion criteria, and verification methods. Submit risks or exceptions to proper authority.

### Step 11: Implement, verify, and update status

Execute remediation, collect new evidence, and test effectiveness. Update statuses for obligations, controls, risks, and actions.

### Step 12: Monitor changes and re-assess

Track amendments to regulations, contracts, operations, data, and technology. Re-assess when obligations or scope change.

## 9. Classifying gaps

Classification helps pinpoint true root causes and select appropriate actions. A gap may fall into multiple categories, yet should record a primary category and contributing factors.

| Gap type | Description | Example |
|---|---|---|
| Control design gap | No mechanism exists to meet the requirement | No access approval process exists |
| Implementation gap | Control is designed but not applied across full scope | Process exists, yet some systems are not onboarded |
| Operating effectiveness gap | Control is deployed but not executed properly or fails to achieve outcomes | Access reviews skipped for multiple periods |
| Evidence gap | May have been executed, yet insufficient records exist to prove it | Approvals or logs not retained |
| Scope gap | Omitted legal entity, service, data, location, or third party | Data-processing subcontractors not yet assessed |
| Interpretation gap | Obligation misunderstood or improperly translated into requirements | Process checks only employee accounts, omitting service accounts |
| Governance gap | Missing owner, authority, oversight, or reporting | Nobody accountable for tracking contractual obligations |
| Timeliness gap | Control exists, yet executed after required deadline | Incident notification sent late |
| Third-party gap | Missing controls or evidence at vendor | Contract lacks audit rights or incident notification |
| Change-management gap | Not updated when requirements or operations change | New text is effective while mapping uses old version |

Distinguish missing evidence from evidence proving non-compliance. Without records, the appropriate conclusion is usually insufficient evidence or unable to confirm, unless the criteria mandate record retention itself and lacking records constitutes a deviation. Conclusions must adhere to requirements and assessment procedures.

## 10. Assessing fulfillment levels

A uniform status scale can be used to evaluate each obligation or requirement.

| Status | Meaning | Usage condition |
|---|---|---|
| Compliant | Requirement met within assessment scope and period | Appropriate evidence exists for required design, deployment, and operation |
| Partially compliant | Part of requirement or scope is unmet | Controls exist, yet some conditions or subject groups are missing |
| Non-compliant | Evidence shows the requirement is not met | Missing or failing material elements of the obligation |
| Insufficient evidence | Cannot conclude because evidence is missing or unreliable | Actual state has not been verified |
| Not applicable | Obligation does not apply to scope under review | Analysis and approval exist substantiating non-applicability |
| Not assessed | Assessment has not yet been performed | Still scheduled or lacking resources |

Status must be linked to period and scope. An obligation may be met for one service while unassessed in another. A control may operate today yet lack evidence for the prior period. Do not issue an enterprise-wide status if only one sample or one system was tested.

Confidence levels such as high, medium, or low may be added to describe evidence quality, without using confidence levels in place of compliance status.

## 11. Distinguishing gap, risk, issue, and finding

These terms are related yet not synonymous.

- **Gap:** distance between a requirement and the current state.
- **Risk:** likelihood of an event causing consequences to objectives.
- **Issue:** problem that has occurred or currently exists requiring handling.
- **Finding:** determination recorded through an assessment based on criteria and evidence.
- **Non-compliance:** state of failing to meet an applicable obligation or requirement.
- **Exception:** decision permitting controlled deviation within an approved scope and timeframe.

For example, missing access reviews is a gap. If inappropriate entitlements could lead to unauthorized access, that is a risk. When an account is discovered to have been used without authorization, that is an issue or incident depending on process. If an audit confirms a mandatory review requirement was not executed, the auditor may log a finding or non-compliance per criteria. An approved exception may explain an accepted deviation within a timeframe, yet does not automatically erase the obligation or risk.

Clear distinctions prevent closing a gap merely because a ticket was created, treating every risk as a violation, or using exceptions in place of fixing root causes.

## 12. Assessing gap priority

Not all gaps have equal urgency. Priority must reflect consequences, obligations, and how long the organization remains exposed.

Factors to consider:
- Mandatory nature and consequences of breaching the obligation.
- Legal, contractual, or regulator deadlines.
- Data sensitivity and service criticality.
- Scale of affected users, customers, transactions, or assets.
- Risk likelihood and impact severity.
- Duration the gap has existed.
- Likelihood of exploitation or recurrence.
- Strength of operating compensating controls.
- Repeat findings or multi-unit impact.
- Remediation feasibility and third-party dependencies.

A reference priority scale:

| Level | Characteristics | Handling direction |
|---|---|---|
| Critical | May cause violation or very high impact, imminent/overdue deadline, failure of key controls | Immediate action, leadership escalation, and interim measures |
| High | Significant impact on critical obligations, data, or services | Prioritized plan, clear owner, and frequent tracking |
| Medium | Limited scope or impact, compensating controls active | Remediate per approved deadline and track |
| Low | Minor deviation, low impact, does not defeat primary control objective | Place in improvement plan and periodic review |

This scale is a reference model only. Obligations with mandatory deadlines or non-waivable conditions must be handled accordingly and must not be downgraded merely because remediation cost is high. Do not mechanically average fine amounts, impacts, and probabilities; explicitly document rating rationale and priority-escalating factors.

## 13. Developing gap remediation plans

A gap is managed to closure only when it has actions, an owner, a deadline, and verification criteria. Plans must address root causes and scope rather than patching a single isolated instance.

A plan should record:
- Gap ID and related obligation.
- Gap description and evidence.
- Scope of assets, services, data, and units.
- Root cause or hypothesis to verify.
- Risk and priority level.
- Long-term remediation action.
- Interim or compensating measures.
- Action owner and overall accountable person.
- Resources, budget, and dependencies.
- Start date, target completion date, and interim milestones.
- Completion criteria and testing method.
- Appropriate independent verifier.
- Status, evidence, and approval decisions.

Distinguish between:
- **Correction:** fixing the specific detected deviation.
- **Corrective action:** addressing root cause to prevent recurrence.
- **Compensating control:** interim measure while the primary control cannot yet satisfy the requirement.
- **Risk acceptance:** decision to accept residual risk by the proper authority, if permitted.

Risk acceptance is not a substitute for mandatory obligations. If a legal or contractual requirement does not allow waivers, the organization must find ways to satisfy it, adjust operations, or handle it through proper legal mechanisms.

## 14. Verifying gap closure

Do not close a gap merely because the action owner reports completion. Verify outcomes against initial criteria.

Verification steps:
1. Reconcile deployed actions against requirements and scope.
2. Inspect new configurations, procedures, or documentation.
3. Inspect operating evidence within an appropriate period.
4. Inspect sample or full population as planned.
5. Confirm interim measures are removed or formally transitioned into permanent controls on schedule.
6. Re-assess residual risk.
7. Confirm no scope portions remain omitted.
8. Record conclusion, verifier, date, and evidence.
9. Update mapping status, Control Register, and Risk Register.

Gap statuses may include: Newly logged, Under analysis, Confirmed, Remediation in progress, Pending verification, Closed, Time-bound accepted (if permitted), or Overdue. Separate action status from compliance status: completing an action does not automatically mean the obligation is met.

If a control needs time to demonstrate operating effectiveness, keep the gap in pending verification or monitoring status. If recurrence is detected, reopen the gap or create a linked new gap while preserving prior history.

## 15. Governing obligations and mapping registers

A Compliance Obligations Register or Regulatory Mapping Register should contain sufficient data to track sources, applicability, requirements, controls, and results.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Source | Source ID, title, issuing authority, source type, URL or document location | Identify authoritative source |
| Version | Number, version, publication date, effective date, expiration date | Track validity timeframe |
| Clause | Clause ID, clause, excerpt, or reference | Trace back to basis |
| Applicability | Legal entity, activity, data, territory, conditions, applicability status | Identify bound objects |
| Obligation | Obligation ID, interpretation, verifiable requirement, deadline/frequency | Translate source into requirements |
| Links | Risk ID, Control ID, Policy ID, Process ID, Evidence ID | Connect governance and operations |
| Accountability | Legal owner, compliance owner, control owner, action owner | Assign responsibility |
| Assessment | Compliance status, period, result, confidence level, assessor | Track fulfillment |
| Gap | Gap ID, gap type, description, priority, root cause | Manage unmet items |
| Remediation | Action ID, plan, deadline, resources, status, and result | Track to closure |
| History | Version, change, editor, date, and reason | Establish audit trail |

Data may be split across multiple tables or systems, such as Source Register, Obligation Register, Control Register, Risk Register, and Action Register. What matters is that each object has a stable ID and bidirectional links for traceability.

## 16. Roles and responsibilities

Gap analysis requires coordination across Legal, Compliance, Information Security, Business Operations, and system owners.

| Role | Responsibilities |
|---|---|
| Legal / Regulatory Affairs | Verify sources, validity, scope, and legal interpretation |
| Compliance / GRC | Manage registers, coordinate mapping, assessments, and gap reporting |
| Risk owner | Assess risks caused by gaps and propose treatment |
| Control owner | Explain design, operation, and evidence of controls |
| Business / Process owner | Confirm activities, data, processes, and actual scope |
| Asset / System owner | Confirm systems, configurations, dependencies, and remediation deployment |
| Data owner / Privacy function | Identify data, purposes, access rights, and related obligations |
| Procurement / Vendor management | Evaluate vendor clauses and obligations |
| Action owner | Execute remediation plans and provide evidence |
| Approver / Leadership | Approve resources, priorities, exceptions, or risks within authority |
| Internal audit | Independently evaluate reliability of mapping and evidence per scope |

The legal interpreter is not necessarily the control operator. Clearly record who defines obligations, who confirms applicability, who executes controls, and who approves risks. Do not allow one individual to interpret obligations, assess, and approve conclusions for material matters where procedures require segregation of duties.

## 17. Monitoring changes in regulations and obligations

Mapping quickly becomes obsolete if the organization fails to track external and internal changes.

Review triggers may include:
- New instruments, amendments, replacements, or expirations.
- New guidance from regulators.
- New contracts, renewals, or clause amendments.
- Changes in licenses, legal entities, or business models.
- New services, new markets, or new data types.
- Changes in vendors, subcontractors, or data processing locations.
- Incidents, complaints, or audit findings.
- Changes in technology, architecture, or processes.
- Changes in internal policies or risk appetite.

A change monitoring process should:
1. Receive signals from reliable sources.
2. Verify source and version.
3. Analyze modified clauses.
4. Identify affected legal entities, services, data, and processes.
5. Update obligations and requirements.
6. Assess impact on risks, controls, and contracts.
7. Open gaps or actions when needed.
8. Notify owners and management.
9. Track transition deadlines and verify deployment.
10. Retain history and review evidence.

Do not rely solely on emails or news summaries to change obligation statuses. Verify official texts, effective dates, and applicability conditions. If grounds are insufficient, mark pending verification and assign a handler.

## 18. Working with third-party obligations

Vendors can create direct obligations or affect the organization's ability to fulfill its own obligations. Analyze both contractual clauses and operational responsibilities.

Items requiring mapping:
- Security and access control requirements.
- Locations of data processing, storage, and transmission.
- Subcontractors and approval mechanisms.
- Incident notification and response coordination.
- Data retention, return, and deletion.
- SLAs, availability, and recovery.
- Audit rights and provision of assurance reports.
- Obligations to support investigations and provide evidence.
- Termination, transition, and exit conditions.

A contract containing security clauses is insufficient to prove a vendor executes them properly. Map clauses to monitoring controls and evidence such as assessment reports, SLAs, review minutes, and finding remediation results. The organization remains responsible for managing its own share of responsibilities under the service model and applicable requirements.

## 19. Example: gap analysis for customer data protection obligations

A digital service enterprise processes customer information across applications, support systems, and cloud platforms. The GRC team maps obligations related to data protection, access control, retention, and incident handling. Specific obligations are verified from texts and contracts applicable to the legal entities, activities, and assessment period.

### 19.1. Translating obligations into requirements

The team clarifies verifiable requirements:
- Only individuals with a business need and valid approval may access data.
- Access rights are reviewed and revoked when no longer appropriate.
- Critical access activities are logged and auditable.
- Data is retained per defined purposes and durations.
- Processes exist to intake, assess, and handle data-related incidents.

These are illustrative requirements; the organization must verify against actual clauses and confirm interpretations before using them in formal assessments.

### 19.2. Mapping to existing controls

| Requirement | Current control | Expected evidence |
|---|---|---|
| Pre-provisioning approval | IAM workflow | Tickets, approvals, provisioning logs |
| Periodic access review | Access review | Population, owner confirmation, revocation logs |
| Access logging | Logging and SIEM | Configurations, logs, monitoring reports |
| Controlled data retention | Data retention process | Retention schedule, configurations, deletion records |
| Data incident handling | Incident response | Procedures, tickets, timeline, decisions, and notifications |

### 19.3. Findings

The assessment shows:
- Provisioning workflow is applied to full-time employees.
- Service accounts lack confirmed owners.
- Access reviews omit some vendor accounts.
- Logs are collected, yet evidence confirming log source completeness is missing.
- Retention process exists, yet several systems are not mapped to the schedule.

Findings form distinct gaps: scope, implementation, operating, and evidence gaps. Do not lump them all into a single "IAM non-compliant" item because each issue has different owners and remediation paths.

### 19.4. Prioritization and remediation

The team evaluates impact severity, involved data, access privileges, obligation deadlines, and compensating measures. The plan may include:
1. Assigning owners to service accounts and vendor accounts.
2. Adding missing account groups to the review population.
3. Establishing a process to verify log sources and alert on data loss.
4. Mapping systems into the retention schedule and checking configurations.
5. Conducting post-remediation reviews and retaining evidence.

The risk owner tracks residual risk; the control owner confirms effectiveness; GRC updates mapping and gap status. Gaps are closed only when evidence demonstrates requirements are met within appropriate scope and period.

## 20. Reporting gap analysis results

Reports must help leadership understand which obligations are unmet, what the risks are, and which decisions must be made.

A report should include:
- Objective, scope, legal entities, services, and assessment period.
- List of sources and versions used.
- Applicability determination methodology.
- Number of obligations by source and category.
- Fulfillment results by status.
- Gaps by type, priority, and accountable unit.
- Obligations with deadlines or urgent requirements.
- Evidence gaps and assessment limitations.
- Residual risks and interim measures.
- Remediation plans, resources, and target milestones.
- Decisions requiring leadership approval.
- Assumptions, limitations, and last updated date.

Dashboards should allow drilling down from aggregate numbers to obligations, clauses, controls, and evidence. A high compliance-rate chart is insufficient if it fails to show unmet critical obligations or unassessed portions.

## 21. Metrics for tracking mapping and gaps

| Metric | Reference measurement | Meaning |
|---|---|---|
| % of obligations with applicability determined | Obligations with applicability conclusion / total obligations in catalog | Measures completeness of applicability assessment |
| % of obligations mapped to controls | Applicable obligations with at least one control link / total applicable obligations | Detects obligations lacking controls |
| % of obligations with evidence | Obligations with verified evidence / total obligations requiring evidence | Measures demonstrability |
| % of open critical gaps | Unclosed critical gaps / total critical gaps | Tracks critical compliance risk |
| On-time remediation rate | Gaps verified closed on time / gaps due in period | Measures execution effectiveness |
| Average gap age | Total days open / number of open gaps | Detects backlogs |
| % of sources with version reviewed | Sources with validity verified in period / total sources to review | Measures regulatory currency |
| Repeat gap rate | Gaps recurring with same root cause / total gaps closed in period | Evaluates remediation quality |
| % of unassessed obligations | Unassessed obligations / total applicable obligations | Identifies blind spots |
| % of critical vendors mapped | Critical vendors with obligations and controls mapped / total critical vendors | Tracks supply chain risk |

Agree on denominators and measurement periods. Do not exclude unassessed obligations from denominators to inflate compliance rates. Separately report "not assessed," "insufficient evidence," and "not applicable with rationale."

## 22. Common mistakes

- **Listing documents only:** failing to translate clauses into testable obligations and controls.
- **Using unofficial sources:** relying on summaries or outdated texts without verifying validity.
- **Failing to identify legal entities and scope:** applying or excluding obligations for the wrong subjects.
- **Marking not applicable without rationale:** using N/A to conceal unassessed items.
- **Grouping multiple obligations in one row:** difficult to assign owners, test, and pinpoint gaps.
- **Rigid one-to-one mapping:** ignoring many-to-many relationships between obligations and controls.
- **Treating having a policy as compliant:** failing to check deployment and operation.
- **Treating missing evidence as always meaning non-compliance:** failing to distinguish actual state from demonstrability.
- **Not managing versions:** using expired clauses or missing changes.
- **Failing to update when services change:** missing new data, vendors, or markets.
- **Prioritizing solely by fine size:** ignoring operational, data, customer, and deadline impacts.
- **Closing gaps when tickets finish:** failing to verify controls achieved objectives.
- **Using risk acceptance in place of mandatory obligations:** creates an illusion of resolution while still failing requirements.
- **Not linking to the Risk Register:** gaps are not reflected in risk decisions.
- **Not retaining history:** unable to prove past obligations and controls.

## 23. Pre-approval self-check for gap analysis results

1. Are regulatory and contract sources official texts, correct versions, and for the right period?
2. Has applicability been determined by legal entity, activity, data, territory, and role?
3. Do not-applicable cases have documented rationale and confirmers?
4. Have clauses been translated into specific requirements without altering meaning?
5. Does each obligation have an ID, owner, and links to risks and controls?
6. Does mapping cover third parties, shared systems, and interfaces?
7. Is evidence period-appropriate, scope-appropriate, traceable to provenance, and reliable?
8. Are design, implementation, operating, scope, and evidence gaps distinguished?
9. Do compliance statuses distinguish not assessed, insufficient evidence, and N/A?
10. Do priority levels reflect obligations, deadlines, impacts, and risks?
11. Do remediation plans have owners, deadlines, resources, and verification criteria?
12. Is gap closure independently checked as appropriate and updated across related registers?
13. Is there a process to monitor changes and re-review mapping?
14. Do reports clearly state limitations, assumptions, and decisions requiring leadership action?

Gap analysis helps organizations turn scattered obligations into manageable, verifiable requirements. When sources are verified, applicability is clarified, obligations are linked to risks, controls, and evidence, and gaps are prioritized and tracked until verified closure, the organization can proactively govern compliance and clearly account for its information security risk posture.
