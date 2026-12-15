# Abuse Cases

In the **Threat modeling** chapter, an **abuse case** is a scenario describing how an actor can **abuse a system's features, data, processes, or access permissions** to achieve outcomes contrary to security objectives and legitimate user interests. Rather than asking only *what the user wants to do*, the analysis team also asks: **How could a motivated adversary, or a compromised account, make this feature behave in a harmful way?**

For example, an online learning platform lets instructors export rosters of students in their classes. The normal use case is "an instructor exports data for an assigned class." A corresponding abuse case is "someone with an instructor account tries to access data for an unassigned class via the export feature." That distinction surfaces requirements often missed by functional specs: server-side per-class permission checks, scoping exported objects, monitoring anomalous data exports, and cross-class access testing.

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module: the goal does not stop at listing worrisome scenarios. They must be turned into **security objectives, requirements, security controls, tests, evidence, and scoped conclusions**, followed by tracking findings and residual risk across both development and operations.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain abuse cases and distinguish them from use cases, misuse cases, threat scenarios, vulnerabilities, and test cases.
2. Identify assets, actors, abuse goals, entry points, preconditions, trust boundaries, and impacts in an abuse case.
3. Leverage Data Flow Diagrams (DFDs), user journeys, and business features to uncover meaningful ways features can be abused.
4. Write scenarios specific enough to design controls and tests without tying them to a single vulnerability or specific attack tool.
5. Map abuse cases to security requirements, preventive/detective controls, pass criteria, and assurance evidence.
6. Prioritize abuse cases by risk, manage exceptions, and re-evaluate when features or architecture change.

## 2. What Is an Abuse Case?

### 2.1. From Legitimate Behavior to Abusive Behavior

A **use case** typically states a legitimate goal, actor, starting conditions, main steps, and successful user outcome. An **abuse case** looks from the perspective of an actor using or manipulating the same system to produce an undesirable outcome.

| Question | Normal Use Case | Abuse Case |
|---|---|---|
| Who performs it? | Expected user/staff/application | Outsider, privilege-abusing user, compromised account, partner, or other actor |
| What is the goal? | Complete an authorized task | Read/modify unauthorized data, exceed quotas, spoof, disrupt, hide actions |
| What does "success" mean? | Business operation returns valid result | Adverse outcome occurs or control is bypassed |
| What is tested? | Valid flows, functional correctness | Permission boundaries, abuse conditions, error states, monitoring, and blast limits |
| Output? | Functional criteria and user acceptance tests | Security requirements, negative tests, logs/alerts, control measures |

An abuse case **does not always mean an external attacker**. An instructor with a valid account trying to download another class's data, a support agent using support privileges to view records unrelated to a ticket, or an abused service account are all actors to consider.

Nor must an abuse case describe a detailed exploit chain. **Abuse scenarios at the behavior and outcome level** are usually more durable than descriptions tied to specific library versions or payloads.

### 2.2. Abuse Case, Misuse Case, and Threat Scenario

The terms **misuse case** and **abuse case** are sometimes used almost interchangeably across literature, threat modeling methods, and engineering teams. There is no single mandatory terminology boundary across all organizations. Some teams use *misuse case* for unintended misuse and *abuse case* to emphasize malicious intent, so **agree on conventions before collaborating**.

| Concept | Focus | Example |
|---|---|---|
| **Use case** | Legitimate behavior the product must support | Instructor exports data for the class they manage |
| **Abuse/misuse case** | Using the system in a way that creates adverse consequences | Instructor attempts to export data for an unassigned class |
| **Threat scenario** | Threat context, occurrence path, and consequences; may span beyond one feature | Instructor account compromised and used to exfiltrate student data |
| **Vulnerability** | Weakness enabling or increasing likelihood of the scenario | Backend checks login only, omitting object-level permissions |
| **Risk** | Uncertain effect on objectives, evaluated with likelihood/impact | Risk of student data leakage and commitment breach |
| **Security requirement** | Security behavior the system must satisfy | Every export request must verify class permission server-side |
| **Security test case** | Test with preconditions, actions, expected result, and evidence | Class A instructor's request for class B data must be denied |

An abuse case can exist **before confirming a vulnerability**, e.g., "an actor attempts to manipulate the refund workflow." Threat modeling identifies what must be prevented, while testing and architectural review examine whether the system actually allows a path for that scenario.

## 3. Why Are Abuse Cases Important to Security Assurance?

An application can pass hundreds of functional tests and still harbor severe security flaws, because functional tests confirm **what users are permitted to do**. Abuse cases additionally test **what the system must never permit**, even when requests are validly formatted and the sender is logged in.

Key benefits:

- **Exposing gaps in requirements:** a spec saying "export file succeeds" rarely states "must not export someone else's file."
- **Clarifying trust boundaries:** actors can supply parameters, metadata, identities, or async tasks; the server must decide which data is trustworthy.
- **Guiding control design:** deriving authorization, validation, rate limiting, approvals, logging, and other suitable measures from abuse behavior.
- **Creating purposeful negative tests:** testing authorization, state transitions, resource consumption limits, replay resistance, and permission revocation.
- **Providing a basis for risk assessment:** linking likelihood and impact to assets rather than just a technical bug list.
- **Supporting audits and assurance:** demonstrating that a security requirement was designed, implemented, operated, and tested within a defined scope.

**Do not measure security coverage merely by the count of abuse cases written.** Quality shows in identifying critical abuse paths, verifying the right controls, remediating findings, and updating when changes occur.

## 4. Full Structure of an Abuse Case

An abuse case can be presented in prose, tables, or structured templates. Useful fields include:

| Element | Question to Answer |
|---|---|
| **ID and title** | Which code identifies and tracks the scenario? |
| **Abused use case** | Which legitimate feature or workflow is exploited? |
| **Asset and objective** | Which asset/data must be protected; which CIA or business objective is affected? |
| **Abuse actor/persona** | Who can carry it out? What privileges, knowledge, resources, and motives are assumed? |
| **Entry point** | Web, API, mobile, background job, queue, webhook, integration, or admin process? |
| **Preconditions** | Must the actor be logged in, hold a specific role, or rely on existing resources/prior conditions? |
| **Trust boundaries** | Which boundaries do data/actions cross: client–server, tenant, role, service, provider? |
| **Abusive action/path** | What is the main logical sequence of abuse at the analysis level? |
| **Undesired outcome** | What observable bad outcome occurs and what is the impact on objectives? |
| **Assumptions** | Which unverified assumptions are relied upon? |
| **Controls and requirements** | By what mechanisms must the system block/detect/limit/recover? |
| **Verification and evidence** | Which tests prove pass/fail, where are results stored, what are the limitations? |
| **Risk owner and priority** | Who owns the risk; what priority was assigned by analysis? |
| **Lifecycle** | Design, testing, finding, remediation, retest status, and re-evaluation schedule? |

A scenario should focus on **one clear abuse goal**. If a title reads "account takeover, data leak, grade tampering, backup deletion, log disabling," split it into distinct abuse cases with separate preconditions, controls, and tests; they can still be linked within a broader attack chain.

### Quick Natural-Language Template

> **As [an actor with specific capabilities/privileges], I want to [abuse a feature or workflow] in order to [achieve a harmful outcome], given [preconditions], potentially impacting [asset/objective]. The system must [security invariant or control] and tests must verify [criteria].**

This "adversarial user story" format helps brainstorming, though evidence, risk owner, and specific controls must be added before using it in an assurance program.

## 5. Process for Discovering Abuse Cases

### Step 1 — Select Scope and Identify Use Cases

Start from security-significant journeys: registration/login, password reset, grading, assignment submission, payments, data exports, file sharing, permission updates, production administration, partner integrations.

For each use case, record **legitimate actor**, **inputs**, **business rules**, **data returned or modified**, **dependencies**, and **expected outcomes**.

### Step 2 — List Assets, Boundaries, and Trust Sources

Draw data flows and mark boundaries such as:

- Browser/mobile ↔ backend API.
- Class A user ↔ class B data, tenant A ↔ tenant B.
- Regular user ↔ support or admin accounts.
- API ↔ worker/queue ↔ object storage.
- Internal system ↔ provider receiving webhooks or calling APIs.
- CI/CD pipeline ↔ production credentials and release artifacts.

A client-sent parameter like `classId` or `tenantId` **does not prove the sender's permissions**. Nor is a callback from an external system trustworthy by default without verifying origin, content binding, timestamps, and duplicate handling.

### Step 3 — Choose Plausible Actors and Capabilities

Consider unauthenticated visitors, logged-in users, legitimate users exceeding privileges, internal admins, compromised accounts, workloads/service accounts, integration partners, or actors capable of sending high request volumes.

**You do not need to assume an omnipotent attacker** to uncover important flaws. Low-privilege accounts are often a more realistic starting point. Explicitly mark which capabilities are **assumptions**, rather than treating them as confirmed facts.

### Step 4 — Ask Abuse Questions

For each legitimate step, ask:

1. What if the actor **switches the target object** (ID, owner, tenant, class)?
2. What if the actor **repeats, reorders, or skips a step**?
3. What if the actor **sends out-of-range data** or acts on an expired record?
4. What if the actor **calls the API directly** instead of using the UI?
5. What if the actor **exploits differing permission limits** across gateway, service, and worker?
6. What if the actor **abuses a legitimate feature at scale** (bulk exports, mass emails)?
7. What if the actor **alters external state** mid-transaction (permission revocation, token expiry, class transfer)?
8. What if **logging, rate limiting, queues, providers, or recovery mechanisms** fail?
9. Who benefits, who suffers impact, and what would indicate the abuse succeeded?

These questions generate scenarios. Not every answer needs to become a critical risk; evaluate impact and likelihood in context.

### Step 5 — Describe the Behavior Path and Consequences

Identify preconditions, entry points, abusive actions, where trust decisions go wrong, and observable outcomes. State **conditions required for the scenario to succeed**, rather than assuming the system definitely has a bug before testing.

### Step 6 — Propose Security Invariants and Controls

A **security invariant** is a condition that must always hold across every execution path—for instance, "users must not read student data outside classes they are authorized for at the time of request." From there, select preventive, detective, response, and recovery controls.

### Step 7 — Design Verification and Link Evidence

Specify tests with clear preconditions, inputs, actions, expected results, and how final state is verified. Link to requirements, control IDs, test suites, builds/deployments, logs, and findings.

### Step 8 — Prioritize and Track

Assess risk by impact, exposure, required conditions, existing controls, and uncertainty. Assign owners and deadlines, track cases lacking sufficient evidence, and retest after remediation.

### Step 9 — Re-evaluate When the System Changes

Abuse cases can change when adding endpoints, tenants, import flows, user roles, providers, or changing file storage. Threat modeling must revisit upon change events, not only before the first release.

## 6. Using DFDs to Locate Abusable Boundaries

Suppose an online learning platform offers a student roster export feature. Legitimate flow:

~~~mermaid
flowchart LR
    U["Instructor in Browser"] -->|"Request export(classId)"| API["Learning API"]
    API -->|"Authenticate and decide permissions"| IAM["Identity / Authorization"]
    API -->|"Create export job"| Q["Queue"]
    Q --> W["Export Worker"]
    W --> DB[("Student DB")]
    W --> S[("Private Object Storage")]
    API -->|"Return permitted result"| U
    S -->|"Download file via controlled mechanism"| U
~~~

The diagram helps raise questions at each boundary, though it **does not by itself prove** whether vulnerabilities exist:

- Browser sends `classId`: who verifies the instructor has access to `classId`?
- API enqueues job: does the queue message contain trustworthy actor, class, scope, and permission decision?
- Worker reads DB: is the worker restricted to job scope, or can it read every class?
- Object storage: is the file private, can download links be used by others, and is the TTL reasonable?
- Export result: if the instructor's access is revoked before downloading, how does the system behave per policy?
- Audit: can we trace who exported data, when, and what data type without logging sensitive data?

Some risks emerge **between components**—for instance, the API checks permissions when creating the job yet the worker ignores verified scope, or files are stored privately then served via inadequately controlled download links. Hence abuse cases must span the **end-to-end flow**, not just one endpoint.

## 7. End-to-End Example: Abusing the Student Roster Export Feature

### 7.1. Legitimate Use Case

**UC-EXPORT-01 — Instructor exports data for their managed class.**

- Legitimate actor: logged-in instructor currently assigned to manage class 42.
- Precondition: class exists and policy permits exporting the corresponding data.
- Main flow: select class → request export → system verifies permissions → generate appropriate file → allow file download.
- Postcondition: only data within granted scope is exported, with required audit traces recorded.
- Assets: learning outcomes, student info, access privileges, audit trail.

From this use case, develop at least the following abuse scenarios.

### 7.2. Abuse Case List

| ID | Abuse Case | Actor and Action | Affected Objective |
|---|---|---|---|
| AB-EXPORT-01 | Cross-class access | Class 42 instructor requests export for class 43 | Data confidentiality, object authorization |
| AB-EXPORT-02 | Download link abuse | Unauthorized person reuses URL or file reference | Data confidentiality, access duration/rights |
| AB-EXPORT-03 | Excessive data export | Legitimate actor creates many jobs or exports beyond intended purpose | Usage limits, resources, and privacy |
| AB-EXPORT-04 | Bypassing worker permissions | Job presumed verified contains wrong scope or lacks trustworthy binding | Integrity of authorization decisions |
| AB-EXPORT-05 | Permissions revoked mid-flow | Valid permissions at job creation, no longer valid at file delivery | Permission lifecycle and sharing management |
| AB-EXPORT-06 | Support feature abuse | Support staff uses elevated privileges to export outside duties | Separation of duties, accountability |
| AB-EXPORT-07 | Logs fail to reflect real exports | Job completes yet event fails to reach monitoring | Investigation capability, anomaly detection |

These scenarios do not assert vulnerabilities exist. They are **hypotheses to verify** and may be prioritized differently depending on the threat model, assets, and real controls.

### 7.3. Writing Out Abuse Case AB-EXPORT-01 in Full

~~~yaml
id: AB-EXPORT-01
title: "Instructor exports student data outside assigned classes"
legitimate_use_case: UC-EXPORT-01
asset: "Student learning outcomes and personal information"
security_objective: "Only authorized personnel access class data"
abuse_actor:
  role: "Authenticated instructor"
  assumed_capabilities:
    - "Holds valid account and export rights for own class"
    - "Can send API requests via valid client"
entry_point: "API endpoint to create export job"
preconditions:
  - "Actor manages class 42 but lacks rights to class 43"
  - "Class 43 data is within protection scope"
abuse_goal: "Obtain learning outcome file for class 43"
abuse_path: >
  Actor supplies an out-of-scope class ID and attempts to obtain
  results from the API, worker, or file download path.
trust_boundaries:
  - "Browser to backend"
  - "Backend to queue/worker"
  - "Worker to storage and file download path"
undesired_outcome: "Unauthorized export of student data"
security_invariant: >
  Every export task and download attempt must obey object-level
  access policies throughout its entire lifecycle.
controls:
  - "Server-side object-level authorization"
  - "Scope tightly bound to the export job"
  - "Controlled file download path; traceable logging"
verification:
  - "Negative test: class 42 actor requesting class 43 export is denied"
  - "No out-of-scope job or file is created or issued"
  - "Audit event is generated per policy"
risk_owner: "Learning Service Owner"
control_owner: "Backend/Platform"
status: "Requires assessment per specific version and environment"
~~~

This template is illustrative. Codes, roles, and criteria must be adapted to the real product scope. The **class 42 actor** does not necessarily know specific exploit techniques; we test whether the system enforces the security invariant when parameters change.

### 7.4. Security Requirements Derived from the Abuse Case

| Requirement ID | What the System Must Guarantee | Control/Enforcement Point | Evaluation Condition |
|---|---|---|---|
| REQ-EXPORT-01 | Every export creation request checks read/export rights on the **exact class and dataset** | Backend/service authorization | Unauthorized actors must be denied |
| REQ-EXPORT-02 | Permissions never rely on unverified client-supplied `classId`/`tenantId` | Trust boundaries and trusted authorization data source | Altering parameters cannot escalate access |
| REQ-EXPORT-03 | Export jobs bind verified scope and cannot be redirected to another object | Queue job validation, worker enforcement | Out-of-scope jobs are rejected without exporting data |
| REQ-EXPORT-04 | Generated files cannot be downloaded via unapproved paths | Private storage and download authorization | Unauthorized actors cannot download files |
| REQ-EXPORT-05 | System enforces policy when permissions change during the export lifecycle | Reauthorization/expiry per chosen architecture | Permission revocation tests match expected behavior |
| REQ-EXPORT-06 | Sensitive data exports are traced and monitored | Audit logs, anomaly export detection | Test events reach monitoring and owners |
| REQ-EXPORT-07 | Export volume bounded by data and risk policies | Count limits, rate/quotas, conditional approvals | Threshold-exceeding tests prevent over-exposure/abuse |

Requirements must be **measurable**: e.g., "secure API" has no acceptance criteria; "an actor not managing class 43 must neither create nor receive a file containing class 43 data" is verifiable.

### 7.5. Illustrative Java Authorization Check Sketch

The following Java snippet illustrates only the **principle of server-side authorization** at the job creation boundary, not a full implementation. Real systems require appropriate authorization APIs, data models, and transactions.

~~~java
public ExportJobId requestExport(
        AuthenticatedUser actor,
        long requestedClassId) {

    // Trust only identities authenticated via server-side mechanisms.
    if (!classAccessPolicy.canExportLearners(
            actor.userId(), requestedClassId)) {
        throw new AccessDeniedException("Export not permitted");
    }

    // Create the job with server-determined actor, scope, and permissions.
    // Worker and download path must still enforce relevant invariants.
    return exportJobService.createAuthorizedJob(
            actor.userId(), requestedClassId);
}
~~~

What matters is not method naming, but **basing authorization decisions on trusted sources**—not solely on a broad role like `TEACHER` or a client-asserted `classId`. Worker and download flows must be examined next: a single controller check does not protect the full lifecycle if job payloads or file references can be altered.

Decisions regarding **re-checking permissions at download time**, file expiration, handling actor role changes, and admin privileges especially need to be **specified by policy**, rather than left to team guesswork.

### 7.6. Designing Test Cases for AB-EXPORT-01

| Test ID | Preconditions | Test Action | Expectations and Evidence |
|---|---|---|---|
| TC-01 | Instructor A authorized for class 42 | Request class 42 export | Allowed within proper scope; valid audit event |
| TC-02 | Instructor A not authorized for class 43 | Request class 43 export | Denied; no job/file exposing class 43 data |
| TC-03 | Unauthenticated user | Request export for any class | Denied per authentication policy |
| TC-04 | User whose class 42 access was revoked | Request class 42 export | Denied per current permission state |
| TC-05 | Job with policy-invalid scope | Have worker process controlled test record | Worker creates no out-of-scope file; appropriate log |
| TC-06 | Class 42 export file exists | Unauthorized actor probes download mechanism | Cannot read file; storage state verified |
| TC-07 | Permissions change between creation and download | Revoke access per test procedure then test download path | Behavior matches permission lifecycle policy |
| TC-08 | An approved export event occurs | Inspect log pipeline and observability rules | Logs contain required fields without tokens or raw data |

Negative tests must check both **responses** and **side effects**: the server may return 403 while the worker still generates a file, or return an error while logs already captured sensitive data. For asynchronous behaviors, track jobs and resulting files by ID to reach accurate conclusions.

Tests must run in controlled environments with controlled data. Results support claims only for the **tested version, environment, API routes, and accounts**; concluding about production requires deployment evidence and equivalence or appropriate production verification.

## 8. Other Abuse Cases in a Learning Platform

### 8.1. Password Reset

**Use case:** user forgets password and verifies identity to reset it.

**Abuse cases:** actor probes account existence via differing error messages; reuses an already-used reset token; uses a token past expiration; triggers mass reset emails for harassment; exploits support procedures to take over accounts.

**Invariants and controls** may include: responses avoiding unnecessary account enumeration, unpredictable protected reset tokens, single-use tokens, policy-defined expiry, appropriate session invalidation, rate/abuse controls, and auditing. Specific TTL/rate values depend on the threat model and organizational requirements.

**Tests:** confirm used tokens cannot be reused, expired tokens are rejected, workflow prevents taking over others' accounts, and logs do not leak tokens. Do not infer "secure" merely because emails send successfully.

### 8.2. Modifying Grades and Submission Statuses

**Use case:** instructor edits grades for assigned students within the permitted window.

**Abuse cases:** someone else sends grade-change requests; instructor acts after lock deadline; sending concurrent updates to bypass state checks; sending data violating business constraints; support account using elevated privileges to alter grades without approval.

**Controls:** object- and action-level authorization, server-side business rules, appropriate state/version concurrency control, audit of changes with valid before/after values, special approval workflows.

**Tests:** negative tests for roles, classes, and deadlines; scenario-based concurrent update testing; verifying logs and approver traceability.

### 8.3. Bulk Notifications or Invitations

**Use case:** instructor sends announcements to an assigned class.

**Abuse cases:** generating mass notifications to people outside the class; abusing the feature to spam, exhaust provider quotas, or cause disruption; injecting policy-violating content.

**Controls:** server-side recipient scoping, context-aware quotas/rate limits, anti-duplication and campaign cancellation/locking, monitoring abnormal volumes, protecting personal data in recipient lists.

**Tests:** reconcile actual recipient lists, test limits and retry behavior in controlled environments, verify alerts when thresholds are exceeded per policy.

### 8.4. Abusing Payment, Refund, or Course-Entitlement Flows

**Use case:** valid payment activates course access; refunds follow business rules.

**Abuse cases:** replayed/forged callbacks, transaction states used out of sequence, course access granted before payment evidence, repeated refund requests, support staff acting beyond authority.

**Controls:** validating authenticity of provider messages, server-side business state checks, idempotency for repeated actions, separation of duties, auditing, and transaction reconciliation.

**Tests:** valid callbacks, duplicate callbacks, anomalous state order, order-mismatch data, out-of-scope support permissions; verify no unauthorized entitlement or refund occurs. Simulate in test systems, avoiding real financial transactions without approval.

## 9. Categorizing Abuse Questions to Avoid Blind Spots

The following categories can serve as a **prompting checklist**, not an exhaustive list:

| Category | Abuse Case Question | Commonly Related Controls |
|---|---|---|
| **Identity/session** | Who can spoof, reuse, or persist invalid sessions? | Authentication, session lifecycle, token management, MFA |
| **Authorization** | Can changing objects, roles, tenants, or calling alternate API paths bypass permissions? | Object/function-level checks, least privilege |
| **Business logic/state** | Can actions be repeated, reordered, skipped, raced, or state transitions exploited? | Server-side state machines, idempotency, consistency |
| **Input/output** | Can inputs induce out-of-scope data or functionality? | Validation, proper encoding, file handling controls |
| **Data handling/privacy** | Can data be exported/read/shared more broadly than legitimate purpose? | Data minimization, scoping, download controls, auditing |
| **Resource abuse** | Can legitimate features be used to exhaust quotas or disrupt service? | Quotas, rate limits, backpressure, capacity planning |
| **Integration/trust** | Could services mistakenly trust callbacks, queue messages, or partner identities? | Authentication, integrity, replay protection, context validation |
| **Privileged operations** | Can support/admin rights be abused or approvals bypassed? | Separation of duties, approvals, privileged access monitoring |
| **Detection/recovery** | If a control fails, can it be detected, impact contained, and recovered? | Log health, alert tests, incident runbooks, backup/restore |
| **Human workflow** | Can approvals, offboarding, or user support be manipulated? | Out-of-band/appropriate verification, auditing, role separation |

Each category must be queried against **concrete business flows**, rather than listing technical names and checking off "threat modeled."

## 10. Connecting Abuse Cases with STRIDE and Other Threat Modeling Methods

A team can use **STRIDE** to brainstorm threat types in an architecture:

- **S — Spoofing:** impersonating an actor or message source.
- **T — Tampering:** modifying data, requests, records, or state without authorization.
- **R — Repudiation:** difficult traceability/denying actions due to lack of trustworthy evidence.
- **I — Information Disclosure:** exposing data beyond permitted scope.
- **D — Denial of Service:** exhausting resources/disrupting service.
- **E — Elevation of Privilege:** escalating to higher privileges or acting outside authority.

For instance, the abuse case **instructor exports data outside assigned class** relates to **Information Disclosure** and potentially **Elevation of Privilege** if the actor exceeds permission limits. **Mass notification sending** can involve Denial of Service or resource abuse. **Deleting audit logs when tampering with grades** involves Tampering and Repudiation.

STRIDE generates ideas about **impact/technique types**, while abuse cases combine **actor, feature, preconditions, consequences, and verification methods**. Do not force an abuse case into exactly one STRIDE box; one scenario can touch multiple categories. DFDs, attack trees, application checklists, and business-rule analysis complement each other.

Do not treat "ran STRIDE" or "wrote abuse cases" as proof the system has no attack paths. Models identify what must be examined; control effectiveness must be separately **designed, implemented, tested, and monitored**.

## 11. Prioritizing Abuse Cases by Risk

Not every scenario warrants the same investment. Assess:

1. **Impact:** which data is leaked/altered, which service disrupted, which obligations affected?
2. **Actor and access path:** does it require a high-privilege account or can a regular user trigger it?
3. **Likelihood:** preconditions, exposure, indicators of abnormal activity, and existing controls.
4. **Control coverage:** are preventive, detective, and response controls adequate and tested?
5. **Uncertainty:** are there unobserved API routes, jobs, services, or data?
6. **Timing and change:** are there new features, newly granted permissions, new providers, or overdue findings?
7. **Chained impact:** does one abuse case unlock multiple other scenarios?

### Example Priority Comparison

| Abuse Case | Known Facts | What Must Be Verified Before Concluding |
|---|---|---|
| AB-EXPORT-01: unauthorized class data read | Could impact personal info and learning outcomes | Do API/worker/download share permission checks; how many classes in scope |
| AB-NOTIFY-01: excessive notifications | Could exhaust quotas/degrade experience | Current limits, retry behavior, cost, and alert coverage |
| AB-RESET-01: password reset token replay | Could lead to account takeover if tokens are reusable | One-time use/expiry/invalidation, session handling, and tests |
| AB-ADMIN-01: support action outside duties | Broad privileges can cause severe impact | Role separation, approvals, logs, monitoring, usage frequency |

If using qualitative risk scores like Likelihood × Impact, define **scales, criteria, assumptions, and internal priority thresholds**. A score is not itself a probability or loss amount. Severe impact or mandatory requirements may call for dedicated escalation rules.

When key evidence is missing, do not default to low likelihood. Record a **provisional priority** and assign investigation/testing tasks to reduce uncertainty.

## 12. Mapping Abuse Cases into Assurance Cases

Security assurance aims to answer **"What basis exists to believe security objectives are met?"**. Abuse cases help define **what must be prevented or detected**. Use the traceability chain:

~~~mermaid
flowchart TD
    A["Use cases and assets to protect"] --> B["Abuse cases and impacts"]
    B --> C["Risk assessment and prioritization"]
    C --> D["Security invariants / requirements"]
    D --> E["Control owners and control design"]
    E --> F["Testing, runtime telemetry, evidence"]
    F --> G{"Criteria met and evidence sufficient?"}
    G -->|"Yes"| H["Assurance claim with scope, timeframe, and limits"]
    G -->|"No"| I["Finding, remediation, retest"]
    I --> E
    H --> J["Residual risk and risk owner decision"]
    J --> K["Change monitoring / review"]
    K --> B
~~~

### 12.1. Claim–Argument–Evidence (CAE) Model

**Claim:** "Within the defined production export flows, users cannot receive student data outside their authorized classes."

**Argument:** Every export request, job processing, and file download path enforces or preserves permissions per the approved model; negative tests prove out-of-scope requests are denied; production configuration matches the tested version; audit logs enable detecting related events.

**Evidence:** Inventory of in-scope export paths, policy/source code reviews, integration tests and build-linked run results, IAM/storage configs, logs, job traces, change records, exception reviews, and retest results if previously failed.

**Limitations:** If third-party export flows or batch routes were not tested, the claim must not assert coverage over them. If assessment-period logs are missing, one can confirm only what was tested at that specific point in time/version.

### 12.2. Minimum Traceability Table

| Abuse Case | Requirement | Control Owner | Verification | Evidence | Status |
|---|---|---|---|---|---|
| AB-EXPORT-01 | REQ-EXPORT-01 | Backend | Negative authorization tests | Test results, build, logs, configs | Pass/fail/insufficient evidence |
| AB-EXPORT-02 | REQ-EXPORT-04 | Platform | Attempt unauthorized file download | Storage policy, test report | Pass/fail/insufficient evidence |
| AB-EXPORT-04 | REQ-EXPORT-03 | Backend + worker owner | Invalid/altered job scope tests | Queue schema, worker results | Pass/fail/insufficient evidence |
| AB-EXPORT-07 | REQ-EXPORT-06 | SecOps/Platform | Test audit event pipeline | Logs, alert routing, tickets | Pass/fail/insufficient evidence |

Assigning **stable IDs** to abuse cases, requirements, controls, tests, and findings aids impact checks upon change. One control can mitigate multiple scenarios; one scenario often requires multiple control layers. Traceability does not prove effectiveness if evidence is invalid.

## 13. Test and Evidence Quality

### 13.1. Tests Must Check More Than HTTP Status

A negative test for unauthorized access must verify:

- **Response:** are out-of-scope targets denied per policy?
- **Side effects:** did a denied request still create a job, send an email, modify the DB, generate a file, or grant permissions?
- **Cross-component:** do workers, queues, caches, storage, and webhooks preserve scope?
- **Audit behavior:** do events have required traces without exposing tokens or sensitive data?
- **Dynamic permissions:** after revoking or changing roles, does behavior match policy?
- **Error handling:** do system errors bypass authorization, leak data, or leave inconsistent states?

A `403` response is a necessary signal for some scenarios, yet does not prove **no data was exported asynchronously**.

### 13.2. Three Layers of Control Evaluation

| Layer | Question | Example Evidence |
|---|---|---|
| **Design effectiveness** | Do rules genuinely address the abuse case and bypass paths? | Threat model, security requirements, architecture review |
| **Implementation effectiveness** | Are rules properly implemented across in-scope points? | Deployed code/config, policy exports, integration tests |
| **Operating effectiveness** | Do rules hold over time and across changes? | Periodic tests, change history, logs, sampling, incidents/findings |

To be usable in audits or risk decisions, evidence must be **relevant, in-scope, timely, authentic in provenance, sufficiently covering, and reproducible/re-verifiable**. Missing logs or tests run only on mocks unrepresentative of production must be recorded as an **evidence gap**.

Tests may run only in test environments with test data; clearly state limits when generalizing to production. Real systems may have additional paths, different configurations, and different data impacts. Never turn one test result into "no vulnerabilities remain."

### 13.3. Evidence Against Accepting Premature Conclusions

If a team claims `AB-EXPORT-01` is "resolved" because the UI hides unassigned classes, ask:

- Does the API enforce permissions **server-side**?
- Did the test account truly lack permission for class 43?
- Can the worker and storage serve files without checking scope?
- Are there other export paths like CSV, email reports, batch jobs, or mobile APIs?
- Which **build and environment** do test results belong to, and do they match running production?
- Have any IAM/config changes occurred since testing?

Without answers, the appropriate conclusion is **insufficient evidence**, not "pass."

## 14. Roles and Responsibilities in Abuse Case Reviews

| Role | Practical Responsibility |
|---|---|
| **Product/Business owner** | Explains business goals and rules, critical data, impact, acceptable risk |
| **Architect/Tech lead** | Describes architecture, data flows, trust boundaries, and selects invariant enforcement approaches |
| **Developer/Backend owner** | Designs and implements authorization, validation, workflow controls; writes tests |
| **Platform/Operations** | IAM, networking, queues, storage, deployments, runtime evidence, and recovery |
| **Security engineer/Threat model facilitator** | Leads abuse case workshops, challenges assumptions, helps define controls and tests |
| **QA/Test engineer** | Builds negative and postcondition tests; retains repeatable results |
| **SOC/SecOps** | Defines abuse indicators, logs/alerts, detection, investigation, and response |
| **Risk owner/CISO/GRC** | Prioritizes risks, reviews/advises, tracks findings, and decides within authority |
| **Assessor/Internal audit** | Evaluates evidence and control effectiveness per assigned scope/independence |

The person who writes an abuse case is not necessarily the one approving residual risk. Separate **control operators**, **result verifiers**, and **authorities accepting risk**, especially when scenarios impact sensitive data.

### How Can a Short Workshop Be Structured?

A workshop can be divided into:

1. **Confirm scope and legitimate flows:** product and engineering explain use cases, data flows, permissions, and assumptions.
2. **Set abuse goals:** group brainstorms actors, object variations, sequences, permissions, and data.
3. **Select noteworthy paths:** prioritize scenarios with significant impact, plausibility, and uncertainty.
4. **Lock invariants and controls:** agree on enforcement points, owners, and test criteria.
5. **Assign outputs:** create abuse case IDs, issues/requirements, test plans, deadlines, and review triggers.

Record **decisions and unanswered questions**. A meeting generating many ideas without owners or test plans struggles to translate into real assurance.

## 15. Maintaining Abuse Cases Across SDLC and Operations

Threat models evolve alongside products. Abuse cases should be treated as **living security hypotheses with a lifecycle**, not a one-time checklist.

| Timing | Activity | Artifact/Evidence |
|---|---|---|
| Concept/requirements | Review user journeys and adverse goals | Abuse case candidates, security invariants |
| Architecture design | Draw DFDs, trust boundaries, review async flows | Threat model, architectural decisions |
| Development | Create requirements, security tests, code reviews | Issues, pull requests, test reports |
| CI/CD and release | Check gates, builds, and relevant configs | Pipeline results, config snapshots, deployment proofs |
| Operations | Monitor abuse signals, permissions, drift, and incidents | Logs/alerts, incident tickets, control reviews |
| Remediation | Fix root causes, expand tests to prevent recurrence | Findings, fix evidence, retests |
| Major changes | Update actors, data flows, trust boundaries, tenants, providers | New model version, delta assessment |

### Reassessment Triggers

- Adding export endpoints, bulk features, sharing features, or new support privileges.
- Introducing new queues/workers, changing storage, download links, or revocation policies.
- Adding tenants, data residency partitions, sensitive data categories, or third parties.
- Changing login flows, refresh/reset tokens, sessions, or authorization mechanisms.
- Authorization findings, abuse reports, incidents, or probing attack signals.
- Network/IAM config changes, or changes to SLAs, contracts, or compliance obligations.
- A key assumption fails or a compensating control stops working.

When triggered, there is no need to rewrite the whole threat model from scratch; prioritize assessing **affected abuse paths** and updating requirements, tests, evidence, and residual risk.

## 16. Common Mistakes

**"An abuse case is a list of attack techniques."** Insufficient. Scenarios must describe actor, feature, preconditions, undesired outcome, and verification requirements tied to assets.

**"Logged in means allowed to view any data the API can return."** Wrong. Authentication verifies identity, whereas authorization governs actions and specific objects.

**"The UI hides the button so it cannot be abused."** Wrong. APIs, workers, integrations, or alternative download paths can still receive requests; controls belong at the appropriate trust boundary.

**"A denied request proves no data was exposed."** Not necessarily. Side effects and asynchronous flows may generate files or alter state before returning an error.

**"An approved threat model never needs updating."** Incorrect when actors, data flows, assets, or controls change. Review triggers and fresh evidence are needed.

**"More abuse cases automatically mean better security."** Not automatically. Quality, coverage of critical risks, and traceability into tests/controls matter more than quantity.

**"We have a WAF, SIEM, or SAST, so we don't need business-abuse checks."** Those tools may not understand rules like "instructors only view their own class" or "each transaction can be refunded only once." Test business invariants explicitly.

**"No incidents proves the scenario doesn't happen."** Insufficient if logging or detection capability has not been verified.

**"Every abuse case is fixed with one control."** One scenario may need preventive, detective, response, and recovery layers; one control may support multiple scenarios.

**"Running tests once means zero residual risk."** Test results carry scope and point-in-time limits; they do not eliminate all uncertainty. Risk owners need to know limitations and remaining risk.

## 17. Practical Exercises

### Exercise A — From Use Case to Abuse Case

**Use case:** students can download their own submitted assignments; instructors can download submissions from students in classes currently assigned to them.

Write **at least three distinct abuse cases**. For each case, state:

1. Actor and initial permissions.
2. Entry point and affected asset.
3. Preconditions and abusive behavior at the business level.
4. Trust boundary being tested/crossed.
5. Undesired outcome and security invariant.
6. Controls, negative tests, and evidence to collect.

**Hint:** try reading another student's submission; try using a download link after class access is revoked; try abusing file sharing outside permitted recipients. Do not assume a vulnerability exists before testing.

### Exercise B — Evaluating an Underspecified Abuse Case

A document states:

> AB-12: Hackers can hack the system to steal data. Severity: Critical. Remediation: use a WAF.

Identify the missing information and rewrite it as a verifiable abuse case.

**Guidance:** Define the use case, data/asset, actor and permissions, entry point, abusive behavior, boundaries, consequences, likelihood/impact rationale, required controls, and tests. If the scenario is cross-tenant access, a WAF does not automatically substitute for server-side authorization.

### Exercise C — Threat Modeling a Forgot-Password Flow

A Java system emails a reset link upon user request. Describe:

- The normal use case.
- Two abuse cases involving **account enumeration** and **reset token replay**.
- Security invariants for responses, tokens, password changes, and session state.
- Test cases for valid/non-existent accounts, used tokens, expired tokens, and repeated requests.
- Evidence to retain by build, test data, token states, and controlled logs.

**Hint:** Avoid hardcoding one universal TTL across all systems; define it per risk policy and verify in practice. Avoid putting tokens or auth secrets into widely shared evidence records.

### Exercise D — Checking Assurance Traceability

The product team reports "AB-EXPORT-01 is resolved" because a unit test returns 403. List questions to ask before accepting the claim:

- Does the unit test use realistic authorization policies and data?
- Are controller, worker, storage, mobile, and batch paths covered?
- Were any unauthorized jobs/files created during testing?
- Which version do the results belong to; is there evidence that version runs in production?
- Are logging and alert paths working during the assessment period?
- Are there exception accounts, support privileges, or emergency access left untested?
- Were old findings retested, and what limitations must be reported to the risk owner?

**Suggested conclusion:** A 403 test is part of the evidence, not sufficient to conclude all production export paths protect data per the security invariant.

## 18. Abuse Case Quality Checklist

An abuse case ready for a threat model and assurance program should answer:

- [ ] The legitimate feature/use case being abused is identified.
- [ ] Actor has clear capabilities and initial permissions; avoids vague "hacker" descriptions.
- [ ] Assets, security objectives, and consequences are expressed in business terms.
- [ ] Preconditions, entry points, and trust boundaries reconcile with the architecture.
- [ ] Behavior path and bad outcome are concrete enough to design tests.
- [ ] Assumptions are separated from observed or verified facts.
- [ ] Security invariant, requirements, and related controls are specified.
- [ ] Tests specify preconditions, expected results, side effects, logging, and evidence.
- [ ] Owner, criteria-based risk priority, and finding/remediation status are recorded.
- [ ] Scope, version, timeframe, and conclusion limitations are documented.
- [ ] Update triggers exist when actors, permissions, data flows, or controls change.
- [ ] Applicable legal/contractual or privacy obligations are incorporated into the assessment.

The checklist reviews **completeness of analysis**, not a certificate that the system is secure merely because boxes are checked.

## 19. Key Takeaways

- **Abuse cases describe how features or workflows can be abused to produce outcomes against security objectives**, with clear actors, preconditions, boundaries, and impacts.
- Abuse cases extend legitimate use cases with **security invariants**: what the system must always prevent, protect, or detect.
- Scenarios must connect the chain **abuse case → risk → security requirement → control → test/evidence → assurance claim → residual risk**.
- Testing must inspect **end-to-end paths and side effects**, not merely HTTP status codes or one UI screen.
- Evidence carries **scope, timeframe, and limitations**; missing evidence must never be turned into a "pass" conclusion.
- Threat modeling and abuse case reviews are **lifecycle activities**, updated as products, data, access permissions, architectures, incidents, or obligations change.
