# Security Evidence

## Learning Objectives

After this lesson, you will be able to:

- Explain what security evidence is, and why a statement like "the system is secure" is insufficient to conclude that the system meets its security objectives.
- Distinguish objectives, requirements, security controls, assessment activities, and the resulting evidence.
- Evaluate the relevance, reliability, scope, timing, and limitations of a piece of evidence.
- Create an evidence record traceable from risks to test results, audits, and remediation.
- Organize continuous evidence collection, review, and updates across development, deployment, and operations.

## 1. What Is Security Evidence?

**Security evidence** is verifiable information, tied to a specific system, scope, and point in time, used to evaluate a security claim. Evidence can be test results, running configurations, audit records, source code tied to a release version, access review outcomes, or approval documents with accountable owners.

In **security assurance**, the question does not stop at "do we have security measures?"—it continues to "on what basis can we trust that those measures are designed properly, implemented correctly, and actually working?". This process connects **risk analysis → security objectives → requirements → security controls → assessment activities → evidence → findings → remediation and re-verification**.

Three components to distinguish:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Claim** | What must the system satisfy? | "Users can view only documents they have permission to access." |
| **Argument** | Why does the evidence support the claim? | "The API checks permissions per document; both authorized and unauthorized access cases have been tested." |
| **Evidence** | Which artifact or result can be verified? | Authorization-check code at a specific commit, integration test report, deployment configuration, redacted access records. |

**Having evidence does not mean absolute security.** A vulnerability scan finding no issues only tells you that the tool, configuration, and scan scope at that time did not detect corresponding issues. A passing test suite also does not automatically prove that the exact same code version and configuration are running in production.

## 2. From Risk to Traceable Evidence

Consider a document management service storing personal data. The primary risk is User A modifying an ID in the URL to read User B's document (broken object-level authorization).

```mermaid
flowchart TD
    R["Risk: unauthorized document read"] --> O["Objective: protect confidentiality"]
    O --> Q["Requirement: check permissions per document"]
    Q --> C["Control: object-level authorization"]
    C --> T["Assessment: code review, 401/403/200 tests"]
    T --> E["Evidence: commit, test results, config"]
    E --> D{"Sufficient basis to accept?"}
    D -->|Yes| A["Record conclusion and scope"]
    D -->|No| F["Finding, remediation, retest"]
    F --> T
```

A minimal traceability record may contain:

| ID | Component | Illustrative Content |
| --- | --- | --- |
| RISK-01 | Risk | Document exposure via API ID manipulation. |
| OBJ-01 | Objective | Only the owner or authorized users can read a document. |
| REQ-01 | Assessable requirement | Every document read request is checked for permissions against the identity and target document. |
| CTRL-01 | Security control | Object-level authorization check in the request-handling layer, applied consistently across all access paths. |
| TEST-01 | Assessment activity | Tests for unauthenticated access, reading another user's document, and valid access. |
| EV-01 | Evidence | Test results tied to a specific commit and pipeline; review of authorization logic. |
| FIND-01 | Finding (if any) | One endpoint omitted the permission check; must be fixed and regression-tested. |

The key point is that **each piece of evidence must answer a specific assessment question**. A "Build succeeded" screenshot is insufficient to conclude REQ-01 passes; you need to know which tests the pipeline ran, on which version and environment, with what results, and how to reconcile against the original artifacts.

## 3. Commonly Used Forms of Evidence

| Evidence Category | Examples | Can Support Concluding That | Limitations to Explicitly State |
| --- | --- | --- | --- |
| **Design and governance** | Threat models, security requirements, data flow diagrams, policies | Risks and control approaches have been identified and reviewed | Approved documents do not prove the system enforces them correctly |
| **Implementation** | Source code, IaC configs, authorization rules, reviewed pull requests | Controls were built into a specific version | Repository code may differ from what is actually running |
| **Technical testing and assessment** | Unit/integration tests, SAST, DAST, penetration testing, config testing | Behavior or weaknesses across a repeatable set of test cases | Depends on scope, test quality, tools, and timing |
| **Operational state** | Live configurations, deployed version, encryption status, current permission lists | Controls are enabled on a specific environment or asset | A snapshot does not prove continuous state in the past |
| **Live operations** | Audit logs, alert detection and handling logs, incident tickets | The system recorded and handled observed events | Missing logs, clock drift, event filtering, or short retention can lose context |
| **Independent assessment and remediation** | Audit minutes, access review results, findings, fix pull requests, retests | Oversight, verification, and issue handling occurred | "Ticket closed" does not replace verification results for the fix |

**Direct** evidence observes the behavior or state under assessment, such as an unauthorized access test receiving HTTP 403. **Indirect** evidence supports confidence but needs supplementation, such as a policy mandating access control. A persuasive conclusion typically combines multiple complementary sources: design, code, test results, and operational state.

## 4. When Is Evidence Considered Good Enough?

Evidence quality depends on the risk and the claim to be proven. Assessors should evaluate:

1. **Relevance:** Does the evidence directly answer the security requirement? A dependency scan report cannot substitute for object-level authorization testing.
2. **Proper scope:** Does it state the system, version, endpoints, assets, environment, tenants, user roles, and time period covered?
3. **Completeness including failure cases:** Tests both allowed and denied paths, boundary cases, and equivalent access routes; identifies untested areas.
4. **Verifiable provenance:** Who or which system produced the result, how, from what inputs, and tied to which commit/build/deployment?
5. **Integrity:** Artifacts are stored in a tamper-controlled location with access history or checksums if needed. A checksum alone does not prove trustworthy provenance without a trusted storage system.
6. **Freshness (validity):** Does the timestamp of evidence creation match the current version and environment? Changes to code, permissions, configuration, or infrastructure can invalidate old evidence.
7. **Re-verifiability:** Assessment methodology, safe test datasets, execution conditions, and pass/fail criteria are clear enough to repeat.
8. **Accountable review:** The creator, control owner, reviewer, and process for resolving disagreements or conflicting evidence are identified.

Example: an integration test running on staging proves the behavior of that build on staging with test data. To conclude the control is effective in production, additional grounds are needed regarding the **exact released version**, live configuration, authorization policies, and/or production operational monitoring. You do not need to attempt unauthorized access to real data to generate evidence; controlled test accounts, documents, and environments can be used.

## 5. Practical Example: Proving an API Checks Access Permissions

Suppose a Java/Spring Boot system exposes `GET /api/documents/{id}`. **Claim to evaluate:** an account without permission for a document will not be able to read that document's contents.

One way to implement the control is per-document authorization checks alongside user authentication:

```java
@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentService documentService;

    DocumentController(DocumentService documentService) {
        this.documentService = documentService;
    }

    @GetMapping("/{id}")
    @PreAuthorize("@documentPermissions.canRead(authentication, #id)")
    DocumentDto read(@PathVariable UUID id) {
        return documentService.read(id);
    }
}
```

In this example, `documentPermissions.canRead(...)` is application-implemented logic checking identity, ownership, shared permissions, and related policies. Checking only "logged in" or "has role USER" is **insufficient** for this requirement. `@PreAuthorize` must also be enabled and actively enforced in the method security configuration.

With a fixture containing documents owned by Alice and Bob, an authorization test can be written as:

```java
@Test
@WithMockUser(username = "alice")
void cannotReadAnotherUsersDocument() throws Exception {
    mockMvc.perform(get("/api/documents/{id}", bobDocumentId))
           .andExpect(status().isForbidden());
}
```

For stronger evidence, the test suite needs at least the following scenarios:

| Scenario | Expected Result Under Example Policy |
| --- | --- |
| Unauthenticated, calling an API requiring authentication | HTTP 401 |
| Alice reads Bob's document without granted permission | HTTP 403 |
| Alice reads her own document | HTTP 200, correct content |
| User granted valid read share | HTTP 200 within granted scope |
| User whose access was revoked tries reading again | HTTP 403 |
| Access via alternative endpoint or method | Same permission policy still applies |

Source code and tests are only **design and verification mechanisms**. To form an evidence record, you must save actual execution results, corresponding inputs/versions, and reviewer sign-off. If policy intentionally returns 404 instead of 403 to avoid disclosing document existence, adjust the expected criteria and assessment argument accordingly; the core point is not returning unauthorized content.

Example of an **evidence record** (all values in `<...>` are placeholders, not real results):

```yaml
evidence_id: EV-ACCESS-001
claim_id: CL-ACCESS-001
risk_id: RISK-01
requirement_id: REQ-01
control_id: CTRL-01
system: document-service
environment: staging
source:
  kind: integration-test
  commit: "<GIT_COMMIT_SHA>"
  ci_run: "<CI_RUN_ID>"
  artifact_uri: "<RESTRICTED_ARTIFACT_URI>"
  sha256: "<ARTIFACT_SHA256>"
observed_at: "<ISO_8601_UTC>"
scope: "GET /api/documents/{id}; anonymous, owner, non-owner"
result: "<PASSED_OR_FAILED>"
owner: "<CONTROL_OWNER>"
reviewer: "<EVIDENCE_REVIEWER>"
limitations: "Does not by itself prove production configuration and version"
```

An **evidence package** for requirement REQ-01 can include CI test results, code and test commits, review status, build/deployment ID, policy confirmation in the target environment, and the assessment record. This package answers: **what was assessed, by what method, on what target, with what outcome, and with what remaining limitations**.

## 6. Evaluating Evidence and Handling Findings

"Having an evidence file" should not be equated with "the control passes." A clear assessment process can classify each requirement:

| Conclusion | Meaning | Action |
| --- | --- | --- |
| **Pass, justified** | Evidence is relevant, covers requirement scope, and has been reviewed | Record conclusion, version, assessment date, and date/conditions for reassessment |
| **Insufficient evidence** | Cannot conclude due to missing artifacts, missing scope, or stale data | Collect more evidence or perform supplementary assessment |
| **Fail** | Evidence shows the control or requirement is violated | Create finding, assess impact severity, assign and remediate |
| **Approved exception** | A gap/residual risk exists, but authorized leadership approved accepting it within specific scope and duration | Record decision, rationale, compensating controls, approver, and expiration date; still document the gap |

**An exception does not turn a failed control into a passing control.** It is a risk governance decision that must be tracked separately.

Example finding-handling lifecycle:

1. **Finding:** `FIND-01` shows `GET /api/documents/export/{id}` bypasses permission checks. Attach a sanitized request, affected build, and reproduction steps.
2. **Analysis:** identify potentially affected documents, users, environments, and timeframe; assess risk level and remediation priority.
3. **Fix:** add permission checks to the export flow; review similar endpoints and update tests to reproduce the old bug.
4. **Re-verify:** run the test that failed before the fix and passes after the fix, plus regression cases; record the commit, CI run, and deployment containing the fix.
5. **Close finding:** the reviewer checks retest evidence and deployment confirmation before changing status; if residual risk remains, record an exception and risk acceptor.

A ticket labeled "Done" reflects only task progress. **Remediation evidence** must show that the erroneous behavior or configuration changed in accordance with acceptance criteria, and that the change reached the right environment.

## 7. Managing the Evidence Lifecycle in a Security Assurance Program

Evidence is most valuable when integrated into daily workflows rather than gathered right before an audit.

```text
Define claim and acceptance criteria
    -> Build control and verification method
    -> Collect artifacts by version/environment/time
    -> Verify provenance, integrity, and scope
    -> Review, conclude, and record gaps
    -> Remediate / time-bound risk acceptance
    -> Monitor changes and reassess
```

| Stage | Evidence That Should Exist | Typical Accountable Party | When to Update |
| --- | --- | --- | --- |
| Analysis and design | Threat model, risk matrix, requirements, evaluation criteria | Architects, product owners, security | When assets, data flows, or trust assumptions change |
| Pull request / CI | Reviews, policy checks, SAST/SCA, security test results, build ID | Dev teams, AppSec, CI | Every change affecting controls or every relevant build |
| Pre-release | Finding inventory, exception approvals, build-to-test reconciliation | Release approvers, security | Every release or high-risk change |
| Deployment and operations | Live configuration, deployment ID, audit logs, alerts, access reviews | SRE/Ops, IAM, SOC, control owners | On assessment schedule and upon changes/incidents |
| Audit and improvement | Reviewed evidence set, findings, remediation plans, retests | Assessors, audit, control owners | Per audit cycle, post-finding, and when risks shift |

An **evidence register** or traceable management system should retain minimal fields: evidence ID; claim/risk/control IDs; system/asset; version and environment; timestamp; method; artifact source; result; owner; reviewer; coverage level; limitations; reassessment trigger or date; links to findings and retests.

Practical practices:

- **Automate collection** from CI/CD, configuration assessment tools, identity management, and monitoring systems; avoid relying on manual screenshots.
- **Tie evidence to changes:** store commit, build ID, deployment ID, and configuration revisions to identify which evidence becomes stale after a release.
- **Establish reassessment triggers:** editing authorization logic, changing IAM permissions, network configs, vendors, or detecting incidents may require immediate reassessment even outside audit cycles.
- **Keep controlled traceability:** enforce creator/reader permissions, log edit history, and follow retention schedules aligned with policy and applicable requirements.
- **Protect evidence contents:** logs, requests, tokens, customer data, and configurations can contain secrets; use test data, anonymize, or redact sensitive details before sharing. Never push raw secrets into tickets, reports, or CI artifacts.

Validity and retention periods **have no single universal number for every evidence type**; they depend on applicable regulations, control volatility, risk level, and assessment goals. Evidence must be marked invalid when underlying changes render the original argument untrue.

## 8. Common Interpretation Errors

| Unfounded Conclusion | Problem | How to Improve |
| --- | --- | --- |
| "We have a policy, so the system is compliant." | A policy describes intent, not enforcement | Attach implementation and operating effectiveness evidence |
| "CI is green, so the release is safe." | Unclear which jobs, test scope, or deployed build | Trace test suite, commit, build, and production deployment |
| "No alerts means no attacks." | Monitoring may lack log sources or detection rules | Assess telemetry coverage, test detection scenarios, and verify pipeline |
| "One config snapshot suffices for the whole year." | Configurations can change | Collect timestamped snapshots, monitor drift and changes |
| "The ticket was fixed, so the bug is gone." | No retest or fix not yet deployed | Tie verification results to the fixed build and environment |
| "Passing an audit covers every risk." | Audits have specific scope, timing, and criteria | Read report limitations; reconcile against target system and risks |

Standards and frameworks such as **NIST SP 800-53A** (control assessment methodology), **OWASP ASVS** (application security verification requirements), or **ISO/IEC 27001** (information security management system) can help an organization define criteria and assessment structure. However, citing a standard or holding a certificate does not replace concrete evidence for the specific system, version, and objectives under review.

## 9. Self-Check Exercise

**Scenario:** A file-download API from object storage is described by the dev team as "secure because the bucket has encryption enabled and URLs expire after 10 minutes." Identify the claims needing verification, evidence to request, and what cannot yet be concluded from the initial description.

Suggested answer:

| Claim Needing Assessment | Appropriate Evidence | What Needs Clarification |
| --- | --- | --- |
| Objects are encrypted at rest | Live encryption configuration on bucket/objects, key management permissions, timestamped config check results | Encryption mechanism and scope; who has permission to decrypt and read data |
| Only authorized users receive download URLs | Code and integration tests checking per-object ownership/sharing, including cross-user access cases | Does the URL-generating API check permissions on every call? |
| URLs expire per policy | Tests of URL before/after expiration; TTL limit configuration on the URL-issuing service | Could URLs be logged, leaked, or reused before expiration? |
| Objects cannot be downloaded via other public paths | Bucket public access settings, policies, direct-access test results | Are there CDNs, endpoints, or secondary buckets bypassing controls? |
| Controls are effective in production | Build/deployment records, current cloud configuration, drift checks, and related permission reviews | Does staging match production? |

**Conclusion from scenario:** "Encryption enabled" and "10-minute URL expiration" are two properties to verify, yet they are insufficient to conclude that download access is controlled. A strong security assurance program states clear claims, gathers properly scoped evidence, states limitations, and updates conclusions when the system changes.

## Key Takeaways

- Evidence must be **tied to a verifiable security claim**, along with scope, version, timestamp, and provenance.
- Trustworthy conclusions rest on a **traceability chain from risks to controls and assessment results**, not on tool names or a standalone "Pass" label.
- **Proper design, proper implementation, and effective operation** are distinct claims; each requires appropriate evidence.
- A finding is truly remediated only when **re-verification evidence** exists; risk-acceptance exceptions must be tracked separately.
- Collecting and reviewing evidence is a **continuous activity** across development, deployment, operations, and audits.
