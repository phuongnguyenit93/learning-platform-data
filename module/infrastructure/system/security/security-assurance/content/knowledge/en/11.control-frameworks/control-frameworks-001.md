# What Is a Control Framework?

In the **Control framework** chapter, a **control framework** is an organized structure for identifying, classifying, implementing, governing, and assessing control measures to support achieving an organization's objectives. In information security, a framework helps turn the general question **“Is the system secure?”** into manageable and verifiable questions: **“Which risks need to be controlled, which controls must operate, who is accountable, what criteria are used for assessment, and what evidence proves it?”**

For example, an online learning platform has the objective of preventing instructors from accessing learner records outside their assigned classes. A framework can help the organization classify this requirement under identity/access management, set expectations for authorization and monitoring, and ensure that the assessment does not inspect only a single isolated API. However, a framework **does not write authorization logic itself, does not automatically grant least privilege, and does not generate evidence** that the API is correct. The team must select appropriate controls, implement them at the necessary points, and verify their effectiveness in practice.

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module: building an evidence-based way to evaluate whether a system meets security objectives, from risk analysis, requirements, and security controls to testing, audits, remediation of findings, and organizing continuous security assurance in development and operations. Therefore, the focus of this lesson is not memorizing framework names, but understanding **what role a framework plays in the chain risk → requirement → control → test → evidence → conclusion → remediation**.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Explain what a control framework is, along with its purpose, components, and limitations in security governance.
2. Distinguish between a framework, security policy, standard, control objective, control, procedure, control catalog, and audit checklist.
3. Recognize the typical roles of the NIST Cybersecurity Framework, ISO/IEC 27001–27002, NIST SP 800-53, CIS Controls, and specialized requirement sets.
4. Select, tailor, and map frameworks based on actual context, risks, obligations, and resources.
5. Build a control register/baseline with owners, scope, passing criteria, testing methods, evidence types, and reassessment triggers.
6. Distinguish between design, implementation, and operating effectiveness of controls; avoid extrapolating from a completed checklist to absolute assurance.
7. Use assessment results to manage findings, exceptions, residual risk, and governance reporting.
8. Apply a control framework to a Java system and an online learning platform involving cloud, CI/CD, IAM, APIs, learner data, and vendors.

## 2. Understanding the True Nature of a Control Framework

### 2.1. A Framework Organizes Thinking, Not Execution

A security framework provides a **common language** for communicating about the outcomes or control areas that need to be achieved. Depending on the framework, it may specify:

- **Desired objectives/outcomes:** for example, restricting unauthorized access or recovering services after a disruption.
- **Domains or functions:** governance, asset identification, protection, detection, response, recovery.
- **Control catalog:** a set of requirements, measures, or control objectives to select from.
- **Hierarchy and references:** identifiers, groupings, relationships, and mapping structures.
- **Assessment methodology or supporting profiles:** scope of applicability, criteria, implementation guidance, roles, and evidence sources, if provided by the framework or supporting documents.
- **Improvement mechanism:** examining the gap between the current state and the desired state.

Not every framework includes all of these components. Some frameworks focus on **governance outcomes**, some focus on **control catalogs**, some focus on **technical implementation guidance**, and some standards state **requirements that can be assessed for certification** within a defined scope.

**Key takeaway:** a framework is only useful when connected to assets, threats, policies, control owners, actual technical state, and evidence. Simply labeling “framework X adopted” does not by itself prove the organization meets its security objectives.

### 2.2. Why Do We Need a Framework Instead of Isolated Measures?

A development team may have already enabled MFA, deployed a WAF, and run a dependency scanner. While each measure is helpful, the organization can still miss:

- No one is accountable for over-privileged service accounts.
- Alert rules exist, but no one is on call or knows an alert was disabled.
- Daily backups exist, but restore has never been tested.
- Encryption in transit is enabled, but data is shared beyond the necessary purpose.
- Code checks are run, yet the product still leaks cross-tenant data due to flawed business authorization.
- A vulnerability management process exists, but it is unclear which assets are running the affected version.

A framework helps **look across system layers and lifecycle stages**: security is not just a set of preventive tools, but also role assignment, testing, detection, response, recovery, vendor management, and risk governance.

### 2.3. Practical Outcomes to Achieve

A well-run control framework program can answer:

1. Which **security objectives** and critical risks are being managed?
2. Why was each control selected or deemed not applicable?
3. Which **systems, data, teams, and vendors** fall within the control's scope?
4. Who is responsible for **designing, operating, producing evidence, and assessing**?
5. Under what conditions is a **control considered passing**?
6. What evidence shows the control achieves **design, implementation, and operating effectiveness**?
7. Which findings/exceptions still exist, and who decides on residual risk?
8. When code, cloud, data, permissions, and threats change, what will be reassessed?

That is the bridge from a framework to **verifiable security assurance**.

## 3. How Does a Framework Differ from Policy, Standard, and Control?

These terms frequently appear together, yet serve different purposes.

| Component | Question Answered | Online Learning Platform Example |
|---|---|---|
| **Risk** | What could cause impact, and what are the consequences? | An instructor can read data from another class |
| **Security objective** | What protection outcome must be achieved? | Learner data reaches only authorized individuals |
| **Control framework** | Which groups of outcomes/controls need to be considered and governed? | Identity/access, application security, monitoring domains |
| **Policy** | What mandatory principles does the organization declare? | Learner data may only be shared for approved purposes |
| **Standard/baseline** | What are the minimum criteria, levels, and rules to apply? | APIs must enforce object-level authorization server-side |
| **Control objective** | What specific outcome must the control achieve? | Prevent unauthorized subjects from reading another class's records |
| **Control** | What specific risk-reducing measure is designed/operated? | Authorization in service layer, logging sensitive access |
| **Procedure** | Who performs which steps to operate the control? | Access grant/revoke procedure and class permission review |
| **Test/assessment** | Does testing confirm the control meets requirements? | Negative tests accessing another class, access reviews |
| **Evidence** | What data supports the conclusion? | Build-linked test reports, IAM/config exports, audit logs |
| **Finding** | What deviation has been demonstrated? | Worker still generates an export file when the API returns an error |
| **Risk decision** | How is residual risk handled? | Fix before release or conditionally restrict the feature |

### 3.1. Control Objective vs. Control Implementation

A **control objective** describes **what needs to be achieved**, and is usually more durable than specific technology. **Control implementation** is how the organization puts it into practice.

For example:

- Objective: only validly authorized accounts may perform production administrative actions.
- Implementation A: cloud IAM roles with an approval workflow and appropriate authentication.
- Implementation B: privileged access management and session auditing.
- Implementation C: restricted break-glass mechanism, monitored and reviewed after use.

One objective can be supported by **multiple controls**. One control can serve **multiple objectives**. Never copy control names into documentation without describing their effect on a risk scenario.

### 3.2. Framework, Control Catalog, and Checklist

- **Framework:** an overarching structure to categorize objectives, domains, or controls and coordinate the program.
- **Control catalog:** a coded set of controls or control statements for selection; may be a component within a framework.
- **Checklist:** a list of questions used to gather/check status; may be built from a framework and catalog.

A 200-question “Yes/No” checklist does not automatically become an effective control framework if it lacks scope, applicability rationale, owners, testing methods, and handling of evidence gaps. Conversely, a framework with a clear catalog still needs concrete checklists or test plans to operate.

### 3.3. Framework vs. Compliance

**Compliance** is the degree to which applicable requirements from laws, regulations, contracts, policies, or a specific assessment program are met. **Security assurance** is the evidence-backed confidence that security objectives are satisfied within a defined scope and verification period.

A framework can support both, however:

- Adopting a framework **does not automatically mean** all legal obligations are met.
- Holding a certification or report within one scope **does not prove** every product and attack path is secure.
- Completing a checklist **does not eliminate** all residual risk.
- A control marked not applicable requires **proper justification and approval**, not simply a lack of resources.

## 4. Types of Control Frameworks and Reference Documents

There is no single “best framework” for every context. You must determine what kind of outcome is needed: governance, management system, control catalog, defense prioritization, or technical verification.

### 4.1. Commonly Used Examples

| Reference Framework / Standard | Primary Focus | Value for Security Assurance | What Not to Confuse It With |
|---|---|---|---|
| **NIST Cybersecurity Framework (CSF)** | Organization-level cybersecurity outcomes and risk governance | Establishes a common language to view current state, targets, and gaps | Not a technical configuration list to apply verbatim to every server |
| **ISO/IEC 27001** | Requirements for an Information Security Management System (ISMS) and governance approach | Connects scope, risk treatment, accountability, reviews, and improvement | ISMS certification in scope does not guarantee every application is vulnerability-free |
| **ISO/IEC 27002** | Guidance on information security controls | Suggests how to understand, select, and implement suitable controls | Guidance documentation itself should not be treated as certification for a product |
| **NIST SP 800-53** | Detailed catalog of security/privacy controls | Supports selection, tailoring, and assessment of control requirements | Not every control is automatically mandatory for every organization |
| **CIS Controls** | Prioritized set of measures to improve defense against common risks | Supports implementation roadmaps and verification of specific safeguards | Does not replace business risk analysis and other obligations |
| **COBIT** | Governance and management of enterprise information/technology | Supports accountability, governance objectives, measurement, and control | Not an in-depth application checklist for a Java API |
| **OWASP ASVS** | Application security verification requirements and levels | Useful for defining requirements/tests for authentication, authorization, and application functions | Does not replace organizational risk governance or an ISMS |
| **CSA Cloud Controls Matrix (CCM)** | Control domains/measures tailored to cloud environments | Supports assessing responsibilities, controls, and cloud providers | Must define service/scope; avoid assuming all cloud controls belong to the provider |

These frameworks have **different purposes and structures**. Depending on versions and licensed publications, naming, grouping, control IDs, and requirements can change; when building a real adoption record, record the **approved version** and check the corresponding authoritative source.

### 4.2. NIST CSF from an Outcomes Perspective

NIST CSF 2.0 organizes cybersecurity outcomes into six high-level functions:

1. **Govern:** strategic governance, expectations, accountability, policies, risk management, and oversight.
2. **Identify:** understanding assets, context, risks, and factors needing protection.
3. **Protect:** implementing measures to reduce the likelihood/impact of adverse events.
4. **Detect:** discovering and analyzing potentially harmful events or indicators.
5. **Respond:** reacting, coordinating, and containing impact during an incident.
6. **Recover:** restoring assets, capabilities, and operations after an incident.

A product with strong CI/CD and MFA can still have major weaknesses if **Detect** does not work, **Recover** is untested, or **Govern** lacks owners. These functions prevent viewing security solely as attack prevention.

**Note:** Functions, categories, and subcategories are ways to organize outcomes in CSF; do not assume they are a set of technical test requirements identical to another control catalog.

### 4.3. ISO/IEC 27001 and 27002

ISO/IEC 27001 helps an organization establish, operate, monitor, and improve an **Information Security Management System (ISMS)** within a defined scope. In practice, the organization defines its context and relevant requirements, analyzes and treats risks, determines controls, and evaluates performance. Annex A of ISO/IEC 27001 provides a control reference; ISO/IEC 27002 provides guidance related to those controls.

A key document when selecting controls in an ISMS is the **Statement of Applicability (SoA)**: it explains which controls are necessary, justifications for inclusion or exclusion, and implementation status according to the applicable standard methodology/version.

An SoA **does not replace evidence**. A control marked “implemented” must be verified against objectives and scope; if only a policy exists without testing operational capability, operating effectiveness should not be claimed.

### 4.4. NIST SP 800-53 and Control Selection

NIST SP 800-53 provides a structured catalog of security/privacy controls supporting selection, tailoring, and assessment processes. When using it, do not copy every control into a backlog and demand implementing all of them regardless of context.

You must determine an appropriate baseline if applicable, applicability conditions, shared responsibilities, parameters to fill in, compensating/equivalent measures, inherited parts, and required assessments. A detailed catalog supports consistency but **does not replace application attack-path analysis**.

### 4.5. CIS Controls and Prioritized Implementation

CIS Controls emphasize practical safeguards such as hardware/software asset inventory, configuration management, access control, vulnerability management, logging, and recovery capability. Prioritization helps resource-constrained teams deploy high-value measures early.

Key reminder: prioritizing a safeguard does not mean that safeguard **already passes across all assets**. It still requires scope, owners, tests, and evidence, alongside controls tailored to specific risks such as cross-class business authorization.

### 4.6. Does Combining Multiple Frameworks Make Sense?

Yes. An organization can:

- Use **NIST CSF** to communicate with leadership about overall outcomes.
- Organize its ISMS program and risk treatment around **ISO/IEC 27001** if appropriate.
- Use **NIST SP 800-53/CIS Controls** as reference sources for concrete controls.
- Use **OWASP ASVS** as input for application security verification criteria.
- Use cloud baselines or internal policies for specific operational designs.

However, do not create five independent checklists that cause the same control to be assessed repeatedly with inconsistent results. Build **one internal control register with stable IDs**, allowing mappings to multiple requirement sources while preserving the distinctions each framework makes.

## 5. Logical Structure of a Control Framework Program

An overarching view:

~~~mermaid
flowchart TD
    B["Business objectives and assets"] --> R["Risk scenarios and obligations"]
    R --> F["Select and tailor control framework"]
    F --> S["Security policy, control baseline"]
    S --> C["Control catalog, scope, owners"]
    C --> I["Technical and procedural implementation"]
    I --> E["Testing, telemetry, evidence"]
    E --> A{"Is assessment well-founded?"}
    A -->|"Pass within scope"| Q["Assurance claim and residual risk"]
    A -->|"Fail/missing evidence"| G["Finding, evidence gap, remediation"]
    G --> I
    Q --> D["Reporting and authorized decision"]
    D --> T["Change/incident/threat → reassessment"]
    T --> R
~~~

This path is not a rigid waterfall sequence. In practice, the security team may uncover a vulnerability and add a control immediately, then update the risk register, mappings, and evidence. What matters is that **traceability is preserved**.

### 5.1. Source Frameworks vs. Internal Controls

Do not tie all operational logic directly to clause codes of an external document, because sources can change versions or multiple requirements may rely on the same control.

A model that is usually easier to govern:

- **Source requirement:** a requirement from a framework, law, contract, audit, or policy.
- **Internal control:** an internal measure with a stable ID.
- **Implementation:** configuration or procedure per service/unit.
- **Test method:** method for assessing control criteria.
- **Evidence record:** results and data sources with metadata.
- **Assessment result:** conclusion with scope, period, confidence level, and limitations.
- **Finding/risk:** deviations, treatment, and residual risk.

Relationships can be **many-to-many**: one requirement is supported by multiple controls; one control satisfies multiple requirements; one piece of evidence supports multiple conclusions, though each relationship must be substantiated.

### 5.2. A Control Framework Is Not a Set of Tools

A WAF, SIEM, SAST, MFA, vulnerability scanner, secrets manager, and backup can all be parts of an implementation. Yet a control framework also cares about:

- Who designs rules and approves changes?
- What is the tool's coverage? Are any assets missed?
- Are there bypass paths or untested features?
- When an alert fires, who triages it and within what timeframe?
- Is there recovery capability if a preventive control fails?
- Who evaluates effectiveness and handles exceptions?

**Tools are not security outcomes.** You must evaluate their actual effect on risk scenarios.

## 6. Control Categories and Impact on Risk

A useful classification is by **timing/effect**:

| Type | Objective | Examples | Evidence to Inspect |
|---|---|---|---|
| **Preventive** | Prevent or reduce likelihood of an event occurring | Least privilege, authorization, MFA, network segmentation | Actual config, negative tests, access reviews |
| **Detective** | Detect events/deviations early enough | Audit logs, SIEM alerts, config drift detection | Log source tests, synthetic events, alert tickets |
| **Corrective** | Fix root cause or non-conforming state | Patching, rollback, revoking access, restoring config | Change records, retests, post-fix config |
| **Responsive** | Contain impact while an incident is underway | Token revocation, service isolation, incident runbooks | Drills, incident records, response times |
| **Recovery** | Restore data/services after an incident | Backups, restore, DR failover | Restore tests, integrity checks, RTO/RPO |
| **Governance/directive** | Establish accountability and execution conditions | Policies, RACI, approvals, training, risk reviews | Approved policies, sampled process records |

Categories are not mutually exclusive. One control can both detect and support response; an access review process detects excessive privileges and triggers revocation.

### 6.1. By Execution Form

- **Technical controls:** software, configuration, network, cryptography, automation.
- **Administrative/organizational controls:** policies, procedures, approvals, segregation of duties, training.
- **Physical controls:** physical access control, device protection, environmental safeguards.

An effective framework considers **people, process, and technology**. A control consisting only of a written rule with no one operating it is an execution gap. A control consisting only of code without ownership and monitoring also degrades over time.

### 6.2. By Effect on Likelihood and Impact

Example of protecting an export API:

- Server-side authorization reduces the **likelihood of successful unauthorized access**.
- Data minimization and permission scoping can reduce **blast radius/impact** if compromise occurs.
- Audit logging and detection do not prevent every event, but help **detect and limit impact**.
- Token revocation, pausing exports, and investigation support **incident response**.
- Backups and recovery procedures address some **integrity/availability** consequences, though they cannot “recall” exfiltrated data.

Evaluating control effectiveness must be tied to **risk paths**, not simply counting controls.

## 7. Selecting a Framework by Context and Purpose

A sound selection starts with **needs**, not a famous framework name.

### 7.1. Screening Questions

1. Does the organization want **risk governance**, audit/certification support, baseline design, or application testing?
2. What system types exist: SaaS, IaaS, Java applications, devices, OT, special data?
3. What are the critical data and services; what is the impact if CIA is lost?
4. Do any legal, contractual, industry, or regulatory obligations apply?
5. Must the framework cover the entire organization or just one product/system group?
6. Resources: can owners, engineers, assessors, tools, and evidence systems support it?
7. Is **mapping across multiple sources** needed, or a single baseline?
8. Who is the reporting audience: executives, risk owners, auditors, customers, or engineers?
9. How fast is the system change cycle; is automation practical?
10. What is the capacity to maintain, update versions, and access authoritative source texts?

### 7.2. Selection Example

A company building an online learning system might pick an understandable company-level risk governance structure, a baseline control catalog for IAM/cloud/backup/monitoring, and an application security criteria set for Java APIs. This is a **program architecture example**, not default advice that every company must simultaneously comply with or certify against all of them.

### 7.3. Frameworks and Mandatory Obligations

Laws, contracts, or customer requirements can impose specific obligations. When differences arise:

- Identify the **requirement source** and the authority empowered to interpret it.
- Do not assume adopting a framework already satisfies legal requirements.
- Do not drop a mandatory requirement just because the primary framework lacks a matching item.
- If requirements overlap, map to a shared control while preserving **specific criteria** from each source.
- Record the version of applicable documents and a review schedule when changes occur.

When legal factors are involved, Legal/Compliance must participate in determining obligations; the security team should not draw legal conclusions solely from a technical mapping table.

## 8. Tailoring: Adjusting a Framework Without Losing Objectives

**Tailoring** is the process of selecting, adapting, or supplementing controls according to scope, risk, and applicable requirements. It does not mean arbitrarily removing controls that are hard to implement.

### 8.1. Common Tailoring Decisions

- **Applicable:** the control is required for some or all systems.
- **Not applicable (N/A):** no relevant object/condition exists in scope, with justification.
- **Alternative implementation:** the objective is met by an equivalent control or combination of controls; effectiveness must be proven.
- **Inherited/shared control:** partially inherited from cloud/vendor or central platform; remaining responsibilities must be defined.
- **Additional control:** business-specific risks require a control not explicitly stated in the source framework.
- **Adjusted testing rigor:** increase coverage or frequency on critical systems, reduce redundant manual steps in low-risk areas.
- **Conditional exception:** temporarily not meeting the baseline, backed by proper authority decision, risk assessment, bounds, and tracking.

### 8.2. Example of Tailoring by Asset

| Control Objective | API Storing Learner Data | Internal Tool With No Real Data | Explanation |
|---|---|---|---|
| Object-level access control | Mandatory per scope and scenarios | Scope may differ; access need still verified | Objective tied to data and actors |
| Sensitive access monitoring | High priority; protect audit logs | Based on actual operational risk | Depends on impact and investigation needs |
| Data backup and restore | Assessed against approved RPO/RTO | May not need same recovery tier if data is reproducible | Requires BIA, not guesswork |
| Secure release process | Mandatory for critical production paths | Lighter gate possible, still needs appropriate change control | Do not drop governance just for few users |
| Vendor control | Applicable if vendors process data/features | May not apply to self-operated components | Justified by actual dependencies |

### 8.3. Documenting Evidence for N/A Decisions

A “not applicable” decision should include:

- Source control/requirement and version.
- System, asset, or activity in scope.
- Rationale for non-applicability: which real-world condition does not exist?
- Evidence of scope and supporting assumptions.
- Proposer, approver, date, and reassessment conditions.
- Triggers if data, applications, or architecture change.

For instance, you cannot state “no personal data” if a new product already collects learner emails while the inventory has not been updated. N/A decisions must be revised when assumptions no longer hold.

## 9. Building a Control Baseline and Control Register

A **control baseline** is the organization-approved minimum set of requirements for a group of assets/activities. A **control register** describes the selected controls and how they are owned, applied, and tested.

### 9.1. Minimum Fields of a Control Record

| Field | Meaning |
|---|---|
| **Control ID and name** | Stable identifier, avoiding duplicates |
| **Objective/risk linkage** | Which objective, risk scenario, and assets are protected |
| **Framework mappings** | Requirement source, version, appropriate reference codes |
| **Control statement** | Specifies the outcome or behavior to achieve |
| **Scope/applicability** | Assets, environments, users, applications, vendors |
| **Owner/accountability** | Operator, risk manager, and participating parties |
| **Implementation** | Specific policies, services, configs, code, and procedures |
| **Design and acceptance criteria** | Criteria confirming the control properly addresses the risk |
| **Test/assessment method** | Method, data, independence level, cadence/triggers |
| **Evidence** | Source, artifact type, metadata, owner, and period |
| **Status** | Designing/implementing/passing/failing/insufficient evidence/exception per rules |
| **Finding/remediation** | Deviations, owner, due date, retest, and links |
| **Residual risk** | Risk level after controls and decision authority |
| **Change history** | Version, update timestamps, scope changes, reviews |

More important than the number of fields is **which fields support verification decisions and hold reliable data**.

### 9.2. Example Control Register YAML

The sample below uses **illustrative internal IDs** and does not assume an exact one-to-one external control ID across frameworks.

~~~yaml
control_id: CTRL-APP-AUTHZ-01
name: "Object-level access control for learner data"
control_objective: >
  Users may only read or export class data when they hold
  valid authorization for the action and object within scope.
risk_ids: ["RISK-LEARNER-ACCESS-01"]
applicability:
  service: "Learning Platform API"
  environments: ["production"]
  assets: ["learner-records", "export-jobs", "exported-files"]
  paths: ["web-api", "mobile-api", "export-worker", "file-download"]
framework_mappings:
  - source: "Internal security control framework"
    requirement: "APP-AUTHORIZATION"
  - source: "Application verification standard selected by organization"
    requirement: "Mapped exact reference to be verified against version"
control_type: ["preventive", "detective"]
implementation:
  - "Server-side object authorization"
  - "Scope bound to background jobs and file downloads"
  - "Audit event for sensitive export"
owners:
  business_risk_owner: "Learning Platform Product Owner"
  technical_control_owner: "Backend Engineering"
  evidence_owner: "QA / Platform"
  reviewer: "Security Assurance"
assessment:
  expected:
    - "Unauthorized cross-class requests are denied"
    - "Denied requests do not create exposed files or jobs"
    - "Relevant audit records can be verified"
  methods:
    - "Positive and negative integration tests"
    - "Review production build and configuration mapping"
    - "Validate worker and storage side effects"
  frequency: "When authorization changes and by risk-based review"
  triggers: ["New endpoint", "Role change", "Export architecture change"]
evidence:
  - "Versioned test result with actor and class fixtures"
  - "Deployment record and runtime configuration"
  - "Job/file trace and audit log"
result: "Pending actual assessment"
residual_risk: "Determined after reviewing evidence"
~~~

**Do not use illustrative control IDs in place of verifying official sources.** When mapping to an external standard, record the version, actual clause/control ID, and internal rationale explaining how the control supports that requirement.

### 9.3. Why Are IDs and Versions Necessary?

If generic names like “access control” are used, teams can interpret them differently and produce duplicate reports. Stable IDs and versions help identify:

- Which control statement a test result belongs to.
- Which system applies which baseline version.
- Which control a finding affects and whether it has been retested.
- When a source framework changes versions, which mappings must be updated.
- Whether leadership is viewing **the same definition** across reporting periods.

Do not conflate **source framework version**, **internal baseline version**, **implementation version**, and **evidence period**. They can change at different times.

## 10. Mapping Control Frameworks: Do Once, Use for Many Purposes

### 10.1. Why Is Mapping Hard?

Frameworks can describe the same topic at **different levels of abstraction**.

For example, “manage identities and credentials” may be a high-level outcome, while another catalog splits it into account management, authentication, authorization, review, and revocation. An application requirement must also verify permissions **per object**, which cannot be assumed protected solely by SSO.

Thus, mapping is not always **one-to-one or strictly equivalent**.

### 10.2. Sample Mapping Table

| Internal Objective | Reference Source | Implemented Control | Mapping Limitations | Evidence |
|---|---|---|---|---|
| Manage privileged access | Selected governance framework & IAM catalog | IAM approval, least privilege, access reviews | Must separate human accounts and workloads | IAM export, approvals, negative tests |
| Protect class-scoped data access | Application source & access-control requirements | Object-level authorization in Java service | SSO/MFA does not replace business authorization | Authz tests, deploy mapping |
| Detect anomalous activity | Detection/monitoring outcomes | Audit events, rules, alert triage | Having a SIEM does not prove coverage | Synthetic events, logs, tickets |
| Recover services | Resilience/recovery outcomes | Backups and restore runbook | Backup success does not prove restore | Restore test, RPO/RTO check |
| Third-party governance | Supplier risk outcomes | Supplier tiering, due diligence, contract controls | Vendor evidence excludes customer-side config | Supplier records, reviews, tests |

### 10.3. Mapping Quality

Each mapping should record:

- Applicable source and version.
- Mapping purpose: execution support, compliance, reporting, or audit.
- Relationship type: **direct, partially supporting, aggregated from multiple controls, non-equivalent**.
- Scope and uncovered portions.
- Reviewer and review date.
- Evidence to verify mapping substance when needed.

If a clause in a source catalog requires something the internal control does not yet satisfy, do not mark it “fully mapped” merely because titles look similar.

### 10.4. Avoiding “Compliance by Spreadsheet”

A spreadsheet may show 100% of rows linked to an internal control, yet that only shows **mapping coverage**, not **control effectiveness**. Distinguish:

1. Which control is the requirement mapped to?
2. Is the control properly designed?
3. Where is the control implemented, and does it cover the scope?
4. Did the control operate properly during the period?
5. Is the evidence sufficient for the claim?
6. What residual risks and findings remain?

## 11. From Framework to Testable Security Requirements

A framework usually describes broad direction. For engineering execution, requirements must translate into **concrete behavior**.

### 11.1. How to Write Requirements

A requirement should specify:

- **Actor/asset:** who interacts with the data or action?
- **Security invariant:** what must hold true?
- **Enforcement point:** service, API, IdP, worker, cloud, procedure?
- **Scope:** user, tenant, environment, period.
- **Expected result:** allowed behavior and denied behavior.
- **Monitoring/exception:** what happens if the control fails or an exception is needed?
- **Testability:** specific tests and evidence sources.

**Insufficient requirement:** “The application must perform secure authorization.”

**More verifiable requirement:**

> When an instructor requests to view or export learner data, the system must determine authorization for the **exact class and action** on the server side; all unauthorized access paths must be denied without creating out-of-scope export files or jobs; sensitive operations must leave an audit trail per policy.

### 11.2. End-to-End Verification

An authorization control at the API controller does not automatically protect **queues, export workers, object storage, and download URLs**. Threat models and data flows are needed to place verification conditions at every trust boundary. That is why control catalogs and application threat modeling **complement**, rather than replace, each other.

### 11.3. Criteria Go Beyond “Enabled”

For a logging control, “log enabled = true” is insufficient. You may need:

- Key event sources in scope are recorded.
- Logs contain necessary details for investigation without exposing excessive secrets/PII.
- Ingestion and alerting pipelines work, backed by appropriate synthetic tests.
- Modification/deletion permissions and retention are controlled.
- An owner receives and triages alerts when they fire.
- When logging fails, health checks and response procedures exist.

This allows a **detection** control objective to be tested by behavior rather than tool presence.

## 12. Control Testing and Layers of Effectiveness

### 12.1. Three Layers to Distinguish

| Layer | Question | Evidence | Cannot Conclude In Place Of |
|---|---|---|---|
| **Design effectiveness** | Is the control designed to mitigate the right risk without bypassing critical paths? | Architecture review, threat model, control design | Does not prove implementation |
| **Implementation effectiveness** | Does the control exist and apply properly on the current system? | Runtime config, code, policy, build-linked tests | Does not guarantee continuous operation across a period |
| **Operating effectiveness** | Did the control operate consistently per criteria during the assessment period? | History, transaction samples, access reviews, logs/alerts, periodic tests | Cannot extrapolate outside tested scope/period |

For example, a policy requiring MFA is design/governance evidence. An IdP MFA screenshot is point-in-time configuration evidence. To conclude all production admin accounts were protected throughout the quarter, you must verify the **population**, access paths, policy history, and exceptions.

### 12.2. Selecting Test Methods

- **Inspection:** examine policies, configurations, source code, approval records, or data flows.
- **Interview:** ask owners how they understand and perform the procedure; corroborate with other evidence for key claims.
- **Observation:** watch the control operating.
- **Technical testing:** negative/positive tests, config probes, restore drills, alert tests.
- **Sampling:** inspect a population using a defined method; avoid arbitrary extrapolation.
- **Automated assessment:** CI/CD, policy-as-code, cloud control monitoring, IAM diffs.
- **Independent review:** someone not directly operating the control evaluates evidence within an assigned scope.

A passing test tool does not mean the control passes if **the tool cannot see assets, scan permissions are missing, tests are skipped, or the execution environment does not match production**.

### 12.3. Assessment Results Must Be Clear

Four basic statuses can be used:

- **Pass:** criteria are satisfied within scope/period, with sufficient and suitable evidence.
- **Fail:** a deviation has been demonstrated.
- **Insufficient evidence:** there is no basis to conclude pass/fail at the required quality.
- **Not applicable:** there is justification that the control is irrelevant in the defined scope.

An **accepted exception** is a separate governance status, and does not automatically turn a failing control into a pass. Internal labels must align with the applicable audit program; do not use the word “compliant” more broadly than the evidence scope.

## 13. Evidence for a Control Framework

A control framework only has assurance value when each critical control has an **evidence contract**: a description of the evidence required to support a conclusion.

### 13.1. Quality Criteria

| Attribute | Verification Question | Common Mistake |
|---|---|---|
| **Relevance** | Which exact control/claim does the evidence prove? | Using a dependency scanner to conclude business authorization passes |
| **Scope/completeness** | Are all assets, users, environments, and paths in the population included? | Pulling IAM only from one cloud account |
| **Freshness/period** | Does the evidence reflect the right timestamp/period of assessment? | Old screenshot reused after multiple changes |
| **Provenance** | Are source, tool, creator, timestamp, and version clear? | A file “final-audit.pdf” with unknown origin |
| **Integrity** | Can unauthorized modification be detected / verified against the original? | Manually edited sheets with no audit trail |
| **Accuracy/reliability** | Was data collected completely, and did tools run on the right scope? | Scanner misses untagged assets |
| **Representativeness** | Is the sample representative of the conclusion being drawn? | Picking a few clean tickets to prove all changes |
| **Repeatability/independence** | Can others re-verify, with appropriate conflict-of-interest separation? | Control author independently declaring pass |

**Lack of evidence does not mean a control definitely failed**, nor can that gap be used to conclude safety. Evidence gaps require an owner and action.

### 13.2. Sample Evidence Catalog

| Control | Design Evidence | Implementation Evidence | Operating Evidence |
|---|---|---|---|
| IAM privileged access | IAM policy and permission model | Runtime roles, MFA/SSO config | Access reviews, grants/revokes, bypass checks |
| Secure CI/CD | Release security standard | Pipeline rules, artifact mapping | Per-release build/test/approval records |
| App authorization | Object authorization requirement, threat model | Code and API/worker implementation | Integration/negative tests, logs, incident reviews |
| Detection | Monitoring use cases, alert criteria | Rules and pipeline config | Synthetic events, alert triage, health checks |
| Recovery | BIA, RPO/RTO, DR design | Backups/config, restore permissions | Restore drills and integrity verification |
| Supplier risk | Vendor policy, due diligence criteria | Contracts, shared responsibility, tenant config | Assessments, change notices, incidents, remediation |

Do not force one evidence format onto every control. A policy can be evaluated by approval/version and execution, whereas authorization requires **behavior in real requests or contextualized tests**.

### 13.3. Key Evidence Metadata

At minimum, record control ID, claim, asset/environment, timestamp, period, evidence source, method, tool/version, owner, expected/actual, exceptions, reviewer, and links to risks/findings. For CI/CD tests, add **commit, build, artifact, and deployment mapping**. For incident logs, separate preservation/chain-of-custody procedures may apply.

Evidence containing PII, tokens, network configs, or attack details requires appropriate **classification, access restriction, and retention**. Gathering evidence must not create another widely shared sensitive data store.

### 13.4. Do Not Extrapolate From Certifications

An independent certification or report can support a claim within the **stated scope and period**, but does not automatically prove controls on the customer's side are configured properly. For instance, a SaaS provider's assurance report does not prove the customer enabled MFA for its tenant, granted minimal OAuth scopes, or disabled old accounts.

## 14. Control Owner, Risk Owner, and Assessor

### 14.1. Program Roles

| Role | Responsibility |
|---|---|
| **Executive / governance body** | Approves strategy, risk appetite, resources, and oversight |
| **CISO / GRC** | Selects/coordinates framework, baseline, policies, criteria, assessments, and reporting |
| **Business / risk owner** | Determines business impact, treatment options, and decisions within authority |
| **Control owner** | Designs, implements/operates, records status, and remediates deviations |
| **Engineering / Platform / Ops** | Implements controls in apps, infrastructure, pipelines, and operational procedures |
| **Evidence producer** | Collects artifacts, ensures metadata, provenance, and traceability |
| **Assessor / Security assurance** | Verifies evidence quality and concludes control status against criteria |
| **Internal audit** | Conducts independent assessment per assigned plan and scope |
| **Legal / Compliance / Privacy** | Clarifies applicable obligations and related requirements |
| **Vendor owner and supplier** | Defines responsibilities and evidence in third-party relationships |

One individual may hold multiple roles in a small company, provided the **assessment's level of independence** is openly disclosed. The person directly operating a control should not default to being their own independent auditor.

### 14.2. Simplified RACI Example

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | CISO/GRC | Control owner | Risk owner | Assessor | Internal audit |
|---|---|---|---|---|---|
| Select/tailor internal baseline | A/R per delegation | C | C | C | I |
| Implement technical controls | C | A/R | I | C | I |
| Collect evidence and self-check | C | A/R | I | C | I |
| Perform assigned assurance assessment | A or C per structure | C | I | R or A/R | I |
| Decide treatment/acceptance of residual risk | C, recommend | C | A/R | C | I |
| Independent internal audit | C | C | I | C | A/R |

This table is **illustrative**, not a mandatory RACI model. The organization must define clear approval authority and an escalation path when critical controls fail or risk exceeds appetite.

## 15. Case Study: Framework for a Java Online Learning Platform

### 15.1. Context

A learning platform has:

- Web/mobile frontend for learners and instructors.
- Java backend handling login, classes, submissions, grades, and teacher permissions.
- PostgreSQL storing learning data and object storage storing files.
- Cloud IAM and CI/CD deploying to production.
- Queue/worker generating report files.
- APIs integrating email and learning analytics providers.
- Operations dashboards, logging system, and backups.

Leadership asks: **“Can we prove that the most important security risks are under control?”**

A framework helps translate that question into **control domains** with owners and tests. Yet you must start from assets/data flows and risk scenarios, not just buying tools.

### 15.2. Critical Objectives and Risks

| Objective | Risk Scenario | Consequence |
|---|---|---|
| Only authorized individuals view learner data | API or worker bypasses class-based permissions | Information disclosure and loss of trust |
| Grades and learning records are not altered without authorization | Flawed workflow or privilege escalation | Loss of data integrity |
| Production admin access is controlled | Leaked token, over-privileged account, missing appropriate MFA | Operational takeover or data extraction |
| Anomalous activity is detected | Missing logs/alerts or disabled rules | Inability to recognize and investigate incidents in time |
| System recovers upon disruption | Unusable backups, missing decryption keys | Data loss, disruption of learning operations |
| No data sent to vendors beyond purpose | Overly broad API key, lack of data minimization | Data exposure and related obligations |
| Release artifacts come from trusted sources | Dependency or pipeline tampering | Unwanted code execution in production |

### 15.3. Condensed Control Baseline Design

| Control ID | Domain | Control and Criteria | Owner | Evidence |
|---|---|---|---|---|
| CTRL-APP-01 | Application security | Server-side object authorization across all learner data paths; deny unauthorized access with no side effects | Backend | Negative tests, worker/file trace, deploy proof |
| CTRL-IAM-01 | Identity/access | Privileged access has owner, approval, appropriate auth, and reviews | Platform/IAM | Permission export, access reviews, login tests |
| CTRL-SDLC-01 | Secure delivery | Releases pass approved checks with traceable artifacts | Engineering/DevOps | CI results, approvals, artifact/deploy records |
| CTRL-LOG-01 | Detection | Sensitive events are logged and detection pipeline remains operational | SecOps | Log health, synthetic alerts, tickets |
| CTRL-DATA-01 | Data protection | Vendors receive only scoped data, with retention and access limits | Data/Backend + vendor owner | Data flow, payload tests, IAM scope, contract |
| CTRL-DR-01 | Recovery | Data/state recovery meets approved targets | Operations/DBA | Restore tests, integrity, RTO/RPO |
| CTRL-CHG-01 | Change management | Production changes have owner and approval or valid emergency exception | Platform/DevOps | Change history, deployment reconciliation |

This is an **illustrative baseline**, not a complete mandatory control set for every platform. Each control still needs scope, risk rating, frequency, secondary owners, failure conditions, and handling procedures.

### 15.4. Deep Dive Into the Authorization Control

**Risk:** an instructor with a valid account submits a request to export another class's data.

**Requirement:** allow reading/exporting data only for classes the actor is authorized for, across all API, worker, and download paths.

**Design:** backend authorization from a trusted permission source, export jobs bound to actor/scope, private storage, protected download paths.

**Implementation:** authorization code checks, deployment config, worker permissions, and storage aligned with the release version.

**Tests:** authorized access succeeds, out-of-class access is denied; changing permissions or mis-scoping jobs does not leak files; verify DB/queue/storage postconditions.

**Evidence:** endpoint inventory, test results with build/version and actor/class fixtures, job/file traces, runtime IAM/config, logs, deployment records.

**Assurance claim:** conclusions can be made for the tested production export paths within the stated period/version; out-of-scope paths must be documented separately.

### 15.5. Control Implementation Reflected in Java Code

The following example illustrates one server-side measure; it is not complete production code:

~~~java
public ExportJobId createExport(
        AuthenticatedUser actor,
        long classId) {

    if (!authorization.canExportClass(
            actor.userId(), classId)) {
        throw new AccessDeniedException("Export not permitted");
    }

    // Export jobs, workers, and download paths must also preserve scope.
    return exportService.scheduleForAuthorizedScope(
            actor.userId(), classId);
}
~~~

A rule in a framework can lead to the requirement and tests above. Yet this snippet does not prove **authorization in workers and storage**, nor does it address concurrent transactions, permission revocation, service account privileges, or logging. Hence frameworks do not replace threat modeling and end-to-end testing.

### 15.6. When a Control Fails

Suppose testing shows the endpoint returns 403, yet the worker still generates the export file for another class. That is an **evidenced control failure**, not “authorization exists so pass.” Procedure:

1. Record the finding with actor, request, job trace, file reference, and impact.
2. Assess risk and restrict functionality or remediate by priority.
3. Assign backend/worker owner to fix the root cause.
4. Add negative tests for side effects and similar paths.
5. Deploy the fix through the security gate.
6. Retest against the in-scope artifact/environment.
7. Re-evaluate residual risk, update the control record and assurance claim.

Do not close a finding simply because a pull request was merged or a ticket moved to “Done”.

## 16. Shared Controls and Vendors

In cloud systems, many controls are shared among the **service consumer, platform provider, and internal teams**.

For a cloud managed database, for example:

- The cloud provider operates certain physical and platform measures per contract.
- The platform team configures networking, access policies, backup options, and monitoring under customer responsibility.
- The app team checks endpoint permissions and workload permissions accessing the DB.
- The risk owner is accountable for data risk and treatment decisions within authority.
- Security assurance evaluates evidence and uncovered gaps.

### 16.1. Inherited Controls Do Not Mean Skipping Verification

When relying on an inherited/shared control, the control register should document:

- Which provider or team performs which part?
- Scope and period of the vendor report / internal evidence.
- Clauses on responsibility, changes, and incident notification.
- Which parts the consumer must configure or monitor.
- Risk if the provider control fails or lacks evidence.
- Options to replace, isolate, recover, or disengage integration.

A provider's ISO certification or SOC 2 report can support an assessment within the **report's scope**, yet does not prove our own IAM, data, and APIs are configured properly. When a provider changes services or subprocessors, responsibilities and mappings must be reviewed.

## 17. Change Control and Continuous Assurance

Frameworks tend to be approved periodically, whereas code, cloud configuration, IAM, and data flows change rapidly. Therefore, connect the control register to **triggers and living evidence**.

### 17.1. Lifecycle Assessment Cadence

| Stage | Required Actions | Evidence / Outputs |
|---|---|---|
| Product & data definition | Select risk scenarios and initial control baseline | Asset inventory, threat model, risk assessment |
| Design | Define security requirements, owners, testability | Architecture review, control design |
| Development | Implement controls, test behavior | Code review, integration/security tests |
| CI/CD & release | Verify changes, artifacts, and relevant gates | Build results, approvals, deploy mapping |
| Operations | Observe logs, IAM, drift, vulnerabilities, incidents | Telemetry, access reviews, config evidence |
| Recovery / drills | Test response and recovery | IR/DR drills, restore reports, lessons learned |
| Audit & risk review | Reconcile effectiveness, findings, exceptions | Assessment, residual risk, decision records |
| Upon major changes | Revisit applicability, mappings, criteria, and evidence | Delta assessment, control/test updates |

**Continuous** does not mean assessing every control every minute. Frequency should depend on risk, rate of change, and automation feasibility. Policy reviews can be periodic; policy-as-code can run per release; DR drills run on an appropriate schedule/trigger.

### 17.2. Triggers Requiring Internal Control Framework Updates

- Adding sensitive data, tenants, or new user groups.
- Changing IAM provider, authorization mechanism, gateway, API, or network architecture.
- Changing cloud model, vendors, subprocessors, or storage regions.
- New threats, CVEs affecting critical components, or observed exploitation.
- A control failure or incident proving assumptions no longer hold.
- New contractual/legal requirements or changes in risk appetite.
- Source framework version updates altering mapping content.
- Overdue findings, expired exceptions, or failed restore tests.

When a trigger occurs, assess **affected controls/claims**; you do not need to redo the entire program if most areas are unchanged, nor should you continue relying on invalidated evidence.

## 18. Managing Findings, Exceptions, and Residual Risk

### 18.1. A Control Failure Does Not Automatically Equal “Unacceptable Risk”, Yet Must Be Assessed

A failed control may create major risk or be mitigated by another control. The right process is not hiding failures, but:

1. Identify the **failed criteria and scope**.
2. Assess the risk scenario and business impact.
3. Verify whether other controls truly reduce the risk path.
4. Assign a remediation owner and deadline.
5. Propose feature restrictions or compensating controls if needed.
6. Submit residual risk and options to the authorized decision-maker.
7. Retest after changes and update the conclusion.

**Risk acceptance** is a governance decision on residual risk, and does not turn a failed test into a pass. If a mandatory legal/contractual criterion is unmet, internal approval does not waive that obligation.

### 18.2. What Should an Exception Include?

A good exception record includes **requirement/control ID**, source and version, scope, reason for deviation, current risk, evidence, compensating controls, requester, approval authority, expiration date, monitoring, reassessment triggers, and remediation plan.

For example, a legacy environment may not directly support MFA. The organization can evaluate access via a gateway with strong authentication and monitoring while planning replacement. However, you must check whether direct access paths bypass the gateway and whether such an exception is permitted under applicable obligations.

### 18.3. Control Status vs. Risk Status Are Not the Same

| Control Assessment | Risk Treatment | Explanation |
|---|---|---|
| Pass within scope | Residual risk may still exist | A control meeting criteria does not eliminate all threats |
| Fail | Mitigation required | Has finding and action; cannot be reported as passing |
| Insufficient evidence | Investigate/gather evidence | Cannot arbitrarily rate risk as low |
| Fail with valid exception | Risk conditionally accepted | Deviation stays recorded, monitored, and reviewed |
| Justified Not Applicable | Not counted as implemented coverage | Must be reviewed if scope changes |

## 19. Measuring the Control Framework Program

### 19.1. Useful Metrics

| Metric | Meaning | What Can Distort It |
|---|---|---|
| % critical assets with control owner | Clarity of accountability | Having an owner's name does not prove the control runs well |
| % controls mapped to risks and requirements | Traceability | Title-only mapping may be wrong |
| % critical controls with valid evidence | Assurance coverage | Stale or mis-scoped evidence inflates numbers |
| % controls pass / fail / insufficient by risk level | Real status | Many minor controls can mask one critical failure |
| Overdue high findings count | Deviation handling capability | Closing tickets without retesting artificially lowers count |
| % remediations retested and passing | Remediation quality | Staging-only tests may not suffice for production claims |
| % releases with security gates and artifact mapping | Release process assurance | Gates can be bypassed or tests skipped |
| Share of inherited controls with clear responsibility | Shared responsibility coverage | Vendor reports do not cover customer configs |
| Overdue / repeatedly renewed exceptions | Control debt | Few exceptions might simply mean under-reporting deviations |
| Time to handle control failures | Response capability | Measures only detected events |

### 19.2. Do Not Collapse Everything Into “% Compliant”

A dashboard reporting “98% controls passed” requires qualifiers:

- Which controls are in the denominator; was applicability evaluated?
- Is it weighted by **risk/criticality**?
- Does “pass” mean policy, implementation, or operating effectiveness?
- Is evidence within period and properly scoped?
- Were “not assessed” or “insufficient evidence” treated as pass?
- Do two failed controls sit on a critical system and form an attack path?
- Does the program include appropriate assessor independence from owners?

Do not turn the count of passing controls into a probability that the system is secure. One failed authorization control on the learner API can matter far more than dozens of minor administrative controls passing.

### 19.3. Reporting to Leadership

A useful report states **critical security objectives, scope, risk-weighted control status, finding trends, what cannot yet be proven, residual risk, and decisions needed from leadership**. Attach links to source records for verification while protecting sensitive details.

## 20. Common Pitfalls When Adopting a Framework

### “Choosing a famous framework makes the system secure”

Incorrect. Frameworks guide control organization; actual design, configuration, code, operations, and testing reveal true effectiveness.

### “Implementing every control in the catalog is enough”

Not always sensible. Organizations must tailor by scope, risk, obligations, and shared responsibility; business-specific requirements not detailed in the catalog may also need to be added.

### “Mapping a control to a requirement means the requirement is met”

Mapping is a design relationship. Control implementation, evidence, scope, and operating effectiveness must still be checked.

### “Having a certificate means zero vulnerabilities”

Certifications have specific scopes, timestamps, and criteria. They do not prove every new endpoint, dependency, or configuration is secure.

### “Frameworks are only Security/GRC's job”

Controls are typically operated by business, engineering, platform, operations, HR, and vendors. Without real owners, frameworks become static documents.

### “MFA solves all access risks”

MFA supports identity authentication, but does not replace object-level authorization, least privilege, access reviews, or service account monitoring.

### “Passing scanner results mean all controls work”

Scanners detect only the classes of issues and assets they examine. Business logic flaws, permissions, emergency procedures, recovery, and third parties may remain uncovered.

### “No alerts means detection works well”

The system might fail to detect due to missing logs, faulty rules, or broken ingestion pipelines. Health checks, synthetic tests, and real investigation reviews are required.

### “Sampling a few passing tickets proves every change was approved”

Population, sampling method, change types, and generalizability must be defined. Emergency/manual changes often require special attention.

### “Control failed, but risk owner accepted it, so we can mark Pass”

Accepting risk does not alter evidence of control failure. Record exceptions/accepted risks separately, continue monitoring, and retest as required.

### “Frameworks only need updating during audit season”

Code, cloud, IAM, data, and threats change continuously. Internal frameworks need appropriate reassessment triggers.

### “One framework applies identically to every vendor and system”

Data, permissions, dependency levels, and obligations vary; shared responsibility and tiering must reflect reality.

## 21. Building a Control Framework Program From Scratch

A roadmap can be split into six steps. This is a **reference sequence**, not a mandatory project with fixed durations.

### Step 1 — Define Scope, Objectives, and Risk Owners

List critical services, environments, data, third parties, and operations. Gather business objectives, risk scenarios, obligations, risk appetite, and authorized decision-makers.

**Outputs:** minimal asset/data-flow inventory, risk scenarios, owner list, and program purpose.

### Step 2 — Select Framework Sources and Tailoring Approach

Evaluate frameworks against needs and system types. Document versions, requirement sources, scope, mandatory clauses, N/A criteria, and approval authorities.

**Outputs:** framework adoption decision, mapping approach, and applicability rules.

### Step 3 — Establish Baseline and Control Register

Translate objectives into control statements with IDs, scope, owners, criteria, evidence types, and frequency. Consolidate similar requirements while preserving meaningful differences.

**Outputs:** approved baseline, control register, RACI, and major gaps.

### Step 4 — Implement and Test on Priority Assets

Start with IAM, data authorization, backup/restore, secure deployment, logging/detection, and vendor risk if those represent critical system risk paths. Assess design first, then implementation/testing.

**Outputs:** technical controls, procedures, test plans, and implementation evidence.

### Step 5 — Collect Evidence and Form Assurance Conclusions

Automate reliable sources, store metadata, review quality and pass/fail/insufficient/N/A statuses. Link findings to owners, due dates, and retests.

**Outputs:** evidence catalog, assessment records, risk register, and executive report.

### Step 6 — Maintain Through Changes and Improve

Integrate triggers from CI/CD, IAM, change management, vulnerability management, incidents, and audits. Review framework mappings/versions, baselines, N/A decisions, and effectiveness upon change.

**Outputs:** continuous assurance cadence, trend metrics, closed-loop remediation, and revised risk decisions.

## 22. Practical Exercises

### Exercise A — Distinguish Framework, Standard, and Control

An internal document states: “Per the security framework, all admin accounts must have MFA.” The Platform team provides a screenshot showing the MFA toggle enabled on the IdP and marks “control passed.”

Answer:

1. Which parts are the security objective, requirement, and control implementation?
2. Does the screenshot support **design**, **implementation**, or **operating effectiveness**?
3. What do you need to know about the admin population, login paths, break-glass accounts, and non-IdP accounts?
4. What evidence is needed to conclude across the whole period?
5. Which situations require logging a finding or evidence gap instead of Pass?

**Hint:** The list of privileged accounts and in-scope login paths must be reconciled against authoritative sources. One screenshot is insufficient for an entire period or for systems not using that same IdP.

### Exercise B — Tailoring a Framework for Two Services

There are two systems: (A) a production API managing learner grades and (B) an internal chart-generation app processing no real data by design. Create a table for five control objectives: authorization, logging, backup, vulnerability management, change management.

For each control:

- Determine applicability and rationale.
- Specify data to verify before marking N/A.
- Assign owner and testing level.
- State illustrative evidence.
- Note triggers requiring decision review.

**Hint:** If B starts receiving learner data or connecting to production, prior assessments may no longer be valid.

### Exercise C — Mapping Without Equating

The organization uses a general governance framework, an IAM catalog, and application verification criteria. A manager claims “we already have SSO and MFA, so all authorization requirements pass.”

Build a three-layer mapping:

1. Organization-level access governance objective.
2. IAM authentication and privileged access control.
3. Application object-level authorization control for the learner data API.

Explain why one control can support but **not replace** another. Design a negative test for an instructor of class 42 attempting to export class 43's data.

### Exercise D — From Finding to Residual Risk

A security test finds a worker still generates out-of-scope data files after the controller returns 403. Backend fixes the bug and closes the ticket. The CISO asks if the control can be marked Pass.

Write a procedure:

- Describe the finding, attack path, impact, and owner.
- Propose fixes and end-to-end tests, including side effects.
- Identify the build and environment to verify.
- Build an evidence plan with expected/actual, job/file trace, deploy record.
- Conclude Pass, Fail, or Insufficient evidence for each case.
- Update residual risk, risk owner decision, and next review date.

**Hint:** Ticket Done is a work status; it does not replace retest evidence.

### Exercise E — Choosing a Framework by Objective

An online learning startup has limited security staff, and enterprise customers begin requesting evidence on IAM, secure SDLC, backup, and vendor handling. Propose **how to choose framework/reference sources** based on:

- Governance goals, system types, and customer obligations.
- The type of control catalog needed by engineering teams.
- How to avoid multiple duplicate checklists.
- Minimal control register and evidence catalog.
- A risk-based three-phase rollout plan.
- Limitations of vendor certifications or self-attestations.

Choosing many frameworks is unnecessary. What must be demonstrated is an approach covering risks and requirements, with owners, criteria, and verification mechanisms.

## 23. Checklist for Evaluating Control Framework Usage

An organization can use this checklist to see whether its program operates substantively. **Checking all boxes is not evidence that all controls pass.**

- [ ] Business objectives, assets, and risk scenarios have been identified.
- [ ] Source frameworks, purpose, versions, and applicability scope are documented.
- [ ] Legal/contractual obligations and other requirement sources are identified.
- [ ] A method exists to select, tailor, supplement, and justify N/A approvals.
- [ ] An approved baseline and control register exist with IDs, owners, scope, and mappings.
- [ ] Control statements describe verifiable outcomes, not just tool names.
- [ ] Control objectives and implementations are clearly distinguished.
- [ ] A traceability matrix risk → requirement → control → test → evidence exists.
- [ ] Control owners, evidence owners, assessors, and risk decision authorities are defined.
- [ ] Shared/inherited controls and vendor responsibilities are identified.
- [ ] Test plans cover design, implementation, and operating effectiveness.
- [ ] Evidence has appropriate provenance, scope, period, integrity, and coverage.
- [ ] Statuses Pass/Fail/Insufficient/N/A and exceptions are clearly defined.
- [ ] Findings have owners, deadlines, remediation, and retests before closing per criteria.
- [ ] Risk acceptance does not mask control failures or mandatory obligations.
- [ ] Monitoring, change triggers, and risk-based reassessment schedules exist.
- [ ] Executive reporting reflects residual risk and evidence limitations.
- [ ] The program has improvement mechanisms when audits, incidents, or new framework versions occur.

## 24. Key Takeaways

- **A control framework is a structure organizing security objectives and control measures**, helping an organization manage security risk consistently.
- A framework **is not synonymous** with a security policy, standard, catalog, checklist, tool, or certification; each plays a distinct role.
- No single framework fits every organization: you must **select and tailor based on assets, risks, obligations, authority, and resources**.
- A substantive control requires **objective, scope, owner, implementation, criteria, tests, evidence, and reassessment triggers**.
- Distinguish **design, implementation, and operating effectiveness**; evidence at one layer does not prove the others.
- **Multi-framework mapping** aids traceability; it does not prove requirements are identical or controls pass.
- **Findings, exceptions, and residual risk** must be governed honestly, with remediation/retests and authorized approvers.
- In security assurance, a framework creates value only when turned into a living chain: **risk → requirement → control → test/evidence → assessment → decision → continuous improvement**.
