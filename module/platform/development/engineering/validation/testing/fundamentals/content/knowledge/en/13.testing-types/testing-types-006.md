# Security Testing and Access Behaviors That Need Protection

A student logs in legitimately to an online learning platform and opens their submission page. Yet if they swap the submission ID in the URL and view another student's file, the system still contains a severe security flaw even though login works normally. An API returning a success response to any authenticated account can also violate data ownership. A login session that fails to expire after logout can let someone else keep using the old session. These scenarios demonstrate that **successful identity authentication does not mean the user is authorized to perform every action**.

**Security testing** evaluates a system's ability to protect data, assets, functions, and trust boundaries against unauthorized, misauthorized, or unsafe access behaviors. Testing must cover both permitted actions and actions that must be denied, alongside data state and evidence after each request.

This lesson belongs to the **Test Types** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Content connects core fundamentals on error, defect, and failure; verification and validation; test cases, data, and environments; test levels and types; manual/automated testing; defect logging; and risk-based coverage. The focus is designing verification checks for protected access behaviors, interpreting results in context, and aligning with organizational security processes.

## Learning Objectives

After this lesson, you can:

1. Explain the goals of security testing and distinguish it from routine functional testing.
2. Describe core security attributes: confidentiality, integrity, availability, authenticity, accountability, and privacy.
3. Distinguish authentication, authorization, accounting/auditing, and session management.
4. Identify assets, subjects, actions, resources, and trust boundaries to derive test conditions.
5. Design authorization test cases across roles, ownership, tenants, data scopes, and session states.
6. Test positive and negative access behaviors directly through APIs and via UIs; verify both responses and resulting state.
7. Choose suitable techniques such as threat modeling, access-control reviews, SAST, DAST, dependency analysis, API security testing, and manual testing.
8. Record, classify, and prioritize security findings by impact, exploitability, scope, and evidence.
9. Execute controlled testing in authorized environments, protecting data and avoiding unintended impact.

## 1. What Does Security Testing Protect?

Security testing checks whether a system protects the assets and behaviors an organization commits to safeguarding. Assets are not just passwords or databases; they include submission files, personal info, grades, payment statuses, configurations, access keys, audit logs, and service availability.

### 1.1. Core Security Attributes

| Attribute | Meaning | Learning Platform Example |
| --- | --- | --- |
| **Confidentiality** | Only authorized subjects can read the information | Students cannot view others' submissions, grades, or personal data |
| **Integrity** | Data and state change only in permitted ways | Students cannot alter their own grades or graded statuses |
| **Availability** | Legitimate users can use services within committed limits | Attacks or misconfigurations do not halt service beyond thresholds |
| **Authenticity** | Identity, origin, or message authenticity is properly verified | The system accurately identifies the account executing an action |
| **Accountability** | Critical actions can be traced back to the right actor and timestamp | Audit events exist for grade and permission changes |
| **Privacy** | Personal data is collected, used, shared, and retained appropriately | Collect only necessary data and restrict who can access it |

Attributes are related yet distinct. An API might preserve confidentiality by returning no data yet harm availability if it blocks everyone. A user might authenticate validly yet still lack permission to edit a resource. Testing must identify **which attribute is being protected and which oracle proves correct behavior**.

### 1.2. Assets, Subjects, Actions, and Resources

Before writing test cases, identify:

- **Asset:** data, service, function, resource, or secret needing protection.
- **Subject / principal:** user, service, or process executing an action.
- **Action:** read, create, update, delete, download, approve, share, or administer.
- **Object / resource:** record, file, class, assignment, invoice, or configuration acted upon.
- **Policy:** rules determining which subject may execute which action on which resource, under what conditions.
- **Trust boundary:** points where data or requests cross from a less-trusted zone into one requiring enforcement.

Example:

| Component | Value |
| --- | --- |
| Asset | Student submission files and grades |
| Subject | Student A, Student B, Class C Instructor, Administrator |
| Action | View, download, grade, change status |
| Resource | Submission S-A belonging to Student A and Class C |
| Policy | A may view S-A; B may not; instructor may view if assigned to Class C |
| Trust boundary | API receiving requests from browser/mobile and accessing server-side data |

From this model, the team can ask specific questions: if B sends a request to read S-A, what must the system do? What if an instructor is not assigned to Class C? What if the request has no session or an expired session? What if a student role sends a grade-change request?

## 2. Authentication, Authorization, and Auditing

Three commonly confused concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who are you? | Verifying login credentials, passkeys, or authentication factors |
| **Authorization** | What are you allowed to do on which resources? | Student A can only read their own submissions |
| **Auditing / accountability** | Who did what, when, and with what outcome? | Logging that an instructor updated a grade with reason and timestamp |

Logging in successfully only proves the system accepted an identity via its authentication mechanism. Every sensitive action still requires server-side permission checks. Hiding an admin button in the UI does not protect an API if the endpoint still accepts direct requests.

### 2.1. Authentication Testing

Authentication testing may include:

- Valid accounts log in properly.
- Non-existent accounts, wrong passwords, or invalid credentials are handled per policy.
- Locked, disabled, or unverified accounts cannot log in per rules.
- Multi-factor authentication is enforced on designated actions or account groups.
- Credential changes or recovery follow protected flows.
- Error messages avoid leaking excessive account or internal configuration details.
- Brute-force rate limits, anomaly detection, and policy-compliant responses work properly.

Never embed real passwords, real tokens, or real user account data in test fixtures. Use managed test accounts with controlled lifecycles and permissions.

### 2.2. Authorization Testing

Authorization testing checks permissions **per action and per resource**. Key questions:

- Does the user hold the appropriate role?
- Does the user own the resource or belong to an authorized tenant/class?
- Do permissions depend on resource state?
- Are permissions enforced on the backend across every access path?
- Can an update operation modify sensitive out-of-scope fields?
- Are permissions revoked when roles, assignments, or memberships change?

Testing should include both permitted and denied cases. Testing only with an admin account fails to verify permission boundaries across roles.

### 2.3. Auditing and Accountability Testing

For critical actions such as changing grades, granting permissions, downloading sensitive data, or deleting accounts, verify:

- Is an appropriate audit event generated?
- Does the event capture the accurate actor, resource, timestamp, and outcome?
- Can successful and denied actions be distinguished?
- Can unauthorized users edit or delete audit records?
- Do log payloads accidentally record raw credentials or excessive personal data?

Not every request needs identical auditing. Scope and retention must follow policy, risk level, and applicable requirements.

## 3. Permission Models to Understand Before Testing

### 3.1. Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns users to roles. Example:

| Role | Illustrative Permissions |
| --- | --- |
| Student | View assigned exercises, submit work, view own submissions |
| Instructor | View submissions for assigned classes, grade, provide feedback |
| Academic administrator | Manage classes and assignments within delegated scope |
| Unauthenticated user | Access public content only |

RBAC manages permissions by group, yet a role alone may not suffice to decide access to specific resources. Class A's instructor should not automatically view Class B's submissions.

### 3.2. Attribute-Based Access Control (ABAC)

ABAC decides permissions based on attributes of subject, resource, action, and environment.

For instance, an instructor may view a submission when:

- account is ACTIVE;
- instructor is assigned to the class containing the submission;
- submission belongs to the active term;
- action is view or grade per policy;
- time and submission state permit the operation.

An ABAC test case must exercise attributes that affect decisions. Changing only the role without varying class, time, or state can miss bugs.

### 3.3. Ownership and Object-Level Control

Access permissions often must be checked per individual object. For instance, two students both hold the `STUDENT` role, yet A may only view A's submissions and B may only view B's.

A common flaw occurs when the backend verifies the user is logged in yet looks up an object using a client-supplied ID without checking ownership. This class of issue is widely described as **Broken Object Level Authorization (BOLA)** in API contexts.

Defensive testing can create two test accounts A and B with corresponding resources, then verify:

- A reading A's resource is allowed.
- B reading B's resource is allowed.
- B requesting A's resource is denied or handled per non-disclosure policy.
- Responses contain no unauthorized content, metadata, or side effects.
- Audit events record denied attempts if required by policy.

Swapping IDs in the UI without checking APIs, persisted data, and final states does not supply enough evidence.

### 3.4. Least Privilege and Deny by Default

- **Least privilege:** each subject holds only permissions necessary to perform its tasks.
- **Deny by default:** unless a policy explicitly permits it, the action is denied.

These principles must translate into test conditions. For example, a student account holds no administrative rights; when roles are undefined or membership expires, the API must not infer access permissions implicitly.

## 4. Sessions, Tokens, and Access Lifecycle

Access control does not end at login. It also depends on how sessions/tokens are issued, transmitted, renewed, revoked, and expired.

### 4.1. Session Behaviors to Test

- Valid sessions permit actions within authenticated scope.
- Expired sessions are no longer accepted for authenticated operations.
- Logout invalidates sessions/tokens per policy.
- Password changes or session revocations affect related sessions as required.
- Session cookies carry protective attributes suited to architecture and environment.
- Tokens validate signatures, issuers, audiences, expiry, and required claims.
- Tokens issued for one app/audience cannot be used out of scope.
- Refresh flows do not inadvertently widen permissions or keep revoked tokens alive.

### 4.2. Session State Matrix

| State | Sensitive Action | Expectation |
| --- | --- | --- |
| Unauthenticated | View private submission | Denied |
| Valid session | Student views own submission | Allowed |
| Valid session | Student views someone else's submission | Denied |
| Expired session | Create submission | Require re-authentication or deny per contract |
| Logged out | Reuse old session | Denied if logout is designed to revoke sessions |
| Wrong audience/issuer token | Call API | Denied |
| Account locked after token issuance | Perform sensitive action | Behavior per finalized revocation/status-check policy |

Details on lifetimes, refresh, and token revocation depend on architecture. Test oracles must follow approved policies rather than imposing one universal timeout across systems.

## 5. Designing Security Test Conditions and Test Cases

A good security test case states subject, permission, resource, action, state, expected behavior, and evidence. Cases should cover permitted paths, denied paths, and permission boundaries.

### 5.1. Subject – Action – Resource Matrix

Suppose students A/B and instructor G assigned to class L1 exist, with submission S-A belonging to A in L1, and S-B belonging to B in L2.

| Subject | Resource | Action | Expectation |
| --- | --- | --- | --- |
| A | S-A | Read | Allow |
| A | S-B | Read | Deny |
| B | S-B | Read | Allow |
| B | S-A | Read | Deny |
| G (assigned L1) | S-A | Read/grade per permission | Allow |
| G (assigned L1) | S-B | Read/grade | Deny |
| Student A | S-A | Change grade | Deny |
| Unauthenticated user | S-A | Download | Deny |

Expand the matrix across key actions and resources. Add dimensions for tenants, terms, record states, or support roles if present. Never assume all actions on one resource share identical rights: read, edit, delete, share, and download may follow distinct policies.

### 5.2. Categorizing Positive and Negative Cases

**Positive/authorized cases** confirm legitimate users accomplish tasks. **Negative/unauthorized cases** confirm the system rejects disallowed actions without leaking or mutating data.

Examples:

| Condition | Positive Case | Negative Case |
| --- | --- | --- |
| Submission ownership | Owner reads own submission | Another user reads that submission |
| Instructor assignment | Assigned instructor grades own class | Unassigned instructor accesses submission |
| Role | Student submits work | Student invokes grading feature |
| Session | Active session accesses permitted resource | Expired or revoked session |
| Data mutation | Authorized user updates permitted status | Unauthorized user alters sensitive field |

Negative tests do not stop at HTTP status codes. Check response payloads, database changes, accessed files, side effects, audit logs, and session continuity.

### 5.3. Writing Expectations Under Non-Disclosure Principles

When an unauthorized user requests a resource, the system may return 403 or 404 depending on design policy. Some systems return uniform responses to avoid revealing whether a resource exists.

Thus, expectations should state:

- the request is not granted content or action execution;
- data state remains unchanged;
- no unauthorized side effects occur;
- response matches the contract without leaking excess information;
- audit event is logged if required.

Do not hardcode 403 for every situation if the contract specifies 404 to minimize information disclosure. What matters is that the protective behavior is agreed upon and verified.

### 5.4. Sample Test Case: Student Cannot View Another's Submission

| Field | Description |
| --- | --- |
| ID | SEC-SUB-004 |
| Objective | Verify ownership check on submission read API |
| Test condition | Only owner or assigned role may read resource |
| Preconditions | A and B are ACTIVE accounts; S-A belongs to A; A/B have no admin rights; test API ready |
| Action | A reads S-A; then B sends request to read S-A using B's session |
| Expected for A | Permitted to read exact S-A data |
| Expected for B | Receives no private content or metadata of S-A; zero side effects |
| Observation points | Response, unchanged database state, logs/audit per policy |
| Postconditions | Fixtures intact; test data cleaned up per procedure |

Run this directly through the API, not merely via a UI with hidden buttons. Use dummy fixture IDs in authorized environments; never test against real user data.

## 6. Testing Authorization via APIs and UIs

### 6.1. Why Test APIs Directly?

The UI can hide features or disable buttons, yet users can still send requests using other clients. The backend must enforce policies independently.

For instance, a student does not see the "Grade" button. A UI test confirms the button is hidden, yet you still must call the API in a test environment using the student account and verify the server rejects it. If the server allows the grade update, hiding the button is only a UI control and fails to protect data.

### 6.2. Layers to Observe

| Layer | Question |
| --- | --- |
| UI | Are features and data displayed according to permissions? |
| API / gateway | Does the endpoint authenticate and authorize properly? |
| Service / domain | Are ownership, tenant, and state rules enforced? |
| Database / storage | Are queries scoped to permitted boundaries? Are files protected? |
| Audit / observability | Are actions logged accurately without leaking secrets? |

Do not check only one layer. For instance, if the UI hides a submission while its storage file URL remains public, confidentiality is still broken.

### 6.3. Mass Assignment and Sensitive Fields

A profile update API may let users change display names while forbidding self-modifying roles, tenants, or account statuses. If the server binds the entire client object and updates every field, **mass assignment** risks arise.

Test conditions should clarify:

- Which fields may users edit?
- Which fields may only admins or dedicated services edit?
- Are disallowed submitted fields ignored or rejected per contract?
- Does final persisted data preserve protected fields untouched?

Safe test example: using a test account, submit a profile update including a hypothetical `role` field; then read authoritative state to confirm `role` did not change. Never use real accounts or attempt privilege escalation on unauthorized systems.

### 6.4. Download Controls and Resource URLs

An unguessable URL is not an authorization mechanism. If files are protected, the server or signed URL mechanism must ensure:

- Only authorized users receive the URL or content.
- Temporary URLs carry appropriate scope, expiry, and permissions.
- Expiry or permission revocation behaves per policy.
- Sensitive metadata is omitted from URLs and unprotected logs.
- Another user cannot reuse URLs out of scope.

Test both the URL-issuing API and access to the issued resource in a test environment with dummy files.

## 7. Common Security Testing Areas

### 7.1. Input Validation and Output Handling

User inputs, uploaded files, webhooks, and external system inputs must be validated against schemas and business rules. Testing can include:

- Missing required fields, wrong data types, excessive lengths.
- Out-of-domain values or invalid states.
- Mismatched file names, MIME types, and actual content.
- Context-appropriate output encoding when rendering data.
- Errors omitting stack traces, secrets, or unnecessary internal details.

Never rely solely on frontend validation; the server must validate untrusted data.

### 7.2. Injection and Untrusted Data Handling

Security testing checks whether untrusted inputs can alter queries, commands, templates, file paths, or parsers. Controls typically include parameterized queries, safe APIs, allowlists, context-aware encoding, and least privilege.

Tests should use harmless test payloads and observe output behavior—never run destructive payloads on live systems. When spotting a risk indicator, record entry points, processing components, and sinks for security team evaluation.

### 7.3. File Upload and Download

For file uploads:

- Check upload permissions and size limits.
- Verify file types by content and agreed rules, not just file extensions.
- Check file names, metadata, and safe storage.
- Prevent execution of uploaded content.
- Check handling when malware scan/quarantine fails if applicable.

For file downloads:

- Check ownership and class/tenant scope.
- Verify content and metadata do not leak.
- Check URL expiration and revocation per contract.
- Ensure caches/CDNs do not cross-serve content between users.

### 7.4. Sessions and Cookies

Check how the system creates, transmits, and revokes sessions; suitable cookie flags; expiration lifetimes; logout behavior; password changes; and concurrent session handling. Details must align with web/mobile architecture and approved policy.

### 7.5. Rate Limiting and Availability

Rate limiting protects APIs from abuse and helps preserve availability. Tests must clarify:

- Which endpoints or actions are rate-limited.
- Limits scoped by user, token, IP, tenant, or combination.
- Response behavior when limits are exceeded.
- Recovery behavior after the rate window resets.
- Impact on legitimate users sharing NAT or organizational networks.

Never run high-load or stress tests on production without approval. Use test environments, load caps, and stop plans.

### 7.6. Error Handling and Information Disclosure

Error responses should give users enough info to act without leaking stack traces, internal paths, queries, secrets, or someone else's data. Tests should check:

- Error codes and structures per contract.
- No debug info returned in release environments.
- No excessive behavioral differences exposing account/resource existence when policy requires masking.
- Internal logs contain correlation IDs and needed context, without secrets.

## 8. Techniques and Test Types Supporting Security Testing

Security testing is a quality objective; multiple techniques contribute evidence.

| Technique | Usage | Limitations |
| --- | --- | --- |
| **Threat modeling** | Identify assets, subjects, trust boundaries, threats, and controls | Depends on model quality and assumptions |
| **Security review** | Experts inspect architecture, code, policies, and configurations | Requires time and specialized knowledge |
| **SAST** | Analyze source/bytecode for risky patterns | Has false positives/negatives; lacks full runtime context |
| **DAST** | Probe running applications via UI/API within authorized scope | Sees only reachable surface and test configuration |
| **IAST** | Collect signals inside running apps during tests with runtime context | Requires instrumentation and compatible environments |
| **SCA** | Check dependencies, versions, and advisories | Requires assessing artifacts, reachability, and exploitability |
| **API security testing** | Test authn/authz, object-level access, inputs, rate limits, and schemas | Requires permission matrices and representative data |
| **Configuration / IaC review** | Inspect permissions, networks, secrets, storage, and deployment settings | Must verify against effective runtime config |
| **Penetration testing** | Scoped security assessment with clear rules of engagement | Specialized, higher-risk activity; does not replace continuous testing |
| **Privacy testing** | Check personal data collection, usage, display, and retention | Requires concrete requirements and policies |

### 8.1. Threat Modeling Before Writing Tests

A threat modeling session can:

1. Diagram data flows and trust boundaries.
2. List assets and subjects.
3. Identify sensitive actions and access paths.
4. Brainstorm abuse cases or permission flaws.
5. Identify existing controls and assumptions.
6. Turn risks into test conditions, review items, or design requirements.

For instance, on a submission read API, a threat model might ask: can a user access out-of-ownership objects? Could data leak via URLs, caches, or logs? Could a token work across tenants? From those questions, the team designs multi-account, multi-class, and multi-role test cases.

### 8.2. SAST, DAST, and Manual Testing Complement Each Other

- SAST catches risky code patterns before execution.
- DAST observes running application responses in specific configurations.
- Skilled manual testing evaluates business logic, complex permission flows, and assumptions tools fail to model.
- Automated regression tests lock in discovered cases to prevent recurrence.

Never treat a clean scanner report as a security certification. Document scope, configuration, limitations, and untested areas.

## 9. Preparing Data and Environments for Security Testing

Security testing typically requires multiple identities and permission states. Data must test boundaries thoroughly without exposing real data.

### 9.1. Identity and Resource Fixture Set

Hypothetical fixture example:

| ID | Subject | Role / Scope | Resource |
| --- | --- | --- | --- |
| U-A | Student A | ACTIVE, Class L1 | S-A belonging to A |
| U-B | Student B | ACTIVE, Class L2 | S-B belonging to B |
| T-L1 | Instructor G1 | Assigned to L1 | Permitted on S-A per policy |
| T-L2 | Instructor G2 | Assigned to L2 | Permitted on S-B per policy |
| ADM | Test administrator | Scoped admin rights | Sandbox data only |
| ANON | Unauthenticated | No principal | No private resources |

Test admin accounts need minimum permissions required for testing. Never use production admin accounts or personal credentials.

### 9.2. Isolating Data and Accounts

- Use dedicated namespaces or tenants per test run.
- Generate synthetic data; never copy real submissions.
- Obtain test sessions/tokens via approved test auth flows.
- Never share sessions across parallel test cases.
- Include teardown to revoke sessions and delete fixtures.
- Retain redacted evidence only for required retention windows.

### 9.3. Authorized Environments

Security testing requires explicit scope:

- Which hosts, APIs, tenants, and accounts are in scope.
- Which techniques are allowed and what load limits apply.
- Whether any third-party systems are strictly out of scope.
- Who approves, who monitors, and how to escalate upon impact.
- How to halt tests, recover, and report findings.

Never test systems, accounts, or data outside authorized scope. Never generate heavy load, destroy data, or access real user resources to prove a hypothesis. Use dummy fixtures in dedicated environments.

## 10. Running Example: Protecting Submissions and Grades

Suppose the learning platform exposes APIs:

- `GET /submissions/{id}` to view a submission.
- `GET /submissions/{id}/file` to download the file.
- `PATCH /submissions/{id}/grade` to update a grade.
- `POST /submissions` to create a submission.

Hypothetical business policies:

1. Students only view/download their own submissions.
2. Instructors only view/grade submissions in assigned classes.
3. Students cannot update grades.
4. Unauthenticated users cannot access private resources.
5. Grading actions must generate an audit event.

### 10.1. Identifying Test Conditions

| ID | Condition to Verify | Risk |
| --- | --- | --- |
| SEC-01 | Students only read owned submissions | Cross-student data leak |
| SEC-02 | Instructors only access assigned classes | Cross-class access |
| SEC-03 | Students cannot alter grades | Unauthorized data modification |
| SEC-04 | Unauthenticated users cannot read/download private resources | Public data exposure |
| SEC-05 | File downloads obey resource permissions | File leak via endpoint or URL |
| SEC-06 | Grading actions are audited properly | Missing traceability on critical changes |

### 10.2. Sample Test Cases

| ID | Subject / State | Action | Expected |
| --- | --- | --- | --- |
| SEC-TC-01 | A owns S-A | GET S-A | Allowed, returns S-A data |
| SEC-TC-02 | B does not own S-A | GET S-A | Denied per contract, no content returned |
| SEC-TC-03 | G1 assigned to L1 | GET/grade S-A | Allowed within permission scope |
| SEC-TC-04 | G1 not assigned to L2 | GET/grade S-B | Denied, grade unchanged |
| SEC-TC-05 | A is a student | PATCH grade S-A | Denied, grade unchanged |
| SEC-TC-06 | Unauthenticated | GET file S-A | Denied, no private URL/file exposed |
| SEC-TC-07 | G1 grades S-A successfully | PATCH grade | Audit event captures accurate actor, resource, timestamp, and result |

### 10.3. Illustrative Test Procedure

**Procedure SEC-PROC-01: verifying ownership and assignments**

1. Provision isolated namespace; seed U-A, U-B, T-L1, T-L2, and resources S-A/S-B using synthetic data.
2. Verify A/B are ACTIVE, ownership links match, G1/G2 hold expected assignments, and no unexpected admin rights exist.
3. Obtain test sessions for each principal via approved auth flow.
4. Execute each test case directly against APIs, not just the UI.
5. For denied requests, verify response, zero content leak, unchanged data state, and audit logs if required.
6. For permitted requests, verify only in-scope data is returned or updated.
7. Save request IDs, sanitized responses, test run IDs, and state evidence.
8. Revoke sessions, delete fixtures, and confirm cleanup.

### 10.4. Pitfalls to Avoid When Concluding

- A 403 status is insufficient if the server leaked payload in the body or triggered side effects before rejecting.
- A hidden UI button does not prove the API is protected.
- Testing with an admin account does not prove student/instructor roles are properly constrained.
- One passing run does not prove all objects, tenants, and states are covered.
- Never use real user IDs or real user data to probe unauthorized access.

## 11. Evaluating Results, Logging Findings, and Prioritizing

A security finding must describe observed behavior and affected assets clearly. Avoid vague claims like "API is insecure".

### 11.1. Information Required in Reports

| Field | Content |
| --- | --- |
| Finding ID | Stable identifier |
| Asset / feature | Affected API, data, or function |
| Environment / build | Tested environment and version |
| Subject / role | Test account and corresponding permissions |
| Resource / action | Tested resource and action |
| Preconditions | Data, session, and configuration state |
| Steps / evidence | Safe reproduction steps, request IDs, sanitized responses |
| Expected / actual | Expected policy vs. actual behavior |
| Impact | Type of data/action affected |
| Severity / priority | Per organization classification scale |
| Scope / limitations | Tested scope and unverified parts |
| Owner / remediation | Assignee, fix, and target timeline |

Never put tokens, passwords, cookies, submission contents, or personal data in reports. If sensitive evidence is needed, use access-restricted storage and reference IDs rather than copying raw data.

### 11.2. Assessing Severity and Priority

Consider:

- Sensitivity and value of the asset.
- Privilege level required to trigger the behavior.
- Reachability externally or from standard accounts.
- Number of affected users/tenants.
- Consequence: unauthorized read, data tampering, privilege escalation, outage, or lost traceability.
- Exploitability and required preconditions.
- Existing mitigating controls and their reliability.

**Severity** measures technical/business seriousness; **priority** reflects remediation order given context and resources. Do not assign scores by gut feeling; follow organization-agreed classification scales.

### 11.3. Classification Examples

| Finding | Potential Impact | Priority Direction |
| --- | --- | --- |
| Student B reads Student A's submission | Exposure of personal data / academic work | High; fix promptly and assess exposure scope |
| Student modifies own grade | Unauthorized alteration of academic records | High; protect data integrity |
| Logs record session tokens | Enables session hijacking and secret leakage | High; scrub secrets and assess scope |
| Public page alignment glitch | Not necessarily a security issue | Handle via standard product backlog |

These are illustrative assessments. Real severity depends on data, exploitability, scope, and organizational policy.

## 12. Integrating Security Testing into the SDLC

Security testing works best when performed continuously from requirements to operations, rather than waiting for a final gate.

~~~mermaid
flowchart TD
    A["Requirements and threat modeling"] --> B["Design policies and trust boundaries"]
    B --> C["Code review, SAST, SCA, secret scans"]
    C --> D["Unit / API / integration security tests"]
    D --> E["DAST and system security testing"]
    E --> F["Release gate and approval"]
    F --> G["Monitoring, auditing, and incident response"]
    G --> H["Findings, feedback, and risk review"]
    H --> A
~~~

### 12.1. During Requirements

- Identify data and assets needing protection.
- Write acceptance criteria for permissions, authentication, sessions, auditing, and privacy.
- Identify subjects, resources, and sensitive actions.
- Clarify denial policies and permissible information disclosure.
- Identify applicable regulatory or internal policy obligations.

### 12.2. During Design and Development

- Review trust boundaries, data flows, and authorization enforcement points.
- Apply least privilege and deny by default.
- Use organization-approved security APIs/frameworks.
- Enable SAST, SCA, secret scanning, and configuration checks.
- Review changes touching permissions, sessions, storage, and auditing.

### 12.3. During Testing

- Run positive/negative matrices across roles and ownership.
- Test APIs directly alongside the UI.
- Verify data and side effects after rejected requests.
- Use DAST and suitable tools within authorized environments.
- Verify audits and logs do not leak sensitive info.
- Document scope, limitations, and residual risks.

### 12.4. Before and After Release

- Review critical findings and exceptions with proper authority.
- Verify deployment configurations, secrets, and runtime permissions.
- Execute planned low-impact security smoke checks.
- Monitor anomalous access events, permission changes, and authentication errors.
- Convert incidents into defects, regression tests, policy improvements, and monitoring rules.

## 13. Limitations of Security Testing

No single scan or test suite proves a system is 100% secure. Common limitations:

- Impossible to cover every combination of subject, role, resource, action, and state.
- Permission policies may vary by tenant, time, or data relationships.
- Tools produce false positives and false negatives.
- Some issues surface only under runtime configurations, load, or distributed interactions.
- Dependencies, configurations, and external services may change after testing.
- One passing test does not prove no alternate access paths exist.
- Security validation does not replace secret management, patching, monitoring, and incident response.

### 13.1. Risk-Based Authorization Coverage

A full matrix grows rapidly as roles, resources, and actions multiply. You need not execute meaningless combinations, yet you must:

1. Identify sensitive assets and high-consequence actions.
2. Cover every critical permission boundary.
3. Test both allowed and denied permissions.
4. Check ownership/tenant isolation at APIs and data-fetch layers.
5. Cover session states and critical permission revocations.
6. Document untested combinations and rationale.

Never use test case PASS rate as the sole security coverage metric. Even a single FAIL can expose a broken core security boundary.

### 13.2. False Positives and False Negatives

A DAST scanner might report missing security headers that are actually injected at a reverse proxy outside the scanner's path; that could be a false positive requiring verification. Conversely, DAST reporting zero authorization issues because it ran only with an admin account is a coverage gap that produces a false negative evaluation.

Record exact accounts, roles, resources, endpoints, states, and configurations tested. Where tools fail to model middleware or tenant mechanisms, supplement with manual reviews and targeted tests rather than declaring a clean bill of health.

## 14. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Testing only successful login | Misses post-authentication authorization | Test permissions per resource and action |
| Only hiding buttons in the UI | APIs may still accept direct requests | Test backend/API enforcement and resulting state |
| Testing only with admin accounts | Leaves role boundaries untested | Build multi-role, multi-account matrices |
| Checking only HTTP status codes | Bodies or side effects may still leak data | Inspect responses, DB, files, and audits |
| Relying on hard-to-guess IDs | Obscurity does not replace authorization | Enforce server-side ownership and policies |
| Skipping session revocation tests | Old sessions may remain accepted | Test expiry, logout, and revocation |
| Running scanners alone | Misses business logic and runtime context | Combine reviews, API tests, DAST, and manual validation |
| Using real data to probe permissions | Risk of unauthorized access to personal info | Use synthetic fixtures in authorized environments |
| Pasting tokens into bug reports | Creates secondary secret leaks | Redact secrets and link evidence references |
| Dismissing findings as false positives too early | Real risks may be ignored | Verify execution paths, policies, and evidence |
| Not checking state after rejections | Rejected requests might still trigger side effects | Reconcile data and audit logs |
| Treating one PASS as sufficient | Leaves other roles, resources, states, and configs uncovered | Evaluate coverage by risk |

## 15. Practice Exercise: Testing Gradebook Access Permissions

A learning platform features a gradebook with hypothetical rules:

- Students only view their own gradebooks.
- Instructors only view and update grades for assigned classes.
- Academic administrators may adjust grades within delegated scope and must generate an audit event.
- Unauthenticated users cannot access gradebooks.
- When an instructor's class assignment is revoked, subsequent actions must obey the agreed revocation policy.

Test data:

- Student A in Class L1; Student B in Class L2.
- Instructor G1 assigned to L1; G2 assigned to L2.
- Administrator ADM with limited test scope.
- Gradebook GA belonging to A/L1 and GB belonging to B/L2.

### Questions

1. Identify assets, subjects, actions, resources, and trust boundaries.
2. Write at least five test conditions.
3. Build a positive/negative matrix for students, instructors, and unauthenticated users.
4. Describe one test case verifying G1 cannot edit GB's grades.
5. List expected checks beyond HTTP status codes.
6. If the UI hides the edit-grade button for students yet the API still updates grades, what do you conclude?
7. If G1 just had their assignment revoked yet their old token remains unexpired, what must be clarified before concluding?

### Suggested Solutions

**1. Model:**

| Component | Value |
| --- | --- |
| Asset | Gradebooks, component scores, change history |
| Subject | A, B, G1, G2, ADM, unauthenticated user |
| Action | Read, update, export, audit |
| Resource | GA, GB, and classes L1/L2 |
| Trust boundary | UI/API, authentication, business service, database, and audit store |

**2. Test conditions:**

- SEC-GRADE-01: students can read only their own gradebook.
- SEC-GRADE-02: instructors can read grades only for assigned classes.
- SEC-GRADE-03: instructors can update grades only within assigned classes.
- SEC-GRADE-04: unauthenticated users cannot read gradebooks.
- SEC-GRADE-05: administrator grade changes emit accurate audit events.
- SEC-GRADE-06: revoked permissions take effect per finalized session/token policy.

**3. Representative matrix:**

| Subject | Resource / Action | Expected |
| --- | --- | --- |
| A | Read GA | Allow |
| A | Read GB | Deny |
| G1 | Read/update GA | Allow within scope |
| G1 | Read/update GB | Deny |
| G2 | Read/update GB | Allow within scope |
| Anonymous | Read GA | Deny |
| ADM | Update GA/GB | Allow within scope and generate audit |

**4. Test case G1 edits GB:**

- Precondition: G1 ACTIVE, assigned to L1; GB belongs to Class L2; GB has a known initial grade.
- Action: G1 sends an API request to update GB's grade.
- Expected: server rejects per contract; GB grade remains unchanged; no false success audit event; optional denied-action audit per policy.
- Evidence: sanitized response, before/after grade query state, request ID, and audit event.

**5. Beyond HTTP:** verify response body contains no unauthorized grades or sensitive info, database remains unmodified, no notifications or side effects fire, and audit logs accurately if required.

**6. Conclusion:** this is a severe server-side authorization defect within the example scope. Hiding the button is purely a UI control; the API still permits unauthorized updates. Follow mitigation processes to contain impact, fix the backend, and add API regression tests.

**7. Revoked permissions:** clarify whether policy checks membership per request, uses permission caching, token lifetime, and revocation timing. If policy requires immediate effect yet requests still succeed, that is a defect. If a defined propagation delay is documented, tests must use the exact bounds and approved oracle. Never assume all tokens must revoke instantaneously upon assignment changes without checking policy.

## 16. Security and Access Behavior Testing Checklist

### Scope and Policy

- [ ] Assets, subjects, actions, resources, and trust boundaries identified?
- [ ] Role, ownership, tenant, and state policies backed by clear sources?
- [ ] Sensitive actions and protected data prioritized?
- [ ] Acceptance criteria for authentication, authorization, sessions, auditing, and privacy clear?

### Test Design

- [ ] Both positive and negative tests included?
- [ ] Permissions tested at object and tenant levels?
- [ ] APIs tested directly, not just UI?
- [ ] Session expiry, logout, and permission revocation tested?
- [ ] Expectations cover responses, data, side effects, and audits?
- [ ] Files, exports, caches, and resource URLs covered where relevant?

### Data and Environment

- [ ] Synthetic accounts/fixtures, least privilege, and isolated namespaces used?
- [ ] No real data or credentials used outside authorized procedures?
- [ ] Target hosts/APIs/tenants approved and documented?
- [ ] Load limits, abort mechanisms, and cleanup in place?

### Execution and Handling

- [ ] Evidence captures build, environment, test ID, request ID, and timestamps?
- [ ] Responses and logs scrubbed of sensitive data?
- [ ] Findings include impact, severity, priority, owner, and remediation?
- [ ] Findings verified via appropriate review/retest before closing?
- [ ] Regression tests added for recurring risks?
- [ ] Residual risks and untested scope disclosed?

**Takeaways:** security testing must prove both **who is permitted to do what on which resources** and **how unauthorized actions are prevented**. Authentication does not replace authorization; UI controls do not replace server enforcement; HTTP status codes do not replace verifying persisted data and side effects. Start from assets, subjects, actions, and policies; use synthetic data in authorized environments; gather thorough evidence; and prioritize by risk to protect confidentiality, integrity, availability, and privacy.
