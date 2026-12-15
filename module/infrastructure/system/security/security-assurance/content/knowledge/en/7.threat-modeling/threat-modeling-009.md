# Threat Mitigation Measures

## Learning Objectives

After this lesson, you can:

- Distinguish **threat**, **threat scenario**, **vulnerability**, **risk**, and **mitigation**.
- Translate a threat modeling scenario into protective measures with **owners, requirements, verification criteria, and evidence**.
- Choose appropriate treatments: avoiding risk sources, preventing, detecting, containing impact, responding, recovering, or escalating residual risk decisions.
- Apply **STRIDE** to suggest mitigations, then verify whether the measures genuinely sever the attack path in the architecture under review.
- Evaluate effectiveness and limitations of multiple control layers, update **residual risk**, and state **security assurance** conclusions from relevant checks.
- Practice on a Java/Spring Boot example with a learning-progress export API and file storage, connecting threat → control → test/audit → remediation.

## 1. What Does "Mitigating a Threat" Actually Reduce?

A **threat** is a source or circumstance capable of harming assets and security objectives. A **threat scenario** describes a concrete path for that to happen: actor, preconditions, entry point, action, and consequence. A **vulnerability** is a weakness that can be exploited. **Risk** combines likelihood and impact (per the organization's evaluation methodology). **Mitigation** refers to one or more measures aimed at lowering likelihood, lowering impact, or improving detection, prevention, and recovery.

Example: "a user can change an ID to download someone else's certificate" is a **scenario**. The API's lack of per-certificate authorization checks is a **weakness**. Loss of student data confidentiality and certificate abuse risk are **consequences**. Server-side permission checks before returning files, locking down storage access, and denial testing are **mitigation measures** that help address the risk.

Pitfall to avoid: a control may **reduce** risk without **eliminating** the threat. HTTPS reduces eavesdropping/tampering in transit under appropriate conditions, yet does not stop an authorized account given excessive permissions. Adding logging supports detection and investigation; logging does not itself prevent unauthorized file downloads. Every measure must be explained by the **specific harm path it affects**.

In the **SECURITY_SECURITY_ASSURANCE** module, threat modeling value does not stop at listing attack scenarios. The next goal is producing an **evidence-backed argument** that selected measures satisfy security objectives, with clear scope, assumptions, remaining gaps, and accountability.

### 1.1. Inputs and Outputs of Selecting Mitigations

| Input from Threat Modeling | Question to Answer | Expected Output |
| --- | --- | --- |
| Assets and protection objectives | What must stay confidential, intact, available, or traceable? | Security objectives and corresponding requirements. |
| Data flow diagrams, trust boundaries | Which components does data traverse, who trusts whom, where are entry points? | Control placement points and scope to evaluate. |
| Threat scenarios and assumptions | What does the actor do, with what privileges/conditions, and what outcome? | Attack path to block/contain and test conditions. |
| Existing controls | Where are protections placed, and has effectiveness been tested? | Design or operational gaps. |
| Risk appetite/limits | What risk level exceeds acceptable thresholds? | Priorities, release-blocking conditions, escalation paths. |
| Existing evidence | Which tests/audits/configs still hold for this version and environment? | Provable claims or list of missing evidence. |

**The best output** is a traceable link: `threat ID → security requirement → mitigation/control → owner → verification → evidence → residual risk → decision`. A mere checklist of "enable TLS, enable firewall, enable logs" is insufficient.

## 2. Placing Mitigations at the Right Point on the Attack Path

A threat scenario should be written specifically enough to verify. Simple phrasing template:

> **Actor** exploits **weakness or condition** at **entry point/component** to **perform action**, thereby impacting **asset and security objective**.

Example on a class progress export API: "Instructor A changes `courseId` when calling the data export API. If the service checks only the `TEACHER` role without verifying A is assigned to teach that class, A can generate a file containing class B's grades." This scenario pinpoints entry point, wrong assumption, asset, and consequence.

A useful reasoning exercise is locating **where to break the harm chain**:

```mermaid
flowchart LR
    A["Actor sends different courseId"] --> B["API checks only TEACHER role"]
    B --> C["Job generates CSV for unassigned class"]
    C --> D["File stored in object storage"]
    D --> E["Caller downloads another class's data"]
    F["M1: identity authentication"] -.-> B
    G["M2: per-courseId authorization"] -.-> B
    H["M3: file download authorization binding"] -.-> D
    I["M4: anomalous access monitoring"] -.-> E
```

In the diagram, **M1 – authentication** does not stop a logged-in user lacking access to class B. **M2 – object-level authorization** directly targets the root flaw. **M3 – download-path authorization control** limits exploitation even if a job is mistakenly created. **M4 – monitoring** aids detection and investigation yet does not replace M2/M3.

For each measure, ask three questions: **where does it sit on the attack path?**; **if it fails, which layer still protects?**; **how do we prove it actually operates?**

## 3. Strategies for Treating Threats and Risks

Not every threat is solved by a single library or config line. A mitigation plan may combine multiple approaches:

| Strategy | Purpose | Examples and Limitations |
| --- | --- | --- |
| **Avoid** | Eliminate the activity or entry point creating risk. | Remove unnecessary export endpoints entirely; must weigh business need. |
| **Prevent** | Stop the actor from carrying out the harmful action. | Per-`courseId` authorization, validation, network restrictions, risk-based MFA. |
| **Detect** | Recognize anomalous behavior or broken controls promptly. | Audit logs, anomalous download alerts, config drift checks. |
| **Contain/limit** | Narrow affected assets, timeframe, and privilege scope. | Least-privilege worker, bucket separation, quotas, TTL for exported files. |
| **Respond** | Handle suspected or confirmed realized threats. | Revoke tokens, invalidate URLs, investigate and escalate incidents. |
| **Recover** | Restore data/services and proper operating conditions. | Restore intact data, rotate keys, re-check configs and audits. |
| **Transfer/share impact** | Allocate certain financial or operational consequences by agreement. | Insurance or contract clauses; does not transfer full duty to protect users. |
| **Accept residual risk** | Decide to retain a specific risk within authorized limits and authority. | Record with rationale, evidence, compensating controls, risk owner, and review date. |

**Mitigation in the narrow sense** usually focuses on preventive/detective/containment controls. **Risk treatment** is the broader decision encompassing avoiding, reducing, transferring, or accepting. Never call an approved exception "patched": that decision **does not make the weakness disappear**.

### 3.1. Defense in Depth Means Distinct Meaningful Layers

For a CSV file containing learner data, layers could include: authorization checks at the job-creation API; restricting worker service account privileges; private storage; binding downloads to permitted users or narrowly scoped, short-lived URLs; access monitoring; automatic file deletion upon expiry.

The argument "we have multiple layers" is strong only if those layers **do not share a single flawed assumption**. For example, if both the export API and download API trust the `TEACHER` role without checking class assignment, both fail together. Watch for **common-mode failures**, check ordering, privilege scope, and bypass possibilities.

## 4. Suggested Mitigations by STRIDE

**STRIDE** categorizes threat types to ask systematic questions. The list below suggests controls; it is **not a closed list**, and picking a control from the table does not automatically solve a threat.

| STRIDE Category | Example Threat Scenario | Measures Worth Considering | Evidence to Check |
| --- | --- | --- | --- |
| **Spoofing** | Forged/wrong-issuer token still accepted by API. | Verify signature, issuer, audience, expiry; key management, appropriate strong auth. | Tests with bad sig/issuer/audience/expired tokens; actual IdP and resource server configs. |
| **Tampering** | Caller modifies grades or job params without authorization. | Per-record write authorization, business validation, integrity controls, DB permissions. | Negative tests, transaction/authorization reviews, change audit trails. |
| **Repudiation** | Unable to trace who exported student grade files. | Audit events with authenticated identity, correlation ID, timestamp, protected and access-limited logs. | End-to-end log creation and lookup tests; log edit/delete permission checks. |
| **Information Disclosure** | Another class's CSV downloaded or bucket becomes public. | Object-level authorization, private storage, data minimization, suitable encryption, TTL and download controls. | Cross-access tests, bucket policies, runtime download flow observations. |
| **Denial of Service** | User triggers thousands of export jobs exhausting CPU/storage. | Rate/quota limits, concurrency caps, timeouts, backpressure, monitoring and recovery. | Authorized load/abuse tests, queue metrics, alert thresholds, and handling drills. |
| **Elevation of Privilege** | Regular user changes role in request to generate admin reports. | Server-side permission checks, least privilege, distrust self-asserted roles, IAM reviews. | Missing/wrong role tests, bypass path reviews, runtime IAM/configs. |

Some situations do not fit neatly into one STRIDE box, or belong to multiple categories at once. For example, an unchecked export path is both **Elevation of Privilege** in behavior and **Information Disclosure** in consequence. The method aims to ensure teams **do not miss questions**, not to count filled boxes.

### 4.1. Complementing STRIDE: Business Logic, Privacy, and Supply Chain

Also look at threats grounded in **business logic** and **dependencies**:

- A legitimate instructor authorized for one class uses an export feature to pull multi-class data via hidden filters.
- An analytics tool receives more fields than the approved purpose, even though nobody bypassed authentication.
- A vulnerable dependency causes real impact only when the relevant feature is activated at runtime.
- A secret is written into logs during error handling.
- An operations team turns off audit logging to boost performance, losing investigative evidence.

Analyze permissions, data flows, owners, trust boundaries, and impact on individuals. A formally complete STRIDE table can still miss product-specific threats if the team lacks business understanding.

## 5. How to Select and Prioritize Mitigations

A good control must **fit the threat**, be **operationally feasible**, be **measurable**, and **reduce risk to approved limits**. Common factors:

1. **Impact if unaddressed:** what data is exposed, can grades be altered, how long could service stop, are there mandatory obligations?
2. **Exploit likelihood and conditions:** Internet-exposed or not, required privileges, trivial steps or rare conditions?
3. **Current control effectiveness:** paper design, staging test, or verified in production?
4. **Risk reduction of options:** which attack path does the control sever, and does it rely on other assumptions?
5. **Cost and side effects:** performance, complexity, operability, privacy, user experience, risk of breaking service availability.
6. **Implementation time and temporary mitigation:** is there a safe containment measure before the root fix?
7. **Verifiability:** are there tests/reviews/runtime observations to prove the control meets criteria?
8. **Risk appetite and authority:** is residual risk within limits, or must it block release, escalate, or seek another decision?

Do not rely solely on CVSS scores, measure popularity, or control count. For instance, upgrading a library version matters for dependency vulnerabilities, yet does not fix an **object-level authorization** bug in Java logic. Conversely, adding authorization tests does not make an already-leaked secret safe: revoke/rotate the key and assess impact scope.

### 5.1. Mitigation Decision Table

| Threat ID | Contextual Priority | Immediate Action | Root Measure | How to Prove | Residual Risk |
| --- | --- | --- | --- | --- | --- |
| `T-EXP-01`: instructor exports wrong class | High due to broad personal data exposure | Disable/temporarily restrict export if actively exploited or uncontrollable. | Server-side instructor–class authorization; re-check permissions at download. | Role/class-level tests, review of all endpoints and real builds. | Unchecked side paths or revocation timing may retain risk. |
| `T-EXP-02`: export URL leaked | Depends on data, lifetime, and accessibility | Invalidate tokens/URLs per runbook when leakage is suspected. | Private storage, short-lived URLs, or API-authorized downloads. | Unauthorized access tests, TTL/revocation, storage and CDN review. | Leaked URLs remain usable during validity window if not immediately revocable. |
| `T-EXP-03`: excessive job creation | Depends on capacity and class impact | Temporarily cap concurrency and monitor queues. | Rate limits, quotas, job size caps, timeouts/backpressure. | Controlled abuse/load tests, limit metrics, and recovery. | Abnormal spikes may still strain service. |
| `T-EXP-04`: no file download trail | High if data access investigation is required | Enable/restore proper logging via change process. | Secure audit events and reliable log pipeline. | Test log creation, delivery, querying; check retention and permissions. | Uninstrumented behaviors may still lack logs. |

Priorities in the table are **illustrative only**. Actual classification must consider data, scale, exploitability, controls, and organizationally approved thresholds. When a threat lacks sufficient evidence, record **`INSUFFICIENT_EVIDENCE`**, never defaulting to low risk.

## 6. End-to-End Example: Class Progress Export on Java/Spring Boot

### 6.1. Context and Boundaries

Suppose a learning platform exposes `POST /api/courses/{courseId}/progress/exports`. Authenticated users can be students, instructors, or admins. Only an instructor assigned to a class may request a progress CSV export; a worker generates the file in object storage. Files are downloaded via a separate endpoint.

Boundaries and assumptions to record:

- **Browser → API:** all client-sent parameters (including `courseId`, `exportId`) are untrusted data.
- **API → assignment data:** instructor–class permission sources must be governed and checked at the time of action.
- **API/worker → database and storage:** service accounts hold least privilege; the worker is not permitted by default to read all data or issue perpetual URLs.
- **Downloader → CSV file:** permission to create a job **does not imply** permission to download any `exportId`; unauthorized users must not learn file contents.
- **Operations → logs/backups:** may contain learning data or sensitive metadata; restrict purpose, access, and retention.

```mermaid
flowchart TB
    U["Instructor / Browser"] -->|"1. Create export"| API["Spring Boot API"]
    API -->|"2. Check class permissions"| AUTH["Course authorization"]
    API -->|"3. Create principal-bound job"| Q["Job queue"]
    Q --> W["Export worker"]
    W -->|"Read class data"| DB[("Learning DB")]
    W -->|"Store private file"| ST[("Private object storage")]
    U -->|"4. Request download exportId"| DL["Download endpoint"]
    DL -->|"Check download auth/TTL"| AUTH
    DL -->|"Read file once permitted"| ST
    DL -->|"Write audit"| LOG[("Security logs")]
    A["Unassigned user"] -.->|"Swap courseId/exportId"| API
    A -.->|"Attempt direct download"| DL
```

The diagram is a **design model**, not a test result. If the actual download path provides a presigned URL directly to storage, replace the download branch accordingly and assess TTL, scope, revocation, and URL forwarding; do not use the diagram above to conclude a different implementation path is safe.

### 6.2. Turning Threats into Requirements and Controls

| Threat | Verifiable Requirement | Control to Implement | Key Verification Cases |
| --- | --- | --- | --- |
| `T-EXP-01`: unassigned person creates export | `SEC-EXP-01`: only principals authorized for the class at request time may create jobs. | Server-side authorization by `courseId`, distrusting client-asserted roles or permissions. | Assigned instructor permitted; students and other-class instructors denied. |
| `T-EXP-02`: another person downloads file via `exportId` | `SEC-EXP-02`: every download checks job/file rights and expiration conditions. | Bind job to class/principal, re-check permissions or scoped/TTL download token. | Unauthorized users, expired URLs, and newly revoked rights handled per policy. |
| `T-EXP-03`: public bucket or over-privileged worker | `SEC-EXP-03`: storage and worker hold only necessary permissions; no public access. | Private bucket, least-privilege IAM, network restrictions, IaC/runtime checks. | Check bucket policies and out-of-scope requests; inspect service account rights. |
| `T-EXP-04`: exporting excessive data | `SEC-EXP-04`: CSV contains only fields approved for class reporting purposes. | DTO/field allowlist, query scope bounds, data classification. | Inspect schemas/data fixtures; no extra data fields or out-of-scope classes. |
| `T-EXP-05`: overload from exports | `SEC-EXP-05`: limit concurrent jobs, frequency, and size per policy. | Quotas, queue bounds, timeouts, rate limits, circuit breakers if appropriate. | Exceeding-limit tests, queue metrics, and rejection/load-shedding behavior. |
| `T-EXP-06`: unable to investigate actions | `SEC-EXP-06`: trace requests, downloads, and denial decisions without raw tokens/CSV data. | Audit logs, correlation IDs, log sanitization, and retention. | End-to-end event tests; log read/edit permission checks; verify no secrets logged. |
| `T-EXP-07`: files persist too long | `SEC-EXP-07`: files are removed/expired per organizationally approved timeframe. | Lifecycle policies, cleanup jobs, access cancellation, and delete-failure monitoring. | Expiration tests, metadata/storage checks, and retries on cleanup failure. |

`SEC-EXP-xx` codes and rules above are **learning examples**, not a mandatory standard's control catalog. Adapt to the real application, operating conditions, policies, and applicable laws.

### 6.3. Java Control Example: Blocking at the Service Layer

Spring Security can enforce authorization at the service layer to constrain bypass paths from other controllers, provided **method security is enabled** and the authorization bean uses trustworthy information:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class CourseExportService {
    private final ExportJobRepository jobs;

    CourseExportService(ExportJobRepository jobs) {
        this.jobs = jobs;
    }

    @PreAuthorize("@courseAccess.canExport(authentication, #courseId)")
    public ExportJobId requestExport(long courseId) {
        // Job must bind to class and server-authenticated principal.
        return jobs.enqueue(courseId);
    }
}
```

`courseAccess` is a **hypothetical** application policy bean. It must check authenticated status and the instructor–class relationship stored in trusted data, not merely `hasRole('TEACHER')`. In a real application, `jobs.enqueue(...)` needs sufficient identity/owner context to govern download paths, and controller, worker, and download endpoint must all apply appropriate controls. The snippet illustrates **control placement**, without itself proving policy correctness.

### 6.4. Illustrating Positive and Negative Tests

Suppose fixtures assign class 42 to `teacher-a`, `teacher-b` is unassigned, and the API enforces CSRF rules per actual configuration:

```java
@Test
@WithMockUser(username = "teacher-b", roles = "TEACHER")
void unassignedTeacherCannotCreateExport() throws Exception {
    mockMvc.perform(post("/api/courses/42/progress/exports")
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "teacher-a", roles = "TEACHER")
void assignedTeacherCanCreateExport() throws Exception {
    mockMvc.perform(post("/api/courses/42/progress/exports")
            .with(csrf()))
        .andExpect(status().isAccepted());
}
```

These are illustrative tests; `csrf()` is a Spring Security test helper, not implying every API must use CSRF tokens: that depends on authentication mechanisms and real configuration. Add tests for unauthenticated users, students, authorized/unauthorized admins, newly revoked rights, someone else's `exportId`, storage failures, and expiration windows. Specifically, testing export creation **does not prove** the download path is secure.

If CI tests use mocks that disable `courseAccess` itself, they are not valid evidence of authorization effectiveness. Tests must exercise the real mechanism described by the claim, use sufficiently realistic fixtures, and link results to a build.

## 7. Evidence: Proving Mitigations Reduce Threats

When deploying a mitigation, evaluate both **design effectiveness** (whether the design fits the threat) and **operating effectiveness** (whether the measure operates properly in the target environment/version).

| Evidence Type | Which Claim Does It Support? | Limitations to State |
| --- | --- | --- |
| Threat models, DFDs, and design reviews | Attack paths, trust boundaries, and control locations identified. | Correct diagram on paper does not prove right implementation. |
| Code/config reviews | Authorization, validation, IAM, logging configured as required where reviewed. | May differ at runtime or miss entry points. |
| Unit/integration/security tests | Controls behave properly for chosen fixtures and test cases. | Passing tests do not prove all cases, endpoints, or versions. |
| Scoped DAST/penetration tests | Certain attack paths proven exploitable/non-exploitable under test conditions. | Does not prove no untested vulnerabilities remain. |
| Runtime/IaC/permission evidence | Deployed configs, bucket policies, permissions, and ingress within inspected scope. | May drift after the observation timestamp. |
| Audit logs, monitoring, and drills | Events detected/recorded; response or recovery procedures work under test conditions. | Logging does not prevent; alerts do not mean someone responded. |
| Post-remediation retests | Specific finding addressed in the tested build and environment. | Must evaluate exploit variants and compensating controls. |

### 7.1. Building Claim – Argument – Evidence (CAE)

**Claim:** "On release R and the listed export creation/download paths, users not assigned to a class cannot read exported progress data."

**Argument:**

1. APIs, workers, storage, and download paths are inventoried; trust boundaries that could expose data were evaluated.
2. Job creation and file downloads enforce object-level and assignment-state authorization checks.
3. Storage/workers hold no privileges broader than needed and provide no uncontrolled public paths.
4. Positive/negative tests, config reviews, and runtime observations support the conclusion on the examined build.

**Evidence:** data flow diagrams, role/object/cross-owner download tests, server-side policy reviews, bucket/worker IAM checks, TTL test results, deploy logs, build record, and open findings report.

**Limitations:** If permission revocation between job creation and file download has not been tested, one cannot make a broader claim like "permissions are always accurately checked in every case." Explicitly document the gap and plan for additional testing.

### 7.2. Sample Traceable Threat-to-Control Record

```yaml
threat_id: T-EXP-01
system: learning-platform
scenario: "Unassigned teacher exports another class"
asset: "Personal learning progress"
scope:
  endpoint: "POST /api/courses/{courseId}/progress/exports"
  release: "<release-id>"
  environment: "<tested-environment>"
security_requirement: SEC-EXP-01
controls:
  - "Server-side class-level authorization"
  - "Separate authorization for download"
verification:
  - case: "Unassigned teacher denied"
    expected: 403
    evidence_ref: "<ci-run-or-test-artifact>"
  - case: "Assigned teacher can request"
    expected: 202
    evidence_ref: "<ci-run-or-test-artifact>"
assurance_state: INSUFFICIENT_EVIDENCE
unknowns:
  - "Download after assignment revocation not yet tested"
risk_owner_role: "authorized-service-risk-owner"
reviewer_role: "security-assurance-reviewer"
reassess_on:
  - "Authorization, export flow, IAM or storage change"
```

This is a **template**, not an execution result. Do not mark `PASS` simply because code was written or tests exist; real run artifacts, results, and timestamps tied to the version are required. Avoid storing tokens, CSVs with personal data, or secret-bearing configs in broadly shared reports.

## 8. Accepting Mitigations: From Requirements to Acceptance Criteria

Mitigations need **verifiable criteria before closing findings**, avoiding vague statements like "secured," "added checks," or "enabled logging."

Example criteria table:

| Requirement | Pass Criteria | Fail / Insufficient Evidence Conditions |
| --- | --- | --- |
| `SEC-EXP-01` – authorized export creation | Assigned instructors can create; other-class instructors/students denied; no known bypasses in scope. | Test fails; side flows unreviewed; fixtures bypass real authz checks. |
| `SEC-EXP-02` – authorized file download | Proper principals can download; unauthorized/expired principals cannot retrieve data per policy. | URLs/files remain accessible out of scope; revocation/TTL untested. |
| `SEC-EXP-03` – private storage | Bucket and objects have no public access outside approved scope; worker uses least-privilege IAM. | Runtime policy unchecked or permissions altered post-deploy. |
| `SEC-EXP-05` – job abuse protection | Exceeding quotas yields expected responses/limits without exhausting resources past test thresholds. | Unload-tested, or config exists without actual observation. |
| `SEC-EXP-06` – audit trail | Requests, allow/deny results, and downloads produce queryable logs without leaking secrets. | App logs exist yet drop en route to central store, or lack identity. |

Assurance results should have at least three states:

- **`PASS` within scope:** requirement reconciled against valid evidence on the specified version/environment.
- **`FAIL`:** a mandatory condition was tested and unmet; remediation/impact containment required.
- **`INSUFFICIENT_EVIDENCE`:** insufficient testing, unclear runtime state, or attack path unverified; cannot conclude passed.

Release-blocking thresholds and exceptions must follow approved **risk appetite/limits**. Merged code changes prove only source changes; findings cannot close without proper retesting. Risk owners can decide residual risk treatment within authority yet cannot waive mandatory obligations on their own.

## 9. Mitigation Implementation Plan Across the Development Lifecycle

Protective measures often span multiple people and systems, requiring assigned owners and verification milestones:

| Phase | Activity | Assurance Deliverable |
| --- | --- | --- |
| **Design** | Link threat IDs to security objectives/requirements, select controls, state assumptions. | Threat model, architecture, design decisions, test plan. |
| **Development** | Place checks at right layers, add allow/deny tests and error flows. | Code reviews, integration tests, commit-linked CI results. |
| **Integration** | Reconcile components, trust boundaries, secrets, IAM, data schemas, logging. | Cross-component test results, config reviews, issue/finding links. |
| **Release** | Assess residual risk, check gates, approve changes and rollback plans. | Release record, gate status, valid exceptions if any. |
| **Post-deploy** | Verify runtime, alerts, actual versions, and access rights in target environments. | Post-deploy checks, IAM/storage evidence, metrics. |
| **Operations** | Monitor drift, test response and recovery, re-verify when new threats emerge. | Audit logs, incident timelines, retest results, and periodic reviews. |

### 9.1. Suggested Responsibility Assignment

- **Developer/control implementer:** implements application mitigations, tests, and supplies source evidence.
- **Operator/platform:** implements configs, IAM, networking, logging, backups; verifies running state and handles drift.
- **Security architect/risk analyst:** helps assess threat scenarios, choose measures, ensure requirements lack blind spots.
- **Assurance reviewer:** checks claims, arguments, and evidence; identifies unproven areas.
- **Service owner:** prioritizes fixes, manages dependencies, and holds operational service accountability.
- **Authorized risk owner:** decides treatments for residual risk and exceptions per policy.

Having one individual both author a control and self-certify its effectiveness in high-risk scopes creates bias. Organizations need reviews or appropriate compensating controls, along with a traceable audit trail.

### 9.2. Response Sequence When a Mitigation Is Ineffective

```mermaid
flowchart TD
    A["Testing / audit / monitoring detects an issue"]
    B["Create finding with threat, requirement, scope, and evidence"]
    C{"Signs of an active incident?"}
    D["Trigger incident response / contain impact"]
    E["Assess risk and assign owner"]
    F["Fix control or change mitigation approach"]
    G["Retest exact attack path and runtime"]
    H{"Evidence sufficient and criteria met?"}
    I["Reviewer verifies, updates residual risk"]
    J["Keep finding open / escalate / handle valid exception"]
    A --> B --> C
    C -->|Yes or credible suspicion| D --> E
    C -->|Insufficient signs| E
    E --> F --> G --> H
    H -->|Pass| I
    H -->|Fail| J --> F
```

For example, if checks reveal a public export bucket post-release, the Operator must assess potential data access, restrict exposure per authorized runbook, preserve evidence, and escalate if incident signs exist. **Merely setting** the bucket back to private does not confirm prior data went unaccessed; history and consequences must be evaluated within observable scope.

## 10. Mistakes When Designing Threat Mitigations

| Mistake | Why Is It Dangerous? | How to Improve |
| --- | --- | --- |
| Picking controls by STRIDE label without checking attack paths. | Measure fails to affect actual exploit conditions. | Write concrete scenarios, pinpoint control locations, and test bypasses. |
| Authenticating users without object-level authorization. | Valid users still access others' resources. | Server-side authorization by principal, action, and resource. |
| Trusting frontend checks. | Clients can send direct requests or tamper with parameters. | Server enforces controls; frontend only assists UX. |
| Treating TLS or encryption as enough for every threat. | Does not prevent bad permissions, misuse, or DoS. | Match controls to confidentiality/integrity/availability objectives. |
| Logging without alerts/owners. | Critical detections go unnoticed, slowing response. | Define triggers, on-call, escalation, retention, and drills. |
| Storing exports in private buckets while returning unbounded URLs. | Anyone holding the URL can download within validity; sharing control lost. | Bind permissions, scope, TTL, consider revocation, and test end-to-end. |
| Seeing a green pipeline and closing threats. | Tests may be irrelevant or miss new access paths. | Trace threat → requirement → test → build/runtime evidence. |
| Self-accepting risk because fixing takes time. | Unauthorized exceptions that linger indefinitely. | Risk owner decides within limits, with interim controls and review date. |
| Failing to evaluate mitigation side effects. | Tight rate limits can block valid users; permission changes can break ops. | Test functionality, availability, recovery, and business impact. |
| Failing to re-verify after changes. | Old mitigations can break when IAM, IdP, config, or APIs change. | Reassessment triggers and release-tied evidence freshness. |

## 11. Self-Practice Exercise

**Scenario:** A Java/Spring Boot learning platform recently added PDF grade-report exports for instructors. Endpoint `POST /api/courses/{courseId}/grade-reports` checks the `TEACHER` role yet does not verify whether the instructor is assigned to that class. Export results are saved in object storage. The app returns a download URL valid for **24 hours** (hypothetical product duration) with no revocation mechanism. The system logs successful requests yet does not log file downloads. The team reports "we have HTTPS, a private bucket, and passing CI" and proposes closing all threats.

**Practice tasks:**

1. Write at least **four concrete threat scenarios** with actors, entry points, conditions, assets, and consequences; distinguish threats from vulnerabilities and risks.
2. Map each scenario to STRIDE where suitable, noting when one scenario spans multiple categories.
3. Choose **one root mitigation** and at least **one additional control** per scenario; state at which step on the harm path each control acts.
4. Write verifiable requirements for **report creation rights**, **report download rights**, **URL lifetime**, and **audit logging**.
5. Propose both positive/negative tests, runtime storage permission checks, and tests when instructor rights are revoked.
6. Build a table mapping threat → requirement → owner → verification → evidence → residual risk. For missing data, what status should be recorded?
7. Decide whether findings can be closed or release permitted given a **low risk appetite for student grade exposure**; state who must decide and what info is missing.

**Reference hints:** Cross-class access is a business authorization flaw that HTTPS cannot fix. Private buckets reduce direct exposure, yet download URLs remain an access capability needing scope/duration bounds and sharing/revocation checks. Passing CI supports only the tests that ran. Verify instructor class rights at report creation, enforce authorization or tokens on the download path, measure actual TTL, audit by principal/job, and review object storage permissions. Where post-revocation downloads or download-path logging remain unchecked, status is `INSUFFICIENT_EVIDENCE`; reproduced authorization flaws must stay `FAIL` for the related requirement until fixed and retested successfully.

## Summary

**Threat mitigation measures** are not a pre-enabled checklist of security technologies. They are decisions grounded in **specific attack scenarios and consequences** to sever harm paths, detect anomalies, limit impact, respond, and recover. In a **security assurance** program, every measure must connect across **threat → requirement → control and owner → test/audit → evidence → residual risk → decision and re-evaluation**. Conclude "pass" only when evidence is relevant, sufficiently scoped, and fresh; when information is lacking, clearly state what remains unproven and who is accountable for addressing it.
