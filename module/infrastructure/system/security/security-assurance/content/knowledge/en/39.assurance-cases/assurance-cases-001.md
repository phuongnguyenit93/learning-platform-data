# What Is an Assurance Case? Evidence-Based Argumentation for System Security Assurance

An **assurance case** is an organized argumentative structure presenting **claims to be trusted**, **arguments connecting claims together**, and **supporting evidence**, enabling readers to evaluate whether a system meets **defined objectives within stated scope and conditions**. An assurance case is not a guarantee that a system is "100% secure"; its strength comes from making the reasoning about safety/security **explicit, inspectable, challengeable, and maintainable as the system changes**.

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the focus is **security assurance**: building and evaluating justified confidence that a system meets selected security objectives. Accordingly, an assurance case connects risk analysis, security requirements, security control design, technical testing, operations, audits, and finding remediation into **a traceable argument**. A neat diagram or a stack of reports does not yet form a good assurance case if it fails to explain **which evidence supports which claim and why**.

> Central question: **"On what basis can we accept the claim that the system meets security objective X, given limitations Y and evidence Z?"**

## 1. Learning Outcomes

After this lesson, learners can:

1. Define an assurance case and explain why structured argumentation is needed in security assurance.
2. Distinguish **claim**, **argument**, **evidence**, **context**, **assumption**, **justification**, **counterevidence**, and **residual risk**.
3. Describe the **Claim–Argument–Evidence (CAE)** model and introductory **Goal Structuring Notation (GSN)** representation.
4. Translate a broad security objective into scoped, testable claims with measurable criteria and sufficient evidence levels.
5. Evaluate whether evidence genuinely supports a claim or only illustrates a subset; identify reasoning gaps.
6. Build a sample assurance case for an API handling sensitive data, including technical, operational, and audit evidence as well as inconclusive points.
7. Understand the role of independent review, change management, and keeping an assurance case current across the development and operational lifecycle.

---

## 2. Why Do We Need an Assurance Case?

An organization may possess many security artifacts:

- Threat models, risk registers, and requirement lists.
- Architecture diagrams, IAM policies, source code, and cloud configurations.
- SAST, DAST, penetration testing, and vulnerability scan reports.
- Automated test results, review minutes, and audit findings.
- Data from SIEMs, dashboards, logs, and incident response reports.
- Risk acceptance policies, exceptions, and DR drill results.

These artifacts are important, yet fragmented. By themselves, they do not fully answer: **in what aspect is the system secure, against which objective, at which version, why is the evidence strong enough, and what remains unproven?**

For example, the statement "We ran a penetration test" tells you a testing activity occurred. It does not state **test scope**, **threats considered**, **covered functions**, **results**, **execution date**, **how vulnerabilities were handled**, or **why those results support a specific security objective**.

An assurance case bridges this gap through three sequential questions:

1. **What do we want to claim?** Example: only authorized principals can read customer records via the production API within the defined scope.
2. **Why is that claim reasonable?** Example: the system defines an authorization policy, enforces authentication/authorization at every endpoint, verifies policy correctness, monitors changes, and conducts operational access reviews.
3. **What evidence confirms those reasons?** Example: an inventoried endpoint list, authorization test results, IdP configuration, privilege-grant logs, access-review audit records, and retest results after findings.

An assurance case exposes **reasoning gaps**: a security control may be properly designed yet lack proof of production deployment, or it may have been tested before an identity provider change rendered the evidence stale.

### 2.1. How Does an Assurance Case Differ from a Pass/Fail Checklist?

| Checklist | Assurance case |
|---|---|
| "MFA: Yes", "Encryption: Yes", "Pen test: Done" | Claims which objective is supported by MFA/encryption/testing, under which scope and assumptions |
| Tracks status item by item in isolation | States **relationships** among requirements, design, implementation, operation, and evidence |
| Often fails to explain why an item "passes" | Must include an **argument** explaining why the evidence is relevant and sufficient |
| Easily overlooks contradictions across sources | Must identify **counterevidence**, gaps, and residual risk |
| Status may not be tied to version or context | Must specify product, environment, point in time, and applicability conditions |

Checklists remain useful for task tracking, but an assurance case embeds checklists inside a **defensible, argument-backed decision structure**.

## 3. Core Structure: Claim – Argument – Evidence

The three primary components are commonly abbreviated as **CAE**.

### 3.1. Claim — The Statement to Be Proven

A **claim** is a statement that can be examined and evaluated, for example:

> "In the production environment of the records API, all customer-record read endpoints enforce server-side authorization checks by identity and resource scope before returning data, across all access paths in the version X inventory."

A strong claim specifies:

- **Subject:** the specific system, service, process, or security control.
- **Property:** confidentiality, integrity, availability, authentication, authorization, detection, recovery, etc.
- **Scope:** version, environment, flow, asset, data, component, or period.
- **Conditions:** threat model, assumptions, dependencies, and approved exceptions.
- **Verification criteria:** so others can assess the extent to which the claim is supported.

**Weak claims:** "The system is very secure", "Zero vulnerabilities", "Nobody can gain unauthorized access."

**Stronger claim:** "For the records API endpoints in release R, access control testing across defined roles and resource types does not allow a user to read records belonging to another tenant; production configuration and monitoring ensure the same policy is applied."

Even the stronger claim **does not prove the absence of every attack path**. It is bounded to the endpoints, user roles, data types, testing methods, and version examined.

### 3.2. Argument — The Reasoning Connecting Claims to Evidence

An **argument** explains why subclaims or evidence sufficiently support the parent claim. An argument should clarify:

- How the system is decomposed: by risk, function, control lifecycle, security property, or architecture?
- Which conditions **must hold jointly** and which are **alternative paths**?
- Which assumptions/premises are relied upon?
- Why each subclaim is necessary and why the set of subclaims is **sufficient** to support the parent claim within the chosen scope?
- Whether any counterevidence, omitted scenarios, or external dependencies weaken the conclusion?

For example, to support the claim "no unauthorized record reads occur within defined flows," stating only "all users must log in" is insufficient: **authentication answers who the user is, whereas authorization answers which records they may read**. A sound argument must address resource-level authorization, privilege granting/revocation, admin paths, service identities, and monitoring appropriate to the scope.

### 3.3. Evidence — Supporting Proof

**Evidence** is verifiable, cross-checkable information provided to substantiate a claim or an argumentative step. Examples:

| Evidence type | Can support | Common limitations |
|---|---|---|
| Design review and threat model | Key threats/attack paths are identified with planned controls | Does not prove controls actually run |
| IAM, network, KMS configs exported from production | Deployed state at a point in time, or over history if snapshots/logs are complete | May not reflect per-request runtime behavior |
| Unit/integration/security tests | Correct behavior on tested data and scenarios | Does not cover untested paths or states |
| Independent penetration test | Specific attack scenarios tested and remediation outcomes | Does not prove immunity to all techniques |
| Audit logs, monitoring, access reviews | Controls operated or monitored over a period | May miss sources, apply filters, lose logs, or measure insufficiently |
| Audit records, finding closure | A non-conformity was verified and retested against criteria | Must verify actual scope, date, and test outcome |
| Approved risk acceptance | A governance decision exists for residual risk | **Does not prove a technical control passes** |

Attaching a large pile of unrelated evidence cannot substitute for an argument. A test may be highly credible regarding **encryption configuration** yet provide no direct support for the claim "no unauthorized access occurs at the API layer."

## 4. Context, Assumption, and Justification

When using an assurance case, defining **context and conditions** is just as important as producing evidence.

| Element | Question | Example |
|---|---|---|
| **Context (C)** | Which terms, scope, environment, criteria, and dependencies frame the claim? | "Records API v2, production, 36 endpoints, tenant isolation by tenant_id" |
| **Assumption (A)** | What is assumed true without being proven inside the case itself? | "The IdP enforces token protocols per contract terms and referenced assessment results" |
| **Justification (J)** | Why was this decomposition/argument/criteria chosen? | "Threat-based decomposition selected because cross-tenant leakage scored high in BIA/risk assessment" |
| **Scope limitation** | What is explicitly excluded from the conclusion? | "Excludes direct internal DB access by operations teams" |
| **Residual risk** | Which risks remain unmitigated, and who decides? | "IdP outage risk is handled under the BC plan and risk owner" |

A material assumption should have an **owner, rationale for acceptance, and re-verification conditions**. If an assurance case relies on a provider managing keys securely, it cannot simply ignore KMS dependencies. It may reference appropriate vendor assessment results, contracts, and unavailability contingencies, along with the boundaries of what third-party evidence actually covers.

**Do not turn assumptions into evidence.** Saying "Assume all endpoints use authorization middleware" does not replace an endpoint inventory and tests proving the middleware is applied. When an assumption overlaps with what you are trying to prove, that is a *circular argument* that must be fixed.

## 5. CAE and GSN: Two Ways to Represent an Assurance Case

### 5.1. Claim–Argument–Evidence (CAE)

CAE is a direct textual representation:

```text
CLAIM C0:
  The API only serves record data according to granted permissions, within scope X.

ARGUMENT S0:
  To support C0, all of the following must be demonstrated concurrently:
  - C1: permissions are properly defined and validly assigned;
  - C2: every inventoried access path enforces authorization;
  - C3: mechanisms are tested and monitored over time.

EVIDENCE:
  E1: approved authorization policy and role matrix.
  E2: endpoint inventory + middleware/policy mapping.
  E3: cross-tenant access test results.
  E4: privilege change logs and access review records.
```

Between E1–E4 and C0, an **argument** is still needed: why the tests cover the right threats, why the inventory is complete, why the results are representative, and whether the evidence remains valid after recent changes.

### 5.2. Goal Structuring Notation (GSN)

**Goal Structuring Notation (GSN)** is commonly used to visualize an assurance argument as nodes and relationships. Basic node types include:

- **Goal (G):** a claim or assertion that must be supported.
- **Strategy (S):** how a goal is decomposed into subgoals.
- **Context (C):** information that clarifies a goal/strategy.
- **Assumption (A):** an assumed condition underlying the argument.
- **Justification (J):** rationale for choosing a strategy or structure.
- **Solution (Sn):** a reference to evidence supporting a goal.

The simple diagram below **illustrates the logic** using Mermaid, not formal GSN graphical notation:

```mermaid
flowchart TD
    C0["C0 Context: Records API, release R, production"]
    A0["A0 Assumption: IdP issues valid tokens as accepted"]
    G0["G0 Claim: record access is controlled within scope"]
    S0["S0 Strategy: argue by design / implementation / operation"]
    G1["G1: permission policy aligns with requirements"]
    G2["G2: enforcement across access paths"]
    G3["G3: testing and monitoring sufficient for scope"]
    E1["Sn1: policy & role matrix"]
    E2["Sn2: endpoint mapping & security tests"]
    E3["Sn3: audit logs & access review"]
    C0 -.-> G0
    A0 -.-> G0
    G0 --> S0
    S0 --> G1
    S0 --> G2
    S0 --> G3
    G1 --> E1
    G2 --> E2
    G3 --> E3
```

The diagram shows **directional relationships**; for real-world use, you must explicitly record whether branches combine via AND or OR, each node's scope, the role of context/assumptions, completeness of the decomposition, and the status of each piece of evidence.

### 5.3. GSN Does Not Automatically Make a Claim True

A diagram full of "green" branches can still be weak if a subclaim is overly vague, evidence is unrepresentative, or unresolved counterevidence exists. An assurance case is **a verifiable argument**, whereas notation merely helps express, organize, and communicate that argument.

## 6. Elements of an Inspectable Assurance Case

To build a useful assurance case, a record typically needs more than a claim title:

| Attribute | Required content |
|---|---|
| Claim ID, text | Unique identifier and a bounded, testable claim statement |
| Parent/child relationship | Which claim supports which, and AND/OR combination logic |
| Argument/strategy | Rationale for decomposition and assessment of sufficiency |
| Context | Product, architecture, version, assets, environment, period |
| Assumptions/dependencies | Underlying conditions, third parties, assumption owners |
| Criteria | Evidence evaluation criteria: what counts as pass/fail |
| Evidence references | Links to test reports, logs, configs, audits, approvals |
| Evidence quality | Source, scope, completeness, freshness, integrity, independence |
| Counterevidence/defeaters | Contradictory data or scenarios that could refute the argument |
| Residual risk | Unresolved risk and competent authority acceptance |
| Review status | Draft, pending evidence, challenged, supported, rejected, etc. |
| Version/owner/reviewer | Accountable owner, verifier, timestamp, and change triggers |

Distinguish **evidence status** from **claim conclusion status**. A passing test does not mean the entire claim is "proven" if other premises remain unverified.

## 7. From Security Objective to Scoped Claim

The statement "The system protects customer data" is too broad to prove. Start by identifying **threats, assets, attack paths, functions, and operating conditions**.

### 7.1. Example: Translating a General Objective

**Business objective:** prevent customer record leakage in a multi-tenant SaaS application.

**Context:** the records API runs in production using an IdP, backend service, database, object storage, and centralized logging. Key identified risks include BOLA/IDOR, overly broad administrative privileges, public storage misconfiguration, token exposure, and cross-tenant access.

**High-level claim (illustrative):**

> "Within the architecture and scope of production release R, the system deploys and operates approved controls to reduce the risk of unauthorized access to customer records across inventoried access paths to a residual risk level accepted by the competent owner, as of assessment milestone T."

This claim is narrower than "the system is 100% secure," yet still requires part-by-part verification. It can be decomposed by attack path or control group:

1. **C1 — Policy & governance:** which permissions are allowed, who approves them, and how exceptions are controlled.
2. **C2 — Application authorization:** each endpoint checks the correct user and resource object (object-level authorization).
3. **C3 — Data protection:** storage and transport are controlled, with no out-of-scope public access paths.
4. **C4 — Operating effectiveness:** permission and configuration changes are monitored, and controls operated throughout the assessment period.
5. **C5 — Residual risks & exceptions:** failed or unverified items are evaluated and covered by appropriate decisions.

Each branch must trace back to **originating requirements**, the **threat model**, and acceptance criteria. If a significant threat sits outside the structure, the case author must state why it is out of scope or governed by another assurance case.

### 7.2. Choosing a Decomposition Approach

| Decomposition approach | When appropriate | Risk when used |
|---|---|---|
| By security properties | Confidentiality, integrity, availability, authenticity | Easy to miss cross-property dependencies |
| By threat/attack path | BOLA, token theft, privilege escalation, data exfiltration | Threat model may be incomplete or outdated |
| By control lifecycle | Design → implementation → operation → monitoring | A control may operate well yet fail to address the right risk |
| By architecture | API, IdP, DB, storage, network, SIEM | Optimizing individual components while missing end-to-end access paths |
| By requirements/standards | Individual requirements and control mappings | "Checklist compliance" does not automatically align with risk objectives |

Approaches can be combined, provided duplication is managed: one piece of evidence may support multiple claims, yet each relationship still needs justification. **Do not count a single piece of evidence multiple times as if it were independent corroboration.**

## 8. How to Argue Without Falling into "Control Exists = Secure"

Suppose a policy requires MFA for administrative accounts. A sound argument must address:

- **Design adequacy:** does MFA reduce account-takeover risk across the considered access paths? Are there emergency channels, tokens/sessions, or service principals requiring different controls?
- **Implementation:** is MFA enforced at the IdP and across all relevant login paths?
- **Operating effectiveness:** were new account provisioning, policy changes, exceptions, and privilege revocations checked during the assessment period?
- **Detection/response:** are MFA bypass events, policy changes, or high-risk logins monitored?
- **Residual risk:** how are phishing-resistant MFA gaps, session theft, token abuse, excessive privileges, or IdP compromise handled/bounded?

Evidence showing "MFA enabled" on one account **cannot by itself support** the claim that "all production privileged accounts are protected against every form of takeover." If three entry paths exist into the system, the argument must examine at least the listed paths or state explicit boundaries.

### 8.1. Principle Against Over-Inference

| Observed evidence | Can support | Should not be inferred |
|---|---|---|
| 100% of endpoints in inventory have authz middleware assigned | Within that inventory, policy enforcement is configured | Inventory is guaranteed complete, middleware is bug-free, no bypass exists |
| 50 security tests all PASS | Behavior matches expectation on the 50 tested scenarios | No other inputs, configurations, or attacks exist |
| Pen test found no critical vulnerabilities | No critical findings within the test methodology and scope | The system has zero remaining vulnerabilities |
| Cloud storage not public on audit date | Configuration verified at that point in time | Storage was never public in the past or will not drift |
| Access review has meeting minutes | A review activity was recorded | Flagged excess permissions were revoked and not re-granted |
| Signed risk acceptance exists | Competent authority made a governance decision for the documented scope | Vulnerability is remediated or external obligations no longer apply |

This is why an assurance case requires **confidence calibrated to the evidence** and explicit disclosure of untested conditions.

## 9. High-Quality Evidence: Sufficient, Accurate, Fresh, and Relevant

Before linking an artifact to a claim, evaluate:

1. **Relevance:** which exact proposition does the artifact support, and are there unproven intermediate leaps?
2. **Sufficiency:** is evidence enough for the whole population/flow/period or a risk-justified sample?
3. **Reliability:** who generated the data, who can alter it, and can it be corroborated independently?
4. **Accuracy:** are queries, filters, timestamps, system identifiers, and interpretations accurate?
5. **Timeliness:** does the evidence still represent the claimed release/configuration and period?
6. **Integrity & provenance:** are the source, collector, timestamp, version, and tamper-detection mechanism identified?
7. **Independence:** is it self-reported by the vendor/ops team or independently verified to the required assurance level?
8. **Contradictory evidence:** are there logs, issues, incidents, or other tests showing conflicting results that remain unresolved?

A case can use minimal metadata:

```yaml
evidence_id: E-AUTHZ-042
evidence_type: security-integration-test
artifact_ref: "restricted/evidence/authz-test-report"
collected_at_utc: "2026-09-30T09:00:00Z"
system: customer-records-api
release: "R-2026-09"
environment: production-like
scope:
  endpoints_tested: 36
  roles: [customer, support, tenant-admin]
  scenarios: [own-record, cross-tenant, missing-token, expired-token]
collection:
  owner_role: security-test-engineer
  method: automated-authorization-suite
review:
  reviewer_role: independent-security-reviewer
  verified_scope: "test suite and representative results"
result: PASS
limitations:
  - "does not cover direct database access"
  - "not proof of behavior after later configuration changes"
linked_claims: [G2]
```

**All numbers, names, timestamps, and paths in the example are illustrative.** Metadata is not the evidence itself: reviewers still need to inspect the actual report, verify scope and methodology, and check underlying data. A hash helps detect modification of a collected file; it does not prove the source data was accurate or complete prior to hashing.

### 9.1. When Does Old Evidence Become Unfit?

After IAM rule changes, new endpoints, framework upgrades, IdP replacements, or storage migrations, prior tests may no longer be representative. Organizations should define **triggers for re-evaluation**, such as:

- New endpoint/role/data category, schema change, or access path.
- Trust boundary, identity provider, encryption key, or routing change.
- Vulnerability/incident discovered affecting safety/security assumptions.
- Threat intelligence update altering key attack scenarios.
- Evidence expiration under assurance policy or shift in audit period.
- New finding contradicting a prior conclusion.

At that point, mark affected evidence and dependent claims as **needs review** until impact analysis and retesting are complete.

## 10. Counterevidence and Defeaters

A credible assurance case does not only collect supporting evidence. It actively seeks **counterevidence** and **defeaters** (conditions, counterexamples, or arguments that weaken or refute a claim).

Examples:

- Claim: "All record-read paths enforce object-level authorization." Counterevidence: a batch export endpoint lacks a tenant check.
- Claim: "Secrets cannot be accessed publicly." Counterevidence: an active token appears in a public repository.
- Claim: "Logging was complete during the period." Counterevidence: SIEM ingestion dropped 12 hours of data due to a full queue.
- Claim: "4-hour RTO is achievable." Counterevidence: the latest end-to-end drill took 6 hours to recover.
- Claim: "Critical vulnerabilities are closed." Counterevidence: a new production scan detects the same CVE on a running image.

Counterevidence **must not be deleted from the case just because an action item was created**. Link it to the finding, root cause, remediation, and retest, then update claim status only after new evidence is verified.

### 10.1. Common Types of Reasoning Weaknesses

| Weakness type | How to spot | How to improve |
|---|---|---|
| **Missing premise** | Conclusion requires a condition without a supporting claim/evidence | Add subclaim or state an owned assumption |
| **Circular reasoning** | Claim A is "proven" by B, while B relies on A | Replace with independent evidence or another decomposition |
| **Appeal to authority** | "Confirmed by vendor" without scope/evidence | Inspect third-party report for matching scope and period |
| **Evidence mismatch** | Vulnerability scan used to prove authorization correctness | Replace or add security tests targeting the right property |
| **Incomplete population** | Only 10/36 endpoints tested while claiming all 36 | Gather inventory and expand testing or narrow conclusion |
| **Stale evidence** | Tests from before an IAM change reused for a new release | Perform impact analysis and retest |
| **Ignoring counterexample** | Bypass endpoint exists yet claim remains PASS | Mark unsupported; remediate and retest |
| **Unjustified assumption** | "No one has direct admin access" without evidence | Check roles, break-glass, DBA paths, and exceptions |
| **Overgeneralization** | One successful drill represents every outage | Document scenario, load, conditions, and limitations |
| **False independence** | Three dashboards pull from the same incomplete log source | Find independent sources or note correlated dependency |

**Useful challenge question:** "What could make this conclusion false even if every existing piece of evidence is accurate?" This forces the team to examine untested territory.

## 11. Building an Assurance Case Step by Step

A practical project workflow:

### Step 1 — Choose the Decision the Case Must Support

An assurance case may serve a **go-live approval**, risky change acceptance, customer assurance briefing, post-audit control confirmation, or resilience assessment. Identify **who decides and what they must be convinced of**.

Example: the security owner must decide whether records API release R has sufficient evidence for production deployment within the approved risk threshold.

### Step 2 — Define Assets, Scope, and Threat Model

Document assets, data, environments, versions, access flows, trust boundaries, assumed attacker capabilities, dependencies, and explicit exclusions. Prioritized risks must reference the threat model/risk assessment.

### Step 3 — Write a Testable Top-Level Claim

Avoid "secure by design." State clear conditions: property, functionality, environment, period, and acceptance criteria. Select only claims the team can back with appropriate evidence.

### Step 4 — Decompose the Claim and Explain the Strategy

For each subclaim, ask: which risk does it address, why is it a necessary component of the parent claim, and is anything missing? Assign **AND/OR** logic accurately; for alternatives, state the conditions making one option sufficient.

### Step 5 — Define Required Evidence and Tests

For each claim, build an **evidence plan**: source, test, PASS/FAIL criteria, representative data, collection time, verifier, and validity window. Where evidence is missing, create collection/testing tasks and set status to **PENDING**.

### Step 6 — Challenge and Record Defeaters

Analyze abuse cases, uncovered threat scenarios, missing log sources, common dependencies, known vulnerabilities, production/test differences, exceptions, and residual risk. When counterevidence is found, open a finding and update affected claims.

### Step 7 — Independent Review and Decision

Competent reviewers check *factual accuracy* of evidence, decomposition logic, sufficiency, appropriateness of assumptions, and authority of whoever accepts residual risk. Record **justified conclusion**, **unresolved gaps**, **scope of acceptance**, and **re-evaluation conditions**.

### Step 8 — Maintain the Case Through Change

Connect the assurance case to change management, release pipelines, the risk register, audit findings, and monitoring. When controls or context change, flag affected claims for reassessment. Retain version history to show what evidence supported prior decisions.

## 12. End-to-End Example: Assurance Case for a Customer Records API

The following scenario is **purely hypothetical for learning**. It illustrates how to structure an argument, not a claim that any real system is assured.

### 12.1. Context and Objective

A multi-tenant SaaS application exposes 36 API endpoints accessing customer records. Core security requirement: a user in tenant A must not view records belonging to tenant B by altering IDs, tokens, or query parameters. The system uses an IdP, gateway, backend service, and relational database, alongside support accounts and a tenant-admin role.

- **C0:** production release R-2026-09, 36-endpoint inventory current as of assessment date.
- **A0:** the IdP issues tokens per approved configuration; configuration and dependency assessment evidence are required.
- **J0:** decompose by access path because the threat model rates BOLA/IDOR as a critical risk.
- **G0:** "Across the 36 endpoints, defined roles, and access paths in scope, release R implements authentication and authorization controls to prevent unauthorized cross-tenant record access, with effectiveness verified for the stated point in time and operating period."

This is a **conditional claim**. It excludes direct DBA access, analytics replicas, and post-release-R endpoints unless the case is updated.

### 12.2. Claim and Argument Structure

| Claim | Supporting subclaim | Why it is needed |
|---|---|---|
| **G1** | Role matrix, tenant ownership, and permission rules are defined and approved | Without defining valid permissions, unauthorized access cannot be evaluated |
| **G2** | All endpoints in the population enforce server-side authentication + object/tenant authorization | Prevents reading others' records by simply swapping an object ID or token |
| **G3** | Privileged, support, and service identity flows are controlled per policy | Support/admin privileges can bypass normal user paths |
| **G4** | Enforcement is tested, with failure/exception handling workflows | Documented configuration does not prove runtime behavior |
| **G5** | Changes, logging, access reviews, and drift detection operated during the defined period | Controls can be disabled or altered after testing |
| **G6** | Out-of-scope risks/paths are identified, addressed, or covered by competent-authority decisions | Prevents mistaking one secured path for whole-system security |

Sample argument: **G0 is supported when** G1–G5 all meet criteria within scope; for G6, residual risks and decision authority must be explicitly evaluated. If G2 FAILS on a critical endpoint, evidence for G1, G3, G4, and G5 cannot compensate to automatically declare G0 met in its full sense.

### 12.3. Evidence and Criteria Mapping

| Claim | Expected evidence | Checks and limitations |
|---|---|---|
| G1 | Role matrix, policy version, and business/security approvals | Cross-check roles against actions and tenant conditions; verify effective dates |
| G2 | Endpoint inventory from router, OpenAPI, gateway, and authz tests | Reconcile coverage; test cross-tenant users and object ID/route variants |
| G3 | Admin/support/service principal lists, IAM config, approvals | Verify admin and break-glass paths against dedicated criteria |
| G4 | Security integration tests, manual abuse-case tests, finding retests | Scenarios use representative inputs, target release, with PASS/FAIL and raw logs |
| G5 | Audit logs, change events, access reviews, drift alerts | Evaluate telemetry coverage and operating period; test alert firing |
| G6 | Risk register, exception approvals, scope statement, dependency reviews | Verify owner, risk, expiry, and review conditions; never equate accepted with secured |

**Why multiple pieces of evidence?** For instance, a test suite may confirm the API denies tenant A's user requesting tenant B's record. Yet if the inventory misses `/v2/export`, the claim covering "all access paths" remains unsupported. Verifying **population completeness** is a subclaim needing its own evidence.

### 12.4. Review Uncovers Counterevidence

Suppose security integration tests across the 36 endpoints yield:

- 35 endpoints pass the defined test cases.
- Endpoint `GET /v2/reports/export` returns cross-tenant data when passed a guessable `report_id`.
- Gateway logs record the API path but omit the tenant and resource object needed for cross-tenant correlation.
- No retest exists after the authorization fix ticket was merged.

In that situation:

- **G2** has direct counterevidence; it must not be marked PASS.
- **G4** shows the test program detected a discrepancy, but the existence of tests **does not make G2 true**.
- **G5** has an operational/detection evidence gap.
- **G0** lacks grounds to be accepted as "supported" under established criteria.

The case record should clearly document:

```yaml
assurance_case_id: AC-CUSTOMER-RECORDS-EXAMPLE
claim_id: G0
status: NOT_SUPPORTED
assessment_scope:
  release: "R-2026-09"
  environment: production-like
  endpoints_in_inventory: 36
unresolved_defeaters:
  - finding_id: AUTHZ-EXAMPLE-007
    affects_claims: [G2, G0]
    condition: "Cross-tenant access via reports export"
  - finding_id: LOG-EXAMPLE-004
    affects_claims: [G5, G0]
    condition: "Tenant-level logging coverage not demonstrated"
required_actions:
  - "Fix object-level authorization and add regression cases"
  - "Validate endpoint inventory completeness"
  - "Prove audit logging coverage on affected pathways"
  - "Independently verify retest before changing claim status"
decision: "Release/security acceptance pending authorized review"
```

The names, timestamps, paths, and statuses above are **illustrative examples**; each organization must standardize its own status taxonomy. Most importantly, **the argument does not hide counterevidence**, and decision-makers do not confuse a merged ticket with proven effectiveness.

### 12.5. Post-Remediation: What Allows Updating the Case?

Engineering fixes authorization on the export endpoint, adds cross-tenant tests, updates logging, and re-runs tests. Reviewers must verify:

1. Was the fix deployed to the relevant release/environment?
2. Does the inventory cover route variants, methods, versions, and async/export flows?
3. Do tests verify responses, object permissions, side effects, caches, and special-role paths?
4. Are logs and drift alerts complete across affected pathways?
5. Does the evidence include source, timestamp, version, and sufficiently independent review?
6. Are there new vulnerabilities, dependency changes, or unaddressed risks?

If all verification conditions for G1–G6 are satisfied within scope, management may consider accepting claim G0 **for that release and context**. Do not treat that conclusion as a permanent certification across future versions or scenarios.

## 13. Assurance Cases and Other Governance Artifacts

| Artifact | What does it answer? | Relationship to assurance case |
|---|---|---|
| **Risk assessment / risk register** | Which risks matter, impact, treatment options, and decision-makers? | Defines objectives/assumptions and residual risks to represent |
| **Security requirements** | Which properties and controls must the system achieve? | Provides criteria for claims |
| **Threat model** | Which adversaries, attack surfaces, abuse paths, and trust boundaries exist? | Helps ensure sufficient scope and uncover defeaters |
| **Architecture / design docs** | How is the system designed? | Evidence for design choices and dependencies |
| **Test/scan/pen-test reports** | Which specific scenarios were tested and with what results? | Partial evidence; requires checking coverage and representativeness |
| **Audit report** | Against criteria, scope, and period, to what extent do controls comply? | Supports operational/compliance claims and surfaces counterevidence |
| **Compliance mapping** | Which requirements or controls map to which documents? | Improves traceability; does not replace an effectiveness argument |
| **Safety/security assurance case** | Which claims are supported by reasoning and evidence, under what conditions? | Synthesizes artifacts into a decision-oriented argument |
| **Management response / CAP** | Which action, owner, and deadline address a finding? | Tracks defeaters and re-verification before raising confidence |

An assurance case can **reference existing artifacts** rather than duplicating all documents and sensitive data in one place. Links must point to exact versions, and evidence must be inspectable under appropriate access controls.

### 13.1. Safety Case vs. Security Assurance Case

A **safety case** typically argues that a system is acceptably safe against hazards within its operating domain. A **security assurance case** focuses on security properties against threats and adversarial behavior. While both share the Claim–Argument–Evidence structure, security introduces notable differences:

- Adversaries **actively adapt**, rather than causing random failures.
- New vulnerabilities, threat intelligence, and attack-surface changes can rapidly invalidate old evidence.
- Attacks may target the evidence sources, logging, or testing pipelines themselves.
- Residual risk assessments often require updates as exposure and exploitability evolve.

Therefore, a security assurance case must be **reviewed dynamically across the lifecycle**, not shelved after initial release.

## 14. Assurance Levels and Stating Conclusions

One of the biggest mistakes is treating an assurance case as a formula for a blanket "system PASS." Distinguish:

- **Evidence collected:** artifact exists.
- **Evidence validated:** artifact verified for source/scope/integrity.
- **Subclaim supported:** a subclaim's argument has commensurate evidence and no unresolved counterevidence in scope.
- **Top-level claim supported:** all mandatory branches, assumptions, gaps, and residual risks are assessed; a competent authority has made a decision.
- **Claim not demonstrated:** necessary evidence is missing; insufficient to conclude true or false.
- **Claim contradicted:** evidence directly conflicts with the claim.
- **Acceptance with residual risk:** the risk owner accepts remaining risk under conditions; this is a **governance decision**, not an erasure of counterevidence.

No single universal "assurance level" scale applies by default across all domains. An organization may set varying expectations depending on data sensitivity, business impact, environment, required confidence, and who relies on the conclusion. When using a specific standard or assessment program, apply its exact terminology and rules.

### 14.1. Overstated vs. Calibrated Conclusions

**Overstated:** "The system is proven resilient against all attacks."

**More appropriate:** "In release R, prioritized threats in threat model version T have been mapped to controls and verified through the tests, configurations, and operational evidence listed in this case. Two residual risks have been assessed and handled per approved records; out-of-scope scenarios include direct DBA access and total IdP failure."

**Overstated:** "Zero vulnerabilities remain because the pen test reported no critical findings."

**More appropriate:** "Testing detected no critical findings within the described scope, methodology, and timeframe. Results support the security testing branch but must be combined with design, configuration, operational evidence, and other findings."

## 15. Reviewing an Assurance Case: What Do Assessors Ask?

An effective review traces from the top-level claim down to each premise and piece of evidence:

| Review area | Challenge questions |
|---|---|
| **Clear objective** | Who relies on the case for a decision? Do claims specify exact properties and criteria? |
| **Accurate scope** | Are necessary assets, environments, periods, roles, access paths, and dependencies included? |
| **Completeness** | Are key threats/controls adequately decomposed? Are unintended paths omitted? |
| **Soundness** | Is it explained why subclaims jointly support the top claim? Any circular reasoning? |
| **Assumptions** | Which assumptions are material? Who owns them? Are acceptance rationale and review triggers defined? |
| **Evidence quality** | Reliable sources, suitable methods, complete population, freshness, integrity? |
| **Counterevidence** | Are there open findings, incidents, failing tests, log gaps, or unproven claims? |
| **Residual risk** | Are risks accurately represented, decided by competent authority, and tracked? |
| **Change management** | Is evidence bound to the right release? Are invalidation and retest triggers in place? |
| **Auditability** | Can someone outside the authoring team trace from decision back to source evidence? |

A practical review technique is asking the reviewer to pick **any claim**, trace back to criteria and the threat model, follow down to source artifacts, and then try to find **a counterexample** that breaks the claim. If links break or every answer relies on "the team said so," the case needs improvement.

## 16. Maintaining an Assurance Case Across SDLC and Operations

An assurance case does not need to be rewritten from scratch every release, but it must be managed as a **living artifact**.

### 16.1. During Design

- Derive claims from security objectives, BIA/risk assessment, and threat models.
- Lock down boundaries, trust assumptions, acceptance criteria, and evidence plans.
- Make high-risk claims part of architecture review criteria and design gates.

### 16.2. During Development and CI/CD

- Link test cases, policy-as-code, static analysis, and artifact signing to relevant claims.
- When adding endpoints, roles, or services, require updates to inventory, threat model, and claim coverage.
- Store more than a green CI badge; retain version, commit/build, environment, results, test suite, and exceptions.

### 16.3. In Production

- Collect operational data demonstrating continuous control enforcement within scope.
- Track IAM drift, configuration changes, audit logs, incidents, vulnerabilities, and access review results.
- Link findings to affected claims and lower assurance status when new counterevidence appears.
- Review vendor-dependent evidence, backup/DR, and controls that cannot be verified by unit tests alone.

### 16.4. During Audits or Incidents

- Use the case to pinpoint **exactly which claims are affected** by a finding/incident.
- Preserve evidence and provenance; avoid overwriting historical conclusions without audit trails.
- Link findings to CAPs, owners, deadlines, retests, and risk acceptances.
- Re-evaluate claims only after verified evidence arrives, never automatically closing because a ticket reached "Done."

### 16.5. During Decommissioning or Architecture Migration

- Record retired claims and the historical period they covered.
- Review remaining stored data, lingering permissions, dependent infrastructure, and evidence retention obligations.
- Transfer/migrate relevant evidence and residual risks to the new system's assurance case where applicable.

## 17. Responsibility Assignment and Evidence Governance

Reference role allocation:

| Role | Contribution to assurance case |
|---|---|
| **Business/system owner** | Approves objectives, business impact, decision boundaries, and residual risk within authority |
| **Security architect / assurance lead** | Builds claim–argument structure, defines evidence requirements, and organizes reviews |
| **Engineering / platform / IAM / data teams** | Implements controls; provides configurations, tests, logs, and explains system behavior |
| **Threat modeling / risk team** | Verifies threat scope, assumptions, and untreated risks |
| **Independent reviewer / audit** | Challenges arguments, checks evidence quality, validates scoped status |
| **Change/release owner** | Triggers impact assessment when changes may invalidate claims/evidence |
| **GRC/compliance** | Manages control mappings, risk exceptions, CAPs, audit cycles, and evidence retention |

Exact RACI depends on the organization, yet every material claim needs an **accountable maintainer**, a verifier, and a decision consumer. Claim authors should not serve as the sole independent validator of everything they implemented themselves.

The evidence repository requires access control, versioning, timestamps, provenance, and appropriate retention. Reports often reference accounts, tokens, internal architectures, and customer data; reference **evidence IDs** rather than copying sensitive data into broadly shared diagrams.

## 18. Minimal Assurance Case Template

Below is an **illustrative** YAML representation focusing on relationships between claims, arguments, and evidence. This is neither a mandatory standard schema nor an actual system assessment.

```yaml
assurance_case:
  id: AC-API-EXAMPLE
  version: "1.0"
  title: "Object-level authorization for customer-record API"
  owner_role: SECURITY_ASSURANCE_LEAD
  decision_context: "Release review for production API R"
  top_claim: G0
  context:
    environment: production
    release: "R"
    inventory_ref: "restricted/inventory/api-routes"
    risk_assessment_ref: "restricted/risk/authz-threat-model"
  assumptions:
    - id: A1
      text: "Trusted IdP token validation follows approved configuration"
      verification_ref: "restricted/evidence/idp-config-review"
      review_trigger: "IdP configuration or trust boundary changes"
  claims:
    - id: G0
      statement: "Object access is controlled for scoped API pathways"
      strategy: S0
      requires_all: [G1, G2, G3, G4]
      status: PENDING_REVIEW
    - id: G1
      statement: "Allowed access is defined and approved"
      supported_by: [E1]
      status: SUPPORTED
    - id: G2
      statement: "Authorization is enforced across in-scope endpoints"
      supported_by: [E2, E3]
      status: NOT_DEMONSTRATED
    - id: G3
      statement: "Access policy operation is monitored"
      supported_by: [E4]
      status: PENDING_EVIDENCE
    - id: G4
      statement: "Residual risks and scope exclusions are accounted for"
      supported_by: [E5]
      status: PENDING_REVIEW
  arguments:
    - id: S0
      type: ALL_REQUIRED
      rationale: "Policy, implementation, monitoring and residual-risk governance"
  evidence:
    - id: E1
      type: approved-role-matrix
      artifact_ref: "restricted/evidence/roles"
    - id: E2
      type: endpoint-inventory
      artifact_ref: "restricted/evidence/endpoints"
    - id: E3
      type: authorization-security-test
      artifact_ref: "restricted/evidence/authz-tests"
    - id: E4
      type: operating-control-evidence
      artifact_ref: "restricted/evidence/access-audit"
    - id: E5
      type: residual-risk-decision
      artifact_ref: "restricted/risk/risk-decision"
  unresolved_questions:
    - "Are routes outside the primary API router included?"
    - "Does logging cover every relevant production account?"
  review:
    reviewer_role: INDEPENDENT_SECURITY_REVIEWER
    status: PENDING
```

This template intentionally leaves some claims as **NOT_DEMONSTRATED** or **PENDING**. Those are valid states when evidence is absent; honestly recording gaps prevents false conclusions and pinpoints remaining work.

Never treat the string `SUPPORTED` in YAML as a substitute for actual review. Inspectors must examine the argument, acceptance criteria, and source artifacts before confirming status.

## 19. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Claiming "100% secure" | Unbounded, unprovable | Specify objective, threats, version, and conditions |
| Listing hundreds of documents with no argument | Readers cannot tell why evidence supports claims | Write explicit claim–strategy–evidence links |
| Assuming the very thing you need to prove | Circular reasoning with zero independent value | Verify assumptions via separate sources or narrow claim scope |
| Every control green means top-level green | Misses attack paths, dependencies, and integration issues | Verify completeness of decomposition |
| Treating one penetration test as sole evidence | Fails to verify operations and post-test changes | Combine design, implementation, and operational evidence |
| Omitting AND/OR conditions | Parent claim passed despite missing mandatory branch | Define strategy and acceptance logic |
| Using out-of-version/out-of-period evidence | Conclusions based on obsolete states | Bind versions, timestamps, and invalidation triggers |
| Ignoring counterevidence because a ticket is open | Claim remains contradicted by current evidence | Mark challenged, retest, then re-evaluate |
| Treating risk acceptance as control effectiveness | Conflates governance decisions with technical proof | Keep risk decisions and security claims separate |
| No independent reviewer | Risk of biased self-assessment | Peer/independent review commensurate with assurance level |
| Copying sensitive data into diagrams | Increases internal exposure risk | Use evidence IDs and access-restricted repositories |
| Rebuilding manually from scratch every release | Case quickly goes stale and becomes costly | Maintain traceability and controlled automated evidence collection |
| Using test PASS percentage as system safety probability | Misrepresents metrics and risk | Report test scope, sampling, methodology, and limitations |

## 20. Practice Exercises

### Scenario A — From Weak Claim to Testable Claim

A development team states: **"Customer data is well secured because we use TLS, backups, and monthly security scans."**

Answer the following:

1. Where is this claim vague? How are **confidentiality, integrity, and availability** being conflated?
2. Which specific properties or threats do TLS, backups, and scans actually support? What remains unproven?
3. Rewrite a top-level claim with clear **system**, **environment**, **flow scope**, **acceptance criteria**, and **time period**.
4. Decompose it into at least four subclaims and explain why each subclaim is necessary.
5. Identify three pieces of evidence to collect and two defeaters that could refute the claim.

### Scenario B — Is One Piece of Evidence Enough to Close a Claim?

An audit showed cloud storage was not public on Oct 1. Last month's API pen test found no unauthorized access across 12 scenarios. However, the app team later added an export endpoint without retesting, and a new support account received a broad role without approval.

1. Which evidence remains valid and what is its scope?
2. Which claims must move to **needs review**, **not demonstrated**, or **challenged**?
3. What additional testing and change traceability are required?
4. If the business owner temporarily accepts risk on the new endpoint, can the claim "no unauthorized access paths exist" automatically switch to PASS?
5. Show how to record counterevidence, an action item, post-fix evidence, and a review decision.

### Scenario C — Reviewing Another Team's Assurance Case

Team A presents:

```text
G0: The system complies with information security.
  G1: Security policy exists.  Evidence: policy PDF.
  G2: CI pipeline exists.      Evidence: CI screenshot.
  G3: Centralized logging.     Evidence: SIEM dashboard.
  G4: Testing completed.       Evidence: pen-test report.
Conclusion: G0 = PASS.
```

Write a structured review addressing:

- Why does G0 lack clear scope and testable criteria?
- What arguments must be added to connect G1–G4 to G0?
- Which risks or attack paths might be missed?
- What is needed to verify policy enforcement, that the pipeline checks the right release, that SIEM covers the right sources, and that the pen test has appropriate scope?
- How must residual risks, evidence limitations, and claim statuses be stated before the case can support a go-live decision?

**Hint:** A strong review requires **bounded claims**, **defensible decomposition logic**, **commensurate evidence**, **addressed counterevidence**, and **risk-appropriate decisions**. You do not need to assign FAIL to every item; mark **NOT DEMONSTRATED** where evidence is insufficient to conclude.

## 21. Key Takeaways

**An assurance case is an evidence-backed argument for a defined claim within a defined scope.** Claims state what must be trusted; arguments explain why; evidence provides data for verification. Context, assumptions, limitations, and counterevidence establish **the boundaries of that trust**.

Within the **SECURITY_SECURITY_ASSURANCE** module, a useful assurance case must connect:

**Security objective / risk → requirements and claims → argument and subclaims → control design/implementation/operation → evidence → challenge and residual risk → review/decision → post-change updates.**

The most vital capability is not drawing a diagram with many boxes, but **demonstrating why each claim is acceptable to what degree, from which sources, what remains missing, and what would force re-evaluation**. This forms the foundation of accountable, auditable, decision-supporting continuous security assurance.
