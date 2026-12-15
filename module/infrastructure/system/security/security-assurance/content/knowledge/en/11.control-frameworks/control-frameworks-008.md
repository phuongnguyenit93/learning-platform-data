# Control Dependency: Dependencies Between Security Controls in a Security Assurance Program

## 1. Why Understand Dependencies Between Controls?

A system may list many security controls: identity authentication, permission checks, encryption, data partitioning, audit logs, alerting, backups, and incident response procedures. Yet **the presence of individual controls alone does not prove a system is secure**. One control's effectiveness often depends on an identity, configuration, service, data source, person, or another control. If an underlying condition breaks, seemingly independent defense layers can fail together.

Examples in a multi-tenant SaaS system:

- An API calls an authorization service to decide profile read rights. If that service fails to respond, the app **allows access by default**, defeating the authorization control.
- The database is encrypted, yet the application service uses a key with overly broad permissions; compromising the service identity weakens both encryption and data-access isolation.
- The system writes audit logs, yet never ships events to monitoring or lacks on-call responders, so **detection and response** fail despite logging being enabled.
- Daily backups run, yet the decryption key needed for recovery lives solely inside the lost system; **recovery** cannot meet its objective during an actual incident.

**Control dependency** is a relationship in which **a control's operability, security effectiveness, or ability to prove effectiveness** relies on another condition or control. Analyzing dependencies exposes **single points of failure, common-mode failures, bypass paths, fail-open/fail-closed behavior, cyclic dependencies, and supplier dependencies**.

In the **Control framework** chapter of **SECURITY_SECURITY_ASSURANCE**, this topic supports the core learning objective: building an **evidence-based evaluation** that a system meets security objectives—from risk analysis, requirements, and controls to testing, audits, finding remediation, and continuous governance in development and operations.

**After this lesson, learners will be able to:**

1. Accurately describe direction and dependency type between two security controls.
2. Build a **control dependency graph** connecting assets, risks, requirements, controls, foundational conditions, and owners.
3. Identify **single points of failure, common-mode failures**, fail-open/fail-closed behavior, dependency cycles, and vendor dependencies.
4. Design tests covering both a control and the assumptions/dependencies governing its effectiveness.
5. Integrate dependency verification outcomes into risk registers, control catalogs, audits, release decisions, and remediation plans.

## 2. Defining Dependency Relationships Clearly

Suppose we have two controls:

- **CTRL-AUTH-02**: backend authorization denies tenant A users from reading tenant B records.
- **CTRL-ID-01**: authenticates and supplies trusted identity/tenant context to the backend.

We say **AUTH depends on ID** when authorization requires trusted identity data supplied by ID. Arrow convention used throughout this lesson:

> **A → B means “A depends on B.”** A is the *dependency-consuming control*; B is the *foundational condition or control*. When B fails, inspect whether A still meets its objective.

Note that other documents may reverse arrow direction. In real projects, annotate arrow direction on diagrams and in schemas rather than guessing from drawings.

### 2.1. Dependencies Are Not Necessarily Direct API Calls

| Relationship Type | Meaning | Example | What Must Be Verified |
|---|---|---|---|
| **Functional/runtime** | Control needs a running service/component. | Authorization needs an identity provider or policy store. | When the dependency times out/errors, is behavior safe? |
| **Trust/data** | Control relies on trusted input data. | Authorization relies on a verified tenant claim. | Could client-supplied tenant IDs or expired claims slip in? |
| **Configuration/enforcement** | Control needs deployed, enforced configuration. | Private storage needs accurate IAM and public-access settings. | Does effective policy diverge from IaC? |
| **Cryptographic/key** | Data protection or recovery needs key/certificate management. | Restoring encrypted backups needs accessible keys with proper rights. | Can data be decrypted if primary infrastructure is lost? |
| **Monitoring/response** | Detection/response needs signals, ingestion, and responders. | Alerts need logs, rules, delivery paths, and on-call staff. | Do events reach on-call staff on time with enough context? |
| **Process/governance** | Control needs approvers, resources, or procedural preconditions. | Sensitive change approvals need tiers and backup approvers. | Who decides off-hours? Is there a valid trail? |
| **Assurance/evidence** | Concluding on a control requires evidence of another component. | Assessing authorization needs token tests and the running policy version. | Does evidence match build/environment/scope and remain fresh? |
| **External/supplier** | Control relies on third parties or shared services. | OTP service, cloud key management, partner log storage. | Commitments, liability bounds, uptime status, and fallbacks? |

For **evidence dependencies**, distinguish carefully: a missing test report can make a control **inconclusive**, without proving the technical control is broken. Conversely, an identity provider unable to verify tokens can genuinely stop the control from **receiving trusted data**. These two situations need different actions and status labels.

### 2.2. Distinguishing Dependencies From Simple Associations

- **Dependency:** authorization requires verified identity decisions; losing that condition can prevent authorization from operating properly.
- **Complementary:** authorization blocks access; auditing/monitoring aids detection and investigation. Both serve a common goal, yet authorization does not need logging to succeed on every request to deny access.
- **Redundant/alternative:** two mechanisms serve the same objective when one fails, **provided** failover is proven and they share no common failure point.
- **Sequential workflow:** deployment follows code review; this is a workflow link, needing clarity on whether deploys are **blocked** if review fails.
- **Standard reference:** two controls appearing in the same control framework does not prove a technical dependency.

Do not draw every control into a fully connected mesh. Every edge needs **a verifiable reason**: what essential condition does B provide A, and what happens when B breaks?

## 3. Control Framework, Control Catalog, and Dependency Map

A **control framework** helps organizations standardize control scope, objectives, and management. Organizations may reference **ISO/IEC 27001 and ISO/IEC 27002**, **NIST SP 800-53**, sector obligations, or internal standards. None of these replace understanding **actual system architecture**.

Three information layers serve distinct roles:

| Layer | Question Answered | Output |
|---|---|---|
| **Control framework** | Which groups of objectives and controls must be governed and considered? | Catalog of domains, objectives, applicability conditions, and org requirements. |
| **Control catalog / implementation register** | Which specific controls are designed, deployed, owned, and tested? | Control IDs, risk/requirement refs, owners, statuses, evidence. |
| **Control dependency map** | Which components does each control's effectiveness or verification depend on, and where do failures propagate? | Directed graph, edge types, failure modes, tests, and owners. |

**Never imply a standard mandates a dependency graph** without checking authoritative clauses. A graph is a practical engineering/governance tool to grasp architecture and organize verification. Organizations must still confirm standard versions, actual obligations, and corresponding evidence.

### 3.1. Why Framework Mapping Alone Is Insufficient

A sheet showing “authentication = implemented, authorization = implemented, logging = implemented, backup = implemented” feels complete. Yet it fails to answer:

1. Does authorization trust tenant attributes from the token?
2. If the authorization service times out, does the API allow or deny?
3. Do logs actually reach alerting, and who receives them?
4. If the key system breaks, can backups be decrypted for restore?
5. If a pipeline is compromised, how many controls rely on artifacts that pipeline produced?

A dependency map adds **relationships between controls** onto the control list; it does not replace testing or risk analysis.

## 4. Dependency Patterns to Recognize

### 4.1. Sequential Chain

One control depends on another, forming a chain:

```text
CTRL-APP-AUTHZ -> CTRL-IDENTITY -> CTRL-TOKEN-VALIDATION -> KEY-TRUST

Convention: left requires right. Authorization needs trusted identity;
identity needs token validation; token validation needs trusted keys/certs.
```

Losing one component does not mean **data automatically leaks**. For example, when token validation fails, the API may fail closed—protecting confidentiality while lowering availability. Examine **failure behavior** before deciding which risks are impacted.

### 4.2. Multiple Simultaneous Conditions (AND)

A sensitive CSV store meets its objective only when **(a)** private IAM policy holds, **(b)** file generation preserves tenant isolation, and **(c)** the download path verifies permissions. When all are required, losing any one opens a leak path.

For AND relationships, never conclude “2/3 conditions pass, so the control is 67% passing.” Outcomes depend on **concrete behavior and acceptance criteria**.

### 4.3. Conditional Alternatives (OR)

For instance, an identity verifier has two trusted public-key sources under an approved key-rotation process. When one source goes down, verification may still succeed via the remaining valid source. However, confirm they are **genuinely independent**—not sharing the same DNS, admin privileges, root keys, or distribution channel prone to simultaneous outage.

**Never assume two differently named services are independent backups.** Failover design, negative tests, admin permissions, and drill evidence are required.

### 4.4. Conditional Dependencies

A control needs a dependency only in certain modes. For example, extra verification applies on logins from new devices or sensitive financial operations. The dependency graph must note **activation conditions**, avoiding confusion when routine checks see the control inactive.

### 4.5. Common-Mode Failure

Two functionally separate controls may share a single underlying factor:

- Both **application authorization** and **storage policy** rely on the same unverified client-supplied tenant claim.
- Both **backups and audit logs** use the same key in a key store that becomes inaccessible during an incident.
- Both **code scanning and deployment attestation** depend on the same overly privileged runner.
- Two alerting channels rely on a single broken notification config.

If the shared factor breaks or is compromised, **multiple defense layers weaken simultaneously**. Never count “control counts” as independent barriers when evaluating residual risk.

### 4.6. Cyclic Dependencies (Cycles)

For example, a key-issuing service requires authentication from the identity service, while the identity service needs the key-issuing service to decrypt secrets at startup. This cycle causes a **bootstrapping deadlock**, preventing recovery if both restart together.

Not every cycle is wrong (some systems design controlled bootstrap sequences), yet **initialization paths, emergency permissions, runbooks, and recovery drills** are essential. Never silently break cycles by allowing authentication bypasses.

### 4.7. Cross-Layer Dependencies

A release decision may depend on **CI tests**, CI on **runner accounts**, runners on **IAM**, and release evidence on **log/artifact stores**. Dependencies span beyond a single microservice across organizations, vendors, and approval workflows.

## 5. How to Represent a Control Dependency Graph

A directed graph can include **control nodes**, **dependency nodes** (services/people/keys), **risk/requirement references**, and edges stating conditions.

```mermaid
flowchart TD
    AUTHZ["CTRL-AUTHZ: object permission checks"] -->|"needs trusted identity context"| ID["CTRL-ID: identity verification"]
    AUTHZ -->|"needs effective permission policy"| POLICY["CTRL-IAM: policy and role assignment"]
    EXPORT["CTRL-EXPORT: protect CSV files"] -->|"needs creator restriction"| AUTHZ
    EXPORT -->|"needs file-store permissions"| STORAGE["CTRL-STOR: private storage"]
    MON["CTRL-MON: detect anomalous exports"] -->|"needs signals"| LOG["CTRL-LOG: audit events"]
    MON -->|"needs responders"| SOC["OPS: on-call schedule and playbook"]
    RESTORE["CTRL-REC: data recovery"] -->|"needs data"| BACKUP["CTRL-BKP: valid backups"]
    RESTORE -->|"needs keys during disaster"| KMS["CTRL-KEY: key management and recovery"]
```

**Reading the diagram:** each arrow runs from the control *needing* the condition to the component *providing* it. For instance, **CTRL-REC → CTRL-KEY** means recovery relies on key availability/management. Diagrams capture **design assumptions**, not proof those dependencies operate properly.

### 5.1. Good Edges Need Metadata

| Edge Attribute | Example | Verification Value |
|---|---|---|
| **From / To** | `CTRL-EXPORT -> CTRL-STOR` | Identifies consumer and provider. |
| **Relation type** | `runtime_enforcement` | Clarifies whether failure hits runtime or only evidence. |
| **Why/contract** | “File download path must block public reads.” | States a testable design condition. |
| **Condition** | “When exporting CSVs holding sensitive data.” | Prevents misjudging non-applicable cases. |
| **Failure mode** | Storage policy widened outside IaC. | States how the dependency actually fails. |
| **Impact if failed** | Unauthorized CSV reads possible. | Reconnects to risk scenarios and impact tiers. |
| **Fallback/mitigation** | Temporarily disable exports; block direct access. | Approved exposure-reduction measure. |
| **Verification** | Effective IAM check + negative download test. | Mandatory evidence for the edge, not just nodes. |
| **Owner / review trigger** | Cloud owner; policy or download endpoint changes. | Ensures maintenance and re-testing on context shifts. |

Not every edge needs a dozen fields. Small systems can record at least **from, to, reason, failure behavior, owner, and test/evidence**. High-risk paths should add conditions, transitive dependencies, monitoring thresholds, and incident plans.

## 6. Practical Steps to Build a Dependency Map

### Step 1 — Lock Scope and Assurance Objective

Specify product, environment, version, assets, data, security objectives, and risk IDs. For example, “Assess **cross-tenant denial** on the export API in release X” beats “Map dependencies for all security.”

### Step 2 — Inventory Expected Controls

Reconcile control catalogs, policies, architecture, and runtime. For each control record **ID, control objective, preventive/detective/recovery type, owner, design status, implementation, and evidence**.

Include **procedural controls** like change reviews, approver segregation, key rotation, incident response, and vendor checks. Pure code analysis often overlooks these.

### Step 3 — Ask “Which Conditions Must Hold for This Control to Work?”

For each control, trace backward:

1. Which inputs must be trusted, and where do they originate?
2. Which services, keys, configs, networks, and permissions must be available?
3. Are there alternate paths or control bypasses?
4. Must any human/role act within a timeframe?
5. Which tools and test scope do passing conclusions rely on?
6. If a dependency drops, does the control **fail-open**, **fail-closed**, degrade safely, or behave unpredictably?

### Step 4 — Draw Edges and Check Transitive Dependencies

Add `A → B` edges with rationale. Follow `B` to uncover `C` and `D`. Pay special attention to **hub nodes many controls rely on**, such as identity providers, KMS, CI runners, runtime policies, or monitoring channels.

You do not need every internal package/function. Pick detail sufficient to understand **harm paths and security decisions**. Links unrelated to control effectiveness or evidence belong in operational diagrams.

### Step 5 — Review Failure Propagation and Independence

Tabulate: **how** a dependency fails, **how** controls are impacted, consequences on confidentiality/integrity/availability/traceability, whether fallbacks exist, detectability, and recovery. Two preventive controls can fail together on one forged identity; two backups become useless if tied to one lost key.

### Step 6 — Design Verification Plans for Critical Edges

Pick tests targeting the **exact dependency mechanism**: wrong-tenant tokens, policy-service timeouts, lost IAM rights, unavailable keys, dropped log events, unreached on-call responders, restores without decrypt keys. Run tests in **controlled, authorized environments** without unplanned production disruption.

### Step 7 — Connect Risks, Findings, Decisions, and Continuous Operations

When a dependency breaks, update affected controls, risk registers, findings, actions, evidence, and decision authorities. Once fixed, **retest both the dependency and upstream controls**: confirming an IdP works does not prove authorization handled tokens right.

## 7. Case Study: Control Chain of a Multi-Tenant HR SaaS

**Learning context:** an HR SaaS service manages profiles, payroll, export APIs, CSV files in object storage, and auditing. Tenant A and tenant B must stay isolated; users hold HR, viewer, and support roles. Backend uses an identity provider, authorization service, database, background jobs, cache, and storage.

### 7.1. Risks and Control Objectives

| Risk ID | Scenario | Security Objective | Control Objective |
|---|---|---|---|
| **R-01** | Tenant A user accesses CSV belonging to tenant B. | Data confidentiality and access restriction. | Only subjects authorized for the right tenant/object may create and download exports. |
| **R-02** | Under-privileged user alters payroll bank account. | Transaction integrity. | Sensitive updates must verify backend permissions and approval states. |
| **R-03** | Unauthorized export goes undetected in time. | Traceability and impact reduction. | Maintain audit signals, detection rules, responders, and playbook actions. |
| **R-04** | Unable to restore database post-incident. | Availability and recoverability. | Restore meets business-approved RTO/RPO under representative conditions. |

### 7.2. Control Catalog and Critical Dependencies

| Control ID | What Objective Does It Enforce? | Direct Dependencies to Govern | Suitable Evidence |
|---|---|---|---|
| **C-ID** | Verify identity and trusted claims. | Trusted keys/certs, verifier config, token lifecycle. | Valid/invalid/simulated tokens, signature/issuer/audience checks per context and build. |
| **C-AUTHZ** | Decide permissions per tenant and object. | C-ID, effective policy source, trusted resource attributes. | Wrong-tenant/role tests, dependency failures, and all endpoints. |
| **C-DB** | Scope queries and data permissions. | Trusted tenant context, DB roles/policies, connection config. | Cross-tenant query attempts, effective grants, app-path tests. |
| **C-EXPORT** | Prevent out-of-scope CSV creation/download. | C-AUTHZ, C-DB, C-STORE, job context, and download paths. | Job tests, URL/download checks, storage rights, synthetic files. |
| **C-STORE** | CSV store private and readable only by authorized identities. | IAM, effective resource policy, link-issuance config. | Effective policies and negative access tests. |
| **C-CACHE** | Never return another tenant/role's cached data. | Trusted tenant/role context, cache keys/invalidation. | Cache hit/miss, role-change, and cross-tenant data tests. |
| **C-AUDIT** | Log traceable events without leaking data. | Source signals, log transport, write/retention permissions. | Synthetic events and records in controlled log stores. |
| **C-DETECT** | Detect and handle anomalous export activity. | C-AUDIT, rules/alerts, on-call staff, action rights. | End-to-end alert tests to recipients, triage, and response. |
| **C-WORKFLOW** | Enforce authorized approvals for payroll account edits. | C-ID, C-AUTHZ, state machine, and audit. | Step-skipping, self-approval, race, and duplicate-transaction tests. |
| **C-BACKUP** | Protect recoverable data copies. | Storage, scheduler, rights, keys, config, monitoring. | Backup reports and accessible valid copies. |
| **C-RESTORE** | Recover within RTO/RPO. | C-BACKUP, KMS/keys, runbooks, emergency accounts, recovery infra. | Restore drills measuring actual time and data loss. |
| **C-RELEASE** | Permit releases only when security conditions pass. | Tests/reports, CI artifact integrity, finding status, approval authority. | Gate reports, build IDs, and release decisions. |

**This table does not assert controls pass.** It is a hypothesis requiring verification in a hypothetical system. Sharing one service never turns every feature into equivalent controls; each needs its own objectives and criteria.

### 7.3. Analyzing a Critical Edge: C-EXPORT → C-AUTHZ

Suppose C-EXPORT creates a file when the API replies “allowed.” If permissions are checked **only at job creation** while a user's access is revoked before download, design must decide between **re-checking at download** or short-lived, tightly bound links with revocation. No single answer fits every product; base it on data model, impact, and requirements.

Test cases:

1. Tenant A principal creates own export and downloads right file (positive).
2. Tenant A principal requests tenant B's file; must be denied (negative).
3. Same tenant lacking permissions; must be denied by backend.
4. Permissions revoked between creation and download; behavior must obey approved revocation policy.
5. Authorization dependency times out or returns unverifiable data; must never open access to sensitive files.
6. Direct access to storage URL bypassing the app; must never leak unauthorized data.

### 7.4. Analyzing a Common-Mode Failure: C-DB and C-EXPORT

Suppose both DB queries and export jobs use `tenantId` from request parameters. C-DB filters by tenant and C-EXPORT checks tenant in payload, yet both trust an attribute **chosen by the caller**. Two rows in a table do not form two independent barriers.

**Better design:** derive tenant from verified identity, verify permissions against objects and data scope; jobs receive verified context instead of arbitrary parameters; test both sync/async paths. For databases, consider technology-appropriate supplemental partitioning controls and test bypass paths.

### 7.5. Analyzing a Detective Dependency: C-DETECT → C-AUDIT → Logging System

If the API emits events yet the log shipper stops, C-DETECT loses signals. If alerts route to an unstaffed inbox, **detection–response** still fails. Test end-to-end with timestamped synthetic test data, checking alert arrival time, recipients, and response actions.

**Never equate logging with detection.** Logging is a foundation; detection and response are separate controls with distinct outputs.

## 8. Analyzing Dependencies Under Incidents and Failure Modes

A failed dependency can affect **different security objectives differently**. For example, when the identity provider drops:

| Design on Dependency Failure | Confidentiality / Integrity | Availability | Assurance Assessment |
|---|---|---|---|
| **Fail-open:** skip permission checks on sensitive requests. | Severe compromise possible. | Requests may keep running. | Fails control objective for sensitive access. |
| **Fail-closed:** deny without trusted decision. | Usually preserves permission boundaries better. | Feature disruption possible. | Must test both security and availability impact. |
| **Designed graceful degradation:** use valid cached context/policy within strict bounds, time, and scope. | Depends on safeguards against stale/revoked rights. | May preserve partial availability. | Requires tight criteria, expiry/revocation tests, and proper approval. |
| **Undefined behavior:** varies by error or code branch. | Unreliable conclusions. | Unpredictable. | Mark unverified; prioritize tests and reviews. |

**Fail-closed does not absolve review.** In safety-critical or vital operational systems, total denial can also cause serious harm. Design safe degraded modes **with governance-approved scope and limits**, never using “availability” as an excuse to open sensitive data.

### 8.1. Useful Analytical Techniques

- **Qualitative Failure Mode and Effects Analysis (FMEA):** what breaks, impact on controls and system, detection, mitigation.
- **Fault trees / attack paths:** which AND/OR conditions lead to harm, and are there common failure points?
- **Dependency walk:** pick a critical control and trace direct/indirect dependencies.
- **Tabletop exercises:** simulate losing IAM, KMS, monitoring, or vendors; verify decision-makers and runbooks.
- **Controlled fault injection:** in authorized environments, inject dependency timeouts/errors to prove safe reactions.

Avoid computing failure odds by **multiplying control probabilities** lacking reliable data or proven independence. Dependency structures, failure conditions, and evidence offer greater governance value than pseudo-precise decimals.

### 8.2. Failure Mode Table for the Case Study

| Dependency / Failure Mode | Affected Controls | Potential Consequence | Tests & Measures to Inspect |
|---|---|---|---|
| Untrusted tenant identity claim. | C-AUTHZ, C-DB, C-EXPORT, C-CACHE. | Mass cross-tenant data leaks, wrong permission scope. | Negative tests with forged claims; verify attribute sources and object rights. |
| Authorization service timeout. | C-AUTHZ, C-EXPORT, C-WORKFLOW. | Fail-open risks leaks/edits; fail-closed causes outages. | Authorized fault injection; check fallbacks, logs, availability targets. |
| Storage policy drifts to public. | C-STORE, C-EXPORT. | Unauthorized CSV reads. | Runtime effective policy, negative downloads, drift detection. |
| Log forwarding channel stalls. | C-AUDIT, C-DETECT. | Delayed detection, missing forensic trails. | End-to-end event-to-alert, monitor log pipeline health. |
| KMS/keys unavailable in disaster. | C-BACKUP, C-RESTORE, and key-reliant services. | Unreadable backups, missed recovery. | Restore drills under infra-loss conditions, check emergency access. |
| Mis-scoped CI runner or artifact registry. | C-RELEASE, test evidence, deployed components. | Untrusted artifacts, bypassed gates. | Runner permissions, provenance, change approvals, artifact checks. |

## 9. Verifying Dependencies in Security Assurance

### 9.1. Three-Layer Verification: Design, Implementation, Operation

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Is the `A → B` link understood? When B breaks, does A fail safely and satisfy risk scenarios? | Architecture/DFDs, control specs, design reviews, failure-mode tables. |
| **Implementation** | Are dependency and fallback mechanisms built into the right version? | Code/IaC reviews, configs, artifacts, dependency paths, and lib/service versions. |
| **Operating effectiveness** | At test time/period, does A genuinely work when B is healthy, faulty, or unreachable? | Negative/integration/fault tests, runtime policies, monitoring, drills, verifiers. |

An approved dependency diagram **does not prove** conditions are implemented. Passing tests on staging do not prove production shares identical policies, keys, or rights.

### 9.2. Control Passes While Dependency Is Unknown: How to Conclude?

Suppose C-AUTHZ passes tests on the detail endpoint, yet trust of tenant claims from export jobs remains unverified. The accurate conclusion is **“Passes within tested detail scope; export dependency unverified,”** not “System authorization passes.”

Statuses to maintain:

| Status | Usage |
|---|---|
| **Verified effective in scope** | Sufficient evidence supports effectiveness within tested scope and period. |
| **Partially effective** | Some paths/conditions pass; others fail or remain uncovered. |
| **Implemented, unverified** | Code/configs exist yet needed behavior remains untested. |
| **Failed** | Evidence shows control or dependency misses criteria. |
| **Unknown/insufficient evidence** | Lacks reliable information to conclude; needs owner and verification plan. |
| **Not applicable with reason** | Substantiated basis that link does not apply to specific asset/condition. |

**N/A is never a disguise for missing evidence.** If a dependency applies yet tools lack read rights or reports expired after changes, mark unverified/unknown rather than pass.

### 9.3. Dependency Test Matrix

| Test ID | Test Situation | Expected Result | Key Evidence |
|---|---|---|---|
| **DEP-T01** | Tenant A user accesses tenant B's export. | Denied; zero sensitive data/metadata leaked. | Build, test tenants, API path, expected/actual. |
| **DEP-T02** | Forged or unverified tenant claim. | Distrust client attributes; deny without trusted identity context. | Safe token/test fixtures, verifier behavior. |
| **DEP-T03** | Authorization dependency times out. | Deny sensitive request or enter approved degraded mode; operational signal emitted. | Fault scenario, results, alerts, scope. |
| **DEP-T04** | Download storage via unauthorized identity. | Cannot download out-of-scope CSV, even bypassing API. | Effective policy, negative access test with dummy file. |
| **DEP-T05** | Log/alert forwarding stalls. | System detects monitoring outage and responds per playbook. | Timestamped synthetic events, latency, recipients. |
| **DEP-T06** | Restore backup when primary key access is lost. | Recovery meets RTO/RPO or logs finding and remediates. | Drill, test permissions/keys, timing/data loss. |
| **DEP-T07** | User rights revoked while export job runs. | Follows approved revocation policy; zero unauthorized disclosure. | Permission timeline, job/download outcomes. |
| **DEP-T08** | IaC is valid yet runtime policy drifted out-of-band. | Drift detected and risk-assessed/remediated. | Before/after snapshots, check results, alerts, actions. |

Fault-injection checks must run in **controlled, authorized environments** to avoid unplanned production outages. If production drills are required, prepare rollback plans, authorized approvers, and safety monitoring.

## 10. Dependencies and Recoverability: The Backup–KMS–IAM Case

**Risk R-RESTORE-01:** payroll stops when the database breaks; backups exist yet cannot be read due to lost decryption keys or recovery permissions.

Common dependencies:

```mermaid
flowchart TD
    R["CTRL-RESTORE: service recovery"] --> B["CTRL-BACKUP: usable copies"]
    R --> K["CTRL-KMS: usable keys in incident"]
    R --> I["CTRL-IAM: authorized recovery permissions"]
    R --> H["Recovery infra / network"]
    R --> O["Runbooks, on-call, and approvals"]
    B --> K
    I --> O
```

Paths **CTRL-RESTORE → CTRL-KMS** and **CTRL-BACKUP → CTRL-KMS** show two halves of recovery sharing a dependency on key management. If decryption keys live solely inside the lost database, backups hold zero recovery value regardless of copy count.

### 10.1. Conditions to Verify

1. **Backup completeness and availability:** copies hold needed data/metadata and can be fetched from recovery environments.
2. **Key management:** decrypt permissions and key material can recover safely without abusing unprotected copies.
3. **Emergency IAM:** recovery identities hold least privilege, remain reachable when primary services break, and are audited.
4. **Standby infrastructure:** services, networks, DNS, secrets, and dependent configs can be stood up per runbook.
5. **People/process:** trained, reachable staff authorized to execute/approve recovery within target windows.
6. **Evidence:** restore drills measure recovery time and data loss against **business-approved** RTO/RPO.

### 10.2. Properly Bounded Conclusions

“Backup job succeeded” proves only that a copy was created per the job's checks. “Restore drill passed in a representative environment” supports recoverability **under drill conditions**, without claiming every disaster scenario works. Document **untested conditions** such as full-region loss, unreachable keys, or absent approvers.

## 11. Assessing Dependency Impact and Prioritizing Actions

A dependency feeding many controls often deserves high priority, yet **edge count alone** does not determine severity.

### 11.1. Prioritization Questions

- Which **risk scenarios and security objectives** does the dependency affect? What is the worst impact?
- On failure, will controls **fail-open, fail-closed, or degrade**? Do impacts differ across confidentiality, integrity, and availability?
- How many services/tenants/features genuinely rely on it? Is there a wide **blast radius**?
- Does a **tested independent fallback** exist, or is it only documented?
- How quickly can a broken condition be detected and fixed?
- On which **version/environment** was evidence tested for validity and reliability?
- Do mandatory obligations, active incidents, or business timing raise urgency?

### 11.2. Illustrative Prioritization Table

| Dependency | Impact Scope | Failure Effect | Confidence | Priority Action |
|---|---|---|---|---|
| **Verified tenant claims** | Authorization, DB filtering, exports, multi-tenant caches. | Mass confidentiality breach if layers trust forged claims. | Lacks thorough negative tests. | Test and fix trust source immediately per risk thresholds; inspect data paths. |
| **Private object storage** | CSV download path. | File exposure if policy turns public. | Runtime check shows drift. | Reduce exposure, investigate access signs, fix and retest. |
| **Monitoring pipeline** | Alerting and investigation of export activity. | Slow detection/response, missing evidence. | Logs exist yet lacks end-to-end alert tests. | Test signal path, on-call recipients, and response times. |
| **DR-available KMS** | Backups/restores, key-reliant services. | Missed recovery during disasters. | Untested under region-loss conditions. | Design/drill recovery per need; prepare emergency access plan. |

In this example, a **runtime policy currently permitting public access** demands rapid action based on impact, even if it has fewer graph edges than the identity provider. Conversely, a high-degree node backed by tested independent fallbacks and strong evidence is not automatically top priority.

### 11.3. Never Discount Risk Multiple Times Across Co-Dependent Controls

Suppose a team records:

- C-AUTHZ lowers likelihood from 4 to 3.
- C-DB lowers it further from 3 to 2.
- C-EXPORT lowers it further to 1.

If all three rely on **the same unverified tenant claim**, sequential score reductions lack independent justification. Analyze the **overall harm path and common-mode failures** rather than multiplying control reductions like independent probabilities.

Under qualitative or semi-quantitative scoring, explaining evidence and limitations matters more than attractive numbers. **Current residual risk** reflects evidenced present effectiveness; **target residual risk** is the expected post-fix state not yet verified.

## 12. Dependency Register Template for Projects

Visual graphs aid discussion; a **dependency register** manages versions, owners, tests, and findings. Below is an illustrative YAML template (**not a mandatory standard schema**). IDs, scores, and service names are for study only:

```yaml
dependency_id: "DEP-HR-EXPORT-01"
model_version: "2026-Q4-v1"
service: "HR SaaS"
environment: "production"
relation_direction: "consumer_depends_on_provider"
consumer_control:
  id: "CTRL-EXPORT"
  objective: "Only authorized subjects receive export files"
provider_control:
  id: "CTRL-AUTHZ"
  objective: "Verify permissions by tenant and object"
relation:
  type: "runtime_enforcement"
  required_when: "Creating or downloading CSVs containing HR data"
  contract: "Authorization decisions must rely on verified identity"
  assumptions:
    - "All export/download paths pass through approved enforcement"
    - "Actual policy data stays consistent with usage rights"
  failure_modes:
    - id: "F-01"
      cause: "Authorization service timeout"
      expected_behavior: "Deny when permissions cannot be verified"
      impact: "May disrupt exports yet never auto-grant access"
    - id: "F-02"
      cause: "Untrusted tenant claim"
      expected_behavior: "Deny and emit investigation signal"
      impact: "If bypassed, cross-tenant exposure risk"
risk_refs: ["R-01"]
requirement_refs: ["REQ-AUTH-01"]
verification:
  design_review_ref: "DESIGN-REVIEW-11"
  tests: ["DEP-T01", "DEP-T02", "DEP-T03", "DEP-T07"]
  evidence_refs: ["EVIDENCE-AUTHZ-18"]
  scope: "Export API, download, and job in specified build"
  result: "pending_verification"
  confidence: "low"
ownership:
  consumer_owner_role: "Engineering lead"
  provider_owner_role: "Identity/authorization team"
  assurance_verifier_role: "Security QA"
  risk_owner_role: "Product risk owner"
governance:
  next_review: "Per approved schedule"
  event_triggers:
    - "Identity provider or policy change"
    - "New export API added"
    - "BOLA finding or incident"
  finding_refs: []
  decision_ref: "DECISION-HR-12"
```

### 12.1. Separate Control Status From Dependency Status

A control catalog may list `CTRL-AUTHZ = implemented`, while dependency record `DEP-HR-EXPORT-01 = pending_verification` because evidence is lacking that **export jobs** always invoke authorization properly. Never auto-sync both to “passing.”

On every update, log **who**, **when**, **what changed**, **which evidence**, and **which conclusions are affected**. Docs containing sensitive architecture, access paths, unpatched bugs, or secrets must be access-controlled and avoid copying real customer data.

### 12.2. Traceability Chain

```text
THREAT-T01   Tenant A user attempts downloading tenant B export
  RISK-R01   Cross-tenant record exposure
  REQ-01     Check permissions by tenant + object
  CTRL-EXP   Export protection control
    DEP-01   CTRL-EXP -> CTRL-AUTHZ
    DEP-02   CTRL-EXP -> CTRL-STORE
    DEP-03   CTRL-AUTHZ -> CTRL-ID
  TEST-01    Cross-tenant negative access test
  TEST-02    Policy dependency timeout
  EVID-01    Build, environment, test outcomes, effective policy
  FIND-01    Export bypasses authorization on one path
  ACTION-01  Fix bypass path and retest
  DEC-01     Risk owner decides within authority
```

This chain lets reviewers trace from **security objectives** down to **dependencies and evidence**, rather than merely asking “is the control turned on?”

## 13. Governing Responsibilities and Third-Party Dependencies

### 13.1. Who Is Accountable for a Dependency?

Do not assume the upstream control owner holds authority to fix every downstream dependency. Engineering owns export code, yet the **identity team** owns token validation and the **cloud platform team** owns storage policies.

| Activity | Risk owner/PO | Security/GRC | Engineering | Platform/Ops | QA/Assessor | Leadership |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Define system risks and requirements | **A** | **R** | R | C | C | I |
| Build control catalog, dependency map, scope bounds | C | **A/R** | R | R | C | I |
| Design app control enforcement points | C | C | **A/R** | R | C | I |
| Design and maintain shared IAM/KMS/logging controls | C | C | R | **A/R** | C | I |
| Verify dependencies and failure behavior | I | C | R | R | **A/R** | I |
| Update findings and assurance conclusions | C | **A** | R | R | **R** | I |
| Accept residual risk within authority | **A** | **R** | C | C | C | I |
| Decisions exceeding product risk owner authority | **R** | **R** | C | C | C | **A** |
| Review resourcing and enterprise common failure points | **R** | **R** | C | C | C | **A** |

**This RACI is an example only**; organizations must assign actual teams and delegate authority properly. Each activity needs one clear A and at least one R; split rows by control when teams hold differing authority. Testers do not automatically accept business risk; vendors operating controls do not absolve the organization from overseeing its own risks.

### 13.2. Vendors as Critical Dependencies

Suppose the organization uses an external identity provider:

- The **Provider** is responsible for operating contracted services and meeting committed terms.
- The **Integration team** is responsible for validating tokens, issuer/audience, key rotations, timeouts/fallbacks, and compatibility testing.
- **Security/GRC** evaluates vendor evidence, unproven assumptions, and incident plans.
- The **Risk owner** decides residual risk treatment within authority, never treating vendor contracts or certificates as proof every integration is secure.

A third-party audit report or attestation supports assurance **within the evaluated scope, timeframe, and service type**, without proving our own integration configs. When changing vendors, APIs, or shared duties, update the dependency map and verification plan.

### 13.3. Procedural and People Dependencies

When a control requires on-call response within target timeframes, you need **after-hours backups, live schedules, response privileges, and drills**. An email saying “alert sent” does not prove action occurred. Similarly, exception approvals need authorized approvers, conditions, expirations, and coverage during absences.

## 14. Change Management and Dependency Drift

A dependency graph is a **living model**. An edge can lose validity when configurations, versions, permission structures, or data paths shift.

### 14.1. Review-Triggering Events

| Trigger | Which Dependencies May Shift? | Outputs to Update |
|---|---|---|
| Add export endpoint, cache, or batch job. | Authorization bypasses and storage permissions. | Data flows, new edges, permission tests. |
| Change identity provider, claim mapping, or key rotation. | C-ID, C-AUTHZ, C-WORKFLOW. | Trust assumptions, fallbacks, token tests. |
| Update Kubernetes/IaC/cloud policies. | IAM/network/storage enforcement. | Declared/effective state, drift evidence, risks. |
| Change log/SIEM system or on-call team. | C-AUDIT, C-DETECT, response. | End-to-end alert tests, runbooks, owners. |
| Change backup store/KMS or DR region. | C-BACKUP, C-RESTORE. | Restore drills, rights/keys, and RTO/RPO targets. |
| Audit, pentest, incident, or test failure. | May uncover undocumented dependencies or false assumptions. | Findings, root causes, revised graph, and retests. |
| Release gate alters artifact source or CI runner. | C-RELEASE and pipeline evidence reliability. | Supply-chain controls, permissions, and provenance. |

### 14.2. Integrating With CI/CD and Change Management

Practical workflows can require:

1. PRs affecting authentication/authorization, IAM, storage, logging, KMS, backups, or pipelines must include a **dependency impact check**.
2. When adding/changing data paths, update the graph or note why it stayed unchanged.
3. Run required tests for both **direct controls** and **downstream consumers** impacted by the modified dependency.
4. Retain artifacts/builds, evidence, reviewers, changes, and unverified conditions.
5. Authorized roles decide releases within their scope; never waive mandatory rules merely because one partial gate turned green.
6. Post-deploy, inspect effective state, watch for drift, and reassess when alerts or incidents occur.

### 14.3. Assessing Impact of a Small Change

Suppose the identity team modifies tenant-claim mapping logic. To them, it looks like a minor edit. The dependency map shows **C-AUTHZ, C-DB, C-EXPORT, and C-CACHE** all depend on that claim. Thus regression testing must expand to **cross-tenant access and cache/export paths**, not stop at identity-service unit tests.

Conversely, editing an alert rule that does not touch tenant claims does not require retesting every system control; scope efforts by **real relationships and consequences**.

## 15. Metrics for Evaluating Dependency Management

Metrics hold value only when stating **denominator, scope, source, timestamp, and evidence quality**:

| Illustrative KPI/KRI | Calculation or Observation | What Not to Infer |
|---|---|---|
| **Dependency coverage** | Critical controls with reviewed dependency maps / total critical controls in scope. | Having a graph does not mean edges are verified. |
| **Edge verification coverage** | Critical edges with valid tests/evidence / total critical edges needing checks. | Stale or wrong-environment evidence does not prove current state. |
| **Unknown dependencies** | High-impact links with unclear type, owner, or failure behavior. | Few Unknown rows may mean poor inventory, not a safe system. |
| **Common-mode findings** | Unmitigated/unverified shared failure points / total identified points. | Rising counts may reflect sharper analysis. |
| **Dependency change review** | High-impact changes reviewed & retested / total in-scope changes. | PRs tagged “reviewed” without running needed tests. |
| **Cascading failure recovery** | Drill results when a key dependency fails vs. targets. | One passing drill does not prove all disaster scenarios. |
| **Finding closure by verification** | Dependency findings retested in right scope / total due findings. | Ticket “Done” does not equal verified effective. |
| **Supplier evidence freshness** | External dependencies with period-valid evidence / total in-scope external dependencies. | Provider reports do not prove customer integration configs. |

For example, “100% of controls have owners” says nothing about data protection if **the CSV export control relies on a forged claim**. Quality assessments must factor in the **impact of unverified dependency paths** rather than merely counting rows/edges.

## 16. Common Pitfalls in Dependency Analysis

| Mistake | Why It Misleads Conclusions | Improvement |
|---|---|---|
| Treating controls as independent checkboxes. | Misses shared dependencies and bypass paths. | Build risk-driven graphs; verify critical edges. |
| Drawing every loose relation as a dependency. | Noisy graphs, hard to prioritize. | Each edge needs rationale, condition, and failure behavior. |
| Omitting arrow direction. | Readers misread who depends on whom. | State `A → B` convention on all diagrams and schemas. |
| Confusing evidence dependencies with runtime dependencies. | Missing reports mislabeled as broken controls or vice versa. | Tag edge types; distinguish unknown from failed. |
| Counting two controls sharing an identity claim as two independent layers. | Underestimates common-mode failures. | Inspect trust sources and transitive dependencies. |
| Checking only fail-open, ignoring fail-closed availability. | Solutions can cause severe outages. | Review all CIA goals and safe degraded modes. |
| Testing controls only when dependencies are healthy. | Misses timeouts, stale data, permission errors, lost keys. | Test authorized fault conditions with rollbacks and monitoring. |
| Closing a dependency finding without retesting consumers. | Consuming paths may still bypass or mis-handle. | Regress upstream controls across impact scope. |
| Trusting backups without testing KMS and DR access. | Backups cannot decrypt/restore in incidents. | Drill with real dependency constraints and measure RTO/RPO. |
| Assessing vendors via generic certs without checking integration. | Misses consumer-side obligations. | Map shared duties and test integration behavior. |
| Lowering current residual risk for planned fallbacks. | Intended design does not prove effectiveness. | Separate target vs. current; retest before concluding. |
| Putting live tokens/real data inside graphs and evidence. | Control records become leak vectors. | Restrict access, sanitize data, use evidence refs. |

## 17. Practical Exercise: Dependency Analysis for a Payment Platform

**Scenario:** a multi-tenant payment platform has APIs to create transactions, edit payout accounts, partner webhooks, processing jobs, a database, secrets manager, logs, backups, and CI/CD. Existing mechanisms include token authentication, authorization, two-step approvals, audit events, fraud alerts, encrypted backups, and restore runbooks.

During review, the team discovers:

- One service reads the tenant ID from a client-sent header and passes it to both DB queries and report-generation jobs.
- The identity verification service occasionally times out; how the payout-account edit endpoint responds is unclear.
- The webhook checker and audit processor share one broad-permission credential.
- The log store records events, yet no alert test to the on-call team exists.
- Backups and recovery data depend on keys inside the same infra region that recently changed, with no DR drill run.
- CI gates run application tests without reconciling active IAM configurations.

**Execute in order:**

1. **Define objectives and risk scenarios:** list assets, confidentiality/integrity/availability/traceability goals, and at least five risk scenarios.
2. **Build a control catalog:** define at least eight control IDs, objectives, owners, and current design/implementation/evidence states.
3. **Draw a dependency graph:** use `A → B` convention, at least ten edges; tag runtime/data/evidence/governance types and write one explanatory sentence per edge.
4. **Spot common-mode failures:** at least three shared failure points or transitive dependencies that could weaken multiple controls.
5. **Analyze failure behavior:** for IdP timeout, lost KMS access, and broken log pipeline, assess fail-open/fail-closed and impacts across CIA goals; specify permitted degraded modes.
6. **Design tests:** at least six negative/positive/fault-injection or restore drills with expected outcomes, evidence, scope, timing, and verifiers.
7. **Classify statuses:** implemented-but-untested controls, wrong-environment dependency tests, actual control failures; distinguish Partial/Unknown/Failed.
8. **Prioritize remediation:** justify by impact, blast radius, confidence, and urgency—not merely edge count or fix cost.
9. **Decisions:** assign control/action owners, risk owners, approval levels, release gates, retests, and reassessment triggers.
10. **Post-change updates:** suppose the identity team alters token signing; describe which consumers need regression tests and why.

**Passing criteria:** someone else can trace **risk → control objective → dependency → failure mode → test/evidence → finding → action → residual risk → decision**, understanding why an enabled control can still lose effectiveness if foundational conditions fail.

## 18. Self-Check Questions

**1. With three different controls, can we treat risk as reduced three times independently?**  
No. They may share the same identity claim, IAM policy, or KMS. Verify relative independence and effectiveness along the harm path rather than mechanically adding or multiplying reductions.

**2. `C-AUTHZ` depends on `C-ID` means which arrow direction in this lesson?**  
`C-AUTHZ → C-ID`, meaning the left control needs the condition from the right control. Always note the convention because other docs may flip the direction.

**3. Does a missing dependency test log prove the technical control failed?**  
Not necessarily. It may be an **assurance evidence gap**. Distinguish this from runtime evidence showing the control truly failed to operate.

**4. When the identity provider disconnects, does fail-closed solve every objective?**  
No. Fail-closed protects confidentiality/integrity yet hurts availability. Design degraded modes matched to risk and obligations, tested properly, without letting sensitive requests slip through.

**5. Are two separate alert sources sharing one mail gateway fully independent?**  
No. The gateway is a single point of failure; examine fallbacks, error monitoring, and whether on-call responders actually receive alerts.

**6. Why test restores together with recovery permissions and keys?**  
Because backups may exist yet fail decryption or retrieval during an incident. Restore depends on data, KMS, IAM, infrastructure, and people.

**7. After fixing the identity provider and passing valid-token tests, can we conclude all consumers are safe?**  
No. Consumers like APIs, batch jobs, caches, and exports may handle tenants/roles differently. Retest according to the dependency map and change scope.

**8. Can a vendor audit report replace custom integration testing?**  
No. Reports supply evidence within the vendor's scope, without verifying our integration configs, permissions, and failure behavior.

**9. When must a dependency map be updated?**  
On approved schedules and whenever architecture, APIs, permissions, secrets/KMS, cloud configs, vendors, findings, incidents, or evidence alter assumptions.

**10. What marks a good dependency map?**  
Each edge has a verifiable reason, clear direction, owner, failure mode, test/evidence, and risk/decision links; detailed enough to expose common failure points without meaningless clutter.

## 19. Key Takeaways

**Control dependency is a conditional relationship governing a security control's effectiveness or verifiability.** Understanding dependencies requires knowing not only which controls are deployed, but **what data they trust, which components/people they need, how they fail when a dependency breaks, and whether common failure points or tested fallbacks exist**.

In **SECURITY_SECURITY_ASSURANCE**, dependency graphs and dependency registers connect **risk/threat → control framework → control implementation → dependency → verification → evidence → finding/remediation → residual risk → governance decision**. Only when every critical relationship has an owner, scope, and verified results can an organization evaluate the effectiveness **of the entire control system** instead of adding up “enabled” checkboxes. Revisit the dependency chain upon design changes, releases, vendor changes, or incidents to sustain continuous assurance.
