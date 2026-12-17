# Linking Principles to Risks and Controls

## 1. Why Connect These Three Concepts?

A design meeting can end with the conclusion: "Apply **least privilege**, **defense in depth**, and **secure by default**." Those principles are sound, yet the development team still does not know which APIs to change, which permissions to narrow, what to test, or how to evaluate risk after deployment.

Conversely, a team might add multi-factor authentication, firewalls, encryption, and alerting simply because they are common security measures. If the feature's primary risk is **an API returning another tenant's data**, those measures do not replace authorization checks at the business layer and tenant constraints on data.

In a **security by design** approach, every security decision needs an explainable chain of links:

```text
Context and assets to protect
        ↓
Risk: what can happen, via what path, causing what consequence?
        ↓
Principle: which design rule guides how to reduce the risk?
        ↓
Control: which concrete mechanism enforces that rule at the right boundary?
        ↓
Verification: what evidence proves the control is effective?
        ↓
Residual risk: what risk remains, and who accepts or further mitigates it?
```

This chain turns abstract principles into engineering work that can be reviewed, implemented, and tested. This lesson belongs to the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, focusing on applying least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, attack surface reduction, and evaluating architectural choices **before writing code**.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **risk**, **security principle**, **control**, and **evidence**; avoid confusing principles with specific configurations.
2. Build a traceability chain from a risk scenario to principles, controls, and verification criteria.
3. Select control enforcement points based on trust boundaries and component responsibilities.
4. Compare control effectiveness, spot gaps in the defense chain, and assess residual risk.
5. Write a mapping table usable in architecture reviews, implementation plans, or security testing.

## 2. Distinguishing Risk, Principle, Control, and Evidence

| Element | Answers the Question | Nature | Example |
| --- | --- | --- | --- |
| **Risk** | What bad thing can happen, to whom, and with what consequence? | Scenario linking asset, threat, condition, and impact | An instructor at school A downloads grades from school B by changing an ID in the request |
| **Principle** | When designing, which general rule should we follow? | Relatively durable guidance applicable across many systems | Least privilege; complete mediation; secure defaults |
| **Control** | Which mechanism, where, and operated by whom reduces the risk? | Deployable rule/function/configuration/process | API checks permissions on class and tenant; queries are always scoped by tenant |
| **Evidence** | How do we know the mechanism works? | Test results, configurations, audit logs, or operational proof | Test switching `courseId` to another tenant and receiving a denial |
| **Residual risk** | After controls, what can still happen? | Portion of risk not eliminated, requiring evaluation | A compromised instructor account can still export data for their own classes |

**Risk is not synonymous with vulnerability.** "Missing tenant permission check" is a *weakness*. The scenario "a user changes the class ID and reads another tenant's data, exposing grades" describes the risk and its consequence. Without articulating the scenario, a team may fix one path while overlooking others.

**Principle is not synonymous with control.** "Apply least privilege" is a design direction; "the worker uses an account with read-only access to the grade table within the granted scope" is an implementable and reviewable control.

**Control is not synonymous with evidence.** Writing "authorization implemented" in a document does not prove that report download paths or background jobs are blocked when unauthorized. Appropriate test conditions and results are required.

### A Useful Formula for Writing Risks

> If **[actor or event]** exploits **[path / condition]** against **[asset]**, it can lead to **[consequence]**.

Example:

> If an authenticated user alters `courseId` when calling the grade export API and the server does not bind permission to the class, they can retrieve student grades outside their granted scope, exposing personal data.

This description clarifies the asset, condition, impact, and where controls must be placed. Likelihood and impact levels are assessed after understanding real context, never automatically inferred from a vulnerability name.

## 3. One Risk May Require Multiple Principles and Multiple Controls

The relationships among the three concepts are **not one-to-one**:

- One risk may require multiple principles. Cross-tenant data exposure involves **complete mediation**, **least privilege**, **default deny**, and **defense in depth**.
- One principle can lead to multiple controls. **Least privilege** applies to user roles, service identities, DB connection rights, file store access, and operational tools.
- One control can mitigate multiple risks. Scoping queries by tenant reduces cross-tenant access across view screens, reports, search APIs, and batch operations, provided every access path uses that exact mechanism.
- One control can be ineffective if enforced at the wrong point. Restricting permissions in the UI does not stop a user from calling the API directly.

A relationship diagram:

```mermaid
flowchart TD
    R["R-01: Exposure of another tenant's grades"]
    R --> P1["Complete mediation"]
    R --> P2["Least privilege"]
    R --> P3["Defense in depth"]
    P1 --> C1["Authorize per resource at the API"]
    P2 --> C2["Narrow worker / data account permissions"]
    P3 --> C3["Scope queries by tenant at the data layer"]
    C1 --> E1["Cross-class and cross-tenant access tests"]
    C2 --> E2["Verify effective service permissions"]
    C3 --> E3["Query and data partitioning tests"]
```

In a traceability table, you may list multiple principles or controls for the same risk, but you must clearly state **each control's role** and avoid double-counting the effect of non-independent layers.

## 4. Principles and Common Risk Patterns

The table below is a **prompt for asking questions**, not a mandatory tool list. The right choice depends on assets, deployment model, and potential threat actors.

| Principle | Risk Types Mitigated | Controls to Consider | What to Verify |
| --- | --- | --- | --- |
| **Least privilege** | Compromised service keys or accounts causing broad impact | Action/resource-based permissions, narrow DB roles, read/write separation, time-bound privileges | Identity can only perform granted actions, even when called directly |
| **Secure defaults / deny by default** | Newly created resources exposed unintentionally; missing config leads to allow | Private files by default, deny policy when no rule matches, admin features disabled if unconfigured | New users, new resources, and missing-rule cases receive no unintended access |
| **Defense in depth** | Bypass of one protective layer leading to total asset loss | API permissions, query scoping, network segmentation, file store restrictions, monitoring | When simulating one layer failing, what impact the remaining layers still contain |
| **Fail securely / fail closed** | Timeouts or authorization check errors turning into granted access | Return no data when permissions cannot be verified; safe error messages; appropriate circuit breakers/recovery | Losing connection to policy service does not make the API more permissive |
| **Complete mediation** | Secondary download paths, new APIs, or background tasks bypassing authorization | Consistent authorization checkpoints on read/update/export/download; re-verify when permissions change | Every path to the same asset enforces the appropriate policy |
| **Minimize attack surface** | Redundant ports, endpoints, or features creating extra attack opportunities | Disable debug, close unused ports, restrict API permissions, remove unneeded integrations | Inventory of entry points and runtime environment configs match design |
| **Separation of duties** | A single identity able to both initiate and approve sensitive operations | Separate requester/approver roles; separate deploy rights from permission-granting rights | No single account can complete the entire controlled workflow alone |
| **Economy of mechanism** | Numerous exceptions and code paths making policies hard to evaluate | Unified authorization mechanism, minimal special cases, standard libraries | Authorization check paths can be traced and tested easily |

Several key distinctions:

**Secure defaults** concerns **the state prior to granting permissions or completing configuration**. **Fail securely** concerns **behavior when processing or checking fails**. An API can deny un-assigned users by default yet fail open when the authorization service times out; in that case it meets only one of the two principles.

**Least privilege** limits what permissions an identity *can use*; **complete mediation** requires every access operation to pass appropriate checks. A worker account restricted to reading one dataset still needs to be verified when a request exceeds scope.

**Defense in depth** requires protective layers with complementary value. Two identical filters both trusting a client-declared `tenantId` do not necessarily form two independent layers. You must consider whether they fail together from a shared assumption.

## 5. Moving from Risk to Control via a Repeatable Process

### Step 1 — Describe Context and Assets

Document who uses the feature, where data travels, who owns the data, entry points, and trust boundaries. A diagram detailed enough for review suffices; no need to draw every infrastructure detail.

Example: user requests grade export → API → queue → worker → DB → file store → downloader. Boundaries to examine include client/API, API/worker, worker/DB, API/file store, and between tenants.

### Step 2 — Write Consequential Risk Scenarios

Avoid writing "SQL injection," "IDOR," or "missing authentication" as final conclusions. Those labels are clues for finding weaknesses; a risk description needs a path and a consequence.

Example: "If a user alters an export job ID and the API only checks login status, they can download another person's report, exposing grades."

### Step 3 — Select Principles That Address the Root Cause

Ask: What in the design must change to block the scenario? With guessable job IDs, the central principles are **complete mediation** and **default deny**; reducing ID guessability can help, but it does not replace authorization.

### Step 4 — Design Concrete Controls

Each control should adequately specify:

1. **Enforcement point:** API, policy service, worker, database, file store, or operational process?
2. **Trusted decision data:** authenticated identity, server-derived tenant, verified ownership relation, or client-supplied parameter?
3. **Allow/deny rule:** under what condition is access allowed; what happens when information is missing?
4. **Owner:** development team, platform, security, operations, or data owner accountable?
5. **Effective limits:** which paths or situations does the control not cover?

Example of a sufficiently concrete control:

> Before every `GET /exports/{jobId}/download` request, the API authenticates the caller, looks up the job within the server-side tenant scope, verifies the caller still has permission to view the underlying data, and only then reads the private file. When the permission lookup fails, no download path is provided.

### Step 5 — Choose Verification Proving What Was Promised

Express this as testable conditions prior to implementation:

- A valid owner can download the report.
- An unauthorized user who knows `jobId` cannot download the report.
- A user from another tenant cannot retrieve the job via the API.
- If permissions are revoked, subsequent downloads are denied per policy.
- If the authorization service times out, the API returns neither content nor a download URL.

**Increasing evidence confidence:** test both allow and deny paths; at critical boundaries, integration tests are essential to prove the policy executes across multiple components. A unit test of a `canDownload()` function does not prove the actual endpoint always invokes it.

### Step 6 — Assess Residual Risk and Decide Follow-Up Actions

Even when authorization checks are right, a legitimately authorized account can still be compromised; an authorized downloader can still share the file. Consider stronger authentication, monitoring anomalous exports, retention limits, and data governance responsibilities. Never claim "risk eliminated" simply because a control was added.

## 6. End-to-End Example: Protecting Grade Report Exports

### 6.1. Initial Architecture and Trust Boundaries

Suppose a system supports multiple educational institutions on the same platform. Instructors can create grade export jobs; a worker generates CSVs into a file store; the API provides download paths.

```mermaid
flowchart LR
    U["Instructor / user"] -->|"courseId, jobId"| A["API"]
    A -->|"Create job"| Q[("Queue")]
    Q --> W["Export worker"]
    W --> D[("Multi-tenant DB")]
    W --> O[("Report storage")]
    U -->|"Download request"| A
    A -->|"Read after permission check"| O
```

To build the risk–principle–control table, the team must locate points that could compromise **data confidentiality**, **workflow integrity**, and **availability**, including asynchronous processing paths.

### 6.2. Complete Mapping Table

| Risk ID and Scenario | Leading Principles | Concrete Control | Required Evidence |
| --- | --- | --- | --- |
| **R-01:** Instructor modifies `courseId` and exports another class's grades | Complete mediation, least privilege | API verifies `exportGrades` permission on the class within the authenticated session's tenant; queries constrained by tenant/class | Cross-class and cross-tenant tests at the API, query scope inspection |
| **R-02:** User knowing `jobId` downloads someone else's report | Default deny, complete mediation | Every download authenticates and checks permissions on both job and source data; bucket is non-public | Tests with guessable IDs, revoked permissions, direct bucket access returning no content |
| **R-03:** Compromised worker reads all data or modifies grades | Least privilege, defense in depth | Worker identity can only perform necessary operations; data scope restricted; grade modification permissions separated | Denied-permission tests, IAM/DB review, and out-of-scope query tests |
| **R-04:** Policy service times out, API automatically allows | Fail securely, secure defaults | Authorization decision rule returns error/deny safely; policy service availability engineered separately | Timeout, disconnect, invalid response, and fallback state tests |
| **R-05:** Public URL is shared, exposing grades | Secure defaults, minimize attack surface | Private file store; downloads authorized via API or signed URLs with lifetime and scope limits per business requirements | Inspect store config, test unauthenticated URLs, expired URLs, and permission revocation |
| **R-06:** Job creation spam overloads DB/CPU | Minimize attack surface, defense in depth | Job creation rate limits per identity/tenant, report size limits, worker and queue quotas | Load tests exceeding quota, concurrent job floods, measuring cross-tenant impact |
| **R-07:** Old reports remain after they are no longer needed | Secure defaults, least privilege | Report retention/deletion policy, limited access lifetimes, and restricted service read permissions | Verify file lifecycle, expired objects, and read access after deletion |
| **R-08:** Public debug mechanism leaks filenames or tokens | Minimize attack surface, fail securely | Disable debug in production; scrub secrets from logs/responses; restrict log access | Audit environment configs, inspect log samples and error responses |

Rows must match **real system risks**. If the product is not multi-tenant, R-01 should be adjusted to another ownership scope (user, group, class); never retain a risk row just because a template had it.

### 6.3. Deep Dive into One Row: R-01

**Risk:** A user bypasses authorization by submitting another class's `courseId`.

**Principle:** *Complete mediation* requires checking permissions on every access path; *least privilege* limits the data scope and permissions a service can use; *defense in depth* adds constraints at the data access layer.

**Control at the API:** derive the tenant from the authenticated identity; allow `exportGrades` only if policy permits that person to export data for the specific class.

**Control at the data layer:** queries must filter by both the class and the system-determined tenant; narrow the data connection identity's permissions if the architecture allows. Database-level policy mechanisms may be considered when appropriate, while still evaluating context propagation and testing against cross-tenant access.

```ts
// Pseudocode: function names and auth mechanisms depend on the application.
async function requestExport(request) {
  const actor = requireAuthenticatedUser(request);

  // Tenant comes from the authenticated context, never trust client-sent fields.
  const course = await courseRepo.findByTenantAndId(
    actor.tenantId,
    request.params.courseId
  );
  if (!course) return notFound();

  const permission = await policy.can(actor, "exportGrades", course);
  if (!permission) return forbidden();

  const job = await exportRepo.create({
    tenantId: actor.tenantId,
    courseId: course.id,
    requestedBy: actor.id
  });
  return accepted({ jobId: job.id });
}
```

This snippet only illustrates checking before creating a job. It **does not prove the entire workflow is safe**: the worker must also restrict read scope and handle permissions changing while queued; the download API needs its own authorization checks; job creation and enqueuing need error and duplicate handling.

**Evidence:** API returns denial when the actor attempts an out-of-scope class; DB queries cannot return another tenant's records; the worker cannot use a tampered job to expand scope; the download API cannot access the report once permission is lost.

**Residual risk:** Legitimately authorized users may still intentionally or accidentally disclose the report after downloading. Consider export controls, retention policies, and monitoring per information protection requirements.

### 6.4. Deep Dive into Another Row: R-04

**Risk:** The authorization service times out; the API treats every request as allowed to avoid disruption. This is a risk **from failure-path design**.

**Principle:** *Fail securely* and *secure defaults*. Without sufficient information to authorize a sensitive operation, access must not be granted by default.

**Control:** the client receives a controlled error response; the API neither creates a job nor issues a download URL; the incident is recorded in operational channels; timeouts, redundancy, recovery mechanisms, and explicitly designed permission cache policies are applied.

**Evidence:** simulate policy service timeouts, 5xx errors, malformed responses, and connection drops. Verify no path grants unintended permissions.

**Trade-off:** denying sensitive operations when authorization cannot be verified may reduce availability. Solve availability via redundancy and incident handling design, not by skipping authorization checks.

## 7. Classifying Controls to Avoid Confusing Prevention with Detection

Controls can serve different purposes:

| Control Type | Purpose | Example with Grade Exports | Limitations |
| --- | --- | --- | --- |
| **Preventive** | Stop unauthorized actions from happening | Class/tenant authorization checks; private bucket | Can be misconfigured or bypassed via missed paths |
| **Detective** | Identify anomalous behavior or incidents | Alerts on sudden spikes in report exports | May only detect after data has already been read |
| **Corrective / recovery** | Reduce damage or restore the system to a safe state | Revoke permissions/tokens, delete download paths, handle and recover post-incident | Cannot necessarily recall data already disclosed |

For example, logging cross-tenant access is necessary for investigation, but it does not replace **denying access**. When building a traceability table, specify which controls block, which detect, and which support recovery, so the system's protection is not overestimated.

Additionally, distinguish:

- **Design control:** required architectural rule, e.g., all report downloads pass through an authorization gate.
- **Implementation control:** realization of that mechanism, e.g., API middleware/policy and file store policy.
- **Operational control:** ensuring the mechanism stays intact, e.g., monitoring public exposure configs, periodic access reviews, and responding to alerts.

A design control that is not implemented or not maintained should not be counted as reducing risk in production.

## 8. Evaluating the Effectiveness of the Risk → Principle → Control Chain

### 8.1. Coverage Check: Which Paths Remain Unprotected?

For a sensitive asset, list actual access paths: UI views, search APIs, export APIs, download endpoints, background workers, admin reports, and partner integrations. Then verify whether each path has appropriate controls.

For example, a report created after API authorization checks but stored at a public URL fails the data confidentiality objective; the download path completely bypasses the export-creation API control.

**Check question:** Does this control protect *every path* leading to the asset, or only the path the team is demoing?

### 8.2. Independence Check: Can Layers Fail Simultaneously?

Two control layers that both read tenant from a client-sent `tenantId` parameter share the same input assumption and can fail together to allow cross-tenant access. Adding more boxes on a diagram does not reduce risk if both trust an unverified source.

**Check question:** When one assumption or component is compromised, can another layer still operate independently to limit the consequences?

### 8.3. Failure Check: State When Verification Fails

Do not test only valid/invalid permissions. Test policy service timeouts, DB disconnects, invalid responses, deleted objects, replayed queue messages, and permission changes while a job is pending.

**Check question:** Can missing information accidentally fall through into the "allow" branch?

### 8.4. Operational Check: Is the Control Maintained?

Even a properly designed mechanism can lose effectiveness due to misconfiguration, service privilege creep over time, new endpoints omitting checks, or unmonitored logs.

**Check question:** Is there an accountable owner, monitoring condition, and trigger for reviewing the control when architecture changes?

### 8.5. Assessing Residual Risk

After selecting and verifying controls, re-evaluate **likelihood** and **impact** assuming the controls are operating. Never automatically mark residual risk as "low"; state the rationale.

Example:

- Before controls: an authenticated user can change an ID to download any class's report; impact can be severe.
- After controls: out-of-class and cross-tenant operations are blocked, file store is private by default; direct privilege-bypass risk is reduced.
- Remaining risk: an authorized account can be compromised, an authorized user can share the report, or a new deployment mistake could expose a download path.

If residual risk exceeds the organization's acceptance threshold, add or change controls, modify the feature, narrow the scope, or escalate to the risk owner for a decision. Acceptance thresholds should not be assumed unilaterally by developers when business requirements are missing.

## 9. Risk–Principle–Control Matrix Template for Reviews

A practical template should help reviewers **trace from rationale to evidence**:

| Field | How to Record | Example |
| --- | --- | --- |
| **Risk ID** | Stable ID linking tickets/decisions/tests | R-02 |
| **Asset & scenario** | Asset, actor, abuse path, consequence | Guessable job ID allows downloading another user's grade report |
| **Likelihood & impact** | Levels and contextual justification | Medium likelihood, high impact: sensitive data |
| **Principle** | Guiding rule, stating why it fits | Complete mediation: check on every download |
| **Control ID & placement** | Specific mechanism, enforcement point | C-02: API verifies permissions on job and tenant |
| **Owner** | Person/team responsible for implementation and operation | Backend team; Platform team managing bucket |
| **Verification** | Expected tests/configs/evidence | T-02: another user calling the download URL is denied |
| **Residual risk** | Unresolved portion; handling plan | Authorized users may share downloaded files |
| **Status** | Proposed / implemented / verified | Verified after tests and config inspection |

When multiple risks share one control, the same Control ID can be referenced across multiple rows. When one risk needs multiple controls, list each control and its associated evidence explicitly; never use vague phrases like "secured."

### Naming Rules and Acceptance Criteria

Example of a row clear enough to turn into implementation work:

```text
RISK R-02
Asset: Exported grade report file.
Scenario: An unauthorized person knows jobId and calls the download API.
Impact: Grade exposure beyond permitted scope.

PRINCIPLE
Complete mediation; secure defaults.

CONTROL C-02
API authenticates and checks permissions on job + source data on every download;
private bucket, no public ACL.
Owner: Backend (API), Platform (bucket/IAM).

VERIFICATION T-02
- Still-authorized owner can download the file.
- Accounts in another tenant or with revoked permissions cannot download.
- Direct file store URL grants no public access.
- Policy service failure returns no data and issues no download URL.

RESIDUAL RISK
Authorized users can share copies of downloaded files.
Further evaluate data export control policies and retention periods.
```

## 10. Common Mistakes When Mapping

### Mistake 1: Attaching Principles as Slogans

**Wrong:** "Data leak risk → defense in depth → have multiple security layers."

**Better:** "Cross-tenant data exposure risk → complete mediation and defense in depth → API checks class permissions, queries filter by tenant, report store is private; test cross-tenant access on all three paths."

A principle is valuable only when it drives a **specific design decision**.

### Mistake 2: Choosing Controls Based on Existing Tech

**Wrong:** "WAF is deployed, so unauthorized resource access risk is handled."

A WAF can help against certain attack patterns, but it does not replace business object authorization. Return to the condition causing the risk: is the caller allowed to read **this object**?

### Mistake 3: Testing Only the Happy Path

**Wrong:** "Assigned instructor successfully exported grades."

This result proves part of the feature works, not that students, instructors from other classes, external tenants, or users with revoked permissions are denied.

### Mistake 4: Treating Logging as Prevention

Logs and alerts detect signs of incidents; they do not fix an API serving unauthorized data. Place a **preventive control** on the access path, then add a **detective control** if needed.

### Mistake 5: Ignoring Risks Introduced by the Control

A centralized control can create a single point of failure; permission caches can go stale; proxying downloads through an API can create bottlenecks. Evaluate effects on availability, operations, and permission lifecycles when choosing an option.

### Mistake 6: Concluding Security Because a Control Was "Written"

A control may exist in docs without being implemented, exist in code without being called, or be properly deployed while production config leaves access open. The "verified" status is appropriate only with evidence from the relevant paths and environment.

## 11. Practice Exercise: Mapping for a Grading Webhook

A learning application sends submissions to an external auto-grading service. The partner posts results to `POST /webhooks/grading`; an internal service updates grades in the DB.

The team identifies three scenarios:

- **A:** An attacker sends a forged webhook to alter student grades.
- **B:** The partner resends an old result after a submission has been re-graded, overwriting the newer grade.
- **C:** The service identity receiving webhooks has permissions to modify all data in the DB, so if compromised it can alter many assets other than grades.

Fill in for each scenario: **risk scenario**, **principle**, **where the control sits**, **verification**, and **residual risk**. For each control, identify whether it is preventive, detective, or corrective.

### Suggested Solution

| Risk | Principle | Control and Enforcement Point | Verification | Residual Risk |
| --- | --- | --- | --- | --- |
| **A:** Forged webhook leads to grade tampering | Complete mediation, secure defaults | At the webhook gateway: verify sender via signature or suitable authentication mechanism; bind result to a valid job; deny unverified sources by default | Send webhooks with missing/invalid signatures or missing jobs; grades remain unchanged | Webhook credentials may leak; need key protection and rotation |
| **B:** Stale event overwrites newer result | Fail securely, defense in depth | At business processing: check job and submission state/version; apply idempotency and valid update constraints | Replay webhooks and send old results after newer results; final grade follows rules | Contention between updates; need authoritative precedence rules |
| **C:** Compromised webhook component modifies broad data | Least privilege, separation of duties | At service and DB: separate event-receiving privileges from admin privileges; service identity can only perform required business operations | Attempt modifications on other tables, admin actions, and out-of-scope data; must be denied | Valid permissions of the component can still be abused; monitor anomalies |

Example A shows that a valid signature proves the message matches the configured authentication mechanism; it **does not prove by itself** that the job, student, timestamp, or grade value are valid. Business controls must still verify those conditions.

## 12. Design Document Review Checklist

- [ ] Does every risk have a concrete **scenario, asset, and consequence**, not just a vulnerability name?
- [ ] Does every principle explain why it reduces the corresponding risk?
- [ ] Does every control specify **enforcement point, trusted decision data, allow/deny rules, and owner**?
- [ ] Are there controls covering background processing paths, data download paths, and tenant boundaries?
- [ ] Are **preventive, detective, and corrective** controls distinguished?
- [ ] Do defense layers add independent value rather than sharing a flawed assumption?
- [ ] Do missing config, timeouts, or invalid data lead to a safe state?
- [ ] Are both **allow** and **deny** cases tested on real paths?
- [ ] Do implemented controls have evidence from the configurations and runtime environment being protected?
- [ ] Are residual risks, trade-offs, and ownership for acceptance or mitigation documented?

### Conclusion

**Risk** tells *why to protect*; **principle** guides *how to reason during design*; **control** is *the mechanism enforced in the right place*; **verification** shows *whether the mechanism actually works*; **residual risk** forces the team to face what remains unresolved. When these five elements are linked into a traceability chain, secure design principles become concrete architectural decisions that can be implemented and evaluated before software is put into use.
