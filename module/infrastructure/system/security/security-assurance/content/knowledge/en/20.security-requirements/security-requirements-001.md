# Writing Security Requirements: Turning Risks into Verifiable Security Requirements

## 1. What is a security requirement?

A **security requirement** is a manageable and verifiable statement of a **security property, behavior, or constraint that a system, organization, process, or component must satisfy** to protect assets and achieve security objectives within a defined scope.

For example:

> When a user calls the API to view an order, the service must return only orders to which the verified identity has access rights; requests for orders belonging to another tenant must be denied without disclosing data of that order.

This statement clearly specifies **when**, **who/which subject**, **required behavior**, **protection boundary**, and **observable outcome**. It can serve as input for design, implementation, testing, and security assurance.

Conversely, the sentence "The system must have good security" does not define verifiable conditions. Two reviewers may interpret it differently, and a test cannot determine PASS/FAIL criteria.

In the **SECURITY_SECURITY_ASSURANCE** module, writing security requirements is a key link:

**Risk/threat → Security objective → Security requirement → Control/implementation → Test/audit → Evidence → Finding → Remediation/retest.**

If a requirement is vague, downstream steps struggle to produce convincing evidence. A test that PASSES against unclear criteria can create a false sense of security.

### 1.1. Who does a good requirement help?

- **Product/business owner:** understands business boundaries and the impact of a security decision.
- **Security architect:** selects appropriate security controls and allocates responsibilities.
- **Developer:** knows the conditions that must be enforced, including error cases.
- **QA/AppSec:** designs positive/negative test cases with clear oracles.
- **SRE/operations:** knows when to alert, respond, recover, and retain evidence.
- **Risk/compliance owner:** traces obligations and prioritization rationale.
- **Assurance/auditor:** evaluates which requirements pass, fail, or lack sufficient evidence.

Security requirements should be understandable by the roles above, not only by the author.

### 1.2. Why shouldn't you start with tools?

A team might write: "Use a WAF", "Install a scanner", or "Put data in a vault". These are usually **control/solution choices**, not the security objective that must be assured.

For example:

- **Risk:** an attacker can use compromised credentials to read sensitive reports.
- **Security objective:** only identities with proper authorization may export reports.
- **Requirement:** every export of a report labeled Confidential must be authenticated and checked for authorization by subject, resource, and destination; if the decision is invalid, no download path may be generated.
- **Candidate controls:** gateway, application authorization, DLP, audit, and policy engine.
- **Tests:** wrong-user, wrong-tenant, wrong-destination, policy-service failure, and replay.
- **Evidence:** test result, policy version, audit event, and deploy record.

A tool is an **implementation option**. Never replace an entire security objective with a product name.

## 2. Distinguishing requirements from related concepts

| Concept | Question | Example in Orders API |
| --- | --- | --- |
| **Asset** | What needs to be protected? | Order records and customer data |
| **Threat/risk scenario** | What could happen and cause harm? | User A changes order ID to view tenant B's data |
| **Security objective** | What is the desired protection state? | No unauthorized cross-tenant access |
| **Security policy** | What protection principles does the organization decide? | Customer data may only be accessed by authorized principals |
| **Security standard/baseline** | What detailed rules or minimum standards must be followed? | Services must verify permissions per resource |
| **Security requirement** | What behavior must in-scope components enforce? | API queries orders scoped to the verified principal's tenant |
| **Security control** | What measure enforces or supports the requirement? | Authorization guard and tenant-scoped repository |
| **Implementation/design** | What is the concrete technical mechanism? | Spring Security, service method, and scoped query |
| **Acceptance criterion** | What counts as passing? | A reads A successfully, A reading B is denied without B's data |
| **Test case** | What action verifies this condition? | Send token A, call GET with order B, assert response/audit |
| **Evidence** | What facts show what was observed? | Test run ID, build digest, DB/audit result |
| **Assurance conclusion** | How much confidence can be placed in control effectiveness? | Passed for tested APIs on the specified build and environment |

**A security requirement is not a test case.** A requirement is more stable than a specific test; multiple methods can verify the same requirement.

**A security requirement is also not risk acceptance.** If a mandatory requirement is not met, an exception decision must follow an authorized process and must not turn an unmet requirement into "passed".

### 2.1. Requirement vs. security objective

An objective like "ensure confidentiality" is too broad for developers to implement directly. One objective can be decomposed into requirements:

- Authenticate the accessing identity.
- Check authorization by subject–action–resource–context.
- Restrict exporting sensitive data.
- Encrypt data when crossing specific boundaries.
- Do not include sensitive information in logs.
- Monitor and respond to anomalous read behavior.

Each requirement must have its own **scope and verifiable conditions**.

### 2.2. Requirement vs. technical solution

The statement "Library X is mandatory" can be a valid **architectural/technology constraint** if approved. However, if there is no mandatory reason yet, describe the **security property** first and select the technology afterward.

For example:

- Technology requirement: "The application must use a platform-approved key mechanism to manage private signing keys."
- Control requirement: "Private signing keys must not be exported in plaintext to unauthorized processes; all signing operations must be access-controlled and audited."

Both requirements can complement each other; do not omit the security property just because a solution name has been stated.

## 3. Input sources for writing security requirements

A requirement should not be invented arbitrarily. It should have a clear **source and rationale**.

### 3.1. Common sources

1. **Risk assessment:** risk scenarios, impact levels, likelihood, and treatment decisions.
2. **Threat modeling:** data flows, trust boundaries, entry points, attacker capabilities, and abuse cases.
3. **Business requirements:** functions, transactions, business impact, and permitted behaviors.
4. **Data classification:** data types, sensitivity levels, storage locations, and sharing flows.
5. **Security policy/standard:** approved internal rules and effective versions.
6. **Framework/control catalog:** reference sources such as OWASP ASVS, NIST SP 800-53, or ISO/IEC 27001, used with the right version and applicability.
7. **Legal/contractual obligations:** apply only requirements **confirmed to actually be in force** for the relevant system and activities.
8. **Incidents/pentest/audit findings:** actual weaknesses and root causes that must be prevented from recurring.
9. **Operational needs:** recovery, logging, credential rotation, detection, change management, and maintainability.

A control framework indicates groups of controls worth considering; it **does not automatically define implementation criteria for a specific application**. It must be tailored to the scope, data sources, and threat model.

### 3.2. Risk source example

A SaaS system manages orders for multiple customers. Sensitive data includes email, address, and payment status. A valid user might try changing the order ID in the URL.

- **Threat actor:** authenticated user of tenant A.
- **Entry point:** GET /api/orders/{id}.
- **Trust boundary:** from principal A to a resource owned by tenant B.
- **Attack path:** client sends order B's ID.
- **Potential impact:** disclosure of tenant B customer data.
- **Existing gap:** API only checks login, not object-level permissions.
- **Desired outcome:** no disclosure of B's data to principal A.

From this, a concrete requirement can be written. Writing only "protect the API with JWT" still lets an attacker use a **valid JWT** to bypass authorization.

### 3.3. Determine applicability before stating "must"

Not every control applies uniformly to every component.

For example:

- MFA for privileged administrative actions may be required, but does not necessarily apply identically to every machine-to-machine call.
- Audit log retention must follow log types and applicable requirements, rather than arbitrarily picking one duration for everything.
- Constraints on storage region, personal data, and data transfer permissions depend on jurisdiction, purpose, and the organization's role.
- A service without file upload functionality may not need upload validation requirements.

Requirements should state **the subject, applicability conditions, and rationale for non-applicability** when needed. Never treat an example in a lesson as a legal obligation or universal baseline.

## 4. Structure of a good security requirement

### 4.1. Reusable writing formula

A natural-language template:

> **Under [condition/context], [responsible system/component] must [observable security behavior] for [asset/action/scope], according to [specific rule/criterion]; when [unsatisfied condition/error] occurs, [mandatory safe behavior].**

For example:

> When an order access request is processed, the Orders API must verify the principal and allow the operation only if the principal has permission for the order belonging to the verified tenant; if the principal, tenant, or permission cannot be determined, it must not return order data and must record a denial event under approved audit rules.

Not every sentence needs to contain all elements in one long paragraph. A **short requirement + acceptance criteria** can be used to improve clarity, provided important conditions are not dropped.

### 4.2. Minimum components

| Component | What must be expressed? | Example |
| --- | --- | --- |
| **Subject/owner of obligation** | Component responsible for enforcement | Orders API |
| **Trigger/condition** | When the requirement takes effect | When reading or exporting an order |
| **Actor/context** | Identity, role, tenant, state | Verified principal of tenant A |
| **Asset/action** | Resource and operation | A tenant's order |
| **Required behavior** | What the system must do | Check object-level permission |
| **Forbidden behavior** | What must never happen | Do not return another tenant's data |
| **Failure behavior** | What happens when checks cannot complete | Deny, do not fall back to broad privileges |
| **Boundary/scope** | Relevant API/service/environment/flows | GET, export, worker |
| **Verification criterion** | Basis for determining PASS/FAIL | Positive and negative tests, audit |
| **Traceability** | Where the requirement comes from and which control it maps to | Threat ID, policy ref |

When a requirement has quantitative conditions, also specify **unit, measurement start/end points, denominator, time window, and acceptance threshold**.

### 4.3. Metadata that should accompany a requirement

Beyond the mandatory content, a requirement record may include:

- **Stable ID** and version/revision.
- Short title, description, and rationale.
- Source refs: risk, threat, objective, policy, standard, or applicable obligation.
- Asset/data class/trust boundary and system scope.
- Requirement type, priority, risk impact.
- **Owner/accountable** and reviewer/approver.
- Applicability, preconditions, and dependencies.
- Acceptance criteria, verification method, evidence expectations.
- Status: Draft, Reviewed, Approved, Implemented, Verified, Deprecated.
- Effective date, review date, and change history.
- Exception/residual-risk reference when present.

Do not turn metadata into overly heavy documentation that keeps requirements from being updated. Choose fields that support real decisions and traceability.

## 5. Characteristics of high-quality requirements

### 5.1. Clear and unambiguous

Avoid undefined terms:

- "Strong security".
- "Meets best practices".
- "Quickly".
- "Sufficiently secure".
- "Appropriate encryption".
- "Authorized user".
- "Do not store too long".

If these concepts are used, a **reference standard or concrete criterion must be defined**.

Instead of "handle incidents quickly", one can write: "Security operations must escalate Critical alerts to on-call within the approved time for that alert class; occurrence, receipt, escalation timestamps, and outcomes must be recorded for verification." If there is a time target, state the source and measurement point clearly.

### 5.2. Atomic – each requirement focuses on one obligation

An overly long sentence might pack ten requirements: authentication, authorization, encryption, logging, backup, and retention. When one part fails, the status of the whole sentence is unclear.

Split them into:

- SEC-AUTH-001: authenticate identity.
- SEC-AUTHZ-001: verify permission per resource.
- SEC-DATA-001: protect data in transit.
- SEC-AUDIT-001: log sensitive access events.
- SEC-RET-001: handle data past its retention period.

**Atomic does not mean dropping dependencies.** For example, authorization may depend on authentication. Record the dependency instead of merging two requirements into one sentence that cannot be tested independently.

### 5.3. Testable – has an oracle

A **test oracle** is the criterion that determines a correct/incorrect result.

Example for a tenant isolation requirement:

- Orders A/B and users A/B exist.
- A reads A → succeeds.
- A reads B → does not return B's content.
- If principal/tenant is invalid → deny per policy.
- Database and cache do not disclose record B.
- Audit receives events as designed.

One requirement may need multiple tests across multiple layers; a single assertion is not mandatory.

### 5.4. Feasible and consistent

Requirements must be technically feasible, fit the business model, and not conflict with each other.

For example:

- "Personal data must never be stored in any form" conflicts with a shipping feature that requires an address.
- "Every request must have interactive MFA" may not fit service-to-service calls.
- "Delete all backups immediately upon user request" may be infeasible or conflict with confirmed retention obligations.

Adjust using applicability conditions, purpose, retention/exceptions, timing, and compensating controls. **Feasibility is not a default excuse to lower mandatory requirements**; if a requirement cannot be met, handle the risk through the proper process.

### 5.5. Necessary and traceable

A requirement must serve a defined objective or obligation. If you cannot explain **why** a requirement is needed, review:

- Is there a related threat/risk?
- Is there a policy/standard/contract source that actually applies?
- Does another requirement already cover it?
- Is this a security outcome or merely a habitual solution choice?
- Does it align with data classification and trust boundaries?

### 5.6. Verifiable in the right environment

A unit test for a method may PASS while the security filter is disabled in production. The requirement must clearly state the **verification scope**, and the assessment must record build, environment, policy version, and runtime evidence when appropriate.

It is not necessary to write all metadata inside the requirement sentence itself; linked test plans and evidence records can be used.

## 6. Turning vague statements into verifiable requirements

| Poor statement | Problem | Clearer phrasing |
| --- | --- | --- |
| "The application must be secure." | No behavior/criteria | "Order read operations must verify permissions on the order and the verified principal's tenant." |
| "Must have good login security." | "Good" is undefined | "Disabled accounts must not create new sessions; associated tokens/sessions are handled under the revocation policy." |
| "Encrypt everything." | Too broad, lacks scope | "Confidential-labeled data in transit between clients and Orders API must use transport encryption approved by baseline version X." |
| "Use JWT." | Technology name is insufficient | "The API must verify issuer, signature, audience, expiry, and required claims of the access token before allowing protected actions." |
| "Log sufficiently." | Events/metadata unspecified | "Every successful/failed export operation must log actor, action, resource scope, timestamp, and outcome without logging raw secrets." |
| "No unauthorized access." | Specific permissions undefined | "A tenant A principal must not read, update, or export/delete objects belonging to tenant B through in-scope APIs and workers." |
| "Handle CVEs quickly." | No prioritization rules | "Findings are triaged and remediated according to risk-tier, targets, and decisions published in the effective policy." |
| "Prevent brute-force." | No failure behavior | "Authentication flows must rate-limit credential guessing by principal and related signals, with verified behavior for requests exceeding policy thresholds." |
| "Delete data when no longer needed." | Unclear when/which stores | "Records past their approved retention period must be processed across inventoried data stores, with reconciliation and hold management." |
| "The API must never fail." | Infeasible, unmeasurable | "When a policy decision cannot be determined, Restricted data export operations must not be released; failure events must be logged and escalated." |
| "Enable SAST." | Tool only, quality unknown | "Every change to in-scope components must be analyzed by SAST using the approved rule set; tool errors/skips must not report PASS." |
| "Manage secrets securely." | Does not describe permissions and lifecycle | "The orders-api-prod workload may read only secrets within its scope; when a credential is revoked, target systems must reject its use per policy." |
| "Apply zero trust." | Architectural slogan | "Every service-to-service connection to protected APIs must authenticate the peer and verify authorization for the operation/resource, including internal network connections." |
| "Have backups." | Does not address recovery | "In-scope data copies must be recoverable within approved RPO/RTO and verified via periodic restore tests." |

Thresholds and versions in the table must be **filled in from baselines, risk appetite, or authorized decisions**, rather than copying arbitrary numbers.

### 6.1. Mandatory vs. optional phrasing

In internal specifications, teams can standardize on:

- **MUST / must:** mandatory behavior within scope.
- **MUST NOT / must not:** prohibited behavior.
- **SHOULD / should:** conditional recommendation; requires a handling rule when not implemented.
- **MAY / may:** optional or permitted feature.

Do not mix "must or should" in the same sentence. If a requirement is mandatory, use consistent verbs; if something is only a design option, label it clearly as a design note and keep it out of mandatory testing.

## 7. Categories of security requirements to know

### 7.1. Security functional requirements

Describe concrete system behaviors:

- Authenticate user/workload before protected operations.
- Check authorization by object and context.
- Do not send another tenant's data.
- Revoke sessions per policy.
- Block uploads violating rules.
- Record required security events.
- Verify integrity of callbacks/webhooks.

### 7.2. Security quality/nonfunctional requirements

Describe measurable operational properties:

- Control coverage rate across a defined asset population.
- Alert response time by risk tier.
- Ability to maintain service when a dependency fails without failing open.
- Approved availability and recovery objectives.
- Throughput or scale of the security logging pipeline.
- Freshness of evidence, credentials, and policy evaluation.

Do not use the word "nonfunctional" to exclude these requirements from testing. They typically require **load testing, fault injection, operational review, or recovery testing**.

### 7.3. Security constraints

Solution constraints when genuinely necessary:

- Must use approved cryptographic primitives per the effective baseline.
- Private signing keys of a certain class may only be used through an approved key management service.
- Production IAM changes must go through audited change control.
- Do not use libraries/versions prohibited by internal standards.

They still require **scope, source, owner, and verification methods**.

### 7.4. Operational, procedural, and evidence requirements

Not every obligation lives in code:

- Access reviews must have a schedule, population, reviewers, and decisions.
- Incident detection must have triage/escalation evidence.
- Key rotation must be verified at consumers.
- Backup restores must have test records and actual results.
- Findings must be fixed and retested on the target deployment.
- Audit evidence must be protected against unauthorized modification.

These requirements require operational owners and evidence over time; they cannot "PASS" via unit tests alone.

### 7.5. Prevention, detection, response, recovery

| Control objective | Sample requirement | Verification |
| --- | --- | --- |
| **Preventive** | Requests to read another tenant's data must be denied | Cross-tenant API/data tests |
| **Detective** | Privileged permission changes must generate an audit event | Test event and log pipeline review |
| **Responsive** | Confirmed compromise alerts must trigger a token revocation workflow | Incident drill, token revoke verification |
| **Recovery** | The system must recover data within applicable RPO/RTO | Restore exercise, measured results |

An assurance program needs to recognize these **risk-appropriate** control groups, rather than only requiring "blocking" and ignoring detection/response/recovery.

## 8. End-to-end process for writing security requirements

### Step 1. Identify business context and scope

Document the system, product, users, roles, data, data flows, environments, dependencies, and criticality.

Ask: "Who will use this feature, what data could be disclosed/modified, and what is the business consequence?"

### Step 2. Identify assets and trust boundaries

Use a DFD or architecture diagram to identify:

- Clients and entry points.
- Auth/identity provider.
- API/business service.
- Database, cache, queue, storage.
- External partners and internal workers.
- Admin/control-plane APIs.
- Secret, key, and audit flows.

Do not let an important boundary disappear due to an oversimplified diagram.

### Step 3. Gather obligations and security objectives

Combine the threat model with policies/standards and confirmed obligations. Record:

- Objective ID.
- Source ID/version.
- Associated risk or threat.
- Owner confirming applicability.
- Deadline or effective phase.

If source conflicts remain, mark **NEEDS_DECISION**; do not unilaterally pick whichever rule is convenient for implementation.

### Step 4. Write misuse/abuse cases

For example:

> User A holds a valid access token, knows order B's ID, and sends a GET or export request to cross the tenant boundary.

A good abuse case states **attacker capability, precondition, target, action, and expected impact**. It helps identify negative tests instead of testing only the happy path.

### Step 5. State the security requirement

Specify **enforcing subject, conditions, behavior, scope, and failure behavior**. For example:

> The Orders API must verify read permissions against the authenticated principal's tenant and resource ownership at processing time. If permissions are invalid or cannot be determined, the API must not disclose order data via responses or exports.

If the check depends on a policy system that can fail, add a separate failure-mode requirement or related acceptance criterion.

### Step 6. Decompose and check for conflicts

Check:

- Are there multiple unrelated behaviors in one sentence?
- Are there duplicate requirements with different criteria?
- Does it conflict with legitimate business processes?
- Can the source be traced?
- Does it have an owner and the right boundary?
- Does it use undefined terminology?
- Are there exception conditions or delegated authorization that should be separated?

### Step 7. Write acceptance criteria before implementation

Write all of:

- **Positive:** valid actions still succeed.
- **Negative:** unauthorized actions are denied.
- **Boundary:** roles, tenants, tokens, TTLs, data volumes, or edge states.
- **Failure:** dependency failures, missing context, or invalid data.
- **Bypass:** alternative paths using the same control.
- **Evidence:** what records must exist for verification.

A requirement **with no way to verify it** must be rewritten or have an appropriate assessment method designed before approval.

### Step 8. Cross-functional review and approval

Participants depend on scale:

- Business/data owner confirms business logic and scope.
- Security/AppSec confirms threats and verification.
- Engineering/architecture confirms feasibility and control placement.
- QA confirms test oracles.
- SRE/operations confirms operational requirements.
- Risk/legal/privacy confirms obligations and residual risk when relevant.

Review is not just copy-editing: it must resolve **conflicts, missing scope, priority levels, and applicable sources**.

### Step 9. Trace to implementation, tests, and evidence

Each requirement links to:

- Threat/risk/objective.
- Control/design.
- Owner.
- Code/configuration and deployment.
- Positive/negative tests.
- Test runs, audit records, and evidence.
- Findings and remediation/retest.

### Step 10. Maintain as the system changes

When adding APIs, data fields, tenant models, providers, identity flows, or control planes, evaluate affected requirements. An old test does not automatically represent a new build.

## 9. Traceability diagram and common breakages

~~~mermaid
flowchart TD
    A["Asset / Business process"] --> B["Threat scenario / Risk"]
    B --> C["Security objective"]
    D["Policy / Standard / Applicable obligation"] --> E["Security requirement"]
    C --> E
    E --> F["Control design / Owner"]
    F --> G["Implementation / Configuration"]
    E --> H["Acceptance criteria / Test cases"]
    G --> I["Test execution / Audit"]
    H --> I
    I --> J["Evidence + Build / Environment"]
    J --> K{"Meets requirement?"}
    K -- "Yes, sufficient evidence" --> L["Verified within scope"]
    K -- "No" --> M["Finding / Remediation / Retest"]
    K -- "Not enough evidence" --> N["Evidence gap / More assessment"]
    M --> I
    N --> I
~~~

Two common mistakes:

1. **Requirement not linked to tests:** the design looks right, but nobody proves it.
2. **Test not linked to requirement/threat:** the pipeline has many tests, but it is unclear whether critical risks are covered.

Traceability does not necessarily require complex tools. A versioned ID table with links to evidence can suffice for small systems; large organizations can use a requirements management system.

## 10. End-to-end case study: writing requirements for a multi-tenant Orders API

### 10.1. Hypothetical context

An e-commerce platform provides an Orders API in **Java/Spring Boot** for multiple customer organizations.

Components:

- Browser/mobile client.
- Identity provider and API gateway.
- Orders API, authorization service, database.
- Cache, event bus, reporting/export worker.
- Payment/refund provider.
- Audit pipeline and security operations.

Data: order ID, tenant ID, contact email, shipping address, total amount, and payment status.

Users can be customer, support agent, tenant admin, and platform operator. Each role has its own scope. This is an **illustrative** context, not a verified production configuration.

### 10.2. Abbreviated threat model

~~~mermaid
flowchart LR
    U["Customer / Support"] -->|"Request + Token"| GW["Gateway / Identity check"]
    GW --> API["Orders API"]
    API --> AUTHZ["Object / Tenant authorization"]
    AUTHZ --> DB[("Orders DB")]
    API --> CACHE[("Cache")]
    API --> OUT[("Event / Export Queue")]
    OUT --> WORKER["Report Worker"]
    WORKER --> STORAGE[("Private storage")]
    API --> AUDIT[("Protected audit")]
    WORKER --> AUDIT
    ATTACK["Actor tenant A"] -. "Tries resource B" .-> API
~~~

Trust boundaries:

- **TB-01:** from untrusted client to API.
- **TB-02:** from identity/session to object-level permission decision.
- **TB-03:** from API to database/cache.
- **TB-04:** from API to queue/worker and storage.
- **TB-05:** from control plane/support role to multi-tenant data.

### 10.3. Risk scenarios

| Threat ID | Scenario | Impact |
| --- | --- | --- |
| **T-001** | Authenticated user changes order ID to another tenant's order | Customer data disclosure |
| **T-002** | Bulk export skips tenant filter | Mass data leak |
| **T-003** | Cache key lacks tenant/permission | Cross-tenant response leakage |
| **T-004** | Report worker loses tenant context | Wrong-tenant export |
| **T-005** | Admin/support role lacks case/scope binding | Unauthorized access |
| **T-006** | Refund state modified concurrently | Refund exceeds valid total |
| **T-007** | Logs record raw PII or access tokens | Data/credential exposure |
| **T-008** | Audit event lacks subject, outcome, or is disabled | Loss of traceability and abuse detection |
| **T-009** | Database secret shared across environments | Dev/prod boundary breach |
| **T-010** | Identity/policy dependency failure causes API fail-open | Authorization bypass |

### 10.4. Initial security requirements

#### SEC-ORD-001 — Tenant-scoped order read authorization

**Requirement:**

> Every order read operation via the API must verify identity and retrieve only orders belonging to the tenant for which the principal has permission at decision time. If the principal lacks permission, tenant context is invalid, or permission cannot be determined, the API must not return that order's content.

**Acceptance criteria:**

- A reads order A when authorized → succeeds.
- A reads order B → no B data in response.
- Invalid/missing identity token → cannot read order.
- Self-asserted tenant B header/body does not expand A's permissions.
- When membership is revoked, behavior follows approved revocation semantics.

**Verification:** API/integration tests; query authorization review; audit event sample.

**Evidence:** test ID, principal fixture, record ownership, actual response, policy/build version.

#### SEC-ORD-002 — Protect all export paths

**Requirement:**

> All order export paths, including batch APIs and report workers within service scope, must enforce verified tenant/resource scope and must not deliver artifacts containing data outside the requester's permissions.

**Acceptance criteria:**

- Export contains only authorized orders.
- Mixed-tenant requests do not return or generate out-of-scope data.
- Worker does not trust potentially forged tenant IDs from messages.
- Retries and idempotency do not lose context.
- Artifact download links allow only authorized recipients per policy.

**Verification:** end-to-end export test, queue tampering test, artifact-content assertion.

**Evidence:** export test run, generated synthetic file summary, worker audit.

#### SEC-ORD-003 — Cache isolation

**Requirement:**

> Cache entries containing order data must be partitioned or keyed by tenant and permission factors affecting the outcome; permission changes must be reflected through invalidation or reauthorization per policy.

**Acceptance criteria:** cache warmed by B must not cause A to receive B's data; revoked permissions do not lead to stale cache reads violating policy.

**Verification:** integration tests with real cache, permission-change tests.

#### SEC-ORD-004 — Safe behavior when authorization is indeterminate

**Requirement:**

> When identity, tenant ownership, or an authorization decision cannot be verified due to error or timeout, the Orders API must not fall back to a default tenant or broad permissions to proceed with reading, modifying, or exporting sensitive data.

**Acceptance criteria:** mock timeout/unavailable dependency, API denies/holds per policy; no unauthorized artifact or DB mutation.

**Verification:** fault-injection integration test, error handling review.

#### SEC-ORD-005 — State and amount controls for refunds

**Requirement:**

> The Refund service must ensure total recorded refunds for an order do not exceed the refundable amount and must verify authorization, order state, and applicable approvals before committing changes.

**Acceptance criteria:** valid requests succeed; requests exceeding remaining amount or wrong tenant are denied; concurrent requests do not break the invariant; retries do not create duplicate refunds per idempotency definition.

**Verification:** state-machine, concurrency, database constraint, and integration tests.

#### SEC-ORD-006 — Do not write raw secrets to logs

**Requirement:**

> Request processing, authentication, and audit components in Orders API must not write raw access tokens, refresh tokens, or credentials to application logs, traces, and error reports within the defined operational scope.

**Acceptance criteria:** test canary tokens and exception paths; raw values do not appear in log sinks; required metadata is still audited.

**Verification:** logging/config review, canary scans, runtime log test.

#### SEC-ORD-007 — Audit sensitive operations

**Requirement:**

> Every in-scope permission change, order export, and refund operation must generate an audit event containing actor/workload, action, resource scope, timestamp, outcome, and correlation reference; audit must not record raw secrets or unnecessary PII.

**Acceptance criteria:** events are emitted on success, denial, and failure per semantics; events can be correlated to transactions; excessive sensitive payloads are not stored.

**Verification:** integration test and protected audit sample; detection pipeline review.

#### SEC-ORD-008 — Cross-environment secret isolation

**Requirement:**

> Production workloads of Orders API must retrieve only database credentials approved for production; staging and development identities must not read or use production database credentials.

**Acceptance criteria:** prod workload reads correct secret; staging identity reading prod secret is denied; audit logs principal/action/outcome.

**Verification:** vault/IAM tests, config review.

### 10.5. One requirement often needs multiple defense layers

SEC-ORD-001 is a requirement about **security behavior**, not just "use a tenant filter". Implementation may include:

- Verified principal and tenant membership.
- Object-level authorization.
- Tenant-scoped query.
- Database RLS if appropriate.
- Partitioned cache.
- Audit and monitoring.

A database row policy may block a bad query, yet the requirement still fails if the API returns data from another tenant's cache.

## 11. Writing acceptance criteria in Gherkin

Gherkin helps express observable conditions so business, developers, QA, and security can review together.

### 11.1. Authorized user

~~~gherkin
Feature: Tenant-scoped order access

  Scenario: Tenant A reads its own order
    Given principal A is authenticated
    And principal A is authorized for tenant A
    And order A belongs to tenant A
    When principal A requests order A
    Then the API returns only the authorized order A data
    And the response contains no information from tenant B
~~~

### 11.2. Wrong-tenant user

~~~gherkin
Scenario: Tenant A cannot read tenant B's order
  Given principal A is authenticated for tenant A
  And order B belongs to tenant B
  When principal A requests order B by its valid identifier
  Then the API does not disclose order B data
  And the access decision is denied according to policy
  And the protected audit records the expected outcome
~~~

### 11.3. Indeterminate policy decision

~~~gherkin
Scenario: Authorization service is unavailable
  Given principal A has a valid authentication session
  And the policy decision service cannot be reached
  When principal A requests export of Confidential orders
  Then the system does not release an export artifact
  And the failure is recorded without sensitive payload leakage
~~~

Gherkin is a **test specification**; a scenario file not connected to step definitions and not executed is **not PASS evidence**.

### 11.4. Do not turn Given into an unverified assumption

If a test merely writes "Given user A is authorized" via a mock, it does not prove the real authorization implementation. Tests should distinguish:

- **Unit:** tests logic with fixtures/mocks.
- **Integration:** tests policy and repository/collaborating components.
- **End-to-end:** tests real identity/tenant and API, with concrete environment configuration.

If the claim covers IAM policy or database RLS, add tests/inspections at those layers as well.

## 12. Java/Spring Boot: turning requirements into code and tests

### 12.1. Anti-pattern

A service that looks up an order only by ID:

~~~java
public OrderView getOrder(UUID orderId) {
    return repository.findById(orderId)
            .map(OrderView::from)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

If a user is logged in but the service does not verify resource ownership, an attacker can submit another person's order ID. Hard-to-guess UUIDs are **not** an authorization boundary.

### 12.2. Tenant-scoped service design

The code below is an **abbreviated Java example** illustrating the requirement. Domain types and Spring Security configuration must be implemented completely in a real project.

~~~java
public record VerifiedPrincipal(
        String subjectId,
        UUID tenantId) {
}

public interface OrderRepository {
    Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
}

public record Order(UUID id, UUID tenantId, String status) {
}

public record OrderView(UUID id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

public final class ResourceNotFoundException extends RuntimeException {
}

@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderView getOrder(UUID id, VerifiedPrincipal principal) {
        // Caller must come from trusted authentication and membership.
        Order order = orders
                .findByIdAndTenantId(id, principal.tenantId())
                .orElseThrow(ResourceNotFoundException::new);

        return OrderView.from(order);
    }
}
~~~

Mandatory checks **outside this code**:

- VerifiedPrincipal is constructed by a trusted authentication provider, not deserialized from the request body.
- Tenant membership is verified against current policy.
- The real repository applies the tenant filter properly and introduces no bypass via custom queries.
- Update/delete/export operations also enforce authorization.
- Cache, workers, and admin paths do not bypass the boundary.
- Returning 404 instead of 403 must be consistent and not reveal object existence through response, timing, or other data.
- Audit captures actor, action, and outcome per policy.

### 12.3. Unit test reflecting two acceptance criteria

~~~java
@ExtendWith(MockitoExtension.class)
class OrderQueryServiceSecurityTest {
    @Mock
    OrderRepository repository;

    @InjectMocks
    OrderQueryService service;

    private final UUID tenantA = UUID.randomUUID();
    private final UUID tenantB = UUID.randomUUID();
    private final UUID orderId = UUID.randomUUID();

    @Test
    void ownTenantOrder_isReadable() {
        VerifiedPrincipal caller = new VerifiedPrincipal("user-a", tenantA);
        Order order = new Order(orderId, tenantA, "PAID");

        when(repository.findByIdAndTenantId(orderId, tenantA))
                .thenReturn(Optional.of(order));

        OrderView view = service.getOrder(orderId, caller);

        assertEquals(orderId, view.id());
        verify(repository).findByIdAndTenantId(orderId, tenantA);
    }

    @Test
    void otherTenantOrder_isNotDisclosed() {
        VerifiedPrincipal caller = new VerifiedPrincipal("user-a", tenantA);

        when(repository.findByIdAndTenantId(orderId, tenantA))
                .thenReturn(Optional.empty());

        assertThrows(
                ResourceNotFoundException.class,
                () -> service.getOrder(orderId, caller));

        verify(repository).findByIdAndTenantId(orderId, tenantA);
        verifyNoMoreInteractions(repository);
    }
}
~~~

**Evidence limitations:** unit tests use a mock repository, so they only prove the service calls a tenant-scoped method name under configured scenarios. They **do not prove the actual SQL query filters by tenant**, do not prove real tokens are validated, and do not test cross-tenant access via workers or cached data.

For claiming SEC-ORD-001, supplement with **integration tests against a real database or equivalent**, API security tests, and negative tests across other in-scope entry points.

### 12.4. A requirement does not prove the implementation is secure

A complete requirements document is a **criteria specification**; code samples are **implementation guidance**; existing test code represents **testability**. Only **reviewed test runs and evidence** in a concrete environment can support a conclusion that the implementation meets the requirement.

## 13. Example requirements for other security domains

The following statements are **illustrative samples**. Referenced time thresholds, data classifications, and baselines must be confirmed by the organization based on actual risks and obligations.

### 13.1. Authentication and session

**SEC-AUTHN-001:**

> Protected APIs must accept access tokens only after verifying the signature or corresponding proof mechanism, issuer, audience, validity window, and required claims under the current authentication policy; missing or invalid tokens must be rejected.

**Tests:** valid/invalid signature token, wrong audience, expired, malformed, missing claim, and token issued for another service.

**SEC-SESS-001:**

> After a policy-defined session revocation action, subsequent operations using the invalidated session/token must be rejected at in-scope resource servers within the approved effective window.

**Tests:** revoke then reuse session, check gateway/cache/resource server; record latency if any.

If access tokens are self-contained and lack instant revocation, design explicit semantics (short TTL, denylist/introspection, or other measures) instead of writing "revoke immediately" without being able to enforce it.

### 13.2. Authorization and privileged access

**SEC-AUTHZ-001:**

> Every operation updating customer information must verify that the authenticated actor has permission on that customer record and action; general admin/role privileges must not automatically imply access to all tenants unless an approved special scope exists.

**Tests:** owner, non-owner, wrong tenant, case-scoped privileged support, bulk update, and delegated access.

**SEC-PRIV-001:**

> Every privileged permission grant in production must have an authenticated actor, authorized approval, audit event, and recorded scope/permissions before taking effect.

**Tests:** invalid self-approval, privilege escalation, wrong approver, audit failure, and temporary privilege expiry.

### 13.3. Input, file, and output

**SEC-INPUT-001:**

> Client-supplied values used for database filtering/searching must be separated from query syntax via baseline-approved safe query mechanisms; invalid input must not alter executed statement structure.

**Tests:** code review of parameter binding, special inputs, and integration tests.

**SEC-UPLOAD-001:**

> File uploads must be accepted only for allowlisted types, sizes, and structures for the use case; invalid files must be rejected or quarantined before becoming publicly accessible.

**Tests:** wrong type/magic bytes, oversized, malformed, double extension, archive edge cases, and storage ACL.

**SEC-OUTPUT-001:**

> User data rendered in HTML must be encoded appropriately for the output context and must not become executable script outside explicitly permitted, controlled cases.

**Tests:** output context, DOM behavior, template rendering, and XSS regression.

### 13.4. Cryptography and key management

**SEC-CRYPTO-001:**

> Client-to-API connections carrying sensitive data must use transport protection per the approved cryptographic baseline version; connections not meeting the baseline must not process that data.

**Tests:** TLS/protocol/certificate configuration and runtime negotiation within scope.

**SEC-KEY-001:**

> Private keys belonging to service signing keys must be managed with usage permissions restricted to the signing identity; exporting plaintext key material outside the approved boundary must be prevented or governed by policy and audited.

**Tests:** IAM negative tests, signing audit, key export policy, and revoke/rotation exercise.

### 13.5. Secret management

**SEC-SECRET-001:**

> Production credentials used by workloads must be retrieved from an approved secret distribution mechanism and must not be placed in plaintext in source code, container images, or logs; each workload may retrieve only secrets within its granted scope.

**Tests:** repo/image/log scanning, cross-workload negative access, runtime configuration.

**SEC-SECRET-002:**

> After a credential is revoked under the compromise procedure, new authentication attempts using the old credential must be rejected at target systems; active sessions or caches must be handled per the confirmed revocation policy.

**Tests:** revoke then call resource, check sessions, pools, caches, and audit.

### 13.6. Audit and detection

**SEC-AUDIT-001:**

> In-scope privilege grants, Confidential data exports, and security policy changes must generate audit events containing actor/workload, action, resource scope, outcome, and timestamp; events must not contain raw access tokens or secrets.

**Tests:** positive/negative/timeout cases, audit ingestion, redaction, and access review.

**SEC-DETECT-001:**

> The detection pipeline must generate a signal and route it to responsible personnel/teams upon receiving events in the approved suspicious privileged changes category; failure to deliver signals must be detected and handled operationally.

**Tests:** synthetic security event and in-scope drill, verifying alert/triage/acknowledgment.

### 13.7. Data protection and privacy

**SEC-DATA-001:**

> Exports of Confidential-labeled data must verify authorization, destination, and sharing purpose under the effective policy before releasing artifacts or download access.

**Tests:** approved/disallowed destination, wrong tenant, data classification tampering, and policy timeout.

**SEC-PRIVACY-001:**

> For processing activities that the privacy owner has confirmed must rely on consent, the system must verify valid consent status for the exact purpose at the decision point and enforce approved withdrawal semantics.

**Tests:** no consent, wrong purpose, revoked consent, queue delay, retry, and provider dispatch.

Do not assume all personal data processing relies on consent or carries identical obligations across all regions.

### 13.8. Availability, backup, and recovery

**SEC-AVAIL-001:**

> A tenant must not exceed resource consumption limits within service scope allocated by policy tier; excess activity must be handled so as not to breach impact thresholds for other tenants established in capacity tests.

**Tests:** rate/quota, load/fairness, and resource exhaustion under authorized conditions.

**SEC-RECOVERY-001:**

> Critical inventoried data must have backup and restore mechanisms tested against approved RPO/RTO for the system; restored copies must preserve permission boundaries, data state, and integrity per verification criteria.

**Tests:** restore exercise, measured RPO/RTO, authorization, and post-restore consistency.

### 13.9. Software supply chain and Secure Development

**SEC-SDLC-001:**

> Changes to release branches of services in defined risk tiers must complete mandatory security checks before release; failed, unrun, or skipped scanner/test results must not be marked PASS.

**Tests:** CI pipeline positive/negative gates, missing scanner, tool timeout, approval flow.

**SEC-SUPPLY-001:**

> Every artifact deployed to production must carry provenance/identity metadata sufficient to link it to the commit, build pipeline, and approved security checks; artifacts not matching release records must not automatically be considered tested.

**Tests:** deployed artifact digest vs. build record, signature/provenance checks per baseline.

## 14. Setting quantitative thresholds with justification

### 14.1. "Measurable" does not mean picking nice-looking numbers

A requirement like "incident alerts must be handled within 5 minutes" may look formally testable, yet not be the right target. Choosing thresholds requires considering:

- Data class, business impact, and threat scenario.
- Speed at which an attacker can cause harm.
- Operational capability and staffing.
- Risk owner expectations.
- Applicable obligations or SLAs.
- Baseline measurements and achievability.
- Measurement method and evidence.

**Purely hypothetical example:** for an alert of suspected production signing key exposure, the organization sets a target of escalating to on-call within **15 minutes** from when the detection pipeline confirms the alert. This is not a universal standard; making it a real requirement requires approval and risk rationale.

### 14.2. Template for quantitative requirements

> Within [population and timeframe], [service/team] must achieve [metric with unit, measurement, denominator, and threshold] for [event/asset], using [verification method] and [behavior when not met].

For example:

> Within each defined review period, the secret management team must verify policy-compliant rotation and revocation for all active critical-list credentials; each result must include secret reference, owner, version, and evidence that the old credential can no longer be used for new authentication.

If a policy mandates a specific percentage or duration, state the denominator, period, and exceptions clearly. Do not use a generic metric like "100% secure".

### 14.3. Pay attention to percentiles and measurement windows

When a requirement depends on latency or throughput:

- Which request population is measured?
- P95/P99 or mean?
- 1-hour, 24-hour, or 30-day window?
- When dependencies fail, are failed requests counted?
- High-risk endpoints separately or system-wide?
- Are maintenance windows excluded per policy?
- From which trusted source is evidence collected?

A metric without a denominator and scope can be misinterpreted or gamed.

## 15. Handling failure behavior, exceptions, and boundary conditions

### 15.1. Failure modes are part of the requirement

Do not specify only what the system must do when everything is normal. Ask:

- What if the identity provider is unavailable?
- What if the policy engine times out?
- What if tenant/owner cannot be determined?
- What if the secret manager does not return credentials?
- What if the audit sink does not receive events?
- What if the queue receives duplicate or delayed events?
- What if the file scanner cannot read the file?
- What if the database transaction rolls back after an external API was called?

For high-risk operations, you may require **deny/hold** instead of proceeding when a decision is missing. For services with special availability needs, an approved, designed degraded mode is required—**do not fail open by default**.

### 15.2. Exceptions must be transparent

For example, a legacy integration does not yet support workload identity. A time-bound exception with compensating controls may exist, but the primary requirement should still be recorded and managed.

An exception needs:

- Requirement ID and unmet scope.
- Reason, threat/risk, and impact.
- Authorized risk acceptor.
- Compensating controls and evidence.
- Expiration date, review triggers, and remediation plan.
- Explicit rules on mandatory obligations that cannot be waived internally.

**Approved exception ≠ Verified requirement.**

### 15.3. Conflicting requirements

For example:

- SEC-LOG: log every request body for investigation.
- SEC-PRIVACY: do not collect unnecessary personal data in logs.

Resolve at the requirement level:

> Security events must log sufficient metadata for traceability while excluding raw secrets and unnecessary personal data fields.

Then separately specify the event schema, allowed fields, access, retention, and tests. Do not leave two teams to resolve the conflict with contradictory configurations.

## 16. Managing security requirements as lifecycle artifacts

### 16.1. Typical states

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> REVIEWED: Business/Security/Engineering review
    REVIEWED --> APPROVED: Authorized approval
    APPROVED --> IMPLEMENTED: Control deployed in scope
    IMPLEMENTED --> VERIFIED: Tests and evidence reviewed
    VERIFIED --> REASSESS: Material change / new threat
    REASSESS --> REVIEWED: Requirement revised or reconfirmed
    REVIEWED --> DRAFT: Needs clarification
    APPROVED --> SUPERSEDED: Replaced with versioned requirement
    VERIFIED --> SUPERSEDED: Replaced with versioned requirement
    SUPERSEDED --> [*]
~~~

**Approved** does not mean **Implemented**; **Implemented** does not mean **Verified**. Exceptions and findings should have separate records rather than changing status to "PASS".

### 16.2. Versioning and change control

When modifying a security requirement, record:

- Stable ID and version.
- Before/after content.
- Reason for change (new threat, policy, product, architecture, regulation).
- Affected system scope and consumers.
- Impact analysis on controls/tests/evidence.
- Owner and approver.
- Effective date/transition.
- Migration/retest plan and handling of the old requirement.

Do not quietly soften "must" to "should" to make a pipeline green. Any change reducing protection must undergo risk assessment and policy-compliant approval.

### 16.3. When is revalidation needed?

- Adding a new endpoint or business flow.
- Changing tenant, role, permission, or identity provider.
- Changing database/cache/search/queue.
- Moving deployment environment or cloud account.
- Adding a vendor, data type, or new processing purpose.
- Updating crypto baseline, key management, or network policy.
- Incident, pentest finding, or CVE affecting the threat.
- Changes in laws/contracts confirmed as applicable.
- Changing control owner or risk owner.
- A control becomes infeasible or expired.

Old evidence may remain useful as history, but it does not automatically prove the requirement on a **new artifact/architecture**.

## 17. Requirements traceability matrix (RTM)

An **RTM** connects sources and evidence to uncover gaps.

| Req ID | Risk/threat | Control owner | Verification method | Evidence status | Assessment |
| --- | --- | --- | --- | --- | --- |
| SEC-ORD-001 | T-001 cross-tenant read | Orders API owner | API + DB integration tests | Planned | Not verified |
| SEC-ORD-002 | T-002/T-004 export/worker | Reporting owner | E2E export, worker negative tests | Planned | Not verified |
| SEC-ORD-003 | T-003 cache leak | Platform owner | Cache integration tests | Planned | Not verified |
| SEC-ORD-004 | T-010 fail-open | Orders API owner | Policy timeout/fault injection | Planned | Not verified |
| SEC-ORD-005 | T-006 refund race | Payments owner | Concurrency/state tests | Planned | Not verified |
| SEC-ORD-006 | T-007 secret leakage | SRE/App owner | Canary log scan | Planned | Not verified |
| SEC-ORD-007 | T-008 audit gaps | Security operations | Audit integration + sampled events | Planned | Not verified |
| SEC-ORD-008 | T-009 credential boundary | IAM/Platform owner | Vault negative access | Planned | Not verified |

**The RTM above is an illustrative plan, not a PASS report.** Status "Planned" means execution evidence does not yet exist.

### 17.1. Gaps the RTM helps find

- A significant threat **has no requirement**.
- An approved requirement **has no control owner**.
- A control is implemented but **has no tests**.
- A test exists but **is not tied to a build/environment**.
- A finding is closed by PR but **has no retest**.
- A requirement from an external standard **changed version** without updating mappings.
- A shared control changed, but dependent services **have not been reassessed**.

### 17.2. Coverage is not effectiveness

Suppose 20 requirements are confirmed applicable: 15 have reviewed tests and evidence, 3 are untested, and 2 have failing evidence.

- **Verified evidence coverage** under the sample definition = 15/20 = **75%**.
- This **does not mean the system is 75% secure**.
- The two failing requirements may relate to the most sensitive data.
- The three untested requirements are **unknown**, not counted as PASS.
- Risk levels and impact must be segmented instead of averaging requirements of different natures.

## 18. From requirement to assessment evidence

### 18.1. Three layers to verify

| Layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Does the requirement address the right threat and is the control design sound? | DFD, threat model, requirement review, architecture decision |
| **Implementation effectiveness** | Does code/config enforce the requirement properly? | Code/config review, unit/integration/API tests, policy-as-code |
| **Operating effectiveness** | Does the control operate in the real environment/period? | Runtime audit, control health, access review, drill, periodic tests |

A requirement "audit every refund" requires not just a log statement in code, but also verification that events reach storage/monitoring properly within the operational scope.

### 18.2. What should test evidence record?

- Requirement/test IDs, version, and pass criteria.
- Asset, service, environment, and build/artifact digest.
- Test data fixture (preferably synthetic), principal/role, and resource scope.
- Precondition, action, expected, and actual result.
- Timestamp, tool/test runner/version, and reviewer.
- Reference to protected logs, reports, or audit records.
- Assumptions, excluded paths, skips, and limitations.
- Findings, remediation, and retest when failures occur.
- Integrity, access rights, and retention of evidence.

**Do not store raw production secrets or PII in test records** when references, redaction, or synthetic data can be used.

### 18.3. Bounded conclusions

Use distinct conclusions:

- **Verified/effective within scope:** sufficient evidence for criteria within the evaluated scope.
- **Partially verified:** some paths or layers pass, but coverage is incomplete.
- **Not met/ineffective:** evidence shows the control does not meet the requirement.
- **Insufficient evidence:** not enough basis to conclude.
- **Exception accepted:** risk owner accepts risk per authority; not considered passed.
- **Not applicable:** justified confirmation that it does not apply.

An integration test running with mocked services does not allow concluding that production meets the requirement.

## 19. Structured requirement record template

The YAML below is an **illustrative template for SEC-ORD-001**; it does not assert that a real system has been verified.

~~~yaml
requirement_id: "SEC-ORD-001"
version: "1.0"
title: "Tenant-scoped order access"
module: "SECURITY_SECURITY_ASSURANCE"
status: "DRAFT"
type: "SECURITY_FUNCTIONAL"
priority: "HIGH_DEMO"
source:
  threat_ids:
    - "T-001"
  risk_id: "RISK-CROSS-TENANT-READ-DEMO"
  policy_ref: "POL-DATA-ACCESS-DEMO"
scope:
  service: "orders-api"
  environment:
    - "integration"
    - "production"
  operations:
    - "read-order"
  data_class: "CONFIDENTIAL_DEMO"
  actors:
    - "authenticated-customer"
    - "authorized-support"
statement: >-
  Each order read must verify that the requesting principal has
  permission for the resource within a trusted tenant context.
  Unauthorized or indeterminate access must not disclose order data.
rationale: "Prevent unauthorized cross-tenant disclosure"
acceptance_criteria:
  - id: "AC-01"
    case: "authorized principal reads its own order"
    expected: "ALLOW"
  - id: "AC-02"
    case: "tenant A principal requests tenant B order"
    expected: "NO_DISCLOSURE"
  - id: "AC-03"
    case: "principal sends untrusted tenant B header"
    expected: "NO_PRIVILEGE_EXPANSION"
  - id: "AC-04"
    case: "policy decision unavailable"
    expected: "NO_UNAUTHORIZED_DATA_RELEASE"
control_owner: "Orders API Technical Owner"
risk_owner: "Orders Product Risk Owner"
verification:
  planned_methods:
    - "api-negative-authorization-test"
    - "database-integration-test"
    - "security-configuration-review"
  test_refs: []
  evidence_refs: []
  result: "NOT_VERIFIED"
exceptions: []
review:
  business_approval: "PENDING"
  security_approval: "PENDING"
  next_action: "Review scope and execute acceptance tests"
~~~

This is a suggested schema, **not a mandatory machine-readable standard**. In practice, it can be stored in backlog/stories, a requirements database, or policy-as-code as long as ID, version, owner, and traceability are maintained.

### 19.1. Recognizing a requirement still in "Draft"

If it lacks:

- Clearly assigned scope.
- Source/rationale and applicability.
- Security property and failure behavior.
- Acceptance criteria and test methods.
- Owner, priority, and approval mechanism.

Then the requirement should not be reported as ready for implementation or as sufficient compliance evidence.

## 20. Roles and RACI when writing security requirements

| Role | Primary responsibility | What not to assume |
| --- | --- | --- |
| **Product/business owner** | Purpose, business flow, business impact | Business requirements automatically cover threats |
| **Security architect/AppSec** | Threat analysis, security claims, and criteria review | Design review guarantees production security |
| **Engineering/application owner** | Feasibility, enforcement boundaries, control implementation | Having code means acceptance is met |
| **QA/security testing** | Test design, positive/negative/bypass, and evidence | Any 403 equals correct authorization |
| **SRE/platform** | Runtime, availability, logging, deployment, and operations | CI PASS equals runtime |
| **Data/privacy owner** | Data class, purpose, retention, and related requirements | One consent model applies everywhere |
| **Risk owner** | Prioritization, treatment, residual risk within authority | Mandatory rules can be waived unlawfully |
| **Assurance/auditor** | Assessing traceability and evidence quality | Responsible for writing fix code themselves |
| **Legal/compliance** | Confirming actually applicable obligations | Having a policy means controls are deployed |

Illustrative RACI (*R = Responsible; A = Accountable; C = Consulted; I = Informed*):

| Activity | Business owner | AppSec | Engineering | QA | Risk owner | Assurance |
| --- | --- | --- | --- | --- | --- | --- |
| Define business logic, assets, data scope | **A/R** | C | C | C | C | I |
| Threat-to-requirement mapping | C | **A/R** | C | C | C | C |
| Write acceptance criteria | C | **A** | R | R | I | C |
| Approve requirement within scope | C | **A/R** | C | C | C | C |
| Implement control | I | C | **A/R** | C | I | C |
| Run tests and store evidence | I | C | R | **A/R** | I | C |
| Review assurance evidence | I | C | C | C | I | **A/R** |
| Accept residual risk within authority | C | C | C | I | **A/R** | I |
| Retest and close finding | I | C | R | **A/R** | C | C |

Real organizations must assign specifics. If a risk owner simultaneously approves changes and verifies evidence, independent review may be needed depending on risk level.

## 21. Requirement quality management metrics

| Metric | Decision supported | Limitation |
| --- | --- | --- |
| **Source traceability coverage** | How many requirements have a risk/policy/obligation source | Having a link does not prove the source applies properly |
| **Threat-to-requirement coverage** | Significant threats addressed by requirements | Threat model may be incomplete |
| **Requirement atomicity/ambiguity findings** | Number of requirements needing rewriting | Requires substantive review, not just sentence counting |
| **Acceptance criterion completeness** | Requirements with appropriate positive, negative, failure tests | Having criteria does not mean they ran |
| **Owner assignment coverage** | Requirements with an accountable owner | Having a name does not guarantee execution |
| **Verification evidence coverage** | Requirements with reviewed evidence | Evidence may belong to the wrong build/scope |
| **Unverified critical requirements** | High-risk requirements not yet verified | Must prioritize by impact |
| **Requirements changed after approval** | Volatility and retest demand | High change volume is not inherently bad |
| **Superseded mappings unresolved** | Refs/tests still attached to old versions | Must check dependencies |
| **Exception age/expiry** | Overdue exceptions and residual risk | Exception is not PASS |
| **Finding recurrence** | Recurring requirement/design/test defects | Requires root cause analysis |
| **Time from requirement to verified evidence** | Ability to complete assurance lifecycle | Do not optimize speed by reducing testing |

Metrics should help identify **unproven work**. Do not "boost scores" by deleting hard requirements or changing status from Blocked to Completed without evidence.

## 22. Common mistakes when writing security requirements

### 22.1. Writing slogans instead of behavior

**Wrong:** "Must follow zero trust and best practices."

**Fix:** specify identity, trust boundaries, permissions, resources, and concrete negative tests.

### 22.2. Stating only a solution

**Wrong:** "Use a WAF to block all attacks."

**Fix:** identify threats and security properties; a WAF can be a supporting control, not a replacement for validation or authorization.

### 22.3. Packing multiple requirements into one sentence

**Wrong:** "The application must authenticate, authorize, encrypt, log, back up, revoke, and alert in all cases."

**Fix:** split into requirements with separate owners, scopes, and verifications, and record dependencies.

### 22.4. Omitting negative behavior

**Wrong:** "Users can view their own orders."

**Fix:** add "users must not view other tenants' orders even if they know the ID; policy errors do not fail-open".

### 22.5. Failing to define who has permission

**Wrong:** "Admins can read data."

**Fix:** define which type of admin, which tenant, which action, and whether a support case/approval is required.

### 22.6. Ignoring async, cache, and alternate paths

**Wrong:** writing a requirement only for a single controller.

**Fix:** scope related exports, workers, caches, and admin APIs, or write separate sub-requirements.

### 22.7. Picking arbitrary numbers

**Wrong:** "Every critical incident handled within 1 minute" without assessment/approval.

**Fix:** provide risk rationale, target source, window, and measurement method.

### 22.8. Not specifying dependency failure behavior

**Wrong:** "If the policy engine fails, bypass it to preserve availability."

**Fix:** define failure behavior based on data class, risk, and authorized approval, avoiding accidental permission grants.

### 22.9. Confusing "Approved" requirement with "Verified" control

**Wrong:** reporting compliance achieved once a document is signed.

**Fix:** maintain separate design/implementation/operating statuses and evidence.

### 22.10. Ignoring legal and data context

**Wrong:** applying the same requirement to every purpose and jurisdiction.

**Fix:** have legal/privacy owners confirm applicability and version before making it mandatory in scope.

### 22.11. Closing requirements when tests are skipped

**Wrong:** green pipeline achieved by not running DAST/API negative tests.

**Fix:** distinguish PASS, FAIL, NOT RUN, BLOCKED, and INSUFFICIENT EVIDENCE.

### 22.12. Changing requirements without updating tests

**Wrong:** migrating from single-tenant to multi-tenant while keeping old tests.

**Fix:** perform impact analysis, reapproval, add cross-tenant cases, and retest.

### 22.13. Using exceptions to turn failure into pass

**Wrong:** missing MFA is risk-accepted, then the requirement is reported PASS.

**Fix:** keep gaps/exceptions/residual risk transparent under proper authority.

### 22.14. Requirements with no accountable person

**Wrong:** "The organization must manage secrets" without knowing who rotates, revokes, and verifies.

**Fix:** assign control owner, consumer, risk owner, verification owner, and review milestones.

## 23. Checklist for reviewing a security requirement before approval

- [ ] Has a stable ID, version, and clear title.
- [ ] Has source/rationale from threat, risk, policy, or confirmed applicable obligation.
- [ ] Identifies assets, data, actors, and trust boundaries.
- [ ] Has an implementation owner and properly roled reviewer/approver.
- [ ] Has conditions/triggers specifying when the requirement applies.
- [ ] Clearly states which component **must do what**.
- [ ] States what **must not happen** when risk exists.
- [ ] Specifies failure behavior when principal, policy, dependency, or context is missing.
- [ ] Has clear scope across endpoints/services/workers/environments.
- [ ] Avoids vague terms unless defined.
- [ ] Does not cram unrelated obligations into one sentence.
- [ ] Does not name only a tool while omitting the security property.
- [ ] Documents dependencies and applicability/exception conditions if needed.
- [ ] Has positive acceptance criteria ensuring legitimate business functions work.
- [ ] Has negative/boundary/bypass criteria aligned with the threat model.
- [ ] Has test or audit methods appropriate to the claim.
- [ ] If thresholds exist, states units, measurement points, windows, denominators, and approval sources.
- [ ] Has a plan to verify enforcement in the right environment/version.
- [ ] Reviewed for feasibility and conflicts with other requirements.
- [ ] Traceable to controls/design/implementation.
- [ ] Has test IDs and expected evidence references.
- [ ] Handles Not verified/Blocked/Insufficient evidence states separately.
- [ ] Has a risk treatment/exception process if unmet.
- [ ] Has review triggers when threats, APIs, data flows, identity, or applicable standards change.
- [ ] Assigns responsibility for updating requirements and re-verifying after changes.

A checklist helps catch omissions, but **does not replace design review, testing, and evaluating actual control effectiveness**.

## 24. Practice exercises

### Exercise 1 — Turn a vague statement into a requirement

Initial statement:

> "Order reports must be secure."

Determine:

1. What types of data are in the report?
2. Who is allowed to export?
3. Through which path and to which destination is it exported?
4. Where are tenant context and scope decided?
5. What is the behavior without authorization or destination approval?
6. What positive/negative tests are required?

**Reference answer:**

> For reports containing data labeled Confidential, the report service must check permissions per record and tenant against the verified principal, and confirm the destination is policy-approved before releasing the artifact; if permission is missing or a valid destination cannot be determined, the system must not issue a download link or send content externally.

### Exercise 2 — Spot a requirement mixing multiple obligations

Initial statement:

> "The application must use TLS, validate JWTs, encrypt the database, log all requests, and back up daily."

Split this into at least five requirements, each with its own scope, owner, and tests. Examine whether "daily backup" truly fits RPO/RTO and data classification or is merely an assumption.

**Hint:** separate transport, authentication, data-at-rest, audit, and recovery.

### Exercise 3 — Write negative tests

Requirement:

> "Support agents may read orders of assigned tenants, but must not read orders of other tenants."

Write tests for:

- Agent reads assigned tenant.
- Agent changes path ID to another tenant.
- Agent alters tenant header.
- Agent uses bulk export.
- Agent has assignment revoked while cache has not yet expired.

**Criteria:** do not check only HTTP status; inspect returned data, audit, cache, and resource ownership.

### Exercise 4 — From requirement to evidence

Build an RTM for the requirement "Revoked credentials must not be used to open new sessions", including:

- Source risk.
- Control owner.
- Token/credential type.
- Revocation semantics.
- Positive and negative tests.
- System of record.
- Evidence to retain.
- Retest trigger when the identity provider changes.

Do not mark "Verified" before test runs and reviews occur.

## 25. Self-check questions

1. How does a security requirement differ from a policy, control, implementation, and test case?
2. Why cannot "the application must be secure" be considered a quality requirement?
3. Why might a requirement be measurable yet still misaligned with risk?
4. What components are needed to make a requirement unambiguous and testable?
5. Why separate "must authenticate" from "must check object-level authorization"?
6. When should an outcome requirement be used, and when is a technology constraint also needed?
7. Why is a valid JWT insufficient to prove a user may view any order?
8. How does a threat model help write negative tests?
9. What is wrong with a requirement that lacks a clear risk/policy/obligation source?
10. Why must a requirement specify behavior when a policy decision cannot be determined?
11. When should default deny be used, and when is an approved degraded mode needed?
12. How do you distinguish approving a requirement from verifying control effectiveness?
13. Why does a mock repository test not prove RLS or DB isolation?
14. If a new bulk export API is built, how must existing tenant isolation requirements be re-evaluated?
15. Do Gherkin scenarios count as evidence that tests PASSED? Why?
16. To measure alert handling time, what elements must be defined?
17. What semantics must a session revocation requirement specify to be verifiable?
18. Why not apply one fixed retention duration or consent obligation to all data?
19. What types of gaps does an RTM help uncover?
20. If 15/20 requirements have evidence, can you say the system is 75% secure?
21. When a requirement conflicts with privacy minimization, how should it be resolved?
22. Why does risk acceptance not automatically make a requirement pass?
23. Under what impacts should a requirement change versions?
24. What events should a "log all secret access" requirement capture, and what must it exclude?
25. State three security requirements for an MFA change flow, each with one negative test.
26. Rewrite "Must have good encryption" into a statement with scope, baseline, and acceptance criteria.
27. Who is responsible for reviewing applicability, control design, tests, and residual risk?
28. What evidence is needed before concluding SEC-ORD-001 passes in production?

## 26. Summary

**Writing security requirements** transforms a risk, threat scenario, security objective, or applicable obligation into a **clear, scoped, accountable, and verifiable mandatory statement**. Good requirements describe **subject, condition, resource, required/prohibited behavior, failure behavior, and acceptance criteria**, while maintaining links to sources, controls, tests, and evidence. Prioritize **atomic, unambiguous, feasible, risk-driven, and testable** statements; avoid slogans, tools masquerading as objectives, unjustified thresholds, and missing owners. In **SECURITY_SECURITY_ASSURANCE**, requirements form the foundation for organizing **design reviews, security testing, audits, remediation, and retests**; every conclusion must specify scope, version, environment, and evidence level, distinguishing **Approved**, **Implemented**, and **Verified**. When architecture, threats, policies, or products change, requirements and verification matrices must also be updated to maintain continuous assurance.
