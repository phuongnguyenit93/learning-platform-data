# Security Design Review Objectives: Evaluating Design to Establish a Basis for Security Assurance

## 1. Why Is Security Review Needed Right at the Design Stage?

Suppose a learning platform provides an API for viewing exam scores across multiple organizations. The development team has added OAuth 2.0/OIDC login, uses HTTPS, and plans to run SAST before every release. However, in the architecture diagram, the exam score query service directly takes the `resultId` sent by the browser and queries the database without checking which tenant the resource belongs to. Even though authentication, encryption, and source code scanning mechanisms work properly, the architecture can still allow a user from organization A to read results from organization B.

If this flaw is discovered after services, APIs, caches, and reports have already been deployed, the cost of remediation can be high: the authorization model, programming interfaces, queries, test data, and deployment configurations must all be reworked. **Security design review** helps identify and address unsuitable design decisions **before they become hard-to-change system behaviors**.

**Security design review** is a structured examination of a system design or an architectural change to determine whether:

- Security objectives and requirements are appropriate for the assets, context, and risks.
- The architecture accurately identifies trust boundaries, actors, data flows, and attack paths.
- The proposed security controls are capable of controlling material risk scenarios.
- Execution responsibilities, assumptions, limitations, open unknowns, and residual risks have been documented.
- Sufficient criteria and verification methods exist to confirm the design after implementation.

Within the **Security design review** chapter of the **SECURITY_SECURITY_ASSURANCE** module, design review serves as one link in a continuous security assurance program: from risks, requirements, and controls to assurance arguments, test evidence, audits, finding remediation, and re-evaluation when the system changes.

### Learning Objectives

After this lesson, you will be able to:

1. State the objectives of a security design review in the form of concrete, evaluable outcomes.
2. Distinguish design review from threat modeling, code review, penetration testing, and auditing.
3. Define the scope, inputs, and questions to answer when evaluating an architecture.
4. Connect assets, risks, security requirements, control design, and a verification plan.
5. Evaluate the design of a multi-tenant Java/Spring Boot platform using traceable evidence.
6. Recognize when a review is ready for a conclusion, requires additional information, or must escalate a risk to an authorized decision-maker.

## 2. What Outcomes Does Design Review Aim to Achieve?

A meeting with many technical comments is not necessarily an effective design review. The required outcome is **a reasoned, bounded conclusion on how well the design meets the defined security objectives**, along with a list of actions required before or after implementation.

The objectives can be divided into seven groups:

| Objective Group | Core Question | Expected Outcome |
|---|---|---|
| **G1. Understand context and assets accurately** | Which assets are protected, against what events, within what scope? | Asset inventory, data classification, scope, assumptions |
| **G2. Identify risks and trust boundaries** | Have the critical attack paths, actors, and boundaries been examined? | Data flow diagram, threat scenarios, risk register |
| **G3. Evaluate security requirements** | Are the requirements clear enough to design and test against? | Traceable requirements and acceptance criteria |
| **G4. Assess the architecture's risk reduction capability** | Are controls placed at the right locations, with defense-in-depth and no bypass paths? | Architecture decisions, control mapping, design findings |
| **G5. Verify safe operability** | When the system fails, changes, or is attacked, does it remain under control? | Failure handling, logging, recovery, and governance plans |
| **G6. Establish a basis for security assurance** | What evidence can prove the controls will operate effectively? | Claims, verification plan, test criteria, and owners |
| **G7. Support decisions and reduce rework** | What must be fixed, who does it, and when is the next step approved? | Findings, treatment options, residual risk, review decision |

These objective groups are interconnected. For example, if you do not identify which services sensitive data passes through (G1), you cannot draw complete trust boundaries (G2), select the right controls (G4), or design meaningful tests (G6).

### Outputs Must Serve Decision-Making

A security design review succeeds when participants can answer:

> For the design version and scope under evaluation, to what extent have material risks been identified and addressed with suitable requirements/controls? Which assumptions remain unverified, which findings must be resolved, what evidence must be collected after implementation, and who holds the authority to decide the next step?

A review conclusion is **an evaluation of a design at a specific point in time and within a defined scope**, not a certification that deployed software is secure.

## 3. Objective G1: Accurately Understand the System and Assets to Protect

A security design cannot be evaluated merely by technology names. Two services both using Spring Boot and PostgreSQL can carry vastly different risk levels if one holds public documentation and the other manages exam results or payment data.

Reviewers must clarify:

1. **Business purpose:** which users and activities does the system serve?
2. **Assets:** personal data, exam scores, administrative accounts, secrets, tokens, encryption keys, service continuity.
3. **Security objectives:** *confidentiality*, *integrity*, *availability*, accountability, and privacy where applicable.
4. **Actors:** learners, instructors, administrators, customer support, workloads, vendors, attackers.
5. **Data lifecycle:** collection, transmission, processing, storage, retrieval, sharing, backup, and deletion.
6. **Environment:** Internet, cloud, internal network, CI/CD, development environments, production, and third-party services.
7. **Scope:** which services and flows are reviewed, which flows are excluded, and why.

### Example: Asset Classification

| Asset | Properties to Protect | What Could Cause Harm? |
|---|---|---|
| Exam results | Confidentiality, integrity, traceability | Cross-tenant score leakage; unauthorized grade modification |
| User accounts and privileges | Authentication, authorization, integrity | Compromise of instructor privileges or administrative accounts |
| Integration tokens and secrets | Confidentiality, validity, and privilege scoping | Exposure of tokens accessing partner data or APIs |
| Exam delivery service | Availability, recoverability | Outage during exam windows, loss of submission data |
| Audit events | Integrity, traceability, privacy | Inability to investigate unauthorized access or tampering |

**G1 success criterion:** the reviewer has sufficient context to explain the consequences of a design decision for specific assets and users; out-of-scope parts are transparently documented.

## 4. Objective G2: Clarify Trust Boundaries and Attack Scenarios

A **trust boundary** appears when information, privileges, or requests cross from a zone with one set of security assumptions to another. This can be browser to API, API to database, service to vendor, or workloads across tenants.

When a design crosses a trust boundary, reviewers must know:

- What can the sending party be trusted with, and what can it not be trusted with?
- Which identity is verified, where, and could it be spoofed via headers/parameters?
- Where is input data validated for format, permissions, and sensitivity?
- Could any information or functionality bypass authorization through an alternate path?
- When a service or authorization system is unavailable, how does the system permit, deny, or restrict actions?
- Do logs help detect improper access without exposing sensitive data?

### Illustrative Data Flow Diagram

```mermaid
flowchart LR
    U["Learner / Instructor"] -->|HTTPS, token| GW["API Gateway"]
    GW -->|Preliminarily verified identity| API["Result Service"]
    API -->|Query by tenant and object| DB[("Database")]
    API -->|Generate report| EXP["Export Worker"]
    EXP -->|Write file| OBJ[("Object Storage")]
    IDP["Identity Provider"] -->|JWKS / token metadata| GW
    IDP -->|Policy/identity signals| API
    API -->|Audit event| LOG["Audit / SIEM"]
    EXP -->|Audit event| LOG
```

This diagram prompts key questions: who is allowed to invoke `Export Worker`? Does the worker receive the tenant from a trustworthy source? Are file names in object storage predictable? Does the file download path check permissions or rely solely on the URL? Can internal APIs bypass the gateway? Do service tokens have appropriate audiences and scopes?

Those questions are **hypotheses to evaluate**, not conclusions that the system is vulnerable. The review should rely on the design, API contracts, network diagrams, policies, and explanations from owners.

### Relationship with Threat Modeling

Threat modeling can be a central activity within security design review, but it is not synonymous with the entire design review. Threat modeling focuses on actors, attack scenarios, and exploitation conditions. Design review also examines how the architecture handles requirements, divides responsibilities, ensures operability, verifies controls, and makes design decisions.

**G2 success criterion:** data flow and boundary diagrams exist with sufficient detail for the review scope, and material risk scenarios are described with actors, assumed weaknesses, assets, and consequences.

## 5. Objective G3: Translate Risks into Verifiable Security Requirements

Vague requirements like "must have good security" do not help reviewers decide whether a design passes. It is necessary to specify **the subject, resource, action, conditions, expected behavior, and verification method**.

| Risk Scenario | Design Requirement | Illustrative Acceptance Criteria |
|---|---|---|
| Tenant A user accesses tenant B exam scores | Every read/modify/export flow must verify tenant and object permissions in the backend | Cross-tenant requests return no data and create no unauthorized exports |
| Token is used against the wrong service | Every API must verify token issuer, audience, signature, and expiry | Tokens with wrong audience/issuer or expired tokens are rejected |
| Uploaded data contains malicious input | Parsers must run with least privilege, resource limits, and safe error handling for malformed input | Anomalous input cannot escalate privileges or exceed defined resource bounds |
| Secret exposed via build | Secrets must not be hardcoded; CI permissions must be scoped and rotation procedures must exist | No valid secrets in repos/artifacts; build permissions are reviewed |
| System loses database during exam window | Approved backup, recovery plan, and RTO/RPO targets must exist | Recovery drill meets criteria under tested conditions |
| Unauthorized grade tampering cannot be investigated | Log audit events containing subject, action, object, result, and correlation ID | Changes are traceable without logging tokens/secrets |

### Distinguishing Three Levels of Statements

**Objective:** exam score data is isolated between tenants.

**Requirement:** every access path must verify identity, object-level permission, and tenant before reading/modifying data.

**Design decision:** the service enforces authorization via policy based on an authenticated principal; the repository queries with a tenant predicate; the export worker receives validated jobs and enforces permission checks at the appropriate boundary.

An objective states a desired state, a requirement states what must be satisfied, and a design decision explains the intended solution. During review, avoid using a technology choice such as "an API gateway is used" as a substitute for proving authorization requirements.

**G3 success criterion:** priority risks have requirements clear enough to derive tests, reviews, or operational evidence; requirements have owners and trace to architectural decisions.

## 6. Objective G4: Verify the Architecture Has Appropriate Security Controls

This objective is not simply asking "are HTTPS/MFA enabled?". Reviewers must determine whether controls **are placed at the right boundaries, cover all access paths, cannot be bypassed, and do not rely on weak assumptions**.

### 6.1. Architectural Question Groups to Evaluate

| Design Area | Review Questions | Related Control or Design Examples |
|---|---|---|
| **Identity & authentication** | Where do user/workload identities come from, and how are tokens/certificates verified? | OIDC validation, workload identity, mTLS where appropriate |
| **Authorization** | Who can do what, on which object, under what conditions, and where is it checked? | RBAC/ABAC, object-level authorization, deny by default |
| **Tenant isolation** | Can any data path, cache, job, or export mix tenants? | Tenant scope in service/query/storage, authorization tests |
| **Input/output security** | Which parsers, templates, or queries handle untrusted data? | Validation, parameterized queries, encoding, sandboxing |
| **Data protection** | How is data classified and encrypted, and who manages keys? | TLS, encryption at rest, KMS, retention |
| **Session/token lifecycle** | What happens if a token is exposed, revoked, expired, or permissions change? | Token TTL, revocation, step-up for sensitive actions |
| **Service-to-service** | Do internal services trust each other excessively? | Workload identity, scoped credentials, service policy |
| **Dependency/supply chain** | Do plugins, libraries, and images have clear provenance and controls? | Version constraints, SBOM, provenance, CI isolation |
| **Logging/monitoring** | Are incidents detectable and traceable, and are logs protected? | Security events, SIEM, correlation ID, log access control |
| **Availability/resilience** | When components fail or overload, how does the system maintain safety? | Timeouts, rate limits, fail-safe behavior, backup/restore |
| **Deployment/operations** | Do production configurations preserve security assumptions? | IaC review, secrets management, config drift checks |

The list above is a prompting framework to raise questions. Depending on the system, the review should focus on high-impact areas; not every project requires the same set of controls or depth of assessment.

### 6.2. Defense in Depth and Bypasses

Example of tenant permission checks:

- The gateway validates the token, but may not know which `resultId` the subject is allowed to view.
- The service must check permissions for the object and tenant.
- Queries or data stores can be further constrained by tenant scope or appropriate data isolation mechanisms.
- Export workers, queues, batch jobs, caches, and object storage must maintain equivalent rules.

If all requests pass through the API gateway but services or background jobs still have direct access paths, a single check at the gateway is insufficient. The review must expose **execution paths outside the main flow**.

### 6.3. The Nature of Trade-Offs

No architecture optimizes every goal absolutely. The review must record the rationale behind choices, for example:

- Short-lived tokens reduce the abuse window but increase refresh frequency.
- A centralized policy engine improves consistency but requires handling downtime, caching, and latency.
- Separate databases per tenant increase isolation but raise operational costs.
- Detailed logs aid investigation but can introduce data exposure risks or exceed storage limits.
- Fail-closed protects sensitive access but can impact availability.

A trade-off is acceptable when the choice, residual risk, decision rationale, and operating conditions are explicitly documented. The review team should not describe a control as "secure" if the conditions required for it to work remain unverified.

**G4 success criterion:** each material design risk has a specified control or treatment plan; bypass paths and dependencies are evaluated; architectural decisions and trade-offs are recorded.

## 7. Objective G5: Ensure the Design Operates Safely When Conditions Change

A design may look fine on a "happy path" diagram yet fail when the identity provider loses connectivity, a queue delivers duplicate jobs, a token is revoked, a cache goes stale, or a dependency changes.

Reviewers should assess these scenarios:

1. **Failure mode:** when a service or identity source is unavailable, are sensitive operations unintentionally permitted?
2. **Timeout, retry, and idempotency:** can retries create duplicate actions that corrupt data or expand privilege scope?
3. **Revocation:** when an account/role is revoked, how long do old permissions persist in tokens/caches/workers?
4. **Configuration drift:** are changes to policies, service meshes, or bucket ACLs checked and alerted on?
5. **Recovery:** do backups and restoration procedures preserve authorization, encryption, and integrity?
6. **Secret/key rotation:** can credentials be revoked or rotated without severe disruption?
7. **Monitoring:** where are critical events recorded, who responds, and under what procedure?
8. **Change management:** what conditions trigger a re-review as the system expands?

### Example: Asynchronous Export

An API might check permissions when the user creates a job, but the worker only executes 30 minutes later. If the instructor's permissions were revoked in the meantime, the design must determine **whether permissions are re-evaluated at execution time or at download time**. No single policy fits all business workflows, but a design decision must be justified by risk, validity windows, and verification criteria.

**G5 success criterion:** failure handling, recovery, privilege revocation, and state-change handling are described for critical flows, with corresponding owners and testing or monitoring plans.

## 8. Objective G6: Clarify How the Design Will Be Proven to Work Properly

This is the direct link between security design review and **security assurance**. A design can be sound on paper while implementation is flawed, production configuration differs from expectations, or testing misses high-risk paths. Therefore, the review must define **assurance claims** and evidence-collection methods right at design time.

### 8.1. From Risk to Claim and Evidence

| Component | Example in the Learning Platform |
|---|---|
| **Risk R-01** | Tenant A user reads tenant B results via API or export |
| **Security objective** | Isolate academic data across tenants |
| **Requirement REQ-01** | Every result access path checks identity, tenant, and object permission |
| **Design control CTRL-01** | Service-level authorization; tenant scope in queries; permission checks in export |
| **Design claim CLM-D01** | The design identifies all authorization check points for read/export flows within the review scope |
| **Design evidence EV-D01** | DFD, access matrix, ADR, endpoint-to-control mapping table, review minutes |
| **Implementation claim CLM-I01** | Release R denies cross-tenant requests across all inventoried access paths |
| **Implementation evidence EV-I01** | Code review, integration tests, export tests, build and deployment configs |
| **Residual risk/decision** | Uncovered paths are explicitly recorded with owners and treatment decisions |

Key point: **design evidence demonstrates design adequacy within the review scope; implementation evidence is what proves actual behavior**. A design approval must never be used as a substitute for testing results or deployment checks.

### 8.2. Review Criteria Must Be Testable

**Vague criterion:** "The architecture follows best practices."

**Testable criterion:** "Every data read/modify/export API in the inventory must map to an enforcement point; principal and tenant must originate from a verified source; the model must specify handling for expired tokens, service failures, or delayed workers; negative tests must exist for each path type."

Review conclusions must document both what has been confirmed and what has not. If an inventory is missing an endpoint, coverage can be marked **INCOMPLETE** rather than assuming an overview diagram covers every access path.

### 8.3. Evidence Quality

A useful evidence set must satisfy:

| Criterion | How to Evaluate |
|---|---|
| **Relevance** | Evidence directly supports the risk/control/claim being proven |
| **Completeness** | Covers the data flows, roles, trust boundaries, and changes in scope |
| **Correctness** | Well-founded and reflects the actual design without false assumptions |
| **Freshness** | Tied to the latest design version and recent changes |
| **Provenance** | Includes author/reviewer, timestamp, source, and version |
| **Integrity** | Has change history or reconciliation mechanisms to prevent uncontrolled edits |
| **Reviewability** | Others can trace the claim, rationale, and supporting evidence |
| **Independence** | Level of independent challenge/verification commensurate with risk |

**G6 success criterion:** concrete claims and a verification plan exist for critical controls; it is clear who creates, who reviews, in which environment checks run, and where evidence will be stored.

## 9. Objective G7: Support Decisions Before Committing to Implementation or Release

Design review must lead to actionable decisions. Typical outcomes include:

| Review Outcome | Meaning | Next Action |
|---|---|---|
| **Accepted within scope** | Design meets review criteria within documented scope and assumptions | Implement and execute the verification plan |
| **Accepted with actions/conditions** | Controlled gaps exist or additions are needed before a defined milestone | Assign owner, deadline, and conditions to prove |
| **Changes required** | Architectural risks or unmet requirements exist | Revise design and re-review affected parts |
| **Insufficient information** | Missing diagrams, risk assessment, or critical information | Provide missing inputs; withhold conclusion on unclear areas |
| **Escalated risk decision** | Risk exceeds review group authority or risk appetite | Escalate to risk owner or authorized authority for decision |

These statuses are management examples, not a mandatory labeling scheme. What matters is **never using an "approved" status to hide unfulfilled conditions**.

### Do Security Reviewers Accept Risk on Their Own?

Reviewers can advise, assess adequacy, and make recommendations; **the authority to accept residual risk** must be clearly assigned by the organization to a risk owner or delegated authority. Acceptance decisions must record the scenario, impact level, compensating controls, rationale, expiration, and re-evaluation triggers.

If a design relies on a control that does not yet exist or has not been verified, the status should reflect **planned** controls and **evidence limitations**. A design review cannot automatically turn residual risk into "low" solely through a documented proposal.

**G7 success criterion:** every significant finding has an owner, priority, deadline, action, and closure condition; decisions are recorded by the appropriate authority.

## 10. How Does Design Review Differ from Threat Modeling, Code Review, Testing, and Auditing?

| Activity | Primary Question | Subject | Output |
|---|---|---|---|
| **Security design review** | Is the design suitable for the security objectives and risks in scope? | Architecture, data flows, interfaces, policies, design decisions | Findings, ADR, control mapping, verification plan |
| **Threat modeling** | Through which scenarios can actors cause harm? | Assets, trust boundaries, attack surface, assumptions | Threat scenarios, risk prioritization, mitigation ideas |
| **Code review** | Does the implementation match requirements and stay safe in specific changes? | Source code, diffs, tests, and related configs | Review comments, approvals, defects, code evidence |
| **Security testing** | Does the running system/build behavior meet defined criteria? | Running program, APIs, pipelines, images, environments | Test results, scan reports, findings, retests |
| **Penetration testing** | Are there practical attack paths within test scope and conditions? | Deployed system or test environment | Exploitation scenarios, impact, recommendations |
| **Independent audit/assurance** | Are processes and controls designed, implemented, and operated to criteria? | Records and execution samples | Independent conclusions, findings, improvement actions |

These activities complement one another. Threat modeling is often integrated into design review; code review and testing subsequently verify design decisions. Auditing can examine the evidence and quality of the entire chain.

**Example:** design review requires the export worker to enforce tenant checks; code review verifies the check exists; integration tests prove unauthorized requests are denied; auditing reconciles evidence against policies and the running release. Each activity answers a different part of the assurance question.

## 11. When Should a Security Design Review Be Performed?

Reviews are most valuable when the architecture can still be changed at reasonable cost, and must be repeated when security assumptions are affected.

| Timing / Trigger | Reason | Example |
|---|---|---|
| Creating a new system or service | Architecture, data paths, and controls are not yet confirmed | Building an academic results management service |
| Adding sensitive data or business workflows | Changes assets and impact | Adding health records or payments |
| Changing identity/authorization | Affects trust boundaries and access paths | Switching IdP, adding RBAC/ABAC, cross-tenant federation |
| Adding integrations/third parties | Data and privileges cross organizational boundaries | Connecting a learning analytics vendor |
| Changing deployment architecture | Alters entry points, networking, and operations | Monolith → microservices, adding service mesh |
| Adding export/batch/background jobs | Introduces new execution paths and data may escape controls | Bulk export of exam results |
| Incident or architectural finding | Security assumptions are invalidated | Recurring authorization flaws across multiple endpoints |
| Changing risks/applicable requirements | Legacy controls may no longer be adequate | New threat actors or new data protection requirements |

For minor changes that do not affect security assumptions, reviews can be lighter. For changes to trust boundaries, sensitive data, or high privileges, deep review and appropriate independent challenge are warranted. There is no need to convene a full-system review after every small change; a **delta design review** can focus on the impacted area while checking surrounding dependencies.

## 12. Minimum Inputs for a Meaningful Review

Before the review session, the team prepares:

- **Problem statement and business context:** what feature is being added and why.
- **Scope and design version:** diagram revision, relevant repo/ADR, unimplemented parts.
- **Asset/data inventory:** data types, sensitivity levels, actors, permissions, and storage/transit locations.
- **Architecture diagrams:** context, container/service, data flow, trust boundaries, network boundaries.
- **API/event contracts:** request/response, queues/messages, source of identity and authorization.
- **Security requirements and policies:** mandatory requirements, acceptance criteria, obligations.
- **Initial risk/threat model:** scenarios, planned mitigations, priorities.
- **Key decisions/assumptions:** architectural choices, rationale, and limitations.
- **Operations model:** environments, CI/CD, secrets, key management, logging, recovery.
- **Owners:** architect, product owner, service owner, security reviewer, risk owner.

Not every project needs dozens of separate documents. A concise design document with diagrams and links to required details can suffice. However, critical points must be clear enough that reviewers do not have to guess how the system operates.

## 13. Objective-Driven Review Approach: A Reference Process

### Step 1 — Confirm Scope and Security Objectives

First record which design is being reviewed, its version, critical assets, scope, and expected outcomes. Explicitly state what is excluded, especially unimplemented integrations or environments.

### Step 2 — Trace Data Flows and Trust Boundaries

Select critical flows: login, data read, data modification, export, import, admin, service-to-service. For each flow, identify the identity, data source, permissions, check locations, and storage/logging destinations.

### Step 3 — Formulate Threat and Risk Scenarios

Use approaches such as STRIDE or abuse-case analysis where appropriate. Do not simply list "SQL injection, XSS"; tie threats to concrete assets, flows, and consequences.

### Step 4 — Evaluate Requirements and Controls

Determine whether requirements exist, where proposed controls sit, and whether bypass paths or single points of failure exist. Evaluate failure conditions, stale data, and account/credential lifecycles.

### Step 5 — Produce Findings and Design Recommendations

Record the issue, root cause, impact scenario, priority, remediation options, owner, deadline, and dependencies. Recommendations should be specific enough for the engineering team to implement.

### Step 6 — Define the Verification Plan

For each critical control, state the claim and expected post-implementation evidence: which tests, code/config reviews, which environment, who is responsible, and passing criteria.

### Step 7 — Record the Decision and Re-Review Plan

Approve within scope or require additions, documenting assumptions and residual risks. Set re-review triggers, such as adding a data flow, changing policies, altering service boundaries, or discovering new findings.

```mermaid
flowchart TD
    A["Scope, assets, and objectives"] --> B["Data flows, trust boundaries"]
    B --> C["Threat scenarios and risks"]
    C --> D["Security requirements"]
    D --> E["Review control design and trade-offs"]
    E --> F{"Sufficient basis to assess?"}
    F -->|No| G["Supplement design / assumptions / info"]
    G --> B
    F -->|Yes| H["Findings, decision, and owners"]
    H --> I["Claims and verification plan"]
    I --> J["Implement, test, store evidence"]
    J --> K["Re-review when context changes"]
    K --> B
```

A process is a way to organize work. The core goal remains evaluating **risk → control → claim → evidence**, not filling out forms just to check off a review.

## 14. End-to-End Example: Reviewing a Multi-Tenant Academic Results Service Design

### 14.1. Context

A Java/Spring Boot platform has:

- `result-service` storing exam scores and academic results in PostgreSQL.
- `identity-provider` authenticating users and issuing tokens.
- `export-worker` processing grade-sheet export requests via a queue.
- Object storage temporarily holding exported files.
- An API gateway checking partial access conditions.
- Learners, instructors, and administrators belonging to multiple tenants.

The product team wants to add a **class-wide results export** feature. The architecture team proposes: the API authenticates the caller and creates a job containing `tenantId` and `classId`; the worker picks up the job, queries the database, saves the file, and returns a download link.

### 14.2. Review Against the Seven Objectives

| Objective | Specific Review Question | Example Finding or Requirement |
|---|---|---|
| **G1. Context/assets** | What data does the export file contain, and is it shared outside the tenant? | File contains personal data; requires classification and retention |
| **G2. Trust boundaries** | Which trust boundaries do the queue job and object storage link cross? | Client must not self-assert `tenantId` as an authorization source |
| **G3. Requirements** | Who is authorized to export and what conditions must be met? | Only instructors assigned to the class, within a valid tenant |
| **G4. Control design** | Does the worker check permissions, and do queries apply a tenant filter? | Enforce checks at service, worker, and file download per policy |
| **G5. Failure handling** | What if the instructor's permissions are revoked after job creation? | Define re-evaluation timing/TTL and job cancellation behavior |
| **G6. Assurance** | How can we prove there are no cross-tenant exports? | Negative tests, queue payload/query/storage review, logs |
| **G7. Decision** | Can the current design be implemented yet? | Require design changes if the job trusts client-supplied `tenantId` |

### 14.3. Initial Design Gaps

Pseudocode illustrating the risky flow:

```text
POST /api/reports/export
body = { "tenantId": "tenant-B", "classId": "class-B1" }

API:
  verify user is logged in
  publish ExportJob(body.tenantId, body.classId)

Worker:
  results = query("SELECT ... WHERE tenant_id = ?", job.tenantId)
  generateFile(results)
```

Filtering `tenant_id` in SQL is insufficient if the tenant value can be arbitrarily chosen by the client. This design risks allowing a logged-in user to request an export of another tenant's data. Reviewers must verify permissions at the class, tenant, and export-operation levels.

### 14.4. Revised Design Decisions

A more sound approach in principle:

1. The API verifies the token and extracts a trusted `principal` from the server-side security context.
2. The service checks export permissions for `classId` and the class's actual tenant from a verified data source.
3. The created job contains the actor identifier, class, tenant, operation permission, and policy/version to reconcile; sensitive data in the message is minimized.
4. The worker verifies job validity and provenance, enforcing permissions/limits per defined policy without trusting arbitrary payloads.
5. Database queries run with server-determined tenant scope and least privilege.
6. Files in object storage have strict ACLs, TTLs, and download/access paths that check permissions or use risk-appropriate time-bounded URLs.
7. Audit logs record the request, outcome, file owner, and download events.
8. When role/tenant assignments change, policies govern job cancellation, link invalidation, or permission re-verification.

The design above is a **proposed approach requiring implementation and verification**. Using Spring Security, JPA, or a queue does not automatically prove every condition is right; configuration, code, asynchronous flows, and actual tests must all be reviewed.

### 14.5. Acceptance Criteria and Evidence Matrix

| Design Claim | Acceptance Criteria | Post-Implementation Evidence to Collect |
|---|---|---|
| CLM-D01: API only creates valid jobs | Missing export permission or wrong tenant is denied | Policy mapping, code review, integration tests |
| CLM-D02: Worker cannot be bypassed with forged messages | Only jobs from trusted sources are processed, with scope checks | Queue ACL/config, workload identity, negative tests |
| CLM-D03: Queries do not return cross-tenant data | Queries and object authorization enforce tenant scope | Repository tests, query review, multi-tenant tests |
| CLM-D04: Export files are not exposed outside permissions | Storage ACLs and downloads check permissions, links have appropriate TTL | Config review, negative access tests, expiry tests |
| CLM-D05: Events are traceable | Correlation ID, actor, action, tenant, result present; no secrets leaked | Audit event samples, log access review |
| CLM-D06: Permission revocation takes effect | Jobs/links do not extend privileges beyond approved bounds | Revocation test, time-bound assertions, logs |

### 14.6. Example Design Review Finding

```yaml
review_id: "SDR-EXPORT-DEMO-01"
scope: "Multi-tenant academic results export design"
design_version: "proposal-v2"
finding_id: "F-01"
title: "Export job accepts client-supplied tenantId"
risk:
  scenario: "Tenant A user creates an export job for tenant B"
  affected_asset: "Grade and academic result data"
  current_assessment: "HIGH (illustrative, must be assessed per organizational policy)"
requirement_id: "REQ-EXPORT-01"
proposed_action:
  - "Derive tenant and permissions from principal + server data"
  - "Enforce permission checks at API and worker processing paths"
  - "Add negative tests for cross-tenant export/download"
owner: "result-service engineering lead"
status: "OPEN"
verification_required:
  - "Security design review of revised flow"
  - "Integration tests on release build"
  - "Review queue/storage configuration in target environment"
```

This example is not a real finding or an assessment performed on a live system. It illustrates how a review turns a design observation into testable actions linked to evidence.

## 15. What Should a Review Record Document for Assurance Value?

A record should be thorough enough that someone who did not attend the meeting still understands the conclusion and its limits. It can be stored as an issue, design doc, ADR, or record in a risk management system.

| Field | Content |
|---|---|
| **Review identity** | ID, date, service, change name, and design version |
| **Scope/out-of-scope** | Which components, data flows, and environments are/are not examined |
| **Business/security context** | Assets, users, sensitivity levels, objectives |
| **Reviewers/owners** | Participants, roles, risk owner, and decision-maker |
| **Inputs** | Links to DFDs, architecture docs, threat models, requirements, ADRs |
| **Risk and control mapping** | Risk → requirement → control → design rationale |
| **Findings** | Description, impact, evidence, priority, owner, and due date |
| **Design decisions** | Chosen/rejected options, rationale, trade-offs, and assumptions |
| **Verification plan** | Tests/reviews/config checks required after implementation |
| **Residual risk/exception** | Remaining risk, conditions, and approval authority if applicable |
| **Decision/status** | Accepted, conditional, changes required, or incomplete per convention |
| **Re-review triggers** | Changes that invalidate the conclusion |

### Suggested Record Template

```markdown
# Security Design Review Record

- Review ID:
- Service / Feature:
- Design version / commit / ADR:
- Scope / Out of scope:
- Security objectives:
- Assets and data classification:
- Threat scenarios and risk IDs:
- Security requirements and control mapping:
- Trust boundaries reviewed:
- Open assumptions and limitations:

## Findings
| ID | Severity | Risk | Proposed action | Owner | Due | Status |
|---|---|---|---|---|---|---|

## Verification plan
| Claim ID | Acceptance criteria | Evidence method | Owner | Stage |
|---|---|---|---|---|

## Decision
- Result:
- Conditions:
- Risk owner / approval reference:
- Date and re-review trigger:
```

A concise record with accurate links and complete coverage is far more valuable than a long checklist merely saying "reviewed." Content should be versioned with change history so it can be reconciled during audits or incidents.

## 16. Evaluating Design Review Effectiveness

Meeting counts or completed checklists do not directly show how much risk the program reduces. Combine metrics covering coverage, finding quality, and remediation effectiveness.

| Metric | Meaning | Limitations to Watch |
|---|---|---|
| **High-risk design change review coverage** | Percentage of high-risk design changes reviewed before implementation | Requires clear denominator and risk classification |
| **Risk-to-control traceability** | Percentage of material risks with requirement and control mappings | Having a mapping does not prove control effectiveness |
| **Open design findings** | Finding counts and aging by severity/owner | Few findings may indicate shallow reviews |
| **Pre-implementation discovery** | Percentage of architectural issues found before coding/release | Must be interpreted alongside change rate and review quality |
| **Finding closure with verification** | Percentage of findings with revised design and post-implementation test evidence | Ticket marked "Resolved" does not mean verified |
| **Re-review trigger compliance** | Percentage of trust-boundary-impacting changes that trigger re-review | Relies on a complete change inventory |
| **Critical claim evidence coverage** | Percentage of critical claims with valid plans/evidence | Claims must have clear scope and acceptance criteria |
| **Repeat architectural defects** | Types of architectural findings recurring across services | Helps refine shared patterns, standards, and training |

Measurement aims to uncover gaps and improve decisions. Pressure should never be applied to log fewer findings or approve faster by shrinking review scope.

## 17. Common Mistakes

| Mistake | Why Is It a Problem? | How to Fix |
|---|---|---|
| Review focuses only on technology choices | Misses business and data risks | Start from assets, threat scenarios, and security objectives |
| Using a generic checklist for every system | Misses specific flows and trust boundaries | Tailor to context and risk |
| Treating gateway/VPN as absolute trust | Can miss backend object authorization | Enforce permissions at appropriate layers and execution paths |
| Reviewing only the happy path | Misses permission revocation, retries, downtime, caching | Add failure modes, exceptions, and abuse cases |
| Equating design approval with final assurance | Implementation and production configs may diverge from design | Tie claims to tests, code/config reviews, and deployment evidence |
| Omitting assumptions or out-of-scope parts | Later readers overgeneralize the conclusion | Record scope, limitations, and re-review triggers |
| No owner or deadline on findings | Issues linger indefinitely | Use a finding tracker and verification criteria |
| Reviewers accept all risks themselves | Lacks proper authority and accountability | Escalate to the risk owner or delegated authority |
| Reviewing only at project kickoff | Design evolves while conclusions go stale | Attach review triggers to material architectural changes |
| Concluding "secure" without evidence | Cannot be audited or reproduced | Document claims, rationale, inputs, and expected evidence |

## 18. Objective Checklist for a Security Design Review Session

### Understanding the System and Risks

- [ ] Are the scope, design version, assets, and business objectives clear?
- [ ] Are sensitive data, user roles, and system responsibilities identified?
- [ ] Are data flow and trust boundary diagrams available for critical flows?
- [ ] Do threat scenarios specify actors, conditions, assets, and consequences?
- [ ] Are unexamined areas and assumptions transparently documented?

### Checking Requirements and Controls

- [ ] Does each priority risk have security requirements and acceptance criteria?
- [ ] Are authorization enforcement points clearly defined, including background/export/admin flows?
- [ ] Are identity/workload authentication and token/key/secret management properly designed?
- [ ] Have data protection, input validation, logging, monitoring, and resilience been examined?
- [ ] Have bypass paths, failure modes, and third-party dependencies been evaluated?
- [ ] Do trade-offs, configurations, and residual risks have rationales and owners?

### Verifiability and Decisions

- [ ] Does each critical control have a claim and post-implementation verification plan?
- [ ] Is expected evidence tied to build, environment, scope, and test conditions?
- [ ] Do findings have owners, priorities, deadlines, proposed fixes, and closure conditions?
- [ ] Does the review decision rest with the proper authority and carry a clear status?
- [ ] Is there a schedule or trigger for re-review if architecture, permissions, or risks change?

Checklists only help control scope. **The goal of the review is to evaluate the design and real risks**, not to check every box while lacking rationale or evidence.

## 19. Scenario Exercise

A team proposes adding an academic report export feature from an API to object storage. The design relies on an API gateway for token validation, allows users to pass `tenantId` in the request body, creates an async job, and emails a download link. The team believes it is secure because the API uses HTTPS, the bucket is private, and the gateway validates JWTs.

Perform the following:

1. List the assets, subjects, and at least three trust boundaries to review.
2. Describe four risk scenarios, including cross-tenant access, download link abuse, revoked account permissions, and worker invocation outside the main path.
3. Write at least four security requirements with concrete acceptance criteria.
4. Propose controls at the API, worker, database, and object storage layers; explain why they must work together.
5. Write two **design claims** and two corresponding **implementation claims**; propose evidence to prove each claim.
6. Document one finding using the template: ID, impact, recommendation, owner, status, and verification required.
7. State the appropriate review status when the team has not yet determined who is allowed to download the link after job completion.

**Evaluation guidance:** HTTPS partially protects the transport channel, a private bucket restricts direct access, and the gateway verifies identity; together, all three still fail to prove proper tenant/object authorization. The missing parts require design and evidence for authorization, job lifecycle, link access permissions, stored data, and auditing.

## 20. Self-Study Questions

1. Why must security design review start from assets and risks instead of a list of technologies?
2. What can a design review prove, and what must be verified after implementation is complete?
3. How does a trust boundary differ from an ordinary network connection?
4. Why is a requirement like "the API must be secure" insufficient as a review criterion?
5. Give three examples of bypass paths that a simple API diagram might miss.
6. For an export job running 30 minutes later, what failure modes and permission-change scenarios must be designed upfront?
7. A reviewer finds the design lacks a way to revoke access on a sensitive download link. Who must decide the treatment, and what evidence is required?
8. When should a design review be re-executed for a previously approved service?

## 21. Key Takeaways

- **The objective of security design review** is to evaluate whether a design establishes a sound foundation to meet security objectives and requirements for identified risks.
- Reviews must clarify **assets, trust boundaries, threat scenarios, requirements, controls, failure modes, and design decisions**.
- A solid outcome connects **risk → requirement → design control → claim → verification plan → evidence → decision**.
- **Design review** evaluates the design; code review, testing, and configuration checks subsequently prove implementation and operations.
- Conclusions must include **scope, version, assumptions, limitations, findings, owners, and authority**.
- Changes to architecture, permissions, data flows, vendors, or new evidence can trigger re-review.
- Design evidence is part of a **continuous security assurance** program, enabling accountability and risk reduction across both development and operations.

### Guiding References

- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** practices for integrating security into development workflows, evaluation, and vulnerability management.
- **NIST SP 800-160 Vol. 1 — Systems Security Engineering:** principles for incorporating security considerations into systems engineering activities.
- **OWASP Application Security Verification Standard (ASVS):** reference for establishing verifiable application security requirements.
- **OWASP Threat Modeling:** methods for identifying threats and analyzing system models.
- **NIST SP 800-53 — Security and Privacy Controls:** control catalog for reference when selecting risk-based safeguards.
- **ISO/IEC 27001 and ISO/IEC 27005:** references for information security management and risk management.

The sources above are guiding references. When applying them in projects, verify the applicable version and scope, define criteria based on actual risk, and store evidence tied to the design, build, and environment under assessment.
