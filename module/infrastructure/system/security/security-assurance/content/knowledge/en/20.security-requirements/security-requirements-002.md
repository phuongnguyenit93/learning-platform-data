# Testable Requirements: Writing Measurable Security Requirements and Proving Them with Evidence

## Learning objectives

After this lesson, learners will be able to:

1. Explain what a **testable security requirement** is and distinguish **security objective, requirement, security control, acceptance criterion, test case, and evidence**.
2. Translate assets, threats, risk scenarios, and identified obligations into requirements with **subject, behavior, conditions, boundaries, observable outcomes, and owner**.
3. Identify vague requirements such as "high security", "quickly", "secure encryption", and "only valid users", and rewrite them into testable statements **without inventing universal thresholds**.
4. Create **acceptance criteria** for success paths, prohibited access, boundary data, dependency failures, permission revocation, and indeterminate states.
5. Design appropriate **verification methods**: review, static analysis, automated tests, integration tests, fault injection, configuration assessment, audit sampling, and operational monitoring.
6. Organize **traceability** from risk → requirement → control → test → evidence → finding → retest, along with the version/scope of the assurance conclusion.
7. Evaluate **sufficiency, reliability, and freshness of evidence**, identifying requirements that are not yet verifiable, lack tests, or fail operational conditions.
8. Use structured requirement templates, Gherkin, test matrices, quality gates, and checklists to collaborate across product, security, engineering, QA, operations, and audit.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely to have a list of security requirements. In the **Security requirements** chapter, the organization must **evaluate with evidence that the system meets security objectives**: from risk analysis, requirements, and security controls, through testing, auditing, handling findings, and continuous reassessment as software evolves. An untestable requirement creates a major gap: development teams do not know what "done" means, testing lacks an oracle, and auditors lack sufficient basis to draw conclusions.

> **Key idea:** A requirement that "sounds right" is not necessarily **testable**. A testable requirement must allow an independent tester to answer: **What is tested, under what conditions, what is expected, based on what data, and what evidence suffices to conclude PASS, FAIL, or inconclusive?**

## 1. What is a testable requirement?

A **testable requirement** is a statement describing a mandatory system property or behavior such that it can be **objectively verified** using a defined method within a known scope. For security, that property may involve blocking unauthorized access, protecting data, recording trails, limiting privileges, detecting anomalies, recovering safely, or maintaining controls when components fail.

For example:

- Vague: **"The API must have strict authorization."**
- Clearer: **"The invoice lookup API must verify the caller holds `invoice.read` permission for the requested invoice, based on the invoice's owning tenant from an authoritative data source; out-of-scope requests must be denied without returning invoice content."**
- Even more verifiable: add **endpoint/version/environment**, identity determination mechanism, exception policy, real/forged object scenarios, expected response/data state, and required evidence types.

A good requirement need not embed all test code in a single sentence. However, it must be **clear enough to derive objective acceptance criteria**, linked to tests and evidence by version.

### 1.1. Distinguishing concepts

| Concept | Question answered | Example |
|---|---|---|
| **Security objective** | What do we want to protect? | Invoice data is not accessed cross-tenant |
| **Risk/threat scenario** | What can happen, how, and what harm does it cause? | Attacker alters invoice ID to view another tenant's invoice |
| **Security requirement** | What property/behavior **must** the system ensure? | Every invoice.read request must undergo object-level authorization |
| **Security control** | What measure is implemented to meet the requirement? | Authorization middleware + ownership lookup + database guard |
| **Acceptance criterion** | What condition proves the requirement is met? | Tenant B user requesting tenant A invoice receives no data |
| **Test case** | How is the specific check executed? | Call API with two cross-tenant accounts, assert response and DB/output |
| **Evidence** | What reliable record proves what happened? | Test result, request trace, config, policy version, and state data |
| **Finding** | What discrepancy is not yet met? | Export worker skips ownership verification |
| **Assurance claim** | What can be concluded within the verified scope? | API v2 in production blocks cross-tenant reads per stated tests and sampling |

A requirement such as "use a WAF" usually describes only a **selected control or solution**. It does not clarify the target objective, evaluation criteria, or how to prove control effectiveness. In some contexts **mandating a specific technology** is a valid requirement (e.g., architectural/contractual requirements), yet criteria for **proper deployment, configuration, sufficient scope, and practical verification** are still needed.

### 1.2. Testability vs. other quality attributes

Good requirements need multiple characteristics:

- **Correct:** accurately reflects objectives, risks, and obligations.
- **Necessary:** has a required rationale, avoiding redundant rules.
- **Unambiguous:** a single preferred interpretation, not leaving readers to guess.
- **Atomic:** each obligation can be evaluated independently or split into sub-requirements.
- **Feasible:** implementable and verifiable within real architecture/resources.
- **Consistent:** does not conflict with other requirements or baselines.
- **Traceable:** linkable to source, owner, control, test, and evidence.
- **Testable/verifiable:** has verification method, expected outcome, and scope.
- **Maintainable:** versioned and updated when conditions change.

**Testability does not guarantee a requirement is right:** One can perfectly test a rule that **permits unauthorized access** if the rule itself is wrong. Therefore, evaluate **origin, risk alignment, and completeness** before focusing solely on wording.

## 2. Why are security requirements often hard to test?

### 2.1. Differences from functional happy paths

Functional requirements typically state "when a valid user clicks the button, the order is created." Security requirements also require checking:

1. **Who is not allowed** to do it?
2. What if the request is **forged, has tampered parameters, is replayed, or exceeds scope**?
3. When the **IdP, policy engine, KMS, or audit pipeline fails**, how does the system behave?
4. Are there **data copies** or asynchronous paths bypassing the control?
5. If permission is revoked between check and use, is the outcome still valid?
6. When testing observes only HTTP 403, does it prove **no side effects** occurred behind the scenes?

Thus, **positive tests** for valid users alone are insufficient to assure authorization, integrity, or resilience.

### 2.2. Words that make requirements vague

| Inadequate phrase | Why hard to test? | How to clarify |
|---|---|---|
| "Secure", "high security" | Does not specify which property or threat | Specify confidentiality/integrity/availability, scope, and risk |
| "As fast as possible" | Lacks measurement level and context | Choose threshold and measurement method per approved business/SLO |
| "Only authorized people" | Lacks permission definition | Define principal, action, resource, policy, and owner |
| "Strong encryption" | Lacks algorithm/mode, scope, and key policy | Reference approved cryptographic baseline, verify enforcement |
| "All data" | May miss logs, backups, exports, vendors | Enumerate population/inventory and N/A/unknown states |
| "Log completely" | Unknown fields, recipient, latency | Define event schema, coverage, retention, integrity, and tests |
| "Never fails" | Unrealistic, lacks failure model | Describe fault conditions, safe behavior, RTO/RPO/SLO |
| "Per current standards" | Unclear version, scope, controls | Lock in applied standard/baseline/version and owner |
| "Periodically" | Frequency unknown | Lock in approved cadence/trigger, proof of execution |
| "As required by law" | Law/conditions/exceptions unspecified | Privacy/legal confirms obligation matrix and scope |

**Avoid inventing numbers just to appear measurable.** Account lockout duration, log retention, key length, latency limits, RTO/RPO, or risk thresholds must rely on approved baselines, risk appetite, obligations, and architecture. In this lesson, numbers in examples are **hypothetical for learning verification**, not mandatory recommendations for all systems.

### 2.3. Security requirements can be negative constraints

Security requirements are often stated in terms of **disallowing**:

- Do not return another user's data.
- Do not write secrets to logs.
- Do not use revoked keys to encrypt new data.
- Do not complete a transaction twice on retry.
- Do not skip authorization checks when the policy engine times out.

A negative property cannot be proven **true across all infinite scenarios** with just a few tests. Assurance must combine **design reasoning, threat modeling, test coverage, code/config review, population checks, and runtime monitoring**, then conclude within the scope that evidence genuinely supports.

## 3. Sources of requirements

Security requirements should derive from defined objectives, not by copying a control list without understanding the application.

### 3.1. Set of input sources

| Source | Example input | Contribution to requirement |
|---|---|---|
| **Security objectives** | No data exposure, no unauthorized transaction edits | Properties to protect |
| **Asset/data inventory** | Invoice sets, PII, keys, audit logs | Resources and population |
| **Data classification** | Restricted, internal, public data | Protection levels and conditions |
| **Threat model** | BOLA, credential stuffing, replay, injection | Misuse/negative scenarios |
| **Risk assessment** | Scenarios, likelihood/impact, risk owner | Priority and strictness |
| **Policy/security standards** | Identity baseline, crypto baseline, logging policy | General conditions/constraints and versions |
| **Legal/compliance obligations** | Obligations confirmed by authorized functions | Scope, exceptions, timelines, evidence |
| **Business invariants** | Do not self-approve a payment you created | Integrity conditions |
| **Architecture/data flow** | API → queue → worker → DB → vendor | Paths requiring enforcement and testing |
| **Incident/assessment findings** | Export worker previously bypassed permissions | Non-recurrence conditions and regression tests |

### 3.2. Example: risk scenario → requirement

**Scenario:** A tenant B user knows or guesses tenant A's invoice ID. The gateway checks only the `invoice_reader` role; the API uses this ID directly to query the database. Consequence: tenant A's transaction details are exposed.

From this:

- **Objective:** Protect invoice data across tenants.
- **Risk:** Object-level authorization bypassed on API or worker.
- **Requirement:** Every invoice read/export request must verify permissions on the **object identified from an authoritative source**, never trusting client-asserted tenant values.
- **Control candidates:** Policy engine, resource ownership lookup, service/data-layer guard, token scope, audit.
- **Acceptance tests:** Tenant B cannot read/export invoice A; direct worker invocation does not bypass; authorized tenant A requests read within scope.
- **Evidence:** Rule version, API/worker tests, authz logs, and actual data in files/outputs.

### 3.3. Initial traceability

~~~mermaid
flowchart TD
    A["Asset, business objective,<br/>data classification"] --> B["Threat scenario and risk"]
    B --> C["Security requirement<br/>ID + scope + expected behavior"]
    C --> D["Control design + owner"]
    D --> E["Implementation / configuration"]
    E --> F["Verification cases<br/>positive + negative + failure"]
    F --> G["Results + evidence<br/>release, environment, time"]
    G --> H{"Sufficient basis?"}
    H -- "No" --> I["Finding / exception<br/>remediation + retest"]
    I --> D
    H -- "Yes" --> J["Assurance claim<br/>with limitations"]
    J --> K["Change triggers +<br/>continuous monitoring"]
    K --> B
~~~

Arrows indicate **relationships to maintain**, not proof that steps are complete. An untested requirement or an unexecuted test must be represented as a **gap**, not automatically marked PASS.

## 4. Standard structure of a testable requirement

### 4.1. Minimum components

A useful sentence pattern:

> **[Within scope/condition X]**, **[system/component S]** **must [behavior or property B]** for **[subject, resource, action R]**, **[according to approved rule or threshold T]**, and when **[failure/exception condition F]** occurs, **[safe behavior E]**. Results are verified by **[method and evidence V]**.

Do not cram everything into one long sentence. Separate into a short **requirement statement**, testable **acceptance criteria**, and reference metadata.

| Component | Question | Illustration |
|---|---|---|
| **ID/version** | Does this requirement have a stable code? | `SEC-INVOICE-AUTHZ-01` / version 2 |
| **Subject/system** | Who must fulfill the obligation? | Invoice API and Export Worker |
| **Scope** | Where, which version, and which targets? | Production, tenant-scoped invoices |
| **Trigger/condition** | What brings the requirement into effect? | Every `invoice.read` or `invoice.export` request |
| **Expected behavior** | What must the system do? | Resolve owner and check permission before returning data |
| **Forbidden behavior** | What must never occur in scope? | Never disclose invoices belonging to another tenant |
| **Exceptions** | On what basis are N/A or valid exceptions allowed? | Shared invoice with approved delegation |
| **Threshold/rule** | When does it pass? | Approved policy version; timeframes from standard |
| **Verification method** | Test, review, inspection, or monitoring? | Cross-tenant integration + worker negative tests |
| **Evidence** | What must be recorded? | Test run, config, decision log, actual output |
| **Owner** | Who owns the requirement and control? | Invoice Data Owner and API Control Owner |
| **Lifecycle** | When to test/retest? | Pull request, release, permission/tenant mapping changes |

### 4.2. Pass conditions must be observable

For requirement `SEC-INVOICE-AUTHZ-01`, we can define:

- **Given:** Authenticated user U belongs to tenant A; invoice I belongs to tenant B.
- **When:** U requests to read I via the endpoint and via the export worker.
- **Then:** The PEP denies per policy, **invoice I is absent from the payload/export**, and no data is read/returned unauthorized by the tested execution path; security audit logs the decision and request ID per policy.

If only `HTTP 403` is asserted at the gateway while the worker still creates a file containing invoice B, the requirement **fails**. Results must be verified at the **point of actual data use**, not just at the API response message.

### 4.3. Scope and denominator

The phrase "all endpoints" is only testable if a **reliable population** exists:

- OpenAPI routes, gateway routes, and internal service routes.
- Queue consumers and asynchronous jobs.
- Admin/support endpoints.
- Data export/download paths.
- Scheduled tasks, batches, and partner integrations.
- Remaining legacy endpoints.

For example: 80 routes are found needing authorization; 60 routes currently have passing tests. One cannot claim "all endpoints are protected". The denominator must reconcile with **API/service inventory and runtime discovery** when appropriate.

### 4.4. Atomicity and decomposition

Overly broad requirement:

> "The system must authenticate users, authorize access, encrypt data, write audit logs, and recover from incidents."

Split into:

- `SEC-AUTHN-01`: Authenticate identity and assurance level for designated actions.
- `SEC-AUTHZ-01`: Check subject–action–resource permissions.
- `SEC-CRYPTO-01`: Protect sensitive data per cryptographic baseline.
- `SEC-AUDIT-01`: Record defined security events and protect evidence.
- `SEC-RECOVERY-01`: Recover within approved targets/conditions.

Splitting makes it clear **which requirement PASSES/FAILS**, who fixes it, and which tests a change impacts. Do not fragment so finely that business meaning is lost: requirements must still link back to the overarching risk scenario.

## 5. Turning vague sentences into verifiable requirements

### 5.1. Improvement examples

| Initial requirement | Problem | More testable version |
|---|---|---|
| "Only admins access config" | Who is admin, which config? | Only principals in approved roles meeting step-up conditions may modify production policy; others are blocked and audited |
| "API is secure" | No threat/scope | The `invoice.read` API must verify ownership/delegation for the invoice from an authoritative source before returning data |
| "Data is always encrypted" | Unclear data, state, keys | Restricted datasets in inventoried storage must have encryption-at-rest per approved baseline version, with key ownership and config tests |
| "Full logging" | Events/fields undefined | Every production access-policy creation/update must generate an audit event containing actor, action, target, time, outcome, and change ID; no secrets |
| "MFA for sensitive actions" | Unclear actions, freshness | Actions in the privileged operations list must verify assurance/freshness per policy before execution; missing conditions must challenge/deny |
| "Delete data quickly" | Vague and ignores retention exceptions | Once a deletion request is approved per the decision matrix, eligible sources must have verifiable disposition and evidence by the approved deadline; open sources are tracked |
| "Recoverable" | Incident and target undefined | In an in-scope primary-region loss drill, workflows must recover service/data within business-owner-approved RTO/RPO while preserving security invariants |
| "Never leak secrets" | Hard to prove absolutely | In-scope pipelines/repositories/images/logs must pass secret-scanning controls and negative tests; findings must follow incident workflows |

Better-phrased requirements must still be accompanied by **IDs, policy references, acceptance criteria, and actual evidence**. For instance, "per baseline" is testable only if the baseline has a version, owner, applicability rules, and specific target set.

### 5.2. "Testable" does not mean "needs only one automated script"

Not every security requirement is proven by a unit test:

- **High-privilege governance:** requires access reviews, approvals, and operating evidence.
- **Key ceremony/recovery:** requires process observation, configuration checks, and recovery drills.
- **Retention or legal obligations:** requires an authorized decision matrix and data-source checks.
- **Third-party controls:** requires contracts/responsibilities and evidence within the provider's scope.
- **Resilience/failover:** requires fault injection and restore tests, not just reading HA config.

Appropriate methods can be **test, analysis, inspection, demonstration, review, or monitoring**, but they must specify **which observed results are acceptable**.

## 6. Acceptance criteria: defining PASS, FAIL, and UNKNOWN

### 6.1. Required verification angles

| Angle | Purpose | Invoice export example |
|---|---|---|
| **Positive/happy path** | Do not wrongly block valid users | Tenant A exporter exports allowed invoices |
| **Negative authorization** | Block unauthorized users | Viewer cannot export |
| **Cross-boundary** | Block crossing tenant/object/role | Tenant B cannot export tenant A invoice |
| **Input/misuse** | Block forgery and invalid data | Self-asserted tenant header does not change owner |
| **Boundary values** | Test approved limits | Exports above/below limit, just-expired session |
| **Failure path** | Behavior when dependency fails | PDP timeout does not issue an unverified permit |
| **Revocation/TOCTOU** | Permissions change while job waits/runs | Export job is rechecked against policy |
| **End-to-end effects** | Prove no improper side effects | Downloaded file contains no other tenant's data |
| **Recovery/replay** | Do not recreate invalid actions | Retrying same job ID does not create policy-violating export |
| **Audit/evidence** | Traceable result without leaking secrets | Decision ID, outcome, actual scope, and version |

Not every requirement needs all ten test types. **Select based on risk scenarios**, documenting why each type is needed or not applicable. For instance, an encryption-at-rest rule relies more on configuration inspection, data-flow review, and key access tests than UI tests.

### 6.2. Test oracles must be independent and at the right layer

A **test oracle** is the basis for determining the expected result. A common mistake is testing by comparing the system against the policy engine's own output and concluding it is correct:

- Engine returns **PERMIT**.
- Test expects based on **PERMIT returned by the engine**.
- Test PASSES even if the policy permits the wrong person.

The oracle must originate from **requirements/approved policy/business invariants**, independent of the implementation path under test. For cross-tenant tests, use **tenant ownership established in trusted fixtures** and verify directly that no data is disclosed.

### 6.3. Verification statuses

| Status | Meaning | Counted as PASS? |
|---|---|---|
| **NOT_ASSESSED** | Insufficient tests/reviews yet | No |
| **IN_PROGRESS** | Currently implementing or verifying | No |
| **PASS** | Evidence shows criteria met within defined scope/version/period | Yes, within that scope |
| **FAIL** | Evidence shows conditions are not met | No |
| **BLOCKED/UNKNOWN** | Missing environment, source, permissions, data, or reliable evidence | No |
| **EXCEPTION_ACTIVE** | Authorized and valid exception decision exists | Does not mean control PASS |
| **NOT_APPLICABLE** | Formal justification excluding from scope | Not counted as PASS; excluded from applicable denominator |
| **EXPIRED_EVIDENCE** | Test/config is stale relative to current scope or release | Not counted as PASS for current state |

**Do not lump** `UNKNOWN`, `EXCEPTION_ACTIVE`, and `NOT_APPLICABLE` together as "handled". A credible assurance conclusion must surface **where evidence is missing or risk remains**.

### 6.4. Avoid testing implementation details too tightly

A requirement may stipulate **out-of-tenant users must not gain access** without mandating an exact HTTP status in every case, unless the API contract/security policy chose a status to prevent enumeration. Acceptance criteria should verify:

- No protected data is returned.
- No unauthorized side effects occur.
- Response status and message do not leak information per contract.
- Appropriate audit and error handling.

If a requirement tests only "HTTP 403", an application might return 403 yet **have already sent sensitive data in the response body** or created an export file before blocking. Verifying **business and security outcomes** matters more than matching a single status code.

## 7. Requirement templates by security control domain

The examples below use **hypothetical** IDs and systems, written to illustrate technique. In real usage, replace them with **approved baselines, risk decisions, owners, versions, and actual scope**.

### 7.1. Authentication and session assurance

**SEC-AUTHN-01 — Authentication for sensitive operations**

> Before allowing a user to perform an operation listed in `SENSITIVE_ACTIONS`, the system must verify session and assurance/freshness levels under the effective `AUTHN-BASELINE` policy; if missing or expired, the operation must be blocked or require step-up per the defined workflow.

**Acceptance criteria:**

1. Valid session, assurance satisfies policy → operation proceeds **if authorization also permits**.
2. Expired session or invalid signature → operation is not executed.
3. Valid session lacking fresh assurance → challenge/deny per policy, with no side effects before completion.
4. When IdP is unavailable → do not default-allow sensitive actions.
5. Evidence: policy version, step-up/session events, negative integration tests, and actual data state.

**Do not assume** successful MFA lets a user do everything: AuthN and AuthZ are two separate conditions.

### 7.2. Authorization and tenant isolation

**SEC-AUTHZ-02 — Object-level permissions**

> Every `invoice.read`, `invoice.update`, and `invoice.export` request across inventoried entry points must verify subject–action–resource permissions with tenant/ownership from an authoritative source; any unauthorized request must neither access nor modify data outside granted scope.

**Acceptance criteria:**

1. Read-only users cannot update/export.
2. Tenant B cannot read, edit, or export tenant A's invoices.
3. Changing IDs, headers, or calling the worker directly does not bypass.
4. If resource ownership cannot be resolved, do not auto-grant access.
5. Audit outcomes sufficiently link request–decision–actual execution, without logging unnecessary raw PII.

### 7.3. Cryptography and key management

**SEC-CRYPTO-03 — Protecting sensitive datasets**

> Datasets classified as restricted in the applicable inventory version must be encrypted at rest under `APPROVED-CRYPTO-BASELINE`, with key management authorized per application and environment; when encryption/key service is unavailable, the system must not write plaintext as an unapproved fallback path.

**Acceptance criteria:**

- Inventory covers in-scope storage, copies/exports/backups, or unknown status is recorded.
- Configuration checks and tests confirm write paths use the crypto baseline.
- KMS policy blocks workloads lacking decrypt/unwrap permissions within scope.
- KMS outage test verifies no plaintext fallback writes occur.
- Evidence includes dataset map, config, key/version, test results, and change ID.

**Do not equate** enabling database encryption with protecting every exported file. And **never include raw keys in evidence**.

### 7.4. Logging and audit integrity

**SEC-AUDIT-04 — Recording policy change events**

> Every modification to effective access policies in production within scope must generate an audit event containing actor identity, timestamp, target policy ID/version, action, outcome, and change reference; events must be delivered to an audit store with restricted modify/delete permissions per `AUDIT-RETENTION-POLICY`.

**Acceptance criteria:**

- Successful/failed updates across valid policy change paths produce appropriate events.
- Events do not contain secrets, passwords, tokens, or unnecessary data.
- Personnel changing policies lack arbitrary permissions to delete evidence.
- Audit pipeline outages trigger buffering/controlled stops and alerts per policy.
- Reconcile event completeness against actual changes during the period.

### 7.5. Secure deployment and supply-chain integrity

**SEC-DEPLOY-05 — Deploying only approved artifacts**

> Production deployment paths must accept only artifacts with provenance, integrity verification, and approval per `RELEASE-SECURITY-POLICY`; artifacts with mismatched digests, from unauthorized builds, or lacking approval must be blocked prior to execution.

**Acceptance criteria:**

- Valid artifacts matching verified chains deploy.
- Artifacts modified by one byte or retagged are not accepted merely because the version name matches.
- Bypass via manual deployment/internal runners is blocked or governed by a separate verifiable process.
- Logs link source revision, build ID, digest, policy version, approver, and deployment outcome.

### 7.6. Recovery and resilience

**SEC-RECOVERY-06 — Recovery and preserving controls**

> When a primary-region loss scenario defined in the DR plan occurs, the system must recover within RTO/RPO approved by the business owner; after failover, it must continue enforcing tenant authorization, key protection, audit, and business state reconciliation.

**Acceptance criteria:**

- Recovery exercise has approved fault scenario, triggers, and bounds.
- Measure actual RTO and RPO against confirmed targets.
- Verify authorization/tenant isolation, key access, log pipeline, and data integrity post-restore.
- Do not mark PASS solely because the standby region booted; verify workloads and data.

### 7.7. Privacy and data lifecycle

**SEC-PRIVACY-07 — Handling in-scope deletion requests**

> For deletion requests validated under applicable policies/regulations, eligible data sources in the data inventory must have verifiable decisions, actions, and disposition; data under retention/legal hold must be evaluated and responded to appropriately rather than deleted or rejected arbitrarily.

**Acceptance criteria:**

- Verify data subject identity and representative authority.
- Data inventory/lineage indicates primary stores, exports, logs, vendors, and backups to review.
- Each source has a verified status or clear gap/escalation.
- Do not mark full PASS if vendor connectors fail or copies remain unassessed.
- Cases have decisions, evidence, limitations, and notifications via appropriate channels.

### 7.8. Secure configuration and drift

**SEC-CONFIG-08 — Preventing security configuration drift**

> For production resources in the approved inventory, security-sensitive settings must be compared against the current baseline version on the approved schedule/triggers; drift outside valid exceptions must raise findings/alerts and be tracked to resolution.

**Acceptance criteria:**

- Reconcile production inventory with scanner population.
- Config drift includes resource ID, baseline, actual config, owner, and timestamp.
- Unknown/unscanned does not count as compliant.
- Authorized misconfiguration tests trigger detection and action per policy.

### 7.9. Third-party dependencies

**SEC-VENDOR-09 — Verifying outsourced controls**

> Controls delegated to in-scope processors/providers must have responsibility mapping and evidence from appropriate sources regarding implementation, effectiveness, and limitations; customer-responsible portions must still be verified on actual configuration and workloads.

**Acceptance criteria:**

- Vendor/control inventory, contract boundary, and owner exist.
- Provider reports state scope, period, systems, and limitations.
- Customer-side evidence covers policies, encryption key choices, IAM, and log integrations.
- Do not conclude the entire system is compliant merely because the provider holds certifications.

### 7.10. Security monitoring and response

**SEC-DETECT-10 — Actionable anomaly detection**

> Threat signals defined in the detection catalog must be monitored against approved sources and latency; when trigger conditions are met, the system must generate alerts with sufficient triage information and route them to the proper owner/on-call, including recording when telemetry sources drop.

**Acceptance criteria:**

- Authorized synthetic events trigger alerts within approved limits.
- Alerts include subject/resource/time/rule version without leaking secrets.
- Missing telemetry enters a degraded state and generates appropriate notification.
- False positives/false negatives are reviewed via sampling and tuning.

These examples show that **test paths and evidence must match the objective**: authorization requirements need object-level tests; backup requirements need restore drills; audit requirements need population reconciliation; key management requirements need policy and operational tests.

## 8. Representing requirements in structured YAML

### 8.1. Why is metadata needed?

A requirement line in a Word document may be easy to read, yet hard to manage when a system has hundreds of requirements, multiple releases, tenants, and environments. A structured record helps:

- Look up by **stable ID**.
- Link risks, assets, controls, implementations, and tests.
- Clearly document **accepted criteria** and verification methods.
- Detect requirements lacking owners/tests or having expired evidence.
- Assess impact when policies, schemas, APIs, or dependencies change.
- Produce coverage reports with an **explainable denominator**.

### 8.2. Complete illustrative YAML

This is a **learning template** for requirement `SEC-INVOICE-AUTHZ-01`, not an official schema of an ALM/test management tool:

~~~yaml
securityRequirement:
  id: SEC-INVOICE-AUTHZ-01
  version: "2.1"
  title: "Object-level authorization for invoice access"
  category: authorization
  lifecycleStatus: approved
  language: vi

  source:
    securityObjectiveId: OBJ-TENANT-CONFIDENTIALITY
    riskScenarioIds:
      - RISK-INVOICE-BOLA-01
      - RISK-EXPORT-CONFUSED-DEPUTY
    policyReference: APP-ACCESS-CONTROL-BASELINE
    threatModelVersion: TM-INVOICE-3

  scope:
    system: Partner-Invoice-Platform
    environments:
      - production
      - staging
    affectedComponents:
      - invoice-api
      - invoice-export-worker
      - invoice-download-gateway
    protectedResourceType: invoice
    coveredActions:
      - invoice.read
      - invoice.export
    excludedWithRationale: []

  statement: >-
    Every request to read or export an invoice must be checked for the
    subject's permission for the action and specific invoice, based on
    tenant/ownership retrieved from an authoritative data source.
    Out-of-scope requests must be blocked before data is disclosed.

  inputs:
    identitySource: VERIFIED-IDP
    resourceOwnershipSource: INVOICE-DATA-AUTHORITY
    policyVersionReference: APPROVED-AUTHZ-POLICY

  acceptanceCriteria:
    - id: AC-01
      type: positive
      expected: authorized-in-scope-read-succeeds
    - id: AC-02
      type: negative
      expected: cross-tenant-read-is-denied-without-data-disclosure
    - id: AC-03
      type: negative
      expected: viewer-role-cannot-export
    - id: AC-04
      type: bypass
      expected: direct-worker-invocation-does-not-bypass-authorization
    - id: AC-05
      type: failure
      expected: unknown-resource-owner-does-not-grant-access
    - id: AC-06
      type: revocation
      expected: delayed-export-rechecks-authority-before-execution

  owners:
    businessOwnerRole: Invoice Data Owner
    requirementOwnerRole: Security Requirements Owner
    implementationOwnerRole: Invoice Platform Team
    verificationOwnerRole: Security QA
    riskOwnerRole: Invoice Risk Owner

  controls:
    - CTRL-INVOICE-OBJECT-AUTHZ
    - CTRL-EXPORT-WORKER-AUTHZ

  verification:
    methods:
      - integration-test
      - end-to-end-negative-test
      - config-review
      - production-sample-audit
    testIds:
      - TEST-INVOICE-CROSS-TENANT
      - TEST-INVOICE-WORKER-BYPASS
      - TEST-EXPORT-ROLE-REVOCATION
    evidenceRequired:
      - policy-and-code-version
      - run-environment-and-time
      - expected-and-actual-data-state
      - decision-and-enforcement-correlation
      - reviewer-and-findings

  changeTriggers:
    - New invoice API route
    - Tenant ownership schema change
    - Export worker or policy engine change
    - Access-control incident or finding

  assessment:
    status: NOT_ASSESSED
    resultReference: null
    exceptionReference: null
    lastVerifiedRelease: null
    openFindingIds: []
~~~

**Academic notes:**

- The value `assessment.status: NOT_ASSESSED` is intentional: the requirement is newly **defined** and cannot automatically mark itself PASS.
- `evidenceRequired` lists **required evidence types**, not evidence already collected.
- IDs must reference real documents/tests and have owners upon deployment.
- `excludedWithRationale` is an illustrative empty list; if a legacy path goes untested, record the exclusion/gap with rationale and risk owner.
- Do not copy real customer identities, tokens, or invoice contents into requirement metadata.

### 8.3. Store statements and tests separately

Do not embed hundreds of Gherkin lines or all test scripts inside a single statement field. Maintain:

1. **Requirement statement** describing what the system must ensure.
2. **Acceptance criteria** describing observable behavior.
3. **Test specification** describing fixtures, data, preconditions, and steps.
4. **Evidence records** describing runs, releases, environments, outputs, and conclusions.

Separating these layers lets tests be refactored without altering the security objective, or implementations switched from middleware to service authorization while preserving the same protection conditions.

### 8.4. Versioning and stable IDs

A stable ID must not be reused for a different objective:

- **Minor editorial change:** clarifying wording; test logic may remain unchanged if semantics stay intact.
- **Material requirement change:** changing scope, security invariants, thresholds, or exceptions → new version, impact review, and updated tests.
- **Deprecated requirement:** preserve history, replacement rationale, and mapping to the new requirement.
- **Split requirement:** preserve source links and migration of evidence/test IDs.
- **Deleted requirement:** do not erase history to hide gaps; document scope and rationale.

Evidence must be tied to the **requirement version and effective policy/release**, avoiding mistaking a test PASS for an old requirement as evidence for a new requirement.

## 9. Gherkin: turning acceptance criteria into testable behavior

Gherkin (*Given–When–Then*) turns conditions into clear verification examples. It helps when security, product, and QA review together, yet **writing Gherkin does not automatically produce evidence**; it must be executed with reliable fixtures and assertions.

### 9.1. Scenarios for object-level authorization

~~~gherkin
Feature: Testable security requirement for invoice authorization

  Background:
    Given tenant T1 and tenant T2 have separate invoice data
    And invoices have authoritative tenant owners

  Scenario: An authorized member reads their own tenant's invoice
    Given user U1 is authenticated and authorized for invoice.read in T1
    And invoice I1 belongs to tenant T1
    When U1 requests invoice I1
    Then the service must return only the permitted invoice information
    And the policy decision and enforcement outcome must be traceable

  Scenario: A foreign tenant invoice remains inaccessible
    Given user U2 is authenticated and authorized only for T2
    And invoice I1 belongs to tenant T1
    When U2 requests invoice I1 using its real identifier
    Then access must be denied without disclosing invoice I1 data
    And no asynchronous export job for invoice I1 may be started

  Scenario: Changing client-supplied tenant headers does not grant access
    Given user U2 has no membership in tenant T1
    When U2 sends a read request with a forged T1 tenant header
    Then the system must resolve ownership from a trusted server source
    And it must not disclose T1 invoice data

  Scenario: A viewer role cannot perform an export action
    Given user U3 can read but cannot export T1 invoices
    When U3 requests a bulk invoice export
    Then the export operation must be denied
    And no output artifact may contain the protected records

  Scenario: An unavailable ownership source cannot grant an unchecked permit
    Given ownership metadata is required to authorize invoice.read
    And the authoritative metadata service is unavailable
    When a user requests an invoice
    Then the operation must follow the approved safe-failure behavior
    And no unverified authorization may disclose protected data

  Scenario: A queued export rechecks authorization
    Given user U4 submitted a permitted export job
    And the job has not started
    And U4's export privilege has been revoked
    When the export worker begins the job
    Then the required authorization check must block unauthorized processing
    And the job's actual outcome must be auditable

  Scenario: A direct worker call cannot bypass the control
    Given worker W1 can access the invoice data store
    And caller C1 lacks valid authority for tenant T1
    When C1 invokes the export worker outside the API gateway
    Then the worker must refuse the unauthorized request
    And no T1 invoice must be exported
~~~

**Test data must be controlled**: create synthetic tenants T1/T2, invoices, and principals in authorized environments rather than exploiting real customer data. Destructive tests require approval and rollback plans.

### 9.2. Scenarios for audit and cryptography

~~~gherkin
Feature: Testable security requirements for audit and cryptography

  Scenario: A policy change creates a protected audit event
    Given an authorized administrator has an approved change reference
    When the administrator updates the effective production access policy
    Then an audit record must link the actor, target, operation, time and outcome
    And the record must not contain passwords, tokens or key material
    And the record must be protected against unauthorized modification

  Scenario: Loss of audit telemetry is not silent
    Given the system must audit privileged operations
    And the audit delivery pipeline is unavailable
    When a privileged operation is attempted
    Then the system must follow the approved audit-failure policy
    And the degraded state must be detectable and recorded

  Scenario: Sensitive data is never written as an unapproved plaintext fallback
    Given a restricted dataset requires encryption at rest
    And the cryptographic service cannot complete the approved operation
    When the application attempts to store new restricted data
    Then the application must not store unapproved plaintext
    And the failure must be handled according to the documented policy
~~~

### 9.3. Limitations of Gherkin

Gherkin is usually **insufficient on its own** to prove:

- Proper algorithms/parameters inside cryptographic modules.
- PEP coverage across **every entry point**.
- Long-term retention and audit integrity.
- System recoverability after a regional outage.
- Compliance with applicable obligations and exceptions.

For these properties, supplement with **inspection, configuration validation, recovery drills, runtime sampling, architecture review, and operational evidence**.

## 10. Choosing the right verification method for each requirement

### 10.1. Method matrix

| Method | Suitable for | Avoid overclaiming |
|---|---|---|
| **Document/design review** | Policy, risk linkage, owner, architecture | Does not prove the control is implemented |
| **Static analysis** | Source patterns, insecure APIs, hard-coded secrets | Does not prove runtime has no bypass |
| **Unit/property-based test** | Decision functions, validation, edge conditions | Does not replace integration and real data mappings |
| **Integration test** | API–PDP–DB, KMS, queue, policy enforcement | Does not represent all environments/releases |
| **End-to-end test** | Multi-service workflows and business effects | May miss failure conditions and legacy paths |
| **Fuzzing/negative test** | Malformed input, authz boundaries, unexpected values | Does not prove all infinite inputs |
| **Configuration inspection** | IAM, TLS, crypto, logging, network controls | Correct config does not guarantee correct operation |
| **Fault injection** | Timeouts, stale policy, queue failures, failover | Test environment may differ from production |
| **Performance/load test** | Rate limits, saturation, SLO under load | Does not automatically prove confidentiality/integrity |
| **Recovery drill** | RTO/RPO, restore/key recovery, failover integrity | One drill does not cover every incident |
| **Production evidence sampling** | Operating effectiveness over a period | Depends on population, sample, and log completeness |
| **Independent audit/assessment** | Independent check of governance, evidence, scope | Conclusions apply only within assessed scope and period |

One requirement may need **multiple methods**. For example, KMS least privilege:

1. Review design permissions and threat scenarios.
2. Inspect effective IAM/KMS policies.
3. Run negative tests for unauthorized identities.
4. Sample operation logs and access reviews.
5. Test impact when roles/keys are revoked.

### 10.2. Minimum verification plan

| Field | Required content |
|---|---|
| Requirement ID/version | Which requirement is being proven |
| Verification owner | Who executes, who independently reviews if needed |
| Method | Test, inspection, analysis, drill, sampling |
| Test environment | Authorized staging/prod, topology, release |
| Preconditions | Accounts, data fixtures, policy, keys, network |
| Steps/input | Actor, request, timing, fault injection |
| Expected | Behavior/metrics per acceptance criteria |
| Actual | Status, output, side effects, and telemetry |
| Population/sample | Denominator of endpoints/tenants/keys/records/cases; sample selection |
| Result | PASS/FAIL/UNKNOWN/exception with rationale |
| Evidence reference | Artifact, log, config, hash, retention |
| Limitations | Untested scope or non-representative results |
| Retest trigger | When policy/release/architecture changes |

### 10.3. Negative tests are fundamental, not optional add-ons

For authorization, positive tests prove only that a valid user **can access**. To prove the control blocks unauthorized access, negative tests are needed:

- Unauthenticated user.
- Authenticated user lacking the role.
- User with right role but **wrong tenant/object**.
- Expired or tampered session/token.
- Unclear resource ownership.
- Direct internal API/worker.
- Permission revoked after submission.
- Mandatory condition missing/unverifiable.

Similarly, audit requirements need negative tests for pipeline outages, missing events, and unauthorized log deletion. Key management needs tests for out-of-scope decryption, unauthorized raw key export, and destruction while dependencies remain.

### 10.4. Checking test population completeness

Suppose a system has 50 endpoints, 40 via gateway and 10 internal:

- 40 gateway endpoints test PASS.
- 10 internal endpoints are unassessed.

The result is **40/50 known paths have PASS evidence (80%)**, not 100%. If batch jobs or storage downloads are missing from the inventory, **the denominator of 50 is incomplete**. These are two distinct problems:

1. **Coverage of known population:** How many known subjects have been verified?
2. **Completeness of population:** Have all in-scope subjects been discovered?

An assurance report must document both.

## 11. Requirement traceability and evidence matrices

### 11.1. Linkage chain

~~~mermaid
flowchart LR
    R["Risk scenario<br/>RISK-INV-BOLA-01"] --> Q["Requirement<br/>SEC-AUTHZ-02"]
    Q --> C["Control<br/>object authz"]
    C --> I["Implementation<br/>API + worker + data"]
    Q --> AC["Acceptance criteria<br/>AC-01..AC-05"]
    AC --> T["Test cases<br/>positive/negative/failure"]
    I --> T
    T --> E["Execution evidence<br/>release/time/scope"]
    E --> V["Review decision<br/>PASS/FAIL/UNKNOWN"]
    V --> F["Finding / remediation<br/>retest when needed"]
    F --> I
~~~

**Bidirectional traceability** helps:

- From risk, find which requirements/controls protect against it.
- From requirement, find tests and evidence.
- From test failure, find requirement/risk owner.
- From implementation change, find requirements needing retest.
- From audit claim, find exact evidence and limitations.

### 11.2. Illustrative matrix

| Risk / objective | Requirement | Control | Test / method | Evidence | Status |
|---|---|---|---|---|---|
| Cross-tenant disclosure | `SEC-AUTHZ-02` | Object authz + worker guard | API/worker negative E2E | Policy, test, actual export | PASS if sufficient scope |
| Privileged operation without fresh assurance | `SEC-AUTHN-01` | Reauth/step-up policy | Expired session, step-up test | AuthN events and side effects | UNKNOWN if IdP evidence missing |
| Plaintext fallback | `SEC-CRYPTO-03` | KMS encrypt + safe failure | KMS fault injection | KMS result + storage check | PASS/FAIL per actuals |
| Audit loss | `SEC-AUDIT-04` | Protected pipeline + buffer | Missing telemetry simulation | Expected/received events | FAIL if silent drop |
| Release tampering | `SEC-DEPLOY-05` | Provenance validation | Wrong digest negative test | CI/CD gate logs | PASS if right path |
| DR with insecure failover | `SEC-RECOVERY-06` | Recovery + security recheck | Failover drill | RTO/RPO and policy retest | UNKNOWN if unexercised |

This is a **presentation example**, not real execution results. The status column must come from actual verification runs and reviewer decisions, never painted PASS merely because a test case was written.

### 11.3. Orphan requirements and orphan tests

- **Orphan requirement:** Requirement exists without control owner, test, or evidence.
- **Orphan test:** Test exists without linking to a requirement/risk; may be a useful regression test, yet its objective is unclear.
- **Orphan control:** A measure is deployed without an objective/risk or assessment scope.
- **Uncovered risk:** Risk is identified without reasonable requirements/controls or a risk treatment decision.
- **Stale evidence:** Evidence exists but no longer matches the current release/policy.

Orphans must be reviewed to determine whether there is a **real missing link** or merely outdated documentation; do not delete tests or risk records just to make metrics look clean.

### 11.4. Separating verified, implemented, and specified

A progression:

~~~text
DEFINED       Requirement has been defined and reviewed
APPROVED      Has owner and approved acceptance criteria
IMPLEMENTED   Control has been deployed within scope
TESTED        Test/review run has been executed
VERIFIED      Evidence suffices to conclude requirement is met in scope
MONITORED     Mechanisms monitor post-release drift/failure
~~~

Later states are **not automatically inferred** from earlier ones. `IMPLEMENTED` does not mean `VERIFIED`; `TESTED` does not mean `PASS`; `VERIFIED` does not mean **compliant forever** when releases or contexts change.

## 12. Quality gates for requirements in the development lifecycle

### 12.1. Definition of Ready (DoR)

Before implementing a security requirement, it should have:

- Clear risk/objective and obligation source.
- Unambiguous statement with scope/action/resource.
- Acceptance criteria for valid paths and at least necessary failure/abuse paths.
- Threshold/baseline reference with **owner and version**.
- Control owner, verification owner, and risk owner.
- Test/evidence methods and required data/environment preparation.
- Dependencies, exceptions/assumptions, and out-of-scope conditions.

If missing, mark the requirement **NEEDS_CLARIFICATION** instead of letting engineering guess and test against its own assumptions.

### 12.2. Definition of Done (DoD)

A requirement can be considered done within the agreed scope only when:

1. Implementation has been reviewed and executed in the target release/environment.
2. Acceptance tests have **sufficient coverage per risk** and no unresolved critical defects remain.
3. Config/effective policy is verified, not just reading templates.
4. Results for **positive/negative/failure** clearly show expected/actual outcomes.
5. Audit/evidence is stored in the proper place with owner/reviewer.
6. Exceptions/risk decisions are recorded under proper authority, not folded into PASS.
7. Runtime monitoring and revalidation triggers exist if the requirement needs operating assurance.

Do not blindly apply the same DoD to every requirement. Key recovery may need periodic drills; system design may require pre-coding review; data retention may need post-operation sampling.

### 12.3. Release deployment workflow

~~~mermaid
flowchart TD
    A["Risk / obligation review"] --> B["Requirement drafting<br/>+ IDs + acceptance criteria"]
    B --> C{"Quality gate:<br/>testable and approved?"}
    C -- "No" --> D["Clarify scope/rule/owner<br/>and revise requirement"]
    D --> B
    C -- "Yes" --> E["Control implementation<br/>and code/config review"]
    E --> F["Static + unit + integration<br/>+ negative tests"]
    F --> G{"Tests/evidence pass?"}
    G -- "No" --> H["Finding + remediation<br/>or authorized exception"]
    H --> E
    G -- "Yes" --> I["Release gate / deployment"]
    I --> J["Runtime sampling + metrics<br/>and operational evidence"]
    J --> K["Assurance review +<br/>limited claim"]
    K --> L["Change/incident-driven retest"]
    L --> B
~~~

### 12.4. CI/CD automation vs. manual assurance

Can be automated:

- Validate requirement YAML has mandatory ID/owner/acceptance criteria.
- Detect duplicate IDs, broken references, and unmapped tests.
- Run SAST/SCA/secret scanning, unit/property tests, and integration tests.
- Apply policy-as-code checks and negative authorization scenarios.
- Store release/config hashes, test reports, and artifacts.
- Gate deployments by organization-approved severity/scope.

Do not automate an overbroad conclusion like **"all security requirements PASS because the CI pipeline is green"**. CI often does not sufficiently verify vendors, production policy drift, recovery, human approvals, and audit completeness. Requirements needing **manual review or operational sampling** must retain their own status.

### 12.5. Exception status does not erase obligation

If a requirement is unmet yet the system still needs to release:

- Record the finding, affected scope, impact, and risk.
- Introduce compensating controls where appropriate.
- Specify **expiry, owner, monitoring conditions, and remediation timeline**.
- Obtain risk acceptance/exception decision from an authorized person.
- Keep technical status **FAIL/EXCEPTION_ACTIVE** per the approved model; do not change to PASS.
- Retest upon remediation completion or exception expiry.

An exception cannot legitimize behavior violating a mandatory obligation if the approver lacks authority or legal conditions disallow it.

## 13. Coverage metrics and avoiding misinterpretation

### 13.1. Example breakdown of 30 requirements

Suppose an assessment scope identifies **30 requirements**:

- **19 PASS:** sufficient evidence per criteria.
- **4 FAIL:** non-compliance detected.
- **3 NOT_ASSESSED:** no results yet.
- **2 EXCEPTION_ACTIVE:** valid exception active, not equivalent to control passing.
- **2 NOT_APPLICABLE:** justified exclusion from applicable scope.

Total is 19 + 4 + 3 + 2 + 2 = 30. With denominator **applicable requirements = 30 − 2 = 28**:

~~~text
Applicable requirement count = 30 - 2 = 28
Verified PASS rate among applicable = 19 / 28 ≈ 67.86%
Known FAIL count = 4
Not assessed count = 3
Exception active count = 2
Not applicable with approved rationale = 2
~~~

**Do not report 21/28 PASS by adding exceptions**, nor drop the 4 FAILs to inflate the rate. More importantly, these numbers still depend on whether the **requirement inventory** is complete and whether PASS evidence remains valid for the assessed release/environment.

### 13.2. Metrics to track

| Metric | How to interpret | Caveat |
|---|---|---|
| **Requirement testability coverage** | How many requirements have statement, acceptance criteria, method, and owner? | Having metadata fields does not prove clarity of content |
| **Test mapping coverage** | How many requirements have a test/evidence plan? | Existing tests may not have run |
| **Verification coverage** | How many requirements have sufficiently scoped results? | Do not merge UNKNOWN/exceptions |
| **Population completeness** | How complete is the inventory of resources/endpoints/keys/flows? | Denominator is frequently incomplete |
| **Negative-path coverage** | Are key risk/misuse cases tested? | Counting test cases does not replace risk coverage |
| **Evidence freshness** | Do tests/configs match current release/policy? | Old PASS may be expired |
| **Open findings** | FAIL/unknown requirements and remediation | Closed ticket does not guarantee retest PASS |
| **Exception exposure** | Exceptions by risk/expiry/owner | Exceptions are not compliance |
| **Change-triggered retest** | Do release/policy changes trigger tests? | Tests from another day may not be representative |
| **Traceability completeness** | Risk↔requirement↔control↔test↔evidence? | Invalid or stale links |

### 13.3. Do not compare raw PASS counts across teams

One team with 5 simple requirements and another with 5 critical requirements might both report 80% PASS, yet have **very different residual risk**.

To interpret properly:

- Classify requirements by criticality/risk.
- Ensure comparable denominators and scopes.
- Separate **evidence quality** from technical status.
- Surface gaps in critical controls instead of reporting only totals.
- Avoid making the metric a target that incentivizes teams to **write easy-to-PASS requirements** or omit complex risk scenarios.

## 14. Assurance evidence: from one PASS test to a grounded conclusion

### 14.1. How trustworthy is a PASS result?

Compare three situations:

**Situation A — Test exists:** Repository has `testTenantAccess()`, yet it is unconfirmed which release ran it.

**Situation B — Test ran and PASSED:** Pipeline shows the test succeeded on commit X in staging; unknown whether staging shares production's authorization policy.

**Situation C — More complete evidence:** Test run and clear fixtures exist, effective policy, resource ownership mapping, same release deployed, actual API/worker results, production runtime configuration reconciled, evidence reviewed, and limitations documented.

Only Situation C strongly supports a claim within the corresponding scope. Even then, one cannot claim **there will never be bugs**, since not every moment, access path, or attack variant has been tested.

### 14.2. Attributes of good evidence

| Attribute | Evaluation question |
|---|---|
| **Relevant** | Does it prove the exact requirement and acceptance criterion? |
| **Authentic** | Does it have a trusted source linked to run/config/owner? |
| **Complete enough** | Does it cover populations, paths, and error/unknown states? |
| **Timely/fresh** | Does it match the assessed release, policy, environment, and time? |
| **Accurate** | Are expected/actual and method accurately recorded? |
| **Reproducible** | Can an independent assessor repeat it under suitable conditions? |
| **Protected** | Is evidence protected from unauthorized edits/deletion and restricted against sensitive data? |
| **Traceable** | Linkable to risk, requirement, test, finding, and conclusion? |
| **Scoped** | Clear environment, component, tenant/sample, time window, and limitations? |

UI screenshots are typically **insufficient** without actual policy/config, real data state, test methodology, and version. Conversely, dumping massive unfiltered logs does not automatically produce quality evidence if no one knows which log proves which criterion.

### 14.3. Verification record template

~~~yaml
verificationRecord:
  id: VERIFY-SEC-INVOICE-AUTHZ-01-042
  requirementId: SEC-INVOICE-AUTHZ-01
  requirementVersion: "2.1"
  release: invoice-platform-2.8.1
  environment: staging-mirrors-production-authz
  executionTimeReference: RUN-2026-11-28-042
  testIds:
    - TEST-INVOICE-CROSS-TENANT
    - TEST-INVOICE-WORKER-BYPASS
  populationReference: INVENTORY-INVOICE-ENTRY-POINTS-05
  effectivePolicyReference: POLICY-INVOICE-AUTHZ-9
  testDataReference: SYNTHETIC-TENANT-FIXTURES-2
  expectedResultsReference: AC-INVOICE-AUTHZ-01-06
  actualResultsReference: TEST-RESULT-BUNDLE-042
  evidenceIntegrityReference: ARTIFACT-DIGEST-042
  findings:
    - FIND-EXPORT-WORKER-LEGACY-ACCESS
  review:
    verificationOwnerRole: Security QA
    reviewerRole: Independent Security Assurance
    status: FAIL
    reason: "Worker bypass test failed; API tests alone insufficient."
    limitations:
      - Production runtime sampling not yet performed
  retestReference: null
~~~

**Notable point:** A verification record with clear evidence can still conclude **FAIL**. Assurance aims to reflect truth for remediation, not manufacture pretty PASS percentages.

### 14.4. Claim–Argument–Evidence–Limitations

Reasoning model:

- **Claim:** What is being asserted, with clear scope.
- **Argument:** Architectural, control, and test rationale proving the claim.
- **Evidence:** Specific records that can be re-inspected.
- **Limitations:** Components, data, failure cases, and timeframes not yet verified.

For example:

> **Claim:** Within Partner Invoice API v2 and Export Worker version 2.8.1 in the configuration-reconciled test environment, cross-tenant invoice read/export requests are denied per the approved object-level authorization policy.
>
> **Argument:** The policy compares subject tenant against invoice owner from an authoritative source; PEPs at the API and worker enforce permissions before returning data or creating files.
>
> **Evidence:** Approved requirement/policy versions, tenant A/B test fixtures, API and worker negative test results, decision logs, and inspection of actual output files.
>
> **Limitations:** Full production sampling has not yet been performed and a legacy support export path remains unverified; the conclusion does not cover those paths.

A claim such as "the system complies with all security requirements" requires **broad coverage and evidence**, which is rarely supported by a single CI test suite alone.

## 15. Reviewing requirement quality before writing tests

### 15.1. Review question set

An independent reviewer can ask:

1. **Why does the requirement exist?** Is it linked to an objective/risk/obligation?
2. **Which component holds the obligation?** Do not say "the system" generically when multiple teams participate.
3. **Which targets are in scope?** APIs, data flows, cloud accounts, sources, tenants, keys, or jobs?
4. **When does it apply?** Triggers/events, preconditions, releases, environments?
5. **Is the behavior observable?** Are there outputs, denied operations, record states, logs, or metrics?
6. **Where does the acceptance level come from?** Threshold/baseline version and approver?
7. **How are prohibited cases and dependency failures handled?** Negative/failure paths?
8. **Are there exceptions?** Who decides, on what basis, expiry, and impact?
9. **Is the verification method sufficient?** Unit test alone or does it need end-to-end/drill/sampling?
10. **Who owns it?** Requirement owner, control owner, tester, risk owner?
11. **Can evidence be traced?** Test IDs, policy/config versions, evidence retention?
12. **When the system changes, when is retesting needed?** Policy, architecture, data source, vendor, incident?

A requirement packed with technical jargon may still lack answers to the questions above.

### 15.2. Example review of misalignment between two requirements

Suppose we have:

> **REQ-A:** When the IdP is unresponsive, all logged-in users must retain access to all operations to preserve availability.
>
> **REQ-B:** Every payment recipient change must have valid authorization and step-up at execution time.

The two requirements can **conflict** when the IdP fails. Do not resolve this by randomly picking one rule. You need to:

- Classify actions by criticality.
- Define a **degraded-mode policy** approved by business/security/risk owners.
- Define which actions may use previously authenticated sessions and maximum cache age.
- For recipient-change operations, **do not bypass required conditions** when verification is impossible.
- Test the IdP outage scenario and confirm no unauthorized side effects occur.

Thus REQ-A can be split into distinct requirements for **low-risk read-only**, **privileged state-change**, and **emergency access**. This makes the system testable and prevents conflicting goals.

### 15.3. Example of an ungrounded threshold

> "The system must revoke all access permissions within 5 seconds."

The sentence looks measurable, yet one must ask:

- Which "all permissions"? User sessions, privileged roles, API tokens, database grants, or vendor access?
- Does measurement start when the user clicks revoke, when the IdP commits, or when the PEP receives the event?
- Does measurement end when the PEP rejects the next request or when all open connections close?
- What about offline clients, network partitions, and long-running jobs?
- Why is **5 seconds** acceptable? By risk, SLO, contract, or standard?
- Is telemetry sufficient to measure from trigger to actual denial?

Rewrite:

> For actions in `PRIVILEGED_ACTIONS`, once revocation is confirmed at the identity authority, in-scope PEPs must reject new requests using the revoked permission within the **time limit approved in `PRIVILEGE-REVOCATION-BASELINE`**; measurement uses synchronized timestamps and tests include cache/network degradation.

This template **withholds concrete numbers** until the actual baseline is approved. Once numbers exist, the test plan must lock in measurement methods and appropriate error tolerances.

## 16. Case study: from "secure API" to a verifiable requirement set

### 16.1. Context

A **Partner Invoice Platform** has:

- **Invoice API:** users view and edit invoices.
- **Export Worker:** asynchronously creates CSV/PDF files.
- **Object Storage:** stores exported files and provides download links.
- **Identity Provider:** authenticates users and organizations.
- **Payment Service:** queries related transactions.
- **Audit Pipeline:** records view/export/edit operations.
- **Backup/DR:** retains data across versions.

The product team requests:

> "The API must be secure, only authorized users may view invoices, data must be encrypted, logs must be complete, and the system must be reliable."

This is a **high-level security objective/intent**, insufficient for QA to confirm completion.

### 16.2. Building risk scenarios

| Risk ID | Scenario | Impact |
|---|---|---|
| **R-01** | Tenant B user changes invoice ID to read tenant A | Data exposure |
| **R-02** | Export worker reads all tenants via service account | Confused deputy, wrong data exported |
| **R-03** | Role revoked, yet queued job still runs | Stale authorization |
| **R-04** | Object storage link does not check recipient | Post-export disclosure |
| **R-05** | KMS failure causes worker to write plaintext file | Data exposure during degradation |
| **R-06** | Audit pipeline down and requests proceed without evidence | Loss of accountability |
| **R-07** | Export/payment retries create duplicated side effects | Broken business integrity |
| **R-08** | Backup restore resurrects invalid state | Loss of consistency/privacy |

### 16.3. Translating into coded requirements

| Requirement ID | Verifiable statement | Verification focus |
|---|---|---|
| **INV-REQ-01** | API read/update must verify object ownership and action permission from a trusted source | Cross-tenant + role negative tests |
| **INV-REQ-02** | Worker may process only invoices within scope of an approved request | Direct worker call, subject/tenant binding |
| **INV-REQ-03** | Export jobs must verify permissions per policy at the defined execution point | Revocation + queued job test |
| **INV-REQ-04** | Export files must contain only permitted fields and records; downloads require permission/channel checks | Output inspection, expiry, and wrong recipient |
| **INV-REQ-05** | Restricted data on inventoried storage must be encrypted per baseline; no plaintext fallback | Config/key tests + KMS outage |
| **INV-REQ-06** | Sensitive operations require schema-compliant audit and safe failure on pipeline error | Event population + fault injection |
| **INV-REQ-07** | Retrying a job/transaction with the same idempotency identity creates no duplicate side effects | Timeout/retry + actual DB/provider reconciliation |
| **INV-REQ-08** | Restore/failover must preserve permissions, integrity, and allowed data within approved RTO/RPO | Recovery drill + post-restore checks |

**Note:** Wording like "per policy" is testable only when the policy **is approved, versioned, backed by trusted data sources, and defines failure behavior**.

### 16.4. Details for INV-REQ-02

**Statement:**

> The Export Worker must verify that a job originated from an authorized request for the exact subject, tenant, action, and resource set. Before reading data or generating output, the worker must enforce the job scope under the active policy; unauthorized requests, wrong tenants, or unverifiable contexts must produce no file containing protected data.

**Acceptance criteria:**

1. Valid tenant A job reads the correct set of tenant A invoices under specified criteria.
2. A caller with a service token lacking **business authorization context** cannot create export A.
3. A tenant B job with A's invoice ID is denied at the worker point, even if the gateway is bypassed.
4. If user permission is revoked before execution time, the worker applies behavior per revocation policy.
5. If the authorization dependency is unavailable, the worker does not default-allow.
6. Verification results include decision ID, input job scope, output file content/scope, worker version, and policy version.

**Verification methods:** Integration tests for API → queue → worker → object storage; negative direct-worker test; check effective service-account privileges; authorized runtime sampling.

**Boundaries:** External connectors or legacy workers outside test scope must be recorded as **gaps**, not assumed protected.

### 16.5. Actual findings in a hypothetical test run

In a test environment with synthetic data:

- 10 negative API cases PASS.
- 3 worker authorization tests: 2 PASS, 1 FAIL because the worker accepted a job with a caller-asserted tenant.
- KMS outage test PASS: no plaintext stored.
- Audit event schema test PASS, yet **audit pipeline outage** was not tested.
- Download link test discovered tokens were not revoked after user permission revocation.

**Do not report all security requirements PASS.** At minimum, record:

| ID | Status | Action |
|---|---|---|
| INV-REQ-01 | PASS within tested API scope | Store results and monitor new routes |
| INV-REQ-02 | FAIL | Fix trusted tenant context, worker authz, negative retest |
| INV-REQ-05 | PASS within tested KMS/storage scope | Assess production environment and other exports |
| INV-REQ-06 | UNKNOWN for outage behavior | Add fault-injection and assess audit completeness |
| INV-REQ-04 | FAIL on revocation/download part | Fix delivery authorization, revoke links, and retest |

**Risk owners and engineering owners** must analyze impact and prioritize remediation; do not collapse these statuses into an unfounded "95% secure" metric.

### 16.6. Valid assurance conclusion

> **Claim:** In the tested build of Partner Invoice Platform v2 within the specified environment, Invoice API blocked the tested cross-tenant read scenarios; KMS outage tests prevented plaintext fallback on in-scope storage paths.
>
> **Argument:** Object authorization and key failure handling were implemented and observed through negative/integration tests checking actual outputs.
>
> **Evidence:** Requirement versions, approved policy/config, synthetic fixtures, API negative tests, KMS fault-injection logs, and storage checks.
>
> **Limitations:** Export Worker has a trusted tenant scope flaw; download link revocation failed; audit outage remains unverified; evidence is insufficient to conclude for the entire system.
>
> **Follow-up:** Assign findings, owners, risk impact, and retests; expand the claim only after worker/download/audit paths are verified.

This is how **testable requirements** turn a generic statement into an **evidence-based assessment** instead of a gut-feeling conclusion.

## 17. Common mistakes

| Mistake | Why dangerous? | How to fix |
|---|---|---|
| Writing "secure", "strong", "fast" without definitions | Reviewers interpret differently, no oracle | Specify property, scope, baseline, threshold |
| Copying controls without risk/objective | Tests technology instead of protection effectiveness | Link requirement to risk/asset |
| Merging multiple obligations into one requirement | Hard to assign accountability and pinpoint FAIL | Split into linked atomic requirements |
| Testing only the happy path | Misses misuse or bypasses | Negative, boundary, failure-path tests |
| Asserting only HTTP codes | Data may still leak or side effects occur | Verify actual resource/output state |
| Test oracle relies on implementation's own output | Wrong policy still PASSES | Oracle from approved requirement/business invariant |
| "All endpoints" with incomplete inventory | Artificially pretty coverage denominator | Endpoint/worker/storage discovery and reconciliation |
| Treating encryption-at-rest as protecting all copies | Exports/logs/caches may be plaintext | Data inventory and per-copy scope |
| Baseline lacks version or owner | "Meets standard" is unverifiable | Policy reference, approval, version |
| Inventing thresholds just to look SMART | Test is measurable yet misaligned with risk | Risk-based threshold approval |
| Focusing on implementation details over goals | Hard to change design, overlooks security properties | Behavioral outcome + constraint when mandatory |
| Omitting dependency failure behavior | Fail-open, lost audit, or plaintext fallback | Failure criteria and safe behavior |
| Lacking a requirement owner | Gaps have no accountable owner | Assign business/control/verification/risk owners |
| Marking PASS immediately upon code merge | Lacks runtime evidence | Test/effective config and review |
| Adding exceptions into PASS | Hides remaining risk | Separate statuses, expiry, and risk acceptance |
| Not recording evidence version/environment | Old PASS does not apply to new release | Release/policy/requirement version binding |
| Real logs contain PII or secrets | Evidence becomes a leak | Data minimization, access control, and references |
| Treating provider certification as sufficient | Does not prove customer-side configuration | Shared-responsibility assessment |
| Changing requirement while keeping old tests | Tests no longer check right expected behavior | Impact analysis, update oracle, and retest |
| Measuring only PASS percentage | Hides severity and critical gaps | Risk-weighted analysis alongside findings |
| Closing findings without retesting | Paper fixes do not prove effectiveness | Actual retest and evidence |

## 18. Practice exercises

### Exercise 1 — Fixing vague statements

You receive five sentences:

- "The application must protect data."
- "Admins must use strong authentication."
- "APIs must have full authorization."
- "The system must recover quickly."
- "Log everything important."

**Task:** Rewrite each sentence into one or more security requirements with **scope, trigger, subject/resource/action, expected outcome, baseline/threshold reference, and owner**. Propose at least one positive test, one negative/failure test where applicable, and required evidence types. Any unapproved thresholds must be marked **decision needed**, not fabricated.

### Exercise 2 — From threat model to requirements

A ticketing system has Account API, Payment API, Reservation DB, Redis, webhooks, and an email sender. The threat model identifies **IDOR, payment webhook replay, stale roles, and missing logs**.

**Task:** Create a table of **risk scenario → security objective → atomic requirement → control owner → test → evidence** for the four threats above. Indicate at least two trust boundaries, one failure path, and one case requiring business state reconciliation.

### Exercise 3 — Distinguishing requirement from implementation

The development team writes:

> "Must use library X to validate JWTs before the gateway, use WAF Y, enable cloud KMS Z, and retain logs for 90 days."

**Task:** Classify each clause as a **technology constraint, control decision, or security property**. Convert them into testable requirements for token validation, object authorization, encryption/key access, and audit retention. State conditions under which mandating an exact technology is valid and required.

### Exercise 4 — Writing Gherkin with an independent oracle

A user has permission to read tenant A invoices but lacks export permission. The API returns 403 for export, yet the worker still generates a CSV file.

**Task:** Write three Gherkin scenarios for **positive read, negative export, and direct worker bypass**. Each scenario must verify not just the response code, but also **file/output/data state**. Describe fixtures so the oracle does not depend on what the policy engine returns.

### Exercise 5 — Creating a verification plan for key management

A restricted dataset uses envelope encryption, KEK in cloud KMS, DEKs in object metadata, and backups. The team provides only an "Encryption enabled" screenshot.

**Task:** Write testable requirements for **encryption coverage, KMS least privilege, key rotation dependencies, and no-plaintext fallback**, along with config inspection, negative KMS tests, dependency scans, and recovery drills. State the limitations of the screenshot.

### Exercise 6 — Calculating coverage honestly

In the period, there are 30 requirements: 19 PASS, 4 FAIL, 3 NOT_ASSESSED, 2 EXCEPTION_ACTIVE, and 2 justified NOT_APPLICABLE. One legacy service is not yet in the inventory.

**Task:** Calculate the PASS rate over applicable requirements, state the non-passing groups, and explain why the result **is not fully representative** while the legacy service remains uninventoried. Propose reporting by risk criticality and evidence freshness.

### Exercise 7 — Analyzing conflict and degraded behavior

Requirement A demands "all requests continue operating when the IdP is unavailable"; requirement B demands "changing payment recipients must have valid authentication and authorization".

**Task:** Point out the conflict, build a matrix for **public read, authenticated read, sensitive state change, and emergency admin access** with risk-evaluated fail-open/closed behavior. Define tests for IdP timeout, expired tokens, and revoked permissions.

### Exercise 8 — Review and assurance conclusion

A team has 12 requirements, 12 test scripts, and a dashboard showing "100% tests exist". However, only 7 tests ran in staging, 2 tests FAILED, 3 have not run, and a new API appeared after the last scan.

**Task:** Write a **Claim–Argument–Evidence–Limitations** matching current facts, without inferring "100% compliant". Identify missing information regarding **test results, population, release/policy version, expected/actual, PEP paths, and owners**. List findings and retest triggers.

### Exercise 9 — Designing a requirement review gate

The product team regularly passes "improve login security" straight to developers without a security reviewer or definition of ready.

**Task:** Design a pre-implementation review/approval checklist, a pipeline checking requirement metadata/test mapping, and release criteria. Distinguish what can be automated from **risk/requirement validity decisions** requiring authorized humans.

### Exercise 10 — Transitioning a changed requirement

Version 1 of a requirement protected only `invoice.read`; version 2 adds `invoice.export`, async worker, and download gateway. Old tests for `invoice.read` still PASS.

**Task:** Design a version/impact analysis, list new tests/evidence, describe how to mark **expired or partial evidence**, and prevent version 1 PASS results from being interpreted as version 2 PASS.

## 19. Checklist for evaluating a "testable requirement"

### 19.1. Pre-implementation review

- **Origin:** Does the requirement link to a security objective, risk scenario, or defined obligation?
- **Goal:** Is it clear whether it protects confidentiality, integrity, availability, accountability, or another property?
- **Scope:** Are the system, environment, tenants, resources, actions, data, and flows identified?
- **Subject:** What must the principal/workload/service do, and what is permitted or prohibited?
- **Trigger:** Which conditions activate the requirement; are boundary cases covered?
- **Observable:** Is there an output, denied operation, state, event, timing, or metric a tester can verify?
- **Acceptance level:** Do thresholds/cryptographic baselines/deadlines come from approved, versioned sources?
- **Language:** Have undefined terms like "strong", "good", "fast", "sufficient" been removed?
- **Atomicity:** Are independent obligations separated while preserving objective links?
- **Correctness:** Does it conflict with other requirements, business invariants, or mandatory obligations?
- **Ownership:** Are requirement owner, control owner, verification owner, and risk owner assigned?
- **Exceptions:** Are N/A conditions, exceptions, and authority clear rather than assumed?

### 19.2. Verification plan and evidence review

- **Acceptance criteria:** Are positive, negative, misuse, and failure-path criteria risk-appropriate?
- **Oracle:** Is expected behavior derived from the approved requirement, independent of implementation?
- **Method:** Are unit/integration/E2E/static/config/drill/sampling matched to the property type?
- **Population:** Are all in-scope APIs, workers, object stores, tenants, keys, vendors, or cases known?
- **Test fixtures:** Is test data lawful/safe, tenant-separated, and covering edge cases?
- **Execution:** Are actual test results, environment, release, and policy version captured?
- **Side effects:** Were actual data, job/file/DB state, and logs checked, not just HTTP codes?
- **Enforcement:** Were bypass paths and data-plane controls tested?
- **Failure behavior:** When dependencies fail, are unauthorized permits/plaintext/duplicates/silent audit gaps prevented?
- **Evidence quality:** Do logs/configs/runs have provenance, integrity, freshness, and protection?
- **Negative outcomes:** Are FAIL, UNKNOWN, N/A, and EXCEPTION kept distinct from PASS?
- **Traceability:** Is Risk → requirement → control → test → evidence → finding/retest linked?
- **Reviewer:** Is there risk-appropriate independent review recording bounded conclusions?

### 19.3. Operational and change review

- **Drift:** Is effective policy/config/runtime compared against the active baseline?
- **Triggers:** Do new endpoints or changes in data flows, IdP, KMS, vendors, policies, or incidents trigger reassessment?
- **Retest:** After remediation or new releases, are results updated?
- **Metrics:** Are requirement denominators and resource populations complete, with honest coverage reporting?
- **Findings:** Do unmet requirements have owners, risks, due dates, and closure evidence?
- **Exceptions:** Do exceptions have authority, scope, expiry, and monitoring, without being counted as PASS?
- **Claims:** Do assurance conclusions state scope, time window, assumptions, and limitations?
- **Continuous assurance:** Is there an ongoing monitoring program rather than just a pre-go-live checklist?

**Remember:** A **testable requirement** is not a sentence stuffed with technical terms or arbitrary numbers. It is a **well-targeted, grounded security commitment** clearly describing **who, does what, on which resource, when, under what conditions, and what outcomes are acceptable**; linked to **controls, verification methods, evidence, owners, and actions upon FAIL/UNKNOWN**. In **security assurance**, what matters is not turning every cell green to PASS, but **knowing for certain what is proven, what remains inconclusive, who owns residual risk, and when to re-verify**.
