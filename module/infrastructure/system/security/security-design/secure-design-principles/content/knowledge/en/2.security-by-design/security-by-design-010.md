# Evidence for Secure Design Decisions

## 1. From "Looks Secure" to Evidence-Backed Decisions

In **security by design**, security is considered right when defining requirements and designing architecture, before the system is deployed. A development team might say: "We applied least privilege," "The API is secure because it has authentication," or "We have defense in depth." Those claims are credible only when backed by **evidence** showing the design decision addresses the right risk, is implemented, and can be verified.

**Evidence for a secure design decision** is information that can be inspected, traced, and used to explain:

1. **Why** a security decision is needed: which assets, actors, threats, and risks led to the decision?
2. **What the design chose:** which trust boundaries, control enforcement points, assumptions, and alternatives were considered?
3. **What must be proven:** what are the specific security requirements and acceptance criteria?
4. **Why we trust the decision works:** which review findings, test results, live configurations, and operational evidence support the conclusion?
5. **What remains uncertain:** what residual risks, evidence gaps, and triggers force a re-evaluation?

Within the *Secure Design Principles* module, this approach ties directly to **least privilege**, **secure by default**, **defense in depth**, and **fail securely**. Evidence must also reflect identifying **trust boundaries**, shrinking the **attack surface**, and evaluating architectural decisions **before deployment**.

> A decision written in a document is **design intent**. A passing test is **evidence of specific behavior within test scope**. No single artifact proves on its own that a system is "completely secure."

## 2. Distinguishing Claims, Assumptions, Decisions, and Evidence

| Information Type | Answers the Question | Example with an Invoice API |
|---|---|---|
| **Claim** | What does the team want to assert? | "Users cannot view invoices belonging to another tenant." |
| **Assumption** | What is being taken as true without full proof yet? | "Every path reading invoices goes through the authorizing API." |
| **Decision** | Which architecture or behavior did the team pick? | "Check permissions per invoice at the API and scope queries by tenant." |
| **Requirement** | What must the system guarantee? | "Unauthorized invoice access must be denied without disclosing contents." |
| **Control** | Which measure enforces or reduces risk? | Policy check, query scoping, row-level data policy, audit log. |
| **Evidence** | What observable information supports the conclusion? | Cross-tenant access test results, code reviews, deployment configs, and correlated logs. |

**An architecture diagram alone does not prove access control is enforced.** It has value as evidence of **design intent and scope**: data flows are described, trust boundaries are indicated. To prove security behavior, corresponding evidence must be added across code, configuration, testing, and operations.

Similarly, "TLS enabled" is information about a control; to conclude sensitive data is protected in transit, you must clarify **which flows** are protected and verify that live endpoints reject non-compliant connections.

## 3. Characteristics of a Strong Evidence Set

Not all evidence carries equal weight. When evaluating, use these criteria:

| Characteristic | Inspection Question | Sign of Shortfall |
|---|---|---|
| **Relevant** | Does the evidence answer the right risk, requirement, and decision? | Using library scan results to conclude there are no object-authorization flaws |
| **Sufficient scope** | Does it cover main flows, alternate flows, failure states, and trust boundaries? | Testing only one endpoint while exports, batches, and internal APIs read the same data |
| **Credible** | Who or what tool produced it; are measurement conditions and data sources clear? | Only a "test passed" screenshot untied to any version |
| **Reproducible** | Can someone else rerun the verification check? | Not keeping test cases, inputs, configs, or expected results |
| **Current** | Is it still accurate for current code, infrastructure, and policies? | Reusing an old report after changing the authentication flow |
| **Traceable** | Can you link threat → requirement → control → test → outcome? | Having many reports without knowing which requirements they confirm |
| **States limitations** | Clearly states what was tested, untested, assumptions, and residual risks? | Concluding "secure" from a single successful happy-path test |

**Example of evidence strength:** A slide saying "service A cannot access service B's data" only shows intent. Permission-restricting configurations confirm the mechanism was defined. Test results using service A's actual identity trying to read B's data and receiving proper denials provide stronger evidence of **behavior at test time**. Finally, deployment config controls and change monitoring sustain confidence over time.

## 4. Building a Traceability Chain from Risk to Decision

An evidence-backed secure design decision should start from **assets and data flows**, rather than starting with technology names. Practical traceability chain:

```mermaid
flowchart TD
    A["Assets and protection goals"] --> B["Data flows, trust boundaries"]
    B --> C["Threats and risks"]
    C --> D["Security principles and requirements"]
    D --> E["Architectural decision and alternatives"]
    E --> F["Controls and enforcement points"]
    F --> G["Evidence: reviews, tests, configs"]
    G --> H{"Acceptance criteria met?"}
    H -- "Not met" --> E
    H -- "Met within scope" --> I["Record residual risks and monitor changes"]
```

For each requirement, record at a minimum:

- **Risk source:** who can abuse what, and what is the consequence?
- **Control point:** at which layer is the decision enforced, before or after which trust boundary?
- **Acceptance conditions:** which behaviors must succeed, which must be denied, and how are system errors handled?
- **Verification method:** which test cases, configurations, source code, or measurements does the verifier use?
- **Owner and point in time:** who is accountable, which version was assessed, and which events force re-evaluation?

One requirement may need multiple controls and multiple kinds of evidence. Conversely, one control such as API authorization checks can support multiple requirements. That is why a traceability matrix is needed instead of treating a list of technologies as enough.

## 5. Evidence Across Each Stage of the Design Lifecycle

### 5.1. Before Writing Code: Evidence of Decision Soundness

At the design stage, **test results from a finished system usually do not exist yet**. Still, the soundness of an approach can be checked using:

| Artifact | What It Helps Verify | Limitations |
|---|---|---|
| **Data Flow Diagram (DFD)** with trust boundaries | Where data enters from less trusted zones; which components data traverses | Does not prove source code obeys the diagram |
| **Threat model** | Whether assets, actors, abuse scenarios, and attack paths are identified | Can miss scenarios or rest on flawed assumptions |
| **Security requirements list** | Whether risks are translated into verifiable mandatory outcomes | Does not yet confirm implementation meets requirements |
| **ADR / architecture decision record** | Why a solution was chosen, alternatives, trade-offs, and residual risks | Evidence of decision, not operational effectiveness |
| **Design review with notes and conclusions** | Whether assumptions and weaknesses were examined by appropriate reviewers | Requires tracking remediation of identified issues |
| **Security test plan** | Defines which tests will be used to accept the design | Does not yet produce empirical results |

Before approving a design, you can require **evidence that risks were analyzed and have verification plans**, while clearly flagging conclusions still awaiting implementation or testing.

### 5.2. During Development and Testing: Evidence of Realization

Once a runnable version exists, add implementation-level evidence:

- **Code reviews and data-flow inspection:** controls are invoked at the right points; no bypass paths; never trust client-supplied info directly when authorizing.
- **Unit/integration/end-to-end tests:** allowed scenarios, denied scenarios, anomalous inputs, dependency failures; tests linked to specific requirements.
- **Live configuration checks:** service account permissions, network policies, TLS, storage store permissions, and default modes.
- **Targeted security testing:** testing unauthorized access, token abuse, tampering with resource IDs, accessing admin interfaces, and high-risk flows.
- **Build and deployment evidence:** code version, configuration, and environment producing the results; avoid equating staging test results with production.

Source code or dependency scanning can find certain bug categories, yet it does not replace business logic and object-level authorization testing.

### 5.3. Post-Deployment: Evidence of Operational State

Decisions must continue to be verified whenever configurations, permissions, and processing flows change. Useful evidence includes:

- Inspection results of active infrastructure policies, service account permission scopes, and exposed endpoint status.
- Audit logs of denied access, permission-change events, and anomaly alerts (collected without exposing secrets).
- Periodic test results for critical security behaviors and configuration **drift** checks.
- Incident records, post-incident lessons, and verified remediation actions.

**Absence of errors in logs does not mean attacks are impossible.** Logs reflect only events designed to be recorded and may suffer from coverage gaps, event loss, or alert-rule issues.

## 6. End-to-End Scenario: Multi-Tenant Document Export

Suppose a SaaS app lets employees of each business export reports containing sensitive data. Users submit an export request; the API enqueues a job; a worker writes the file to object storage; the user retrieves the download path via the API.

### 6.1. Assets, Actors, and Trust Boundaries

Primary assets are **report contents**, **user identities**, **access permissions**, and **download paths**. Actors may be legitimate users attempting to view another tenant's report, an attacker capturing a download link, or an internal service granted overly broad privileges.

```mermaid
flowchart LR
    U["Client / browser"] -->|"Export request, token"| API["Public API"]
    API -->|"Context-bound job"| Q["Queue"]
    Q --> W["Export worker"]
    W --> DB[("Database")]
    W --> OBJ[("Private object storage")]
    U -->|"Download request"| API
    API -->|"Check current permissions"| OBJ
```

Notable boundaries:

1. **Client → API:** clients can alter `reportId`, `tenantId`, and request parameters. The API must verify identity and permissions on the actual resource.
2. **API → queue → worker:** job data is not trustworthy merely because it sits in a queue. The worker must validate context and use only required permissions.
3. **Worker → data and storage:** the worker must restrict datasets by tenant and never create public files unintentionally.
4. **Client → download path:** exported resources must enforce download authorization; shared links or download tokens carry leakage risks.

These points show why **API input validation alone is insufficient** to claim the entire report export workflow is secure.

### 6.2. Risk – Decision – Evidence Matrix

The IDs below are illustrative only; these are **not tested results** from a real system.

| Risk ID | Threat / Risk | Principles | Design Decision | Evidence Needed for Acceptance |
|---|---|---|---|---|
| T1 | Alter `reportId` to export another tenant's report | Least privilege, complete mediation | Verify permission per report before creating job; worker fetches data within verified tenant scope | Threat model, requirement mapping, cross-tenant export tests across all endpoints |
| T2 | Worker receives tampered job or forged tenant context | Secure by default, defense in depth | Authenticate job source/format, cross-check trusted context, give worker only sufficient permissions | Trust boundary review, forged/wrong-tenant job tests, IAM inspection |
| T3 | Object storage permits downloading files without authorization | Minimize attack surface, least privilege | Private storage; download through permission checkpoint and/or short-lived scoped URLs | Bucket policy check, anonymous access tests, cross-tenant download tests |
| T4 | Authorization service times out yet API still exports | Fail securely | Deny operation when no valid allow decision exists | Timeout/error fault-injection tests; verify no job created or data leaked |
| T5 | Outer protective layer is bypassed | Defense in depth | API permission checks plus data/storage limits on worker | Test alternate access routes, check service account permissions and network policies |
| T6 | Unable to detect or trace unauthorized export requests | Accountability, defense in depth | Structured audits for export/download requests and denials; minimize sensitive data in logs | Audit event review, trace test cases, verify log read-permission protections |

For **presigned URLs**, the URL normally acts as a **bearer capability**: anyone holding a valid URL can use it within its lifetime and scope. Shortening lifetimes, narrowing permissions, and controlling where URLs appear reduce risk, yet **do not automatically guarantee immediate revocation of an already-issued URL**. The design must document the revocation model and require re-checking permissions if business rules demand instant revocation.

### 6.3. Writing Requirements and Acceptance Criteria Before Picking Tech

| Requirement | Verification Criteria | Expected Evidence |
|---|---|---|
| **R1 — Tenant data isolation:** cannot obtain report contents outside caller's permitted scope | User A cannot export/download report B, even knowing job or object IDs | Negative cross-tenant tests across API, jobs, file downloads |
| **R2 — Default deny:** missing or failing permission verification produces no new rights | Invalid tokens, indeterminate permissions, policy timeouts are all denied | Dependency-failure tests; confirm no job created and no data returned |
| **R3 — Minimize attack surface:** exported files are never exposed outside permitted channels | Anonymous access or unauthorized direct storage access must fail | Storage config checks and direct-access tests |
| **R4 — Least privilege:** worker reads only data to export and writes only authorized storage scope | Worker identity cannot read datasets or write buckets outside scope | IAM/data policy checks and privilege-exceeding tests |
| **R5 — Traceability:** export requests, denials, and sensitive downloads produce proper audit events | Can trace subject, action, resource, outcome without logging tokens/report contents | Match audit events to test cases, review log contents |

An architecture can satisfy R1 through several mechanisms: API authorization checks, data-layer authorization policies, or both. The decision should state **why this combination was chosen** based on threats, cost, complexity, operability, and impact when a component fails.

### 6.4. Example Test Suite for Permitted and Denied Behavior

```gherkin
Feature: Tenant-scoped report export and download authorization

Scenario: Permitted report export
  Given user A belongs to tenant A and has permission to export report X
  When A requests to export report X
  Then the API accepts creating a job with valid permission context
  And the worker reads only data within the permitted scope

Scenario: Deny cross-tenant export
  Given user A has no permission on report Y of tenant B
  When A submits an export request for report Y even knowing its valid ID
  Then the API denies the request without returning Y's data
  And creates no export job for report Y for A

Scenario: Handle authorization check failure
  Given the authorization service does not respond within the timeout
  When A requests to export a sensitive report
  Then the API does not automatically allow the request
  And issues no download link or generates no file for this request

Scenario: Cannot download someone else's file
  Given report Y has been exported for a user belonging to tenant B
  When A tries to download Y via job ID or the download API path
  Then the system denies the request and returns no file contents
```

These scenarios become **evidence** only after execution on a defined version and environment with observable results. Besides the API download path, direct storage channels must also be tested if the architecture exposes any.

### 6.5. What Evidence Is Strong Enough to Approve This Design?

| Milestone | Evidence Needed Ready | What Can Be Concluded? |
|---|---|---|
| **Pre-development** | DFD, threat model T1–T6, R1–R5, control-selection ADR, test plan | Approach has rationale and concrete verification plan; risks identified within analyzed scope |
| **Pre-merge** | Object-level permission reviews, tenant A/B test cases, policy failure tests, export/download path checks | Tested build satisfies covered scenarios in the test environment |
| **Pre-deployment** | Actual IAM/storage/network configs in deploy package, target-environment verification results, residual risk assessment | Grounded basis to deploy within assessed scope and conditions |
| **Post-deployment** | Permission/config drift checks, audits, periodic test results, and response to changes | Assumptions and key controls stay monitored; does not imply immunity to new bugs |

If testing in target infrastructure is not yet possible, record **missing evidence** and conditions required before enabling the feature for real data, rather than using design docs in place of empirical results.

## 7. Documenting Decisions with an Architecture Decision Record (ADR)

An ADR is a brief record helping others understand the **context, choice, rationale, trade-offs, and consequences** of an architectural decision. For secure design, an ADR should add links to threats, requirements, controls, and verification results. A suitable template:

```markdown
# ADR-SEC-XX: [Decision Title]

Status: Proposed / Accepted / Superseded
Owner: [accountable team]
Date and version: [date, commit/build, environment if applicable]

## Context and Risks
- Assets, data flows, trust boundaries:
- Threat IDs, key assumptions, consequences if exploited:

## Security Requirements
- Requirement IDs and acceptance criteria:

## Decision
- Selected option and control enforcement points:
- Default behavior and failure behavior:

## Alternatives and Trade-offs
- Options A/B, reasons for acceptance or rejection:
- Impact on cost, complexity, performance, operations:

## Evidence and Verification Level
- Threat model / diagram documents:
- Test IDs, results, version, environment, artifact links:
- Live configs/policies verified:
- Items lacking evidence and verification plan:

## Residual Risks and Re-review Conditions
- Remaining risks, acceptor, and expiration if applicable:
- Events triggering re-review (permissions, flows, infra, data):
```

**Example filled-in decision section (illustrative):**

> **Decision:** All document export job-creation operations must pass through an API that authenticates and authorizes on the resource; the worker runs under an identity that only reads permitted data and writes only to private storage. Create no job if permission verification context is missing.
>
> **Rationale:** Reduces cross-tenant access risk via `reportId` or forged jobs; limits consequences if one layer is bypassed.
>
> **Trade-offs:** Increases permission check counts and operational complexity; requires testing dependency failures and async context consistency.
>
> **Design evidence:** Reviewed DFD, threats T1–T6, requirements R1–R5, planned IAM diagram.
>
> **Pending evidence:** Cross-tenant test results, policy timeout tests, storage config verification, and worker identity permissions in target environment.
>
> **Residual risk:** Permissions may change after job creation; must define re-check timing and how download access is revoked.

The last point is crucial: **permissions at job-creation time are not necessarily still valid at file-download time**. The decision record must state the re-checking strategy, file lifespan, URL expiration, and how mid-flight revocation is handled.

## 8. Evaluating Evidence During a Security Architecture Review

Reviewers should split questions into three groups: **did we identify the right problem**, **does the decision protect against it**, and **is there enough evidence to trust the conclusion**.

### 8.1. Questions on Threat Modeling and Trust Boundaries

- Which data or privileges create severe consequences if leaked or abused?
- Are entry points from the Internet, partners, internal services, queues, object storage, and admin UIs represented?
- Does any component blindly trust `userId`, `tenantId`, roles, or tokens supplied by less trusted sources?
- Are failure flows, async processing, background tasks, and access paths outside the main API considered?
- Do key assumptions have an owner confirming them or a test plan?

### 8.2. Questions on Decision Quality

- Does the decision enforce **least privilege** with concrete limits for users and service accounts?
- Is **default deny** consistent when configs are missing, permissions are absent, or policy services fail?
- Is there **defense in depth** across appropriate independent layers, rather than repeating the same easily bypassed check?
- Are there interfaces, ports, debug endpoints, network permissions, or accounts broader than needed?
- Were alternatives compared and rationale, costs, and residual risks recorded?

### 8.3. Questions on Evidence

- Does every requirement have a named test case or verification method?
- Are there sufficient negative tests: unpermitted, wrong tenant, forged inputs, timeouts, indeterminate states?
- Is there evidence of **controls being applied** in target deployment configs, beyond merely having check branches in code?
- Are results tied to version, configuration, timestamp, environment, and generating source?
- Does the review conclusion state untested areas, accountable owners, and review dates?

A good review produces **actionable decisions**: approve within the evidenced scope; require additional tests; revise the architecture; or accept residual risk via an authorized process. Never turn review outcomes into an unconditional "secure" stamp.

## 9. Mistakes When Using Evidence

| Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| "WAF installed, so the API is secure" | A WAF does not fix business authorization flaws | Link controls to threats and test permissions per resource |
| "We have a diagram, security is proven" | Diagrams reflect intent; implementation can diverge | Compare diagrams against configs/code and test real flows |
| "Green pipeline means all risks handled" | Test suites can miss attack scenarios | Cross-check tests against threat list, requirements, and negative tests |
| "We have MFA, so admin rights are right" | MFA verifies users more strongly but does not limit privilege scope | Audit roles, permitted actions, and grant/revocation lifecycles |
| "No alerts means no attacks" | Logs or detection rules may not cover the scenario | Review event sources, test alerts, and check for gaps |
| "Evidence from the previous release is still enough" | Code, IAM, flows, and threat models may have changed | Tie results to versions, set revalidation triggers |
| "One person approved, so all risks are resolved" | Approval must be grounded in scope, evidence, and proper authority | Record conclusions, residual risks, owners, and review dates |

## 10. Compact Traceability Matrix Template for Immediate Use

This is an **illustrative template**; outcome columns must be populated from real verification.

| Threat | Requirement | Decision / Control | Design Evidence | Implementation Evidence | Outcome / Gaps |
|---|---|---|---|---|---|
| T1: cross-tenant read | R1: export/download only in scope | Object-level permission check, tenant filter | DFD, ADR, authorization review | A→B tests across API/job/download | Not run yet: test results needed |
| T2: forged job | R1, R4 | Source-controlled queue; least-privilege worker IAM | Threat model, service permission table | Wrong-context job tests, IAM-exceeding tests | Not run yet: tests and config needed |
| T3: file leak | R3: private storage | Deny-public policy, download checkpoint | Download flow diagram and URL decision | Bucket policy check, anonymous tests | Not run yet: environment check needed |
| T4: policy timeout | R2: failures must deny | Fail securely at API, create no job | Fallback ADR | Fault injection, queue reconciliation | Not run yet: timeout tests needed |
| T5: outer layer bypassed | R1, R3, R4 | Layered permission checks, restricted IAM and storage paths | Trust boundary diagram and defense-in-depth decision | Alternate access tests, IAM review | Not run yet: direct-access tests needed |
| T6: lost traceability | R5: audit right events | Structured audits and data minimization | Event catalog and data policy | Audit/log tests, log read-access checks | Not run yet: event reconciliation needed |

In practice, assign stable IDs to each threat, requirement, control, and test case. Store links to actual evidence and related releases; never mark status **PASS** without results. If a requirement lacks evidence, mark it clearly as **unverified** so risk can be assessed accurately.

## 11. When Must Evidence Be Updated?

Evidence is valid only within **the scope of evaluated assumptions and conditions**. Re-verify when:

- Adding endpoints, export features, webhooks, batch jobs, or new data access paths.
- Changing service identities, permission groups, auth/authorization mechanisms, IAM policies, or tenant models.
- Changing network architecture, API gateways, storage locations, queues, secret managers, or service providers.
- Changing data types, sensitivity, target users, or compliance obligations.
- Discovering vulnerabilities, incidents, failing tests, or invalidated prior assumptions.

On each re-evaluation, you do not always need to repeat the entire process. Identify **the affected threats, requirements, and controls**, then rerun corresponding checks; add evidence when changes introduce new trust boundaries or attack scenarios.

## 12. Short Practice Exercise

An admin system has an endpoint `POST /users/{id}/grant-role`. The system uses SSO and has a WAF, yet any logged-in user can call the role-granting endpoint. Answer:

1. What evidence is missing from the claim "SSO and WAF are enabled, so role granting is secure"?
2. Which secure design principles are violated? Where does the trust boundary lie?
3. Write one testable requirement and propose supporting controls.
4. Name at least three test cases and one piece of evidence to gather from configuration or operations.

**Suggested solution:**

- SSO proves identity per the implemented mechanism, and WAF protects certain traffic patterns; neither proves **role-granting authorization** is controlled.
- Relevant principles include **least privilege**, **complete mediation**, and **secure by default**. The critical trust boundary is when a user request enters an API capable of modifying privileges.
- Sample requirement: "Only authorized administrators may grant roles within their permitted scope; all other requests must be denied and appropriately audited." Controls may include server-side action and object permission checks, limiting who can grant sensitive roles, and verifying permissions on every call.
- Tests: regular users denied; admins can grant only roles within scope; cannot self-grant privileges exceeding current rights; denied when policy service fails. Additional evidence: review deployed IAM/role-mapping policies and cross-check audit events for role-granting operations.

## 13. Conclusion for Design Practice

To defend a secure design decision, build a **traceable reasoning and evidence chain**:

**Assets → trust boundaries → threats → security requirements → principles and architectural decisions → controls → verification checks → outcomes and residual risks.**

Before deployment, evidence confirms that decisions have clear rationale, scope, and test plans. Once code, configurations, and runtime environments exist, empirical evidence demonstrates requirement compliance within tested bounds. As architecture evolves, traceability and re-evaluation keep **least privilege**, **secure by default**, **defense in depth**, and **fail securely** meaningful in the real system.
