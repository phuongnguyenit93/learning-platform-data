# Document Conflict Management

Within the **Standards and Guidelines** chapter, document conflict management is the practice of identifying, assessing, and resolving inconsistent requirements across policies, standards, procedures, guidelines, forms, and other governance documents. The goal is to ensure performers receive clear, authoritative, active instructions while preventing arbitrary selection of convenient requirements that could elevate risk or breach organizational obligations.

In the **SECURITY_GOVERNANCE_RISK** module, governance documentation defines how the organization identifies assets, assesses risks, selects treatments, and tracks residual risk. When two documents issue differing requirements, the organization needs clarity on who holds decision authority, which criteria govern, what interim safeguards apply, and what evidence must be saved for governance and audits.

## 1. What is a document conflict?

A *document conflict* occurs when two or more documents contain requirements, scopes, definitions, responsibilities, or instructions that cannot be simultaneously satisfied in the same situation.

Conflicts take several forms:

- **Contradictory requirements:** one policy mandates retaining records for a set duration while another procedure directs deleting them earlier.
- **Inconsistent thresholds:** a standard sets vulnerability remediation deadlines different from the vulnerability management procedure.
- **Overlapping scopes:** two documents cover the same system or dataset while imposing divergent requirements.
- **Unclear roles:** one document assigns approval rights to the system owner while another assigns them to the data owner.
- **Divergent definitions:** terms like "critical system," "major incident," or "sensitive data" are defined inconsistently.
- **Out-of-sync versions:** a revised document takes effect while linked forms, guidelines, or procedures still reference old rules.
- **Infeasible instructions:** one document mandates a control current systems or workflows cannot execute while another permits an alternative.
- **Missing rules:** documentation leaves a gap for a scenario, prompting teams to invent inconsistent local practices.

Not every difference constitutes a conflict. A policy may set broad principles while a standard or procedure specifies execution details. They conflict only when detailed rules cannot be satisfied concurrently or distort the intent of a higher-level document.

## 2. Why manage document conflicts?

Documentation forms part of the governance system. When instructions clash, staff may pick whichever rule is easiest, stall work, or bypass controls—undermining risk management and accountability.

Conflict management enables organizations to:

1. Ensure requirements are executed under proper authority and scope.
2. Prevent teams from informally granting themselves unapproved exceptions.
3. Reduce risks of violating laws, contracts, or customer commitments.
4. Keep definitions, thresholds, and responsibilities uniform across teams.
5. Maintain alignment across policies, standards, procedures, and operating evidence.
6. Surface obsolete, duplicated, or unowned documents.
7. Maintain an audit trail of how inconsistencies were identified, decided, and resolved.

In information security, a minor form discrepancy can create major exposure if it skips an approval gate. For instance, if access provisioning procedures conflict with identity standards, the organization might grant excessive privileges or miss timely revocations.

## 3. Distinguishing document types and their relationships

Conflict management begins with understanding the purpose and authority of each document type.

| Document type | Role | Typical content |
|---|---|---|
| Policy | State commitments, principles, goals, and high-level governance mandates | Scope, accountability, mandatory rules, authority, and exceptions |
| Standard | Set specific, verifiable requirements implementing policy | Minimum configurations, thresholds, deadlines, technical or operational rules |
| Procedure | Describe sequence and responsibilities for executing an activity | Steps, inputs, outputs, approvals, checkpoints, and exception handling |
| Guideline | Provide recommendations or reference practices | Good practices, technical options, and examples |
| Work instruction | Detail step-by-step operations for a task or tool | Execution steps, UI screens, parameters, and expected outputs |
| Form / Template | Collect inputs or record results uniformly | Data fields, certifiers, dates, and status |
| Record | Retain evidence of executed activities or decisions | Requests, approvals, outputs, logs, and change histories |

Typically, policies define "what must be achieved," standards define "minimum requirements," procedures state "who does what in what order," and guidelines explain "how to implement effectively." Forms gather evidence while records document actual results.

However, never assume every organization follows an identical document hierarchy. An executive-approved standard may be strictly binding; a guideline incorporated by reference into a policy may become mandatory. Organizations must explicitly document tiers, owners, approvers, and authority within their document management system.

## 4. Determining precedence when documents conflict

When a conflict surfaces, do not automatically pick the newer, longer, or higher-sounding document. Evaluate authority, scope, and applicable obligations.

Principles to weigh:

### 4.1. Legal and mandatory regulatory obligations

Statutory laws, competent authority regulations, and binding obligations take precedence over internal guidance. Organizations cannot use internal policies to waive legal duties. When applicability is unclear, escalate to legal or specialist counsel.

### 4.2. Contractual obligations and stakeholder commitments

Contracts with customers, vendors, or partners may impose specific mandates on security, breach notification, data retention, or audit rights. Verify scope, targets, and timeframes for each commitment. Where contracts differ, follow specific contractual terms and approval rules rather than applying a blanket internal rule across all partners.

### 4.3. Approval authority and internal governance

Within internal documentation, examine who approved each document, under what delegation, and whether it covers the scenario in question. A document issued without proper authority cannot supersede one approved through official governance.

### 4.4. Scope and specificity

Specialized documents may add granular rules to general documents when properly approved without contradicting higher obligations. For example, a standard governing sensitive data systems may mandate stricter controls than a baseline standard.

Verify whether the specialized document truly covers the system, data, unit, and scenario under review. Do not expand a narrow exception or specialized rule organization-wide if scope forbids it.

### 4.5. Effective status and versioning

Inspect approval status, effective dates, expiration dates, revision histories, and superseding notices. Newer versions govern only once approved and effective per policy. Drafts or unapproved documents never automatically replace active requirements.

### 4.6. Control objectives and protection levels

Where multiple interpretations exist, evaluate impacts on security objectives, risk levels, and compliance proof. Never pick an interpretation that weakens key controls merely for convenience or cost savings without formal approval.

Apply the following sequence as an analytical checklist rather than a rigid universal legal hierarchy:

1. Identify relevant statutory and mandatory regulatory obligations.
2. Identify specific contractual obligations or commitments.
3. Review corporate charters, policies, and internal delegation rules.
4. Identify active specialized standards, procedures, or guidelines.
5. Check scope, version, and approval authority for each document.
6. Assess risk and escalate to proper authority when ambiguity remains.

If two binding obligations cannot be satisfied simultaneously, seek legal counsel and formal governance decisions. Never arbitrarily discard one binding mandate to follow another.

## 5. Document conflict management process

A consistent workflow resolves conflicts quickly while retaining evidence.

### Step 1: Log the conflict

The discoverer creates a record or ticket citing the two or more documents involved, versions, clauses, and triggering scenario. Citations must be concrete enough for reviewers to locate exact text.

### Step 2: Verify documents and active status

Check official repositories, approval statuses, owners, effective dates, scopes, and superseding notices. If one document is a draft or expired, log that fact and check whether it still misleads live operations.

### Step 3: Describe the exact contradiction

Articulate Requirement A and Requirement B clearly, explaining why both cannot be satisfied concurrently. Distinguish genuine conflicts from mere differences in detail, phrasing, or target audience.

### Step 4: Assess impact and risk

Identify affected assets, data, systems, processes, and stakeholders. Evaluate consequences under each interpretation across security, operational, legal, contractual, and audit dimensions.

### Step 5: Identify owners and decision authority

Document owners coordinate with process owners, risk owners, control owners, legal, and affected units. Clarify who holds authority for interim measures and who approves permanent revisions.

### Step 6: Propose resolution options

Options may include:

- Confirming one document is out of scope or obsolete.
- Clarifying interpretation without altering text.
- Amending a document to align with authoritative rules.
- Consolidating duplicate documents or sharpening scope boundaries.
- Issuing time-bound transition guidance.
- Requesting formal exception approval or compensating controls.
- Escalating to senior governance if conflicts impact binding obligations or risk appetite.

### Step 7: Approve and communicate

Document the decision, rationale, approver, scope, timeframe, and conditions. Notify impacted units, update the official repository, and provide handling instructions for superseded versions.

### Step 8: Update, verify, and close the record

Owners revise documents via change control and inspect dependent documents, forms, and systems. Verify post-update that contradictions are eliminated and staff use the active version. Close the ticket only with completion evidence.

## 6. Interim handling while awaiting a decision

Not every conflict resolves instantly. In the interim, contain risk and prevent teams from improvising divergent approaches.

Interim measures may include:

- Pausing high-risk steps or activities where safely feasible.
- Applying approved supplemental safeguards.
- Restricting scope, users, or access privileges.
- Requiring additional approval before sensitive transactions or changes.
- Logging every case handled under the interim ruling.
- Clearly flagging which documents or clauses are under review.
- Assigning an owner, expiration date, and re-evaluation checkpoint.

Interim measures must match risk severity and never unilaterally breach mandatory obligations. If legal violations or major impacts loom, escalate immediately per governance rules. Temporary exceptions require expiration dates; renewals demand fresh assessment and approval.

## 7. Roles and responsibilities in conflict management

| Role | Responsibilities |
|---|---|
| Document owner | Maintain content, verify scope, assess impacts, and propose revisions |
| Process owner | Assess impact on workflows, handoffs, and daily operations |
| Risk owner | Evaluate emerging risk and select treatment within delegated limits |
| Control owner | Assess impact on control design, execution, and evidence |
| Information security function | Advise on security requirements and impact severity |
| Legal and compliance | Assess statutory, regulatory, and contractual obligations |
| Document management / GRC team | Maintain repository, metadata, versioning, approval workflows, and history |
| Executive leadership or committee | Decide issues exceeding document owner authority |
| Internal audit | Independently evaluate document governance and conflict resolution effectiveness |

Document owners typically initiate and coordinate revisions, yet do not automatically possess authority to rewrite core requirements or accept resulting risks. Approvals follow the established delegation and approval matrix.

## 8. Conflict records and decisions to retain

A conflict record should capture the following fields:

| Field | Required content |
|---|---|
| Record ID | Unique identifier |
| Discovery date | Timestamp when conflict was logged |
| Reporter | Individual or unit flagging the issue |
| Involved documents | Title, ID, version, and owner of each document |
| Conflicting clauses | Specific sections, paragraphs, or requirements |
| Contradiction description | Both requirements and why they cannot coexist |
| Impacted scope | Units, processes, systems, data, or vendors |
| Risk assessment | Impact and likelihood scored per organizational method |
| Interim measures | Safeguards, approver, and expiration |
| Resolution plan | Chosen fix and supporting rationale |
| Decision | Approver, basis, and conditions |
| Update actions | Documents, forms, systems, and guides needing edits |
| Closure verification | Inspection evidence and verifier |
| Status | New, assessing, pending approval, updating, closed |

Records must allow reconstruction of who found the issue, who assessed it, who decided, and why that resolution was chosen. Retain pre- and post-change versions per retention policy.

## 9. Example: conflict between data retention policy and backup procedure

An organization's customer data retention policy states records must be deleted or anonymized once retention purposes and periods expire. Meanwhile, its backup procedure mandates retaining system backups for a longer window to support disaster recovery. Operations is unsure whether expired records must be scrubbed from every backup immediately upon source deletion.

This conflict warrants careful analysis because the two documents govern different storage layers and goals. Never assume backups automatically override retention policies or demand instant scrubbing of all archives before assessing obligations, technical feasibility, and recovery risks.

Resolution steps may include:

1. **Verify scope:** data owners and legal confirm data types, processing purposes, retention limits, and applicable erasure obligations.
2. **Inspect documents:** policy and procedure owners verify versions, effective dates, scopes, and approval authorities.
3. **Technical evaluation:** backup engineers detail how data is replicated, retention windows, selective deletion feasibility, encryption, and access controls.
4. **Risk assessment:** risk owners weigh risks of lingering data, risks of losing recovery capability, and regulatory duties.
5. **Propose resolution:** options include aligning backup cycles, tightening access restrictions, encrypting backups, preventing expired data from re-entering production unpurged upon restore, or purging when backup media expires—provided the choice satisfies specific obligations.
6. **Approve:** proper authority signs off on policy/procedure revisions, transition periods, and any residual risk.
7. **Implement and verify:** update backup schedules, restore runbooks, operating guides, and test evidence; confirm staff follow the new version.

The decision record must cite legal and business rationale, technical constraints, compensating measures, timelines, owners, and post-restore data handling checks. This illustrates clarifying document goals and scopes before deciding precedence.

## 10. Controlling versions and dependent documents

Resolving one conflict frequently ripples across multiple documents. When editing a policy or standard, trace all dependent documents and users.

A document control system should maintain:

- Unique document ID and title.
- Owner, author, and approval authority.
- Version, effective date, and status.
- Scope and target audience.
- Superseding or linked documents.
- Change history and revision rationale.
- Next review date.
- Official storage location and access permissions.
- Communication, training, and read-acknowledgment status where required.

When updating documents, run an *impact analysis* checking:

1. Which documents reference or depend on the revised text?
2. Which forms, systems, or workflows need updates?
3. Which contracts, customer rules, or obligations are affected?
4. Which users need briefing or retraining?
5. Are transition periods or interim controls required?
6. What evidence confirms the update took effect?

Mark obsolete documents inactive or archive them under control. If kept for historical reference, watermark clearly to prevent confusion with active versions. Never leave competing "latest" copies scattered across repositories.

## 11. Measuring conflict management effectiveness

Metrics reveal whether conflicts are caught and resolved promptly:

| Metric | Sample calculation | Meaning |
|---|---|---|
| Open conflicts | Total unresolved conflict records at reporting date | Tracks backlog volume |
| Average resolution time | Time from logging to decision or closure | Measures handling speed |
| Overdue conflict rate | Overdue tickets / total open tickets | Highlights stalled issues |
| Document ownership rate | Active docs with assigned owners / total active docs | Measures clarity of accountability |
| On-time review rate | Docs reviewed on schedule / docs due for review | Measures document maintenance discipline |
| Recurring conflict rate | Conflicts repeating same root cause / total period conflicts | Gauges fix quality |
| Dependent doc sync rate | Updated linked docs / total linked docs requiring edits | Measures post-change alignment |

Each metric needs a definition, data source, cadence, owner, and action threshold. A rising conflict count does not automatically mean governance is deteriorating; sometimes it signals sharper detection. Interpret counts alongside severity, resolution speed, and recurrence rates.

## 12. Common pitfalls

- **Defaulting to the newest document:** ignoring approval authority and effective dates.
- **Assuming policies are always clear enough:** failing to check whether rules fit specific systems, data, or units.
- **Equating standards with guidelines:** misapplying mandatory versus advisory status.
- **Resolving verbally:** leaving no record of rationale, decision-makers, or scope.
- **Editing one doc and forgetting dependents:** leaving contradictions alive inside forms, playbooks, or guides.
- **Granting open-ended exceptions:** letting interim workarounds harden into permanent practice unreviewed.
- **Ignoring legal and contractual duties:** choosing internally convenient options that breach external commitments.
- **Skipping control impact analysis:** wording tweaks inadvertently bypass control checkpoints.
- **Failing to communicate updates:** staff keep following obsolete versions despite revisions.
- **Closing tickets upon approval:** failing to collect proof of deployment and verification.

## 13. Self-check on document conflict management

When spotting two documents with conflicting rules, verify:

1. Are both documents official, approved, and active?
2. Are owners, approvers, scopes, and target entities clear?
3. Is the discrepancy a genuine conflict or simply different levels of detail?
4. Which legal, contractual, and mandatory obligations apply?
5. Have risks of each interpretation been evaluated?
6. Who holds authority to decide interim and permanent rules?
7. Do interim safeguards have owners, expiration dates, and exit triggers?
8. Have dependent documents, forms, systems, and guides been reviewed?
9. Are decisions, rationale, approvers, and implementation evidence saved?
10. Have users been notified and confirmed using the active version?

Document conflict management preserves coherence across policies, standards, and procedures as organizations evolve. When every document carries clear ownership, authority, scope, and versioning, organizations resolve contradictions using obligations and risk—sustaining controlled operations and reliable evidence for governance decisions and audits.
