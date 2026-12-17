# Standards and Policies

In information security governance, **policies** and **standards** are two key document types that translate governance direction into enforceable and auditable requirements. A policy expresses organizational commitments, principles, and requirements; a standard specifies the mandatory requirements that must be met within a specific domain or group of systems. Together, they help business units understand what must be protected, the minimum baseline to achieve, and who is accountable.

Within the **SECURITY_GOVERNANCE_RISK** module, policies and standards are the instruments used to operationalize information security risk governance decisions. They connect asset identification, risk appetite, impact assessment, control selection, and residual risk tracking. When properly developed and maintained, they establish a consistent basis for operations, exception approvals, compliance monitoring, and audit evidence.

Policies and standards typically sit within a broader documentation hierarchy alongside guidelines and procedures. Naming conventions may vary across organizations, so an enterprise must clearly define the terminology, mandatory status, approval authority, and relationships between document types. A document titled "guideline" that is referenced as a mandatory requirement by a contract or policy can still create a binding compliance obligation.

## 1. How do policies and standards differ?

A **policy** answers: what does the organization commit to, why is the requirement important, which scope must comply, and who holds high-level accountability? Policies are typically written at a principles level so they remain stable across technological changes.

A **standard** answers: what are the specific minimum requirements, to whom or what do they apply, what conditions constitute compliance, and what evidence can be verified? Standards typically contain clear, measurable, or testable requirements that enable consistent implementation across teams.

| Criterion | Policy | Standard |
|---|---|---|
| Purpose | Set direction, commitment, and governance principles | Specify mandatory requirements to implement policy |
| Primary question | What does the organization require and commit to? | What minimum level must be met? |
| Level of detail | High-level, broad application | More detailed, focused on a domain or target group |
| Content | Objectives, scope, principles, responsibilities, authority, compliance, and exceptions | Parameters, criteria, configurations, minimum levels, pass conditions, and verification methods |
| Stability | Typically changes slowly; requires approval from high-level authority | May be updated more frequently as technology or risks evolve |
| Audience | Executives, managers, employees, and in-scope parties | System owners, architects, engineers, administrators, vendors, and assessors |
| Example | An access control policy requiring access to be granted solely on business need | A standard mandating strong authentication for privileged accounts, session timeouts, and logging requirements |

A policy should not attempt to include every technical parameter. If a policy hardcodes a specific configuration detail, every technological change could force the enterprise to revise and re-approve a high-level document. Conversely, a standard should not establish objectives or exceptions that contradict the policy; it must specify how to satisfy the policy within a defined scope.

## 2. Distinguishing policies, standards, guidelines, and procedures

These four document types are commonly used together, each addressing a different question:

| Document type | Role | Common phrasing | Example in access control |
|---|---|---|---|
| Policy | Establish organizational commitments and principles | "The organization must..."; "All access must..." | Access rights must be granted based on business need and approved by the owner |
| Standard | Define verifiable minimum requirements | "In-scope systems must..."; "At a minimum..." | Privileged accounts must use multi-factor authentication and individual identities |
| Guideline | Provide recommendations or encouraged practices | "Should..."; "May consider..." | Recommend using hardware security keys for high-risk administrative groups |
| Procedure | Describe execution sequence, roles, and control checkpoints | "Step 1..."; "The requester submits..." | Steps to request, approve, provision, review, and revoke access |

Guidelines help practitioners select an appropriate implementation approach when multiple options are acceptable. Guidelines are generally advisory, but it must be explicitly stated if any portion is mandatory due to being referenced by a policy, standard, contract, or legal requirement.

Procedures describe who does what, in what order, using which systems or forms, and where evidence is stored. Procedures turn standards into operational practice. Having standards without procedures means staff may know what is required without knowing how to execute the tasks or handle exceptions.

Some organizations also use other document types such as baselines, playbooks, checklists, architecture principles, or control specifications. These should be defined within the document management system to prevent overlap or contradiction.

## 3. Hierarchical relationships and linkage between documents

A common structure is as follows:

```mermaid
flowchart TD
    A[Strategy and Risk Appetite] --> B[Policy]
    B --> C[Standard]
    C --> D[Procedure]
    C --> E[Guideline]
    D --> F[Forms, Logs, and Evidence]
    E --> F
    F --> G[Monitoring, Assessment, and Improvement]
    G --> A
```

This is a guiding model rather than a rigid hierarchy. One policy may be supported by multiple standards; one standard may be implemented through multiple procedures; one procedure may reference multiple guidelines or forms. Certain technical standards may link directly to policies and controls without requiring a separate procedure.

What matters is maintaining traceability. For every policy requirement, the enterprise must know which standard specifies it, which procedure implements it, which control demonstrates compliance, and who is accountable. If a standard is revised, it is necessary to identify which policies, procedures, systems, contracts, and evidence are affected.

### 3.1. Example of a document chain

Suppose an information security policy states the principle of protecting sensitive information:

- **Policy:** Sensitive information must be protected at rest and in transit; access must be restricted and traceable.
- **Standard:** Data classified as sensitive must be encrypted using approved mechanisms when transmitted over untrusted networks and when stored in in-scope systems; encryption keys must be managed according to organizational requirements.
- **Procedure:** The data owner classifies the information; the operations team requests and deploys the configuration; the assessor verifies the configuration; evidence is stored in the control record.
- **Guideline:** Recommends selecting encryption protocols and configurations suited to the platform while avoiding custom-built cryptographic algorithms.
- **Evidence:** Configuration inspection results, approval records, change logs, and review minutes.

This chain enables auditors to trace from organizational commitment down to technical requirements, operational execution, and evidence.

## 4. Principles for developing policies and standards

### 4.1. Driven by objectives and risk

Documents should not be created merely because another organization has similar ones. Every policy or standard must address a specific governance need: data protection, access control, asset management, secure development, operations, incident response, vendor management, or obligation fulfillment.

Before drafting, it is necessary to identify the objectives, context, relevant assets and processes, risk scenarios, risk appetite, legal or contractual requirements, and existing controls. This information helps calibrate requirements appropriately, avoiding rules that are too weak for the risk or too burdensome to implement.

### 4.2. Clear, consistent, and verifiable

Requirements should use unambiguous language and specify the target entities and conditions of application. Avoid vague phrases such as "appropriate security," "regularly," "timely," or "sufficiently strong password" without defining criteria or referencing an explanatory document.

For standards, it is necessary to describe how compliance is determined. For example, instead of writing "systems must be updated regularly," specify the asset scope, vulnerability prioritization, remediation timelines by severity, exception approval mechanism, and tracking evidence. Specific numbers must be evaluated and approved by the organization based on actual risk and capability.

### 4.3. Proportionate to scale and risk level

Requirements must be sufficient to protect the objective yet feasible to implement, maintain, and verify. Systems processing sensitive data or supporting critical services may require stricter rules than isolated test environments. If tiered levels apply, the standard must define classification criteria and who has authority to confirm scope.

### 4.4. Free of conflicts with obligations and other documents

Policies and standards must be cross-checked against legal obligations, contracts, customer requirements, internal regulations, and related policies. Where conflicts arise, a mechanism must exist to determine precedence and consult legal or authorized functions. Teams must not arbitrarily choose whichever requirement is easier to follow.

### 4.5. Clear ownership and authority

Each document must have a content owner, technical reviewer, approver, scope of application, effective date, and review cycle. The author does not automatically hold approval authority. Enterprise-wide policies typically require executive leadership or a delegated governance body for approval; standards may be approved by the CISO or domain owner under an authority matrix.

### 4.6. Controlled exception handling

Systems cannot always meet a standard immediately. It is necessary to define how exceptions are requested, assessment content, approvers, compensating controls, expiration dates, and review conditions. Exceptions must not be used to bypass mandatory obligations. If legal or contractual requirements cannot be met, the issue must be handled through legal and compliance channels.

## 5. Recommended structure for a policy

An organizational policy typically contains the following components. Depending on complexity, sections may be merged or separated, provided the content remains clear and manageable.

| Component | Content |
|---|---|
| Purpose | Why the policy is issued and which risks or objectives it governs |
| Scope | Legal entities, business units, personnel, systems, data, locations, and third parties in scope |
| Principles and requirements | Commitments, mandatory requirements, and intended outcomes |
| Roles and responsibilities | Policy owner, implementers, monitors, approvers, and reporting lines |
| Compliance | How non-compliance is handled, reporting duties, and consequences per organizational rules |
| Exceptions | Conditions, process, authority, duration, and compensating measures |
| Document linkages | Related standards, procedures, guidelines, and supporting documents |
| Document control | Document ID, version, author/reviewer/approver, effective date, and review cycle |

Policies should use stable language focused on governance requirements. Configuration details, product lists, or frequently changing operational steps should reside in separately controlled standards, procedures, or technical documents.

## 6. Recommended structure for a standard

A standard must translate principles into concrete requirements. A reference structure includes:

| Component | Content |
|---|---|
| Objectives and linkages | Policies, risks, and controls supported by the standard |
| Scope and applicability | Types of systems, data, accounts, users, environments, or vendors covered |
| Terms and definitions | Shared interpretation of potentially ambiguous concepts |
| Mandatory requirements | Specific conditions to be met, written clearly and verifiably |
| Levels or profiles | Requirement tiers based on asset classification or risk context |
| Verification method | Inspection approach, evidence sources, and pass criteria |
| Responsibilities | Standard owner, implementing teams, assessors, and exception approvers |
| Exceptions | Assessment, approval, logging, duration, and review process |
| References | Related policies, procedures, guidelines, external standards, and baselines |
| Version history | Effective date, changes, reviewers, and approvers |

Each requirement should carry a stable ID or identifier if it needs to be tracked across multiple documents. Identifiers enable mapping requirements to controls, systems, evidence, findings, and remediation plans.

### 6.1. Writing verifiable standard requirements

A well-written requirement should specify:

1. **Subject:** which component must comply?
2. **Action or state:** what must be done or what state must be achieved?
3. **Condition:** under what circumstances or within what scope?
4. **Requirement level:** what minimum threshold, deadline, or criterion applies?
5. **Evidence:** how is compliance verified?

For example, the requirement "Administrative accounts must be securely protected" is difficult to verify. It can be broken down into multiple specific requirements: each administrator uses an individual identity; multi-factor authentication is enabled; privileges are granted based on job role; privileged activities are logged; and privileges are reviewed on an organization-approved cycle. System scope, exceptions, and verification methods should be specified for each requirement.

## 7. Development and approval process

```mermaid
flowchart TD
    A[Identify Need and Risk] --> B[Define Objectives and Scope]
    B --> C[Gather Obligations and Current Practices]
    C --> D[Draft Policy or Standard]
    D --> E[Stakeholder Review]
    E --> F[Test Feasibility and Verifiability]
    F --> G[Approve per Authority Matrix]
    G --> H[Publish and Communicate]
    H --> I[Implement, Monitor, and Retain Evidence]
    I --> J[Review, Update, or Retire]
    J --> A
```

### Step 1. Identify the need

The need may arise from strategy, risk assessments, incidents, audit findings, technology changes, customer demands, new obligations, or inconsistencies across units. Document the problem and expected outcome clearly before deciding whether to create a new document or update an existing one.

### Step 2. Define objectives and scope

Clarify the objectives, target audience, business units, systems, data, locations, vendors, and lifecycle phases covered. If the standard has multiple profiles, define classification criteria and who confirms the tier.

### Step 3. Gather requirements and assess gaps

Cross-reference existing policies, legal and contractual obligations, selected industry standards or frameworks, current controls, and operational capabilities. Identify conflicts, gaps, and items requiring decisions.

### Step 4. Draft the document

Write requirements at the appropriate document tier. Policies state principles, responsibilities, and authority; standards state concrete requirements; guidelines offer recommendations; procedures outline work sequences. Link new documents to related ones to avoid creating two conflicting sources for the same topic.

### Step 5. Cross-functional review

Consult business, data, and system owners, the CISO, risk management, legal, compliance, HR, procurement, and operations. Verify terminology, scope, feasibility, cost impact, exceptions, responsibilities, and evidence collection capability.

### Step 6. Test feasibility and verifiability

Pilot the requirements against representative systems or processes. Determine whether teams interpret the requirements consistently, whether tools exist to implement them, and whether assessors can verify compliance. Revise ambiguous or infeasible requirements before submitting for approval.

### Step 7. Approval

Submit to the appropriate level under the authority matrix. The approval package should summarize objectives, rationale, key changes, impacts, costs, risks, scope, effective date, and exception mechanisms. Record the decision and approved version.

### Step 8. Publish and communicate

Place the document in a controlled repository, notify applicable audiences, and provide guidance and training where needed. Teams must know where to find the effective version, when it takes effect, and who to contact for questions.

### Step 9. Implement and monitor

Translate requirements into tasks, controls, and accountabilities. Track adoption rates, exceptions, issues, findings, and evidence. If a requirement cannot be fulfilled, log the gap and handle it through the exception process or a remediation plan.

### Step 10. Review, update, or retire

Review periodically and upon significant changes. When superseding a document, specify the new version, the retirement date of the old version, affected procedures, and transition actions.

## 8. Managing exceptions to policies and standards

An exception is a controlled approval permitting an entity not to meet a specific requirement within a defined scope and timeframe. Exceptions must be governed as risks, not used as a way to bypass documentation.

An exception request should include:

- the affected document, clause, and system or process;
- the reason compliance cannot be met and the expected remediation timeline;
- the risk scenario, impact, and residual risk level;
- compensating measures and operational boundaries;
- the risk owner, requester, and approval authority;
- start date, expiration date, and review cycle;
- conditions for revoking the exception or triggering escalation;
- evidence demonstrating that compensating measures are operating.

Exceptions must be approved by an individual holding authority for the associated risk level. The CISO may provide technical assessment and recommend measures, but does not automatically hold authority to accept all business risks. Exceptions must not be used to waive legal, contractual, or mandatory obligations that the enterprise has no authority to waive.

When an exception expires, the owner must complete remediation, request a justified renewal, or discontinue the associated activity as decided. Repeatedly extended exceptions should be examined as a sign that the standard is unsuitable, resources are insufficient, or accountability is unclear.

## 9. Example: developing an access control policy and standard

An enterprise processes customer data across multiple internal systems and cloud platforms. A risk assessment identifies overly broad privileged accounts, several shared accounts, and inconsistent access reviews.

The **Access Control Policy** establishes enterprise-level commitments: access rights must be based on business need, approved by an authorized owner, reviewed, and revoked when no longer needed. Privileged accounts must be tightly controlled, and critical activities must be traceable.

The **Access Control Standard** specifies requirements for each target group. For example:

| Requirement group | Illustrative standard content | Verifiable evidence |
|---|---|---|
| Identity | Users and administrators have individual identities; shared accounts are permitted only under an approved exception | Account list, provisioning records, and exceptions |
| Authentication | Privileged accounts and remote access to in-scope systems must use multi-factor authentication per the approved profile | Identity configuration, authentication test results |
| Authorization | Privileges are granted based on job duties and least privilege; privileged access is restricted and controlled | Entitlement matrix, approval records, role configurations |
| Review | Access rights are reviewed periodically based on criticality and risk | Review minutes, certified entitlement lists |
| Revocation | Access must be revoked when a user leaves the organization or changes roles within the defined timeframe | Revocation logs, HR and identity system records |
| Logging | Privileged activities must be logged and protected to support monitoring and investigation | Logs, retention configurations, and inspection results |

The **Access Management Procedure** specifies that users submit requests, managers approve, system owners provision access, operations logs activity, and owners perform scheduled reviews. A **Guideline** may suggest how to design roles or conduct effective reviews.

When a legacy system does not yet support multi-factor authentication, the system owner must submit an exception request with a risk assessment, compensating measures, upgrade plan, and expiration date. The authorized party approves within delegated limits. The CISO monitors the risk and reports if the exception exceeds thresholds or is not remediated on time.

## 10. Mapping policies and standards to risks, controls, and evidence

To demonstrate that documentation is effective, the enterprise must maintain linkages between requirements and operations. A straightforward way to do this is a traceability matrix:

| Policy | Standard | Control / Procedure | Owner | Evidence |
|---|---|---|---|---|
| Asset Management Policy | Asset Inventory and Classification Standard | Asset registration, update, and retirement procedure | Asset owner / IT | Asset inventory, reconciliation records |
| Access Control Policy | Authentication and Authorization Standard | Access provisioning, review, and revocation procedure | System owner / IAM | Approval records, configurations, review logs |
| Data Protection Policy | Data Encryption and Handling Standard | Data classification, transmission, storage, and deletion procedure | Data owner | Classification records, configuration test results |
| Vulnerability Management Policy | Vulnerability Prioritization and SLA Standard | Scanning, triage, remediation, and verification procedure | System owner / Operations | Scan reports, tickets, re-test results |
| Vendor Management Policy | Vendor Assessment by Criticality Standard | Due diligence, monitoring, and contract termination procedure | Contract owner / Procurement | Assessment records, contract clauses, monitoring reports |

A traceability matrix answers where a requirement originates, who executes it, which control satisfies it, and what evidence proves compliance. It also supports impact assessment when a policy or standard changes.

## 11. Version management and document lifecycle

Policies and standards must be managed as information assets with designated owners. A controlled document repository should support:

- unique identifier, title, owner, scope, and document status;
- version, authoring date, review date, approval date, and effective date;
- change history and rationale for revisions;
- read, edit, approval, and publication permissions;
- links to superseding documents and related procedures and controls;
- notifications to affected stakeholders when a new version is issued;
- archiving of superseded versions for traceability while preventing users from confusing them with current versions.

Periodic reviews should be supplemented by trigger events: changes in laws or contracts, serious incidents, audit findings, new technologies, mergers, vendor changes, shifts in risk appetite, or a spike in exceptions. Specific review frequencies are determined by the organization based on risk level and internal regulations.

When revising a document, assess the impact on systems, contracts, procedures, training, forms, metrics, and evidence. Content should not simply be swapped in the repository without communicating or transitioning operational execution.

## 12. Rollout and driving compliance

Publishing a document does not mean staff understand it or the organization is compliant. Rollout requires a transition plan from requirements to practice:

1. Identify audiences who need awareness and groups who must execute directly.
2. Communicate objectives, scope, effective date, and responsibilities.
3. Provide appropriate procedures, guidelines, tools, and forms.
4. Deliver role-based training; test comprehension for critical requirements.
5. Assign control owners and implementation resources.
6. Define transition timelines and address existing gaps.
7. Monitor compliance, exceptions, and emerging issues.
8. Update documentation when requirements become unsuitable or difficult to apply.

Driving compliance requires combining support with accountability. If a requirement is repeatedly violated, investigate the root cause: lack of staff awareness, unusable procedures, missing tools, conflicting requirements, or lack of management enforcement. Issuing reminders or penalties without addressing root causes may fail to improve risk.

## 13. Measuring the effectiveness of policies and standards

Document quality should not be judged by the number of policies published. Evaluate whether the documents help reduce risk, clarify accountability, and produce operable controls.

| Metric group | Examples | Meaning |
|---|---|---|
| Coverage | Percentage of in-scope systems or units identified and assigned an owner | Indicates whether requirements reach the right targets |
| Comprehension | Training completion scores, awareness surveys, or role-based assessments | Indicates whether implementers understand the requirements |
| Compliance | Percentage of requirements met, number of findings, exception count, and aging | Indicates the gap between documentation and practice |
| Control effectiveness | Test results, control failure counts, risk impact | Indicates whether requirements reduce risk as intended |
| Document management | Percentage of documents reviewed on time, count of overlapping or conflicting documents | Indicates whether the documentation system is maintained |
| Exceptions | Count of overdue exceptions, repeated renewals, or missing compensating controls | Indicates whether standards are realistic and enforced |
| Improvement | Finding remediation time, recurring issue counts, and risk reduction | Indicates whether the organization learns from monitoring results |

Each metric requires a definition, data source, owner, frequency, and action threshold. A high compliance rate does not automatically prove low risk if requirements omit key assets or if verification methods are ineffective. Metrics should be combined with hands-on testing, incident data, and independent assessments.

## 14. Common pitfalls

- **Confusing policies with standards:** policies packed with technical parameters or standards that merely repeat general principles. Preserve the proper role and level of detail for each document type.
- **Writing vague requirements:** using terms like "appropriate," "regularly," or "timely" without criteria. Specify scope, conditions, required level, and verification method.
- **Copying template documents:** introducing requirements misaligned with scale, technology, obligations, or risk appetite. Assess context and pilot requirements first.
- **No designated owner:** nobody is accountable for updating or interpreting the document. Assign an owner and an approver.
- **Unlinked documentation and controls:** requirements exist on paper without procedures, implementers, or evidence. Maintain a traceability matrix.
- **Publishing without rollout:** staff receive no communication or training, and tools do not support the requirements. Establish a transition and monitoring plan.
- **Indefinite exceptions:** systems fail to meet standards with no remediation plan or review date. Bound scope and duration, and assess risks and compensating measures.
- **Failing to review when context shifts:** documents become obsolete after incidents, technology shifts, or new obligations. Establish review cycles and trigger events.
- **Measuring volume instead of effectiveness:** numerous documents are issued without reducing risk. Track control effectiveness and operational outcomes.

## 15. Pre-publication review checklist

Before approving a policy or standard, authors and reviewers can verify:

1. Which organizational objective or risk does this document address?
2. Is it the right document type: policy, standard, guideline, or procedure?
3. Are scope, target audience, applicability conditions, and terminology clear?
4. Are the requirements consistent with risk appetite, obligations, and other policies?
5. Are mandatory requirements specific enough to implement and verify?
6. Do business units have the tools, capability, budget, and time to comply?
7. Who is the owner, reviewer, and approver?
8. How are exceptions assessed, approved, time-bound, and tracked?
9. Which procedures, guidelines, controls, and evidence support this document?
10. When must this document be reviewed, updated, or retired?

If a requirement is not yet verifiable, add acceptance criteria or specify a reference source. If a requirement is not yet feasible, address the gap and risk before publication or establish an approved roadmap.

## Conclusion

Policies and standards are two complementary tiers in an information security governance documentation system. Policies establish commitments, principles, scope, and accountability; standards convert those principles into mandatory, concrete, and verifiable requirements. Guidelines assist in choosing implementation approaches, while procedures describe execution steps. When documents are built on objectives and risk, approved with proper authority, linked to controls and evidence, rolled out to the right audiences, and reviewed as conditions change, the enterprise can govern requirements consistently and track residual risk effectively.
