# Justified Trust

A development team says: **"Our system is secure."** That statement sounds reassuring, yet it does not help security, engineering, or business stakeholders make decisions. *Secure against which threats? Within which scope and version? Based on what checks? Are there unverified areas?*

In **security assurance**, justified trust is a level of confidence formed from **clear security claims, examinable arguments, and appropriate evidence**, while acknowledging evidence limitations and residual risks. This is the foundation for assessing whether a system meets its stated security objectives, spanning from risk analysis, requirements, and security controls to testing, audits, finding remediation, and operational monitoring.

## 1. From a Feeling of Security to a Verifiable Conclusion

Consider a multi-tenant document management platform. A developer says: "We use JWT and HTTPS, so customer data is protected." JWT helps convey identity or authorization attributes in certain authentication architectures; HTTPS protects data in transit. Yet those two mechanisms **do not prove** that a user in organization B cannot read organization A's documents. Bugs in data queries, API permission checks, file-export flows, or caches can still expose information.

We can replace the broad assertion with a narrow, verifiable claim:

> For the evaluated version of the `document-api` service, regular users of organization B cannot read or download documents belonging to organization A via the published APIs; all access paths listed in scope enforce server-side authorization checks.

This claim is better because it states the **asset to protect** (documents), **actor and threat** (cross-organization access), **scope** (service, APIs, version), and **desired behavior** (denying unauthorized access). Still, it remains only a *claim* (something to be proven), not yet a proven conclusion.

A useful security assurance conclusion typically answers five questions:

1. **What do we want to protect, and against which threat?** Example: document confidentiality against cross-organization authorization flaws.
2. **Which requirement expresses the objective?** Example: every document read must be constrained by the organization identifier taken from the authenticated identity.
3. **Which measure enforces the requirement?** Example: authorization checks in the business layer and filtering data queries by `tenant_id`.
4. **Which evidence shows the measure works?** Example: source code review, privilege-escalation tests, actual configuration, post-deployment verification results.
5. **What is unknown or subject to change?** Example: temporary file-download paths have not yet been checked; a new release may invalidate old evidence.

Therefore, **assurance does not mean declaring a system has zero vulnerabilities**. It is the process of establishing reasonable confidence for defined objectives, based on available evidence and within publicly stated assumptions.

## 2. Three Components of Justified Trust: Claim, Argument, Evidence

One way to structure a security conclusion is the **Claim – Argument – Evidence (CAE)** model, commonly used when building an *assurance case*:

| Component | Primary Question | Example for Document Authorization |
| --- | --- | --- |
| **Claim** | What needs to be believed as true? | Users in organization B cannot read documents belonging to organization A. |
| **Argument** | Why does the evidence support the claim? Which assumptions and links must hold true? | All read paths pass through server-side authorization checks; checks rely on a trusted identity; returned data is scoped by organization. |
| **Evidence** | Which concrete artifacts or check results exist? | Endpoint inventory, code review, cross-organization access tests, CI run results on the released commit, and deployment configuration. |

```mermaid
flowchart TD
    C[Claim: no cross-organization reads]
    A1[Argument: authenticate identity and organization]
    A2[Argument: all read paths check permissions]
    A3[Argument: queries and file downloads are scoped]
    E1[Evidence: authentication configuration, review]
    E2[Evidence: API and source code tests]
    E3[Evidence: query, export, and cache tests]
    G[Limitations: scope, version, assumptions]
    C --> A1
    C --> A2
    C --> A3
    A1 --> E1
    A2 --> E2
    A3 --> E3
    G -.-> C
```

The crux lies in the **argument**. A screenshot showing "CI passed" is evidence that the pipeline completed according to its configuration; by itself it does not prove every access path is protected. To use CI results to support an authorization claim, you must specify which tests the pipeline ran, on which version, with what data and conditions, and explain why those tests represent the threat under consideration.

### 2.1. Writing Falsifiable Claims

A claim should be specific enough for an assessor to design a check capable of detecting cases where the claim is false. A useful template is:

> **Within [scope/version/environment], [subject] cannot or must be able to [behavior] on [asset], under [conditions and assumptions].**

Examples:

- **Vague:** "Passwords are secure."
- **More specific:** "In the release under evaluation, internal account passwords are stored using a password-hashing function with configured parameters and are not written to application logs."
- **Vague:** "The system has security monitoring."
- **More specific:** "In the production environment, failed login events exceeding defined thresholds generate alerts to the on-call operations channel; alert delivery and receipt are periodically tested."

Avoid absolute phrases like *"unhackable"*, *"100% secure"*, or *"compliant with all standards"* when scope and evidence do not warrant such conclusions.

### 2.2. Arguments Must State Assumptions

A claim may rely on assumptions such as: token signing keys are securely managed, the authentication service is not compromised, the assessor enumerated all access paths, and the test environment reflects production policies. If an assumption fails, the weight of the evidence drops.

A good argument must state **applicability scope, exceptions, dependencies, and conditions that invalidate evidence**. Documenting unknowns makes decisions more trustworthy because readers understand precisely what has been verified.

## 3. What Does Good Security Evidence Look Like?

Not every type of evidence answers the same question. Security assurance requires combining evidence of **design**, **implementation**, **actual behavior**, and **operations**.

| Evidence | Can Support Concluding That | Insufficient on Its Own to Conclude That |
| --- | --- | --- |
| Threat model, risk analysis | Assets, trust points, and attack scenarios considered have been identified | No undiscovered risks remain |
| Security requirements and architecture diagrams | Objectives, trust boundaries, and intended measures exist | Measures are implemented correctly |
| Source code, configuration, and access reviews | Controls are implemented along the inspected paths | No alternative paths or runtime bugs exist |
| Unit/integration/security tests | Control behavior is correct under the tested conditions and data | All attack scenarios are covered |
| SAST, SCA, DAST, pentesting | Certain classes of weaknesses are detected given each tool's capability, configuration, timing, and scope | Finding nothing means no vulnerabilities exist |
| Audit logs, alerts, response drills | Events were recorded and handled in the tested scenarios | All future incidents will definitely be detected |
| Independent audit reports, inspection records | A qualified party assessed the stated criteria and scope | The entire system is secure or all subsequent versions will pass |

### 3.1. Criteria for Evaluating Evidence Quality

- **Relevance:** Evidence directly answers the claim and threat under consideration, not just an arbitrary security result.
- **Adequate scope:** Critical access paths, user types, error flows, environments, and measures have been examined to a degree commensurate with risk. Any gaps must be explicitly noted.
- **Traceable and reproducible:** Includes requirement ID, version or commit, test configuration, timestamp, outcome, executing person or system, and artifact path; others can re-verify when needed.
- **Reliable:** Appropriate testing method, meaningful test data, clear pass/fail criteria; high-risk decisions may require an independent reviewer.
- **Still valid (fresh):** Evidence ties to the current component and configuration. Changes in code, dependencies, infrastructure, policies, or the threat model may trigger reassessment.

Report volume cannot substitute for evidence quality. Running the exact same test ten times without cross-organization access cases still leaves the exact same blind spot open.

### 3.2. Both "Passing" and "Failing" Evidence Have Value

A failed test, an unresolved vulnerability finding, or an approved exception is also essential information in an assurance case. Retaining only favorable results biases decisions. Assessors should retain finding history, impact severity, owners, remediation deadlines, fix verification, and risks accepted by authorized parties.

## 4. Traceability Chain From Risk to Decision

Security assurance links what the system needs to protect with the reasons we can trust it is being protected:

```mermaid
flowchart LR
    R[Risk / threat scenario] --> Q[Security requirement]
    Q --> K[Security control]
    K --> V[Verification, testing, audit]
    V --> E[Evidence and findings]
    E --> D[Assessment, risk decision]
    D --> M[Remediation, monitoring]
    M --> V
    M --> R
```

The links serve distinct roles:

1. **Risk:** Identifies what could happen, its impact on security objectives, and remediation priority. For example, a user alters `documentId` to fetch another organization's document (*broken object level authorization*).
2. **Requirement:** Turns the risk into a condition that must be met. For example, all document accesses must verify permissions per object and organization.
3. **Control:** Selects and implements mechanisms to satisfy the requirement, such as authorization policies in the service layer and organization-scoped queries.
4. **Verification:** Evaluates design and observes behavior via code reviews, testing both valid and unauthorized cases, configuration checks, and targeted manual testing.
5. **Evidence:** Preserves traceable results, including failures and method limitations.
6. **Evaluation and decision:** Compares results against acceptance criteria, classifies residual risk, and decides whether to remediate, block release, or accept under proper authority.
7. **Remediation and re-verification:** Fixes root causes, runs regression checks, verifies findings are resolved, and updates the claim if scope changes.

Example minimal traceability matrix:

| ID | Threat | Requirement / Control | Required Evidence | Decision When Not Met |
| --- | --- | --- | --- | --- |
| `R-01` | Cross-organization document read | `SR-01`: object-level authorization, tenant-scoped queries | Review of read paths, unauthorized API tests, file-download flow checks | Halt release of affected flow or isolate feature; fix and re-verify |
| `R-02` | Data exposure in transit | `SR-02`: TLS and appropriate communication configuration | Inspection of TLS termination configuration and related connection paths | Fix configuration, retest connections |
| `R-03` | Undetected incidents | `SR-03`: logging critical events and operational alerting | Log/alert configuration, test events observed end-to-end | Restore monitoring, assess exposure during the outage window |

A **control existing** is insufficient to infer an **effective control**. Evidence must show that the control covers the right risk, is enforced where needed, and has been verified against concrete criteria.

## 5. End-to-End Example: Proving Prevention of Cross-Organization Access

Suppose a Java service exposes `GET /api/documents/{id}` and a file retrieval API. Sample data includes `doc-101` owned by `tenant-a`, and `doc-202` owned by `tenant-b`. Here, names, results, and code snippets are solely to illustrate reasoning; they are **not test results from a real system**.

### 5.1. Stating the Claim and Pass Criteria

**Claim `CLM-01`:** For the evaluated release, a user with a valid `tenant-b` identity cannot read metadata or contents of `tenant-a`'s `doc-101` via endpoints in the scope list.

**Pass criteria:** All in-scope read paths return a policy-compliant denial (for instance `403`, or `404` to avoid disclosing existence), leak no document metadata/contents, and legitimate reads by `tenant-a` still succeed. File-download paths, temporary signed URLs, listing, search, and caches must be checked separately if they exist.

**Assumptions to confirm:** `tenant_id` from the authenticated identity cannot be arbitrarily altered by the client; all access points are fully described; administrative or cross-organization permissions, if any, are specified separately.

### 5.2. Proving Through Both Design and Behavior

A design can take the tenant identifier from the authenticated context and scope the query by both `id` and `tenant_id`:

```java
// Illustrative code: tenantId must come from the verified authentication context.
public DocumentView readDocument(String documentId, AuthenticatedUser user) {
    return repository.findByIdAndTenantId(documentId, user.tenantId())
            .map(this::toDocumentView)
            .orElseThrow(DocumentNotFoundException::new);
}
```

This snippet suggests one layer of defense but **does not prove the entire claim**: file content downloads, other endpoints, special user policies, and potential bypasses of the service layer still need inspection. Passing a client-supplied `tenantId` in a query parameter or header without verification weakens the argument.

Example of partial API testing using Spring MockMvc with Spring Security test support, assuming the application uses a `tenant_id` claim in a JWT and a policy returning `404` on cross-organization access:

```java
@Test
void userCannotReadDocumentFromAnotherTenant() throws Exception {
    mockMvc.perform(get("/api/documents/{id}", "doc-101")
            .with(jwt().jwt(token -> token.claim("tenant_id", "tenant-b"))))
        .andExpect(status().isNotFound());
}

@Test
void userCanReadDocumentFromOwnTenant() throws Exception {
    mockMvc.perform(get("/api/documents/{id}", "doc-101")
            .with(jwt().jwt(token -> token.claim("tenant_id", "tenant-a"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("doc-101"));
}
```

These tests are meaningful only when test fixtures actually store `doc-101` for `tenant-a`, authorization layers in the application are enabled, and no mocking bypasses the logic under evaluation. Appropriate assertions are needed to ensure error responses do not leak data; file download, listing, search, update APIs, and permission-change scenarios must also be tested if within claim scope.

### 5.3. Traceable Evidence Package

A team can maintain an *evidence manifest* so assessors can locate the exact artifacts. The following values are a **structural template** and must be replaced with real data in use:

```yaml
claim_id: CLM-01
scope:
  service: document-api
  release: "<release-id>"
  environment: "<environment>"
risk_ids: [R-01]
requirement_ids: [SR-01]
argument:
  - tenant_id_from_authenticated_identity
  - every_read_path_protected_per_object
  - query_results_and_files_scoped_by_tenant
evidence:
  - type: source_review
    reference: "<review-link-or-id>"
    commit: "<commit-sha>"
  - type: integration_test
    reference: "<ci-run-link-or-id>"
    result: "<pass-or-fail>"
  - type: runtime_config_review
    reference: "<deployment-review-link-or-id>"
open_findings: [] # Populate unresolved findings in the actual system
assessed_by: "<reviewer>"
assessed_at: "<timestamp>"
decision: "<pending-accepted-or-rejected>"
```

The manifest connects the claim to check results; by itself it **does not replace original artifacts**. Sensitive data inside logs, reports, and exploit samples must be protected; restrict viewer permissions, mask sensitive fields as needed, and manage retention periods per organizational policy.

### 5.4. When Evidence Exposes a Gap

Suppose all metadata API tests pass, yet review uncovers that the file-download endpoint generates temporary URLs without binding permissions to the document. One must not conclude `CLM-01` has passed merely because the metadata portion is secure. The team must record the finding, impact level, accountable person, and mitigation or fix, then **retest the file-download path**. After verification, update the evidence and evaluate residual risk before approval.

In this situation, a failing finding makes assurance valuable: it prevents an overreaching conclusion based on an under-scoped test suite.

## 6. Confidence Levels and Limits of Conclusions

Justified trust does not have to be a percentage figure. Organizations can use qualitative judgments with clear criteria:

| Illustrative Confidence Level | Assessment Conditions | Typically Appropriate Action |
| --- | --- | --- |
| **Low** | Claim is vague, lacks risk linkage, relies mostly on verbal confirmation or untraceable evidence | Clarify the claim, complete risk analysis and verification plan |
| **Founded but with gaps** | Relevant design, controls, and tests exist; some critical paths or assumptions remain unverified | Focus on verifying missing parts, decide on risk mitigation |
| **High within defined scope** | Evidence from multiple appropriate methods, traceable, material findings resolved, evaluated on current version | Permits decision within defined risk thresholds; continue monitoring changes |

This is only an illustrative scale; each organization must define clear criteria, approval authority, and acceptable risk levels. **High confidence does not mean absolute certainty.** A good pentest can miss an exploit path; a control effective today can lose effectiveness after system changes or new attack techniques.

Three additional concepts should be distinguished:

- **Security control:** A measure that prevents, detects, or reduces risk impact, such as authorization, encryption, logging, and access limits.
- **Security verification / testing:** The activity of checking a control or security property under defined conditions. Test results are one source of evidence.
- **Security assurance:** A synthesized argument based on multiple types of evidence to evaluate a claim and support decisions. It includes stating scope, limitations, findings, and residual risk.

**Compliance** can be part of assurance when legal, policy, or standard requirements relate to security objectives. However, passing a compliance checklist does not automatically prove a system is secure against all technical risks; conversely, strong technical testing alone is not enough to prove full fulfillment of compliance obligations.

## 7. Trust Must Be Maintained Across Development and Operations

An evidence record compiled before release reflects only the state and assumptions at that point in time. Continuous security assurance requires updating assessments whenever the system or risk context changes.

| Timing | Assurance Activity | Typical Output Evidence |
| --- | --- | --- |
| **Design** | Identify assets, threat scenarios, trust boundaries, security requirements, and acceptance criteria | Threat model, risk register, security requirements, architecture and design decisions |
| **Implementation and pull requests** | Review sensitive changes, reconcile controls against requirements, test allowed and forbidden cases | Review records, test results, code and dependency analysis results |
| **Build / release** | Review evidence for exact commit, artifact, configuration, and environment; address release-blocking findings | CI results, configuration evidence, approved exceptions, release decision |
| **Production** | Observe security events, check alerts, review permission and configuration changes, evaluate incidents | Access-controlled logs/alerts, operational checks, post-incident reviews, drill results |
| **After changes or new findings** | Reassess assumptions and related claims, fix bugs, run regression tests, update risks | New evidence linked to the new version, fix verification records |

Signals that may require revisiting a claim include: changes to endpoints or data flows, upgrading authentication libraries, changing authorization policies, adding supporting services, modifying cloud configurations, new dependency vulnerabilities, or findings from pentests, audits, or live incidents.

In CI/CD, *quality gates* can block releases when mandatory checks fail or unresolved findings exceed acceptable thresholds. Yet block/approve decisions must reflect system criticality and real risk; **a single aggregate score should never mask critical findings**.

### Metrics Should Support Questions, Not Replace Judgment

Useful operational signals include the percentage of critical security requirements with valid current evidence, count of unresolved critical findings, re-verification time after fixes, number of authorization test failures in CI, and percentage of critical alerts exercised in drills. Denominators, scope, and measurement periods must be explicit.

For example, `18/20 critical requirements have current evidence` highlights two missing requirements; it **does not mean the system is 90% secure**. Likewise, 100% of existing tests passing does not tell you how many attack scenarios have never been written as tests.

## 8. Making Decisions With Evidence, Findings, and Residual Risk

An assurance report useful to decision-makers should address:

| Content | What Must Be Presented |
| --- | --- |
| **Objectives and scope** | Claim, version, environment, assets, users, and access paths examined |
| **Methods and evidence** | Types of checks performed, results and links to artifacts, competence/independence of assessors if needed |
| **Gaps and assumptions** | Unexamined areas, limiting conditions, controls depending on other systems |
| **Findings and remediation** | Impact level, owner, fix status, retest evidence |
| **Residual risk and decision** | What could still go wrong, mitigating measures, authorized acceptor, expiration and conditions requiring reassessment |

For example, a report may conclude: *"The document API authorization claim is supported for the enumerated endpoints and release, based on review and cross-organization testing; assessment of the batch file-export path is still missing, so there is not yet sufficient basis to confirm the claim for the entire data-export functionality."* This is concrete and actionable, even if the full scope cannot yet be marked "passed."

A finding that has been fixed but **lacks re-verification evidence** should still be recorded as awaiting confirmation. If a risk is accepted, the authorized person, justification, scope, and review date must be recorded; accepting risk does not turn a finding into evidence that the control works.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "HTTPS/JWT/MFA is enabled, so the system is secure." | A single control addresses only one group of risks; configuration, usage, and bypassed paths still must be verified. |
| "Green CI means security passes." | CI confirms only the configured checks; you must reconcile against the threat model and security requirements. |
| "No findings in the pentest means no vulnerabilities." | Pentests are constrained by time, scope, methodology, and skill; absence of findings is not absolute negative proof. |
| "Passing an audit once suffices for future releases." | Audit conclusions are bound by scope and point in time; system changes can invalidate prior evidence. |
| "More documentation means higher trust." | What matters is argument quality, relevance, coverage, and freshness of evidence. |
| "Once fixed, the finding can be closed." | You must verify that the fix is effective and does not break related functionality, then update the record. |

## 10. Apply Immediately: Creating a Minimal Assurance Case

When deploying a sensitive feature such as changing user permissions, downloading data, payments, or key management, a team can start with the following template:

```text
Claim ID:
Claim to prove:
Scope (service, version, environment, data flows):
Related risks and security requirements:
Controls and argument explaining why they address the risks:
Assumptions / dependencies / exceptions:
Evidence (links, results, commit, verifier, timestamp):
Unverified areas and open findings:
Residual risk assessment:
Decision / approver / reassessment triggers:
```

To self-check quality, imagine someone outside the project opening this record. **Can they trace from a claim about a specific asset and threat, through control mechanisms, to evidence for the right version, see what is missing, and understand why the decision was made?** If not, the record needs stronger evidence or clearer reasoning.

**The bottom line:** In security assurance, trust is a **conditional and re-verifiable conclusion**. It forms when security objectives are turned into clear claims, controls are verified with suitable evidence, limitations are disclosed, and findings drive remediation. That trust must be maintained continuously throughout development and operations whenever the system or risks change.
