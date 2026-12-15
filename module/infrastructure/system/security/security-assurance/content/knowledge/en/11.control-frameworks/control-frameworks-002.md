# Control Family: Control Groupings in Control Frameworks and Security Assurance

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define a **control family** within a *control framework* and distinguish it from a framework, *domain*, control objective, specific control, procedure, and evidence.
2. Explain why controls must be organized into families to achieve **risk coverage, accountability assignment, overlap management, and assurance evidence definition**.
3. Recognize common control families such as access control, identification and authentication, audit, configuration management, incident response, contingency planning, and supply-chain risk.
4. Read and understand how frameworks such as **NIST SP 800-53**, **ISO/IEC 27002**, **NIST Cybersecurity Framework (CSF)**, **CIS Controls**, and **OWASP ASVS** organize content without assuming equivalent structures.
5. Select, *tailor*, combine, and inherit controls according to **assets, risk scenarios, scope, responsibilities, and applicable obligations**.
6. Build a traceability table: **risk → family → control objective → control → verification → evidence → finding/residual risk**.
7. Assess design suitability and operating effectiveness of controls by family, and organize a continuous assurance program.
8. Practice building a catalog of control families and verifying them on a Java/Spring Boot system with an API, database, broker, worker, and payment provider.

This lesson belongs to the **Control framework** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to develop an **evidence-based evaluation** that a system meets security objectives—from risk analysis, requirements, and controls to testing, audits, and finding remediation across both development and operations. **Control families** help organize this work systematically, though a family label alone does not prove a risk has been mitigated.

## 2. What Is a Control Family?

A **control family** is a way of **grouping controls that share a related topic, purpose, process, or security capability type** within a framework or control library. For example:

- **Access Control (AC):** managing access permissions and resource usage.
- **Identification and Authentication (IA):** identifying and verifying identities.
- **Audit and Accountability (AU):** generating, protecting, and using accountability trails.
- **Configuration Management (CM):** managing configuration baselines and changes.
- **Incident Response (IR):** preparing for, detecting, handling, and learning from incidents.
- **Contingency Planning (CP):** preparing operations and recovering from disruptions.
- **Supply Chain Risk Management (SR):** managing risks from software, services, and suppliers.

The names and codes above correspond to common topics in NIST SP 800-53. **Not every control framework uses families with identical names and boundaries.**

### 2.1. Distinguishing Conceptual Layers

| Concept | Question It Answers | Example |
|---|---|---|
| **Control framework** | Which rule set/structure organizes or governs controls? | NIST SP 800-53, risk-based internal control library |
| **Function/domain/theme** | Which broad area or high-level outcome is being examined? | Govern/Protect/Detect in NIST CSF; Organizational/Technological in ISO/IEC 27002 |
| **Control family** | Into which family are controls on the same topic grouped? | Access Control, Audit and Accountability |
| **Control objective** | What control outcome must be achieved? | Only authorized individuals may modify transfer schedules |
| **Control** | What specific mechanism/process is applied to meet the objective? | Backend object-level authorization at the service layer |
| **Control implementation** | Who implemented it, how, and on which system? | Policy + Spring Security + account owner check |
| **Test/assessment procedure** | How is the control tested? | Negative test where user B edits user A's schedule |
| **Evidence** | What facts substantiate or bound the test result? | Build-linked test report, IAM config, logs, and timestamp |
| **Residual risk** | After considering evidenced controls, what risk remains? | Unverified worker path could bypass API policy |

For instance, “access control” can be used both as a **family name** in a framework and as a **general term for a type of safeguard**. When reporting, specify which layer is meant.

### 2.2. A Family Is Not an Individual Control

Saying “The application has an Access Control family” does not prove the application prevents **BOLA/IDOR**. You need to know:

1. Which specific controls and requirements does this family contain?
2. Which controls apply to the service or transaction?
3. Are permissions checked across all HTTP, batch, worker, and admin paths?
4. What evidence shows permissions are enforced properly, and on which version?
5. What scope remains unverified, and how is residual risk handled?

Thus, **a family is a structuring and coordination tool**, whereas assurance must rest on **actual controls and verification results**.

## 3. Why Organize Controls Into Families?

An application may require hundreds of distinct requirements/measures. Listing them all in an unstructured list makes it easy to miss key topics or deploy many mechanisms without solving actual risks.

Grouping helps with:

| Value | Practical Meaning |
|---|---|
| **Coverage checks** | Easy to spot areas missing owners, controls, or evidence, e.g., backup/recovery and operational privileges |
| **Responsibility division** | IAM team handles identity; AppSec/Engineering handle app controls; SRE handles recovery and monitoring |
| **Shared library design** | Reuse controls across products, reducing duplicated definitions and testing |
| **Framework comparison** | Map requirements from multiple standards into one internal catalog while preserving scope differences |
| **Assurance planning** | Plan verification, sampling, audits, and evidence quality by topic |
| **Finding tracking** | Identify which families concentrate weaknesses to prioritize systemic root causes |
| **Reporting and oversight** | Highlight critical risks, maturity, owners, gaps, and trends by family |

For example, if multiple services have a finding of “over-privileged service account,” the issue does not belong to just one microservice. Aggregating under **Access Control / Identification and Authentication** can show the need to fix workload permission provisioning across the platform.

However, **family coverage does not equal risk coverage**. An organization with controls in every family can still overlook a business logic flaw causing duplicate payment processing.

## 4. Different Frameworks Organize Control Groups Differently

Frameworks have **distinct purposes and structures**. Understand them before building a unified control catalog.

| Framework or Document | Relevant Organization Method | Key Points to Remember |
|---|---|---|
| **NIST SP 800-53** | Security/privacy control catalog grouped into **control families** with codes like AC, IA, AU, CM... | Classic example of the term *control family*. Must note edition and selection/tailoring scope |
| **ISO/IEC 27002:2022** | Controls arranged across four **themes**: Organizational, People, Physical, Technological | Themes should not be treated as the same granularity or 1:1 equivalent to NIST families |
| **ISO/IEC 27001** | ISMS requirements; controls selected per risk treatment outcomes and obligations; Annex A relates to reference catalog | Statement of Applicability records rationale for inclusion/exclusion, does not prove effectiveness itself |
| **NIST CSF 2.0** | Functions such as Govern, Identify, Protect, Detect, Respond, Recover; categories/subcategories describe outcomes | Cybersecurity outcome structure, not a list of NIST 800-53 control families |
| **CIS Controls** | Prioritized safeguards organized into *Controls* and *Safeguards* | Groups do not automatically map 1:1 to NIST families; must inspect content and scope |
| **OWASP ASVS** | Application security verification requirements grouped by topic and version | Serves application-level verification; complements rather than replaces organizational/operational controls |
| **Internal control library** | Grouped by organizational capabilities/governance needs | Can merge or split, but must preserve requirements and keep mappings transparent |

Standard names here are for **educational orientation**, not certifications, compliance commitments, or official mappings. In real projects, check official documents of the **exact version/edition** and applicable obligations. Do not impose control IDs or thresholds without basis.

### 4.1. Why Not Copy Framework Structure Directly Into System Architecture?

A framework may group controls for governance convenience, while real systems operate along **data flows, trust boundaries, and business operations**. For example, “only the account owner may transfer funds” may involve multiple families:

- **IA:** verify caller identity.
- **AC:** check permissions on the account and transaction.
- **SC:** protect communications and segment connections.
- **AU:** log actions and denials.
- **CM:** control policy changes.
- **SI:** handle integrity and error states.
- **IR:** respond when unauthorized behavior is detected.

**Do not organize implementation into silos** just because a framework has separate families. One objective often requires combining controls across families.

## 5. Common Control Families in NIST SP 800-53

A systematic example is the families in **NIST SP 800-53 Revision 5**. The table below presents **family codes/names and orienting meanings**, not a mandatory list of requirements for every product or a verbatim copy of the standard.

| Code | Family | Topic and Example Assurance Questions |
|---|---|---|
| **AC** | Access Control | Are system/resource access and usage rights properly managed and enforced? |
| **AT** | Awareness and Training | Do people in critical roles receive guidance/training suited to their responsibilities? |
| **AU** | Audit and Accountability | Are relevant events recorded, protected, reviewed, and traceable? |
| **CA** | Assessment, Authorization, and Monitoring | Are control assessments, authorization decisions, and monitoring governed? |
| **CM** | Configuration Management | Are configuration baselines, changes, and actual states controlled? |
| **CP** | Contingency Planning | Do critical services and data have tested contingency/recovery plans? |
| **IA** | Identification and Authentication | Are user and system identities appropriately verified? |
| **IR** | Incident Response | Is there capability to handle, coordinate, learn, and improve after incidents? |
| **MA** | Maintenance | Are maintenance activities and related privileges securely controlled? |
| **MP** | Media Protection | Are storage media and data on them properly protected, transported, handled, and sanitized? |
| **PE** | Physical and Environmental Protection | Are physical access, environments, and physical assets protected? |
| **PL** | Planning | Are security plans and related documents defined and managed? |
| **PM** | Program Management | Does the enterprise security governance program have management and oversight mechanisms? |
| **PS** | Personnel Security | Are personnel/contractor access and workforce lifecycle events controlled? |
| **PT** | PII Processing and Transparency | Are personal identifiable information processing and transparency governed? |
| **RA** | Risk Assessment | Are risks, vulnerabilities, and exposure changes properly assessed? |
| **SA** | System and Services Acquisition | Do development, procurement, and service/system usage manage security requirements? |
| **SC** | System and Communications Protection | Are communication boundaries, data, and system protection mechanisms adequate? |
| **SI** | System and Information Integrity | Are flaws, vulnerabilities, and data/operational integrity losses prevented or detected/handled? |
| **SR** | Supply Chain Risk Management | Are supply-chain risks and vendor dependencies identified and managed? |

**Note:** This table helps teach **family structure**; do not infer that every family has the same number of controls or only one owner. Actual controls in NIST SP 800-53 have specific codes and detailed text; selection and control enhancements depend on baseline, system, organizational conditions, and tailoring method.

### 5.1. Two Easily Confused Families: AC and IA

- **IA** focuses on identifying and verifying **who the subject is**.
- **AC** focuses on **what an authenticated subject is allowed to do with which resource**.

An access token valid under authentication checks is not enough to let user B edit user A's transfer schedule. The second problem is **resource/business-level authorization**, which falls in the area typically covered by the AC family.

### 5.2. Another Easily Confused Pair: AU and IR

- **AU:** generating, protecting, analyzing, or using activity evidence and accountability.
- **IR:** preparing and executing response when an incident occurs.

Logging supports incident response, yet **having logs does not mean operations teams have playbooks, authority to act, and drills**. Conversely, a response process cannot fully compensate for logs lacking integrity or missing investigative data.

### 5.3. How CM Differs From SI

- **CM:** controlling system configurations, baselines, and authorized changes.
- **SI:** protecting and maintaining system/information integrity, handling related deviations or weaknesses.

For instance, a policy barring IAM edits outside IaC mainly relates to CM and AC; detecting vulnerable package versions and managing fixes can involve SI and RA. A single incident can span multiple families.

## 6. Viewing Control Groups in ISO/IEC 27002

With ISO/IEC 27002:2022, controls can be approached through four **themes**:

| Theme | General Topic | Examples of Activities |
|---|---|---|
| **Organizational** | Policies, organization, ownership, asset management, suppliers, procedures | Segregation of duties, access management, incident handling, continuity |
| **People** | Human-related information security factors | Personnel responsibilities, awareness/training, role-change actions |
| **Physical** | Protection of areas, equipment, and physical environments | Entry controls, siting/equipment, environmental protection |
| **Technological** | Technology used to protect systems and data | Endpoints, technical privileges, logging, network protection, secure coding, cryptography |

An internal control such as the **offboarding process** may require both people/organizational measures and technological IAM automation. Hence, each theme should not be viewed as an isolated team or mutually exclusive accountability.

### 6.1. Non-1:1 Comparison Example

Internal objective: “When personnel leave, access to the payment system is revoked on time.”

- Has **People/Organizational** components: detecting departure events, assigning responsibility, approval, and handover.
- Has **Technological** components: IAM deprovisioning, session/token handling, access reviews.
- In NIST SP 800-53, these parts may involve **PS, AC, IA, AU**, and other families.

This is a **many-to-many relationship**; you cannot simply relabel “People = PS” and claim all requirements are met.

## 7. NIST CSF and CIS Controls Should Not Be Equated With Families

A common mistake is treating every grouping in every framework as being on the same level.

**NIST CSF** expresses desired outcomes for cybersecurity governance. Functions such as **Govern, Identify, Protect, Detect, Respond, Recover** help organizations see the big picture, set priorities, and evaluate target states. They are not six families replacing the entire NIST SP 800-53 catalog.

**CIS Controls** present prioritized practice groups and safeguards. A CIS Control may overlap in topic with one or more NIST families, but does not guarantee the same requirement scope or verification criteria.

**OWASP ASVS** is suited for detailing application security behaviors to verify. For example, an authorization objective can draw verification criteria from application verification requirements, while enterprise-level risk acceptance, vendor management, or continuity are governed under other suitable sources.

### 7.1. Which Framework Should Be the “Backbone”?

There is no single answer for every organization. One approach:

- Organizations needing a detailed control catalog by family: can start with NIST SP 800-53 or an equivalently structured library.
- Organizations operating an ISMS: use policies/risk treatment and selected controls within ISO/IEC 27001/27002 scope.
- Executives needing an outcome map: use NIST CSF to discuss capabilities/priorities, linking back to the concrete catalog.
- AppSec needing app testing: use appropriate verification requirements, adding technical detail and evidence.
- Teams wanting to optimize defense against common attacks: reference CIS Controls and exposure context.

**Multiple frameworks can be used together**, provided one canonical identifier source is chosen for the internal catalog and a **verified crosswalk** is maintained; otherwise reports will double-count controls or misstate coverage.

## 8. Classification by Family Differs From Classification by Function

A control has at least two independent classification attributes:

1. **Family:** governance topic or capability, e.g., AC, AU, CM.
2. **Risk-treatment function:** preventive, detective, corrective, responsive, or recovery.

Examples:

| Specific Control | Potentially Related Families | Primary Function |
|---|---|---|
| Object-level authorization | AC | Preventive |
| Periodic access review | AC, CA/AU depending on governance | Detective/governance, and preventive via adjustments |
| MFA for privileges | IA, AC | Preventive |
| Store and protect audit logs | AU | Detective/enabling accountability |
| Alert on anomalous sensitive access | AU, SI, or IR depending on taxonomy | Detective |
| Revoke tokens post-incident | IA, IR | Responsive/corrective |
| Branch protection and deploy approval | CM, SA, AC | Preventive |
| Verified backup restore | CP, SI | Recovery |
| Pre-integration vendor review | SR, SA, RA | Preventive/governance |
| Rotate exposed secrets | IA, SC, IR depending on situation | Responsive/corrective |

**Do not enforce rigid rules like “AC is always preventive” or “AU is always detective.”** One family can contain multiple control types; one control can play roles across multiple families depending on catalog structure and intended use.

### 8.1. Additional Classification Dimensions

Beyond family and function, a catalog can record:

- **Execution layer:** organization, people, application, platform, network, data, physical, supplier.
- **Lifecycle:** design, implementation, monitoring, remediation, decommissioning.
- **Operation mode:** automated, manual, or hybrid.
- **Scope:** enterprise-wide, shared platform, specific service, tenant, or environment.
- **Ownership:** risk owner, control owner, evidence owner, assessor.
- **Requirement source:** policy, contract, standard, threat model, or risk assessment.

These dimensions help locate the right controls during risk management, not to make a record overly complex.

## 9. From Risk to Family and Control Selection

Start from **consequences to prevent**, not from a favorite family label.

Process:

1. Identify **assets and security objectives**: confidentiality, integrity, availability, or related properties.
2. Write **risk scenarios**: actor/event → entry point → condition/weakness → business consequence.
3. Define **control objectives**: which protective state must be achieved.
4. Identify **relevant families** so protection, governance, and recovery layers are not missed.
5. Select **concrete controls**, specifying enforcement points, owners, and failure behavior.
6. Set **verification requirements** and evidence to collect for those controls.
7. Assess **current/residual risk** using actually operating controls, not plans.
8. Track **changes, findings, and exceptions** to re-evaluate family coverage.

Example:

| Element | Content |
|---|---|
| Asset | Integrity of transfer transactions |
| Risk scenario | A valid user guesses someone else's `accountId` and submits an unauthorized transfer |
| Objective | Only authorized subjects can execute transactions on the source account |
| Families to inspect | IA, AC, AU, CM, SC; IR when assessing incident handling |
| Key controls | Caller authentication, object-level AuthZ, least privilege, audit trail |
| Verification | Positive/negative AuthZ tests, IAM/config reviews, log verification |
| Evidence | Release-linked report, policy version, tester/tool details, limitations |
| Residual risk | Unverified worker or batch paths, potential permission drift over time |

In this scenario, **passing the IA family** because a token is valid still does not ensure the AC family resolves resource-level permissions. Families are chosen to **sweep all control points thoroughly**, not to replace individual threat analysis.

## 10. Many-to-Many Relationships and Reusability

One risk may require multiple controls from multiple families; one control may mitigate multiple risk scenarios; one family may contain dozens of controls across layers.

```mermaid
flowchart LR
    R1["R-01: Unauthorized transfer"] --> O1["CO-AUTHZ: account-level permission"]
    R2["R-02: Worker compromised"] --> O2["CO-LEAST-PRIVILEGE"]
    R3["R-03: Unable to investigate"] --> O3["CO-AUDITABILITY"]
    O1 --> AC["AC: Access Control"]
    O1 --> IA["IA: Identity"]
    O1 --> AU["AU: Audit"]
    O2 --> AC
    O2 --> IA
    O2 --> CM["CM: Config Management"]
    O3 --> AU
    O3 --> IR["IR: Incident Response"]
    AC --> E["Controls + verification + evidence"]
    IA --> E
    AU --> E
    CM --> E
    IR --> E
```

Benefits of the many-to-many model:

- Avoids implementing three separate authorization systems just because they appear in three standards.
- Allows using **one appropriate verification** to support multiple requirements, provided the exact conditions and scope are checked.
- Exposes single points with a **large blast radius**: one flawed shared IAM control can affect many products.
- Separates the **control catalog** from the **risk register**: do not duplicate 5 control records for the same mechanism, while still recording 5 risks dependent on that mechanism.

However, over-reuse is also dangerous. For instance, a SAST scan cannot substitute for all evidence of object-level authorization, idempotency, and restore, even if all are tagged under a “security testing family.”

## 11. Building an Internal Control Library by Family Structure

One possible organization:

```text
Control Framework / Catalog
  Family: Identity & Access
    Objective: Only authorized subjects gain access
      CTRL-IA-001: Authentication and token verification
      CTRL-AC-001: Object-level authorization
      CTRL-AC-002: Least privilege for workloads
  Family: Change & Configuration
    Objective: Production changes are controlled
      CTRL-CM-001: Protected branch + review
      CTRL-CM-002: IAM/deploy approval
  Family: Audit & Monitoring
    Objective: Critical actions are traceable
      CTRL-AU-001: Security events and correlation
      CTRL-AU-002: Log integrity/retention
  Family: Resilience & Recovery
    Objective: Correct data and services can be restored
      CTRL-CP-001: Backup/restore rehearsal
```

This is an **illustrative structure** only; internal IDs need a namespace so they are not mistaken for official standard IDs.

### 11.1. What Can a Family Record Contain?

| Field | Content |
|---|---|
| Family ID/name | Identifier, display name, capability description |
| Framework source | Standard name/edition or internal regulation used for organization |
| Objectives | Control outcomes supported by the family |
| Applicable scope | Systems, data classes, environments, assets, or procedures |
| Parent/related families | Related groups and dependency relationships |
| Control list | Selected controls, statuses, and nature of responsibilities |
| Owner/custodian | Manager of family content and control owners |
| Verification strategy | Methods to verify design/operating effectiveness |
| Evidence index | Access-controlled links, versions, freshness, limitations |
| Findings/exceptions | Open issues, residual risk, and approvers |
| Review triggers | Changes in technology, obligations, data, or incidents |

A **family** record does not necessarily store details of every test. Keep IDs/links to **control and evidence records** to avoid unsynchronized duplicate data.

## 12. Control Selection and Tailoring

A control framework is a **structural source**, not proof that every item applies as-is.

Consider:

1. **Objectives and risk level:** which assets are critical, which consequences must be reduced.
2. **System scope:** workloads, applications, production, tenants, regions, third parties.
3. **Mandatory obligations:** regulations and commitments actually applicable; do not attach a standard to an out-of-scope system.
4. **Architecture and data flows:** entry points, trust boundaries, service identities, backups, logs, CI/CD.
5. **Existing controls:** *inherited* sources and direct service controls.
6. **Implementation/verification feasibility:** design, tooling, owning teams, environments, cost, trade-offs.
7. **Residual risk:** treatments and exceptions must be approved by proper authority.

### 12.1. Not Applicable vs. Not Yet Implemented

| Status | Meaning | Required Documentation |
|---|---|---|
| **Applicable / selected** | Control needed per risk, obligation, or policy | Basis, scope, owner, verification requirements |
| **Not applicable** | Substantiated basis that applicability condition does not exist in scope | Rationale, reviewer, and review triggers |
| **Planned** | Control needed, currently only planned | Owner, due date, current risk level |
| **Implemented** | Control deployed | Implementation evidence; effectiveness assessment still needed |
| **Verified** | Passing evidence within assessment scope and period | Method, results, limitations, version |
| **Failed / deficient** | Violating finding exists or control is insufficient | Remediation plan, risk, retest |
| **Inherited** | Service uses shared control managed by another party | Control provider, shared evidence, remaining responsibilities |
| **Accepted exception** | Not fully met, yet accepted within authority | Residual risk, compensating measures, approver, expiry |

Never mark a necessary control as **Not applicable** merely due to lack of time or budget. That requires risk treatment/exception per governance process.

## 13. Common Controls and Inherited Controls

A Java/Spring Boot system may rely on shared controls provided by a platform or central group:

- Central Identity Provider, authentication, and credential policies.
- Secrets manager/KMS, network baselines, managed databases.
- CI/CD workflows enforcing branch protection, artifacts, and deployments.
- Central logging, SIEM, vulnerability management.
- Backup infrastructure, monitoring, and incident escalation.
- HR processes, vendor assessments, awareness, and enterprise policies.

These are **shared/common controls** when designed to serve multiple systems. A service can **inherit** partial effectiveness from them, yet cannot simply claim “the platform already handled it.”

### 13.1. Shared Responsibility per Control

Example for an IdP:

| Responsibility | Shared Control Provider | Consuming Application |
|---|---|---|
| Identity issuance/authentication service as designed | Identity/Platform team | Proper protocol integration |
| Protecting IdP keys and configuration | Identity team | Verifying issuer, audience, signature/expiry |
| User and role provisioning/deprovisioning | IAM/HR and owners per policy | Verifying business-specific authorization |
| IdP uptime, config, and policy evidence | Identity/Platform | Recording references and limitations |
| User A cannot edit User B's account | Cannot conclude solely from IdP | **Application owner** must enforce object-level AuthZ |

**Inheriting an authentication control does not mean inheriting business authorization controls.** Assurance reporting must preserve both halves of accountability.

### 13.2. Shared Control Evidence Can Expire

A shared control audited last month may have changed configuration this month. Consumers must inspect:

- Period and scope of the evidence.
- Whether the system/account/region actually uses the tested control.
- The control provider's exceptions and findings.
- Unverified application-side dependencies.
- Reassessment triggers when cloud, IdP, policies, or providers change.

Good inherited controls reduce redundant testing, yet must not create **false assurance** by replicating unsuitable evidence across applications.

## 14. Family AC: Access Control in Applications

For systems handling money or personal data, the Access Control family is especially critical.

Objectives may include:

- Only authorized individuals access data/resources and perform actions.
- Permissions are granted by duty, scope, and time, and revoked when needed.
- Privileged permissions have oversight and traceability.
- All critical entry points enforce the same permission policy.

### 14.1. Example of Missing Object-Level Authorization

Alice owns account A; Bob has a valid token without authorization. Bob calls `PATCH /api/schedules/{id}` with Alice's schedule ID.

If the API only checks “Bob is logged in,” an IA control may work while **AC fails its objective**.

AC verification questions:

1. Are resource permissions verified on the backend without trusting client-supplied claims?
2. Does the check run before any DB write, event emission, or provider call?
3. Are bulk APIs, workers, batch jobs, and admin paths also checked?
4. When the authority source fails, does the system allow unauthorized access?
5. Are there negative tests for valid callers who do not own the resource?
6. Are service accounts restricted to only necessary resources?

### 14.2. Java/Spring Boot Illustration

The following snippet is **illustrative pseudocode**, not a complete Spring Security configuration or proof of a passing control:

```java
public ScheduleResponse updateSchedule(
        AuthenticatedPrincipal caller,
        String scheduleId,
        ScheduleUpdateCommand command) {

    Schedule schedule = scheduleRepository.getRequired(scheduleId);

    if (!authorizationPolicy.mayEdit(
            caller.subjectId(),
            schedule.accountId(),
            schedule.id())) {
        securityEvents.recordDeniedAction(
                caller.subjectId(), schedule.id(), "UPDATE_SCHEDULE");
        throw new AccessDeniedException("Not authorized");
    }

    // Must ensure check and side effects remain consistent
    // within the appropriate transaction/domain workflow.
    return scheduleService.updateAuthorized(schedule, command);
}
```

A test returning HTTP `403` is **not sufficient** if Bob used an expired token. You need Bob validly authenticated, the resource actually owned by Alice, a positive test where Alice is allowed, and verification of zero side effects after denial.

## 15. Family IA: Identity and Authentication

Family IA covers identities and subject verification; it must include **users, workloads, services, and privileged accounts**.

| Risk | Control Example | Evidence to Inspect |
|---|---|---|
| Forged token or cross-service misuse | Verify signature/issuer/audience/expiry per trust model | Validator config and negative tests |
| Privilege takeover via leaked credentials | Appropriate MFA, credential management, step-up when needed | Policy, test/assessment, exception records |
| Worker impersonating another service | Workload identity, broker/API authentication | IAM/policy review, unauthorized caller tests |
| Orphaned accounts | Joiner–mover–leaver and credential revocation | Access reviews, offboarding records |
| Roles granted outside authority | Provisioning workflow and approvals | Procedure, audit logs, and actual entitlements |

An IA finding can impact multiple risks in AC, AU, or SC. Separating families helps identify **which team fixes the root cause**, while the traceability table reveals **which business risks are affected**.

## 16. Family AU: Audit and Accountability

A system with strong preventive controls still needs visibility into what happens and proof of control status.

Example objectives:

- Critical events are recorded with enough context for tracing.
- Logs do not expose secrets or out-of-scope sensitive data.
- Log modification/deletion rights are restricted, with appropriate retention and integrity.
- Investigators can correlate actions from user/API through workers and providers.

### 16.1. From Objective to Evidence

| Requirement | Verification | Evidence Data |
|---|---|---|
| Every schedule change emits a suitable audit event | Create/edit/cancel schedules with test roles | Logs/events tied to transaction, timestamp, actor |
| End-to-end traceability | Trace a command through API → broker → worker → provider | Correlation IDs and chained logs |
| No secrets leaked in logs | Test error paths, abnormal payloads, and debug modes | Log samples with sensitive data minimized |
| Logs have integrity protection | Review write/delete permissions and storage path | IAM config, storage policy, controlled permission tests |
| Logs are usable during incidents | Test retrieval in a simulated scenario | Runbook and drill results |

Merely enabling “application logging” does not prove the AU family meets investigability objectives. Additionally, **assurance evidence (test reports, risk decisions)** also needs integrity and provenance protection.

## 17. Family CM: Configuration Management and Change Control

CM ensures system configurations have **baselines, change processes, and drift detection**.

Examples for Java/Spring Boot on cloud:

- Baselines for IAM, networking, databases, secret stores, and application security configuration.
- Infrastructure as Code with reviews and deployment permissions.
- Processes for changing JWT policies, feature flags, deployment topology, or admin privileges.
- Reconciling production runtime against approved configurations.
- Exception management during emergency changes.
- Drift checks after releases or manual interventions.

### 17.1. A Classic Assurance Lesson

The IaC repository states that the worker reads only one secret. Yet the production IAM policy was manually edited to allow reading the entire secret store.

- **Design evidence:** IaC describes least privilege.
- **Operating evidence:** actual IAM mismatches; CM or AC control is ineffective.
- **Risk:** a compromised worker could expose additional credentials.
- **Action:** restore policy, review permissions, block/monitor bypass paths.
- **Retest:** compare actual IAM and test scoped permissions.
- **Residual risk:** re-evaluated only after verification evidence.

A clean YAML file in a repo **does not prove production is running that exact YAML**.

## 18. Families for Continuity, Incidents, and Integrity

Three closely related areas that require distinct outcomes and evidence.

### 18.1. Contingency Planning (CP)

Focuses on sustaining and recovering operations during disruptions:

- Which services/data are critical; are RTO/RPO approved by business owners?
- How are backups, decryption keys, access rights, and replicas protected?
- Are recovery runbooks and genuine restore drills in place?
- When the database restores while the message broker still holds old events, is transaction integrity preserved?

**A backup job reporting success is not enough to prove restore capability.** Appropriate drills, evaluation of restored data, and documented limits are needed.

### 18.2. Incident Response (IR)

Focuses on detection, response, investigation, and post-incident learning:

- Who receives alerts and triages severity?
- Do on-call responders have authority to revoke tokens, isolate workloads, or halt payment paths?
- Are playbooks and provider coordination established?
- Is investigative evidence preserved and handled properly?
- Are incident lessons fed back into threat models, risk registers, and the control library?

IR does not replace preventive controls in AC/IA or detectors in AU/SI.

### 18.3. System and Information Integrity (SI)

Focuses on maintaining integrity and handling weaknesses:

- Does the system detect/mitigate relevant vulnerabilities?
- Are critical data state invariants enforced?
- Are duplicate transactions, invalid updates, or untrusted inputs prevented?
- What evidence from tests, monitoring, or data checks shows invariants hold?

In payments, **idempotency and transaction consistency** are vital examples requiring analysis under integrity-loss scenarios, not solely via vulnerability scanners.

## 19. Control Groups for Supplier and Supply-Chain Risk

Families such as **SR** and related controls in **SA, RA, CM** help govern software/service dependencies:

| Risk Source | Potentially Needed Requirements / Measures | Suitable Evidence |
|---|---|---|
| Third-party API changes semantics | Integration contracts, failure-mode design, reassessment | Contracts and timeout/retry/reconciliation tests |
| Vulnerable dependency | Dependency inventory, vulnerability management, update process | SCA reports, release-linked treatment decisions |
| Tampered build artifact | Controlled build/deploy, provenance, or integrity checks | Build logs, artifact metadata, deploy audits |
| Vendor stores sensitive data | Data-sharing policy, responsibilities and limits, exit plan | Vendor assessment, contracts, data-flow maps |
| Unclear cloud shared responsibility | Responsibility matrix and owners per control | Service architecture, IAM/config reviews |
| Vendor suffers an incident | Incident contacts, notification, recovery integration | Runbooks/tabletops, coordination evidence |

**A vendor certification report does not prove all controls of the customer's system pass.** Inspect scope, audit period, exceptions, and our own responsibilities.

## 20. Privacy Controls and Data Classification

A system must not only defend against attacks; it must govern **how data is collected, used, shared, retained, and deleted** per purposes and applicable obligations.

NIST SP 800-53 Rev. 5 includes the **PT — PII Processing and Transparency** family. Linked with AC, AU, SC, and PM, questions may include:

- How are personal data processing purposes defined and managed?
- Which data actually needs to be collected, exported, retained, or sent to partners?
- Which individuals/groups have access, edit, or deletion rights?
- How are copies in logs, caches, backups, and test data managed?
- Are appropriate processes and records in place to fulfill related obligations?
- Is execution evidence representative of the product and timeframe?

Never deduce from “the database is encrypted” that all privacy objectives are addressed. **Encryption** and **data lifecycle governance** address different dimensions.

## 21. Turning a Family Catalog Into an Assurance Matrix

The goal is to answer: **“Why are controls in this family needed for the system, and how far has their effectiveness been proven?”**

A sample traceability table:

| Risk / Asset | Family | Control Objective | Control | Verification | Evidence / Limits |
|---|---|---|---|---|---|
| R-01: user edits another's schedule | AC, IA | Only authorized subjects edit schedules | AuthN + object-level AuthZ | Negative tests A/B, path review | Build-linked test report; untested admin/worker paths noted |
| R-02: over-privileged worker | AC, IA, CM | Worker has least privilege | Runtime IAM + secret scoping | IAM review, permission tests | Policy snapshot; must match production |
| R-03: duplicate transaction | SI, SC/SA by scope | One business operation causes no duplicate effect | Idempotency + state management | Concurrent retry/failure tests | Provider results and limitations |
| R-04: untraceable activity | AU, IR | End-to-end auditability | Correlation + log integrity | Event chain tests and log review | Specify exactly which events were verified |
| R-05: unrecoverable data loss | CP, SI | Restore per targets | Backup + restore procedure | Restore exercise | RTO/RPO/test limits |
| R-06: unauthorized code release | CM, SA, AC | Only approved artifacts enter production | Branch/deploy protection | Pipeline/config review | Artifact provenance, bypass permissions |
| R-07: provider discrepancy | SR, RA, SA | Dependency risks managed | Contract, scoped identity, integration rules | Vendor evidence + integration tests | Cannot pentest infrastructure outside authority |

Family names here are **analytical suggestions**, not prescriptive mappings. One control may belong under more than one family depending on catalog design.

### 21.1. When Is a Row Considered “Covered”?

Distinguish:

- **Mapped:** risk ↔ family/control link exists.
- **Designed:** control design is architecturally sufficient per review.
- **Implemented:** code/config/process is deployed.
- **Verified:** verification evidence exists for scope, version, and timestamp.
- **Operating:** evidence shows control continued operating in the relevant period.
- **Not verified / failed:** lacks credible verification or has an open finding.
- **Exception:** untreated risk accepted under authority and conditions.

A fully linked matrix without tests **does not mean risks are controlled**.

## 22. Design Effectiveness and Operating Effectiveness by Family

Two independent questions:

1. **Design effectiveness:** If controls operate as designed, can they meet protection objectives against in-scope threat scenarios?
2. **Operating effectiveness:** In the actual system/period, do controls operate properly and continuously as designed?

Examples:

| Family | Design Review | Operating Review / Evidence |
|---|---|---|
| AC | Authorization model, least privilege, entry points | Unauthorized access tests, IAM snapshots, access reviews |
| IA | Trust model, token/session policy, workload identity | Config validation, negative token tests, lifecycle records |
| AU | Audit event schema, permissions, and retention per need | Log-chain tests, edit/delete rights, alert exercises |
| CM | Baselines, approval workflows, rollback/drift strategy | Change samples, deployed configs, drift checks |
| CP | Backup architecture, recovery, and RTO/RPO | Restore/failover exercises with real-like data |
| IR | Incident playbooks, escalation, and responsibilities | Tabletops, alert triage records, post-incident actions |
| SI | State invariants, vulnerability strategy, integrity controls | Concurrency tests, vulnerability reviews, data integrity checks |
| SR | Supplier assessment process and shared responsibilities | Scoped contracts/evidence, integration failure tests |

**A design-reviewed family does not mean operating effectiveness passes.** For example, the authorization diagram is sound, yet the production worker uses an overly broad service account; or the backup plan is thorough, yet no restore test exists.

### 22.1. What Does Sufficient-Quality Evidence Require?

- Corresponding objective/risk/control IDs.
- Application/artifact version, configuration, or audit period.
- Environment, account, tenant, data scope, and test conditions.
- Assessment method, test cases, or selected samples.
- Raw results, assessor/tool, execution date.
- Limitations and untested paths.
- Storage location with appropriate access control, integrity, and provenance.
- Findings, retests, decision records, and validity period.

Simply stating “family AC passes” without these elements **is not a credible assurance conclusion**.

## 23. Case Study: Control Families for a Java/Spring Boot Transfer Platform

### 23.1. Hypothetical Context

A system consists of:

- Mobile app and API Gateway.
- **Transfer API** written in Java/Spring Boot.
- Identity Provider issuing tokens.
- Database storing accounts, balances, transactions, and transfer schedules.
- Message broker, scheduler, and worker processing scheduled transfers.
- External payment provider.
- Cloud IAM, secrets/KMS, CI/CD, and logging system.
- Backups and recovery playbooks.

Business objectives:

- Only authorized subjects may create, edit, cancel, or execute orders.
- No duplicate financial impacts from retries/races.
- Customer data is protected and processing flows are investigable.
- Production accepts only controlled changes.
- Services can handle incidents and recover as required.

### 23.2. Architecture and Boundaries

```mermaid
flowchart LR
    U["Mobile user"] --> GW["Gateway"]
    GW --> API["Spring Boot Transfer API"]
    API --> ID["IdP / AuthN"]
    API --> DB[("Transaction DB")]
    API --> MQ["Message Broker"]
    SCH["Scheduler"] --> MQ
    MQ --> WK["Payment Worker"]
    WK --> DB
    WK --> P["External Provider"]
    API -. "audit" .-> AU["Security Logging"]
    WK -. "audit" .-> AU
    DB -. "backup" .-> BK["Backup Storage"]
    CI["CI/CD + IAM"] -. "deployment" .-> API
    CI -. "deployment" .-> WK
```

Family labels in the diagram **do not necessarily attach to a single node**. For example, AC is checked at the API, worker IAM, and data operations; AU spans API/worker/log storage; CP covers backups, keys, and recovery procedures.

### 23.3. Building a Control Catalog by Family

| Family | Suggested Control | Execution Owner | Related Risk |
|---|---|---|---|
| IA | Token validation and workload identity | Identity/Platform + Backend | Forged tokens, abused service identities |
| AC | Object-level AuthZ, tenant scoping, IAM least privilege | Backend + Platform | Unauthorized orders, worker privilege escalation |
| SI | State transitions, idempotency, and error-data handling | Backend/DB/Worker | Duplicate transactions, balance errors |
| AU | Audit events, correlation, log protection | Backend + SecOps/Platform | Inability to trace transactions |
| CM | IaC/policy baseline, deploy control | Platform/Engineering | Weak configs, unapproved artifacts |
| SC | TLS/peer validation, network boundaries | Platform + Backend | Exploited communication paths |
| CP | Backup/restore and recovery plan | SRE/DB + Service Owner | Data loss, prolonged outage |
| IR | Alert triage, token revocation, abuse response | Security Operations | Failure to contain spreading incidents |
| SR/SA | Payment provider integration assessment and governance | Service Owner/Procurement/Engineering | Misplaced dependency, API changes, retry conditions |
| RA/CA | Risk reviews, test plans, assessment/monitoring | Risk Owner + Assessor | Unidentified or unverified risks |

This is an **illustrative catalog**, not an approved or tested set of controls.

### 23.4. Scenario A: User B Edits User A's Schedule

**Risk scenario:** Bob holds a valid token, guesses Alice's schedule ID, and calls the API to modify the schedule so funds transfer on a different schedule.

**Family selection:**

- **IA:** is the caller validly authenticated?
- **AC:** does the caller hold permissions on the real schedule/account?
- **AU:** do denied/allowed actions leave traces sufficient for investigation?
- **CM:** was the policy/permission check altered outside process?
- **IR:** when mass unauthorized attempts are detected, is there response capability?

**Primary control:** object-level authorization at the service/domain boundary, checked before side effects. Workers/batches must obey approved permission semantics.

**Evidence:** Test where Bob's valid token editing Alice's schedule is denied, with no DB modification and no event emitted; positive test for Alice; review of all entry points and IAM policies.

**Proper conclusion:** AC can be confirmed passing **within the scope of tested paths, roles, and release**; cannot be marked fully passing if a bulk endpoint or worker remains unassessed.

### 23.5. Scenario B: Two Workers Receive the Same Event

**Risk scenario:** Broker redelivery or worker race leads to two commands sent to the provider for one business operation.

Analysis by family:

- **SI:** business invariants and idempotency.
- **AC/IA:** only workloads with valid identity/permissions may read and process events.
- **AU:** ability to trace duplicates and reconcile.
- **CP:** when restoring database/queue, state is not misprocessed.
- **SR/SA:** provider idempotency conditions, timeouts, and reconciliation.

**Verification:** concurrent delivery, retries, crashes/restarts, timeouts, and restores within scope; verify provider side effects/reconciliation. A scan showing zero CVEs **does not prove transaction-processing invariants**.

### 23.6. Scenario C: Workload IAM Changes Post-Release

The Cloud team adds worker permissions to read secrets for another integration, inadvertently broadening permissions beyond intent.

- **CM:** configuration drift from baseline.
- **AC/IA:** workload privileges exceed need.
- **SC:** connection paths/outbound exposure may change.
- **RA:** reassess workload compromise scenario.
- **AU/IR:** can suspicious access or behavior be detected and acted upon?

Last month's least-privilege review evidence **does not automatically carry over to the new policy**. Actual IAM must be captured and inspected, risk-control mappings updated, permissions tested, and remediation decided.

### 23.7. Case Study Outcome

If a report lists 10 families yet lacks idempotency tests, production workload IAM reviews, and database restore drills meeting targets, the accurate status is:

> **The family catalog is defined and many controls are designed, but assurance for transaction integrity, workload privileges, and recovery capability lacks evidence.**

This is far more honest than “10/10 families passed.”

## 24. YAML Template for a Control Family and Controls

This is an **educational template**, not a mandatory configuration or an executed audit result:

```yaml
control_family:
  id: "FAMILY-ACCESS"
  name: "Identity and Access Control"
  canonical_framework: "internal-control-catalog"
  source_mappings:
    - framework: "NIST SP 800-53"
      edition: "<applicable-revision>"
      families: ["AC", "IA"]
      mapping_status: "requires-detail-validation"

  purpose: >
    Ensure subjects are authenticated and perform only
    authorized operations on relevant resources.

  scope:
    service: "scheduled-transfer-platform"
    environment: "<target-environment>"
    release: "<target-build>"
    assets: ["transaction-integrity", "customer-account-data"]
    entry_points: ["REST API", "worker", "approved admin paths"]

  objectives:
    - "CO-ACCESS-01: prevent unauthorized transactions"
    - "CO-ACCESS-02: workloads operate with least privilege"

  risks: ["R-BOLA-01", "R-WORKLOAD-PRIVILEGE-01"]

  controls:
    - id: "CTRL-OBJECT-AUTHZ-01"
      description: "Verify permissions by subject, account, and action"
      implementation_owner: "<backend-team>"
      assessment_owner: "<assessor-role>"
      source_requirements: ["REQ-OBJECT-AUTHZ-01"]
      design_status: reviewed
      deployment_status: "<planned-or-implemented>"
      operating_effectiveness: not_assessed
      evidence:
        - id: "EV-AUTHZ-TEST"
          artifact: "<protected-link>"
          build: "<build-id>"
          environment: "<environment>"
          status: pending
          limitations: ["<untested-paths>"]

    - id: "CTRL-WORKLOAD-IAM-01"
      description: "Restrict runtime permissions per workload"
      implementation_owner: "<platform-team>"
      provider: "shared-platform"
      inherited_by: ["transfer-api", "payment-worker"]
      shared_responsibility:
        platform: "Provision and operate workload IAM"
        application: "Select required permission scope"
      evidence:
        - id: "EV-IAM-REVIEW"
          artifact: "<policy-review-link>"
          status: pending

  family_assurance:
    conclusion: "not_yet_verified"
    open_findings: ["<finding-ids>"]
    residual_risk_owner: "<authorized-role>"
    evidence_limitations: ["<missing-production-evidence>"]

  governance:
    catalog_owner: "<security-governance-team>"
    approved_at: "<date-or-pending>"
    next_review_at: "<date>"
    reassessment_triggers:
      - "Changes to actors, roles, tokens, or tenant model"
      - "New workers, admin paths, or boundaries"
      - "Failed test results or IAM drift"
```

### 24.1. Separating Family, Control, and Evidence IDs

- `FAMILY-ACCESS` is a **management grouping**.
- `CO-ACCESS-01` is a **desired outcome**.
- `CTRL-OBJECT-AUTHZ-01` is a **concrete measure**.
- `REQ-OBJECT-AUTHZ-01` is a **testable requirement**.
- `EV-AUTHZ-TEST` is an **evidence identifier**, requiring an actual artifact to carry value.
- `R-BOLA-01` is a **risk scenario**.

Do not reuse one single ID for all objects. Separating IDs enables **many-to-many mapping** and preserves history when a control changes while keeping the objective intact.

## 25. Planning Assessments by Family

Assessment should not simply count listed controls. Select methods based on **impact, control nature, risk level, and evidence limits**.

| Family | Priority Likely High When | Methods / Evidence Sources |
|---|---|---|
| AC/IA | System handles transactions, sensitive data, broad privileges | IAM reviews, negative authorization tests, account lifecycle sampling |
| AU/IR | Incidents hard to investigate, high traceability obligations | Log/correlation tests, alert simulations, tabletops |
| CM/SA | Frequent changes, production has risky deploy paths | IaC/pipeline reviews, change samples, deployment parity |
| SI | Concurrency, critical transactions/logic, vulnerability exposure | Secure reviews, concurrency tests, vulnerability assessments |
| SC | Communication across trust boundaries, external integrations | TLS/auth configs, egress policies, integration tests |
| CP | Services have strict RTO/RPO or untested backups | Restore exercises, failover tests, integrity comparisons |
| SR | Provider dependency governs critical functions | Contract/responsibility reviews, vendor assurance, and failure tests |
| AT/PS/PM | Many teams share security duties, personnel turnover | Training/access review records, policy and governance evidence |

### 25.1. Sampling for Manual Controls

A control such as “every production permission change requires approval” can be examined through:

1. Approved policy/procedure and scope definition.
2. Full population of permission changes during the assessment period.
3. Sampling method matched to risk and conditions.
4. Approval records and actual permissions before/after change.
5. Bypass paths (cloud console, break-glass, service accounts).
6. Findings, sample limitations, and derivable conclusions.

Do not conclude “every change all year was approved” from **one favorable sample** if method and coverage are insufficient.

### 25.2. Automation Does Not Replace Expert Conclusions

We can automatically collect:

- IAM policies and drift.
- Deployment/pipeline approvals, artifact metadata.
- Unit/integration/security test results.
- SAST/SCA/secret/IaC scan results.
- Runtime logs, backup statuses, and restore test records.
- Asset inventories and dependency updates.

However, tools usually do not know **which business permissions an object should have**, or the impact of executing a transaction twice. Assessors who understand the system must evaluate evidence sufficiency against risk scenarios.

## 26. Reporting Coverage by Family Without Misleading Stakeholders

You can track metrics such as:

| Metric | Meaning | Limitations |
|---|---|---|
| Selected controls per family | Catalog size and scope | Does not measure effectiveness |
| Controls with confirmed owner | Accountability and operability | Named owner does not equal execution |
| Controls designed/implemented/verified | Track lifecycle and evidence gaps | Do not lump statuses into “passing” |
| Critical objectives with valid evidence | Ability to support assurance conclusions | Objective list may be incomplete or misclassified |
| Evidence freshness by family | Is evidence still applicable? | Recent does not mean complete |
| Open/overdue findings by family | Areas needing remediation or investment | Rising findings may reflect better testing |
| Shared control failures | Blast radius across products | Must analyze affected assets, not just count |
| Risk exceptions by owner/expiry | Are untreated risks governed? | Never delete exceptions from dashboards to look better |
| Coverage of high-risk scenarios | Critical risks linked to controls + verification? | Depends on threat model and data-flow quality |

A simple indicator:

\[
Coverage = \frac{\text{number of critical control objectives with sufficient evidence per criteria}}{\text{total critical control objectives identified in scope}}
\]

Use only as an **in-scope coverage indicator**, not interpreted as the probability that the system is secure. If risks were under-inventoried, even 100% coverage can be an illusion.

### 26.1. Reporting Statuses That Must Be Kept Separate

- **Selected, design reviewed, implemented, verified, operating**.
- **Failed, partial, not assessed, insufficient evidence**.
- **Inherited with evidence, inherited without sufficient evidence**.
- **Exemption/accepted exception** with scope, owner, and expiry.

“Family passed” should not be the sole status if critical controls within the family show conflicting results.

## 27. Maintaining the Catalog Across Lifecycle and Changes

A control library must evolve alongside architecture and the threat landscape. Reassessment triggers can come from:

- Adding business features, APIs, roles, tenants, data flows, events, batches, or admin paths.
- Changing Identity Provider, token model, authorization, or cloud IAM.
- Switching databases, brokers, cloud regions, DR environments, or vendors.
- New vulnerabilities, incidents, threat intelligence, or audit/pentest findings.
- Legal/contractual updates, risk appetite shifts, or new framework versions.
- Changes to pipelines, artifacts/provenance, or production networks.
- Shared controls changing owners, configs, scope, or losing verification.
- Stale evidence, expired exceptions, or decommissioned services.

A workflow:

```mermaid
flowchart TD
    T["Trigger: change/incident/audit"] --> R["Identify assets, risks, scope"]
    R --> F["Inspect affected families and controls"]
    F --> D["Update objectives, mappings, owners, design"]
    D --> V["Verification plan and evidence to refresh"]
    V --> C{"Controls pass & evidence sufficient?"}
    C -- "Not yet" --> X["Remediate, retest, or submit exception"]
    X --> V
    C -- "Sufficient within scope" --> A["Evaluate residual risk and decide"]
    A --> P["Versioned catalog, review, monitoring"]
    P --> T
```

You do not need to re-evaluate every family when a marketing endpoint updates its UI. Yet **changes to permission boundaries, data, critical assets, or workload privileges** must be carefully screened before concluding no impact.

## 28. Common Pitfalls

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating a family as a single specific control | Misses actual behavior and executors | Split family → objective → control → implementation |
| Counting all families present and claiming security | Ignores effectiveness, gaps, and business risks | Scenario- and evidence-based traceability |
| Assuming framework A equals framework B | Faulty mapping, possibly dropping required controls | Check meaning/edition/scope of each item |
| Treating NIST CSF Functions as NIST 800-53 families | Confuses outcome goals with control catalogs | Keep mapping layers distinct |
| Copying all controls without tailoring | Governance bloat while still missing essential points | Risk-based selection and justification |
| Marking “not applicable” due to insufficient budget | Masks untreated risk | Treatment plan/exception per authority |
| Assigning a control rigidly to only one family | Loses many-to-many links and shared control impact | Use canonical IDs and multiple mappings |
| Reusing evidence that mismatches scope | False assurance for another environment or app | Check version, config, tenant, dependencies |
| Confusing IA with AC | Valid token still lets someone alter another's asset | Test object-level authorization |
| Assuming “we have logging” means IR passes | Lacks triage/escalation/recovery | Assess AU and IR against separate objectives |
| Assuming “backup success” means CP passes | Restores can fail or data lack integrity | Run recovery drills and integrity checks |
| Testing only with scanners | Misses business logic, workers, races, recovery | Combine reviews, integration/failure tests |
| Failing to assign shared control responsibility | Everyone assumes the other team did it | Responsibility matrix and inherited evidence |
| Not versioning the catalog | Stale results applied to new policies/releases | Source/version/changelog and triggers |
| Not linking findings to families and risks | Hard to prioritize systemic root-cause fixes | Map finding → control → risk → owner |
| Hiding “insufficient evidence” inside passing items | Misinformed assurance decisions | Report status separately, build evidence plan |
| Governing only technical controls | Neglects people, suppliers, processes | Review organizational/people/physical and technical |
| Control builders accepting all residual risks themselves | Exceeds governance authority | Separate implementation, assessment, risk decision |

## 29. Checklist for Building and Operating Control Families

- [ ] Clearly selected **source framework/catalog** with edition/version and scope?
- [ ] Distinguished family, theme, function, objective, control, and evidence?
- [ ] Started from **assets and risk scenarios**, not solely from framework lists?
- [ ] Method exists to define applicability, selection/tailoring, and exclusion rationale?
- [ ] Each family has a purpose, custodial owner, and list of related controls?
- [ ] Each critical control has an implementation owner and assessment owner?
- [ ] Recorded shared/inherited control responsibilities and what the app must still do?
- [ ] Many-to-many mappings to risks/objectives and standard requirements preserved?
- [ ] Scope described by system, asset, role, version, environment, and trust boundaries?
- [ ] Requirements/acceptance criteria and test plans suited for each critical control?
- [ ] Covered APIs, workers, batches, admins, CI/CD, secrets, backups, and supplier dependencies?
- [ ] Separate evaluations for **design effectiveness** and **operating effectiveness**?
- [ ] Evidence includes source, date, build/config, method, result, scope, and limitations?
- [ ] Statuses planned/implemented/verified/failed/not assessed kept distinct?
- [ ] Findings and evidence gaps have risk owner, action owner, due date, retest, and escalation?
- [ ] Exceptions have authority, compensating controls, expiry, and reassessment triggers?
- [ ] Not using “100% family coverage” as proof the system has zero risk?
- [ ] Process exists to update catalog and evidence when threat model, production, or standards change?

This checklist **checks the quality of the control governance program**; it does not replace reading applicable standard texts or technically verifying the specific system.

## 30. Applied Exercises

**Exercise 1 — Identifying Conceptual Layers.** Classify these statements: “NIST SP 800-53”, “Access Control”, “user B must not edit user A's schedule”, “backend object-level authorization”, “negative integration test passes”, “risk owner accepts exception”. State the correct links among them.

**Exercise 2 — Framework Comparison.** Create a conceptual diagram between NIST 800-53 families, ISO/IEC 27002 themes, and NIST CSF Functions. Explain why 1:1 mapping cannot be assumed, then choose one practical objective to illustrate many-to-many mapping.

**Exercise 3 — Access Control vs. Identity.** An API validates token signatures yet lets Bob modify Alice's data. Identify which family partially passes, which has a gap, what requirement to add, and the right test.

**Exercise 4 — Audit Does Not Replace Incident Response.** A system logs thoroughly, yet no one is assigned to receive alerts or revoke privileges upon compromise. Analyze the AU/IR gaps and required evidence.

**Exercise 5 — Inherited Controls.** The cloud platform manages IdP, secrets, and shared CI/CD. Build a platform vs. application responsibility matrix highlighting inherited controls and controls the application must still enforce/test.

**Exercise 6 — Idempotency and Multiple Families.** A worker receives duplicate events from a broker, and the payment provider can time out after executing an order. Write a risk scenario, pick at least four relevant families, propose controls, tests, and evidence limits.

**Exercise 7 — Internal Catalog.** Design a data structure for three families AC, AU, CP with at least two controls each. Attach owners, statuses, risks, evidence IDs, and review triggers.

**Exercise 8 — SoA and Selection.** A team marks “not applicable” for backup/restore testing due to budget limits. Explain the difference between not applicable and not yet implemented, risk governance options, and proper decision authority.

**Exercise 9 — Coverage Reporting.** There are 10 control families, 40 controls, and 36 items “passing,” yet the remaining 4 govern transaction protection and recovery. Write an honest executive summary highlighting risks and decisions to escalate.

**Exercise 10 — Post-Change Assessment.** Before release, the worker's IAM policy was reviewed; one week later, the Cloud team expands permissions to all secrets. List the families/controls/evidence to re-evaluate and how to report residual risk.

**Exercise 11 — Building an Assurance Matrix Yourself.** For a hospital records app with a web API, database, logs, backups, and SaaS integration, identify critical assets, select control families, set objectives/controls/evidence, and note easily missed gaps.

## 31. Conclusion

A **control family** is a way to **organize control measures in the same domain** within a control framework, helping govern coverage, accountability, shared controls, verification work, and related risks. Frameworks differ in structure; **NIST SP 800-53 control families, ISO/IEC 27002 themes, and NIST CSF Functions are not one-to-one interchangeable units**.

In **SECURITY_SECURITY_ASSURANCE**, a family's value is realized only through traceability: **asset → risk scenario → control objective → family and selected controls → implementation → testing/audit → evidence → conclusion and residual risk**. Having a family on a checklist is insufficient to conclude security: an organization must prove **concrete controls are genuinely suitable, operating, and valid within the assessed scope**, while stating limitations, findings, and continuous update obligations.
