# RACI Matrix in Security Assurance: Delineating Roles and Responsibilities

## 1. Why Does Security Assurance Need a RACI Matrix?

A security program may define clear objectives, deploy security controls, run tests, and produce audit reports, yet still fail if nobody holds ultimate accountability when a risk surfaces. For example, engineering assumes security approves production releases; security assumes the product owner must accept residual risk; QA reports a bug without knowing who holds authority to halt a release.

A **RACI matrix** defines who **executes**, who holds **ultimate accountability**, who must be **consulted**, and who needs to be **informed** for each activity or decision. RACI turns promises like “security is a shared responsibility” into concrete accountability with clear decision-makers, completion evidence, and escalation paths.

In the **Roles and Responsibilities** chapter of the **SECURITY_SECURITY_ASSURANCE** module, RACI serves the overarching learning goal: **building an evidence-based approach to assess whether systems meet security objectives**, spanning risk analysis, requirements, security control design and operation, testing, audits, and finding remediation. RACI assignments must support a continuous security assurance loop in development and operations, rather than sitting as a static name table inside a project doc.

**After this lesson, learners will be able to:**

1. Accurately distinguish the four letters R, A, C, I and spot common misuses.
2. Design a RACI matrix for the security assurance workflow, from risk governance through testing, finding resolution, and leadership review.
3. Delineate risk owners, control implementers, verifiers, and approvers; avoid conflicts of interest.
4. Tie responsibilities to acceptance criteria and concrete evidence so activities are auditable.
5. Handle exceptions, organizational changes, outsourcing, and risks exceeding delegated authority.

## 2. Understanding R, A, C, I Properly

| Letter | Full Term | Practical Meaning | Verification Question |
| --- | --- | --- | --- |
| **R** | **Responsible** | Person or team directly performing the work, producing the assigned deliverable or evidence. | Who actually analyzes, designs, implements, tests, or remediates? |
| **A** | **Accountable** | Entity bearing ultimate accountability for the outcome of **an activity/decision**, holding sign-off or decision authority within delegated scope. | Who must answer if the outcome is wrong or incomplete? |
| **C** | **Consulted** | Party with domain expertise or relevant stakes asked for input **before** finalizing a decision or key step; two-way communication. | Who must weigh in beforehand because their input could change the decision? |
| **I** | **Informed** | Party needing timely updates on progress, changes, or outcomes; primarily one-way communication. | Who needs to know the outcome to carry out their duties? |

### 2.1. Distinguishing Responsible from Accountable

For instance, an engineer fixes an API authorization bug (**R**), while the engineering lead is accountable for ensuring the solution was implemented and meets team commitments (**A**). Security may be consulted on design (**C**); the product owner is informed of progress (**I**) if business decisions were already settled.

In a **different activity**, the product owner may be **A** for deciding to accept residual risk and authorize release within authority, while the engineering lead is **R** for preparing rollout options and release conditions. Being A for *implementation* does not automatically grant the engineering lead authority to *accept business risk*.

This lesson applies these RACI design rules:

- **Every row has exactly one A** to avoid ambiguity over ultimate accountability; if two units both want to be A, split the task into two decisions with clear outputs.
- **Every row has at least one R** so execution is assured. Multiple R's are fine when work truly requires collaboration.
- **A and R may sit in the same role** (written `A/R`) for small tasks; for high-risk tasks, evaluate separating execution from approval/verification.
- **A must hold matching authority** over decisions and resources; never assign A merely because someone is easiest to reach.
- **Include C and I only where needed**; consulting everyone at every step creates bottlenecks without adding assurance.

These principles are design conventions keeping matrices controllable. Organizations may adopt variants, provided meanings, approval rules, and escalation paths are explicitly defined.

### 2.2. RACI Is Not RBAC or an Org Chart

**RACI is a responsibility matrix for processes and decisions.** **RBAC (Role-Based Access Control)** is a technical permission model inside applications or infrastructure.

Marking an engineer **R** for verifying production configuration does not mean they automatically gain read access to all customer data. Conversely, holding technical admin rights in IAM does not make someone **A** for risks caused by the system. Actual granted permissions must respect access policies, least privilege, and segregation of duties.

Similarly, RACI records **functional roles** for stability across staff changes. Each role still must map to **real reachable individuals or groups**, especially during after-hours incidents.

## 3. Defining Scope and Roles Before Building the Table

Suppose an enterprise operates a **multi-tenant HR SaaS platform** with APIs, a database, file exports, audit logs, and backups. Core requirements include:

- **Confidentiality:** tenant A users cannot view tenant B records; salary fields appear only to authorized users.
- **Integrity:** payroll bank account edits require proper permissions and approval workflows.
- **Availability:** critical services need recovery levels approved from business needs.
- **Traceability:** sensitive edits or accesses require reliable investigation evidence, without logs creating new data leaks.

In this context, we use seven **functional roles** (actual company titles may vary):

| Abbreviation | Role | Authority and Primary Scope |
| --- | --- | --- |
| **LD** | Authorized Leadership / Executive Management | Approves risk appetite, direction, resources, and exceptions escalated beyond product scope. |
| **PO** | Product Owner / Business Risk Owner | Owns business objectives, customer impact, and risk treatment decisions within delegated scope. |
| **SEC** | Security Lead / Security-GRC Function | Establishes methods, supports risk assessments, security requirements, reconciles controls with evidence, and aggregates findings. |
| **ENG** | Engineering Lead and Development Team | Designs, implements, and maintains application controls; holds technical accountability for changes. |
| **QA** | Security Testing / QA (independent from code authoring where appropriate) | Designs, executes, retests test cases, and stores behavioral verification evidence. |
| **OPS** | SRE / SOC / Operations | Operates monitoring, infrastructure, runtime configs, incidents, backups, and recovery drills. |
| **AUD** | Internal Audit or Independent Assessment Function | Evaluates against scope, criteria, and evidence; issues findings and tracks recommendations per audit mandate. |

**Note:** these are illustrative roles for learning, not a mandatory staffing chart. In small organizations, one person may hold several functions yet must **offset conflicts of interest with independent checks or approvals**. For example, the same person writing code and self-verifying closure of a critical flaw without another review is an assurance weakness.

Before assigning RACI, clarify **process boundaries**: requirements review, threat modeling, control design, development, testing, release approval, operational monitoring, audit, remediation, and governance review. A matrix is useful only if rows state **activities or decisions with inspectable outputs**, rather than overly broad phrases like “manage system security.”

## 4. Sample RACI Matrix for the Security Assurance Lifecycle

In this table:

- `A/R` means the same role holds ultimate accountability and directly executes; that still counts as **one A**.
- `—` means no mandatory RACI assignment in that activity; other notifications may flow via general workflows.
- “Risks within product authority” and “exceptions exceeding authority” are split into **two rows** to clarify decision tiers.

| Activity / Decision | LD | PO | SEC | ENG | QA | OPS | AUD |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **01. Approve risk appetite and acceptance thresholds** | **A** | C | **R** | I | I | C | I |
| **02. Inventory assets, classify data** | I | **A** | C | **R** | I | R | I |
| **03. Threat modeling, risk scenario assessment** | I | **A** | **R** | R | C | C | I |
| **04. Approve testable security requirements** | I | **A** | **R** | C | C | C | I |
| **05. Design security controls and map requirements** | I | C | **R** | **A** | C | R | I |
| **06. Implement application and infrastructure controls** | I | I | C | **A/R** | C | R | I |
| **07. Design/run security tests per requirements** | I | I | C | R | **A/R** | C | I |
| **08. Reconcile evidence, log findings** | I | C | **A** | C | **R** | R | I |
| **09. Decide risk treatment within product authority** | C | **A** | **R** | R | C | C | I |
| **10. Remediate discovered control defects** | I | I | C | **A/R** | C | R | I |
| **11. Retest and technically verify remediation** | I | I | C | R | **A/R** | C | I |
| **12. Release decision within delegated authority** | I | **A** | C | **R** | C | C | I |
| **13. Monitor controls and daily operational response** | I | I | C | R | I | **A/R** | I |
| **14. Conduct planned independent audit** | I | C | C | C | C | C | **A/R** |
| **15. Governance review, adjust priorities/resources** | **A** | **R** | **R** | C | C | C | C |
| **16. Decide exceptions exceeding product authority** | **A** | **R** | **R** | C | C | C | I |

### 4.1. How to Read Key Rows

**Row 03 – Threat modeling and risk assessment:** PO is A because they own business impact within product scope; SEC and ENG are R because they jointly craft scenarios, check data paths, weaknesses, and existing controls. QA and OPS advise on testable cases and operational threats. Concrete scoring and specific risk owners must live in the **risk register**, not merely inferred from RACI.

**Rows 05 and 06 – Control design and implementation:** ENG is A for technical outputs; SEC supplies or checks security requirements, OPS handles infra/runtime parts. This assignment does not grant ENG authority to accept residual business risk.

**Rows 07 and 11 – Testing and retesting:** QA is A/R for test activity quality and outputs; ENG supplies fixes, technical data, and helps reproduce. **QA verifying behavior** does not equate to **PO accepting risk** or **LD approving exceptions**.

**Row 08 – Logging findings:** SEC is A for finding record quality and assurance evaluation status; QA/OPS supply evidence or verify. Never close a finding simply because someone moved a ticket to “Done.”

**Row 12 – Release:** PO decides based on evidence, risk level, and authority; ENG prepares the release and rollout plan. If a mandatory obligation is breached or risk exceeds thresholds, **escalation must trigger** rather than treating PO's A as license to bypass all limits.

**Row 14 – Audit:** AUD is A/R for executing the audit and issuing audit conclusions, maintaining needed independence from evaluated controls. That **does not** shift operational or risk ownership from the organization onto the auditor.

### 4.2. No Single “Standard” RACI Fits Every Company Verbatim

The matrix above is a **learning proposal**. One company may place control design A under security architecture, or test A under an independent test lead; other product teams may separate data owner and risk owner. What is mandatory for governance is **explicitly defining authority and accountability**, not copying letters verbatim from an example.

If a row looks like it needs two A's across two governance levels, split the decisions. For example, “approve deployment” and “accept above-threshold exception” require two distinct criteria and decision-makers. When co-approvals exist by policy, express that rule **outside** RACI via clear approval workflows rather than putting two A's in one row.

## 5. Connecting RACI to Security Assurance Evidence

RACI defines **who** is accountable; assurance also asks **what was proven, how, and on which deployment**. Each key activity should have an “output contract” covering acceptance criteria and evidence:

| Activity | Minimum Output | Completion Evidence / Criteria | Accountable Decision-Maker per RACI |
| --- | --- | --- | --- |
| Inventory & classification | Asset list, owners, sensitivity, and data flows | Timestamped/versioned inventory; critical assets reconciled against live systems | PO (A), ENG/OPS (R) |
| Risk assessment | Risk register: assets, scenarios, impact, likelihood, existing controls | Assumptions, confidence level, evidence, and risk owner per risk | PO (A), SEC/ENG (R) |
| Security requirements | Measurable requirements list linked to risks | Pass/fail criteria, applicable APIs/data flows, approver | PO (A), SEC (R) |
| Control design / implementation | Design, policies, code, configs, reviewed changes | Trace requirements to commit/IaC and environment; least-privilege reviews | ENG (A), ENG/OPS (R) |
| Testing | Test cases, test data, pass/fail results | Report tied to build, timestamp, environment; negative role/tenant cases | QA (A/R) |
| Finding evaluation | Finding ID, severity, impact, treatment direction | Safe reproduction evidence; linked risk/requirement/control | SEC (A), QA/OPS (R) |
| Remediation & retest | Patch and verification results | Original failing test passes, regression checked, deployment verified | ENG (A for fix), QA (A for retest) |
| Release / risk decision | Approval record/minutes, exceptions if any | Test results, open findings, residual risk, decision authority, and conditions | PO or LD per decision tier (A) |
| Audit / governance review | Audit report, decision minutes, actions | Evaluation criteria, evidence refs, approvers, executors, due dates, closure checks | AUD or respective LD (A) |

### 5.1. A Concrete Traceability Chain

Consider the requirement “Tenant A users must not view tenant B records”:

```mermaid
flowchart TD
    R["Risk R-01: cross-tenant record exposure"] --> REQ["Requirement SEC-REQ-01: per-resource authorization"]
    REQ --> C["Control: API filters tenant and checks object permissions"]
    C --> T["Test: tenant A token requests tenant B record"]
    T --> E["Evidence: CI report, build, masked response"]
    E --> D{"Test passed?"}
    D -->|"Pass"| G["QA verifies; PO uses result in release decision"]
    D -->|"Fail"| F["SEC logs finding; ENG fixes; QA retests"]
    F --> T
```

At each step, RACI answers different questions: **SEC** prepares requirements and reconciles evidence, **ENG** implements controls, **QA** executes and verifies test cases, and **PO** decides within authority after reviewing residual risk. Without decision authority at the final step, the evidence chain does not yield an accountable governance conclusion.

### 5.2. Metadata to Capture in Evidence Records

- **Linked requirements and risks:** `requirement_id`, `risk_id`, `control_id`.
- **Actors and accountability:** R/A roles mapped to real people/teams at execution time.
- **Verification context:** commit/build, environment, config, test tenants, timestamp.
- **Outputs:** expected result, actual result, uncovered scope, findings if any.
- **Approval / verification:** authorized role, timestamp, decision, and closure evidence.
- **Safety:** never include live tokens, passwords, keys, or full personal data in reports, tickets, or logs.

Sample record binding accountability to an activity, **not an IAM system permission config**:

```yaml
activity_id: SEC-ACT-TEST-017
title: "Authorization testing for profile export API"
scope: "Multi-tenant SaaS /exports API"
requirement_refs:
  - SEC-REQ-01
risk_refs:
  - R-01
raci:
  accountable_role: QA
  responsible_roles:
    - QA
    - ENG
  consulted_roles:
    - SEC
    - OPS
  informed_roles:
    - PO
acceptance_criteria:
  - "Tenant A token cannot read tenant B data"
  - "Responses and logs do not leak other tenants' content"
evidence_required:
  - "Test report bound to build, environment, timestamp"
  - "Negative test results and valid user cases"
status: "Pending verification"
```

This record lets ticketing or test management tools trace accountability. In real use, capture **named individuals**, due dates, and evidence links inside access-controlled tools; listing role names without real contacts stalls handovers.

## 6. Real-World Scenario: BOLA Bug in a Data Export Endpoint

A new release lets HR download staff profile lists as CSV. QA uses a tenant A token and calls the export endpoint for tenant B data by swapping the ID. The server returns tenant B's data. This is **Broken Object-Level Authorization (BOLA)**: data is exposed due to missing per-resource permission checks.

### 6.1. Assignment per Decision

| Step and Desired Output | R | A | C | I |
| --- | --- | --- | --- | --- |
| **1. Log finding** with synthetic data and reproduction evidence | QA | SEC | ENG, OPS | PO |
| **2. Assess impact, risk level, and blast radius** | SEC, ENG | PO | OPS, QA | LD when exceeding threshold |
| **3. Decide temporary export restriction** within product scope | ENG, OPS | PO | SEC, QA | LD as needed |
| **4. Fix backend tenant/authorization check** | ENG, OPS | Engineering lead (ENG) | SEC, QA | PO |
| **5. Retest across tenants, roles, and other export paths** | QA, ENG | QA lead (QA) | SEC, OPS | PO |
| **6. Evaluate release conditions** post-retest and address residual risk | ENG | PO | SEC, QA, OPS | LD |
| **7. Approve exception if risk exceeds PO authority** | PO, SEC | LD | ENG, QA, OPS | Stakeholders per policy |

In this scenario table, “Engineering lead” and “QA lead” clarify who acts as **A** inside ENG/QA; in live use, specify named incumbents. Step 7 **never permits** legitimizing non-compliance with mandatory obligations; if authority or conditions are missing, escalate/restrict or halt the feature.

### 6.2. Verifiable Execution Sequence

1. **QA reproduces safely:** use two test tenants, capture masked request/response, timestamp, and build; never put real customer records into tickets.
2. **SEC normalizes finding:** link to authorization requirement, severity, affected path; check whether similar read paths share the flaw.
3. **PO with SEC, ENG assesses threat:** estimate potentially exposed tenants, exploitability, permission scope, and signs of live exploitation. If incident indicators appear, activate incident response immediately.
4. **PO decides exposure reduction:** may temporarily disable exports, restrict scope via admin controls, or apply another verified control; set fix deadline.
5. **ENG fixes root cause:** derive tenant and permissions from verified identity context; enforce object checks in backend across all read and export paths.
6. **QA verifies:** test wrong tenant, missing permissions, field-level data, error outputs, list APIs, files, and regressions; store evidence by deployed build.
7. **SEC updates assurance conclusion:** reconcile test results against requirements, note residual risk; **PO** decides release within authority and **LD** handles escalations if required.

Without predefined roles, QA might assume logging a ticket finishes their duty; ENG might patch one endpoint while missing another; PO might not know a feature is leaking data. RACI ensures every step has a lead, action, and completion criteria.

### 6.3. Decision Authority and Independence

Important boundaries:

- **ENG confirms implementation** without unilaterally accepting residual business risk if un-delegated.
- **QA verifies the fix** based on tests, without deciding releases or exceptions on PO's behalf.
- **SEC challenges risk levels and evidence adequacy**, able to require escalation per policy; advisory teams do not automatically become owners of all risks.
- **AUD issues independent audit conclusions** per mandate, never acting as author and self-auditor of controls they built.
- **LD makes decisions exceeding product authority**; emergency procedures must identify backups/delegates when LD is unavailable to avoid leaving risks unaddressed.

## 7. Building a RACI Matrix for Your Own System

### Step 1: Select Processes and Outputs

Define traceable stages, e.g., data classification, threat modeling, security requirements, control design, code/IaC review, testing, approvals, operations, audits, finding remediation, recovery drills, and governance reviews. Write each row at the granularity of **one task/decision with an output**.

Instead of writing “Manage security” (too broad), write “approve requirement C-01 for data export API,” “run cross-tenant access tests prior to release,” or “decide residual risk acceptance for finding F-07.”

### Step 2: Establish Authorized Individuals as A

Cross-check charters, business objectives, risk accountability, and decision authority. If A lacks authority to allocate resources, accept risk, or approve releases, change A or define escalation paths. Never use RACI to invent powers outside existing policies.

### Step 3: Assign Capable R's

Verify whether R individuals/teams have skills, tooling, right access, and capacity within deadlines. A role marked R without access to test data or needed environments creates “assigned on paper, undone in practice.”

### Step 4: Designate C and I by Real Need

Identify who needs to provide expertise **before** decisions (C) and who needs results **after** decisions (I). For releases, SEC and QA are typically C since they can alter risk posture; operations may be both C pre-deploy and R for rollout. Do not mark the entire organization as C.

### Step 5: Verify Segregation of Duties and Handoffs

Inspect where implementer, risk acceptor, and verifier collapse into one person. When staff constraints prevent full separation, add peer reviews, reproducible verification evidence, higher-tier approval, or independent evaluation for material risks.

### Step 6: Stress-Test Matrix Against Real Workflows

Run a tabletop simulation: “A critical flaw surfaces right before launch—who logs it, who pauses/limits the feature, who fixes, who verifies, who approves?” If people must look outside the table to identify the primary decision-maker, adjust the RACI row or escalation path.

### Step 7: Approve, Communicate, and Maintain

Authorized leadership approves the RACI version; link it to ticketing workflows, incident playbooks, test plans, audit schedules, and decision registers. Include **effective date, matrix owner, review schedule, and change log**. Update upon org changes, new vendors, added systems, shifted risk tiers, or when an incident exposes accountability gaps.

## 8. Combining RACI with Continuous Development and Operations

### 8.1. During Requirements and Design

PO defines business impact and owns objectives; SEC turns risks into testable requirements; ENG selects architecture and controls; QA advises on behavioral testing; OPS challenges operability. Outputs must store **risk ID → requirement ID → control ID** and approvers so future edits never break traceability.

### 8.2. In Pull Requests and Pipelines

RACI for a security change can map to workflow gates:

- Engineer **R** creates the commit and describes addressed security requirements.
- Engineering lead or authorized reviewer per process is **A** for implementation quality.
- QA/Security testing is **A/R** for test-plan verification, consulting SEC on novel scenarios.
- PO is **A** for release decisions within authority, based on test evidence and residual risks.

CI/CD supplies automated reports and alerts, yet a “green check” never replaces authorized risk acceptance for exceptions. Likewise, code reviewers do not automatically assume the product owner's full release accountability.

### 8.3. During On-Call Operations and Incident Response

For active security incidents, designate an **incident commander** or response lead per IR workflow, containment/remediation executors, and required business decision-makers. General RACI matrices can point to **incident playbooks**; playbooks must specify after-hours backups, escalation contacts, authority to isolate systems/revoke keys, and evidence preservation.

Peacetime RACI must never slow emergency containment. If procedures pre-authorize on-call teams to throttle a component to stop spread, that authority must be documented and exercised immediately within approved conditions while notifying risk owners.

### 8.4. With External Vendors

Service contracts do not transfer all security governance duties to vendors. Example:

| Task | Service Owner | Vendor | Security / GRC |
| --- | :---: | :---: | :---: |
| Define security requirements for data sent to vendor | **A** | C | **R** |
| Implement committed controls inside vendor's service | **A** for assuring contract fulfillment | **R** | C |
| Collect / evaluate evidence vendor meets requirements | **A** | **R** supplies evidence | **R** evaluates |
| Decide residual risk treatment within delegated scope | **A** | C | **R** |

This table describes **customer-side accountability for assurance and contract oversight**. The vendor remains obligated for activities or duties defined by contract; RACI notation should not replace legal liability clauses. When detailing a vendor's internal duties, build a separate matrix scoped to them.

## 9. Quality Checks and Common RACI Pitfalls

### 9.1. Quick Quality Audit Questions

| Check | Sign of a Good Matrix | Sign Needing Fixes |
| --- | --- | --- |
| **Count of A's** | Every row has exactly one sufficiently authorized A. | Missing A or multiple A's obscuring who decides. |
| **Presence of R** | At least one R with clear capacity and output. | Only A and I's; nobody executes the work. |
| **Task granularity** | Every row has completion criteria / output. | Generic rows like “security” or “operations.” |
| **Approval boundaries** | Separates engineering, verification, release, and risk acceptance. | Fixer self-accepts risk or releases out of authority. |
| **Consulted / Informed** | C/I have specific rationale and timing. | Every role is C, or impacted teams stay uninformed. |
| **Independence & SoD** | Verifiers are suitably independent from producers when needed. | Implementer self-declares major risk closed without tests. |
| **Feasibility** | Roles map to named owners, backups, access, and resources. | Functional titles lack real contacts or needed privileges. |
| **Evidence** | Links requirements, controls, tests, evidence, and verifiers. | Lists roles without knowing whether goals were met. |
| **Change & escalation** | Versioned, approved, with review triggers and escalation. | RACI becomes obsolete as soon as teams or systems shift. |

### 9.2. Missing A Scenario

Example assignment: “Retest authorization bug: ENG=R, QA=R, SEC=C, PO=I” lacks an **A**. If tests fail to run or prove unreliable, teams can shift blame. Designate the QA lead as A for the **verification activity**, define passing test criteria, and specify the release approver in a separate decision activity.

### 9.3. Multiple A's Scenario

Example: “Close finding and approve release: SEC=A, ENG=A, PO=A.” Three decisions are conflated:

1. **ENG** is A for fix quality and deployment.
2. **QA or designated verifier** is A for retesting and technical evidence.
3. **PO or higher authority** is A for release/risk acceptance decisions.

SEC may be A for managing the finding record and concluding whether control evidence suffices per GRC workflows. Splitting rows by **output and decision authority** prevents “everyone approves” while nobody is truly accountable.

### 9.4. Unempowered A Scenario

A QA lead is assigned A for “accepting customer data exposure risk.” While QA understands test results, they may lack authority to accept business, contractual, or legal impacts. Move A to the delegated risk owner and define higher-tier approvers above thresholds; QA stays A for test quality and C on test-informed decisions.

### 9.5. Paper-Only RACI Scenario

A matrix sits on a wiki while tickets lack owners, pipelines lack verifiers, and nobody tracks overdue findings. Fix by embedding RACI into live tooling: `owner`/`approver`/`verifier` ticket fields, pre-release gates, risk review cadences, and escalation paths.

## 10. Measuring RACI Effectiveness

Do not measure just “% of rows with all four letters filled.” Assignment quality must be substantiated by operational outcomes:

| Suggested Metric | Illustrative Measurement | Interpretation and Limits |
| --- | --- | --- |
| **Findings with valid owners** | Open findings with valid R and A / total open findings | Does not measure fix quality; cross-check overdue status and retests. |
| **Risk decisions at right authority** | Decisions approved at proper tier / total in-scope decisions | Must check for unrecorded or bypassed decisions. |
| **Verified remediation closures** | Due actions with approved retest evidence / total due actions | Never count “merged” as sufficient evidence. |
| **Escalation turnaround** | Time from threshold breach to receipt and decision by authority | Never optimize speed by skipping needed assessment. |
| **Accountability on change** | Material org/system changes updating RACI / total in-scope changes | Inspect real system changes rather than counting announcements. |
| **Recurring handoff failures** | Repeat issues caused by “unclear owner/contact” | Requires root-cause analysis; cannot conclude from ticket counts alone. |

Each metric must document **denominator, data source, review period, owner, and limitations**. If finding closure rates jump solely via status flips without retests, that is superficial metric inflation rather than improved security assurance.

## 11. Applied Exercise: Building RACI for a Payment Platform

A payment platform is launching a feature to update beneficiary bank accounts. Participating teams include risk leadership, product owner, security, backend, QA, SRE, and internal audit. System requirements: unauthorized users cannot modify payout accounts, all edits require audit logs, and release decisions must weigh open security findings.

Testers uncover three issues:

- A customer support role can call the account-update API despite lacking authorization.
- The update job emits audit logs without recording the executing principal's identity.
- The database disaster recovery playbook is newly drafted but untested.

**Tasks:**

1. List activities from requirements definition, threat modeling, implementation, testing, release, operations, through audit. Each activity must have an inspectable output.
2. Build a RACI matrix with at least seven roles and ten activities; each row has exactly one A and at least one R. Explain any A/R combinations.
3. Specify who is **A for fixing the API**, **A for retesting**, **A for the release decision**, and **A for accepting above-threshold risk**, and why these decisions must stay separate.
4. Draft three work records linking `risk_id`, `requirement_id`, R/A roles, completion criteria, required evidence, and verifier.
5. Simulate the day before launch: QA reports failing tests, ENG wants to ship, PO wants to hold the timeline commitment. Apply the matrix to state who decides, escalation thresholds, and risk-reduction options.
6. Suppose logging is outsourced to a vendor: specify which tasks the vendor holds R for and which assurance duties stay with the organization.
7. Identify post-release events requiring matrix updates, such as lead changes, added services, or altered provisioning workflows.

**Self-assessment criteria:** someone outside the project can immediately identify who executes, who is ultimately accountable, who is consulted, and who is informed per activity; when bugs arise, authorized decision-makers, retest evidence, and concrete escalation paths exist. RACI must achieve real security goals rather than merely filling table cells.

## 12. Self-Check Questions

**1. Can one RACI row have two Responsible parties?**  
Yes. Multiple R's can co-produce an output, yet subtasks must be clearly split to prevent gaps. There should be exactly one A per this lesson's design rules to hold ultimate accountability for the outcome.

**2. Can one person be marked A/R?**  
Yes, when the same person both executes and holds ultimate accountability. For sensitive tasks, consider segregation of duties or independent verification.

**3. If QA is A for running tests, can QA accept all risks and approve releases?**  
No. Test activity A applies only to test quality/outputs. Risk acceptance and release decisions are distinct activities belonging to delegated authorities.

**4. RACI assigns OPS=R for recovery; does that prove the system is recoverable?**  
No. Approved recovery targets and drill evidence under suitable conditions are needed. RACI states who executes and accounts for testing.

**5. Can RACI replace IAM/RBAC permissions?**  
No. RACI governs process accountability; IAM/RBAC enforces technical access rights. Ensure both align without conflating them.

**6. If a vendor performs most technical work, does the organization lose security governance responsibility?**  
No. Vendor contractual duties must be specified separately; the organization must still designate who owns compliance assessment, evidence review, and internal risk.

**7. When must RACI be updated?**  
Upon org changes, authority shifts, new systems, new vendors, altered workflows, shifted risk tiers, or when incidents/audits reveal unclear accountability. Version updates and communicate changes to stakeholders.

## 13. Key Takeaways

**A RACI matrix converts roles and responsibilities into concrete accountability:** R executes, A bears ultimate accountability for the activity/decision, C is consulted beforehand as needed, and I is informed. A good RACI reflects actual authority, ensures every output has an executor and accountable owner, and separates technical, verification, and risk-acceptance decisions.

In **SECURITY_SECURITY_ASSURANCE**, RACI proves its worth when every risk and requirement has an owner, every control has an implementer, every test/audit has a verifier, every finding has a remediator, and every residual risk decision sits at the right leadership tier. Connecting RACI to **evidence, completion criteria, escalation workflows, and continuous reviews** is what enables an organization to evaluate whether systems truly meet security objectives.
