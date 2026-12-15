# Assurance and Security

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **security** (a system's information security posture) from **security assurance** (the basis for trusting that security objectives are being met).
- Explain why deployed security controls still require verification with reviewable evidence.
- Write an assurance argument following the chain **claim → argument → evidence**.
- Connect risks, security requirements, controls, test results, audits, and remediation actions into a traceable process.
- Recognize the limits of point-in-time test results, certifications, or audits, and know how to maintain assurance as a system changes.

## 1. What Question Does Security Answer?

In software development and operations, **security** is the capability to protect assets against threats within a defined scope and risk level. Assets can include user data, source code, access secrets, compute resources, transactions, or service continuity. Security does not mean a system is completely free of vulnerabilities; the practical goal is controlling risks appropriately for business needs.

Common properties:

| Property | Practical Question | Example in a Learning Platform |
| --- | --- | --- |
| **Confidentiality** | Who is allowed to view information? | Other learners cannot read private grade transcripts. |
| **Integrity** | Who is allowed to modify data, and how are unauthorized changes detected? | Grades are updated only by authorized business workflows. |
| **Availability** | Can the service continue serving under faults or attacks? | Learning APIs maintain service per published targets. |
| **Authentication** | Who is the interacting subject? | The system verifies credentials before issuing a session. |
| **Authorization** | What is that subject allowed to do with a specific resource? | Instructors view progress only for classes assigned to them. |
| **Accountability** | Is there sufficient trail to investigate critical actions? | Permission changes are logged with timestamp, subject, and outcome. |

Authentication and authorization are distinct mechanisms: a valid login **does not** automatically grant access to every record. Likewise, logging aids incident detection or investigation, yet by itself does not block an unauthorized request. Each security control must be tied to a specific objective and risk.

Suppose a service configures Spring Security and encrypts connections with TLS. Those are valuable security measures, but they are not enough to conclude that a learner cannot read another's progress. You must also inspect object-level authorization logic, implementation, release configuration, and runtime behavior.

## 2. What Does Assurance Add to Security?

**Assurance** is the justified level of confidence that a statement about a system is true within a defined **scope, set of conditions, and point in time**. Applied to security, assurance focuses on answering:

> Based on what evidence, and within what limitations, can we trust that the system meets its security objectives?

The distinction lies in the **target of evaluation**:

| Aspect | Security | Security Assurance |
| --- | --- | --- |
| Focus | Protective properties and mechanisms of the system. | Basis proving those properties and mechanisms meet requirements. |
| Question | "Does the API block unauthorized access?" | "How did we verify access blocking, and on which version?" |
| Typical activities | Designing authorization, encryption, key management, access limits. | Design reviews, negative testing, configuration assessment, log checks, audits. |
| Outputs | Security controls and defensive system behavior. | Claims, acceptance criteria, test results, finding reports, and risk decisions. |
| Typical failure | An exploitable vulnerability exists. | Believing the system is secure due to under-scoped checks or stale evidence. |

The two concepts are closely linked yet **not interchangeable**. A properly implemented control may still be inadequately assessed; conversely, you can hold numerous test reports while still failing to address a vital security requirement. Good assurance must examine both whether **requirements fit the risks** and whether **the solution actually meets the requirements**.

High assurance does not automatically mean high security either: if the assessment target overlooks a major threat, we can become confident in an overly narrow conclusion. Therefore, always state *what is being assured*, *within what scope*, and *whether evidence remains valid*.

## 3. From Assertion to Evidence: Claim – Argument – Evidence

A structured way to build assurance is the **Claim – Argument – Evidence (CAE)** model:

1. **Claim:** A verifiable protection requirement, avoiding absolutes like "the system is completely secure."
2. **Argument:** Why the chosen mechanisms and evaluation methods are sufficiently relevant to support the claim; states assumptions, scope, and cases requiring verification.
3. **Evidence:** Verifiable artifacts: test results, signed/approved reviews, deployment configurations, audit logs, scan reports, remediation reports, and retests.

```mermaid
flowchart TD
    C["Claim: Only the data owner or assigned instructor can view progress"]
    A1["Argument: All access paths check permissions per record"]
    A2["Argument: Allow and deny cases are verified"]
    E1["Evidence: Design and authorization logic review"]
    E2["Evidence: Owner / stranger / instructor / unauthenticated tests"]
    E3["Evidence: Check results on deployed build"]
    C --> A1
    C --> A2
    A1 --> E1
    A2 --> E2
    A2 --> E3
```

Illustrative example:

- **Claim:** "Logged-in users cannot view another learner's progress unless they hold assigned permission."
- **Argument:** Access decisions execute server-side based on authenticated identity and owner/assignment relationships stored in a trusted data source; all entry points pass through this check.
- **Evidence:** Review of service call sites, tests returning `403 Forbidden` for non-owners, tests permitting owners and valid instructors, and test execution records tied to the release version.
- **Limitations:** Stated tests do not prove every auxiliary endpoint or future deployment is secure; coverage scope and assumptions must be documented.

More files or more log lines do not automatically produce strong assurance. A test suite repeatedly exercising the same "successful login" flow can still miss record-level authorization bugs. **The quality of the link between claim and evidence** matters more than evidence volume.

## 4. Connecting Security Assurance to Risk and Requirements

Security assurance needs a clear starting point: **assets, threats, and impact levels**. Without identifying what needs protection, a team struggles to choose the right controls and evidence.

Typical reasoning flow:

```text
Assets and system context
    ↓
Threats, vulnerabilities, impact, and risk
    ↓
Security objectives and requirements with verifiable criteria
    ↓
Security controls in design, source code, configuration, and operations
    ↓
Verification + validation + audit → evidence and findings
    ↓
Remediation → retesting → residual risk acceptance (if any)
    ↓
Change monitoring, reassessment, and evidence updates
```

**Verification** asks "Does the solution meet the written requirements?"; **validation** asks "Do the requirements and solution address the actual security problem?". Both are essential. For instance, flawless tests for a rule stating "logged-in users can view all progress" cannot rescue an authorization rule that violates security needs.

Consider **Broken Object Level Authorization (BOLA/IDOR)**: Learner A alters an identifier in the URL to read Learner B's profile.

| Component | Traceable Content |
| --- | --- |
| Asset | Personal learning progress and data. |
| Risk scenario | A valid user alters `learnerId` in the API to retrieve another user's data. |
| Requirement `SEC-AUTHZ-01` | The API returns data only when the caller is the owner or an assigned instructor. |
| Acceptance criteria | Owners and valid instructors are permitted; other users receive `403`; unauthenticated calls receive `401` per API policy. |
| Control | Server-side per-resource authorization checks; never trust client-supplied `learnerId` or self-declared roles. |
| Evidence | Integration test results, processing-path review, deployed security configuration records. |
| Findings and handling | If an endpoint bypasses checks: record severity, accountable owner, fix, and regression tests. |
| Residual risk | Example: expired instructor permissions not revoked promptly; requires revocation mechanisms and periodic checks. |

In this example, the links must **align**. A dependency scan report does not verify `SEC-AUTHZ-01` because the issue is business logic. Conversely, authorization tests do not prove the service has patched libraries with known vulnerabilities.

## 5. At Which Stages Does Assurance Take Place?

Do not wait until a final pentest or audit to check security. Evidence is produced and updated throughout development, deployment, and operations.

| Stage | Assurance Activities | Evidence That Can Be Retained | Limitations to Remember |
| --- | --- | --- | --- |
| Requirements definition | Risk analysis, data classification, security requirements review. | Risk register, security requirements, scope decisions. | Omitting assets or use cases leads to missing verification. |
| Design | Threat modeling, trust boundary review, data flows, and permission model. | Diagrams, attack scenarios, review minutes, design decisions. | Sound design does not guarantee sound code. |
| Development | Peer review, SAST, SCA, secret scanning, unit/security tests. | CI results, findings, fixes, tests tied to commits. | Automated tools have false positives and false negatives. |
| Integration | Integration tests, authorization testing, DAST, fuzzing where appropriate. | Security functional test reports and failure cases. | Tests prove only the conditions actually tested. |
| Pre-release | Configuration review, scoped penetration testing, exception review. | Release checklist, pentest report, remediation evidence. | Test environments may differ from production. |
| Operations | Change checks, alert monitoring, permission audits, recovery drills, incident reviews. | Protected logs, monitoring reports, drill results, audit minutes. | Operational behavior and threats evolve over time. |

Complementary perspectives:

- **Testing** generates evidence from behavior across chosen test cases. A passing test case cannot prove no bugs exist outside test scope.
- **Review** examines assumptions, data flows, architecture, and logic; especially useful for bugs hard to catch with scanners.
- **Audit** compares operations or configurations against defined criteria, assessing records, accountability, and compliance within audit scope.
- **Penetration testing** searches for exploitable vulnerabilities within a set timeframe and scope; not equivalent to proving "zero vulnerabilities."
- **Formal methods**, when cost and risk warrant, can provide mathematical proof for certain properties of a model/implementation under explicit assumptions; they do not automatically cover the entire live system.

Methods complement one another because they observe different classes of defects. The assurance team must know *which method verifies which claim*.

## 6. Java/Spring Boot Example: From Control to Assurance

Suppose a learning platform has `GET /api/learners/{learnerId}/progress`. Users must be authenticated; data may be viewed only by the account owner or an assigned instructor. Simply adding a rule that "all requests must be logged in" is insufficient, since A could still try B's ID.

A service-layer permission check can be structured as follows:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class ProgressService {
    private final ProgressRepository repository;

    ProgressService(ProgressRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@progressAccess.canRead(authentication, #learnerId)")
    public ProgressDto findProgress(long learnerId) {
        return repository.findProgress(learnerId);
    }
}
```

Here, the `progressAccess` bean must verify the caller is authenticated and check owner/assignment relationships against trusted server-side data. Every API/controller leading to progress reads must use the same access control mechanism. The snippet above illustrates only **control placement**; by itself it does not prove permissions are evaluated correctly.

Example integration test (assuming test data sets `learnerId = 42` as belonging to user `bob`, and `alice` is not an assigned instructor):

```java
@Test
@WithMockUser(username = "alice")
void otherLearnerCannotReadProgress() throws Exception {
    mockMvc.perform(get("/api/learners/42/progress"))
           .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "bob")
void ownerCanReadProgress() throws Exception {
    mockMvc.perform(get("/api/learners/42/progress"))
           .andExpect(status().isOk());
}
```

To use tests as assurance evidence, the suite must also verify unauthenticated users, assigned/unassigned instructors, permission changes between calls, secondary access paths, and intentional ID tampering. Tests must also run against the real security configuration, without mocks bypassing the authorization layer under evaluation.

**Crucial point:** These two tests prove behavior only within the fixture and build on which they ran. A convincing assessment requires additional details on covered flows, implementation review results, source version, deployment configuration, and the status of unresolved findings.

## 7. What Makes Assurance Evidence High Quality?

Evidence is useful when others can use it to re-evaluate the claim. When storing results, answer:

1. **Relevance:** Which exact requirement/claim does the evidence verify? For example, SCA does not replace BOLA tests.
2. **Adequate coverage:** Are denied cases, secondary paths, boundary cases, and error conditions included?
3. **Trustworthiness:** Can the data source be authenticated, did tests run under conditions that genuinely trigger the control, and is the reviewer qualified?
4. **Traceability:** Are requirement ID, build/commit version, environment, configuration, owner, and execution date recorded?
5. **Repeatability:** Is there a way to reproduce the tests or re-verify results?
6. **Freshness:** Since the evidence was created, have code, configuration, permissions, dependencies, or threats changed?
7. **Risk-appropriate independence:** For sensitive features, is a reviewer outside the dev team or an external assessment needed?

Illustrative record linking requirements to results:

```yaml
requirement_id: SEC-AUTHZ-01
claim: "Only authorized users can view learner progress"
scope: "GET /api/learners/{learnerId}/progress"
build: "release-2026.11.28+<commit-sha>"
environment: "staging, security profile equivalent to production"
evidence:
  - type: integration_test
    case: "Non-owner user is denied"
    result: PASS
    artifact: "ci/security-tests/<run-id>"
  - type: code_review
    artifact: "review/<review-id>"
open_findings: []
review_due: "When modifying authorization flow or changing role model"
```

Identifiers in the example are merely **placeholders**; in operations, they must point to real results accessible under internal access controls. Artifact integrity should be protected, and sensitive data appearing in logs, reports, or attachments should be limited.

**Evidence freshness** matters because systems do not stand still. After editing authorization code, upgrading Spring Security, migrating an API gateway, changing SSO mechanisms, or modifying instructor permissions, identify impacted claims and rerun the corresponding verification checks.

## 8. Confidence, Scope, and Residual Risk

Security assurance is not a binary label of "secured / not secured." Confidence depends on risk severity, assessment depth, coverage, independence, quality, and evidence freshness.

For instance, a requirement protecting only public display data may warrant a different verification rigor than changing payout accounts or granting admin privileges. Depth must be chosen proportionally to failure impact—**not** by forcing every feature through the exact same number of tests.

A complete evaluation usually yields three distinct outcomes:

- **Passes within scope:** Available evidence supports the claim per defined criteria, on the evaluated version and environment.
- **Insufficient evidence:** Appropriate tests are missing, did not run, or lack traceability; one must not infer that the control is definitely broken or definitely sound.
- **Non-compliance / finding:** Testing, review, or audit indicates a deviation; it must be recorded, addressed, and its fix verified.

Even when passing, **residual risk** remains due to control limits, assumptions, or assessment scope. The risk owner must decide how to handle it per organizational policy: further mitigate, avoid, transfer, or accept with explicit timeframe and conditions. "Accepting risk" does not turn a weakness into security; it documents a governance decision, accountability, and a review milestone.

Supporting standards and reference frameworks:

| Reference Framework | Used in Assurance For | Must Not Be Extrapolated As |
| --- | --- | --- |
| **ISO/IEC 27001** | Guiding information security management systems, risk assessment, and organization-level controls. | Proving every line of an API's code is bug-free. |
| **NIST SP 800-53** | Referencing security/privacy control catalogs and control organization. | Evidence that a control operated effectively if not yet assessed. |
| **OWASP ASVS** | Building web application security verification requirements and criteria. | Replacing all production configuration and operational checks. |
| **Common Criteria (ISO/IEC 15408)** | Evaluating products within a defined scope, configuration, security functions, and assurance levels. | Unconditional guarantee for every version or system integrating that product. |

A framework name or certification alone is insufficient to conclude the target system is secure. You must examine **assessment scope, version, criteria, exceptions, and timing**.

## 9. Maintaining Assurance Continuously in Development and Operations

An effective security assurance program ties evidence to real change workflows:

1. **Establish a baseline:** Identify critical assets, priority risks, security requirements, and owners.
2. **Build traceability:** Link requirement → control → test/review/audit → result → finding → remediation action.
3. **Automate repeatable checks:** Put security tests, SAST/SCA, secret checks, and configuration checks into CI/CD under agreed thresholds and rules.
4. **Supplement with human judgment:** Review threat models, business logic, special permissions, and exceptions that automation struggles to understand.
5. **Manage findings:** Prioritize by exploitability and impact, assign owners and due dates, and retest after fixes.
6. **Monitor changes and operations:** Update evidence after significant changes, monitor configuration drift, track attack signals, and run periodic recovery drills.
7. **Revisit conclusions:** When tests fail, new vulnerabilities emerge, or assumptions no longer hold, reopen related claims and decide based on the updated status.

Operational governance metrics include: percentage of critical requirements with valid evidence, number of high risks not yet treated/validly accepted, finding age by severity, overdue exceptions, and percentage of releases completing mandatory verification checks. Metrics help spot gaps; "test pass rate" or "zero vulnerabilities" alone should not be treated as the measure of security.

### Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "TLS is enabled, so the system is secure." | TLS protects certain transport properties; it does not solve authorization or business logic bugs. |
| "Green pipeline means zero vulnerabilities." | You can conclude only that executed check steps met configured thresholds. |
| "Pentest found nothing, so there are no bugs." | Pentests are bounded by scope, time, techniques, and system state during testing. |
| "Passing audit means risk is zero." | Audits inspect criteria and evidence within a defined scope; residual risk remains. |
| "Having lots of reports means having assurance." | Reports must match claims, be trustworthy, stay fresh, and include finding remediation evidence. |
| "Assurance is only done pre-release." | Changes and operations can invalidate prior conclusions. |

## 10. Self-Check on Applicability

**Scenario:** A dev team lets learners download certificates via `GET /api/certificates/{id}/download`. CI reports 100% unit tests passing, and SCA shows no high-severity alerts. A tester notices User A can download User B's certificate by changing `id`.

Answer the following:

1. Which security property was violated, and what is the business risk?
2. Why are the two pieces of evidence "unit tests pass" and "clean SCA" insufficient for the claim of protecting certificates?
3. Write a verifiable claim, specify an appropriate control, and provide at least three positive/negative test cases.
4. After fixing, what information must be saved so the result becomes traceable assurance evidence?

**Reference guidance:** This is primarily an object-level authorization flaw causing data exposure; per-certificate permissions must be verified server-side. The test suite should include owner download succeeding, another user denied, unauthenticated user denied, and special roles (if any) permitted only within assigned scope. The evidence record must link to the requirement, commit/build, configuration/environment, test inputs and results, fix, reviewer, execution date, and coverage limitations.

## Conclusion

**Security** sets and enforces protective objectives; **security assurance** builds justified confidence that those objectives have been met within a defined scope. The core of assurance is the chain **risk → requirement → control → claim → argument → evidence → remediation and reassessment**. No single scan, test, audit report, or certificate can substitute for this chain. For systems under continuous development, assurance must continuously adapt alongside source code, architecture, configurations, and the threat landscape.
