# Drafting a Policy

A policy is a governance document that sets out an organization's direction, commitments, principles, and mandatory requirements for a specific domain. In information security, a policy defines what the organization needs to protect, who is accountable, which principles must be followed, and how to handle cases where requirements are not met. Policies establish the foundation for building standards, procedures, guidelines, and monitoring activities.

In the **SECURITY_GOVERNANCE_RISK** module, policy drafting connects governance objectives with risk appetite, compliance obligations, accountability, and evidence. A useful policy must fit the organizational context, be approved by the appropriate authority, be easy to understand, be implementable, and be reviewed when risks or operations change.

## 1. What is a policy and what is it used for?

A policy is an organization's formal statement on how to manage a domain and the requirements that in-scope entities must follow. An information security policy typically establishes principles for protecting information, systems, and services; defines the responsibilities of leadership, employees, contractors, and third parties; and specifies mechanisms for monitoring, exception handling, and review.

A good policy helps:

- Translate business objectives and governance direction into actionable requirements.
- Demonstrate leadership commitment to information security and risk management.
- Define scope, responsibilities, and decision-making authority.
- Establish consistent principles across business units and systems.
- Create a basis for developing standards, procedures, and guidelines.
- Serve as a baseline for assessing compliance, handling exceptions, and reporting risk.
- Provide evidence of governance direction and accountability during audits.

A policy does not need to describe every technical operation. For example, a policy may require that access rights be granted based on business need, approved, and periodically reviewed. A standard will specify concrete technical requirements; a procedure describes the workflow for requesting, approving, provisioning, and revoking access; a work instruction provides step-by-step guidance within the identity management tool.

## 2. Distinguishing a policy from other document types

Document types in a governance system are interrelated but serve different purposes. Naming conventions may vary across organizations; what matters is consistent definition and application.

| Document Type | Key Question | Content |
|---|---|---|
| Policy | What does the organization require and commit to? | Direction, principles, scope, responsibilities, and high-level requirements |
| Standard | What are the minimum requirements or mandatory criteria? | Specifications, configurations, thresholds, and testable criteria |
| Procedure | In what sequence and under what responsibilities is work performed? | Steps, roles, decision points, exceptions, and records |
| Work instruction | How is a specific task operated? | Preconditions, actions, expected results, and error handling |
| Guideline | How should it ideally be carried out? | Good practices, recommendations, and usage examples |
| Record | What actually happened? | Evidence of approval, execution, monitoring, and outcomes |

Policies typically have a broader scope and greater stability than implementation documents. Putting technical commands, UI paths, or step-by-step operational instructions into a policy means every tool change could force the organization to revise the policy and seek re-approval. Keep policies at the level of principles and requirements, and reference separately managed implementation documents.

~~~mermaid
flowchart TD
    G[Organizational objectives and context]
    R[Risk appetite and obligations]
    P[Policy<br/>Direction and requirements]
    S[Standard<br/>Mandatory criteria]
    PR[Procedure<br/>Sequence and responsibilities]
    W[Work instruction<br/>Detailed operations]
    E[Records and evidence]
    G --> P
    R --> P
    P --> S
    P --> PR
    S --> PR
    PR --> W
    PR --> E
    W --> E
~~~

## 3. Identifying the need and rationale for issuance

Do not start by opening a document template and writing generic clauses. First, identify the governance problem that the policy will address.

The need to create or revise a policy may stem from:

- Strategy, objectives, or changes to the operating model.
- New risks or changes in the severity of existing risks.
- Incidents, violations, audit findings, or control weaknesses.
- Legal requirements, industry regulations, contracts, or customer commitments.
- Changes in technology, data, systems, suppliers, or ways of working.
- Gaps in accountability, authority, or monitoring mechanisms.
- Existing policies that are outdated, conflicting, or unimplementable.

A policy proposal should state the problem, the consequences if left unaddressed, affected parties, desired objectives, and why an organization-level policy is needed. If the issue only concerns how one team operates, a procedure or work instruction may be a more suitable document.

## 4. Defining scope and applicability

The scope must be clear enough for readers to know who and what is governed. A policy may apply across the entire organization or to a specific domain, business unit, information type, system, or service.

Considerations include:

- Business units, branches, locations, and processes in scope.
- Relevant employees, managers, contractors, consultants, suppliers, and third parties.
- Governed data, assets, applications, infrastructure, and services.
- On-premises operations, remote work, personal device usage, or cloud services where applicable.
- Exclusions, limitations, and rationale.
- Relationships with other policies and contractual obligations.

For example, an information classification and handling policy might apply to all employees, contractors, and parties processing data on behalf of the organization, covering information in electronic, paper, and verbal form. Simply stating "applies to all systems" leaves readers uncertain whether the policy covers paper records, backups, or outsourced services.

The scope should be stated precisely without including entities over which the organization has no direct governance authority. For third parties, internal policy can require contract-owning units to incorporate corresponding obligations into contracts and monitor execution.

## 5. Gathering inputs before writing

A policy must reflect the organization's context and authoritative basis. The author should gather information from authoritative sources while documenting assumptions and items requiring verification.

Common inputs include:

- Business strategy, objectives, and operating model.
- Risk appetite, tolerance thresholds, and risk assessment criteria.
- Asset inventory, data classification, and critical systems.
- Risk registers, incidents, audit findings, and remediation plans.
- Governance structure, roles, authorities, and responsibility matrices.
- Existing policies, standards, and procedures.
- Legal requirements, industry regulations, contracts, and service commitments.
- Dependencies on suppliers, cloud platforms, and subcontractors.
- Capabilities, resources, and capacity to implement controls.

The validity and scope of each input must be verified. A contractual requirement may apply only to a specific customer or service; it should not be turned into an organization-wide requirement without an appropriate governance decision. Similarly, a legal regulation should not be cited without confirming that it applies to the organization and activities under consideration.

## 6. Linking policy to risk and risk appetite

A policy must help the organization manage risks that could affect its objectives. Therefore, the author needs to understand which risks the policy aims to control and which requirements reduce likelihood or impact.

This linkage can be built in sequence:

1. Identify the objectives to protect.
2. Identify assets, data, processes, and stakeholders.
3. Identify significant risk scenarios.
4. Define the governance principles and requirements needed.
5. Specify accountable roles and decision-making authorities.
6. Define how implementation, monitoring, and exception handling work.

For example, if the organization faces the risk of employees or suppliers accessing sensitive data beyond business need, an access management policy may require:

- Access rights must be based on job duties and the principle of least privilege.
- Access provisioning must have an appropriate request and approval.
- Privileged access must be more tightly controlled and traceable.
- Access rights must be reviewed upon role changes and revoked when no longer needed.
- Exceptions must have justification, an expiration date, and approval from an authorized party.

Risk appetite helps determine strictness and reporting thresholds. Risks that could cause legal violations, severe impact to individuals, or disruption of critical services may require mandatory requirements and clear escalation mechanisms. A policy should not independently set risk acceptance levels if that authority belongs to executive leadership or a governance body.

## 7. Identifying the owner and drafting participants

A policy is a governance document and must have an owner and an approval authority. The author does not automatically hold authority to issue it.

Common roles:

| Role | Responsibility |
|---|---|
| Sponsor or executive sponsor | Confirms the need, supports resources, and brings matters to decision-makers |
| Policy owner | Accountable for content, suitability, implementation, and review |
| Author / Drafter | Gathers inputs, builds the draft, and manages feedback |
| Information security / Risk management | Evaluates risks, protection requirements, and consistency with the governance framework |
| Legal / Compliance / Privacy | Reviews obligations, applicability scope, and related clauses |
| Business and technology units | Confirms feasibility, operational impact, and resources |
| HR / Internal communications | Supports dissemination, training, and acknowledgment tracking |
| Approval authority | Approves the policy according to delegated authority |

A policy owner needs sufficient authority to coordinate across relevant units. If the policy applies organization-wide, the owner must be able to require units to implement and report. If the policy applies only to a single system or domain, the owner may be the leader responsible for that domain under delegated authority.

## 8. Recommended structure of a policy

The structure should be consistent across the organization so readers can easily locate information. A reference template includes:

| Section | Content |
|---|---|
| Title and control metadata | ID, title, version, owner, approver, effective date |
| 1. Purpose | Problem to solve and desired outcome |
| 2. Scope | Applicable entities, data, systems, activities, and conditions |
| 3. Authority and related documents | Obligations, governance frameworks, standards, and related policies |
| 4. Terms and definitions | Definitions of concepts requiring consistent understanding |
| 5. Principles | Governance principles and foundational requirements |
| 6. Policy statements and requirements | Mandatory requirements to follow |
| 7. Roles and responsibilities | Owner, implementers, monitors, and approvers |
| 8. Exceptions | Conditions, authority, time limits, and compensating controls |
| 9. Monitoring and non-compliance handling | How compliance is tracked, reported, and enforced |
| 10. Review and update | Cycle, trigger events, and update responsibilities |
| Appendices (if needed) | Responsibility matrix, glossary, or reference materials |

Not every policy requires every section. Tailor it to the topic and risk level. If a section does not apply, it may be omitted or marked with a rationale according to the organization's document template.

## 9. Writing purpose, principles, and policy requirements

**Purpose** should state what problem the policy exists to solve, which objectives it protects, and which governance decisions it supports. Avoid vague statements such as "to ensure the best possible information security" without specifying the subject or outcome.

**Principles** express enduring direction, such as:

- Information is protected according to its sensitivity and value to the organization.
- Access rights are restricted based on job duties and legitimate business need.
- Risks are managed according to their impact on objectives and risk appetite.
- Responsibilities are clearly assigned and accountable.
- Controls must be monitored and improved based on evidence.

**Policy requirements** must be stated clearly enough for implementing units and assessors to determine compliance. A requirement typically contains these elements:

- Responsible party.
- Mandatory action or condition.
- Scope of application.
- Timing or triggering event.
- Exceptions or approval authority, if any.
- Method of verification or monitoring.

Examples:

| Weak Statement | Clearer Requirement |
|---|---|
| Accounts need to be well protected | Accounts accessing organizational systems must be uniquely identified and protected by an approved authentication mechanism |
| Access rights should be checked regularly | System owners must ensure access rights are reviewed at the frequency defined in the access management standard and retain the results |
| Important data must be secure | Data classified under the information classification policy must be protected with controls commensurate with its classification level |
| Suppliers need to comply | The unit managing supplier relationships must define and include appropriate information security requirements in contracts before services process data or connect to systems |

Terms such as "must", "must not", "shall", and "should" should be defined in the document control rules. Typically, "must" / "shall" indicates a mandatory requirement, "must not" indicates a prohibited action, and "should" indicates a recommendation. Avoid mixing them inconsistently, which leaves readers unsure which requirements are mandatory.

## 10. Keeping requirements implementable and measurable

A policy full of sound statements that fails to specify who acts, when, and with what evidence will be difficult to apply. Before retaining a clause, verify:

- Is there a clear responsible role or unit?
- Does that party have the authority and resources to execute?
- Can the requirement be translated into a standard or procedure?
- Is there a way to verify compliance?
- Does the requirement align with existing systems and capabilities?
- Does it conflict with other policies, contracts, or obligations?
- If it cannot be met immediately, is there an approved transition roadmap and exception mechanism?

Avoid putting absolute commitments into a policy that the organization cannot prove, such as "incidents will never occur" or "all risks are eliminated." Risk management aims to identify, mitigate, monitor, and obtain authorized acceptance for residual risk.

Also avoid setting arbitrary deadlines or thresholds. When vulnerability remediation timelines, access review cycles, or incident notification deadlines are needed, base them on risk severity, applicable obligations, and actual capacity; these details can be specified in standards or procedures for easier adjustment.

## 11. Consultation and impact assessment of the draft

A policy can affect multiple units. Consultation helps uncover unfeasible requirements, conflicting responsibilities, and overlooked impacts.

Parties to consult depending on scope:

- Unit leaders and process owners.
- Information security, risk management, and compliance.
- Legal and privacy teams.
- Information technology, architecture, operations, and system development.
- Human resources, procurement, and vendor management.
- Users or directly impacted groups.

When distributing a draft, clearly state the objective, scope, key changes, feedback deadline, and submission method. The author should maintain a comment resolution log recording the comment, contributor, accept/reject decision, and rationale.

An impact assessment should consider:

- Changes to responsibilities and authorities.
- Required resources, budget, and tools.
- Impact on current processes, contracts, and systems.
- Supplier capability to comply.
- Transition period and training needs.
- Risks arising during implementation or while requirements cannot yet be met.
- Policies, standards, and procedures requiring synchronized updates.

If a requirement cannot be applied immediately across all units, the draft needs a transition roadmap approved by the appropriate authority, complete with deadlines and interim compensating controls.

## 12. Reviewing content consistency and quality

Before submitting for approval, the author must review the entire draft to identify contradictions or unsupported statements.

Review questions:

- Does the purpose match the identified problem?
- Is the scope clear and consistent throughout the text?
- Is terminology used consistently?
- Do requirements conflict with other policies or standards?
- Do roles and authorities align with the organizational structure?
- Are requirements implementable and verifiable?
- Are exceptions bounded and assigned an approver?
- Are referenced documents accurate and currently valid?
- Are there commitments or claims beyond execution capability?
- Can impacted parties understand what they need to do?

A walkthrough session with unit representatives can be held. Present concrete scenarios and ask them to explain how the policy applies. If two units interpret the same clause differently, clarify the wording or add criteria.

## 13. Approving the policy according to authority

A policy becomes an official requirement only after approval through the organization's governance mechanism. The approval level depends on scope and impact.

Examples:

- An organization-wide policy may require approval from executive leadership or the board of directors.
- A domain-specific policy may be approved by a functional leader within delegated authority.
- Appendices or technical updates may be approved via document control mechanisms if they do not alter principles or approved risk levels.

An approval submission package should include:

- Rationale and objectives for issuance.
- Scope and applicability.
- Summary of key requirements and changes from the current version.
- Risk, legal, and business justification.
- Consultation results and unresolved comments.
- Resource impact, cost, and implementation roadmap.
- Residual risks or exceptions requiring decision.
- Policy owner, effective date, and review plan.

Approval evidence must record the approver, authority, date, and approved version. An ambiguous email or an unversioned draft should not be used as official issuance evidence.

## 14. Publication, communication, and implementation

An approved policy that target audiences do not know about achieves no governance effect. A publication plan should specify:

- Where the official copy is stored and how users access it.
- Who must receive notifications or training.
- Communication channels and responsible persons.
- Effective date and transition period.
- Accompanying procedures, standards, or forms to be issued.
- How user acknowledgment or training completion is tracked.
- How questions and implementation difficulties are received.

Communication effort should be proportional to impact. A policy affecting all employees may require broad announcements and awareness training; a specialized technical policy may require role-based training for administrators, developers, and system owners.

For suppliers and third parties, the organization must identify which requirements must be communicated and incorporated into contracts. Do not assume that posting a policy on an internal portal automatically binds external parties.

## 15. Managing policy exceptions

There are cases where a unit cannot yet fully meet a requirement due to technical limitations, supplier dependencies, or operational needs. Exceptions must be managed under strict control.

An exception request should record:

- Affected clause and system or activity.
- Reason for non-compliance and duration needed.
- Arising risk and residual risk level.
- Compensating controls.
- Responsible person and involved units.
- Reviewing and approving authority.
- Start date, expiration date, and review conditions.
- Plan to bring the activity back into compliance.

Exceptions must not auto-renew. Near expiration, the owner must reassess the risk and submit a new approval if still needed. If the risk exceeds appetite or falls into a domain where exceptions are not permitted under mandatory obligations, the activity must be halted or escalated to the appropriate authority to consider alternatives.

All exceptions must be centrally logged so the organization knows which requirements are unmet, who is accountable, and when remediation is due.

## 16. Monitoring compliance and handling violations

A policy must define monitoring mechanisms to verify whether requirements are being followed. Monitoring responsibilities can be assigned to unit managers, control owners, information security, compliance, and internal audit according to each party's role.

Distinguish between:

- **Operational monitoring:** units perform regular checks within daily operations.
- **Specialized oversight:** second-line functions aggregate, analyze, and challenge results.
- **Independent assurance:** internal audit or independent assessors review control design and effectiveness within their assigned scope.

Metrics may include training completion rates, on-time access review rates, active exceptions, overdue findings, and policy-related incidents. Each metric needs a definition, data source, owner, frequency, and reporting threshold.

When non-compliance is detected, assess severity, root cause, impact, and corrective actions. Responses may include remediation, training, access revocation, control changes, or disciplinary action under internal rules and applicable law. The policy should reference the appropriate enforcement mechanism rather than inventing disciplinary measures beyond its authority.

## 17. Reviewing and updating the policy across its lifecycle

A policy must be reviewed periodically and upon significant changes. The policy owner is responsible for initiating reviews, gathering feedback, and submitting revisions for approval.

Events that may trigger a review:

- Changes in strategy, structure, or operating model.
- Emergence of new risks or occurrence of a major incident.
- Changes in laws, industry regulations, or contractual obligations.
- Changes in technology, data, systems, or suppliers.
- Audit or monitoring results showing requirements are ineffective.
- Frequent exceptions or repeated violations.
- Adjustments to roles, authorities, or risk appetite.

Each review must record the date, reviewer, scope, findings, and decision to retain or revise. Even if no changes are made, retain evidence that the content was reviewed and remains suitable.

When revising, assess the impact on related standards, procedures, work instructions, contracts, and training programs. Previous versions must be marked obsolete or archived per policy; users must know which version is currently in effect.

## 18. Practical example: Drafting an information security policy

Suppose an enterprise provides online services processing customer data, uses cloud platforms, and has remote employees. The enterprise needs an organization-wide information security policy.

**Step 1 — Identify the need:** systems storing customer data, employee access, and supplier dependencies create risks of data leakage, unauthorized modification, and service disruption.

**Step 2 — Define the scope:** the policy applies to leadership, employees, contractors, and parties granted access; it covers data, devices, applications, infrastructure, and services used for enterprise operations.

**Step 3 — Gather inputs:** review business objectives, risk appetite, asset inventory, data classification, contractual obligations, risk assessment results, and existing policies.

**Step 4 — Define principles:** information is protected by sensitivity; access follows job duties; risks are assessed and treated; accountability is clearly assigned; critical activities retain evidence.

**Step 5 — Draft requirements:** the draft defines responsibilities of leadership, asset owners, users, and suppliers; and sets requirements for access management, data protection, monitoring, incident response, and business continuity.

**Step 6 — Consult:** gather feedback from technology, information security, legal, HR, procurement, and business units; record unfeasible items and adjust.

**Step 7 — Approve:** submit to the appropriate authority with the risk dossier, resource impact, and implementation plan.

**Step 8 — Publish and monitor:** issue the official version, deliver role-based training, roll out standards and procedures, track exceptions, and report results.

An example requirement excerpt can be written as:

> **Access Rights Management:** All access to organizational information and systems must serve a legitimate business purpose, be granted upon approval by an authorized party, and be limited to the minimum necessary. System owners must ensure access rights are reviewed in accordance with the access management standard. Access that is no longer needed must be revoked promptly with supporting evidence.

This is an example of policy-level phrasing. Review frequency, revocation SLAs, and operational procedures should be specified in corresponding implementation documents based on risk level.

## 19. Example condensed policy structure

An information security policy can follow this condensed layout:

~~~text
TITLE: INFORMATION SECURITY POLICY

Control Information
- Document ID:
- Version:
- Owner:
- Approver:
- Effective Date:
- Next Review Date:

1. Purpose
State the objective of protecting information, systems, and services.

2. Scope
Define applicable personnel, data, systems, and activities.

3. Principles
State governance and risk management principles.

4. Policy Requirements
4.1. Asset management and information classification
4.2. Identity and access management
4.3. Data protection and privacy
4.4. Configuration and change management
4.5. Monitoring and incident response
4.6. Backup, recovery, and business continuity
4.7. Supplier and third-party management
4.8. User awareness and responsibilities

5. Roles and Responsibilities
State responsibilities of leadership, owners, managers, users,
and oversight functions.

6. Exceptions
State conditions, authority, time limits, and compensating controls.

7. Monitoring and Non-Compliance Handling
State reporting, checking, and enforcement mechanisms.

8. Review and Update
State owner, review cycle, and review triggers.

Related Documents
- Standards, procedures, work instructions, and forms.
~~~

This layout is a reference framework only. Organizations should select topics based on risk and may issue an overarching policy alongside topic-specific policies if the scope is large.

## 20. Common mistakes when drafting policies

- Writing the policy like a slogan statement without concrete requirements.
- Including too many technical details, causing the policy to become outdated quickly.
- Failing to clearly define scope and who must comply.
- Failing to tie requirements to actual risks, objectives, and obligations.
- Using mandatory and advisory language inconsistently.
- Assigning responsibility to "relevant departments" without naming an owner.
- Setting requirements without resources or an implementation path.
- Failing to consult impacted units before submitting for approval.
- Failing to record dissenting opinions and decision rationales.
- Leaving exceptions without expiration dates or approvers.
- Failing to communicate, train, or monitor after issuance.
- Failing to review after incidents or major changes.
- Treating signature at issuance as the sole evidence of policy effectiveness.

## 21. Self-review checklist before submitting for approval

| Question | What to Verify |
|---|---|
| Is the need for issuance clear? | Problem, objective, and rationale for the policy exist |
| Is the scope specifically defined? | Applicable entities, data, systems, and activities are known |
| Are inputs accurate? | Requirements, risks, and related documents have been verified |
| Are requirements clear and measurable? | Roles, actions, and verification methods are defined |
| Are responsibilities assigned? | Owner, implementers, monitors, and approver are defined |
| Is it implementable? | Resources, tools, and transition time have been considered |
| Is it consistent with other documents? | No conflicts with existing policies, standards, and procedures |
| Have stakeholders been consulted? | Feedback and a comment resolution log exist |
| Are exceptions controlled? | Conditions, authority, expiration, and compensating controls exist |
| Is approval at the right authority level? | Approver, version, and evidence are established |
| Is the rollout plan ready? | Communication, training, supporting materials, and leads are assigned |
| Are monitoring and review mechanisms in place? | Metrics, data sources, cycle, and trigger events are defined |

## 22. Self-check of learning outcomes

After completing this lesson, learners should be able to:

1. Explain the purpose and role of policy within an information security governance system.
2. Distinguish a policy from a standard, procedure, work instruction, guideline, and record.
3. Identify the need, scope, audience, and inputs for building a policy.
4. Link policy requirements to objectives, risks, risk appetite, and obligations.
5. Identify the owner, drafting participants, and approval authority.
6. Write purpose, principles, and requirements that can be implemented and monitored.
7. Conduct consultation, impact assessment, and comment resolution.
8. Manage approval, publication, exceptions, monitoring, and review across the policy lifecycle.
9. Identify records and evidence needed to prove the policy is properly governed.

A quality policy helps people in the organization understand what is required, why the requirement exists, who is accountable, and how compliance is proven. When policies are risk-based, approved by the proper authority, communicated to the right audiences, and reviewed upon change, the organization establishes a clear foundation for information security governance and evidence-based decision-making.
