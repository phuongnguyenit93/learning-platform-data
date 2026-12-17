# Conflicting obligations

An organization may be concurrently governed by multiple requirement sources: laws and regulations, licensing conditions, customer contracts, vendor commitments, internal policies, and standards it has chosen to adopt. Most requirements can be satisfied simultaneously. However, they sometimes issue differing instructions, set incompatible timelines, or mandate seemingly contradictory handling of data and evidence.

For instance, one contract requires deleting customer data within a period after service termination, while another obligation may require retaining certain records for a set duration. One requirement may set a deadline for notifying customers of an incident, while another sets a deadline for reporting to a competent authority. If the organization merely picks one requirement and ignores the other, breach risk rises.

**Conflicting obligations** arise when two or more relevant obligations apply concurrently yet executing them appears impossible to satisfy together, or fulfilling one obligation risks causing the organization to breach another. Conflicts must be verified by source, scope, subject, timing, conditions, and interpretation before deciding on a treatment path.

In the SECURITY_GOVERNANCE_RISK module, managing conflicting obligations helps maintain a consistent requirement map, protect assets, delineate accountability, select controls, and track residual risk. This lesson explains how to distinguish actual conflicts from apparent conflicts, analyze impacts, find harmonized compliance options, escalate when necessary, and retain evidence for decisions and audits.

## 1. What are conflicting obligations?

Conflicting obligations occur when concurrently applicable requirements lead to irreconcilable actions, deadlines, limits, or outcomes in the same circumstances. Conflicts may involve:

- Two regulations applying to the same activity while setting differing requirements.
- A legal obligation and a contract clause demanding different handling.
- Contracts with two customers containing incompatible clauses on a shared service or process.
- Internal policies setting rules misaligned with external obligations.
- Record retention requirements conflicting with data deletion or storage limitation mandates.
- Incident notification obligations conflicting with disclosure restrictions or confidentiality clauses.
- Incompatible requirements on storage locations, data transfers, or access rights.
- Reporting, response, or remediation deadlines calculated differently.

Not every difference is an actual conflict. Two requirements may apply to different legal entities, data categories, roles, or times. One requirement may set a floor while another sets a higher bar that the organization can still meet. Before concluding a conflict exists, standardize the content and verify applicability scope.

A verified conflict requires a record stating the involved obligations, applicability basis, impact, handling approach, competent decision-maker, and monitoring conditions. Writing only "requirements conflict" without specifying exact clauses or actions is insufficient for decision-making.

## 2. Distinguishing actual conflicts from apparent conflicts

An **apparent conflict** arises when two requirements look contradictory due to incomplete reading or differences in definitions, scope, or conditions. Once clarified, the organization can satisfy both.

An **actual conflict** exists when requirements apply concurrently to the same subject and situation yet cannot be executed together under any well-founded interpretation. Actual conflicts typically require legal opinions, decisions by competent authorities, or engagement with stakeholders.

| Situation | Likely an apparent conflict when... | Requires examining actual conflict when... |
|---|---|---|
| Data retention and deletion | Retention applies only to one record type or segregated data portion | One requirement demands deleting all data while another mandates keeping that exact data during the same period |
| Incident notification | Requirements apply to different recipients or separate notices can be sent | Disclosure conditions mean meeting one mandate directly breaches another binding restriction |
| Reporting deadlines | Each deadline starts from a different event or definition | Same event, same subject, and same action, yet deadlines cannot be met simultaneously |
| Data location | Requirements apply to different data types or environments | The exact same dataset must reside in two mutually exclusive locations without valid segregation |
| Access rights | One party holds inspection rights within defined scope while the organization controls access mode | Two requirements impose incompatible direct access and access restrictions for the same data |

Before logging a conflict, ask:

1. Do both requirements genuinely apply to the same legal entity or role?
2. Do they apply to the same data, systems, transactions, or activities?
3. Are the timing and triggering conditions identical?
4. Do key terms share the same definitions?
5. Can both be met by separating data, processes, timing, or scope?
6. Are there precedence clauses, exceptions, transitions, or conflict resolution mechanisms?

If unanswered, mark status as "pending verification"; do not arbitrarily mark an obligation not applicable or pick a preferred obligation.

## 3. Common types of conflicting obligations

Categorizing helps governance teams identify which specialists to involve and what evidence to gather.

### 3.1. Content or action conflicts

Two obligations demand different actions toward the same object. For example, one requires restricting data disclosure while another requires providing information to a competent party. Verify conditions, data scope, and valid provision mechanisms.

### 3.2. Deadline conflicts

Obligations may set different deadlines for the same activity, such as incident notification, record provision, request response, or remediation.

Do not compare day counts blindly. Identify the exact clock-start event, day-counting rules, pause conditions, recipients, and required information. For identical actions and identical triggers, meeting the earlier deadline may satisfy both in some cases; verify this rather than assuming it.

### 3.3. Retention, deletion, and preservation conflicts

One obligation may require deleting data once its purpose ends or a contract terminates; another may require keeping records for a duration or preserving data for investigations, disputes, or inspections.

Distinguish operational data, transaction records, backups, logs, personal data, and legal records. Restricted storage, segregation, access locks, category-based deletion, or retaining the minimum required subset may apply where permitted. Every approach must rest on verified grounds and scope.

### 3.4. Processing location or data transfer conflicts

One requirement may restrict where data is stored or processed; another may involve cross-border services, remote support, or third-party access.

Map data flows to identify primary storage, replicas, logs, support access locations, subprocessors, and transfer mechanisms. A vendor's headquarters address is insufficient to determine data location.

### 3.5. Disclosure and confidentiality conflicts

An organization may have to disclose information to customers, competent authorities, auditors, or investigators while protecting trade secrets, personal data, or third-party information.

Determine which information the recipient is entitled to receive, purpose, scope, transmission channel, security conditions, and data minimization. Do not send entire datasets when only a subset is required.

### 3.6. Conflicts between external requirements and internal policies

Internal policies may be stricter than, different from, or outdated relative to external mandates. Determine which policies may be amended through governance and who holds exception authority. Never use internal exceptions to bypass mandatory legal or contractual obligations.

### 3.7. Conflicts between contracts or commitments

Two customers may demand different retention durations, data locations, inspection rights, or notification deadlines. If a shared service cannot satisfy both simultaneously, evaluate partitioning design, contract clauses, service scope, or continued service feasibility.

### 3.8. Technical standard or control method conflicts

Standards or contracts may specify differing methods, algorithms, configurations, or procedures. Verify versions, applicability scope, compatibility requirements, and whether a technical solution satisfies both. Do not pick an option merely because it is familiar or already deployed.

## 4. Sources and warning signs

Conflicts can surface at many points, not solely during legal text reviews.

**During new requirement intake:** new contracts, customers, products, or operations in new territories may create obligations differing from current workflows.

**When requirement sources change:** laws, regulations, contract terms, standards, or policies are amended, renewed, or replaced.

**During service design:** data architecture, vendors, storage locations, and remote support rights can create obligations hard to meet concurrently.

**During incident handling:** reporting timelines, confidentiality, evidence preservation, and coordination mandates may intersect.

**During audits or compliance assessments:** findings show two units applying conflicting interpretations or one procedure fulfilling one rule while breaching another.

**During operational changes:** mergers, restructuring, entity changes, data migrations, vendor swaps, or service retirements can alter applicability.

Warning signs include:

- Two contracts specify differing deadlines or audit rights for the same service.
- Operations teams receive instructions impossible to execute simultaneously.
- Systems carry inconsistent retention or deletion rules.
- A vendor rejects a request claiming another clause prohibits it.
- Compliance and business units reach conflicting conclusions on the same obligation.
- An internal exception is used to handle a requirement likely originating from law or contract.
- Compliance records state "met," yet evidence shows a related requirement went unaddressed.

Organizations should enable staff, control owners, and vendor managers to report conflicts or unclear requirements. Do not expect them to reach legal conclusions before escalating to appropriate roles.

## 5. Verifying each obligation before comparing

Errors often begin by comparing two incomplete excerpts. Before analyzing conflicts, verify the source and full content of each obligation.

For each requirement, record:

- Source name, issuing authority, or contracting parties.
- Document ID, contract, clause, or version.
- Issue date, signature date, effective date, and expiration date if any.
- Amendments, addenda, or related clauses.
- Accountable legal entity, unit, or role.
- Covered activities, data, systems, and territories.
- Triggering conditions, deadlines, and exceptions.
- Basis establishing mandatory nature.
- Person or department that verified it.

Do not rely solely on summaries, forwarded emails, or old slide decks when official sources can be retrieved. For contracts, inspect addenda, amendments, order of precedence clauses, and referenced documents. For regulations, verify active version and applicability scope.

If a source cannot yet be verified, record the limitation clearly. Never treat a draft, unofficial translation, or expired text as an active requirement.

## 6. Standardizing requirements into comparable components

To spot conflicts, express each obligation in a uniform structure:

> **Subject must [action] for [object] when [triggering condition], within [deadline/frequency], at [scope/location], subject to [conditions or exceptions], and retain [evidence].**

Example:

| Component | Obligation A | Obligation B |
|---|---|---|
| Subject | Service provider | Data-operating unit |
| Action | Notify incident | Report incident |
| Object | Affected customers | Competent authority |
| Triggering condition | Incident within contract scope | Event meeting reporting criteria |
| Deadline | Per contract clause | Per applicable requirement |
| Content | Initial details and updates | Content per prescribed form or requirement |
| Evidence | Notification and acknowledgment | Report record and acknowledgment |

When standardizing, preserve legal meaning and do not invent conditions. If terms across two sources differ, record definitions and request clarification rather than assuming equivalence.

This structure exposes when two requirements actually apply to different recipients or different triggers. It also clarifies what can share one common workflow versus what needs separate handling.

## 7. Analyzing conflict severity

After verifying and standardizing, assess the conflict with these questions:

1. Do both requirements share the same object and scope?
2. Can both be executed simultaneously by separating data, roles, systems, or timing?
3. Does one set a floor while the other adds supplemental conditions?
4. Is there a precedence clause, order of application, or conflict resolution mechanism?
5. Is there a reasonable interpretation allowing both to be satisfied?
6. If simultaneous fulfillment is impossible, which action risks breaching which requirement?
7. What are the consequences and remediation deadlines?
8. Who must confirm the conclusion?

Outcomes can be classified as:

| Analysis outcome | Meaning | Handling direction |
|---|---|---|
| No conflict | Requirements apply to different scopes or can be satisfied together | Record distinction and maintain traceability |
| Apparent conflict | Difference resolves when clarifying definitions, conditions, or scope | Update interpretation and operational guidance |
| Harmonizable by design | Requires partitioning, separating data, workflows, or timing | Design controls and verify |
| Unresolved conflict | Requires specialist opinion or additional facts | Route to Legal/Compliance and track status |
| Verified actual conflict | Cannot be satisfied concurrently under well-founded interpretation | Submit to competent authority to decide approach, limits, and risks |
| Insufficient basis | Missing source, version, or applicability data | Do not conclude; request supplemental verification |

Do not label something an "actual conflict" merely because two requirements use different wording. Record rationale, sources, and confirmers.

## 8. Avoid applying one mechanical hierarchy

A common mistake is assuming a rigid order applies to every situation—such as always picking law, then contract, then policy. In reality, resolution depends on source, authority, scope, interpretive rules, and concrete facts.

Guiding principles:

- Mandatory legal obligations cannot be waived merely by contract clauses or internal decisions.
- Valid contracts create obligations among parties within the scope of clauses and governing law; they cannot be ignored simply because an internal process is unready.
- Internal policies must be managed under the organization's approval and amendment rules, yet cannot diminish external obligations.
- Voluntary standards can become commitments when placed into contracts, licenses, certification programs, or internal policies.
- When conflicts occur between regulations or jurisdictions, identify applicable conflict rules and obtain competent specialist opinion.
- Contractual order-of-precedence clauses resolve relationships only among designated clauses or documents; they do not automatically resolve conflicts with external obligations.

Do not independently decide one obligation "outranks" another without grounds. Legal or qualified legal counsel must verify interpretations and consequences. If engagement with authorities or partners is needed, conduct it through approved channels and authorized representatives.

## 9. Finding harmonized compliance options

Before concluding two obligations cannot both be met, explore design options enabling compliance with both.

Options may include:

### 9.1. Data segregation

Separate data by type, subject, purpose, or retention period. For instance, records mandatorily retained can be isolated from operational data requiring deletion, with restricted access and a defined retention purpose.

### 9.2. System or environment partitioning

Use separate storage regions, environments, or accounts for datasets carrying conflicting mandates. Evaluate replication flows, backups, logs, and administrative access so data does not spill into improper regions.

### 9.3. Role and access separation

If one obligation mandates providing records to an authority while another mandates confidentiality, apply approval workflows, data minimization, access logging, and secure transmission channels.

### 9.4. Separating workflows and recipients

One event may trigger multiple notification obligations. Maintain one shared coordination process while generating tailored notices per recipient, content, deadline, and approval chain.

### 9.5. Adjusting service design

Modify processing locations, architecture, vendors, customer tenanting, or service features to satisfy differing mandates. Assess costs, transition risks, and customer impacts.

### 9.6. Clarifying or amending contracts

When conflicts lie between negotiable contract clauses, propose addenda, amendments, or unified procedures. All changes require acceptance by authorized parties and impact checks across other contracts or obligations.

### 9.7. Restricting or suspending activities

If no valid way exists to fulfill requirements, the organization may need to restrict features, stop ingesting new data, suspend a processing flow, or refrain from offering the service within affected scope. Decisions must rest on risk assessment and proper authority.

## 10. Process for handling conflicting obligations

A governance process can follow ten steps.

### Step 1 – Intake and registration

Record detection source, suspected conflicting obligations, affected systems or activities, reporter, and timestamp. Assign a case ID for tracking.

### Step 2 – Preserve sources and versions

Collect relevant texts, contracts, addenda, policies, and documents. Record versions, effective dates, official sources, and verifiers.

### Step 3 – Determine applicability

Check subject, legal entity, territory, activity, data, role, conditions, and timing. Eliminate non-applicable requirements with documented rationale.

### Step 4 – Standardize requirements

Express each obligation by subject, action, object, trigger, deadline, scope, exceptions, and evidence.

### Step 5 – Analyze conflict

Identify differences in content, deadlines, data, location, access rights, disclosure, or accountability. Separate apparent conflicts from actual conflicts.

### Step 6 – Specialist consultation

Engage Legal, Compliance, business owners, Information Security, Privacy, contract management, and vendor management as appropriate. Record opinions and unresolved disagreements.

### Step 7 – Propose options

Evaluate harmonization, design adjustments, contract amendments, activity restrictions, or other options. Compare effectiveness, cost, timeline, feasibility, and residual risk.

### Step 8 – Approval and escalation

Submit conclusions, options, and limitations to competent authority. If legal interpretation is involved, obtain appropriate opinion before deploying. Never let operational teams unilaterally drop an obligation.

### Step 9 – Implement and update the obligations map

Update obligation catalogs, traceability matrices, controls, procedures, contracts, guidance, and role assignments. Notify affected units.

### Step 10 – Verify and monitor

Verify whether the chosen option satisfies identified obligations, monitor metrics and conditions, and re-assess when requirement sources or activities change. Close the case with appropriate evidence and decisions.

## 11. Assessing risk while a conflict remains unresolved

While awaiting verification or decision, risk may persist. Evaluate impacts of each option and the interim state.

Assessment dimensions may include:

- Legal risk and enforcement exposure.
- Contractual risk, disputes, or loss of service eligibility.
- Data, privacy, and information security risks.
- Operational disruption or loss of resilience.
- Financial, reputational, and customer trust risks.
- Risks to individuals' or stakeholders' rights.
- Risks arising from delaying decisions.
- Vendor or third-party dependency risks.

Do not rely solely on aggregate scoring. State scenarios, assets, consequences, likelihood, exposure duration, and assumptions. For time-bound obligations, slow verification itself creates distinct risk.

### Interim measures

Depending on context, apply:

- Restrict new data processing or sharing.
- Isolate systems or partition data.
- Increase logging and monitoring.
- Restrict access rights or require dual approval.
- Preserve relevant evidence.
- Suspend a feature or processing flow.
- Notify management and required roles.
- Set a clear deadline to complete verification and decision.

Interim measures must never be presented as waiving obligations. They serve only to reduce risk during handling and must be re-evaluated.

## 12. Roles and authority

Resolving conflicting obligations requires engaging appropriate roles. Reference structure:

| Role | Responsibilities |
|---|---|
| Legal | Verify sources, scope, and legal/contractual interpretation; advise on options |
| Compliance / GRC | Coordinate cases, maintain catalogs, run traceability analysis, and track decisions |
| Obligation owner | Ensure requirements translate into work and controls |
| Risk owner | Assess impacts and residual risk, propose treatment within authority |
| Control owner | Evaluate feasibility of designing or adjusting controls to meet requirements |
| Asset / data owner | Identify data, purposes, classification, and operational impact |
| Vendor / procurement management | Clarify clauses, responsibilities, and contract amendment feasibility |
| Information security / privacy | Assess impact on security, data, and architecture |
| Unit management | Allocate resources and execute decisions within assigned scope |
| Competent leadership | Decide material options, resources, and escalations |
| Internal audit | Independently assess process and evidence per audit scope |

### Illustrative RACI

| Activity | Legal | GRC / Compliance | Business owner | Control owner | Leadership |
|---|---|---|---|---|---|
| Verify sources and versions | A/R | C | C | I | I |
| Determine applicability | A/R | R | C | C | I |
| Standardize and map obligations | C | A/R | R | C | I |
| Assess risks and impacts | C | C | A/R | C | I |
| Design control options | C | C | A | R | I |
| Propose handling for material conflicts | R | R | C | C | A |
| Implement decision | C | C | A/R | R | I |
| Track and report | C | A/R | R | R | I |

RACI must be tailored to actual delegations. For each material decision, identify the final authority. Consulting Legal does not replace management approval; conversely, management approval does not replace required legal verification.

## 13. Records and evidence of conflict resolution

A good record enables reviewers to understand why a conflict was logged, how the organization analyzed it, and who decided.

| Record element | Content |
|---|---|
| Conflict ID | Unique conflict identifier |
| Detection source | Unit, event, audit, contract change, or regulation |
| Obligations A and B | Obligation IDs, sources, clauses, versions, and effective dates |
| Applicability | Subjects, scope, activities, data, territories, and rationales |
| Standardized content | Subject, action, object, conditions, deadlines, and evidence |
| Conflict analysis | Differences, apparent vs. actual conflict, and reasoning |
| Specialist opinions | Legal, Compliance, Privacy, Security, or relevant specialists |
| Risk | Scenarios, impacts, likelihood, and interim risk |
| Options | Alternatives, costs, benefits, dependencies, and constraints |
| Decision | Selected option, approver, rationale, and date |
| Conditions | Scope, interim controls, timeframe, and stop conditions |
| Implementation | Actions, owners, milestones, and statuses |
| Evidence | Configurations, contracts, notices, minutes, logs, and test results |
| Monitoring | Metrics, review schedule, triggers, and results |
| Closure | Basis for closure, confirmations, and change history |

Evidence requires source, date, creator or confirmer, scope, and traceability. If specialist advice is discussed verbally, record conclusions and confirmers per record-keeping procedures.

Legal, contractual, or sensitive details in records require appropriate protection. Access must follow need-to-know and security rules; retaining records does not justify keeping underlying data beyond permitted periods or scope.

## 14. Updating the obligations map and controls post-decision

When a conflict is resolved or an interim approach adopted, update governance documents in sync.

Examine:

- Obligations catalog and applicability conclusions.
- Matrix of obligations – risks – control objectives – activities – evidence.
- Related policies, standards, and procedures.
- Contracts, addenda, and commitments with customers or vendors.
- Assignments of obligation, risk, and control owners.
- System configurations, data flows, and access permissions.
- Monitoring plans, metrics, and alert thresholds.
- Exceptions, residual risk, and review dates.

Each change requires version, effective date, proposer, approver, and link to the conflict case. Do not update only a summary sheet while leaving live procedures or configurations unchanged.

After deployment, verify in practice. For example, if the solution is data partitioning, verify new data, backups, logs, and remote support access all respect the partition. If the solution is separate notification workflows, test recipient lists, timelines, and approval flows.

## 15. Tracking open conflicts and governance metrics

Conflicts may linger while awaiting specialist opinions, contract negotiations, or architecture changes. Track case age and decision deadlines.

Potential metrics:

| Metric | Meaning |
|---|---|
| Open conflicts | Scale of unresolved issues |
| Conflicts pending applicability verification | Gaps in understanding sources and scope |
| Conflict case age | Elapsed time from detection to present |
| Conflicts overdue for decision | Issues missing target milestones |
| % of conflicts with owner and approver | Clarity of accountability assignment |
| % of cases with specialist opinion and evidence | Quality of decision basis |
| Recurring conflicts by source or type | Systemic issues in contracts, policies, or architecture |
| On-time action implementation rate | Effectiveness of decision execution |
| Cases exceeding risk limits while pending | Exposure requiring escalation |

Each metric needs a definition, scope, data source, frequency, and accountable person. Do not target lower open-case counts by closing cases prematurely without grounds. Resolution quality and residual risk matter more than closure counts.

### Leadership reporting

Reports should highlight:

- New conflicts with material impact.
- Verified actual conflicts and options awaiting decision.
- Conflicts with unclear applicability or needing legal opinion.
- Deadlines and affected operations.
- Interim risks and temporary measures.
- Decisions, budgets, or contract amendments needing approval.
- Prolonged or recurring conflicts.
- Implementation evidence and verification outcomes.

Summary reports should not expose sensitive details beyond recipients' needs. Tier reports by access rights while preserving sufficient information for competent decision-makers.

## 16. Practical example: conflict between data retention and deletion requirements

An enterprise provides an order-management service to customers. Upon contract termination, service terms mandate returning or deleting customer data per agreed procedures. Concurrently, certain transaction records may fall under retention requirements from another obligation of the enterprise. Operations receives a request to delete all data yet is unsure whether a subset of records may be retained.

### 16.1. Recording both obligations

| Component | Obligation A – Contractual data deletion | Obligation B – Record retention |
|---|---|---|
| Source | Contract and data processing addendum | Legal source or other obligation needing verification |
| Subject | Service provider regarding customer data | Legal entity bound by retention obligation |
| Object | Customer data within service scope | Transaction record types required to be retained |
| Condition | Contract ends and transition conditions expire | Records fall within applicable type and retention duration |
| Action | Return or delete per clauses | Preserve records within necessary scope |
| Evidence | Return/deletion confirmation and processing logs | Record catalog, retention basis, and access logs |

### 16.2. Verifying before concluding

The team must verify:

- Does the contract demand deleting all data or permit retaining parts required by mandatory obligations?
- Does the retention obligation apply to the enterprise, its role, and this record type?
- Which exact records must be kept, for how long, and on what basis?
- Can operational data, backups, logs, and transaction records be separated?
- Who holds authority to approve retention and who handles deleting the remainder?
- Is there a requirement to notify the customer regarding retained portions?

Never assume all customer data must be retained or all data must be deleted immediately. Determine exact record type, purpose, basis, and scope.

### 16.3. Options to consider

If grounds exist to retain a subset of records, the organization can:

1. Classify data by obligation and purpose.
2. Separate records requiring retention from operational data no longer needed.
3. Restrict access rights and allow use strictly for defined purposes.
4. Set a review and deletion deadline when the retention basis ends.
5. Delete data outside retention scope within contractual timeframes.
6. Store basis, decisions, catalog, and deletion/retention evidence.
7. Notify or confirm with the customer per verified clauses and grounds.

If no valid basis exists to retain data, execute the deletion obligation per applicable requirements. If two sources are genuinely irreconcilable, escalate to Legal and competent authorities before taking irreversible actions.

### 16.4. Post-decision monitoring

Track:

- Percentage of data classified and tagged with retention bases.
- Amount of out-of-scope data still remaining.
- Status of access restrictions.
- Percentage of deletion requests completed on time.
- Number of records reaching review and deletion due dates.
- Confirmation evidence from systems and vendors.

This example shows conflict analysis must trace from source and scope through data design, access rights, deadlines, and evidence. A decision has value only once implemented and verified.

## 17. Practical example: conflict over incident notification deadlines

An enterprise operating an online service has a contractual obligation to notify customers when an incident affects services or data. Concurrently, another reporting mandate may apply when an event meets specified criteria. The two sources set different deadlines and content requirements.

### 17.1. Avoid comparing deadlines mechanically

Determine:

- Which event triggers each obligation?
- What point counts as detecting or confirming an incident?
- Do obligations apply to the same legal entity or different parties?
- Is the recipient the customer, a competent authority, or another stakeholder?
- Are staged initial and follow-up notices permitted?
- Are there confidentiality rules or disclosure restrictions?

Two deadlines may differ because event definitions and recipients differ. One shared coordination process can support both, yet content, approvals, and evidence must be managed separately.

### 17.2. Designing the coordination process

- Log detection timestamp and detection source.
- Triage the event and identify potentially triggered obligations.
- Route to Legal/Compliance and service owner to verify scope.
- Track each deadline as a separate work item.
- Prepare information tailored to each recipient and requirement.
- Check content, disclosure rights, and approver.
- Send via approved channels and retain receipts.
- Provide follow-up updates and remediation results as required.

Never delay a verified obligation merely because another obligation remains unclear. Process in parallel by milestone and escalate immediately if a deadline is at risk.

## 18. Common mistakes

**Assuming every difference is a conflict.** Verify subjects, scope, definitions, timing, and conditions before concluding.

**Using one uniform precedence order for all sources.** Handling depends on source, governing law, clauses, and circumstances. Obtain specialist verification.

**Reading only main clauses.** Addenda, amendments, referenced documents, and precedence clauses can change interpretation.

**Picking one obligation and ignoring the other.** Seek simultaneous fulfillment options or a well-founded decision when impossible.

**Self-interpreting legal requirements.** Escalate unclear items or actual conflicts to Legal or competent experts.

**Using internal exceptions to bypass external obligations.** Policy exceptions do not alter laws or contracts.

**Failing to assess interim risk.** Unresolved conflicts can cause missed deadlines or improper ongoing data processing.

**Recording decisions without updating operations.** Update catalogs, procedures, contracts, configurations, and assignments.

**Omitting rationales and specialist opinions.** Missing records make decisions hard to verify or defend later.

**Closing a conflict once an option is picked.** Verify implementation, evidence, and residual risk before closing.

## 19. Case study exercise

A SaaS enterprise serves multiple business customers. Systems share a common storage platform, yet Customer A's contract mandates deleting their data after service termination. Customer B's contract mandates retaining certain support records for a longer period. Concurrently, operations receives a request to retain access logs for incident investigations. Some data is copied into periodic backups.

### Tasks

1. Identify obligation sources and information needing verification.
2. Standardize each requirement by subject, action, object, conditions, deadlines, and evidence.
3. Distinguish what may be an apparent conflict versus what requires verifying actual conflict.
4. Propose how to partition data, logs, and backups.
5. Identify participating roles and competent decision-makers.
6. Propose interim measures while awaiting conclusions.
7. Define evidence and metrics to monitor post-decision.

### Analysis hints

First verify which data, legal entities, and services Contracts A and B cover, and whether clauses exist on retention, deletion, backups, or legal obligations. Access logs must be classified: whether logs contain personal data or customer secrets, retention period, purpose, and access rights.

Data can be partitioned by customer and record type, yet check whether backups and monitoring systems retain out-of-scope data. If logs must be retained for investigations, define basis, minimum scope, access rights, and duration. Do not assume all backup data is exempt from deletion mandates.

Legal verifies clauses and obligations; GRC maintains records; data and service owners define scope; control owners design partitioning, deletion, and retention; leadership approves options with material impact. Meanwhile, restrict access, halt unnecessary copying, and preserve evidence under verified instructions.

Evidence includes data maps, partition configs, deletion logs, retained-record catalogs, approvals, backup check results, and vendor confirmations. Metrics may include percentage of data tagged with retention policies, on-time deletion requests, remaining out-of-scope data, and retained records overdue for review.

## 20. Knowledge self-check

**Question 1.** What are conflicting obligations?

- A. Any two documents with differing wording.
- B. A situation where two or more obligations apply concurrently yet executing them appears or actually is impossible to satisfy together.
- C. An obligation already closed in the catalog.
- D. Having multiple internal policies in an organization.

Answer: **B**. Verify applicability and scope before concluding an actual conflict exists.

**Question 2.** Why distinguish apparent conflicts from actual conflicts?

Suggested answer: Because differences may stem from scope, subjects, timing, or definitions. Clarifying them may enable meeting both without prioritizing one over the other.

**Question 3.** Can one fixed precedence order be applied to all conflicts among law, contract, and policy?

Answer: **No**. Determine sources, scope, governing law, clauses, and concrete circumstances; escalate unclear issues to Legal or competent experts.

**Question 4.** When one requirement mandates deleting data and another may mandate keeping records, what should be done first?

Suggested answer: Verify data type, subjects, purpose, basis, duration, and scope of each requirement; then evaluate data segregation, restricted retention, or category-based deletion with appropriate specialist input.

**Question 5.** While resolving a conflict, does the organization need to manage risk?

Answer: **Yes**. Assess deadlines, impacts, interim measures, accountable persons, and escalation mechanisms; do not let awaiting opinions cause verified obligations to be missed.

**Question 6.** Why must conflict resolution decisions be updated in the obligations map and controls?

Suggested answer: So that procedures, responsibilities, configurations, contracts, metrics, and evidence reflect the same decision; otherwise operations may continue following old requirements.

**Question 7.** When can a conflict case be closed?

Suggested answer: When grounds and applicability are verified, the option is approved and deployed, obligations are satisfied or handled via valid mechanisms, evidence is checked, and residual risk is recorded.

---

Managing conflicting obligations requires verifying sources, scope, and interpretations before deciding. When each conflict is standardized, analyzed, consulted with the right roles, handled via well-founded options, and monitored with evidence, the organization reduces cross-breach risks, preserves operational consistency, and accounts clearly for residual risk.
