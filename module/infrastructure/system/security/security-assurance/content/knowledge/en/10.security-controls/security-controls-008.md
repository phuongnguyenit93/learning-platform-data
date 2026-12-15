# Control Design: Designing Verifiable Security Controls

## 1. Why Is Security Control Design a Core Competency?

A development team can install a WAF, turn on encryption, add authentication, and run security scanners yet still leak one customer's data to another. The root cause may not be a lack of tools, but **control design failing to map to the actual harm path and security objective**. A WAF does not inherently know whether a tenant A user may read tenant B's records; encryption at rest does not stop an application from decrypting and returning data to an under-privileged caller.

**Control design** is the process of selecting, defining, and integrating one or more **security controls** to address identified risk scenarios, with explicit **expected behaviors, scope, enforcement points, responsibilities, and verification methods**. It answers: *If the control is implemented properly, by what mechanism is risk prevented, detected, contained, or recovered?*

In the **Security control** chapter of the **SECURITY_SECURITY_ASSURANCE** module, control design is the link connecting **risk analysis → security requirements → control design → testing and auditing → evidence → finding remediation → residual risk reassessment**. The learning goal is not merely knowing security tools, but **performing evidence-based evaluation that the system meets security objectives**, and sustaining assurance continuously across development and operations.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **control objective**, **control design**, **implementation**, and **operating effectiveness**.
2. Select, combine, and specify controls by risk scenario rather than off-the-shelf technology lists.
3. Design controls for prevention, detection, response, and recovery while accounting for attack paths, failure cases, and operational impact.
4. Write a **control specification** featuring enforcement points, owner, pass/fail behavior, evidence, and applicability limits.
5. Plan design verification and operating effectiveness testing, linking results to risk registers and governance decisions.

## 2. Understanding Security Controls and Assurance Levels

A **security control** is a **technical, procedural, human, or combined** measure aimed at reducing the likelihood of an unwanted event, reducing impact, improving detection/response, or supporting recovery. A control can be API authorization checks, separation of duties for transfer approvals, recovery drills, vendor assessments, or periodic access reviews.

| Term | Meaning | HR Record Access Example |
| --- | --- | --- |
| **Security objective** | Protective property to achieve. | No cross-tenant data disclosure. |
| **Risk scenario** | Situation leading to harmful consequences. | Tenant A user substitutes tenant B's record ID to request export. |
| **Control objective** | What the control must ensure at the goal level. | Only authorized subjects read or export records in their matching tenant. |
| **Control design** | Planned mechanism and operating conditions to meet the goal. | Service verifies identity, tenant, and per-resource permissions on the backend. |
| **Control implementation** | Deployed source code, configs, and procedures. | Authorization service, database filters, and object storage permissions. |
| **Design effectiveness** | If executed as designed, is the mechanism **sound and sufficient** to treat risk within defined scope? | Data-flow review confirms all read/export paths traverse authorization checks. |
| **Operating effectiveness** | Is the control **actually executed/operating consistently** at the inspection time or period? | Negative tests on deployed builds and permission-monitoring evidence. |
| **Residual risk** | Remaining risk after accounting for real controls and evidence-backed effectiveness. | Remaining BOLA risk post-implementation, testing, and assessment of uncovered paths. |

**Good design does not equal good operation.** A diagram checking permissions before the database may pass design review, while a newly added download endpoint hits storage directly. Conversely, a passing test on one endpoint does not prove the design covers every data flow.

### 2.1. Classification by Purpose

| Control Type | Primary Effect | Example | Verification Questions |
| --- | --- | --- | --- |
| **Preventive** | Stop harmful behavior/conditions before impact occurs. | Object-level authorization, least privilege, validation. | Can any path bypass the control? Do denials truly fail safely? |
| **Detective** | Recognize anomalous behavior/deviations occurring or occurred. | Anomalous export alerts, audit logs, drift detection. | Are right signals logged, detected in time, received, and acted on? |
| **Corrective** | Fix state after detecting deviations. | Credential revocation, config restoration, patching process. | Can it deploy to right assets on time and verify resolution? |
| **Recovery** | Restore services/data post-disruption. | Rehearsed backups/restores, failover plans. | Do actual measured timings/losses meet approved RTO/RPO? |
| **Deterrent** | Reduce motivation or willingness to commit violations. | Access accountability rules and monitored notices. | Applied consistently, fairly, and in line with policy? |

Categories can overlap. An audit trail aids both detection and investigation; privilege bounds and transaction approvals can combine prevention with traceability. **Do not double-count risk reduction** merely because one mechanism spans two rows.

### 2.2. Classification by Execution Mode

- **Technical:** authorization services, network policies, encryption, runtime configurations, rate limiting.
- **Administrative/organizational:** change approvals, training, privileged access processes, risk acceptance delegation.
- **Physical/environmental:** data center entry controls and hardware protections, when within system scope.
- **Manual, automated, or hybrid:** automated authorization checks; human-executed quarterly access reviews; automated alerts requiring human investigation.

For controls involving humans, specify **assignee, timing, triggers, outputs, backups, and evidence**. A tool firing alerts with no on-call responder is only part of detection, not an effective response process.

## 3. Mandatory Inputs Before Designing

Do not start with "we should install tool X." Start with scope and clarity on harm paths:

| Input Group | Information Needed | Rationale |
| --- | --- | --- |
| **Business objectives and impact** | Confidentiality, integrity, availability, traceability; impacted groups and mandatory obligations. | Defines what controls must achieve and failure consequences. |
| **Asset and data inventory** | Data classification, owners, APIs, accounts, file stores, backups, and third-party flows. | Avoids protecting wrong assets or missing data-export paths. |
| **Threat model and attack paths** | Threat IDs, actors/sources, trust boundaries, entry points, exploitation conditions. | Pinpoints where controls must block/detect. |
| **Risk assessment** | Risk IDs, impact, likelihood, current levels, thresholds, and assumptions. | Guides strength, coverage, and design priority. |
| **Security requirements** | Requirements with measurable acceptance criteria. | Converts objectives into verifiable behaviors. |
| **Existing controls and evidence** | Code/configs, manual SOPs, test results, audits, incidents, and findings. | Avoids ineffective duplication or relying on unverified controls. |
| **Operational constraints** | Performance, resilience, legacy systems, deploy privileges, budget, and on-call teams. | Controls must work in real environments with real operators. |
| **Obligations/delegation** | Policies, standards, contracts, risk acceptance authority, non-waivable rules. | Prevents designing solutions violating obligations or exceeding authority. |

### 3.1. Record Assumptions and Unknowns Too

For example, a threat model states "Only the API gateway can reach the profile service." That is an **assumption needing verification**, as background jobs, internal services, or debug ports might call directly. Designing authorization solely at the gateway leaves missing scope if other paths bypass it.

A design can remain valid under explicit assumptions, provided it records:

- Under which conditions is the control effective?
- What lies outside protective scope?
- Which evidence must be collected to confirm assumptions?
- What happens if that dependency or condition ceases to hold?

## 4. Design Principles to Embed in Controls

### 4.1. Right Risk, Right Control Point

Controls must sit **where security decisions take effect**, not merely where convenient. For BOLA/IDOR, hiding UI buttons is insufficient because clients can call APIs directly. Enforce permissions on the backend or a component guaranteeing every request traverses it, typically checking **per target resource**.

### 4.2. Deny by Default and Fail Securely

When identity, permissions, tenant, or approval state are missing, sensitive access decisions should **deny** rather than open for convenience. Avoid fallbacks like "if the policy service errors, allow through" for high-risk actions. Simultaneously design continuity mechanisms for legitimate service, clear error responses, logging, and proper error handling.

### 4.3. Least Privilege and Separation of Duties

Subjects and processes receive only necessary permissions; privileged rights are managed. For sensitive workflows, separate transaction creator and approver, code author and release approver, deployer and verifier where appropriate. Avoid letting a single account **read data, edit policies, and delete audit logs** without compensating controls.

### 4.4. Defense in Depth Without Fake Overlap

Build **relatively independent** defense layers: server-side permission checks, service account IAM caps, object storage rights, and anomalous access detection. If every layer trusts an unverified client-supplied tenant ID, they share a **common point of failure** and fail to provide real layered defense.

### 4.5. Secure Defaults and Attack Surface Minimization

Do not leave rights/ports/features open by default beyond approved need. Bound returned data, export file lifetimes, log-read permissions, and secret lifecycles. Secondary paths like batch jobs, caches, exports, webhooks, backups, and support accounts must enter design—not just the UI "happy path."

### 4.6. Observability, Verifiability, and Recoverability

A control must emit **signals** verifying proper operation—such as denial decision logs free of sensitive data, negative tests, effective config states, alerting capability, or drill outcomes. Designs must address **control failure**: who notices, how to respond, and whether rollback and recovery work.

### 4.7. Business Impact Alignment

Overly complex mechanisms that frequently block valid transactions or hurt availability get disabled by operations. Design justified trade-offs across security, latency, usability, privacy, and maintainability; never drop mandatory requirements merely for convenience. Trade-off decisions must be documented and approved under authority.

## 5. End-to-End Control Design Process

```mermaid
flowchart TD
    A["Identify assets, objectives, risks, and threat scenarios"] --> B["Write control objectives with acceptance criteria"]
    B --> C["Map trust boundaries and all harm paths"]
    C --> D["Select preventive / detective / responsive / recovery mechanisms"]
    D --> E["Specify enforcement points, owners, failures, and dependencies"]
    E --> F["Review design effectiveness and alternatives"]
    F --> G{"Can design treat the risk?"}
    G -->|"No"| C
    G -->|"Yes"| H["Create test/evidence plan and implement"]
    H --> I["Verify operating effectiveness"]
    I --> J{"Meets requirements?"}
    J -->|"No"| K["Finding, reduce exposure, fix design/implementation"]
    K --> E
    J -->|"Yes"| L["Assess residual risk and decide per authority"]
    L --> M["Monitor, reassess on changes / incidents"]
    M --> C
```

### Step 1 — Lock Down One Scenario and Protected Outcome

Example: "An authenticated tenant A user can obtain tenant B's export data by changing `exportId`; consequence is HR data breach." Record asset ID, threat/risk ID, confidentiality requirement, affected objects, and tolerance thresholds.

### Step 2 — Write Solution-Agnostic Control Objectives

**Objective:** "No unauthorized subject may obtain another tenant's export file, whether calling APIs directly, using download links, altering parameters, or accessing storage."

This objective avoids pre-binding to a framework or tool while staying clear enough to compare options. Writing "Must use middleware X" states an implementation choice without proving all data paths meet the goal.

### Step 3 — Analyze Harm Paths and Enforcement Points

Trace data flows and trust boundaries: client → gateway → API/service → CSV job → object storage → download link → cache/logs. Along each path, ask:

- Is identity reliably verified?
- Where do tenant/role attributes originate; can the client alter them?
- Are permission decisions enforced on the **actual object to be read/written** rather than on a different screen?
- Can direct download paths bypass the service?
- Are there race conditions, shared caches, or overprivileged background tasks?
- If identity/permission verification fails or the policy service is unreachable, what happens?

### Step 4 — Select Complementary Controls

**Preventive:** token validation, service-layer object authorization, data-access tenant scoping, storage IAM caps, appropriately scoped short-lived download links.

**Detective:** audit events free of sensitive data, anomalous export alerts, reconciling denials and privilege changes.

**Corrective/responsive:** revoke links/credentials, disable export under delegated authority, investigate potential data access, patch bugs, and retest.

**Recovery:** if emergency containment affects systems, plan safe re-enablement and data/config integrity checks.

### Step 5 — Review Design Sufficiency

Map each control to harm paths. Clarify **primary** vs. **compensating controls**, common failure points, limits, error cases, third-party data transit, and operational viability. Reviewers should span engineering, security, QA, and business owners commensurate with risk.

### Step 6 — Define Tests Upfront During Design

If you cannot state **what makes a control pass/fail**, the design may be too vague. Build positive/negative test cases, bypass checks, dependency faults, runtime config checks, and concrete evidence upfront. Never wait until the end of development to figure out verification.

### Step 7 — Implement, Reassess, and Maintain

Code/IaC reviews and tests must bind to build, environment, and version. If tests fail, never self-accept; log findings, owners, interim exposure reduction, and retests. Once backed by evidence, assessors/risk owners update **current residual risk** and decide within authority. Revisit scenarios and controls whenever new endpoints, roles, tenants, or vendors appear.

## 6. Control Specification: Minimum Design Documentation

A **control specification** ready for review and audit answers all of these:

| Field | What to Record | Example |
| --- | --- | --- |
| **Control ID and version** | Stable ID, version, and approval status. | `CTRL-AUTH-EXPORT-01 / v1.2`. |
| **Control objective** | Desired measurable security outcome. | Deny export if subject lacks permission on tenant/file. |
| **Risk/threat refs** | Addressed scenarios and impacts. | `RISK-R01`, `THREAT-T01`. |
| **Requirement refs** | Verifiable requirements and obligations. | `REQ-AUTH-01`. |
| **Scope and assets** | System, environment, APIs, jobs, data, and subjects. | Production, detail/list/export/download, CSVs, and object storage. |
| **Trigger** | When is the control invoked? | Every request to view/create/download exports; related permission changes. |
| **Enforcement point** | Decision and execution location. | API/service + data-access boundary + storage permissions. |
| **Decision inputs** | Trusted attributes and verifying sources. | Verified principal, tenant/role, export owner, permission state. |
| **Expected behavior** | Allow/deny, audit, error handling; including fail-safe. | If permission missing or policy unverifiable: deny. |
| **Dependencies/assumptions** | Required components and assumptions to verify. | Integrity of identity claims, permission consistency across jobs/downloads. |
| **Control owner** | Who implements, operates, and monitors? | Engineering lead + Operations per assignment. |
| **Verification plan** | Tests/reviews proving design and operating effectiveness. | Architecture review, negative tests, runtime config checks. |
| **Evidence** | Results, timestamps, build, environment, assets, and verifiers. | `TEST-AUTH-09`, `EVIDENCE-E21`. |
| **Failure response** | How Fail/Unknown affects gates, findings, and escalation. | Block/restrict release per thresholds, assign action and retest. |
| **Residual risk and review** | Unhandled parts, limits, and reassessment triggers. | Risks of shared files, new APIs, tenant model changes. |

### 6.1. Acceptance Criteria Must Be More Than "Enabled"

"Authorization enabled" is an **implementation input**. "A tenant A token cannot access tenant B files across any in-scope download path; valid tokens access only authorized files; policy failures result in denial and monitoring signals" is **verifiable behavior**.

Similarly, "Backup enabled" cannot substitute for "Restore data/services within RTO/RPO approved by business owners." "Logs enabled" cannot replace verifying accurate events, absence of secret leaks, and responder reactions to alerts.

### 6.2. YAML Design Specification Template

This is a **pedagogical template**, not a mandatory schema for any GRC tool or directly deployable config:

```yaml
control_id: "CTRL-AUTH-EXPORT-01"
version: "1.2"
name: "Tenant and object-based export file access control"
status: "design_approved_pending_implementation"
scope:
  service: "HR SaaS"
  environment: ["production"]
  assets: ["API export", "Export job", "Object storage"]
  entry_points: ["detail", "list", "export", "download"]
objective: "No subject can download data outside their tenant/permissions"
traceability:
  risks: ["RISK-R01"]
  threats: ["THREAT-T01"]
  requirements: ["REQ-AUTH-01"]
design:
  type: ["preventive", "detective"]
  enforcement: ["application_service", "storage_access_policy"]
  trusted_inputs: ["verified_principal", "authorized_tenant_context"]
  decision: "Check permissions on each export and each data object"
  deny_conditions:
    - "Unauthenticated or unverifiable tenant"
    - "Missing permission or export outside subject scope"
    - "Unable to obtain trustworthy policy decision"
  dependencies: ["identity_provider", "authorization_service"]
  logging: "Log actor/action/resource/outcome; omit tokens and HR records"
  assumptions:
    - "All data download paths pass through designed enforcement"
    - "Object storage permissions block direct public access"
verification:
  design_review: ["DFD", "attack_path_review", "bypass_review"]
  negative_tests:
    - "Tenant A cannot download tenant B files"
    - "Wrong role, wrong owner, expired links all denied"
    - "Authorization dependency failure does not open access"
  positive_tests:
    - "Authorized subject downloads exact scoped file"
  evidence_required: ["test_report", "build_id", "runtime_policy", "review_decision"]
accountability:
  control_owner_role: "Engineering lead"
  verifier_role: "Security QA"
  risk_owner_role: "HR data product owner"
failure_handling:
  decision: "block_or_escalate_according_to_policy"
  required_record: "finding_and_remediation_action"
review_triggers: ["New API", "IAM change", "Finding", "Incident"]
```

**Status `design_approved_pending_implementation` does not mean the control is operating.** Real records need named accountable individuals, deadlines, access-controlled evidence links, build/environment test outcomes, and decision histories. Never place tokens, passwords, or real customer data into specifications or evidence.

## 7. Case Study: Designing Export Controls for Multi-Tenant SaaS

Suppose an HR records platform hosts independent tenants. Each tenant has HR admins, record viewers, support staff, and report-generation jobs. The system comprises APIs, a database, a task queue, CSV storage, caches, and centralized logging.

### 7.1. Threat Scenario and Objective

**RISK-R01:** an authenticated tenant A user substitutes `exportId` or resource IDs to fetch tenant B's HR data. Primary impact is **loss of confidentiality and privacy**; if the API also permits editing records, integrity risk arises too.

**Requirement REQ-AUTH-01:** "A subject may only read/export records belonging to their tenant and authorized objects, across all in-scope access paths including APIs, jobs, download links, caches, and storage."

### 7.2. Control Point Map

```mermaid
flowchart LR
    U["Tenant A user"] --> G["Gateway: authentication and request limits"]
    G --> S["API Service: resource-level authorization"]
    S --> D[("Database: permission-scoped queries")]
    S --> J["Export job: preserves valid auth context"]
    J --> O[("Private object storage: least-privilege IAM")]
    S --> C[("Cache partitioned by tenant/permission")]
    J --> C
    S --> L["Audit decisions / Monitoring"]
    J --> L
    O --> DL["Download service: checks permission and scope before serving file"]
    DL --> U
```

This diagram is a **reference design**, not operational evidence. What must be verified is whether **every data-read path truly passes through permission enforcement**. If storage has public URLs or background jobs accept unverified client-supplied tenant IDs, main API controls can be bypassed.

### 7.3. Control Layers and Individual Layer Limits

| Layer | Specific Design | Harm Paths Reduced | Limits to Watch |
| --- | --- | --- | --- |
| **Identity** | Tokens/sessions verified; tenant, subject, role taken from trusted identity context. | Impersonation or self-asserted tenant in requests. | Valid token does not equal permission on individual exports. |
| **Application authorization** | Check tenant, owner, role, and resource state in backend before read/create/download. | BOLA/IDOR via ID swapping or direct API calls. | Every endpoint, batch, and job must invoke or enforce the same policy. |
| **Data access** | Scope queries by tenant/object; optional DB mechanisms like RLS if fitting. | Broad-query bugs or missed filters on one path. | DB policies do not protect already-exported files or caches. |
| **Export job** | Jobs accept only verified requests; store minimal context and validate per approved model. | Jobs generating wrong-tenant CSVs from untrusted input. | Permissions may change mid-job; need re-validation rules. |
| **Object storage** | Private store; scoped IAM; no public read URLs. | Direct file downloads bypassing the app. | Signed URLs or misconfigured policies can still leak data. |
| **Cache** | Cache keys and invalidation scoped by tenant, subject/permission as needed. | Returning another tenant/role's cached result. | Must test cache hit/miss, permission changes, and expiry. |
| **Audit/monitoring** | Log export/download decisions and failures; alert anomalous behavior. | Detects abuse, supports investigation. | Detective measures do not replace preventive enforcement. |

### 7.4. Java Snippet Showing Service-Layer Authorization Intent

The snippet **illustrates one enforcement point**, not a complete production library. `AuthenticatedActor` must come from a verified authentication context, **never** from client-passed `tenantId`; `permissionChecker` and `objectStore` require secure implementation, review, and testing.

```java
public byte[] downloadExport(UUID exportId, AuthenticatedActor actor) {
    ExportJob job = exportRepository.findById(exportId)
        .orElseThrow(() -> new NotFoundException("Resource not found"));

    // Check tenant and permissions on the exact object to be read.
    boolean sameTenant = job.tenantId().equals(actor.tenantId());
    boolean allowed = sameTenant
        && permissionChecker.mayDownloadExport(actor, job);

    if (!allowed) {
        securityAudit.recordDenied(actor.subjectId(), "export.download", exportId);
        // Do not disclose existence of another tenant's resource.
        throw new NotFoundException("Resource not found");
    }

    securityAudit.recordAllowed(actor.subjectId(), "export.download", exportId);
    return privateObjectStore.read(job.storageKey());
}
```

This snippet merely shows **placement and intent of permission checking**. Real implementations must handle **TOCTOU consistency between permission and read time, file ownership, storage controls, download sizes, memory usage, sensitive-data-free audits, dependency errors, and revocation**. Avoid reading large files entirely into `byte[]` if memory exhaustion is a risk; controlled streaming may fit better. If using signed URLs, design scope, TTL, issuance rights, revocation, and direct-access tests.

### 7.5. Mandatory Verification Plan

| Test ID | Condition | Expected Result | Evidence |
| --- | --- | --- | --- |
| **T-AUTH-01** | Tenant A actor downloads authorized tenant A export. | Exact file and fields permitted. | Expected/actual, build, test actor. |
| **T-AUTH-02** | Tenant A actor uses tenant B export ID. | Denied, returns no B data, leaks no sensitive metadata. | HTTP/result, redacted audit. |
| **T-AUTH-03** | Same tenant, role lacks export permission. | Denied in backend even if UI shows button or request is crafted. | Negative role test, response. |
| **T-AUTH-04** | Download link expired/revoked, or direct storage request. | No access outside granted conditions. | Runtime storage policy check & negative test. |
| **T-AUTH-05** | Cache hit on key from another tenant or changed rights. | No cross-tenant/role data returned. | Cache hit/miss results, version. |
| **T-AUTH-06** | Background job receives forged request from A targeting B's resource. | Does not export B data; logs failed state appropriately. | Job & queue integration tests. |
| **T-AUTH-07** | Authorization component fails to return trusted decision. | Fails securely; never allows sensitive reads. | Fault-injection test in controlled environment. |
| **T-AUTH-08** | Repeated failed exports or sudden spikes. | Audits/alerts work as designed without logging tokens. | Sample events, alert outputs, and on-call actions. |

**Important:** "tests pass" verifies only the tested cases, version, and environment. Evidence must state scope and limitations; adding endpoints or changing tenant models requires updating both design and tests.

## 8. Designing True Detective Controls

Many systems enable logging without specifying **what events to spot, acceptable latency, and who handles them**. An effective detective control needs the full chain **signal → detection logic → alert/triage → response → evidence**.

Data export example:

1. **Signal:** server logs actor, tenant, action, export ID, outcome, timestamp, correlation ID, and file volume as needed, **never logging HR records or tokens**.
2. **Rule:** detect abnormal export counts, bursts of denials, unusual account-to-scope activity. Thresholds are examples to calibrate against real traffic.
3. **Alert:** notify on-call with minimum info needed to triage, curbing duplicates and data leaks.
4. **Triage:** classify true/false alarms; responders hold permission to inspect detailed evidence in protected stores.
5. **Response:** revoke permissions or temporarily block per delegated authority; escalate when incident indicators appear.
6. **Verification:** test known events, confirm signals log, alerts fire, and responders receive/act under test conditions.

| Design Criterion | Question | If Unmet |
| --- | --- | --- |
| **Detection coverage** | Which export APIs, jobs, and storage paths emit signals? | Bypass paths may go unseen. |
| **Timeliness** | When do alerts arrive relative to time-to-harm? | Detected too late to cap impact. |
| **Accuracy** | How are false positives/negatives evaluated? | Noisy false alarms or missed dangerous behavior. |
| **Response ownership** | Who is on call, with what rights, backups, and escalation rules? | Alerts exist with no action. |
| **Evidence integrity** | Are logs complete and protected from unauthorized edits/deletions? | Cannot investigate or justify decisions. |
| **Data minimization** | Do logs/alerts expose secrets or personal data? | Control itself becomes a leak channel. |

**Detective controls do not reduce the likelihood of unauthorized actions** unless paired with prevention. They can reduce **time to detect or impact** if paired with fast, effective action; evidence across the detect–respond chain is required before claiming lower residual risk.

## 9. Designing Controls for Integrity and Availability

### 9.1. Integrity: Changing Payroll Bank Accounts

**Threat:** staff with payroll-view rights but no edit rights try calling the edit API directly or approving their own change.

**Control objective:** only authorized persons create requests; changes take effect only after valid approvals with a reconciliation trail.

**Proposed control design:**

| Layer | Mechanism | Verification Criterion |
| --- | --- | --- |
| Authorization | Server-side checks for creating, viewing, and approving changes. | Unauthorized roles cannot call APIs successfully. |
| Workflow integrity | State machine permits only valid approved transitions; verifies actor and prior steps. | Direct API calls cannot skip steps or approve out of order. |
| Segregation of duties | Requester cannot self-approve when policy mandates two roles. | Negative test where creator tries approving own transaction. |
| Transaction integrity | Conditional updates, anti-duplicate protections, and appropriate consistency. | Retry, concurrent-update, idempotency, and rollback tests. |
| Audit and reconciliation | Log actor, changes, decisions, outcomes; restrict log access. | Reconcile transactions with audits; test unauthorized log edit/delete. |
| Monitoring/response | Alerts on anomalous sensitive edits, handling workflows. | Test signals and on-call receipt. |

**Never assume a single approval step suffices**; designs must reflect actual permissions, monetary thresholds, duties, timing, and organization-approved business rules. For irreversible payout conditions, emphasize impact containment and response plans.

### 9.2. Availability: Backup and Recovery

**Threat:** during payroll runs, the database fails and recent backups cannot restore within needed timeframes.

**Control objective:** restore services and data within **RTO/RPO targets set and approved by business owners**.

**Design must cover:**

- Scope of data and configuration components backed up; copies protected by permissions, keys, and isolation from single-incident loss.
- Backup frequency matching RPO; restore procedures matching RTO; capacity and dependency checks.
- Periodic and post-major-change restore test procedures using representative scenarios.
- Incident coordinator, restoration sequence, and backup access rights during emergencies.
- Verifying data is **usable and intact** post-restore—not just "job succeeded."

**Evidence:** drill reports citing environment, dummy/protected data, measured timings, observed data loss, approved criteria, findings, and actions on failures. A screenshot saying "Backup enabled" is only config evidence; **it does not prove recovery controls work**.

## 10. Analyzing Failure Points, Bypasses, and Dependencies

To review designs, proactively look for ways a control could **be skipped, answer wrongly, get disabled, or cause side harm**:

| Scenario | Design Risk | Verification or Countermeasure |
| --- | --- | --- |
| **Alternative path** | Direct storage download bypassing API authorization. | Inspect effective storage policies, probe direct URLs and link logic. |
| **Inconsistent policy** | Detail API checks tenant, while batch/export omits checks. | Inventory all entry points; test identical policies across sync/async paths. |
| **Client-controlled input** | Client-supplied tenant ID/role trusted as identity. | Derive attributes from verified identity and trusted policy; negative param-tampering tests. |
| **TOCTOU** | Permissions checked, then altered before data returns. | Align check timing, token/permission revocation, and consistency. |
| **Stale cache** | Old-permission or cross-tenant data served after role updates. | Scope cache keys, invalidate properly, test upon role edits. |
| **Policy service down** | Fallback opens permissions to keep availability. | Fail securely on sensitive access; design safe graceful degradation. |
| **Shared dependency** | Two paper-independent controls rely on one spoofable claim. | Review trust anchors, analyze common-mode failures. |
| **Overprivileged service** | Job reads all tenants, ignoring request scope. | Scope jobs, validate inputs, least-privilege IAM, per-request audits. |
| **Audit overload** | Alert flood leads on-call to ignore critical signals. | Tune rules, stratify severity, build playbooks, measure capacity. |
| **Emergency bypass** | Break-glass rights left open post-incident. | Scope, expiry, approval, logging, revocation, and post-audit. |
| **Bad recovery design** | Backups and decryption keys lost with the primary system. | Test independent restores, manage keys/permissions, protect copies. |

**Useful design-review questions:** "If control X goes down, is data returned to unauthorized callers?", "Who can alter config outside the pipeline?", "When a new tenant is onboarded automatically, do tests and policies still apply?", "If an auditor asks to prove a decision from three months ago, is the evidence still retrievable?"

## 11. Separating Design Evaluation from Operational Evaluation

### 11.1. Design Effectiveness: Verifying Solution Soundness

In a **design review**, assessors examine risk scenarios, data flows, and control specifications to check:

1. Do control objectives match identified goals and impacts?
2. Do enforcement points cover all critical paths with no bypasses?
3. Are decision inputs trustworthy and complete?
4. Are failure states safe and monitored?
5. Are operations, recovery mechanisms, and ownership clear?
6. Is effectiveness testable post-implementation?

**Sample conclusion:** "Design adequate for the assessed scope, subject to verification of storage policy and asynchronous export path." This is **not** a conclusion that "the control operates satisfactorily."

### 11.2. Operating Effectiveness: Verifying the Control Truly Works

Post-implementation requires evidence:

- Source code, IaC, or policies matching exact **commit, build, and environment**.
- Positive/negative test results for permissions, data, and bypass paths.
- Effective configuration checks, not just declared states.
- Dependency failure tests, detection events, responses, and manual procedures where relevant.
- Results across a **representative period** when consistency is assessed; one snapshot proves only that instant.
- Status of findings, exceptions, remediations, and retests.

### 11.3. Assurance Matrix for a Control

| Evidence Level | What It Proves | Do Not Over-Generalize To |
| --- | --- | --- |
| Approved design specification | Organization defined intended mechanism and criteria. | Control is deployed everywhere. |
| PR, commit, IaC review | Reviewed technical changes exist in source. | Runtime matches source or no bypasses exist. |
| Tests pass in staging | Behavior passed on tested build, data, and staging environment. | Production and all endpoints pass. |
| Runtime policy + production-like tests | Configuration scope and test behavior closer to reality. | Control stays continuously valid across all time. |
| Periodic monitoring + post-change retests | Basis for effectiveness within tracked window/scope. | Risk vanished or assessment duties ended. |

When key evidence is missing, mark **unverified/unknown or partially effective** rather than self-marking pass. Record limitations and assign verification work.

## 12. Linking Control Design to Risk Registers, Findings, and Decisions

Design should create a traceable chain:

```text
ASSET-HR-01       Multi-tenant HR records
  THREAT-T01      Tenant A token accesses tenant B export
  RISK-R01        Out-of-scope record exposure
  REQ-AUTH-01     Check permissions on tenant and object
  CTRL-AUTH-01    API/service authorization and storage rights
  CTRL-MON-02     Audits + anomalous export detection
  TEST-AUTH-09    Wrong-tenant/wrong-role negative tests with build & env
  EVIDENCE-E21    Redacted test reports and runtime policies
  FINDING-F07     Export lacks tenant check on one path
  ACTION-A14     Fix, deploy, retest, reassess control
  DECISION-D04   Risk owner / authority decides remainder
```

### 12.1. Control Design and Residual Risk Are Inseparable

**Inherent risk** reflects the scenario before controls under stated assumptions. **Current residual risk** accounts only for existing controls with evidence-backed effectiveness. **Target residual risk** is the expected level after incomplete designs/measures finish.

| Milestone | Control Status | Illustrative Current Residual | Illustrative Target Residual |
| --- | --- | --- | --- |
| **Before fix design** | Export lacks authorization on one path. | 5×4 = **20** | Not yet defined. |
| **New design exists** | `design_approved`, unimplemented. | **20**, per assessed reality. | 5×2 = **10**, projected. |
| **Merged/deployed, unretested** | `implemented_unverified`. | **Does not drop automatically from 20**. | **10**, if control operates as expected. |
| **Retest & runtime checks pass** | `verified_effective_in_scope`. | Can be reassessed, e.g., **10**, if rationale/evidence fit. | Update per next treatment plan. |
| **New API bypasses control** | New finding, scope changed. | Must **reassess**, never assume still 10. | Update plans and tests. |

Scores merely **illustrate methodology** on a hypothetical 1–5 impact × likelihood scale—not probability percentages, absolute measures, or mandatory formulas. For major risks, mandatory duties, or active incidents, response/escalation must trigger **regardless of score**.

### 12.2. A Control Failure Is Not Merely a Technical Ticket

When tests find BOLA:

1. QA logs a finding with safe reproduction evidence and scope.
2. Security/assessor links the finding to control, requirement, and risk scenario.
3. Risk owner reviews impact and may decide to temporarily restrict exports under authority.
4. Engineering fixes the **root cause**, checks similar paths, and updates design/tests as needed.
5. QA retests on the appropriate deployment build and confirms outcomes.
6. Evaluators update control effectiveness and the risk register; authorized roles decide residual risk.

**Never close a finding solely because a PR merged or a ticket says Done.** The fix must be proven active in the relevant asset/environment; untested paths must stay noted.

## 13. Choosing Among Options and Compensating Controls

Control design often offers multiple alternatives:

| Export Option | Pros | Cons / Risks | Usage Conditions |
| --- | --- | --- | --- |
| **Hide export button in UI only** | Simple, improves UX. | Easily bypassed via direct API; insufficient prevention. | UI convenience layer only, never replaces authorization. |
| **Centralized API/service authorization** | Consistent rule management close to business logic. | Must ensure every entry point invokes it. | Data-flow inventory, bypass reviews, negative tests. |
| **Tenant-scoped database rights** | Adds query-layer restriction. | Does not protect exported CSVs; connection/job configs need care. | DB permission tests and alternate-path checks. |
| **Private storage + scoped/expiring links** | Limits direct file reads. | Link sharing or storage policy drift; requires revocation management. | Effective IAM reconciliation and negative tests. |
| **Anomalous export monitoring** | Aids detection/response and investigation. | May detect after data already leaked. | Pair with preventive controls and response playbooks. |

### 13.1. When to Use a Compensating Control

A **compensating control** is an alternative measure capable of meeting part or all of a primary control's objective within assessed scope when the primary control cannot yet be deployed or is unsuitable. Adding "more logging" rarely compensates for "blocking unauthorized callers."

A compensating proposal must answer:

- What objective must the primary control achieve?
- How much does the alternative reduce **the exact harm path**?
- Does design and operating effectiveness evidence exist?
- Which risks remain untouched, and are interim exposure reductions active?
- Who holds approval authority, validity limits, and retest/reassessment conditions?

For example, if a legacy system cannot add object-level authorization on time, a temporary option may be **disabling exports** for affected groups or enforcing approved, verified access restrictions. Simply increasing audit logs **does not equal** blocking data leaks and does not permit assuming risk acceptance.

## 14. Design, Implementation, and Verification Responsibilities

The matrix uses RACI: **R** directly executes; **A** holds final accountability for the activity; **C** is consulted; **I** is informed. `A/R` means one function both executes and holds final accountability. Adapt to real organizational structure and authority.

| Activity | Leadership (LD) | Risk owner (PO) | Security/GRC (SEC) | Engineering (ENG) | QA/Assessor | Operations (OPS) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Establish objectives and acceptable risk levels | **A** | **R** | **R** | C | C | C |
| Define assets, impact, threat/risk scope | I | **A** | **R** | R | C | C |
| Write control objectives and security requirements | I | **A** | **R** | R | C | C |
| Design technical mechanisms, enforcement points, and failures | I | C | **R** | **A/R** | C | R |
| Review design effectiveness within scope | I | C | **A/R** | R | R | C |
| Implement code/IaC and operate app controls | I | I | C | **A/R** | C | R |
| Test operating effectiveness and retest | I | I | C | R | **A/R** | R |
| Consolidate evidence/findings and assurance status | I | C | **A** | R | **R** | R |
| Treat risk / accept remainder within authority | I | **A** | **R** | C | C | C |
| Decisions exceeding product owner authority | **A** | **R** | **R** | C | C | C |
| Monitor drift, periodically re-verify controls | I | I | C | R | C | **A/R** |

**One A per row** avoids ambiguity. For infrastructure controls, OPS may be A for deployment while ENG is R for app integration; split rows when decision accountability differs. Independent auditors, if present, evaluate within their charter without **becoming operational owners of system security**.

Designers cannot grant themselves business risk acceptance; testers cannot self-approve releases. For high-risk systems, enforce **separation of duties and reviewer/assessor independence**. Small teams sharing hats can apply peer reviews, reproducible tests, and extra approvals.

## 15. From Design to CI/CD, Operations, and Improvement

### 15.1. Design Review Before Coding

A design review checklist:

- Are risk/threat/requirement IDs complete, and scope/trust boundaries accurate?
- Do control objectives have pass/fail criteria and applicability conditions?
- Do enforcement points cover all critical paths, including jobs, caches, and storage?
- Do decision inputs come from trusted sources? Are least privilege and fail-secure applied?
- Are dependency faults, concurrency, timeouts, rollbacks, and recovery handled?
- Is logging appropriate without introducing data or secret leaks?
- Are owners, reviewers, escalation conditions, and test/evidence specs clear?

### 15.2. Controls During Development and Release

Development policy may mandate review and tests for security-sensitive changes. CI/CD automates:

- Checking code/IaC, dependencies/secrets, and defined config conditions.
- Running positive/negative tests bound to commits, artifacts, and environments.
- Blocking or escalating when critical evidence is missing or mandatory tests fail.
- Storing release results and decisions; restricting bypasses and governing exceptions.

**A green pipeline does not prove controls pass everywhere** if tests omit protected paths or runtime configs differ from staging. Reports should state **eligible for authorized release decision**, never implying all risks are accepted.

### 15.3. Post-Release: Monitoring Control Drift

When adding APIs, switching IdPs, changing tenant models, splitting microservices, upgrading DBs, or modifying storage policies, verify controls stay properly placed. Monitor effective configs, detection metrics, automated tests, and incident/audit feedback. Re-review designs when evidence shows controls are **bypassed, unworkable, or outdated**.

### 15.4. Versioning and Decision History

A control catalog should retain `control_id`, `design_version`, deployed releases, evidence and findings, change history, approvers, and review triggers. When one control spans many services, track **implementation status per asset**: an org-approved specification does not mean every instance passes.

## 16. Measuring Control Design Quality with Metrics

Metrics need **denominators, scope, sources, periods, and verification criteria**—not mere counts of declared controls:

| Metric | Illustrative Formula | Meaning and Limitations |
| --- | --- | --- |
| **Risk-to-control coverage** | In-scope risk scenarios with approved control objective/owner / total in-scope scenarios. | Does not prove controls are implemented or effective. |
| **Requirement-to-test coverage** | Key requirements with positive/negative test plans and cases / total key requirements. | Test IDs unexecuted yield zero assurance. |
| **Design review completion** | Control designs reviewed per criteria / total designs due for review. | Measures process, not review quality. |
| **Operating evidence validity** | Critical controls with build/scope/timely evidence / total critical controls needing verification. | Staging evidence does not prove production. |
| **Unverified controls** | Controls deployed yet lacking scoped effectiveness verification. | Weigh impact, age, and owners—not just totals. |
| **Control failure recurrence** | Findings recurring from the same root cause post-fix. | Identify whether design, implementation, or monitoring failed. |
| **Control bypass findings** | Data paths bypassing enforcement / total evaluated paths. | State data-flow coverage to avoid incomplete denominators. |
| **Exception aging** | Overdue/unreviewed exceptions on critical controls. | Valid exceptions still carry residual risk requiring review. |
| **Detection-to-response performance** | Detection and reaction times on tested/confirmed alerts. | Account for false negatives and unlogged events. |

For instance, "95% of controls implemented" says little about safety if the missing 5% is **authorization on a sensitive data-export endpoint**. Reporting must combine **impact, scope, evidence quality, and unresolved risk**.

## 17. Common Control Design Errors

| Error | Why Is Assurance Insufficient? | Improvement |
| --- | --- | --- |
| Picking tools before defining risks. | May guard the wrong harm path. | Write threats, objectives, and enforcement points first. |
| Equating security controls with product names. | "We have WAF/SIEM" omits mandatory behaviors. | Specify conditions, scope, owner, tests, and expected results. |
| Checking only at UI or gateway while jobs/storage bypass. | Direct callers still escalate privileges. | Review all entry points and trust boundaries. |
| Trusting client-supplied tenant/role. | Attributes can be forged. | Pull from verified auth context and trusted policy; check objects. |
| Counting shared-dependency controls as independent. | Misses common failure points. | Analyze common-mode failures and verify assumptions. |
| Enabling logs without rules, owners, or actions. | Fails to form a working detective–response control. | Design signal-to-response end-to-end and test it. |
| Testing only the happy path. | Misses bypasses, missing rights, dependency errors, and leaks. | Add negative, abuse, fault, and boundary tests. |
| Treating encryption/backups as universal cures. | Reduces only specific scenarios; never replaces AuthZ/restore drills. | Map risks to dedicated controls and evidence. |
| Lowering current residual upon design or PR alone. | Confuses target with current; lacks operational evidence. | Hold current steady until proper verification passes. |
| Designing without performance or outage consideration. | Gets disabled during outages or fails open. | Design fail-safe, latency, rollbacks, and availability goals. |
| Closing findings when tickets hit Done. | Bug may persist at runtime or on alternate paths. | Retest, verify config, and update risk assessment. |
| Exceptions lacking expiry, approver, or compensating measures. | Risk left unowned and unmanaged. | Bind authority, conditions, expirations, triggers, and evidence. |

## 18. Hands-On Exercise: Designing Controls for a Multi-Tenant Payment Service

**Context:** a multi-tenant payment platform has an API to update payout bank accounts, a partner webhook service, an order-processing job, a database, a log store, and backups. Before release, the team notes:

- Users with payment-view rights but no payout-account edit rights can call the edit API directly.
- Partner webhooks can arrive multiple times; processing logic has not verified duplicate prevention.
- The job's service account holds broader rights than its scoped data.
- Webhook logs contain sensitive payloads; monitoring currently alerts only on HTTP 500 rates.
- Backups exist, yet no restore drill has occurred since switching providers.

**Tasks:**

1. **Identify objectives and risks:** state at least five scenarios, assets/consequences, and security objectives per scenario. Separate privilege loss, transaction integrity, log protection, and recovery risks.
2. **Draw data flows / trust boundaries:** client, gateway, service, job, webhook, database, logs, backups. Pinpoint paths able to bypass UI checks.
3. **Write control objectives:** for at least five scenarios, phrased as measurable behaviors rather than tool names.
4. **Design controls:** choose preventive/detective/corrective/recovery, enforcement points, decision inputs, fail behavior, dependencies, owners, and limits.
5. **Specify three critical controls:** using `control_id`, `risk_refs`, `requirement_refs`, scope, trigger, enforcement, acceptance, verification, and evidence.
6. **Build a test plan:** include positive/negative tests, dependency failures, duplicate operations, permission changes mid-job, log checks, and restore drills; record expected outcomes, build/env, and verifiers.
7. **Review design effectiveness:** play devil's advocate to spot at least three bypasses or common-mode failures and propose design fixes.
8. **Assess residual risk:** suppose the permission-fix code merged while QA has not yet retested; keep current/target separate. If retesting fails, outline the finding, interim exposure reduction, and escalation workflow.
9. **Submit decision:** define release conditions, authorized risk acceptor, stop/feature-limit triggers, and post-release reassessment triggers.

**Pass criterion:** someone else can trace **scenario → objective → control design → implementation → test → evidence → effectiveness review → decision**, knowing exactly what is proven and what remains unverified.

## 19. Self-Check Questions

**1. Does an approved control design mean the control works well in production?**  
No. Design approval evaluates the soundness of the proposed mechanism; implementation and operational testing within proper scope are still needed.

**2. Can a WAF replace object-level authorization?**  
No. WAFs handle certain request patterns/flows yet do not inherently understand tenants and business permissions; the server must still authorize sensitive resources.

**3. Why must negative tests be designed?**  
Because authorization controls aim to **deny** unauthorized subjects. Testing only authorized callers does not prove the control blocks unauthorized behavior.

**4. Can current residual risk be lowered as soon as bug-fix code merges?**  
Not automatically. That proves a code change occurred, not control effectiveness; post-fix expectations belong in target residual until verified appropriately.

**5. Can a logging control prevent data leaks?**  
Not by default. Logs serve detection and investigation; limiting impact requires detection logic, responders, and timely action—while avoiding leaking data inside the logs themselves.

**6. Why can an encrypted database still leak data via APIs?**  
Because storage encryption protects specific at-rest access scenarios, yet the application may decrypt and return data to under-privileged callers if authorization fails.

**7. Are compensating controls a way to waive every requirement?**  
No. Compensating measures must reduce the exact risk, carry effectiveness evidence, and hold authorized acceptance where permitted; they cannot legitimize breaking non-waivable obligations.

**8. When a control passes in staging, can we conclude all environments pass?**  
No. Configs, data, privileges, builds, and material differences must be reconciled; evidence holds only within its tested scope.

**9. Why do controls need separate owner, verifier, and risk owner?**  
To separate implementation accountability, effectiveness verification, and business residual-risk decision authority; prevents self-assessment and overstepping approval bounds.

**10. When must designs be re-reviewed?**  
When adding data paths/endpoints, changing architecture, identities, or vendors, or upon findings, failed tests, incidents, new obligations, or evidence that the control no longer meets objectives.

## 20. Summary

**Control design is designing explainable and verifiable risk-reduction mechanisms**, not listing technologies or toggling flags. Sound design starts from **security objectives and risk scenarios**, establishing control objectives, enforcement points, decision conditions, safe failure handling, data-path scope, owners, and testing criteria. It combines prevention, detection, correction, and recovery while making limits and shared-dependency failure points explicit.

In **SECURITY_SECURITY_ASSURANCE**, design value is proven across the chain **risk/threat → requirement → control design → implementation → design/operating effectiveness tests → evidence → finding/remediation → residual risk → decision and continuous monitoring**. Keeping **"designed," "implemented," and "proven effective"** separate enables decisions under proper authority, prevents assumption-based risk reductions, and elevates security assurance throughout the system lifecycle.
