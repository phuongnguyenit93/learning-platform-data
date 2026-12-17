# Updating when regulations change

Laws and regulatory requirements can be newly issued, amended, supplemented, replaced, or repealed. A change that appears to affect only one clause can trigger broad work: revising policies, adjusting procedures, changing system configurations, updating contracts, training staff, and adding evidence. If an organization merely saves the new text without identifying affected operations, its regulatory mapping can quickly become obsolete.

**Regulatory mapping** is the process of linking requirements from texts and competent authorities to specific obligations, operational scope, risks, controls, owners, and organizational evidence. When regulations change, the organization must manage that change as a controlled change: verify source and validity, compare content, assess applicability, analyze impact, update mappings, deploy actions, and verify outcomes.

In information security risk governance, timely updates help the organization spot new obligations, avoid relying on outdated interpretations or controls, and maintain an audit trail for accountability. This lesson focuses on how an organization operates the process of updating regulatory mapping when external changes occur or internal context alters regulatory applicability.

## Learning objectives

After this lesson, learners can:

- Explain why regulatory mapping must be maintained when regulations change.
- Identify types of changes and information sources to monitor.
- Verify instruments, versions, status, effective dates, and transitional provisions.
- Perform a delta analysis between old and new requirements.
- Assess applicability and impacts on legal entities, activities, data, systems, and third parties.
- Update links among requirements, obligations, risks, controls, owners, and evidence.
- Plan deployment, testing, communication, and change traceability.
- Monitor progress, exceptions, and post-update effectiveness.

## 1. Regulatory mapping and the need for updates

Regulatory mapping helps convert regulatory content into a manageable structure. Instead of storing only a list of document titles, the organization identifies which clauses apply, which obligations arise, which activities are needed, and what evidence proves fulfillment.

A typical mapping chain takes the form:

**Regulatory source → Clause → Obligation → Applicability scope → Risk → Control objective → Control activity → Owner → Evidence**

For example, a regulatory requirement may mandate protecting data during processing. That obligation may map to data classification, access control, encryption, vendor management, and log retention processes. Each control carries its own accountable person and evidence.

When a clause is amended, old links may no longer hold. A change in data scope may bring previously out-of-scope systems into assessment scope. A change in reporting deadlines may require updating incident response procedures, contact rosters, and time-tracking tools.

### 1.1. Why maintain mapping?

- **Ensure currency:** avoid relying on expired texts or superseded clauses.
- **Identify impacts:** pinpoint affected procedures, systems, and units.
- **Manage deadlines:** track effective dates, transition periods, and completion milestones.
- **Reduce compliance gaps:** detect new obligations lacking controls or controls failing to meet criteria.
- **Avoid unnecessary rework:** recognize where existing controls already partially satisfy new requirements.
- **Support accountability:** demonstrate the organization detected changes, assessed impact, and deployed actions.
- **Link risk governance:** update risk scenarios, decisions, and residual risk levels when obligations shift.

### 1.2. Mapping is not a one-to-one link

One clause may generate multiple obligations and require multiple controls. One control may also support multiple obligations from different sources. Thus, mapping is typically a many-to-many relationship.

For example, an access rights management process may support data protection mandates, system security requirements, contractual commitments, and internal policies. If one source is amended, determine which obligation portion changed and check whether the shared control still satisfies all linked requirements.

Do not mark a clause "fulfilled" merely because a control name is linked. Check content, scope, design, operation, and evidence of that control.

## 2. Types of changes to identify

Not every new announcement or document creates new obligations. Before updating mapping, classify the change and determine the source's legal status or binding force.

| Change type | Content | What to verify |
|---|---|---|
| New issuance | A new text or requirement appears | Covered subjects, scope, effective date, and new obligations |
| Amendment / supplement | One or more clauses are modified | Old vs. new content, related clauses, transitions |
| Replacement | A new text replaces a previous one | Continuing clauses, replaced clauses, and old references |
| Repeal | A requirement or text ceases to be effective | Which obligations terminate vs. which remain under other sources |
| New guidance or interpretation | Competent authority clarifies implementation | Binding force, scope, and impact on current interpretation |
| License or condition change | Operating conditions or entity-specific mandates change | Legal entities, services, deadlines, and new responsibilities |
| Contract change | Customers or partners update commitments | Signed clauses, effective date, and affected services |
| Internal context change | Organization changes entities, locations, sector, data, or service model | Whether old regulations begin or cease applying |

### 2.1. Distinguishing issuance, effective date, and applicability

A text may have separate issue dates, publication dates, effective dates, and transition milestones. Do not assume publication date equals the date all obligations begin applying.

Records must distinguish:

- Issue or signature date.
- Official publication or posting date.
- Effective date.
- Expiration or replacement date, if any.
- Transition period.
- Implementation milestones specific to individual obligations.

If an instrument has staggered timelines, plan per obligation. Some requirements may apply immediately while others take effect only after a transition period.

### 2.2. Mandatory changes versus reference materials

Monitored sources may include statutes, sector rules, decisions, licenses, guidance, notices, standards, and explanatory materials. These do not carry identical binding force.

Verify:

- Which agency or organization issued it.
- Basis and authority for issuance.
- Whether the document is mandatory, guidance, recommended, or informational.
- Whether it was subsequently amended or corrected.
- Whether related texts specify details or implementation rules.

Newsletters, consulting articles, or industry associations can signal changes. Before altering compliance conclusions, verify official sources and original text content.

## 3. Establishing a change monitoring mechanism

An effective update process needs information sources, owners, review frequency, and a way to turn signals into work. Relying on one individual reading news when time permits cannot guarantee timely detection.

### 3.1. Information sources

Depending on operational scope, monitored sources may include:

- Official databases and statutory publication portals.
- Websites of sector regulators.
- Notices sent directly to legal entities or licensed units.
- License, decision, and operating condition updates.
- Contract change notices, RFP requirements, and customer commitments.
- Vendor notices regarding service or processing-location changes.
- Professional bodies, advisors, and legal tracking services for signal detection.

Source lists must be tailored by country, sector, legal entity, and activity type. No single generic source list fits every organization.

### 3.2. Assigning monitoring responsibilities

| Role | Typical responsibilities |
|---|---|
| Legal | Monitor statutory sources, verify texts, and advise on interpretation |
| Compliance | Manage obligations register, coordinate impact assessments, and report |
| Information security | Assess impact on policies, architecture, controls, and security risks |
| Process owner | Identify operational changes and execute actions |
| System / data owner | Assess impact on applications, configurations, data flows, and evidence |
| Procurement / vendor management | Track changes in contracts, services, and third-party commitments |
| Competent leadership | Prioritize resources, resolve escalated issues, and approve plans |

A smaller organization may assign multiple roles to one person. Still, specify who detects, who verifies, who decides applicability, who implements, and who confirms outcomes.

### 3.3. Frequency and detection mechanisms

Combine:

- Continuous or automated monitoring for official sources offering alert services.
- Periodic weekly or monthly reviews depending on pace of change and risk level.
- Event-driven reviews upon direct notices, new contracts, or operational changes.
- Targeted reviews prior to launching products, opening locations, or processing new data categories.

Frequency must match sector criticality and pace of change. For requirements with short deadlines or severe consequences, establish rapid notification channels and backup contacts.

### 3.4. Logging initial signals

Upon detecting a new document, there is no need to immediately conclude controls must change. First, log the signal:

- Source and link to document.
- Title, number, or reference code.
- Issuing authority.
- Detection date and publication date.
- Suspected change type.
- Potentially affected domains.
- Person responsible for verification.
- Target date for initial assessment.

Early logging prevents losing track of information while awaiting detailed analysis.

## 4. Verifying texts and versions

Before analyzing impact, verify that the document is from a reliable source, is the right version, and check its exact status. Drafts, news articles, or reference briefs must not be processed as active texts.

### 4.1. Verification steps

1. Access the official publication or authoritative source.
2. Verify title, number, issuing authority, and document type.
3. Check status: draft, issued, effective, amended, superseded, or repealed.
4. Identify issue date, publication date, effective date, and transition periods.
5. Locate amending, correcting, implementing guidance, or related instruments.
6. Determine which clauses changed and which remain intact.
7. Save a copy or reference link along with verification timestamp.
8. Escalate unclear items to Legal or competent specialists.

### 4.2. Version management

Each regulatory mapping record should reference the exact source version. Use an identifier structure combining source ID, clause ID, version, or effective date. Do not overwrite old content without preserving history, because audits may require proving which requirements applied at an earlier date.

For example, a record may store:

| Field | Illustrative value |
|---|---|
| Source ID | REG-SEC-01 |
| Clause ID | Clause 4.2 |
| Source version | Amendment issued in year N |
| Effective date | Date specified in the text |
| Status | In force within applicable scope |
| Prior record | Previous version of the same clause |
| Verification date | Date the assignee checked the official source |

Values illustrate management structure only and do not represent any specific statute.

### 4.3. Storing verification evidence

Evidence may include downloads from official sources, document hashes/IDs, timestamps, version metadata, or copies archived under document control rules. Protect integrity and accessibility. If storing links only, verify the link resolves to the exact document and contains enough metadata to identify version.

## 5. Delta analysis between old and new regulations

Delta analysis determines what changed, what stayed the same, and what those changes mean for the organization. Do not simply read the new text and jot down highlights; compare clause by clause and obligation by obligation.

### 5.1. Content comparison

For each modified clause, identify:

- Content prior to the change.
- New content.
- Terms, definitions, or conditions added, removed, or edited.
- Affected subjects and scope.
- New or adjusted obligations.
- Deadlines and transitional provisions.
- Exceptions or exclusions.
- Relationships to other clauses.

### 5.2. Types of deltas

| Delta type | Generic example | Analysis question |
|---|---|---|
| Scope expansion | Adding data types or services in scope | Are there new systems or units to add to mapping? |
| Scope narrowing | Removing an activity group | Do other obligations still apply to that group? |
| Increased requirement stringency | Adding controls or protection levels | Are existing controls still effective enough? |
| Deadline change | Adjusting notification or record retention periods | Can processes and tools meet the new milestone? |
| Subject change | Adding roles or responsibilities | Who in the organization must assume new duties? |
| Definition change | Clarifying terms or subject categories | Do internal classifications and scope need revision? |
| Additional reporting | Adding data or formats to report | Are data sources and approval workflows ready? |
| Requirement repeal | A clause no longer applies | Do other mandates, contracts, or policies still require keeping it? |

### 5.3. Compare beyond wording

A small definition change can ripple across many processes. For instance, if a term's scope widens, check whether additional data, vendors, or systems now fall in scope. Conversely, rephrased wording that leaves actual obligations unchanged may require no control changes.

Analysis must combine clause reading, understanding actual operations, and specialist input. If unsure whether a change creates a new obligation or clarifies an existing one, mark pending verification rather than jumping to conclusions.

### 5.4. Sample delta table

| Clause | Before change | After change | Meaning for organization | Preliminary action |
|---|---|---|---|---|
| REG-01.4 | Scope covers service group A | Adds service group B | Verify whether new services fall in scope | Review service catalog and legal entities |
| REG-02.1 | Handling time follows legacy workflow | New time milestone introduced | Internal workflow may no longer suffice | Assess process and tracking tools |
| REG-03.2 | Reporting accountability unspecified | Clarifies point-of-contact role | Must assign and update RACI | Confirm obligation owner |

Delta tables must reference sources and versions so reviewers can verify.

## 6. Assessing applicability and impact

Not every change applies to every unit. After identifying deltas, assess whether the organization falls under the regulated subjects and which operational areas are impacted.

### 6.1. Checking applicability

Consider:

- Which legal entities and units are affected.
- Which activities, products, or services fall in scope.
- Which data and data subjects are involved.
- Locations of processing, storage, or service delivery.
- The organization's role in processing or service delivery relationships.
- Conditions on scale, licensing, or transaction types.
- When applicability conditions take effect.
- Relevant exceptions or transitional rules.

Applicability conclusions require rationale. If not applicable, record rationale, confirmer, and conditions triggering re-evaluation.

### 6.2. Layered impact analysis

One change can impact multiple layers of the organization:

| Layer | Content to evaluate |
|---|---|
| Governance | Policies, appetite, roles, authority, and reporting mechanisms |
| Legal and contracts | Obligations, clauses, licenses, notices, and liabilities |
| Processes | Business workflows, incident handling, data and vendor management |
| People | Capacity, training, assignments, on-call schedules, and awareness |
| Technology | Architecture, configurations, access rights, logs, encryption, and automation |
| Data | Classification, sources, flows, retention, sharing, and deletion |
| Third parties | Contracts, services, access rights, processing locations, and evidence |
| Evidence | Records to generate, sources, versions, retention, and retrievability |
| Audit and monitoring | Test criteria, test samples, metrics, and reporting |

### 6.3. Assessing priority

Action priority may be based on:

- Effective dates and transition periods.
- Mandatory nature and consequences of non-fulfillment.
- Risk level to data, services, and customers.
- Scope of affected systems, units, and third parties.
- Implementation complexity and duration.
- Dependencies and budget approval needs.
- Current gaps and evidence quality.

Do not prioritize solely by implementation difficulty. A small change with an imminent deadline or severe consequence may need handling before a large change with a long transition period.

### 6.4. Recording assumptions and gaps

If it is unclear which systems process relevant data or whether a vendor performs an in-scope activity, log that as a gap needing verification. Each gap needs an assignee, data source to collect, and due date.

Do not mark "not applicable" merely because information is missing. Missing data is an undetermined status, not proof an obligation does not apply.

## 7. Updating regulatory mapping

After impact analysis, update affected records. Updates must preserve history and enable traceability from the regulatory version to current obligations, controls, and evidence.

### 7.1. Fields to update

| Mapping component | Action to perform |
|---|---|
| Regulatory source | Add new version, status, effective date, and source link |
| Clause | Record modified content and reference old clause |
| Obligation | Create, edit, merge, split, or close obligations per analysis results |
| Applicability | Update legal entities, activities, data, and scope |
| Risk | Create or update risk scenarios and severity ratings |
| Control objective | Update desired outcomes |
| Control activity | Revise procedures, configurations, frequency, or criteria |
| Owner | Assign or update accountable persons |
| Evidence | Define new evidence, sources, and retention durations |
| Status | Record unassessed, in progress, verified, or open gaps |
| History | Store editor, timestamp, reason, and prior version |

### 7.2. Handling superseded or repealed requirements

When a clause is superseded or repealed, do not immediately delete the old record. Retain historical status and determine:

- Expiration date of validity.
- Superseding text or clause.
- Which obligations are retained, modified, or terminated.
- Whether other legal, contractual, or policy sources continue requiring the same measure.
- Historical evidence that must continue being retained per applicable durations.

An obligation may vanish from an old text yet persist in contracts or internal policies. Therefore, repealing one source does not automatically mean the organization can drop all related controls.

### 7.3. Managing mapping statuses

Statuses may include:

- **New:** newly detected change or obligation just logged.
- **Under assessment:** verifying applicability and impact.
- **Action required:** gap identified requiring deployment.
- **In progress:** actions are underway.
- **Implemented, pending validation:** deployed yet operating effectiveness unverified.
- **Verified:** evidence shows requirement is fulfilled within assessment scope.
- **Not applicable:** confirmed out of scope with rationale.
- **Superseded/Retired:** old record replaced or expired, history retained.

Status names can match organizational systems. Define transition conditions so units do not interpret them differently.

## 8. Turning changes into deployment plans

Mapping describes relationships; meeting requirements requires concrete tasks. Each action needs an owner, deliverable, deadline, resources, dependencies, and verification method.

### 8.1. Action planning

| Field | Content |
|---|---|
| Change ID | Identifier for the update cycle |
| Affected requirement | Source ID and clause |
| Gap | Difference between current state and new requirement |
| Action | Specific task to execute |
| Owner | Person accountable for completion |
| Coordinating units | Teams required to participate |
| Deadline | Final completion date and interim checkpoints |
| Dependencies | Budget, vendors, approvals, or technical changes |
| Completion evidence | Documents, configurations, records, or test results |
| Verifier | Role inspecting the outcome |
| Status | Execution status and delay reason if any |

### 8.2. Common action types

- Revise policies, standards, or procedures.
- Update contracts, addenda, and data processing agreements.
- Change configurations, access rights, logs, encryption, or monitoring mechanisms.
- Add features or modify data flows.
- Train users, operators, and managers.
- Update forms, registers, reports, and evidence archives.
- Assess or re-vet vendors.
- Add checks, audits, or monitoring activities.
- Handle exceptions and residual risks per authority.

### 8.3. Managing dependencies and timelines

One action may depend on multiple teams. For instance, updating an incident notification process may need Legal to confirm obligations, Information Security to define events, operations to provide data, and communications to review external notices.

Plans must identify the critical path and decision milestones. If deployment time exceeds the time remaining until the effective date, evaluate interim measures, risks, and escalation mechanisms. Never assume merely having a plan proves the organization is compliant.

### 8.4. Exceptions and interim measures

If completion before the effective date is not possible, pinpoint the exact unmet obligation portion and consult Legal or competent experts on proper options. Interim measures reduce risk yet do not automatically substitute for mandatory obligations.

Records must state:

- Reason for delay or inability to deploy.
- Affected scope and duration.
- Risks and potential consequences.
- Interim measures and their limitations.
- Competent authority notified and deciding on actions.
- Target completion date, checkpoints, and escalation conditions.

## 9. Verifying deployment and effectiveness

A change should be marked complete only when appropriate evidence shows actions are deployed and requirements are met within the defined scope. Updating a document or closing a task in project management software does not prove outcomes.

### 9.1. Three layers of verification

1. **Documentation verification:** policies, procedures, contracts, or guides are updated, approved, and internally effective.
2. **Deployment verification:** changes are applied to live systems, workflows, roles, or services.
3. **Operational verification:** users and units execute per requirements; controls generate expected outcomes and evidence.

For example, a new process mandates approval before sharing data with a vendor. Verify the procedure is issued, forms or tools are updated, staff know how to use them, and actual requests are processed properly.

### 9.2. Verification evidence

Depending on the change, evidence may include:

- Approved internal documents and version history.
- Signed contracts or addenda.
- System configurations and change logs.
- Test results or process walkthrough trials.
- Training records and completion acknowledgments.
- Transaction samples, processing records, or operational reports.
- Review minutes and independent test results.
- Confirmations from obligation owners and control owners.

Link each evidence item to the corresponding requirement and action. Record source, timestamp, scope, and confirmer.

### 9.3. Change closure criteria

A change can be closed when:

- Source and version are verified.
- Applicability and affected obligations are identified.
- Mapping is updated and history retained.
- Necessary actions are complete or have valid treatment decisions.
- Deployment and operational evidence are inspected.
- Remaining gaps are logged, assigned, and appropriately escalated.
- Accountable persons confirm the outcome.

If deployed only partially, keep status partial or in progress—never mark the whole change verified.

## 10. Managing history and audit trails

When auditors or leadership ask why the organization applied a given control at an earlier date, it must be possible to reconstruct the regulatory sources and mapping active at that time. Thus, history management is vital to regulatory mapping.

### 10.1. What to store

- Copy or reference of texts and source versions.
- Detection date, verification date, and verifier.
- Comparison of old and new content.
- Applicability conclusions and rationales.
- Impact analysis and specialist opinions.
- Mapping before and after updates.
- Action plans, assignees, and deadlines.
- Approvals, exceptions, and escalation decisions.
- Deployment, testing, and closure confirmation evidence.
- Change history and modification reasons.

### 10.2. Version control

Use change IDs or requirement IDs to link documents. Old records stay in historical status; new records reference the prior record and start date of application. Never overwrite in ways that erase who changed content, when, and on what basis.

If managing mapping in spreadsheets or systems, control edit permissions, change approvals, and backups. System version history may be used, provided checks confirm history cannot be deleted or altered without authorization.

### 10.3. Information protection

Compliance records may hold details on vulnerabilities, architecture, personal data, contracts, and legal assessments. Classify, restrict access, retain, and share per policy. Collect only necessary details and use organization-approved channels.

## 11. Roles and change governance mechanisms

An effective update process requires accountable persons at every step. A RACI model clarifies who executes, who is accountable, who is consulted, and who is informed.

| Task | Legal | Compliance | InfoSec | Business / system owner | Leadership |
|---|---|---|---|---|---|
| Detect change | R/C | A/R | C | I | I |
| Verify source and interpret | A/R | C | C | I | I |
| Determine applicability | R | A/R | C | C | I |
| Analyze security impact | C | A | R | R/C | I |
| Update mapping | C | A/R | R/C | C | I |
| Deploy actions | C | C | R/C | A/R | I |
| Verify outcomes | C | A/R | R/C | R/C | I |
| Approve resources or exceptions | C | R | C | C | A |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is an example; organizations must tailor it to actual structure and authority. For high-impact legal matters, Legal or competent counsel must confirm interpretations.

## 12. Practice example: changing incident notification requirements

Suppose an organization provides data processing services to customers. A regulatory rule or contract clause is amended, expanding the scope of notifiable events and shortening notification deadlines. This is a hypothetical scenario illustrating methodology; actual deadlines and obligations must be verified from applicable sources.

### 12.1. Detection and verification

Compliance receives notice of the amended text from an official source. The team records source ID, issuing authority, publication date, effective date, and modified clauses. Legal verifies the enacted text, applicability scope, and transitional provisions.

### 12.2. Delta analysis

| Aspect | Before change | After hypothetical change |
|---|---|---|
| Event scope | A defined group of incidents | Adds group of events impacting data |
| Deadline | Per legacy process or commitment | Shorter deadline |
| Contacts | Incident response team | Must add Legal and customer relations contacts |
| Evidence | Incident records and investigation report | Must add confirmation timestamps, notification decision, and transmission evidence |

### 12.3. Impact assessment

The team identifies affected systems and contracts, examines incident triage workflows, log sources, on-call rosters, escalation mechanisms, and notification drafting readiness. Results show the current process starts the clock only after completing technical analysis, which could delay obligation determination.

### 12.4. Updating mapping and actions

Mapping is updated to link the new requirement to:

- Incident detection and triage procedure.
- Event confirmation roles and timestamp checkpoints.
- Legal and contract-owner consultation procedure.
- Notification approval and transmission mechanism.
- Evidence archival and communication history records.

The action plan may include revising procedures, setting up backup contacts, updating notification templates, adjusting incident management tools, and running scenario drills. Each task has an owner, due date, and evidence.

### 12.5. Verification

After deployment, the team checks procedure version, contact rosters, tool configurations, and drill records. They also verify staff know how to escalate and can log timestamps as required. Only with appropriate evidence is status moved to verified within the tested scope.

## 13. Metrics for tracking update effectiveness

Metrics show leadership whether changes are spotted and handled on time. Clearly define calculation methods, data sources, and owners.

| Metric | Meaning | Note |
|---|---|---|
| Time from publication to detection | Change detection speed | Define source and start milestone |
| Time from detection to applicability check | Initial verification speed | Do not incentivize rushed conclusions to cut time |
| % of changes assessed before effective date | On-time readiness | Separate transitional cases from immediate applicability |
| On-time action completion rate | Deployment capability | Inspect both quality and evidence |
| Number of open critical gaps | Remaining compliance risk exposure | Check severity and duration open |
| % of mappings with clear source and version | Traceability quality | Do not measure record counts alone |
| % of changes verified post-deployment | Substantive completion | Define verification criteria |
| Number of stale mappings detected | Mapping maintenance quality | Analyze root cause and scope |

Never optimize a single metric in isolation. For instance, ultra-short assessment time paired with wrong applicability conclusions creates far greater risk than taking slightly longer with solid rationale. Pair metrics with quality reviews and issue severity.

## 14. Common errors when updating regulatory mapping

| Error | Consequence | Mitigation |
|---|---|---|
| Tracking only secondary news | May use inaccurate or non-effective details | Verify official sources and versions |
| Confusing issue date with effective date | Deploying too early or too late | Record distinct date milestones and transitions |
| Reading only amendments without related texts | Missing definitions, exceptions, or cross-references | Read document structure and related sources |
| Skipping applicability check | Over-updating or missing units | Check legal entities, activities, data, and locations |
| Updating only document names | Obligations and controls remain outdated | Update down to clause and obligation level |
| Mechanical one-to-one mapping | Overlooking shared controls or multiple obligations | Manage many-to-many links and inspect content |
| Overwriting old versions | Loss of history and inability to reconstruct decisions | Use versioning and historical statuses |
| Marking complete after editing documents | Fails to prove deployment and operation | Verify documentation, deployment, and effectiveness |
| No owner | Actions delayed or forgotten | Assign accountability and backup contacts |
| Ignoring dependencies | Delays due to vendors or approvals | Identify critical path and contingency plans |
| Treating internal exceptions as legal waivers | Continues failing mandatory obligations | Consult Legal and resolve via valid mechanisms |
| Skipping post-deployment checks | New controls may fail to operate | Establish verification criteria and inspect evidence |

## 15. Practical process for updating when regulations change

The following process can be used for each change:

1. **Detect:** log signal from monitoring sources.
2. **Verify:** check source, authority, status, version, and effective date.
3. **Classify:** identify new issuance, amendment, replacement, repeal, guidance, or contract change.
4. **Compare:** build delta table by clause and obligation.
5. **Determine applicability:** check legal entities, activities, data, locations, and conditions.
6. **Assess impact:** analyze governance, legal, process, people, technology, data, and third parties.
7. **Update mapping:** adjust sources, obligations, risks, controls, owners, and evidence.
8. **Plan:** assign actions, resources, dependencies, and deadlines.
9. **Deploy:** update documents, systems, contracts, training, and operational activities.
10. **Verify:** inspect documents, deployment, operation, and evidence.
11. **Close and retain history:** confirm outcomes, update status, and preserve trail.
12. **Monitor:** track subsequent changes and review mapping periodically.

## 16. Self-check

### Question 1

An authority publishes a draft amendment that could affect customer data. Should the organization immediately update obligation status to "in force"?

**Hint:** No. Distinguish drafts from enacted and effective texts. Log it for tracking, conduct preliminary impact assessment, and prepare options, while keeping the accurate source status.

### Question 2

A statutory clause is repealed, yet customer contracts still mandate the same safeguard. Can the organization drop that control?

**Hint:** One cannot conclude solely from the repeal of the statutory clause. Check contractual obligations, internal policies, and other still-applicable sources. Mapping must retain links to active sources.

### Question 3

Why is revising a policy for a new regulation insufficient to mark the change status as "verified"?

**Hint:** A new policy proves only that documentation was updated. Verify approval, deployment into systems and processes, communication to executors, and inspect operating evidence.

### Question 4

A change takes effect in three months, yet requires a vendor four months to modify a system. How should the governance team handle this?

**Hint:** Assess the gap, deadline, and obligation, consult Legal on valid options, evaluate interim measures, and escalate resource decisions. Never assume a late completion plan substitutes for meeting obligations on time.

### Practice exercise

Choose a hypothetical change to requirements on data protection, incident notification, vendor management, or record retention. Create a regulatory mapping record:

| Content | Requirement |
|---|---|
| Change source | Record source type, authority/partner, version, and status |
| Timeline | Record issue date, effective date, and transition |
| Delta | Compare at least two items before and after |
| Applicability | Identify legal entities, services, data, and conditions |
| Obligation | Translate clauses into concrete actions |
| Impact | Examine process, technology, people, vendors, and evidence |
| Mapping | Link obligations with risks, controls, owners, and evidence |
| Actions | Assign assignee, deadline, dependencies, and completion criteria |
| Verification | State evidence to inspect before closing the change |
| History | Record old version, new version, editor, and rationale |

Once finished, ask another person to trace from the new clause to controls and evidence. If they cannot identify who is accountable, what changes are required, or why applicability was concluded, supplement the record.

## Key takeaways

Updating regulatory mapping is an ongoing process consisting of detection, verification, comparison, applicability determination, impact analysis, updating obligations and controls, action deployment, verification, and history retention. Organizations must distinguish issue dates from effective dates, mandatory texts from reference materials, and legal changes from contractual or internal context changes. Mapping must link sources, clauses, obligations, risks, controls, owners, and evidence. Close a change only when deployment outcomes are verified within the defined scope and any remaining gaps are transparently managed.
