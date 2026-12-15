# Control Owner in Control Frameworks and Security Assurance

## 1. Who Is a Control Owner?

A **control owner** is an individual or **organization-designated role accountable** for a **security control** within a defined scope: ensuring the control has clear objectives and requirements, is implemented by the right party, is operated/maintained, has someone addressing failures, and has **evidence** for assessors to verify.

In the **Control framework** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the challenge is not merely listing controls from a standard. An assurance program must explain a traceable chain:

> **Security objective → risk → requirement → control → control owner → control activity → assessment → evidence → finding/remediation → residual risk decision.**

The control owner is the link ensuring a control **does not become an ownerless line in a compliance spreadsheet**. For example:

- For a Java/Spring Boot `grade-service`, who is accountable that **per-class and per-record grade-editing permissions** are enforced across every API path, including batch imports?
- For an IdP-backed login system, who owns the **MFA for admin accounts** control, even when the IdP is vendor-operated?
- For CI/CD, who maintains the rule blocking over-privileged manifest deploys, handles bypassed rules, and supplies evidence?
- When an audit discovers logs dropped grade-edit events, who is accountable for **fixing the control**, who **evaluates evidence**, and who can **accept risk** if fixes take time?

**Core point:** The control owner **is not necessarily the person who directly writes code, runs scripts, operates tools, or audits their own work**. The organization must define what the owner is accountable for, what operators/implementers execute, and what assessors verify.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish the control owner from risk owner, system owner, process owner, implementer, operator, assessor, and auditor.
2. Assign suitable ownership for manual, automated, shared, inherited, and third-party controls.
3. Design control records, RACI matrices, effectiveness criteria, check schedules, and required evidence.
4. Handle ownership transitions, control failures, exceptions, remediation, and risk evaluations.
5. Apply principles to real-world Java/Spring Boot, IAM, CI/CD, and operational scenarios.
6. Run a **continuous security assurance** program with clear accountability and bounded conclusions.

## 2. Why Does a Control Framework Need Owners?

A **control framework** is a structure for identifying, organizing, managing, and evaluating controls to meet organizational goals. A framework may draw from sources like **NIST SP 800-53, ISO/IEC 27001/27002, CIS Controls, NIST CSF, OWASP ASVS**, or an internal risk-based control set. Each source has **different purposes, granularity, and assessment methods**; never assume every entry across sources maps to an identical control with the same owner.

A framework listing controls **without assigning accountability** easily causes:

| Gap | Consequence | Ownership Question to Clarify |
|---|---|---|
| “The security team owns everything.” | Security writes policies yet cannot operate product teams' systems. | Who **actually** has authority to implement and maintain the control? |
| “The cloud provider already did it.” | Customer-side tenant, IAM, data, and integration settings get missed. | Which controls belong to the provider; which remain ours? |
| “The control is in the docs.” | No tests check actual effectiveness. | Who provides evidence and who assesses it? |
| “The script runs daily.” | Script fails or is disabled with no one responding. | Who owns results, sensor health, and escalation? |
| “Findings belong to whoever ran the scan.” | Nobody owns root-cause remediation or deadlines. | Who fixes the control, who approves, and who retests? |
| “Everyone is an owner.” | When failure happens, no one holds final accountability. | Who is **accountable** in the locked scope? |

Multiple people may help implement one control. Still, within a **specific operational scope and control record**, one **single accountable point of contact** must be designated under governance rules. For controls shared across systems, split into **framework control owner** and **service-level control owner**; never burden one person with every aspect without granting needed authority.

### An Owner Is Not a “Zero-Risk Guarantor”

A fully owned control can still be FAIL, NOT VERIFIED, or leave residual risk. The owner must **clarify real status, drive remediation, and report honestly**, rather than assuming authority to self-declare PASS or accept all risks.

## 3. Distinguishing Easily Confused Roles

| Role | Typical Responsibility | Do Not Infer |
|---|---|---|
| **Control owner** | Accountable that the control meets objectives, has executors, is monitored, and produces suitable evidence in scope. | Does not necessarily write code, run every test, or accept risk alone. |
| **Control operator** | Executes recurring activities: access reviews, alert triage, jobs, key rotations. | Operators do not automatically hold authority to waive standards. |
| **Control implementer** | Builds/configures technology or processes implementing the control. | Finishing code does not prove operating effectiveness. |
| **Control designer / standard owner** | Defines requirements, designs, and multi-system application patterns. | Generic design does not replace ownership in each live environment. |
| **Risk owner** | Manages specific risk, chooses/proposes treatments, accepts risk **within authority**. | Risk-acceptance authority does not stem automatically from control roles. |
| **Asset/system/service owner** | Accountable for asset/system and service levels; assigns needed controls. | May double as control owner if recorded explicitly, though not identical everywhere. |
| **Process/business owner** | Owns the business process and outcomes needing protection. | Does not necessarily hold rights to edit cloud IAM, code, or policy engines. |
| **Third-party owner** | Manages vendor relationships, requests evidence, handles dependencies. | Cannot assume provider controls pass merely due to a contract. |
| **Evidence custodian** | Manages storage, versions, permissions, and lifecycle of evidence. | Storing evidence does not mean judging it sufficient or control passing. |
| **Security assessor / GRC** | Designs or performs assessments, analyzes evidence, reports findings, uncertainty, and conclusion bounds. | Assessors do not fix all system bugs themselves. |
| **Internal auditor / independent reviewer** | Evaluates independently within assigned scope, method, and standard. | Should not audit controls they directly operate when independence applies. |
| **Release/incident authority** | Approves releases or commands incident response under delegated authority. | Does not replace risk acceptance or verification conclusions. |

**Combined roles can be valid** in small organizations, yet conflicts of interest must be controlled: someone designing/operating a high-risk control should not be the **sole self-certifier** of its effectiveness when independent review is required.

### Example: Why “Risk Owner = Control Owner” Can Be Wrong

In an online exam system, the **risk owner** may be the exam program lead who bears the business impact of data loss. The **backup/restore control owner** may be Platform/SRE, who designs, maintains, and tests recovery capabilities. The risk owner sets **target RTO/RPO and acceptable risk**, while the control owner ensures backup/restore procedures can meet them and reports deviations. Both collaborate without identical duties.

## 4. Three Layers of Ownership in a Control Framework

In multi-service organizations, one requirement is typically carried out across **multiple accountability layers**:

| Layer | Typical Owner | What They Are Accountable For | Example |
|---|---|---|---|
| **Framework/policy level** | Security governance or standard owner | Defining control objectives, minimum baselines, applicability reviews, evidence rules, and exception handling. | “Every sensitive data write must enforce appropriate authorization.” |
| **Shared platform / common control level** | IAM/Platform/SRE owner | Maintaining shared controls consumed across systems; providing platform-scope effectiveness evidence. | IdP, cloud logging, secrets management, ingress policies. |
| **System/service level** | Service/product/engineering control owner | Applying controls to the specific system, handling consumer-side duties, proving no bypasses. | `grade-service` checking permissions per record and teacher assignment. |

Never collapse all three layers into one line “owner: Security team.” Security governance may **own the standard** without operating endpoints. A platform team may **own the IdP** without knowing every custom account-recovery flow written inside an app.

### Two Valid Assignment Models

**Model 1 – One control record per service:** `CTRL-GRADE-AUTHZ` owned by the backend service owner, referencing the shared authorization standard. Simple when service boundaries are clear.

**Model 2 – Common control and consumer inheritance:** `CTRL-IDP-MFA-CORE` operated by the IAM owner; `CTRL-GRADE-ADMIN-MFA-INTEGRATION` owned by the `grade-service` owner to ensure admin flows actually enforce MFA with no bypasses. Both control records link together. Ideal when many systems inherit the same shared service.

Either model must **separate source controls from inheritance conditions**, never reusing platform/provider evidence to claim unverified custom configurations pass.

## 5. Scoping and Principles for Choosing a Control Owner

Picking an owner purely from an org chart is not enough. Assess **control authority, accountability, and evidence-generation capability**.

### Questions to Decide Ownership

1. **What does the control protect?** Which assets, security objectives, risk scenarios, and specific requirements?
2. **Where does it reside?** Backend code, IAM tenant, cloud account, pipeline, database, operations, or manual processes?
3. **Who holds change authority?** Which team can actually alter logic/config, roll out, and roll back?
4. **Who handles continuous operations?** Are on-call duties, alerting, and backup personnel covered during absences?
5. **Who owns data/evidence?** Which tools hold artifacts, and who can extract them safely?
6. **Who can handle deviations?** Can they assign fixes, escalate, and coordinate third parties?
7. **Is there a conflict of interest?** Is the assessor sufficiently independent for high-risk controls?
8. **Is it shared or standalone?** If shared, assign platform owners alongside owners of **consumer responsibilities**.

### Good Assignment Criteria

| Criterion | Good | Weak |
|---|---|---|
| **Identity** | Specific role and named individual/group with backups. | “Dev team” or “Security” with no clear point person. |
| **Scope** | Specifies service, tenant, region, control ID, lifecycle. | “All systems” without an inventory. |
| **Authority** | Can modify the control or direct those who can. | Owner has read-only dashboard access and cannot assign fixes. |
| **Resourcing** | Has review cadence, operational capacity, and escalation paths. | Owner's name added only before an upcoming audit. |
| **Evidence** | Knows required evidence, collection, storage, and freshness rules. | Ad-hoc screenshots missing versions/timestamps. |
| **Inheritance** | Distinguishes provider/platform portion from service obligations. | Assumes vendor certificate covers the entire control. |
| **Change** | Handover process when teams or architecture change. | Former owner left the company while records still say PASS. |

**Scoping principle:** **Multiple owners at different layers** can exist, yet **who holds final accountability for a specific control record** must be unmistakable. Avoid both extremes: “many owners so nobody owns it” and “one owner blamed for everything without authority.”

## 6. Linking Ownership to Risk Assessment and Control Frameworks

Owner assignment must stem from **control objectives**, not merely tool names.

```mermaid
flowchart TD
    A["Business asset / security objective"] --> B["Risk scenario + risk owner"]
    B --> C["Security requirement"]
    C --> D["Framework mapping / control objective"]
    D --> E["Control record + control owner"]
    E --> F["Implementer / operator / shared controls"]
    F --> G["Execution & evidence"]
    G --> H["Assessment by assessor"]
    H --> I{"Meets criteria?"}
    I -- "Yes" --> J["Decision in scope + monitoring"]
    I -- "No / unknown" --> K["Finding / uncertainty / treatment"]
    K --> E
    J --> L["Change triggers / periodic reassessment"]
    L --> B
```

### Traceability Example

| Link | Illustrative Record |
|---|---|
| **Objective** | `OBJ-GRADE-01`: only authorized individuals may edit exam grades. |
| **Risk** | `RISK-GRADE-01`: class A teacher alters class B's grades. |
| **Requirement** | `REQ-GRADE-01`: verify permissions by principal and target object prior to any write. |
| **Framework mapping** | Access Control group per NIST/ISO/ASVS as applicable; record **exact approved version and clause**. |
| **Implemented control** | `CTRL-GRADE-OBJECT-AUTHZ`: server-side backend policy. |
| **Owner** | `grade-service-control-owner` on backend team, with code/policy change authority. |
| **Operator** | Runtime `grade-service` enforces; SRE team monitors health/audits. |
| **Assessor** | Application security assessor authorized to design negative tests. |
| **Evidence** | Build R, role/class test matrix, DB assertions, route inventory. |
| **Decision** | PASS within tested scope; or finding and risk decision if gaps exist. |

A mapping line saying “meets NIST/ISO” **is not evidence**. Accountable leads must point to the exact control, requirement text in the **actually adopted version**, justified correspondence, and **verification checks** supporting the claim.

## 7. What Should a Control Record Store?

To make ownership actionable and auditable, maintain a **control inventory/register** with fields:

| Field Group | Minimum Contents | Purpose |
|---|---|---|
| **Identity** | Control ID, name, version, control family, framework references. | Traceability and change control. |
| **Objective/risk** | Security objective, requirement ID, risk scenario IDs. | Proves why the control is needed. |
| **Scope/applicability** | Asset, service, environment, region, tenant, user/operation, N/A rules. | Prevents over-scoped claims. |
| **Control design** | Triggers, trusted inputs, logic, actions, failure modes, frequency. | Evaluates design adequacy. |
| **Ownership** | Accountable control owner, operator/implementer, evidence custodian, assessor, risk owner. | Leaves no ownership gaps. |
| **Dependencies** | IAM, databases, providers, CI runners, logging, shared controls. | Identifies inherited risks and dependency bounds. |
| **Assessment** | Required checks, expected outcomes, sampling/coverage, assessment period. | Grounds PASS/FAIL/NOT VERIFIED conclusions. |
| **Evidence** | Access-controlled internal links, build/config, timestamp, method, reviewer, limitations. | Auditable verification. |
| **Finding/treatment** | Deviations, remediation owner, deadline, risk rating, retest, exceptions. | Tracks through evidenced closure. |
| **Lifecycle** | Effective date, review schedule, change triggers, version, owner handover. | Continuous assurance. |

### What Must a Control Owner “Commit” To?

Not an unprovable promise like “zero vulnerabilities ever.” Measurable commitments:

1. Maintain clear **control specifications** aligned with requirements and risk scope.
2. Ensure **staff and processes implement/operate** it; not necessarily doing everything personally.
3. Ensure **assessments run per cadence/triggers**, addressing missing or faulty evidence.
4. Receive **findings**, assign remediation, track deadlines, and coordinate retests.
5. **Escalate** when controls fail, affect users, or exceed delegated authority.
6. **Reassess** when APIs, roles, data, providers, baselines, or threat models change.
7. Enable assessors/auditors to perform **independent verification** as appropriate.

## 8. Manual, Automated, and Hybrid Controls: Owners Must Manage Differently

| Control Type | Example | Owner's Operational Responsibility | Key Evidence |
|---|---|---|---|
| **Manual preventive** | Manager approves admin privilege changes. | Define approvers, verification steps, SLAs, and emergency rules. | Approval records, sampled requests/reconciliations, access reviews. |
| **Automated preventive** | API denies unauthorized grade edits. | Ensure accurate policy, full entry-point coverage, no bypasses, test per change. | Code/config reviews, negative tests, DB assertions, build. |
| **Automated detective** | SIEM alerts on privilege escalation events. | Protect telemetry, detector versions, sensor health, alert routing. | Synthetic alert tests, alert delivery, triage evidence. |
| **Hybrid corrective** | SIEM opens ticket; SOC approves token revocation. | Define triggers, SLAs, authority, actions, and outcome verification. | Incident tickets, approvals, revocations, and retests. |
| **Automated recovery** | Restore/failover workflow runs when criteria are met. | Define RTO/RPO, backup sources, safe rollout, drills. | Restore tests, integrity reconciliation, failover timings. |
| **Third-party/shared** | SaaS IdP runs authentication; org configures MFA/roles. | Define contract boundaries, consumer-side checks, and provider evidence. | Scoped provider artifacts + tenant configs + integration tests. |

**An automated operator does not eliminate the need for a human owner.** When a SIEM rule runs 24/7, a human remains accountable if log pipelines stall, thresholds change, alerts fail to arrive, or false positives overwhelm triage.

### Depth of Accountability by Automation Type

- **Preventive inline:** inspect bypass paths and dependency-failure impact; latency and availability matter.
- **Detective:** check coverage, health, detection latency, and alert recipients.
- **Corrective/remediation:** check blast radius, bot privileges, idempotency, rollback, and approvals.
- **Manual:** check skills, consistency, execution records, backups, and segregation of duties.

Never apply one generic checklist “script running = PASS” across all types.

## 9. Lifecycle Roles for a Control

Control ownership is ongoing, not a one-time form entry.

| Phase | What Does the Control Owner Do? | Collaborators | Verifiable Outputs |
|---|---|---|---|
| **Design** | Understands risks, objectives, criteria, scope, and boundaries. | Risk owner, architect, standard owner, security. | Control specification and acceptance criteria. |
| **Implement** | Assigns implementers, checks quality, ensures right enforcement paths. | Engineering, SRE, IAM, third parties. | Code/config/IaC, architecture, test plans. |
| **Operate** | Monitors schedules, sensor health, permissions, and events. | Operators, SOC, platform. | Operational logs, review notes, evidence schedule. |
| **Assess** | Supports and supplies evidence; explains limitations/gaps. | Security assessors, GRC, audit. | Assessment outcomes with scope, methods, and evidence. |
| **Remediate** | Receives findings, assigns/prioritizes fixes, sets deadlines and retests. | Implementers, risk owner, release authority. | Remediation plans, retest evidence. |
| **Monitor** | Reviews drift, metrics, vulnerabilities, incidents, provider changes. | Operations, SOC, third-party owners. | Updated control register and reassessments. |
| **Retire/transfer** | Decommissions or replaces controls under governance, hands over ownership, preserves needed evidence. | System owner, standard owner, risk owner. | Decommission records, new owner confirmations. |

### Two Moments to Prevent “Paper Handovers”

**Before operations:** Development hands a control to SRE without runbooks, dashboards, SLAs, or operational permissions. Writing “SRE owner” in a spreadsheet **does not prove** SRE can operate the control. Require acceptance confirmation, docs, access, and handover sessions where appropriate.

**During architecture shifts:** A service migrates from local authentication to an IdP. The owner of local password hashing may no longer fit, yet the new controls for SSO token verification and tenant MFA still need owners. Never close the old control before evaluating the **completeness of replacement controls**.

## 10. Illustrative RACI for a Technical Control

**RACI**: **R** – Responsible (executes), **A** – Accountable (final accountability per authority), **C** – Consulted, **I** – Informed. This is an **illustrative** split; organizations must tailor it to actual authority.

| Activity | Control owner | Implementer/operator | Security assessor | Risk owner | Standard owner |
|---|:---:|:---:|:---:|:---:|:---:|
| Define scope, design service control | **A/R** | R | C | C | C |
| Set shared baseline/criteria | C | C | C | C | **A/R** |
| Implement code/config and self-check | **A** | **R** | C | I | I |
| Periodic operation, monitor control health | **A** | **R** | C | I | I |
| Design/run appropriate independent assessment | C | C | **A/R** | I | C |
| Remediate control/service findings | **A** | **R** | C | C | I |
| Accept residual risk if policy allows | C | C | C | **A/R** | C |
| Maintain framework mappings/control refs | C | I | R | C | **A** |
| Hand over owner on team change | **R** | C | C | C | **A** for catalog approval |

**Note:** on the “approve handover” row, the standard owner is **A** only if organizational governance grants that role. Often a system owner or service director approves handovers. **No single RACI fits all organizations.** For releases and incidents, include **release authority/incident commander** so control owners are not confused with release approvers or incident commanders.

### Defining Ownership When Multiple Teams Execute Together

Control `CTRL-AUDIT-01` requires recording and storing grade-change events:

- **Backend implementer** emits events with principal, object, action, outcome, timestamp.
- **Platform operator** runs queues, storage, retention, and viewing permissions.
- **SOC** defines detectors/alerts for anomalous behavior if within control scope.
- An **end-to-end audit flow control owner** is appointed per authority, alongside **sub-control owners** for event emission, transport, and retention.
- **Assessor** verifies from API action through stored event and retention, not merely reading a logger call in code.

When an end-to-end control spans layers, splitting into **sub-controls with distinct IDs and owners** can be clearer than cramming everything into one RACI cell.

## 11. Shared, Inherited Controls and Vendor Responsibilities

In frameworks, a control may be **inherited** from a platform or vendor; however, **inheritance is conditional**.

### IdP and MFA Example

| Control / Condition | Who Operates or Enforces? | Who Is Accountable for Organizational Verification? |
|---|---|---|
| Vendor operates IdP service per contract. | Provider. | Third-party owner coordinates provider assurance; IAM/security reviews scope. |
| Org tenant enforces MFA for admin groups. | IAM/platform team configures tenant policy. | IAM control owner proves policy, enrollment/coverage. |
| Spring Boot app verifies tokens, issuer/audience, and role mapping. | Application team. | App auth control owner provides tests/configs. |
| Legacy login or recovery flows do not bypass MFA. | Per architecture, IAM/IdP and app collaborate. | End-to-end authentication owner plus sub-control owners. |
| When admins leave, permissions and sessions revoke. | IAM/operator + app session owner. | Verify offboarding results within system scope. |

A SOC 2 report or ISO/IEC 27001 certificate **applies only within the document's scope/audit period**, and does not prove customer tenant MFA or app authorization. Inspect **complementary user entity controls (CUECs)** or customer-side duties stated in applicable reports.

### Shared Controls Ownership Matrix

| Item | Provider owner | Customer platform owner | Application owner | Evidence |
|---|---|---|---|---|
| IdP platform security in contract scope | Operates committed controls | Reviews provider assurances | Tracks integration impact | Scoped provider report with exceptions. |
| Tenant MFA policy | Supplies feature | Configures, maintains, checks policy | Verifies no app bypass paths | Tenant config + negative tests. |
| Token validation | Publishes protocols, keys/metadata | May operate shared gateway | Verifies signature/claims/audience per app | App/gateway tests, configs. |
| Access review | Provides logs/features per contract | Operates review workflow | Confirms business roles match users | Protected review records, user lists. |
| Provider incidents | Detects/notifies per commitments | Coordinates response and dependencies | Evaluates affected data and sessions | Incident timelines, actions/retests. |

**Internal ownership does not mean controlling the provider.** Owners must actively evaluate received evidence and manage **uncertainty**, never writing “provider handles it so PASS” without sufficient proof.

## 12. End-to-End Technical Example: Owner of Spring Boot Grade-Mutation Control

### 12.1. Scope, Risk, and Ownership

Suppose a learning platform runs `grade-service` with grade data in a database. Only assigned teachers may update grades in their own classes; students cannot edit grades. Paths include:

- `PATCH /api/grades/{gradeId}` – update a single grade.
- `POST /api/grades/import` – bulk import.
- An event consumer receiving approved grade adjustments from an internal system.

**Objective – `OBJ-GRADE-INTEGRITY`:** Exam grades cannot be altered without authorization; valid changes are traceable.

**Risk – `RISK-GRADE-BOLA`:** A class A teacher submits a class B record ID; backend checks `ROLE_TEACHER` yet lacks an object-level policy, modifying wrong data.

**Requirement – `REQ-GRADE-AUTHZ`:** All grade-write paths must evaluate the authenticated principal, role, and assignment relationship against the **actual record** before modifying state.

**Control – `CTRL-GRADE-AUTHZ`:** Server-side authorization checks across all write operations.

**Control owner:** Role `grade-service-security-control-owner`; **implementers:** backend team; **operator:** runtime service and platform team; **assessor:** application security; **risk owner:** designated exam-grade business risk owner.

### 12.2. Illustrative Java/Spring Boot Logic

```java
// Pseudocode: actor must come from server-side security context.
@Service
public class GradeMutationService {
    private final GradeRepository grades;
    private final GradeEditPolicy editPolicy;
    private final GradeAuditOutbox auditOutbox;

    @Transactional
    public void updateGrade(UUID gradeId, BigDecimal newScore,
                            VerifiedPrincipal actor) {
        Grade grade = grades.findByIdForUpdate(gradeId)
            .orElseThrow(() -> new NotFoundException("Grade not found"));

        // Authorize against the actual object and authenticated principal.
        if (!editPolicy.canEdit(actor, grade)) {
            throw new AccessDeniedException("Grade update not allowed");
        }

        grade.checkScoreIsValid(newScore);
        BigDecimal oldScore = grade.getScore();
        grade.setScore(newScore);
        grades.save(grade);

        // Outbox pattern in the same transaction for change events.
        auditOutbox.appendGradeChanged(
            actor.id(), gradeId, oldScore, newScore);
    }
}
```

This is **pseudocode with hypothetical types/interfaces**, not complete production code. It intentionally highlights **pre-write** checks and an outbox for change events. **Denied** events must be logged via an appropriate mechanism **outside transactions that roll back** if policy requires retaining denial audits; never assume calling a logger inside the same transaction before throwing an exception persists. For changed events, the outbox is reliable only with proper delivery, retry, idempotency, and queue monitoring. The **control owner** must ensure these assumptions are assessed.

Points not proven by code alone:

1. Is `VerifiedPrincipal` built from the server security context or trusted from request inputs?
2. Does `canEdit(...)` properly validate role, tenant, teacher assignment, exam state, and business delegation?
3. Do **import, batch, queue consumer, and admin override** paths enforce the same or equivalent policy?
4. Are there **TOCTOU/race conditions** when assignments or records change concurrently?
5. Could production configs, DB grants, or service account rights enable bypasses?
6. Do audits capture actor, object, action, and outcome while avoiding secrets/unneeded PII?
7. When policy lookup fails, does the service **never fail open** on sensitive operations?

### 12.3. Test and Evidence Matrix

| Test ID | Condition | Expected Outcome | Primary Accountable Role |
|---|---|---|---|
| `TC-GRADE-01` | Assigned teacher updates grade in own class. | Succeeds; grade accurate, valid audit. | Implementer writes test; control owner ensures coverage. |
| `TC-GRADE-02` | Teacher A edits class B grade. | Denied; **DB unchanged**. | Assessor verifies case and evidence. |
| `TC-GRADE-03` | Student or unauthenticated caller invokes write route. | Unauthorized, zero side effects. | Backend + assessor. |
| `TC-GRADE-04` | Teacher's assignment revoked, then attempts edit. | Old privilege rejected outside allowed rules. | IAM/business policy + backend. |
| `TC-GRADE-05` | Grade write via import/batch/event consumer. | No bypass of permission or approval checks. | Control owner checks inventory, assessor tests. |
| `TC-GRADE-06` | Policy lookup or data store fails. | Does not auto-grant; failure handled and monitored. | Backend/SRE with owner. |
| `TC-GRADE-07` | Event store/queue unavailable. | Audit not assumed written; proper detection/recovery exists. | Audit control owner + platform. |
| `TC-GRADE-08` | New build adds a role or write route. | Negative tests and control scope updated. | Service control owner. |

To conclude `CTRL-GRADE-AUTHZ` passes, the assessment must inspect the **exact build, roles, and routes in scope**. A `403` unit test is insufficient if DB updates occur **before throwing errors**; include data-state assertions. Each test and review must save a report with names, timestamps, environments, results, and limitations.

### 12.4. When a Finding Emerges

The assessor discovers the import API skips `GradeEditPolicy`. Then:

1. Log a **finding** with route, conditions, safe reproduction steps, expected/actual, build, and evidence.
2. **Control owner** confirms scope, hunts similar paths, assigns remediation.
3. **Risk owner** weighs impact, temporary import suspension or privilege bounds, and decides within authority.
4. **Engineering** fixes code, adds negative/batch tests, and produces a new build.
5. **Assessor** retests behavior and DB invariants on the new build, recording evidence.
6. **Control owner** updates control record, findings, exceptions if any, review triggers, and notifies release authority.

Never mark `PASS` when a ticket is merely “merged.” If evidence suggests similar flaws hit production, trigger appropriate **incident/change response**, without waiting for an audit cycle.

## 13. Example: Control Owner for Access Rights and Privileged Accounts

An IAM control may be operated jointly by multiple parties:

| Activity | IAM control owner | Product/service owner | Operator / assessor |
|---|---|---|---|
| Set MFA and privileged-access baseline | Owns baseline and shared IAM operation. | Identifies sensitive functions needing protection. | Assessor consulted/verifies. |
| Grant teacher access to right classes | Supplies scoped IAM/role infrastructure. | Decides business rights from assignment data. | Operator provisions; assessor tests unauthorized access. |
| Periodic admin account review | Ensures process, nudges reviews, tracks stale access. | Confirms user business need. | Access review evidence; assessor evaluates sample. |
| Workforce offboarding | Revokes IdP/tenant membership and credentials. | Revokes app-local rights/sessions if not auto-inherited. | Revocation tests and protected tickets. |

**Warning:** “IdP authenticated successfully” solves only part of **authentication**; it does not prove a user may read or edit **specific records**. Assign a control owner for application-layer object/tenant authorization.

### Two Evidence Dimensions for Admin Access Control

**Configuration evidence:** IAM policies, required MFA, role assignments, identity lifecycles.

**Behavioral evidence:** negative tests with under-privileged accounts, re-authentication for sensitive actions, bypass checks via legacy APIs and service accounts. Both complement each other; permission config tables alone rarely prove runtime behavior.

## 14. Control Owner and Assurance Evidence

The control owner **is accountable for ensuring evidence is supplied and complete**, yet **should not unilaterally judge their own evidence always sufficient**. Assessors must apply appropriate independent scrutiny per approved methodology.

### Separating Duties

| Task | Control owner | Evidence custodian | Assessor / auditor |
|---|---|---|---|
| Define what the control must prove | Accountable in scope, working with standard/risk owners. | Consulted as needed. | Reviews criteria/assessment design. |
| Produce or gather control execution evidence | Coordinates, ensures operators supply it. | Stores/indexes/secures artifacts. | May generate independent test evidence. |
| Assess scope, sufficiency, and reliability | Explains context and limits, fixes gaps. | Supplies provenance/retention. | Concludes per criteria and flags uncertainty. |
| Handle missing or stale evidence | Creates supplementation actions and deadlines. | Flags missing/expired and notifies. | Concludes NOT VERIFIED when insufficient. |
| Decide whether to accept residual risk | Consulted, supplies facts. | Does not decide. | Recommends; **authorized risk owner** decides. |

### Evidence Quality Checklist

1. **Relevance:** Does the document address the exact control objective and threat scenario?
2. **Scope:** Which services, tenants/regions, environments, API paths, and account populations?
3. **Version:** What are the build/commit, framework config, IAM policy, and scanner/rule versions?
4. **Time:** When was evidence generated; does it cover the assessment period or follow the latest change?
5. **Source & integrity:** Who/what tool generated it; is source verifiable and protected against untracked edits?
6. **Coverage:** Does it include happy paths, negative paths, control failures, privileged/batch/legacy routes?
7. **Operating effectiveness:** Did the control run consistently and were deviations resolved during observation?
8. **Limitations:** Which parts rely on self-attestation, staging, sampling, or remain unassessed?
9. **Confidentiality:** Does evidence leak tokens, credentials, personal data, or restricted third-party reports?

**Example:** An IAM console screenshot showing MFA enabled at one moment does not prove all admin accounts are covered, no legacy login bypass exists, or policy stayed unchanged afterward. The control owner must coordinate **effective policy inventories, negative tests, and change monitoring**.

## 15. Designing Periodic and Event-Driven Assurance Plans

Not every control needs the same assessment cadence. Frequency and depth should reflect **criticality, failure impact, architectural change, access exposure, and obligations**.

| Control | Suggested Depth | Off-Cycle Triggers | Evidence Examples |
|---|---|---|---|
| Grade data authorization | API integration tests, code review, role/tenant matrix, production-relevant review. | New API, new role, incident, permission finding. | Negative tests + DB assertions + build. |
| Admin account MFA | Tenant policy, user coverage, bypass/recovery tests. | IdP change, new admin group, break-glass use, incident. | Policy export, access review, login tests. |
| Secret management | Code/IaC scanning, IAM review, rotation/revocation exercises. | Credential leak, service account scope shift, provider migration. | Scanners, secret-store policy, rotation records. |
| Logging/auditing | Event emission, transport, retention, alert coverage, incident drills. | Queue/log pipeline change, dropped events, schema shift. | End-to-end audit tests, sensor health. |
| Backup/recovery | Restore exercises, data reconciliation, RTO/RPO timing. | Data store change, region move, volume growth, incident. | Restore reports, integrity results. |
| Vulnerability management | Inventory and risk-based SCA triage; remediation/retest. | Applicable advisory, new dependency, major release. | SBOM, assessments, finding records. |

**These cadences illustrate decision factors**, not universal mandates. Organizations may require quarterly, monthly, or event-based reviews; control owners must follow **organization-approved standards and risk appetite**.

### Three States to Distinguish in Scheduling

- **Control operating:** runs and produces technical outputs.
- **Control assessed:** has an assessment with scope/time/criteria.
- **Evidence still usable:** assessment results still correspond to current build/config/risk.

A nightly job may satisfy the first state while lacking the second and third. Conversely, last month's assessment may remain valid for unchanged parts when supported by an **impact assessment**.

## 16. Control Failure, Findings, and Remediation Ownership

When a control fails, separate **who operates**, **who fixes**, **who re-assesses**, and **who decides risk**.

### Standard Handling Flow

```mermaid
flowchart TD
    A["Test, audit, incident, or monitoring"] --> B["Evidence: FAIL / NOT VERIFIED / drift"]
    B --> C["Control owner defines scope and impact"]
    C --> D["Risk owner evaluates impact and priority"]
    D --> E{"Urgent action needed?"}
    E -- "Yes" --> F["Containment / release gate / incident process"]
    E -- "No" --> G["Remediation plan + owner + deadline"]
    F --> G
    G --> H["Implementer fixes control or evidence gap"]
    H --> I["Assessor retests on exact scope"]
    I --> J{"Meets criteria?"}
    J -- "No" --> C
    J -- "Yes" --> K["Control owner updates register"]
    K --> L["Risk decision / monitoring / reassessment"]
```

### Sample Finding Record

| Field | Example |
|---|---|
| Finding ID | `FIND-GRADE-004` |
| Control ID | `CTRL-GRADE-AUTHZ` |
| Scope | `grade-service` build R, grade import endpoint |
| Criteria | Unauthorized subjects cannot alter grades outside their class. |
| Observed behavior | Test teacher A imported a grade change for class B; verified via DB delta. |
| Evidence | Test report with synthetic data, build, timestamp, reviewer. |
| Impact | Risk of unauthorized grade edits, impacting integrity and auditability. |
| Control owner | `grade-service-security-control-owner` |
| Remediation implementer | Backend team |
| Risk owner | `grade-risk-owner` |
| Due date | Per severity/risk policy; never invent arbitrary universal thresholds. |
| Closure criteria | Unauthorized and batch-route tests PASS, DB unchanged, code/config review covers scope. |
| Approval | Risk/release authority per process. |

**Finding owners are not always control owners:** an organization may have a remediation coordinator tracking tickets. Yet the **control owner must not abdicate final effectiveness accountability** just because a ticket sits with another team.

### Do Not Fix Root Causes by Stamping “Accepted”

If a control FAILS, its real status remains a **gap**. Risk acceptance, where policy allows, only records authorized acceptance of **residual risk** within a bounded scope and timeframe; it **never** turns FAIL into PASS. Where mandatory obligations disallow exceptions, implement compliance or escalate per rules.

## 17. Managing Exceptions, Compensating Controls, and Residual Risk

Exceptions must distinguish **unmet control requirements** from **treatment options and authority**:

| Exception Field | Required Content |
|---|---|
| **Control/requirement** | Control ID, unmet condition, exact baseline/framework reference. |
| **Scope** | System, environment, data, targets, timeframe, and covered paths. |
| **Evidence** | Assessment outcomes, unknowns, sources, and limitations. |
| **Risk** | Scenario, likelihood/impact per methodology, residual risk, threshold conditions. |
| **Compensating control** | Compensating measure, control owner, and tests proving real effect. |
| **Remediation** | Fix owner, tasks, deadline, and retest criteria. |
| **Approver** | Risk owner/authorized body; security assessor consulted. |
| **Expiry/review** | Expiration date, revocation triggers, and review milestones. |

**Example:** Authorization on batch import is not yet fixed, so the team temporarily **disables the batch feature** via a verified feature gate, allowing only single-record updates protected by object-level authorization. Disabling batch is a **testable risk-avoidance/reduction measure**, not proof the batch control passes. If governance allows conditional temporary operation, records must specify scope, owners, evidence, and approvers.

**Compensating controls** do not automatically match primary controls. Audit logging helps detect unauthorized grade edits yet **does not stop data from being altered**; never claim “logging replaces authorization” without evaluating requirements and risks.

## 18. Continuous Monitoring: What Must Control Owners Watch After PASS?

A passing assessment supports a conclusion only **within that scope and moment**. Control owners must recognize shifts that invalidate prior conclusions.

| Change / Trigger | What May Lose Validity | Owner Action |
|---|---|---|
| New API/route or batch job | Prior authorization tests no longer cover it. | Update route inventory and test matrix. |
| Added roles/tenants or teacher-assignment shifts | Access control policy behavior shifts. | Update requirements, check negative cases and revocation. |
| Spring Security/IdP upgrade | Token verification/session/MFA config shifts. | Impact analysis, config review, and integration tests. |
| Cloud IAM/ingress changes | Least privilege or network boundaries shift. | Compare effective permissions, drift assessment. |
| Audit pipeline/queue changes | Events drop or lag; log retention breaks. | Test end-to-end auditing and sensor health. |
| Provider changes data region/subprocessor | Shared responsibility, evidence scope, data obligations shift. | Third-party review and risk reassessment. |
| New incident or finding | Assumptions on control effectiveness refuted. | Contain, investigate, retest, update residual risk. |
| Owner/team changes | Nobody left to handle events or maintain evidence. | Handover, check permissions, update register and escalations. |

### Statuses to Manage Separately

- **Designed:** control has a specification.
- **Implemented:** control is deployed across scope.
- **Operating:** control runs with telemetry.
- **Assessed – PASS/FAIL:** evaluated with criteria and evidence.
- **NOT VERIFIED:** insufficient evidence to conclude.
- **Exception:** gap exists with appropriate governance decision.
- **Retired/replaced:** control retired or replaced; transition risks must be assessed.

Never collapse these into one “Active” status to claim compliance.

## 19. KPIs/KRIs and Evaluating Control Owner Effectiveness

**KPIs** measure governance execution; **KRIs** measure exposure or failure trends. Define clear denominators to avoid rewarding finding-hiding.

| Metric | What It Shows | Interpretation Traps |
|---|---|---|
| % applicable controls with confirmed owner | Accountability coverage. | Owner name in a table does not guarantee operational authority. |
| % critical controls with evidence in right period/scope | Assurance coverage. | “Recent” evidence may still miss key paths. |
| % overdue findings by criticality | Control debt and risk. | Raw finding count fails to show actual impact. |
| Time from failure detection to triage/escalation | Owner responsiveness. | Fast reaction does not mean sound decisions. |
| % remediations **successfully retested** | Fix effectiveness. | Closed tickets do not equal passing retests. |
| Controls with overdue/unapproved exceptions | Ungoverned retained risk. | “Accepted” does not excuse skipping monitoring. |
| Drift event count and duration | Baseline config deviation detection. | Detectors lacking coverage may report “0 drift.” |
| % shared controls with verified consumer duties | Clarity of inheritance. | Provider assurance alone is insufficient. |
| % ownership handovers confirmed | Prevents orphan controls across reorgs. | Signed handovers fail if runbooks/access lag. |
| Control failures causing incidents/release blocks | Real-world impact signal. | Never suppress incident reporting to polish KPIs. |

**Strictly avoid “zero findings” as a sole target KPI**: it incentivizes weaker testing or delayed discovery. Good owner evaluation weighs **early detection, honest reporting, remediation quality, and control durability**.

## 20. YAML Template for Control Register and Ownership

This template is an **educational illustrative schema**, not an official NIST, ISO, or project format:

```yaml
controlId: CTRL-GRADE-AUTHZ
title: "Object-level authorization for grade modifications"
controlVersion: "3.0-example"

governance:
  frameworkVersionReference: "<approved-control-catalog-version>"
  frameworkMappings:
    - "<source-framework>:<version>:<control-reference>"
  securityObjectiveIds:
    - OBJ-GRADE-INTEGRITY
  riskIds:
    - RISK-GRADE-BOLA
  requirementIds:
    - REQ-GRADE-AUTHZ
  controlType: PREVENTIVE
  automation: INLINE_AUTOMATED

scope:
  service: grade-service
  environment: production
  protectedData: "grade-records"
  operations:
    - "PATCH /api/grades/{gradeId}"
    - "POST /api/grades/import"
    - "grade-adjustment-event-consumer"
  exclusions: []

ownership:
  accountableControlOwnerRole: "grade-service-security-control-owner"
  implementationOwnerRole: "grade-backend-team"
  operationalOwnerRole: "grade-platform-operator"
  riskOwnerRole: "grade-business-risk-owner"
  assessorRole: "application-security-assessor"
  evidenceCustodianRole: "security-evidence-custodian"
  backupOwnerRole: "<delegated-backup-role>"
  escalationReference: "<internal-escalation-record>"

design:
  trigger: "Before every grade data mutation"
  trustedInputs:
    - "authenticated-principal"
    - "grade-record-and-class-assignment"
  passCriterion: >-
    Only authorized principals can modify authorized grades;
    all unauthorized attempts leave stored grades unchanged.
  failureBehavior: "DENY_WHEN_AUTHORIZATION_CANNOT_BE_VERIFIED"
  sharedDependencies:
    - "authenticated-principal-from-IAM"
    - "grade-database"
    - "audit-event-pipeline"

assessment:
  methodologyReference: "<assessment-plan-version>"
  requiredTests:
    - TC-GRADE-01
    - TC-GRADE-02
    - TC-GRADE-05
    - TC-GRADE-06
  requiredEvidence:
    - "test-report-with-build-id-and-db-assertions"
    - "route-inventory-and-authorization-review"
    - "runtime-config-review"
  currentState: NOT_VERIFIED
  lastAssessedAt: null
  evidenceReferences: []
  limitations:
    - "Consumer and batch paths need explicit coverage."

findings: []
exceptions: []
review:
  dueAt: "<ISO-8601-date>"
  triggers:
    - "Role/class/tenant mapping changes"
    - "New grade write API, batch or event consumer"
    - "Control failure, incident or audit finding"
handover:
  lastConfirmedAt: "<ISO-8601-date>"
  nextOwnerRole: null
```

**Explanation:** `accountableControlOwnerRole` names who **is accountable for the control in scope**; `riskOwnerRole` manages residual risk; `assessorRole` evaluates. `currentState: NOT_VERIFIED` signals **insufficient evidence**, despite having a specification and owner. Never switch to `PASS` before assessment.

**Evidence protection note:** never paste live tokens, real grade files, personal data, or restricted reports into shared YAML. Link via **access-controlled references**, along with scope metadata and policy retention periods.

## 21. Using Control Frameworks Without Losing Real Ownership

Frameworks complement one another, yet cannot be keyword-mapped and declared 100% equivalent.

| Reference Source | Related Purpose | What Must the Control Owner Do? |
|---|---|---|
| **NIST SP 800-53** | Catalog of security/privacy controls by family: Access Control, Audit, Configuration, Incident Response, etc. | Select controls in the right version, tailor, assign executors, and document evidence. |
| **NIST SP 800-53A** | Assessment methods verifying controls meet criteria per object/scope. | Supply artifacts, support test/inspect/interview checks, fix gaps. |
| **NIST CSF** | Organizes risk governance and cybersecurity outcomes at enterprise level. | Link outcomes to implemented controls and owners; never treat high-level outcomes as complete test cases. |
| **ISO/IEC 27001** | ISMS requirements and risk governance. | Tie controls to ISMS scope, policies, SoA, and approved assessment processes. |
| **ISO/IEC 27002** | Guidance for implementing/interpreting controls. | Translate relevant guidance into concrete control records and duties. |
| **CIS Controls/Benchmarks** | Defensive practices and config recommendations by technology. | Assign owners for shared controls and workload configs; verify applicability/version. |
| **OWASP ASVS** | Application security verification requirements suited for tests/acceptance criteria. | Add backend tests and risk/role/data mappings, not merely config scans. |
| **SOC 2 / service org reports** | Independent evidence on selected provider controls within report scope/period. | Read scope, exceptions, CUECs; verify customer-side duties. |

### Mapping Anti-Pattern to Avoid

Never write “NIST Access Control = ISO Access Control = OWASP ASVS authorization = control PASS.” Those three sources differ in **abstraction, phrasing, and scope**. A quality mapping records:

- **Exact framework/standard name and version**.
- **Source control/outcome/reference**, never inferred from generic labels.
- **Corresponding coverage** and **non-corresponding gaps**.
- **Implemented control** in the system, scope, and ownership.
- **Verification methods and evidence** for the inspected portion.
- **Supplemental requirements**, such as class/role business authorization absent from generic cloud settings.

The framework catalog owner may maintain mappings; the **system control owner** stays accountable for supplying implementation evidence for their system.

## 22. Owner Changes, Offboarding, and System Handovers

Controls become “orphaned” during company reorganizations, migrations from Java monoliths to microservices, SRE runtime takeovers, or vendor contract terminations.

### Verifiable Handover Process

| Step | What to Verify | Output |
|---|---|---|
| **1. Inventory** | Which control IDs belonged to the old owner, including shared/inherited/sub-controls? | List of controls to transfer. |
| **2. Scope review** | Are services/APIs/tenants/regions and risk scenarios intact? | Updated control applicability. |
| **3. Ownership agreement** | Does the new owner agree, understand duties, hold authority, and have a backup? | Approval/handover record. |
| **4. Operational access** | Is least-privilege access to monitoring, IAM, code, pipelines, evidence stores, and incident channels granted? | Access review; revoke unneeded old-owner access. |
| **5. Knowledge transfer** | Runbooks, alerts, known issues, findings, exceptions, vendor contacts? | Handover checklist and walkthrough. |
| **6. Assessment status** | Which evidence stays valid, which findings remain open, which triggers are due? | Reassessment schedule, owner deadlines. |
| **7. Confirm** | Can the new owner run checks, receive alerts, and handle incidents? | Drill/test or appropriate confirmation evidence. |

**When a control is retired:** state the replacement control, retirement risks, and when old evidence ceases to apply; never delete records just to tidy dashboards. Retain audit trails per retention policy.

## 23. Common Mistakes and Fixes

| Mistake | Harm | Fix |
|---|---|---|
| “Security owns all security controls.” | Security lacks operational authority and context in each system. | Assign owners where execution authority sits; security supports governance and assessment. |
| “Control owner signs off on accepting risks.” | Decisions easily exceed authority. | Separate risk owner; record RACI and approvals. |
| “One person does every step, self-tests and self-audits.” | Conflict of interest or missed design flaws. | Peer review/independent assessment by criticality. |
| “Having an owner's name is enough.” | Lacks authority, schedules, evidence, and escalation. | Add charter/control record, owner confirmation, and operational access. |
| “Automation runs itself, so no operator needed.” | Rules, sensors, queues, or credentials break unnoticed. | Assign human owner, on-call/backup, and sensor health checks. |
| “Provider contract exists, so control is inherited.” | Misses customer duties or mismatched report scope. | Shared responsibility matrix and verify tenant/integration. |
| “Unit tests PASS means production passes.” | Build/config scope differs from runtime. | Assess against production-relevant scope, configs, and integrations. |
| “Closing the ticket means the finding is fixed.” | No retest/evidence of control effectiveness. | Define closure criteria and retest owner. |
| “Finding accepted means switch status to PASS.” | Masks residual risk and expiring exceptions. | Keep gaps transparent, track approvals, reviews, and expirations. |
| “One framework mapping fits every standard.” | Confuses intent/obligations, creates false compliance. | Record versions, intent, differences, and assessment evidence. |
| “Control stays PASS after any API/IdP change.” | Old evidence misses new paths. | Change impact assessment and trigger-based retests. |
| “Owner left, yet old name stays in the sheet.” | No one handles failures or supplies evidence. | Confirmed handovers and operational readiness checks. |

## 24. Scenario Exercises and Suggested Answers

### Scenario 1 – Who Owns Admin MFA?

A Spring Boot app uses a SaaS IdP. The vendor runs IdP infrastructure, Platform configures the tenant, Product manages roles, and a legacy endpoint still accepts local passwords.

**Question:** Can we record “Vendor is sole control owner for MFA”?

**Guidance:** No. Separate provider control, tenant policy owner, and application control owner; inspect legacy endpoints and recovery too. Third-party owner manages vendor relationship/evidence; IAM owner checks tenant; app owner verifies no bypasses; assessor tests within scope.

### Scenario 2 – An Automated Control Stops Running

A daily admin-permission check job fails for a week due to an expired integration token. The dashboard still displays the last passing scan.

**Question:** What status must the control owner report?

**Guidance:** Distinguish stale PASS evidence from **currently unverified operating effectiveness**. Log a monitoring failure/gap, fix the credential, investigate the blind period, rerun assessment, evaluate risk, and update status. Never report “this week PASS” while the job was broken.

### Scenario 3 – Can a Control Owner Self-Accept a Finding?

The backend owner discovers a grade-import API skips permission checks and wants to ship anyway due to a business deadline, marking “accepted” on the ticket.

**Question:** Is that sufficient authority?

**Guidance:** Not by default. The control owner can propose mitigations/disabling import, yet the risk owner and release authority must decide within delegated authority, weighing assessment, mandatory gates, and obligations; if policy forbids accepting the risk, fix or restrict the feature.

### Scenario 4 – Solid Evidence, Wrong Scope

The cloud provider's audit report shows no material exceptions, yet the learning platform's production bucket accidentally allows public reads.

**Question:** Does the provider report prove the cloud storage control passes?

**Guidance:** No. The report has its own scope; customer IAM/storage policies sit under shared responsibility. The customer-side control owner must check effective bucket access and remediate, assess data-leak risk, and handle an incident if unauthorized reads occurred.

### Scenario 5 – Who Fixes Dropped Audit Events?

Backend writes audit events to a queue. Platform operates the queue. SOC reads logs. The assessor finds several grade edits missing final audit events.

**Question:** Who gets the finding?

**Guidance:** Assign an end-to-end control owner or split sub-controls: event emission, transport/retry, storage/retention, detectors if applicable. Trace where events actually dropped; implementer fixes the root cause, control owner owns closure and evidence; risk owner evaluates impact.

### Scenario 6 – Team Transfer Without Access

The access-review owner moves projects; the successor receives a spreadsheet yet cannot view the IAM console, lacks on-call rotation, and cannot open tickets.

**Question:** Is ownership handover complete?

**Guidance:** No. Confirm authority, least-privilege access, runbooks, alert routing, open findings, evidence, and operational test capability; revoke unneeded old-owner permissions as well.

### Scenario 7 – Two Frameworks Require the Same Objective

A system must prove authorization under ASVS and access control under a governance framework. The team opens two identical tickets, two owners, and gets conflicting results.

**Question:** How should this be organized?

**Guidance:** Maintain **one implemented control** with a clear owner, mapped to source requirements with version/intent. Still evaluate **differences** between requirements and add corresponding tests/evidence. Never force two sources into artificial 1:1 equivalence.

## 25. Control Owner Evaluation Checklist

Before declaring a control “owned, operating, and evidenced,” verify:

1. **Objective:** Are security objectives and risk scenarios linked to the control ID?
2. **Framework mapping:** Are source and version recorded, and non-matching portions explained?
3. **Scope:** Are systems, services, environments, tenants, data, roles, APIs, and trust boundaries clear?
4. **Accountability:** Is one person/role accountable for the control record, with backups and escalation?
5. **Role boundaries:** Are risk owner, control owner, implementer, operator, assessor, evidence custodian, and release authority separated?
6. **Authority:** Does the owner hold authority to coordinate implementation/fixes, resourcing, and needed access?
7. **Control design:** Are triggers, trusted inputs, logic, actions, and failure behavior clear?
8. **Shared/inherited controls:** What does platform/provider do vs. what must the app/organization still do?
9. **Implementation:** Are all in-scope paths, including batch/admin/legacy, controlled or accounted for?
10. **Operating effectiveness:** Does the control run at the right cadence, with monitoring and failure handlers?
11. **Evidence:** Do tests/configs/logs/audits satisfy scope, version, timestamp, provenance, coverage, and limitations?
12. **Assessment independence:** Is there an assessor with independence proportionate to criticality?
13. **Findings:** Do failures have impact, remediation owner, deadline, retest, and honest reporting?
14. **Residual risk:** Are acceptances/exceptions decided by proper authority, with expiry and monitoring conditions?
15. **Changes:** Do API/role/provider/policy/CI/runtime shifts trigger reassessment when old evidence expires?
16. **Handover:** Are handovers confirmed upon team/owner transitions, leaving zero orphan controls?

**Key takeaway:** “Control owner” means **accountability that a control is designed, implemented, operated, assessed, and improved within a defined scope**, not merely a name beside a checkbox. A **trustworthy control framework** clarifies ownership from broad standards down to deployed systems, from vendors to consumers, and from builders to assessors. **Continuous security assurance** stands on solid ground only when every conclusion carries clear **control owner, evidence, limitations, finding handlers, and risk-decision authority**.

### Guiding References

- **NIST SP 800-53:** security/privacy control catalog organized by families; supports defining objectives and applicability.
- **NIST SP 800-53A:** control assessment methods (examine, interview, test) and assessment object/scope guidance.
- **NIST SP 800-37:** Risk Management Framework for selecting, implementing, assessing, authorizing, and continuously monitoring controls.
- **NIST Cybersecurity Framework:** structures enterprise risk-governance outcomes to assign accountability and anchor real controls.
- **ISO/IEC 27001:** information security management system requirements, document control, risk treatment, and Statement of Applicability within scope.
- **ISO/IEC 27002:** information security control guidance helping turn governance mandates into operational conditions.
- **CIS Controls/Benchmarks:** defensive practices and configuration baselines assignable by system and technology.
- **OWASP ASVS and Web Security Testing Guide:** application-level control verification requirements and test methods, especially authentication/authorization.
- **SOC 2 reporting:** evidence source on selected service-organization controls within report scope/period; review exceptions and customer-side duties.

When using official publications, verify **versions, scope, legal/contractual requirements, organizational role assignments, and evidence reliability**. RACI matrices, YAML samples, role names, control IDs, and Java snippets in this lesson are **illustrative for learning**, and do not verify that a production system meets controls or compliance standards.
