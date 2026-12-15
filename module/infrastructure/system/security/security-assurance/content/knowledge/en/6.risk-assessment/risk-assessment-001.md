# Risk assessment: Evidence-based security risk assessment

## 1. What is risk assessment?

**Risk assessment** is a structured process for **identifying**, **analyzing**, and **evaluating** risks that can affect an organization's objectives. In information security, we examine assets, threats, weaknesses, exploitation conditions, and consequences to answer: *what can happen, how likely is it, what is the impact, is the risk acceptable, and what evidence supports the conclusion?*

In the **SECURITY_SECURITY_ASSURANCE** module, risk assessment is the basis for selecting **security requirements**, designing and verifying **security controls**, prioritizing **testing/auditing**, handling **findings**, and maintaining **continuous security assurance** as a system is developed, deployed, and operated. Without knowing which risks matter, a team can hardly prove that current evaluations cover the security objectives that actually need protection.

Risk assessment does not mean merely running a CVE scanner, reading a CVSS score, and labeling it `High`. A single technical vulnerability can create multiple scenarios with different levels of harm; conversely, risks such as exam disruption, inability to recover, business fraud, or authorization misconfiguration can exist without vulnerability scanners detecting them.

**Learning objectives:** After this lesson, learners will be able to:

- Define the scope, assets, security objectives, trust boundaries, and stakeholders before assessing.
- Write a concrete **risk scenario** rather than just naming a vulnerability or threat.
- Assess **likelihood**, **impact**, and uncertainty based on verifiable information.
- Distinguish risk **before controls**, **in the current state**, and **expected remaining after treatment**.
- Compare treatment options, present results in a **risk register**, and link them to assurance evidence.
- Know when to reassess after changes to code, architecture, environment, or threat context.

### Position of risk assessment in the assurance chain

```mermaid
flowchart TD
    A["Objectives and assets to protect"] --> B["Context, scope, risk criteria"]
    B --> C["Identify risk scenarios"]
    C --> D["Analyze likelihood, impact, controls, uncertainty"]
    D --> E["Evaluate against risk criteria"]
    E --> F{"Is it acceptable?"}
    F -- "No" --> G["Select treatment option, assign owner"]
    F -- "Yes, within authority" --> H["Record decision and monitor"]
    G --> I["Design/implement controls"]
    I --> J["Test, audit, collect evidence"]
    J --> K["Update residual risk and decision"]
    K --> H
    H --> L["Monitor operations, changes, and reassessment"]
    L --> B
```

The diagram shows two related but distinct loops: **risk assessment** helps determine what to prioritize; **assurance assessment** provides evidence of how well controls meet requirements. If testing reveals that a control does not work, the new result becomes input to update the risk assessment.

## 2. Core terminology and how to avoid confusion

| Term | Meaning in risk assessment | Learning platform example |
| --- | --- | --- |
| **Asset** | Something of value needing protection; can be data, systems, identities, secrets, or operational capabilities. | Student submissions, gradebooks, tokens, exam service. |
| **Security objective** | Desired security outcome for an asset. | Students can only read their own submission files; submitted work cannot be modified without authorization. |
| **Threat** | Cause or situation capable of causing harm. | A user attempting to read another student's file; storage infrastructure outage. |
| **Threat actor** | Actor capable of intentionally carrying out harmful actions. | A student account or someone who obtained a token. |
| **Weakness/vulnerability** | Flaw or weakness that can be exploited under specific conditions. | File download API uses an ID without checking ownership. |
| **Exposure / attack surface** | Degree of exposure and the interfaces/interaction paths that can be abused. | Internet-facing download endpoint, signed URL, storage bucket. |
| **Risk scenario** | Chain of conditions, events, assets, and consequences being evaluated. | Student B uses Student A's ID to download A's exam via the API. |
| **Likelihood** | Estimate of the risk scenario materializing within a stated timeframe and conditions. | Likelihood that B can gain unauthorized access during the exam. |
| **Impact** | Consequences if the scenario occurs. | Personal data exposure, loss of fairness, complaints. |
| **Inherent risk** | Risk before accounting for the considered controls according to the methodology convention. | Likelihood of unauthorized access if the API had no access controls. |
| **Current risk** | Risk with the controls that **actually exist and are effective**. | After authentication, permission restrictions, logging, and storage partitioning. |
| **Residual risk** | Risk remaining after the considered treatment option, once appropriately applied and verified. | Remaining risk of a new authorization bug after a patch. |
| **Risk owner** | Person with responsibility and authority to manage the risk and decide treatment per policy. | Online exam system owner or delegated role. |
| **Risk criteria** | Criteria for evaluating, comparing, prioritizing, and accepting risk. | Unauthorized disclosure of another student's exam is unacceptable. |
| **Evidence** | Information with clear enough provenance, scope, and method to support or refute an assessment. | Authorization tests on build X, access logs, production configuration. |
| **Uncertainty** | Unknowns, missing data, or unverified assumptions. | Bulk submission export API has not been tested yet. |

**Likelihood** does not mean "whether a vulnerability exists." **Impact** does not mean "exploitation difficulty." The **severity** of a CVE helps classify a vulnerability, but **business risk** requires additional context about assets, exposure, exploitation paths, and controls. Distinguishing these prevents misprioritization.

The terms "inherent," "current," and "residual" are sometimes defined slightly differently across organizations. In this lesson, they are used at three clear points in time: **before controls → with current controls → after planned controls with evidence**. When using an official risk register template, apply the **definitions approved by the organization**.

## 3. Defining context and scope before scoring

Do not assess a vague hazard like "student data leakage." Set a **scope** and **system boundary** so results are reusable and verifiable.

| Scope item | Questions to answer | Output |
| --- | --- | --- |
| **Business objective** | What does the system do; which processes are critical? | Example: students submit work, teachers grade and return results on time. |
| **Assets/data** | What information is valuable; what personal data or secrets are involved? | Asset inventory, data classification. |
| **Technical components** | Which services, APIs, databases, queues, object storage, and IdPs are involved? | Architecture and data-flow diagram. |
| **Access subjects** | What permissions do students, teachers, admins, service accounts, and vendors have? | Role/permission inventory. |
| **Environment/version** | Is the scope production, staging, a specific tenant, region, or release? | System boundary and build/config reference. |
| **Time horizon** | Is risk assessed for an exam day, a release, 12 months, or the full lifecycle? | Clear assessment horizon. |
| **Limitations/assumptions** | What components were not reviewed, what data is missing, what external dependencies exist? | Scope exclusions and assumptions. |
| **Authority** | Who are the asset owner, risk owner, assessor, and decision-maker? | Applicable RACI/approval matrix. |
| **Risk criteria** | Rating scales, unacceptable thresholds, mandatory obligations? | Risk methodology/criteria reference. |

For example, a report stating "the file download API is secure" is meaningless without specifying **which API**, **which permissions**, **which version**, and whether it covers **signed URLs**, **bulk export**, **object storage, and production configuration**.

### Mapping data flows and trust boundaries

For a Spring Boot submission management application, a minimal diagram might look like this:

```mermaid
flowchart LR
  A["Student / teacher"] -->|HTTPS + access token| B["API Gateway"]
  B --> C["submission-service (Spring Boot)"]
  C --> D[("Submission DB")]
  C --> E["Object storage (files)"]
  C --> F["Audit / monitoring"]
  G["IdP / token issuer"] --> B
  H["CI/CD + service accounts"] --> C
```

Boundaries to examine include: Internet → gateway, token issuer → API, API → database, API → storage, admin accounts → infrastructure, and providers → internal systems. A **boundary** is not a vulnerability by itself; it indicates where **trust assumptions** and controls must be clarified.

## 4. Risk identification: writing concrete scenarios

**Risk identification** looks for situations that can cause objectives to fail. It can start from **assets**, **data flows**, **threats**, **vulnerabilities**, **system changes**, or **known incidents**. Combine multiple sources so business logic flaws are not missed just because a scanner reports no errors.

### Scenario phrasing formula

> **In the context of [system/scope], [actor or event] can [action/incident] via [weakness/attack path], causing [asset] to suffer [security objective violation], resulting in [consequence] for [affected parties].**

Example:

> **RISK-SUB-01:** In production, an authenticated student sends another student's submission ID to `GET /api/submissions/{id}/file`. If the service checks authentication but fails to verify ownership or assigned teacher permissions, the system can return another person's file, exposing exam content and personal data.

This scenario is more specific than "IDOR" because it states the **entry point, condition, asset, violated objective, and consequence**. Tests and treatment decisions can be designed directly from the scenario.

### Identification sources to combine

| Method | What does it find? | Limitations |
| --- | --- | --- |
| **Asset & data-flow review** | Sensitive data flows, storage locations, permissions, trust boundaries. | Easy to miss paths not shown on diagrams. |
| **Threat modeling** | Abuse, spoofing, unauthorized modification, leakage, disruption scenarios. | Depends on model completeness and participants. |
| **Design/code review** | Authorization logic, secret handling, configuration, error handling, validation. | Does not by itself prove runtime behavior. |
| **SAST/DAST/SCA/config scanning** | Indicators of code, runtime, library, and configuration weaknesses. | Has false positives/false negatives and coverage limits. |
| **Vulnerability/advisory intelligence** | Known issues, observed exploitation where available. | May not affect the organization's exact component/execution path. |
| **Incident, near miss, audit finding** | Scenarios that already occurred or controls that previously failed. | Does not cover threats that have not yet appeared. |
| **Business abuse cases** | Grade tampering, bypassing payment steps, editing submissions after deadline. | Requires participants who understand business workflows. |
| **Third-party assessment** | Dependencies on providers, cloud, CI, IdP, subprocessors. | Partner evidence may lack scope or be outdated. |

**STRIDE** helps brainstorm across categories: **Spoofing**, **Tampering**, **Repudiation**, **Information disclosure**, **Denial of service**, and **Elevation of privilege**. It is a **scenario-discovery technique**, not a risk rating scale or a guarantee of complete coverage.

### Example scenario catalog for the same feature

| ID | Scenario | Affected attribute/objective |
| --- | --- | --- |
| `RISK-SUB-01` | Student B reads A's submission file using an ID without permission checks. | Confidentiality, privacy. |
| `RISK-SUB-02` | Signed URL has an overly long expiration and is forwarded to others. | Confidentiality, access revocation. |
| `RISK-SUB-03` | Backend or storage service account allows overwriting submitted files. | Integrity, auditability. |
| `RISK-SUB-04` | Object storage provider or access key suffers an outage at the submission deadline. | Availability, continuity. |
| `RISK-SUB-05` | Uploaded file contains malicious content and is processed without adequate controls. | Integrity, availability, potentially affecting processing systems. |
| `RISK-SUB-06` | Logs/support tickets accidentally contain temporary file URLs with access permissions. | Confidentiality and traceability. |

Scenarios may share a **common cause**, but should not be merged if their impact, owner, controls, or treatment options differ.

## 5. Analyzing existing controls before estimating risk

**Existing controls** are measures currently in use, not promises in the backlog. Evaluate them across three dimensions:

1. **Design adequacy:** Does the control address the actual root cause and objective? For example, checking `ROLE_STUDENT` is insufficient to prevent a student from viewing a peer's submission.
2. **Implementation:** Is the control enforced across all in-scope access paths and configured properly per environment?
3. **Operating effectiveness:** Over the observation period, does the control actually operate, get monitored, log events, and undergo regular verification?

| Claimed control | Verification questions | Appropriate evidence |
| --- | --- | --- |
| Gateway validates bearer tokens | Can any API bypass it? Are token signature, issuer, audience, expiry, and type verified? | Auth config, integration tests, route inventory. |
| Service checks ownership | Are object-level checks applied to download, export, preview, and admin delegation? | Code review, negative authorization tests, DB assertions. |
| Storage bucket is private | Do actual ACLs/policies and service roles allow public access or excessive permissions? | Policy snapshot, IaC review, config assessment. |
| Short-lived signed URL | Do URLs have proper TTL, scope, response headers, and permission generation? | Provider config, expiry/access tests, and access logs. |
| File access audit logs | Are actor, object, timestamp, and outcome captured without exposing sensitive data? | Test events, log coverage review, access controls. |
| Backup and recovery | Can restores succeed within target RTO/RPO? | Drill results, restore evidence, and data reconciliation. |

A **self-reported control** is not evidence of effectiveness. If the team says "the bucket is private" without checking production policies, record it as "unverified" or note the verification condition rather than assuming risk has been reduced.

### Distinguishing before, during, and after treatment

| State | What is factored into the estimate? | Example |
| --- | --- | --- |
| **Inherent** | Excludes current controls per internal convention. | Downloading submissions by ID over the Internet with no authorization. |
| **Current** | Includes only implemented controls with substantiated effectiveness. | Valid token, incomplete ownership check, private bucket. |
| **Target/expected residual** | Projected after executing the treatment plan, often relying on assumptions. | Add object-level authorization and permission-matrix tests. |
| **Verified residual** | Re-estimated after verifying the fix/control and reviewing evidence limits. | Negative tests pass on target build, export path reviewed, monitoring active. |

Avoid writing "residual risk = low" as soon as a bug-fix task is assigned. **The fix must be deployed and verified** before counting it as an existing condition.

## 6. Likelihood: assessing the probability of a scenario occurring

**Likelihood** in cybersecurity is an estimate of the probability that a scenario leads to consequences within the defined **timeframe** and **scope**. It is jointly influenced by **threat opportunity** and **the ability of the event to lead to impact**, not merely CVE prevalence.

Common questions:

- Can the endpoint be called from the Internet or only through a controlled administrative network?
- Does the scenario require a valid account, special privileges, physical access, or a rare chain of conditions?
- Is there exploit code, a common technique, probing activity, or a corresponding incident?
- Is the asset attractive to attackers? Is there incentive for exam cheating or data theft?
- Do preventive controls actually block the behavior? Do detective controls reduce the opportunity to continue?
- Are deployments frequent enough to reintroduce regressions?
- Is observational evidence sufficient to estimate, or are there monitoring blind spots?

### Illustrative 1–5 likelihood scale

This is an **internal qualitative scale for learning purposes**; organizations may use different scales. When applied, define the timeframe, scope, and evidence-based criteria.

| Score | Label | Example interpretation for one assessment cycle |
| ---: | --- | --- |
| 1 | Rare | Requires multiple hard-to-meet conditions; strong evidenced controls and low exposure. |
| 2 | Unlikely | Feasible path exists but faces multiple constraints and several effective control layers. |
| 3 | Possible | Exploitation conditions can arise in operations; controls have limits or incomplete coverage. |
| 4 | Likely | Attack path is relatively favorable, exposure surface is notable, and applicable weakness evidence exists. |
| 5 | Very likely/ongoing | Condition has been reproduced frequently under near-real conditions or relevant exploitation evidence exists. |

A score of **5 is not "100%,"** and **2 is not "20%."** These labels are ordinal ranking classes; they must not be converted directly into quantitative probabilities or annual frequencies without data and calibrated models.

For example, reproducing the `GET /api/submissions/{id}/file` flaw on staging proves **a feasible exploitation path on staging**. Assessing likelihood in production requires checking the deployed code, user permissions, exposure level, and related configuration. If differences remain, record **uncertainty** rather than assuming both environments are identical.

## 7. Impact: assessing consequences when the scenario occurs

**Impact** must tie to security objectives and concrete business consequences. Consider the following dimensions:

| Impact dimension | Guiding questions | Example |
| --- | --- | --- |
| **Confidentiality/privacy** | Whose data is exposed, what data, scale, and can privacy be restored? | Exams containing names, student IDs, and personal content accessed without authorization. |
| **Integrity** | Which data, results, or decisions could be altered? | Submissions replaced after the deadline, affecting grading. |
| **Availability** | How long is the service down, and at what critical time? | Object storage outage in the final minutes of exam submission. |
| **Operational** | Recovery capability, remediation effort, dependency chain impact? | Restoring files, reconciling backups, supporting learners. |
| **Financial** | Response costs, compensation, disruption, contractual impact? | Investigation costs and re-running the exam. |
| **Legal/compliance** | Are there notification duties, data processing restrictions, or clause violations? | Obligations must be assessed under applicable rules without pre-judging legal conclusions. |
| **Reputational/trust** | Loss of trust, complaints, or long-term harm to organization/users? | Suspicions of cheating or unfairness in exams. |

One scenario can affect multiple dimensions. Clearly specify how **impacts are aggregated**: take the maximum impact, use a weighted model, or apply multi-criteria evaluation. Do not arbitrarily sum ordinal scores and claim the result represents money or a percentage of risk.

### Illustrative 1–5 impact scale

| Score | Illustrative interpretation | Indicators to consider |
| ---: | --- | --- |
| 1 | Minor, localized, easily recovered in normal operations. | Minimal user impact, no sensitive data touched. |
| 2 | Limited, manageable with low effort. | Brief disruption to a minor feature or reversible discrepancy. |
| 3 | Significant, requiring coordinated handling beyond routine operations. | A group of users affected or investigation/recovery needed. |
| 4 | Major, affecting critical operations or important data. | Students across multiple classes, exam window, notable remediation cost. |
| 5 | Severe, hard to reverse, or causes core objective failure. | Widespread leak, loss of exam integrity, or critical data unrecoverable. |

Definitions of "a group," "widespread," and "brief" must be specified in the **organization's risk criteria**. Impact on a single individual can still be high when consequences are particularly severe; headcount is not the sole criterion.

## 8. From analysis to risk level: matrices, ordering, and limits

A semi-quantitative approach may use:

\[
\text{Illustrative Risk Score} = L \times I
\]

Where `L` and `I` are **ordinal scores** from 1–5 based on the internal definition tables above. Multiplication is used for **grouping, discussion, and prioritization**, not to prove an event has probability equal to score/25 or exact proportional loss.

### Illustrative 5×5 matrix

| L \ I | 1 | 2 | 3 | 4 | 5 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | 1 | 2 | 3 | 4 | 5 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **5** | 5 | 10 | 15 | 20 | 25 |

Example **hypothetical** grouping policy:

| Score | Illustrative band | Response direction |
| ---: | --- | --- |
| 1–4 | Low | Monitor, address in regular cycle if policy allows. |
| 5–9 | Medium | Assign owner, plan remediation, and set review milestone. |
| 10–16 | High | Prioritize remediation, evaluate deployment restrictions and policy escalation. |
| 17–25 | Very High | Escalate immediately; evaluate halting/isolating or blocking release if criteria require. |

**No universal threshold** applies to every enterprise. The illustrative table does not override mandatory obligations: if the organization prohibits unauthorized grade tampering, that scenario still requires treatment per policy even if the matrix score falls into "Medium."

### Comparing illustrative scenarios

| Scenario | Likelihood (L) | Impact (I) | Score | Why contextual assessment is needed? |
| --- | ---: | ---: | ---: | --- |
| `RISK-SUB-01`: downloading others' files due to missing object authorization | 4 | 4 | 16 | Must verify ID predictability, roles, content sensitivity, user scope, and all download paths. |
| `RISK-SUB-02`: signed URL lives too long | 3 | 4 | 12 | Impact depends on TTL, sharing mechanisms, logs, and file value. |
| `RISK-SUB-03`: overwriting submitted work | 2 | 5 | 10 | Probability may be low, but integrity consequences are very severe. |
| `RISK-SUB-04`: storage outage near exam deadline | 3 | 5 | 15 | Outage frequency and timing directly determine the extent of harm. |

All numbers in the table are **hypothetical for practice**, not conclusions about a real service. A score of `12` from `L=4, I=3` is not equivalent for decision-making to `L=3, I=4`: one must examine consequence type, recoverability, and specific risk thresholds.

## 9. Assessing uncertainty and evidence confidence

A credible risk assessment not only records conclusions, but states **how solidly the conclusion is supported by evidence**. Distinguish:

- **Uncertainty:** missing data, unknown exploitation conditions, hard-to-predict behavior, or unverified assumptions.
- **Variability:** system/risk genuinely varies by exam season, peak hours, user type, or deployment region.
- **Evidence confidence:** whether artifacts or observations match the scope, come from trustworthy sources, are current, and use reproducible methods.

### Confidence rating template

| Illustrative level | When to use | Recommended action |
| --- | --- | --- |
| **High confidence** | Direct tests/observations on the exact build or config, verified source, adequate coverage. | Usable as strong basis within scope; still document limits. |
| **Medium confidence** | Nearly equivalent review and testing, or partial evidence. | Verify non-equivalent parts; monitor triggers that could change the assessment. |
| **Low confidence** | Only assumptions, self-attestation, stale data, or missing observation of primary attack paths. | Collect more evidence; avoid decisions beyond what can be proven. |

For example, seeing no abnormal download logs **does not prove** unauthorized access never occurred if logs only record the gateway without tying principals to resource IDs. Instead of assuming likelihood=1, evaluate **log coverage** and investigate blind spots.

### Practicing assumption verification

For `RISK-SUB-01`, assumptions needing clarification include:

1. "IDs are hard to guess so files won't be stolen" — have ID leaks via URLs, logs, share links, referers, or listing APIs been checked?
2. "The endpoint uses Spring Security" — does the security filter check **authentication** or also **object-level authorization**?
3. "Storage is private" — have production policies and service accounts been reviewed, and are pre-signed URLs used?
4. "The fix is merged" — does the deployed build include the fix, and was the exact flow tested?
5. "No incidents reported" — does the system have enough telemetry to detect activity within the assessed scope?

If the answer is "unknown," document an **open question**, owner, evidence collection deadline, and impact on confidence. That is a valid risk assessment output, rather than faking precision.

## 10. Risk evaluation: comparing against acceptance criteria

**Risk analysis** estimates likelihood, impact, and conditions. **Risk evaluation** compares analysis results against **risk criteria** to set priorities and decide **whether treatment, escalation, or deeper assessment is needed**.

Criteria are not just score thresholds. Organizations may also establish:

- **Zero tolerance** for unauthorized reading/modifying of student data, even for a small number of records.
- No storing live tokens or API keys in source code, public reports, or logs.
- **RTO/RPO** targets and critical disruption windows for exam/submission systems.
- Legal/contractual obligations, personal data requirements, audit, or evidence retention within scope.
- **Risk appetite/tolerance** by product, feature, data type, or operational period.
- **Required assurance level** to assert that critical controls reduce risk.

### Evaluation questions

A risk with a low score but **unacceptable impact** may need urgent treatment. A risk estimated as high with high uncertainty may need both **immediate exposure reduction** and additional verification. The risk owner decides within authority, but assessors must honestly present **basis and limitations**.

Outputs of this step should be **priority level, decision criteria, owner, and next actions**, not just a colored cell on a heatmap.

## 11. Selecting and evaluating risk treatment options

After evaluation, the team can consider appropriate options:

| Treatment direction | Purpose | Example with submission download API | What needs verification |
| --- | --- | --- | --- |
| **Avoid** | Stop performing the activity that creates the risk. | Temporarily disable public file-sharing feature. | Dangerous access path is genuinely no longer active. |
| **Mitigate/modify** | Reduce likelihood and/or impact. | Ownership authorization checks, private bucket, short-lived URLs, audit logs. | Controls deployed on all access paths; negative tests pass. |
| **Share/transfer** | Allocate part of consequences or operations to another party. | Use storage service with appropriate SLA and incident support. | Contracts, shared responsibility, and client-side controls. |
| **Accept** | Authorized party accepts the risk under permitted conditions. | Residual risk is low per policy, decision and review date recorded. | Approval authority, scope, expiry, evidence, and monitoring. |

A decision can combine directions: mitigate with controls, then accept the **remaining portion**. Transferring part of financial consequences via contract or insurance does not eliminate the responsibility to protect users.

### Comparing treatment effectiveness

For `RISK-SUB-01`, options can be compared:

| Option | Strengths | Limitations | Illustrative conclusion |
| --- | --- | --- | --- |
| Unpredictable UUIDs only | Reduces sequential guessing. | Not an authorization mechanism; IDs can leak via other channels. | Does not satisfy authorization requirement. |
| Block IPs outside internal network | Reduces exposure in some contexts. | Internal users/valid accounts can still perform unauthorized reads. | Can be temporary compensating control; does not fix root cause. |
| Backend per-resource ownership/role check | Directly closes unauthorized read path. | Must be applied consistently across export, preview, signed URLs; role-tested. | Primary preventive option. |
| Audit logs and anomaly download alerts | Supports detection, investigation, and response. | Unauthorized read may occur before alert fires. | Complementary; does not replace authorization. |
| Disable download until fixed | Eliminates attack path through the feature. | Impacts business operations and learners. | Avoid option suitable if risk exceeds threshold. |

**Control selection** balances risk reduction, time, cost, complexity, operational impact, and new risks introduced by the control. For risks exceeding thresholds or violating mandatory requirements, cost cannot be used as an excuse to bypass approval/escalation mechanisms.

## 12. End-to-end example: submission file download API in Spring Boot

### 12.1. Scope and objectives

Suppose an online learning platform has a `submission-service` written in Java/Spring Boot, metadata in a database, and submission files in object storage. The API lets students download their own submissions; assigned teachers can view submissions for their classes.

**Security objective – OBJ-SUB-01:** A user may retrieve submission file content only when holding valid permission by ownership or assignment and business policy.

**Requirement – REQ-SUB-01:** Every operation granting read access to file content—including download APIs, previews, and signed URL issuance—must perform backend authorization based on the authenticated identity and the submission record.

**Acceptance criteria – AC-SUB-01:** Unauthorized users must be denied; they receive neither file content nor valid access URLs, and personal data is not leaked via errors/logs. Authorized requests must succeed per policy.

### 12.2. Examining the pre-fix risk scenario

Suppose the legacy code is:

```java
// Illustrative code showing the risk condition; missing object-level authorization.
public DownloadLink getLink(UUID submissionId) {
    Submission submission = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Not found"));
    return storage.createTemporaryLink(submission.getStorageKey());
}
```

The system may authenticate the caller, but this method never checks whether the caller is authorized to view `submissionId`. An attacker who is a valid student can try IDs leaked in URLs, logs, or listing features. The primary impact is **exposing exam content**; if URLs are generated with overly broad scope, access could widen further.

**Limits of the example:** this does not mean a real API has been exploited; a snippet alone does not prove vulnerability across all call paths if another layer already enforces permission checks. Risk assessment must verify the **caller, security filter, principal mapping, and actual URL issuance flow**.

### 12.3. Initial assessment

| Field | Illustrative assessment |
| --- | --- |
| Scenario | `RISK-SUB-01`: valid user supplies another person's submission ID and receives a downloadable URL. |
| Asset | Submission files, personal data, exam fairness. |
| Threat actor | Authenticated user without permission on the target submission. |
| Weakness | Missing object-level authorization before generating signed URL. |
| Existing controls | Authentication, TLS, private bucket; effective scope must be assessed. |
| Exposure | User-accessible API; IDs can leak through business workflows. |
| Pre-fix evidence | Test on staging build returns valid URL to unauthorized principal. |
| Likelihood | 4/5 (hypothetical; verify production, ID leakage paths, and coverage). |
| Impact | 4/5 (hypothetical; depends on file sensitivity and scale). |
| Current score | 16/25 on the **illustrative** matrix, "High" band. |
| Uncertainty | Bulk export, preview, signed URL TTL, and production storage policy not yet checked. |

The conclusion should read: **"There is evidence that authorization controls do not meet requirements within the tested staging build scope; production and other URL-issuance paths require verification."** Do not write "production breach occurred" without evidence.

### 12.4. Control design and verification

The service should obtain `principalId` from a trusted backend authentication mechanism, then **enforce record-level authorization** before issuing the link:

```java
// Java/Spring Boot pseudocode illustrating the authorization boundary.
public DownloadLink getDownloadLink(
        UUID submissionId, UUID authenticatedPrincipalId) {
    Submission s = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Submission not found"));

    boolean owner = s.getStudentId().equals(authenticatedPrincipalId);
    boolean assignedTeacher = teacherAssignmentService
        .canViewSubmission(authenticatedPrincipalId, s.getClassId());

    if (!owner && !assignedTeacher) {
        throw new AccessDeniedException("No permission to view submission");
    }

    return storage.createShortLivedReadOnlyLink(s.getStorageKey());
}
```

Interface and method names are illustrative only. Real implementations must distinguish **identity from roles**, ensure `authenticatedPrincipalId` is never taken from client-controlled parameters, check business state (e.g., locked submissions), avoid **TOCTOU** flaws if permissions can be revoked between check and grant, issue read-only URLs with approved TTLs, and inspect bucket/service-account policies. If tenant or teacher-assignment controls apply, validate relationships and permissions explicitly; never trust a `classId` sent by the request.

**Defense in depth:** server-side authorization is the primary control; adding URL scope checks, TTLs, private storage, redacted logging, and checks on indirect APIs reduces impact if one layer fails.

### 12.5. Test suite tied to the risk scenario

| Test ID | Condition | Expected outcome and evidence |
| --- | --- | --- |
| `TC-SUB-01` | Student A downloads A's submission. | Authorized, receives correct file, metadata stays within scope. |
| `TC-SUB-02` | Student B requests A's submission ID. | Denied; no file or valid signed URL returned. |
| `TC-SUB-03` | Unauthenticated user requests A's submission. | Rejected by authentication; no data returned. |
| `TC-SUB-04` | Teacher of class A views class B's submission. | Denied, unless explicitly delegated in policy. |
| `TC-SUB-05` | Assigned teacher views submission in their class. | Allowed within scope; audit ties principal and object. |
| `TC-SUB-06` | Teacher's assignment is revoked, requests new URL. | Backend denies per active policy; also evaluate permission caching. |
| `TC-SUB-07` | Preview/export/batch APIs access the same resource. | Object-level authorization is not bypassed. |
| `TC-SUB-08` | Signed URL is expired/wrong scope or improperly forwarded. | Expiry and scope hold per policy; evaluate usability of already-issued URLs. |
| `TC-SUB-09` | File access via storage public URL, bucket policy, or service role. | No out-of-policy access path; configuration verified in target environment. |
| `TC-SUB-10` | Denied access errors or anomalous requests. | Logs suffice for investigation without recording tokens, privileged URLs, or submission content improperly. |

A `TC-SUB-02` case returning `403` is insufficient if the system still **generates the signed URL before throwing**, or logs the privileged URL. Check returned data, side effects, storage access, and alternative access paths per the threat model.

### 12.6. Re-estimating after obtaining evidence

Suppose the fix is deployed, mandatory tests pass on the exact build, export/preview paths are reviewed, and storage configuration is verified in the target environment. The team can **re-estimate** likelihood from 4 down to 2 while keeping impact at 4, dropping expected score from 16 to 8:

| State | L | I | Score | Conditions and limits |
| --- | ---: | ---: | ---: | --- |
| Before fix, with confirmed flaw in scope | 4 | 4 | 16 | Needs staging-to-production parity check. |
| Expected after control, before retest | 2 | 4 | 8 | **Forecast only**; insufficient to conclude pass. |
| After control and successful retest in scope | 2 | 4 | 8 | Still an **estimate**; retain evidence, scope, timestamp, and uncovered scenarios. |

Impact remains unchanged because if a similar flaw recurs, exposing exams remains severe. Do not interpret score 16 → 8 as **"exactly reducing probability or loss by 50%."** If policy prohibits exam leaks even at residual 8, the risk owner can still require additional controls, feature restrictions, or deeper monitoring.

## 13. Recording results into a traceable risk register

A **risk register** stores scenario records, assessments, owners, decisions, and treatment status. Records may live in a GRC platform, issue tracker, or dedicated repository. Contents must let someone else **audit the decision**, not just view a colored table.

### Minimum fields

| Information group | Should include |
| --- | --- |
| **Identification** | Risk ID, title, created/updated dates, system, and scope. |
| **Description** | Asset, security objective, scenario, threat, vulnerability, consequence. |
| **Estimation** | Methodology version, likelihood, impact, level, uncertainty, control status. |
| **Evidence** | Test/report ID, commit/build, environment, timestamp, scope, and limitations. |
| **Ownership** | Risk owner, control owner, assessor, required approval authority. |
| **Treatment** | Option, tasks, assignee, due date, target controls. |
| **Residual** | Expected/actual remaining level and basis after verification. |
| **Decision** | Approval, conditions, exceptions, expiry, unmet items. |
| **Monitoring** | KPI/KRI, reassessment triggers, review cycle, finding status. |

### Illustrative YAML template

This is **learning sample data**, not a lesson YAML schema or mandatory standard structure:

```yaml
riskId: RISK-SUB-01
title: "Read another student's submission file via ID"
assessment:
  methodology: "INTERNAL_5X5_EXAMPLE_V1"
  assessedAt: "<ISO-8601-timestamp>"
  horizon: "12 months"
  assessorRole: "application-security-assessor"
  scope:
    service: submission-service
    environment: production
    release: "<build-id>"
    interfaces:
      - "GET /api/submissions/{id}/file"
      - "GET /api/submissions/{id}/preview"
      - "POST /api/submissions/export"
    limitations:
      - "Usability of already-issued URLs after permission revocation requires separate assessment."

objectiveId: OBJ-SUB-01
requirementIds:
  - REQ-SUB-01
asset:
  name: "student-submission-files"
  classification: "restricted-example"
scenario: >-
  An authenticated user can read another user's file if the API
  grants download access by ID without object-level authorization.
threatSource: "authenticated-user-without-object-permission"
weakness: "missing-object-authorization"
existingControlIds:
  - CTRL-AUTHN-01
  - CTRL-STORAGE-PRIVATE-01

currentRisk:
  likelihood: 4
  impact: 4
  score: 16
  confidence: medium
  rationale: "Negative test reproduced flaw on staging; production requires comparison."
  evidenceReferences:
    - "EVD-SUB-NEGATIVE-TEST-BUILD-X"
    - "EVD-SUB-AUTHZ-REVIEW-X"

treatment:
  option: mitigate
  plannedControlIds:
    - CTRL-SUB-OBJECT-AUTHZ-01
    - CTRL-SUB-SIGNED-URL-SCOPE-01
  controlOwnerRole: "submission-backend-owner"
  dueAt: "<ISO-8601-date>"
  retestCriteria:
    - "No unauthorized party receives files or valid signed URLs."
    - "Preview and export paths do not bypass authorization."
    - "Production bucket policy and signed URL TTL are verified."

expectedResidualRisk:
  likelihood: 2
  impact: 4
  score: 8
  status: "PENDING_EVIDENCE"

governance:
  riskOwnerRole: "learning-platform-risk-owner"
  decisionStatus: "REVIEW_REQUIRED"
  approvalReference: null
  reviewDueAt: "<ISO-8601-date>"
  reassessmentTriggers:
    - "Changes to authorization or file download/export routes"
    - "Changes to roles, tenant mapping, or object storage policy"
    - "Data leak incident or related new finding"
```

A `status: PENDING_EVIDENCE` field makes clear that **expected residual is not yet confirmed**. Do not populate `ACCEPTED` without an authorized approval record; do not put API keys, active signed URLs, or real student data into public records.

### Traceability from risk to assurance

| Link | Example | Value |
| --- | --- | --- |
| Risk scenario | `RISK-SUB-01` | Explains why protection is needed. |
| Security objective | `OBJ-SUB-01` | Desired security outcome. |
| Requirement | `REQ-SUB-01` | Verifiable condition. |
| Control | `CTRL-SUB-OBJECT-AUTHZ-01` | Measure preventing unauthorized access. |
| Assessment | `TC-SUB-02`, `TC-SUB-07`, config review | Method for checking the control. |
| Evidence | `EVD-SUB-NEGATIVE-TEST-BUILD-X` | Basis from verification. |
| Finding | `FIND-SUB-01` if failing | Tracks deviation and remediation. |
| Decision | `DEC-SUB-RELEASE-X` | Who approved, under what conditions, what risk remains. |

When a requirement is added or a control changes, traceability shows **which evidence is stale** and **which decisions need review**.

## 14. Quantifying risk when suitable data exists

A 1–5 matrix works for prioritizing discussions when data is scarce, but does not express expected monetary loss or incident counts. When data exists, a calibrated **quantitative** method with explicit assumptions can be used.

### Simple expected loss model

For a binary event in one assessment period, if **probability of occurrence** `p` and **average conditional loss** `L` are estimated in consistent units:

\[
\operatorname{Expected\ Loss} = p \times L
\]

**Purely hypothetical example**: if an event's annual probability is `0.02` and average conditional loss is `100,000,000` VND, annual **expected loss** is `2,000,000` VND. This number is an **expected value**, not maximum damage or guaranteed annual payout.

In practice, a scenario can recur multiple times with varying loss distributions. Modeling may then require **event frequency and loss-severity distributions** (e.g., scenario simulation/Monte Carlo) to show outcome ranges and uncertainty. Avoid simple formulas when reliable estimates of `p` and `L` do not exist.

**Never** take likelihood=4 on a 1–5 matrix and interpret it as 0.8 probability, or take impact=5 as 5 million VND. That distorts scale properties.

### When is quantification useful?

- Comparing multiple control options with different costs and expected loss reductions.
- Estimating disruption, recovery, and provider or critical dependency losses.
- Analyzing edge scenarios and sensitivity of conclusions to assumptions.
- Presenting estimation ranges and data sources to budget decision-makers.

Even quantitative models require **evaluating data quality, sampling bias, event dependencies, and non-financial consequences**. Objectives that cannot be traded off purely for money must still appear in risk criteria.

## 15. Integrating risk assessment with testing, auditing, and findings handling

Risk assessment creates **priorities that need proof**. Security assurance uses multiple methods to collect control evidence:

| Risk/question | Appropriate check | Evidence and limits |
| --- | --- | --- |
| Object-level submission read access | Negative API/integration tests, authorization code review, export/preview tests | Build-tied report; conclusions bounded to tested roles and routes. |
| Public storage or excessive permissions | IaC/config review, permission audit, policy access tests | Environment policy snapshot, test results; must update on config drift. |
| Vulnerable dependency library | SCA + contextual impact/reachability analysis, patch/retest | Dependency inventory, version, call path; CVE list alone cannot conclude risk. |
| Inability to restore exams | Backup/restore exercise and RTO/RPO comparison | Drill results under near-realistic size/conditions; scenario limits. |
| Provider operational risk | Due diligence, contracts/shared responsibility, independent reports, integration checks | Provider evidence has defined scope and period; customer config checked separately. |
| Audit logs fail to detect activity | Log coverage review, alert tests, incident tabletop | Test events generating logs and escalation; undetected events may still occur. |

### Findings feeding back into risk assessment

When testing finds `TC-SUB-02` returns a valid signed URL to an unauthorized user:

1. **Log finding:** condition, violated criteria, evidence, build, environment, and safe reproduction steps.
2. **Update likelihood/control effectiveness:** what previously assumed effective control is now refuted?
3. **Check blast radius:** do preview, batch export, admin APIs, or bucket policies share the same flaw pattern?
4. **Select treatment:** fix control, temporarily disable URL issuance, reduce exposure, increase monitoring.
5. **Retest and regression:** verify unauthorized reads fail while authorized users still succeed.
6. **Reassess residual risk:** based on new evidence and remaining limits.
7. **Approve closure:** per authority and process; "code merged" does not auto-close a finding.

A finding accepted via **risk exception** remains an open residual risk; never mark it `FIXED`. If a mandatory obligation forbids exceptions, pursue appropriate remediation or escalation.

## 16. Decision governance and accountability

An **assessor** provides analysis and evidence, but does not automatically hold authority to approve **risk acceptance**. Example roles:

| Role | Responsibility in risk assessment |
| --- | --- |
| **Business/asset owner** | Defines asset value, impact level, context, and protection needs. |
| **Risk owner** | Accountable for managing risk, selecting/proposing treatment, and approving acceptance within authority limits. |
| **Security assessor/GRC** | Defines/applies methodology, assesses scenarios, states evidence and uncertainty. |
| **Architecture/control owner** | Explains design, existing controls, remediation feasibility, and provides evidence. |
| **Engineering/operations** | Implements fixes, tests, logging, monitoring, and recovery per assigned tasks. |
| **Product/release owner** | Ensures release decisions align with approved gates and business operations. |
| **Legal/privacy/third-party owner** | Consulted on personal data, contracts, vendors, and applicable obligations. |
| **Leadership/risk committee** | Handles escalations and decisions exceeding lower-level authority. |

### Auditable decision template

A risk decision must answer: **Who proposed? Who assessed? Who has decision authority? Why? Within what scope/conditions? What must be done, and when to review again?**

Example:

> **DEC-SUB-01 (illustrative):** Do not release the submission download feature in release X while `RISK-SUB-01` still has evidence of unauthorized access. Engineering will implement object-level authorization across all download and URL-issuance paths; the security assessor will retest on the target deployment build. The risk owner receives the residual risk and limitations report; the release owner decides after checking release criteria and required approvals. Reassess when new export paths arise or storage policies change.

Recording this supports audits and explains decisions months later, even if personnel change.

### Risk exceptions

Where risk acceptance is permitted, the minimum record includes **risk ID, unmet requirement/control, rationale, residual risk, evidence, scope, compensating controls, approver, expiry date, owner, and revocation/reassessment triggers**. An exception **must never silently turn** `NOT_VERIFIED` into `PASS`.

## 17. Continuous risk assessment across SDLC and operations

Risk assessment is an **iterative activity**, not a one-time pre-release gate. **Continuous risk assessment/monitoring** requires detecting when conditions affecting likelihood, impact, controls, or evidence change.

| Stage | What should risk assessment do? | Evidence/output |
| --- | --- | --- |
| **Discovery and design** | Identify assets, stakeholders, data flows, key risks; set criteria and security objectives. | Asset inventory, threat model, initial risk register. |
| **Feature development** | Assess new APIs/roles/data, design controls and abuse cases. | Architecture review, requirement–risk mapping, acceptance criteria. |
| **Pull request/CI** | Identify which scenarios changes affect; run tests and appropriate reviews. | Build/test reports, code review, SAST/SCA, and issue triage. |
| **Pre-release** | Assess current/residual risk, release gate, findings, and authorized exceptions. | Decision record, remediation/retest, config assessment. |
| **Production** | Monitor drift, incidents, permissions, control failures, recovery effectiveness. | Audit logs, KRIs, vulnerability advisories, change records. |
| **Post-incident/major change** | Re-verify assumptions, scope, risk levels, and treatment. | Reassessment report, improvement actions, new decisions. |
| **Periodic** | Review evidence freshness, cumulative risk, third-party dependencies, and risk appetite. | Periodic risk review, updated risk register, and assurance plan. |

### Key triggers

- Adding download, upload, export, sharing endpoints, privileged roles, or batch processing.
- Changing authentication, IAM, token claims, role/class/tenant mapping, or signed URLs.
- Modifying storage bucket policies, cloud regions, providers, keys, or network paths.
- Newly applicable CVEs, credible threat intelligence, incidents, or exploitation evidence.
- Retest failures, test coverage changes, log data loss, or disabled controls.
- Changing builds, dependencies, regulatory/contractual terms, or asset values.
- Changes in data/user scale, exam timing, or acceptable disruption limits.

When a trigger occurs, determine **which risk scenarios and controls are affected** and which evidence expires, then scope the reassessment. Not every change requires a full audit rerun; nor can old conclusions stand once foundational assumptions change.

### Reference KPIs/KRIs

- **Percentage of critical risk scenarios with an owner, treatment, and in-scope evidence.**
- **Percentage of overdue high-risk findings**, separating "fixed" from "retested/closed."
- **Count of expired risk exceptions** or exceptions lacking authorized approval.
- **Percentage of key controls with effectiveness evidence on the current version.**
- **Percentage of security-control-impacting changes receiving impact assessment before release.**
- **Count of incidents/bypasses or control drift** in critical functions.

These metrics highlight backlogs, but "100% tickets closed" does not prove zero risk if identification scope is incomplete or evidence is unreliable.

## 18. Common assessment mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| "A high-scoring CVE definitely poses the highest business risk." | Ignores reachability, exposure, assets, and controls. | Write scenarios and examine application-context evidence. |
| "Unpredictable UUIDs eliminate the need for object-level authorization." | UUIDs are not authorization; IDs can leak. | Enforce server-side authorization on all read/write paths. |
| "Score L=4 means 80% probability." | Confuses ordinal scales with quantitative probability. | Use scale definitions, state basis and uncertainty. |
| "No incidents in logs means likelihood=1." | Logs may lack coverage or cover the wrong timeframe. | Assess observability and assumptions. |
| "Security control is documented, so current risk is low." | Deployment and operation are unverified. | Verify via code/config/test/operational evidence. |
| "Code fix finished means residual risk already dropped." | Not yet deployed/retested or checked for bypass paths. | Separate expected residual from verified residual. |
| "Staging passed, so production is identical." | Config, data, roles, and builds may differ. | Reconcile environments and assess impact. |
| "Low risk score lets us skip any requirement." | Mandatory obligations and unacceptable thresholds go beyond scores. | Apply risk criteria and policy before accepting. |
| "Signing risk acceptance means the finding is fixed." | Acceptance is a governance decision, not root-cause removal. | Track accepted/exception status separately and monitor expiry. |
| "Many green tests mean risk is fully covered." | Passing tests can still miss an export path or critical role. | Traceability matrix: scenario → requirement → control → test/evidence. |
| "One score represents the entire system's risk." | Systems have multiple assets/scenarios with distinct decisions. | Manage scenario catalog and prioritize by impact. |

## 19. Case exercises and guided answers

### Case 1: Vulnerability detected with unknown exploitability

SCA reports a high-severity CVE in a parser library. The parser is used only in an internal batch job, though input can come from student-uploaded files.

**Question:** Can risk be rated Low simply because the batch job is not Internet-facing?

**Guided answer:** Not yet. Trace the data path from upload to parser, trigger conditions, process privileges, impact, and filtering/sandboxing controls. Gather evidence on version, reachability, config, targeted tests, and patching/restriction plans if risk exceeds thresholds.

### Case 2: Three weeks with no unauthorized download alerts

The team wants to lower `RISK-SUB-01` likelihood from 4 to 1 because no alerts fired.

**Question:** What must be evaluated first?

**Guided answer:** Check log coverage, detection rules, principal–object correlation quality, whether users can exploit it without triggering alerts, and whether the observation window is representative. Without proving observability, **absence of alerts** is weak evidence.

### Case 3: Fix merged but not yet deployed

The IDOR issue passed pull request review and integration tests on build Y, while production still runs vulnerable build X.

**Question:** Has current risk in production decreased?

**Guided answer:** It cannot be considered reduced since the fix is not running in production. Record treatment in progress, expected residual after Y, current risk of X, feature restriction or release decisions, and verification plans for Y.

### Case 4: Two scenarios with the same score of 12

One scenario (`L=4, I=3`) causes brief, recoverable disruption; another (`L=3, I=4`) risks irreversible personal data exposure.

**Question:** Should both be handled identically because their scores match?

**Guided answer:** No. Examine impact nature, affected parties, data protection obligations, unacceptable thresholds, recoverability, and estimate confidence.

### Case 5: Provider lacks recovery evidence

The object storage provider has an uptime SLA, but the team has never tested restoring submission metadata/files—especially if failure hits at exam close.

**Question:** How should the risk assessment record this?

**Guided answer:** Write an availability/integrity impact scenario, define business RTO/RPO, record uncertainty on end-to-end recovery capability, require a backup/restore exercise, and distinguish provider vs. customer controls.

### Case 6: Risk owner accepts a finding with an expiration date

A risk was accepted for 30 days with compensating network restrictions; the expiry passed and a new endpoint was added.

**Question:** Can the old approval remain in use?

**Guided answer:** No. Reassess scope, controls, exposure, and residual risk. Expired exceptions or changed conditions must go through escalation/approval, never auto-renew.

## 20. Risk Assessment practice checklist

When finalizing a risk assessment fit for **security assurance**, verify:

1. **Clear objectives:** Are assets, security objectives, and business value explicitly stated?
2. **Clear scope:** Are services, endpoints, roles, environments, versions, timeframe, and limits defined?
3. **Concrete scenarios:** Are actors/situations, weaknesses/attack paths, consequences, and affected parties stated?
4. **Actual controls:** Are existing controls evaluated on design, implementation, and effectiveness with evidence?
5. **Substantiated likelihood:** Are threat sources, exposure, exploitation conditions, control state, and time horizon considered?
6. **Multi-dimensional impact:** Confidentiality, integrity, availability, privacy, business, financial, legal, and recovery?
7. **Consistent method:** Are scales and criteria defined; are ordinal scores not confused with probability or money?
8. **Transparent uncertainty:** Are missing data, assumptions, and evidence limits recorded with an owner?
9. **Meaningful evaluation:** Compared against risk appetite/tolerance, obligations, and blocking thresholds—not just a heatmap?
10. **Actionable treatment:** Are options, target controls, assignees, milestones, and retest criteria specified?
11. **Evidenced residual:** Are **expected** and **verified** residual risks separated after remediation?
12. **Proper decision authority:** Is there a risk owner/approver, decision record, and time-bound exception where applicable?
13. **Full traceability:** Risk → requirement → control → assessment → evidence → finding/decision?
14. **Practical monitoring:** Are triggers, review schedules, KRIs, and post-release/post-incident updates defined?

**Key takeaway:** A good risk assessment is a **verifiable argument** about what can cause security objectives to fail, how concerning it is in a specific context, and which treatment option is chosen. Its value lies in **precise scenarios, sourced data, acknowledged uncertainty, properly authorized decisions, and reassessment loops**, not in a single number or colored chart.

### Guiding references

- **ISO 31000:** general risk management principles and guidelines, including context, identification, analysis, evaluation, treatment, and monitoring.
- **ISO/IEC 27005:** information security risk management guidelines tied to an information security management system.
- **NIST SP 800-30:** guide for conducting information security risk assessments, covering threat sources, vulnerabilities, likelihood, impact, and uncertainty.
- **NIST SP 800-37:** lifecycle risk management linking authorization and continuous monitoring.
- **NIST SP 800-53 and SP 800-53A:** catalog of security/privacy controls and control assessment procedures.
- **NIST Cybersecurity Framework (CSF):** links risk governance outcomes with protect, detect, respond, and recover activities.
- **OWASP ASVS and Web Security Testing Guide:** provide application verification and testing requirements, useful for turning risk scenarios into tests/evidence.
- **FAIR (Factor Analysis of Information Risk):** quantitative risk analysis approach based on frequency and loss factors; requires adhering to the method's exact definitions and data.

When citing these references in formal records, specify the **version, scope, clauses, and internal methodology applied**. Scores, thresholds, and examples in this lesson are solely for practicing risk assessment thinking, not conclusions about any concrete production system.
