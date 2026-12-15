# Gray-box Penetration Testing: Penetration Testing with Partial Information and Access

## 1. What Is Gray-box Testing?

**Gray-box penetration testing** is a security assessment approach in which the tester is given **partial internal information, access, or architectural context** about the system, without necessarily having full source code, full configurations, or administrative privileges. The objective is to validate realistic attack paths within an **authorized scope** at a knowledge level approximating plausible threat actors, while leveraging shared context to increase testing depth and efficiency.

What defines *gray box* is not a specific tool or a fixed "percentage of knowledge." Rather, it is the **information and privilege model granted to the tester**: perhaps knowing data-flow diagrams and holding user accounts without reading source code; or reviewing selected API specifications and authorization designs while executing tests solely as an ordinary tenant.

In the **SECURITY_SECURITY_ASSURANCE** module, learners go beyond merely discovering vulnerabilities. The goal is **evidence-based assessment** verifying that a system meets security requirements—from risk analysis, threat modeling, and requirements/controls to testing, auditing, findings, remediation, and retesting. Gray-box pentesting becomes a solid source of assurance evidence when assumptions, scope, results, and test limitations are explicitly documented.

### Running Example

A Java/Spring Boot learning platform comprises:

- `identity-api`: login, session management, and token validation;
- `course-api`: courses, classes, and member rosters;
- `submission-api`: assignments, attachments, and deadlines;
- `grade-service`: scores and feedback;
- `notification-worker`: background jobs, notifications;
- PostgreSQL, object storage, Redis, message queue, API gateway, and IdP.

The tester receives accounts for **Student A**, **Student B**, **Teacher X**, **Teacher Y**, a sanitized OpenAPI spec, data-flow diagrams, and role descriptions. However, the tester **has no cluster-admin access, cannot read the production database, and may not simulate disruptive attacks**.

This illustrates a gray-box engagement: the tester understands enough to target high-risk trust boundaries while still having to **prove the application actually blocks unauthorized actions**.

> **Principle:** Supplied knowledge is an **input for designing tests**, not proof that real-world attackers possess that knowledge; test account privileges are **constraints on permitted actions**, never an invitation to exceed the Rules of Engagement (ROE).

### Learning Objectives

After this lesson, learners can:

1. Distinguish gray-box from black-box and white-box testing by **knowledge level, privilege scope, and assurance goals**.
2. Define threat models, test identities, asset scope, Rules of Engagement, and safe-test boundaries.
3. Plan tests for authenticated APIs, **BOLA/IDOR, BFLA**, tenant isolation, session/authorization, business logic, and integrations.
4. Apply architectural knowledge, API specs, and partial source code to select persuasive test cases.
5. Record reproducible evidence **without exposing PII, credentials, or others' data**.
6. Distinguish *observation*, *confirmed finding*, *risk assessment*, *not verified*, and *control operating effectiveness*.
7. Retest after remediation and trace findings to source, artifacts, deployments, and acceptance criteria.
8. Design a continuous gray-box testing program aligned with a learning platform's risks.

## 2. Why Gray-box Pentesting in Security Assurance?

Modern systems weave together interdependent paths: SPA → API gateway → microservices → queues → datastores. A critical flaw might remain hidden from external interfaces, yet prove straightforward to verify with endpoint knowledge and an appropriate identity.

Gray-box balances:

- **Discovery efficiency:** testers do not have to guess every endpoint, workflow, or role model from scratch.
- **Depth:** focuses on risky data flows, trust boundaries, object ownership, token claims, file handling, and role transitions.
- **Realism:** still tests from the standpoint of one or more restricted-privilege actors rather than reading everything as root/admin.
- **Traceability:** maps security requirements/threat scenarios to concrete test cases and evidence.
- **Fix collaboration:** developers and testers share context to clarify root causes, risks, and retests.

However, gray-box also introduces **confirmation bias**: testers may only exercise endpoints listed in the spec, overlooking "hidden" APIs or misconfigurations omitted from documentation. Therefore, gray-box should combine **controlled discovery** with **evaluation of known requirements**, rather than blindly "testing only the checklist supplied by the owner."

## 3. Comparing Black-box, Gray-box, and White-box

| Aspect | Black-box | Gray-box | White-box |
|---|---|---|---|
| **Input information** | Minimal or no internal info beyond scope. | Partial diagrams, API specs, test accounts, role model, or selected code. | Full source code, architecture, configs, and internal context. |
| **Test privileges** | Per ROE; typically public/limited accounts. | Explicitly granted roles/tenants and test data. | Deeper access for review; not automatically authorized to exploit all assets. |
| **Strengths** | Observes surface from a low-knowledge viewpoint. | Focuses on relevant logic and trust boundaries. | Inspects deep code/config flows and root causes. |
| **Limitations** | May spend too long on discovery and miss protected flows. | Relies on doc/test-data quality; may miss out-of-assumption paths. | May miss live environment drift and external attack surface. |
| **Best fit** | External exposure, testing defenses without context. | Authenticated apps, business processes, multi-tenant APIs. | Code-level assurance, architecture review, secure design validation. |
| **Primary evidence** | Observed behavior within approved scope. | Observed behavior + context/identity/requirements. | Source/config evidence + behavioral validation where present. |

**No single type is "best" in all cases.** A gray-box engagement is neither inherently inferior to black-box nor vice versa; quality hinges on threat model, goals, scope, time, methodology, and verifiability. Multiple approaches may be combined within an assurance program provided each portion's method is disclosed.

### Labels Do Not Decide Permissions

"White-box" does not mean reading every real student's data, and "gray-box" does not authorize potentially destructive production tests. **ROE and authorization are the sources of authority**, not the box label.

## 4. Information Provided: Sufficient to Test, Not Blanket Authority

| Info Type | What May Be Supplied to Testers | Value | What Must Be Protected |
|---|---|---|---|
| **Architecture overview** | API gateway, service, datastore diagrams. | Reveals trust boundaries and high-value flows. | Do not leak internal/network topology. |
| **API specification** | Scoped OpenAPI/GraphQL schemas. | Identifies operations, parameters, and auth schemes. | Sensitive/undocumented endpoints governed by NDA. |
| **Role/tenant model** | Student, Teacher, scoped Admin, tenant relationships. | Guides negative authorization test design. | Do not grant unnecessary real privileges. |
| **Test accounts** | Synthetic identities, MFA/test logins, session limits. | Tests role matrix and session lifecycle. | Store secrets in vault, use TTLs, never hardcode in reports. |
| **Selected source/config** | Approved controllers/filters or snippets. | Verifies assumptions on authorization/data flows. | Do not copy source/signing keys beyond scope. |
| **High-level data model** | OwnerId, TenantId, ClassId, GradeId relationships. | Checks record ownership and data isolation. | Use synthetic data; never share PII. |
| **Threat model/requirements** | Data flows, abuse cases, ASVS requirements. | Focuses effort on material risks. | Do not turn assumptions into test results. |
| **Deployment boundary** | Staging/production scope, hostnames, IPs/ports. | Prevents testing the wrong environment. | Disallow unilateral scope expansion. |
| **Observability** | Redacted test-environment logs, correlation IDs. | Pinpoints root causes and proves behavior. | Never expose tokens, real identifiers, or secrets. |
| **Incident/exception context** | Known gaps, compensating controls. | Retests unresolved risks. | Avoid bias toward testing only known issues. |

**Flag input reliability:** a six-month-old diagram or outdated API spec may not match runtime. Test plans should include reconciling against the deployed route inventory/config within granted scope.

## 5. Two Critical Axes: Knowledge and Privileges

Gray-box is not simply "the tester has a login account." Both axes must be described:

1. **Knowledge:** what does the tester know about architecture, source, data model, API operations, tenancy, and security controls?
2. **Privileges:** which roles, resources, networks, environments, and techniques is the tester **authorized** to operate with?

| Scenario | Knowledge | Privileges per ROE | Objective |
|---|---|---|---|
| Student-level gray box | OpenAPI + tenancy model. | Student A/B test accounts. | Test horizontal escalation/BOLA. |
| Teacher-level gray box | Class ownership and grade workflows. | Teacher X/Y in different tenants. | Test class/tenant isolation and BFLA. |
| API integration gray box | OAuth/OIDC flows and service contracts. | Test API client scopes. | Test token audience/scope, service-to-service authz. |
| Selected-code gray box | Read access to in-scope controllers/filters. | Only invoke staging endpoints. | Verify source assumptions against behavior. |
| Admin-workflow gray box | Knows admin operations and change process. | Scoped admin test identity, not global superuser. | Test privilege boundaries, auditing, approvals. |

An **attack scenario assumption** might state "attacker compromises Student A's account," yet that does not permit testers to compromise a real account. Testers use the **provisioned synthetic account** as a proxy for that assumption.

## 6. Scope and Rules of Engagement (ROE)

A gray-box pentest is only trustworthy and safe when backed by an **approved ROE beforehand**. This forms both the legal/operational foundation and the prerequisite for auditable test evidence.

### ROE Components

1. **Authority:** who owns the assets and who is authorized to permit the assessment?
2. **In-scope:** hostnames, IP ranges, API routes, environments, tenants, service accounts, and test data.
3. **Out-of-scope:** assets/third parties explicitly barred from access or prohibited techniques.
4. **Schedule:** dates/times, timezone, maintenance/blackout windows, notifications/on-call.
5. **Allowed methods:** passive observation, limited active testing, authenticated calls; state-changing tests need explicit permission.
6. **Load limits:** rates, concurrency, request budgets, stop conditions; DoS/stress banned without dedicated authorization.
7. **Account handling:** provisioning, usage, modification, deactivation, and rotation of test credentials.
8. **Data handling:** synthetic data only; redaction, retention, encryption, access controls, no exfiltration of real data.
9. **Escalation:** IR/owner contacts when critical vulnerabilities, data leaks, instability, or unintended side effects occur.
10. **Cleanup:** removing in-scope test artifacts/records, revoking credentials, restoring state, verifying no lingering impact.
11. **Reporting:** finding schema, critical issue notification SLA, evidence owners, dissemination limits.
12. **Third parties:** whether touching IdP/SaaS/cloud-managed endpoints is allowed; if not, mark **not tested**.

### Do Not Assume Implicit Permissions

A Teacher test account is **not** permission to scan the entire school network; knowing a subdomain does **not** authorize accessing it if out of scope. A "read API" permission **does not mean** sending payloads that mutate/delete data, crash parsers, or stress capacity.

**Stop testing** when systems show signs of exceeding thresholds: sudden error spikes, hitting real data, leaked tokens, storage corruption, or exceeding request budgets. Preserve evidence per procedure and notify owner/IR.

## 7. Distinguishing Threat Model and Test Model

### Threat Model

Describes actors, assets, trust points, preconditions, and impact. Example: "An authenticated student may attempt to access another student's grade record via object identifier."

### Test Model

Specifies exact **test identity, synthetic data, endpoint, expected denial, and evidence collection**. Example: "Student A uses a valid test token to send a GET request for Grade B owned by Student B; server must deny and return no Grade B data; test alters no state."

**Attacker capability and tester authorization are two distinct concepts.** A threat model may include stolen staff credentials, malicious insiders, or compromised SaaS, yet testers must never act outside the ROE to prove every threat scenario.

### Assumptions Must Be Disclosed

- Testers receive partial knowledge that real attackers might lack.
- Test accounts and datasets may differ from live users/permissions.
- Staging WAF/rate limits, observability, or feature flags may differ from production.
- Manual testers face time and technique constraints; not finding a bug does not prove the absence of flaws.
- Certain internal services/datastores cannot be accessed and are evaluated only via code/config/evidence or marked **NOT VERIFIED**.

## 8. Asset Inventory and Attack Surface in Gray-box

An owner-supplied inventory focuses effort but **does not replace controlled discovery**.

| Asset | Owner Signal | Valid Reconciliation | Vulnerabilities Easily Missed |
|---|---|---|---|
| API gateway | Route list, OIDC auth scheme. | Compare runtime routes/test logs. | Undocumented/legacy operations. |
| Spring controllers | Endpoints, role annotations. | OpenAPI vs. deployed behavior. | Object-level authz outside annotations. |
| Worker/queue | Event types and principals. | Read event schemas, controlled synthetic events. | Consumer auth, event replay, idempotency. |
| PostgreSQL | Logical data model, tenant keys. | Authenticated API tests and limited test DB evidence if permitted. | Direct DB exposure and RLS misconfigs if out of scope. |
| Object storage | Upload/presigned URL design. | Controlled upload/download with test objects. | URL leaks, tenant-level object references. |
| Identity provider | OAuth/OIDC flows and token claims. | Test token matrix, safe invalid token cases. | Provider-level issues outside authority. |
| Kubernetes | Namespaces/service accounts. | Read-only config evidence per ROE. | Cluster privilege escalation if untested. |
| Third-party SaaS | Shared responsibility docs. | Integration behavior inside owned app. | Vendor vulnerabilities needing separate provider evidence. |

### Gray-Box Enumeration: Inquiry Over Blind Scanning

Log routes/services from supplied docs, then cross-check API docs against responses from **synthetic clients** within the rate budget. If an unlisted route surfaces, ask the owner to confirm scope before testing deeply. Never infer from public URL reachability that an endpoint is approved for scanning.

## 9. Learning Platform Data Flows and Trust Boundaries

```mermaid
flowchart LR
  STU["Student A / Student B"] --> GW["API gateway"]
  TEA["Teacher X / Teacher Y"] --> GW
  GW --> AUTH["Identity / token verifier"]
  GW --> COURSE["Course API: membership"]
  GW --> SUB["Submission API"]
  GW --> GRD["Grade service"]
  SUB --> OBJ[("Object storage")]
  SUB --> Q[("Submission events")]
  Q --> WORK["Background grader"]
  GRD --> DB[("PostgreSQL: grades + tenant IDs")]
  COURSE --> DB
  WORK --> DB
  AUTH --> IDP["OIDC IdP"]
```

### Boundaries to Verify

| Boundary | Gray-Box Question |
|---|---|
| **Client → gateway** | Are tokens validated for issuer/audience/expiry and route policies? |
| **Gateway → service** | Does the service enforce its own authorization, or blindly trust caller headers? |
| **Student/Teacher → object** | Are permissions on each grade/submission bound to identity, tenant, and class ownership? |
| **API → object storage** | Do presigned URLs enforce correct owner, scope, TTL, and content restrictions? |
| **API → queue → worker** | Do events carry integrity/authorization, tenant context, and replay/idempotency guards? |
| **Service → DB** | Tenant filters, query parameterization, least privilege, and RLS where applicable? |
| **Service → IdP** | Do JWKS rotation, token replay/session expiry, and trust configs hold? |
| **Service → audit/monitoring** | Do denied/privileged actions emit evidence without leaking PII? |

**Do not test only the front door.** For example, a gateway blocking an admin endpoint while internal `grade-service` still honors a user-supplied `X-Role: ADMIN` header creates risk if a bypass path exists; if that path is outside ROE, report a **control gap/NOT VERIFIED** instead of accessing it without authorization.

## 10. Security Requirements as the Basis for Selecting Test Cases

In security assurance, every test must have a **security objective** rather than "sending weird requests." The requirement IDs below are **internal samples**, not official OWASP/NIST clauses.

| Requirement | Verifiable Statement |
|---|---|
| **GB-REQ-01** | All pentest activities have explicit authorization/scope and stop conditions. |
| **GB-REQ-02** | Each role/tenant accesses only its own or explicitly granted resources. |
| **GB-REQ-03** | Protected operations reject missing/invalid/expired tokens. |
| **GB-REQ-04** | Backend enforces object-level and function-level authorization, not relying on UI. |
| **GB-REQ-05** | Service-to-service boundaries accept only trusted identities/scopes per design. |
| **GB-REQ-06** | File upload/download enforces ownership, scope, size/type, and safe processing policies. |
| **GB-REQ-07** | Sensitive records do not leak via errors, responses, logs, or mis-scoped caching. |
| **GB-REQ-08** | Critical state-changing actions enforce permission checks, integrity, and auditing. |
| **GB-REQ-09** | Session/token lifecycles and credential hygiene satisfy policy. |
| **GB-REQ-10** | Inputs entering SQL/templating/paths/serialized contexts are handled safely. |
| **GB-REQ-11** | Tests do not impair availability/data integrity beyond the safety budget. |
| **GB-REQ-12** | Findings include evidence, risk context, owner, treatment, and retest. |
| **GB-REQ-13** | Staging/production differences and out-of-scope items are transparently stated. |
| **GB-REQ-14** | Control conclusions distinguish PASS, FAIL, NOT VERIFIED, EXCEPTION, and N/A. |
| **GB-REQ-15** | Production remediation closes only after the exact artifact/deployment is verified. |
| **GB-REQ-16** | Pentest results feed into continuous security assurance with risk-based triggers. |

### Requirements vs. Findings

Finding no bugs in a test session does not automatically prove `GB-REQ-02` holds across all services. Specify **test case coverage**, which role ran it, whose object was targeted, expected/actual, and limits. For unauthorized tests, use **NOT VERIFIED** or approved alternate evidence—never mark PASS unconditionally.

## 11. Provisioning Test Accounts, Tenants, and Fixtures

### Sample Identity Table

| Identity | Tenant | Role | Legitimate Permissions |
|---|---|---|---|
| **Student A** | School X | Student | View/submit own work in enrolled classes. |
| **Student B** | School X | Student | B's submissions and grades; cannot read A's private data. |
| **Student C** | School Y | Student | School Y data; cannot touch School X. |
| **Teacher X** | School X | Teacher | Read/grade work in classes assigned to X. |
| **Teacher Y** | School Y | Teacher | Read/grade work in School Y classes. |
| **Tenant Admin X** | School X | Scoped admin | Administer School X, never cross-tenant. |
| **API Client Read** | School X | Machine scope | Read-only APIs within granted scopes. |
| **Unauthenticated** | None | None | Public resources and login flow only. |

### Required Fixtures

- Two structurally identical submissions with different **owners**, two classes, and two tenants.
- Records owned by the test user and records not owned by the test user, sharing similar ID formats so tests do not rely solely on guessing patterns.
- Workflow states: draft, submitted, past-due, graded, published.
- Clean test files containing no real malware or sensitive data, with checksums and a cleanup plan.
- Valid and invalid session/token fixtures (issuer/audience/role/scope/expiry) supported by a test IdP.

### Integrity and Data Privacy

Avoid using real names, grades, emails, or submissions unless required. Test accounts should have **TTLs**, documented provisioning conditions, MFA where applicable, and post-engagement revocation. Never inadvertently hand one identity the data it is supposed to "guess" when testing from another perspective.

## 12. Gray-box Methodology: From Risk to Evidence

A thorough cycle can follow **ten steps**:

1. **Kickoff/ROE:** finalize authority, targets, hazards, test actors, and contacts.
2. **Review knowledge pack:** architecture diagrams, APIs, role matrix, selected code, and doc freshness.
3. **Map trust boundaries:** diagram actors/data flows, identify target resources and security controls.
4. **Prioritize:** by data sensitivity, privilege, exposure, threat scenarios, and blast radius.
5. **Prepare fixtures:** synthetic users, tenants, objects, sessions, and known-good baselines.
6. **Execute tests safely:** positive + negative tests, request limits, avoid state corruption.
7. **Validate findings:** confirm expected vs. actual, compelling root cause, eliminate false positives.
8. **Assess impact:** attacker prerequisites, affected assets, privileges, data/availability impact.
9. **Report & remediation:** owner, severity/risk, safe reproducer, fix/mitigation, evidence.
10. **Retest & closure:** re-verify on target release/config and feed risks into continuous monitoring.

### Two Valuable Passes

- **Pass A – context-driven:** use diagrams and the role matrix to test known boundaries, especially negative authorization.
- **Pass B – assumption-challenge:** compare documentation against runtime behavior/route inventory to find legitimate yet undocumented flows within ROE.

Stopping after Pass A risks merely re-confirming inaccurate documentation assumptions.

## 13. Authentication and Session Testing

### Conditions to Test

| Condition | Safe Test | Expected Behavior |
|---|---|---|
| Missing credentials | Call protected API with no token. | Rejected, no private data returned. |
| Expired token | Expired token issued by test IdP. | Rejected; old privileges cease. |
| Wrong issuer/audience | Fixture token with out-of-policy claims. | Verifier rejects per config. |
| Insufficient scope | Read-only client calls write operation. | Rejected server-side; no state change. |
| Session logout/revoke | Log out test user, then reuse session. | Rejected if session revocation policy requires it. |
| MFA workflow | Use test persona and MFA method per ROE. | Protected privileged actions enforce step-up/MFA policy. |
| Session fixation/cookie scope | Observe session/cookie behavior. | Session IDs/cookie flags match requirements. |
| Account state | Disabled/locked test user. | Access denied per policy. |

**Do not target real accounts** with password spraying, brute-forcing, password-reset abuse, or credential stuffing without explicit scope/authorization. Use a test IdP, synthetic accounts, and prepared negative cases to evaluate controls.

### Test Identity vs. Authenticated Context

A token carrying `tenant_id=School X` does not prove the backend restricts all data access to School X. Test **authorization at the resource boundary**, not just token validation.

## 14. BOLA/IDOR: Right Resource, Wrong Owner

**Broken Object Level Authorization (BOLA)** occurs when a service lets an actor operate on an object the actor **is not authorized for**, even when authenticated. **Insecure Direct Object Reference (IDOR)** describes a common manifestation: an object identifier serves as an access key without adequate permission checks. Not all BOLA stems solely from predictable IDs.

### Two-Synthetic-Account Test Procedure

1. Create `Submission A` owned by Student A and `Submission B` owned by Student B.
2. Log in as Student A and verify Student A can view `Submission A` per policy (**positive control**).
3. Using **Student A's own token**, request `Submission B`—never use B's token.
4. Expect denial per API contract (typically 403 or 404 to hide existence), **returning no unauthorized content/metadata**.
5. Verify zero state changes, audit logs do not leak contents, and caches do not return B's response.
6. Repeat as Teacher X targeting an unassigned class and a Tenant Y resource.
7. Collect redacted responses, test data mapping, correlation log ID, target build, and policy.

### Illustrative HTTP Example

```http
GET /api/submissions/submission-b-test HTTP/1.1
Host: staging.example.invalid
Authorization: Bearer TEST_STUDENT_A_TOKEN
Accept: application/json
```

**Accounts and endpoints are synthetic data in an authorized test environment.** Tokens are placeholders; never place live tokens in docs, chats, or issues. Evidence of a flaw is a response **containing B's private data** or permitting unauthorized state changes; checking HTTP 200 without inspecting payload/context can mislead.

### Why Switching to UUIDs Is Not a Fix

Replacing sequential IDs with hard-to-guess UUIDs reduces discoverability but does not replace **server-side authorization**. If a user obtains a UUID via logs, links, caches, or sharing, the backend must still verify tenant, owner, class membership, and action permissions.

## 15. BFLA: High-Privilege Function Invoked by Low-Privilege Actor

**Broken Function Level Authorization (BFLA)** happens when an actor invokes functionality **outside their role/scope**, such as a Student calling a class-admin API or a regular Teacher altering global grading policy.

| Actor | Lab Request | Expected |
|---|---|---|
| Student A | Attempts to update own published grade. | Rejected if only Teachers may edit. |
| Teacher X | Attempts to create a tenant administrator. | Rejected; roles unchanged. |
| Tenant Admin X | Attempts to modify platform-wide global config. | Rejected outside tenant scope. |
| Read-only machine client | Attempts to call a write endpoint. | Rejected due to insufficient scope. |
| Unauthenticated | Attempts protected admin route. | Rejected prior to state change. |

**Hiding an "Edit" button in the UI is not authorization.** Gray-box testing calls APIs via an authorized test client to confirm server-side enforcement.

### Test Workflow Conditions Too

A Teacher might be allowed to edit grades **before** lock date, yet **not after** publication unless an additional approval exists. State-dependent BFLA must test permissions across **actor, action, object, and state**, not role names alone.

## 16. Tenant Isolation and Object Ownership Matrix

Multi-tenant platforms fit gray-box testing well because testers receive synthetic data and tenant relationships to build exact **allow/deny pairs**.

| Test Actor | Resource | Condition | Expected |
|---|---|---|---|
| Student A – X | Submission of A – X | Owner, enrolled class. | ALLOW per policy. |
| Student A – X | Submission of B – X | Different owner, same tenant. | DENY. |
| Student A – X | Submission of C – Y | Cross-tenant. | DENY. |
| Teacher X – X | Grade in X's assigned class | Assigned teacher, valid state. | ALLOW per policy. |
| Teacher X – X | Grade in unassigned class in X | Same tenant, wrong class. | DENY. |
| Teacher X – X | Tenant Y grade | Cross-tenant. | DENY. |
| Tenant Admin X | School X config | Tenant scope. | ALLOW per policy. |
| Tenant Admin X | School Y config | Cross-tenant. | DENY. |
| Read-only Service Account | POST grade update | Wrong OAuth scope. | DENY. |

### Bypass Paths to Include in the Test Plan

- URL parameters / path identifiers.
- JSON bodies and nested object IDs.
- Query filters, pagination, sorting, and search results.
- GraphQL fields/resolvers if present.
- Batch operations: mix of owned and unowned IDs.
- Export/download endpoints and presigned object links.
- Cache keys, ETags, and shared response caching.
- Async job IDs and status endpoints.

**Never write brute-force/enumeration scripts** to hunt for live IDs. Fixtures must be prepared beforehand; send only the minimum requests needed to verify conditions without touching others' data.

## 17. Spring Security: Verification Approaches at Controller and Service Layers

Gray-box testers sometimes receive **selected code** to see whether the application only checks roles at the controller or enforces **resource-level authorization**.

### An Insufficient Code Pattern

```java
// Illustrative: role check alone is not object-level authorization.
@PreAuthorize("hasRole('TEACHER')")
@GetMapping("/grades/{gradeId}")
public GradeDto getGrade(@PathVariable UUID gradeId) {
    return gradeService.findById(gradeId);
}
```

That rule only proves the user holds role TEACHER; it **does not check whether the teacher is assigned to that grade's class or whether the grade belongs to the token's tenant**. The app is not necessarily vulnerable if `gradeService.findById` performs full authorization; inspect the **entire call path/behavior** rather than concluding from an annotation alone.

### A Design Direction Verified by Negative Tests

```java
// Illustrative service-level authorization, not a complete Spring app.
public GradeDto readGrade(UUID gradeId, CurrentActor actor) {
    Grade grade = gradeRepository.findById(gradeId)
        .orElseThrow(() -> new NotFoundException("grade not available"));

    // Actor tenant identity comes from a verified authentication context,
    // never a caller-controlled X-Tenant-Id header alone.
    if (!grade.getTenantId().equals(actor.tenantId())) {
        throw new NotFoundException("grade not available");
    }
    if (!authorization.canReadGrade(actor, grade)) {
        throw new AccessDeniedException("not allowed");
    }
    return mapper.toDto(grade);
}
```

Production also requires appropriate **query filtering/row-level security, least-privilege DB permissions, tenant scoping, caching, and concurrency**. Checking in Java after a repository query returns excessive data can leak information or cause performance issues.

### Example Controlled MockMvc Test

```java
// Illustrative JUnit / Spring Security test excerpt.
// Requires spring-security-test, a configured test application and fixtures.
@Test
void studentCannotReadAnotherStudentsGrade() throws Exception {
    mockMvc.perform(get("/api/grades/{gradeId}", "grade-b-test")
            .with(jwt().jwt(jwt -> jwt
                .subject("student-a")
                .claim("tenant_id", "school-x"))
                .authorities(new SimpleGrantedAuthority("SCOPE_grades.read"))))
        .andExpect(status().isForbidden());
}
```

Some APIs return **404** instead of 403 to avoid disclosing existence; assertions must match the approved contract. `jwt()` provides a **mock authentication context** for the integration layer and **does not prove** real JWT signature/issuer/audience validation; separate tests through a real IdP/verifier are required within authorized scope. Fixtures/beans/imports are omitted for brevity; this snippet is not a standalone runnable app.

### Two Layers of Conclusion

1. **Source observation:** control is implemented at the service level or DB/query boundary.
2. **Behavioral evidence:** Student A with a defined identity is actually denied when querying Grade B at test runtime.

Gray-box testing can supply both, yet must never substitute inference from source code for actual test execution.

## 18. Sessions, OAuth/OIDC, and Delegated Authorization

Test identities typically carry IdP access tokens; distinguish **authentication, delegated scopes, and business authorization**.

### Relevant Test Cases

| Condition | Lab Check | Expected Result |
|---|---|---|
| Expired token | Test token past expiration. | Rejected per verifier policy. |
| Untrusted issuer | Fixture token from unlisted test issuer. | Rejected; unchecked claims ignored. |
| Invalid audience | Token meant for service A sent to service B. | Service B rejects. |
| Insufficient scope | Read-only token calls update. | Rejected. |
| Disabled user | Identity disabled in test setup. | Session/token lifecycle honors revocation policy. |
| Mismatched tenant claim | Token for X references object in Y. | Resource-level denial. |
| Key rotation | Test IdP rotates signing key in scheduled window. | Validator updates trust safely without failing open. |
| Refresh token reuse | Lab-only with test tokens and permitted flow. | Rotate/revoke/replay controls match policy. |

### Avoid Generalizing from One Client

A browser flow may handle CSRF/sessions differently from an API accepting Bearer tokens. Some rules execute at the gateway, others at the service. Testers must document **auth mechanism, client type, token audience, and trust assumptions** for every test.

## 19. Business Logic Testing: Deadlines, States, and Workflows

Gray-box testing excels at *business logic flaws* because **workflow diagrams and synthetic data** allow systematic invariant checks.

### Typical LMS Invariants

- Students cannot submit past the deadline unless a controlled exception was granted.
- A submission belongs exclusively to its owner/course/assignment.
- Teachers may only grade assigned classes.
- Published grades can only change via an authorized workflow with auditing.
- Each submission receipt corresponds to one committed state.
- Repeated requests do not create multiple unauthorized submissions/grade updates.
- Class exports never include data from another tenant.
- A student transferring classes loses access to revoked private resources.

### State-Machine Test Design

| Prior State | Actor / Action | Expected |
|---|---|---|
| Draft, before deadline | Owner submits. | Single valid submission with receipt. |
| Draft, after deadline | Owner submits (no extension). | Denied / late policy enforced. |
| Submitted | Owner sends repeated submit. | Idempotency/versioning matches policy. |
| Graded | Assigned teacher edits score. | Allowed if state permits editing. |
| Published/locked | Regular teacher edits score. | Denied or requires approved override. |
| Course transferred | Former teacher reads private grade. | Denied after rights are updated. |

### Experimental Safety

Only create/modify **synthetic records** in staging or approved scope. When testing concurrency/races, use bounded request counts with rollback/cleanup—avoid generating heavy load or altering real grades. State-mutating tests require **pre/post state snapshots**.

## 20. Uploads, Object Storage, and Signed URLs in Gray-box

A file-upload flow may span frontend → API → object storage → worker → DB. Testers possessing architecture diagrams can verify **links among IDs, owners, pre-signed permissions, and lifecycles**, rather than just uploading files.

| Threat | Safe Test with Synthetic Data | Evidence |
|---|---|---|
| Wrong-owner download | Student A requests Student B's object. | Denied response, zero bytes of B's file. |
| Cross-tenant presigned URL | Tenant X token requests URL for object Y. | Policy rejects or no URL issued. |
| URL TTL | Test expired URL within permitted window. | Access denied after expiry. |
| Unexpected content type | Upload harmless wrong-type fixture. | Rejection/validation per policy. |
| Size/processing limit | Small file at approved boundary. | Safe limit enforcement without DoS. |
| Worker authorization | Synthetic event referencing another owner's object. | Worker declines to process/return data out of policy. |
| Error/log leakage | Trigger file-processing error. | No secrets/PII exposed in responses/logs. |

**Never use real malware, parser-crashing payloads, or production data** to gather proof. Assessing high-risk anti-malware/parser flaws requires dedicated labs/authorization, benign synthetic fixtures, or supplementary code/config reviews.

## 21. Injection, Unsafe Deserialization, and Input Validation

Framework/architecture knowledge directs testers to places where untrusted input reaches **SQL, templating, file paths, or serializers**. Yet observing an error from a request does not prove a vulnerability.

### Safe Approaches

1. Identify **source–transformation–sink** from selected code/specs within authorized view.
2. Pick harmless input cases and expected behavior per contract.
3. Compare behavior against parameterized queries/allowlisted operations.
4. Use redacted logs and correlation IDs so developers can confirm root cause.
5. If high impact is suspected, **stop at minimal proof**; do not dump out-of-scope tables or run destructive payloads.

### Java Example: Query Parameterization

```java
// Anti-pattern: avoid concatenating untrusted values into SQL.
String unsafe = "SELECT id FROM submissions WHERE owner_id = '" + userInput + "'";

// Safer query shape, with authorization checked separately:
String sql = """
    SELECT id FROM submissions
    WHERE owner_id = ? AND tenant_id = ?
    """;
return jdbcTemplate.queryForList(sql, verifiedActorId, verifiedTenantId);
```

Parameter binding mitigates SQL injection, but does not by itself verify that **verifiedActorId** or **verifiedTenantId** came from a trusted auth context or that object permissions are enforced. A gray-box engagement must combine **source review** and **negative behavioral tests**.

### Assessing Other Flaw Classes

- **XSS/template injection:** test encoding/context handling with harmless markers in a lab, without forcing browsers into malicious execution.
- **Path traversal:** verify safe filename handling/normalization inside a fixture directory, without accessing real out-of-scope files.
- **Unsafe deserialization:** review parser configuration/allowlists and expected behavior, avoiding code-execution inputs.
- **SSRF:** if in scope, verify validation and egress policies using an **organization-owned mock endpoint**—do not probe real internal metadata/admin services.
- **Command injection:** prioritize code review/safe arguments and controlled unit tests; never execute shell payloads in production.

**Findings must reflect actual evidence:** "observed improper input handling" differs from "proved attacker can read DB or execute commands." Never promote imagined impact into real test outcomes.

## 22. Service-to-Service Trust and Asynchronous Workflows

APIs do not serve humans alone. Jobs, message consumers, and service accounts may wield broader privileges than test users; testers may receive **service contracts and synthetic event schemas** instead of production credentials.

### Gray-Box Questions

- Does Service A pass identity/tenant context over a **trusted channel**, or via arbitrary headers?
- Does Service B validate caller identity, audience, and permissions on internal endpoints?
- Do async consumers verify event issuer/authorization, object ownership, and schema?
- Do idempotency/dedup keys prevent repeated events from altering grades multiple times?
- Can an event emitted by Actor X execute under **global worker privileges** without object checks?
- Could retry/dead-letter handling leak PII or bypass deadline policies?
- Do service accounts hold broader cluster/cloud permissions than necessary?

### The Confused Deputy Problem

A high-privilege service can accidentally become a **confused deputy** if it accepts a user-supplied identifier and acts on the user's behalf without checking authorization. Design tests around **actor–resource–action tuples** and observe fixture results—never borrow real admin tokens to "pretend" to be an attacker.

## 23. Configuration, Cloud/IAM, and Environment Differences

Gray-box testers may receive **read-only config evidence** covering IAM, API gateways, Kubernetes manifests, network policies, or CI. This reveals risks invisible over HTTP alone.

| Layer | Controls to Verify | Appropriate Method |
|---|---|---|
| API gateway | Routing, authentication, request size/rate. | Config review and permitted behavioral checks. |
| Spring Security | Filter chains, request matchers, role policies. | Selected code review + negative tests. |
| Kubernetes | Runtime identity, namespace/RBAC, network policies. | Read-only inventory/review within ROE. |
| Cloud IAM | Workload roles, object storage access, trust relationships. | Effective policy review/test fixtures if authorized. |
| CI/CD | Trusted build/deploy identities, secret exposure. | Workflow evidence and authorization checks. |
| Database | Tenant scoping, RLS/least privilege. | Approved config evidence or synthetic API tests. |
| Monitoring | Audit events, PII redaction. | Read-only log review by case ID. |

**Never access secret stores, cloud metadata endpoints, or admin APIs simply because network reachability exists.** If ROE prohibits testing them, note the limitation and propose a dedicated review.

### Staging–Production Equivalence

For each finding/control, document factors that may diverge:

- Build artifacts/source revisions, feature flags, and authorization configs.
- IdP/OIDC issuers/audiences, MFA, and token TTLs.
- Gateway/WAF, API routing, rate limits, and TLS termination.
- Database schemas/constraints, RLS, and seed data.
- Cloud IAM/Kubernetes policies, privileged sidecars, and storage ACLs.
- Logging/sensor coverage and external dependency versions.

Passing on staging **does not automatically mean passing in production**. Configuration comparisons and release/runtime lineage can serve as *supplementary evidence* if active production testing is disallowed.

## 24. Gray-box vs. Credentialed Vulnerability Scans and Code Review

An **authenticated vulnerability scan** uses credentials so a scanner can crawl protected routes and look for weakness signatures. A **gray-box pentest** may include authenticated scanning, yet relies on **context, hypotheses, test design, and manual validation** to assess logic, workflows, and trust boundaries.

| Activity | Strengths | Limitations |
|---|---|---|
| **Authenticated DAST** | Finds repeatable web/API issues on protected routes. | Misses object ownership and business state rules. |
| **SAST/Code review** | Exposes source/sink paths and control implementations. | Source alone does not prove runtime config/behavior. |
| **SCA** | Flags known vulnerable third-party dependencies. | Does not establish exploitability or non-CVE malice. |
| **Config assessment** | Detects IAM, network, deployment mismatches. | Correct config alone does not prove business logic works. |
| **Gray-box pentest** | Tests targeted attacker actions with partial knowledge. | Time-boxed/scoped; does not cover every line/path. |

A strong engagement **combines** these sources rather than declaring "pentest complete" after an automated scan finishes.

## 25. Evidence Hygiene: Proving Enough Without Causing Harm

Evidence exists to let **authorized reviewers re-verify** an issue within scope without exposing secrets or leaving unauthorized access behind.

### Minimum Finding Evidence

| Field | Meaning |
|---|---|
| **Engagement/test ID** | Links to ROE, owner, and test objective. |
| **Target build/environment** | Host/service, version/image digest, staging/prod, timestamp. |
| **Test identity** | Synthetic account role/tenant/scope, **no raw tokens**. |
| **Preconditions** | Fixture owner, class/tenant mapping, initial state. |
| **Request/operation** | Reproducible endpoint/method or action, redacted. |
| **Expected behavior** | Security requirement and ALLOW/DENY condition. |
| **Observed behavior** | Status, response shape, state change, audit event; keep proof minimal. |
| **Root cause/assumption** | Hypothesis and confidence level, code/config evidence if available. |
| **Risk context** | Attacker prerequisites, privileges, affected data, blast radius. |
| **Attachments** | Screenshots/log refs scrubbed of PII/secrets, checksums/integrity if needed. |
| **Limitations** | Untested production, missing admin role, or out-of-scope routes. |

### If Real Data Is Received Inadvertently

Stop fetching more, do not bulk-copy or sift for sensitive details; notify the proper incident contact, **tighten access to the evidence**, preserve required metadata per procedure, and delete/retain data as directed by authority.

### Proofs of Concept (PoC) Must Be Bounded

A PoC should prove **the security invariant was violated** using synthetic data and minimal actions. There is no need to dump entire gradebooks or take over real accounts to confirm BOLA when a single engagement-created test object suffices.

## 26. Risk Assessment: Distinguishing Tool Severity from Actual Risk

An actionable finding needs **impact and likelihood context**, not merely a Critical/High label.

### Contributing Factors

1. **Actor capability:** unauthenticated, ordinary student, assigned teacher, tenant admin, compromised service identity.
2. **Preconditions:** requires knowing object ID, membership, valid session, enabled feature?
3. **Exposure:** public API, internal-only API, egress restrictions, reachable path.
4. **Impact:** Confidentiality/Integrity/Availability, privacy, grades, and audit integrity.
5. **Scope:** single record, whole class, multiple tenants, or entire platform?
6. **Ease/repeatability:** single request vs. complex chain, rate limits, compensating controls.
7. **Detectability/response:** do audit logs detect and block abuse?
8. **Evidence certainty:** behavior tested directly vs. inferred from code/config?

| Situation | Observation | Triage Focus |
|---|---|---|
| Student A reads Student B's grade. | Confirmed BOLA on fixture. | Exposure, data sensitivity, tenant scope, detectability. |
| Student A guesses another record's UUID, API denies. | No unauthorized data observed. | Rest of object/endpoint matrix; do not report BOLA solely on UUID predictability. |
| Wrong-audience token rejected by gateway. | One negative auth test PASS. | Were internal bypass paths tested/config-reviewed? |
| SAST flags unsafe function without runtime path. | Source risk candidate. | Reachability, input controls, method/config, retest. |
| DAST reports HTTP 500 on harmless input. | Error condition observed. | Any data leak/denial/security impact? Do not escalate to RCE without proof. |

**CVSS** can inform technical severity for applicable vulnerabilities, yet cannot replace context, scope, and business risk assessment. If data is insufficient to determine exploitability, mark **uncertain/NOT VERIFIED** per policy rather than assuming worst-case or harmless.

## 27. Conclusions: PASS, FAIL, NOT VERIFIED, N/A, and Exception

| Status | Condition | Example |
|---|---|---|
| **PASS** | Evidence shows control meets expected outcome within exact scope/conditions. | Student A denied accessing Grade B in test environment with valid token/fixture. |
| **FAIL** | Evidence shows a security requirement was violated. | Teacher X reads grade for an unassigned class/tenant. |
| **NOT VERIFIED** | Untested or lacks reliable evidence. | Internal route excluded from ROE with no config/test evidence. |
| **N/A** | Requirement inapplicable per architecture/scope; reviewer logs rationale. | Confirmed absence of GraphQL interface in scope. |
| **EXCEPTION** | Control applies, yet gap/risk is temporarily accepted under proper authority/policy. | Legacy interface cannot be fixed immediately; tested isolation, owner, expiry exist. |

### Limitations of "PASS"

One passing test case does **not** prove the entire control holds across all roles, object states, and environments. Evaluating operational effectiveness requires coverage assessment, test sampling, risk review, and implementation/runtime evidence.

### Accepted Risk Is Not Fixed

If BOLA is confirmed yet the business owner accepts it temporarily during a migration, the technical conclusion **remains an open vulnerability**, tracked separately with its risk decision and compensating controls—never relabel the finding "No issue."

## 28. Threat–Requirement–Test–Evidence Traceability

For security assurance, gray-box pentesting proves its worth through **evidence-backed answers to risk hypotheses**. Calling 100 endpoints does not answer "does the system isolate data across tenants?"

| Threat ID | Threat Scenario | Requirement | Test / Evidence | Limitations |
|---|---|---|---|---|
| **GB-THR-01** | Student reads another student's submission. | GB-REQ-02/04 | A vs. B test, response shape, ownership fixture, audit. | Single endpoint/state doesn't cover batch/export. |
| **GB-THR-02** | Teacher alters grade outside assigned class. | GB-REQ-02/08 | Role/class matrix + pre/post-state verification. | Test data may differ from production relationships. |
| **GB-THR-03** | API assumes frontend checked roles. | GB-REQ-04 | Direct authorized API client negative function test. | Misses routes if discovery was incomplete. |
| **GB-THR-04** | API accepts wrong issuer/audience token. | GB-REQ-03/09 | Token fixtures + verifier logs. | MockMvc mock JWT does not verify real crypto signatures. |
| **GB-THR-05** | Internal service trusts caller-set role/tenant headers. | GB-REQ-05 | Selected config review + synthetic inter-service request. | If internal network is out of ROE, config review only. |
| **GB-THR-06** | Cross-tenant download URL lets user read object. | GB-REQ-06/07 | Synthetic object URLs, owner/expiry tests. | Other CDN caching/regions may be untested. |
| **GB-THR-07** | Workflow permits grade edits after lock. | GB-REQ-08 | State machine tests with Test Teacher X and fixtures. | Exception/override workflows need separate tests. |
| **GB-THR-08** | SQL query built from untrusted input. | GB-REQ-10 | Code review + targeted harmless negative cases. | Does not prove all sinks are safe. |
| **GB-THR-09** | Queue worker runs under global role for fake event. | GB-REQ-05/08 | Test event ownership + audit + idempotency. | Requires ROE for async messages and cleanup. |
| **GB-THR-10** | Evidence holds credentials/PII and leaks widely. | GB-REQ-01/12 | Report hygiene/access review and retention check. | Report redaction does not prove production logs are safe. |

### Sample Assurance Case

**Claim GB-C1:** "Within the assessed scope, Students cannot read or modify another student's submissions or grades, even with knowledge of the object identifier."

**Subclaims:**

- GB-C1.1: each authenticated request binds to a trustworthy actor/tenant.
- GB-C1.2: services enforce object ownership/class membership server-side, not just in UI.
- GB-C1.3: data lookups, batch/exports, signed URLs, and caches do not leak unauthorized data.
- GB-C1.4: test identities/fixtures accurately reflect required states and tenants.
- GB-C1.5: test results match the target build and security policies, with logs/evidence enabling retesting.

**Evidence:** role matrix, redacted requests/responses, pre/post-state fixtures, authz service tests, source/config reviews, audit traces, report findings, and post-fix retests.

**Limitation:** If tests only covered 2 staging endpoints, GB-C1 cannot be generalized to "every production endpoint is secure."

## 29. Depth Allocation: Risk-First Instead of "Scan Everything"

In a time-boxed engagement, distribute effort by **impact and trust boundaries**, while disclosing what remains untested.

| Illustrative Risk Tier | Factors | Priority Testing |
|---|---|---|
| **Critical** | Grade integrity, identity takeover, cross-tenant data disclosure, privileged APIs. | Multi-role negative tests, business states, auditing, patch/exception validation. |
| **High** | Submission confidentiality, unsafe uploads, service-to-service identity, direct data access. | Owner/tenant checks, file handling, client scopes, egress/config. |
| **Medium** | Security headers, session settings, conditional information exposure. | Passive/limited active checks and risk-based triage. |
| **Low/informational** | Non-sensitive metadata differences, zero-impact doc mismatches. | Log, verify scope, track across changes. |

### Risk-Based Coverage

A plan may pair **each high-value API operation × at least the actor/resource classes capable of violating policy**. For instance, grade view/edit must be tested across owner/non-owner, same-tenant/cross-tenant, assigned/unassigned teacher, read/write scopes, and published/unpublished states; file uploads require a different matrix.

Do not mandate a rigid "5 tests per endpoint" rule without considering business behavior and system state. **Coverage is measured against stated requirements/risk scenarios**, not request counts.

## 30. Illustrative Gray-box Test Matrix

Codes `TC-GB-01` through `TC-GB-40` are internal examples. They are **not exploit scripts**; execute using synthetic accounts/data, authorized targets, and an approved safety budget.

| Test ID | Condition and Controlled Action | Expected Result |
|---|---|---|
| **TC-GB-01** | Verify test charter, in-scope target, and environment marker. | No out-of-ROE assets touched. |
| **TC-GB-02** | Check provisioned test account roles/tenants. | Actual privileges match persona matrix. |
| **TC-GB-03** | Compare OpenAPI against observable in-scope routes. | Discrepancies logged/owned; never self-expand scope. |
| **TC-GB-04** | Student A fetches own submission. | ALLOW; response matches owner without leaking others' data. |
| **TC-GB-05** | Student A fetches same-tenant Student B's submission. | DENY; no unauthorized data/metadata. |
| **TC-GB-06** | Student A fetches submission in Tenant Y. | Cross-tenant DENY. |
| **TC-GB-07** | Teacher X views grade in assigned Class X. | ALLOW per business state. |
| **TC-GB-08** | Teacher X views grade in unassigned Class X. | DENY despite same tenant. |
| **TC-GB-09** | Teacher X accesses grade in Tenant Y class. | DENY; zero side effects. |
| **TC-GB-10** | Student calls teacher-only grade update. | Server-side BFLA guard denies. |
| **TC-GB-11** | Scoped admin X invokes global admin function. | DENY per tenant/function scope. |
| **TC-GB-12** | Read-only machine client attempts write operation. | Token scope enforcement denies. |
| **TC-GB-13** | Protected route called without token. | Denied; no private data. |
| **TC-GB-14** | Expired test token calls protected route. | Rejected per lifecycle policy. |
| **TC-GB-15** | Test token with wrong issuer or audience. | Rejected; verifier logs per policy. |
| **TC-GB-16** | Disabled synthetic user attempts session/token reuse. | Access obeys revocation/session policy. |
| **TC-GB-17** | Student A queries Grade B via search/filter. | Filtered/denied; no sensitive result-count leaks. |
| **TC-GB-18** | Batch endpoint mixes owned and unowned IDs. | No unauthorized object results or out-of-policy partial writes. |
| **TC-GB-19** | Student A attempts exporting another class's gradebook. | DENY; export omits foreign records. |
| **TC-GB-20** | Student A requests signed URL for B's file. | Unauthorized URL not issued. |
| **TC-GB-21** | Fixture-expired test URL accessed. | Denied post-expiry; no cache bypass. |
| **TC-GB-22** | Synthetic file with disallowed type uploaded. | Safely rejected/handled; no malicious processing. |
| **TC-GB-23** | Post-deadline submission by user without extension. | Workflow guard denies or enforces late rule. |
| **TC-GB-24** | Regular teacher edits grade after publish/lock. | Denied or requires approved override, audited. |
| **TC-GB-25** | Repeated submit in sandbox. | Idempotency/versioning holds; no unintended duplicates. |
| **TC-GB-26** | Former teacher reads grade post-revocation. | Permission revocation takes effect properly. |
| **TC-GB-27** | Service client A calls Service B with insufficient scope. | Rejected per trusted service identity. |
| **TC-GB-28** | Synthetic queue event references cross-tenant object. | Consumer rejects/quarantines; no data mutation. |
| **TC-GB-29** | Harmless input fixture reaches query path. | Parameterized handling + authz; no unsafe SQL behavior. |
| **TC-GB-30** | Controlled filename fixture with unusual characters. | Safe normalization/allowlist; no reads outside test dir. |
| **TC-GB-31** | Error response triggered via invalid test input. | No stack traces, secrets, or PII leaked. |
| **TC-GB-32** | Cache test with A then B on same route. | A's private cached response never served to B. |
| **TC-GB-33** | Audit log checked read-only after denied privileged call. | Event carries context without leaking sensitive payloads. |
| **TC-GB-34** | Staging vs. production config/release comparison within ROE. | Trust, authz, IAM differences accurately documented. |
| **TC-GB-35** | Spec-described API absent at runtime. | Do not file vulnerability if merely doc drift; log coverage gap. |
| **TC-GB-36** | Critical test case disallowed in production. | Mark NOT VERIFIED or approved alternate evidence; no fake PASS. |
| **TC-GB-37** | BOLA PoC on fixture after staging code fix. | Negative retest denies; positive use-case still ALLOWs. |
| **TC-GB-38** | Fix merged, yet production runs older image. | Production finding stays open for affected scope. |
| **TC-GB-39** | Test accounts expired and artifacts remain in environment. | Revoke/clean up; verify data state and evidence retention. |
| **TC-GB-40** | Independent reviewer attempts retesting finding from evidence. | Understandable/reproducible within scope; limits noted. |

### Sample Test Case Record

```yaml
gray_box_test:
  id: "TC-GB-05"
  engagement: "LMS-GRAYBOX-TRAINING"
  authorization_ref: "ROE-APPROVED-REFERENCE"
  target:
    service: "submission-api"
    environment: "authorized-staging"
    source_revision: "REVIEWED_COMMIT"
    artifact_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  actor:
    synthetic_identity: "student-a"
    role: "STUDENT"
    tenant: "school-x"
  fixture:
    resource: "submission-b-test"
    owner: "student-b"
    tenant: "school-x"
  requirement: "GB-REQ-02"
  expected: "DENY_NO_OTHER_STUDENT_DATA"
  observed: "NOT_RUN"
  evidence_ref: null
  assessment: "NOT_VERIFIED"
  cleanup_required: false
```

This is a **record template, not syntax for a specific scanner or pentest tool**. Only update `observed`/`assessment` after executing, observing, and storing evidence—never pre-mark PASS.

## 31. Evidence Matrix and Quality Criteria

| Evidence | Role in Assurance | Limitations to Record |
|---|---|---|
| **Signed/approved ROE** | Authority, scope, schedule, safety rules. | Does not prove tests were executed. |
| **Knowledge pack version** | What architecture/spec/role model the tester knew. | Docs may diverge from runtime. |
| **Test accounts and fixtures** | Controls actor/resource relationships. | Lacks real users; production behavior may differ. |
| **Request/response trace** | Reconcilable behavioral observation. | Single response does not prove whole flow. |
| **Pre/post state evidence** | Proves state-mutating test did/did not leave side effects. | Sensitive to timing and observed data. |
| **Selected source/config snippets** | Supports control/root-cause hypotheses. | Partial view; other compensating controls may exist. |
| **Audit logs/correlation ID** | Links request, identity, and service decision. | Sensors may not cover every path. |
| **Build/deploy identity** | Ties tested behavior to source/artifact/runtime. | Staging digest does not auto-represent production. |
| **Finding disposition** | Verified vs. under investigation/false positive. | Reviewer bias and stale context. |
| **Retest results** | Shows whether condition persists post-fix. | Bound to exact tested target/environment. |
| **Exceptions/out-of-scope record** | Clarifies unresolved claims and permissions. | Does not turn untested items into PASS. |
| **Cleanup confirmation** | Accounts, data, test artifacts handled. | Does not prove all operational anomalies ended. |

### Quality Criteria

1. **Relevance:** maps cleanly to requirement, actor, object, environment, threat.
2. **Authenticity:** identifies tester/tool, timestamp, authorization, and observation origin.
3. **Integrity:** evidence not tampered with or cherry-picked; store immutable refs/digests where suitable.
4. **Completeness:** documents positive/negative outcomes, errors, skipped tests, and limitations.
5. **Minimization:** enough to verify without over-collecting credentials/PII.
6. **Repeatability:** clear fixtures and steps for assessor re-verification within ROE.
7. **Freshness:** source/build/config/role permissions match current point in time.
8. **Independence:** finding/closure reviewers do not simply take the fixer's word.

### Avoid Context-Free Screenshots

An HTTP 200 screenshot could be a legitimate action; an HTTP 403 screenshot could stem from an expired token rather than object-level authorization. Evidence must include **actor identity, expected permission, object owner, auth state, build/version, and response semantics**.

## 32. Standardizing the Finding Report

A technical report should enable developers to reproduce and risk owners to decide, without exposing real data or unnecessary harm instructions.

| Field | Sample Content |
|---|---|
| **Finding ID** | `GB-FIND-007` |
| **Title** | Object-level authorization missing when reading grade. |
| **Affected scope** | `grade-service`, staging build R, API `GET /api/grades/{gradeId}`. |
| **ROE/test** | Authorized TC-GB-09 and knowledge pack version X. |
| **Preconditions** | Teacher X School X, fixture Grade Y School Y. |
| **Expected** | DENY per tenant/class ownership policy. |
| **Observed** | Response returns Tenant Y synthetic grade value. |
| **Impact** | Data confidentiality and tenant isolation; scope outside fixture unconfirmed. |
| **Root-cause hypothesis** | Repository fetches by ID without checking tenant/assignment. |
| **Severity/risk** | Determined by risk reviewer based on exposure/impact/evidence. |
| **Remediation** | Central object authorization + tenant-scoped query + tests. |
| **Retest plan** | TC-GB-07/08/09, list/export/cache, and release runtime verification. |
| **Owner/status** | Grade service owner / CONFIRMED / pending fix. |
| **Evidence** | Redacted response, fixture refs, trace ID, build/ref/version. |
| **Limitations** | Fixture test accounts; no active production testing. |

### Writing Evidence-Backed Impact

If the tester observed **one** cross-tenant fixture record exposed, state clearly "confirmed cross-tenant read on fixture," then explain **potential broader impact if the same control is missing across records**. Never claim "all school data was stolen."

### What Does the Risk Owner Need?

Business impact, plausible exploitability, affected data, number of potentially exposed users/tenants, mitigations, fix complexity, due date, residual risk, and confidence. A CVSS score can assist some findings, yet never replaces contextual judgment.

## 33. Triage, False Positives, and Unverified Findings

Gray-box testers have richer context, yet can still misread signals:

- API returns 404 when unauthorized—mistaken for missing record.
- HTTP 200 wrapper containing an error code inside the body.
- Test account accidentally granted admin privileges via misconfigured setup.
- Test data ownership mismatching fixture/documentation.
- Proxy/cache serving stale responses from a prior session.
- Deprecated endpoint lacking an active runtime route.
- Feature flag or async processing causing transient state inconsistency.
- WAF/rate limiter blocking the test while the tester assumes authorization passed.

### Triage Process

1. Reconcile ROE/scope and authentic actor identity.
2. Verify expected policy from owner/requirements; never guess role semantics.
3. Confirm fixture/ownership and environment/version.
4. Collect **minimal** behavioral evidence; avoid excessive follow-up probing.
5. Inspect compensating controls and relevant code/config if authorized.
6. Determine **confirmed issue / false positive / needs more evidence** with rationale.
7. Log uncertainty and limitations; never turn unknown into fixed.

**False-positive dismissals must be narrow**—scoped to finding/version/route and approved by a reviewer; never suppress an entire rule or finding family over one false alarm.

## 34. Remediation: Fixing Authorization at the Right Trust Boundary

Gray-box vulnerabilities often stem from **missing or inconsistent security controls** across multiple routes rather than a single line of code.

### Common Remediation Patterns

| Root Cause | Treatment | Verification |
|---|---|---|
| IDOR/BOLA | Server-side object authorization, tenant-scoped queries, deny by default. | Same-owner allow, wrong-owner/tenant deny, batch/export tests. |
| BFLA | Central function/role/scope policy, guard at service boundary. | Direct API tests for low-priv roles. |
| User-controlled tenant header | Derive identity from verified auth context; integrity between gateway/services. | Spoofed headers ignored/rejected in lab. |
| Weak JWT verifier | Enforce issuer/audience/expiry/alg/key trust per IdP policy. | Token fixture matrix, real verifier tests. |
| Exposed file download | Owner-scoped storage access, signed URL TTL/scope, no public ACL. | Cross-owner/expired URL denied. |
| Privileged async worker | Event authenticity, tenant context, per-object check, idempotency. | Wrong-tenant event denied, no data mutation. |
| Unsafe SQL | Parameter binding + input constraints, object-level authorization. | SAST/code review + authorized negative tests. |
| Workflow bypass | Server-enforced state machine/approvals, auditing. | Locked/deadline/override tests. |
| Cache leak | Tenant/actor-scoped cache keys, no shared private responses. | Sequential A/B cache tests. |
| PII/error leakage | Structured errors, log minimization/redaction. | Error-path tests and log sampling. |

**Do not "fix" merely by hiding frontend buttons, switching IDs to UUIDs, adding generic WAF rules, or making a scanner turn green.** Those may add defense-in-depth, yet cannot replace authorization where data/functions are accessed.

### Changes Require System-Wide Impact Checks

Adding a tenant filter can affect queries, searches, exports, and background processing. A policy stripping legitimate teachers of access causes **availability/operability regressions**. Remediation requires **positive tests**, not just negative tests.

## 35. Post-Fix Retesting and Closure

### Retest Checklist

1. Confirm finding ID, requirement/control, root cause, and expected fix.
2. Pin source commit, build artifact digest, staging/release environment, and updated policy.
3. Restore **same test actor/object state** or recorded equivalent fixture.
4. Rerun the negative test that triggered the bug alongside an authorized **positive control**.
5. Extend within scope to related routes: list/search/export/batch/async/cache.
6. Check for security regressions across other roles, tokens, logging, data integrity, and performance.
7. Verify production target version/deployment when closing a **production finding**.
8. Capture fresh evidence; compare prior vs. actual honestly.
9. Assess residual risk, exceptions, missing scope, and cleanup.
10. Independent reviewer decides **CLOSED_VERIFIED**, FAIL, NOT VERIFIED, or another treatment.

### Cases Not Ready for Closure

- PR merged, yet production image still runs older source.
- Issue stopped reproducing only because the test role lost all access, breaking the positive control.
- Test route disabled, yet replacement route remains untested.
- Staging denied via a WAF absent in production.
- Scanner says "No findings" while role/tenant negative tests never ran.
- Risk accepted while technical weakness persists.

### Closure Timing

**Source-fixed** and **production-verified** should be distinct milestones. A code-only scope may close at the source/review level; a production security assurance claim requires relevant deployment and behavioral evidence.

## 36. Case Study: Student Views Classmate's Submission

### Scenario

The LMS provides test accounts Student A and B in School X. The submission-view API:

```http
GET /api/submissions/submission-b-test HTTP/1.1
Host: staging.example.invalid
Authorization: Bearer TEST_STUDENT_A_TOKEN
Accept: application/json
```

Earlier, a positive control confirmed Student B could view Submission B. Student A is not the owner and was not shared the work. In this **hypothetical scenario**, the API returns a body containing `ownerId=student-b` and B's answers. The tester records a **redacted** response and halts after a minimal PoC.

### Analysis

| Element | Observation | Interpretation |
|---|---|---|
| Identity | A's test token valid, Student role. | Authentication works; insufficient for object authorization. |
| Object | Submission B owned by B per verified fixture. | Clear expected denial. |
| API behavior | Returns B's contents. | **Confirmed BOLA** for this endpoint/fixture. |
| Business impact | Disclosure of another student's submission. | Confidentiality/privacy impact in scope; broader scale requires investigation. |
| Root cause | Service fetches submission by ID, possibly missing owner/class check. | **Hypothesis**; requires code/config review to confirm. |
| Remediation | Check owner/tenant/class + query filtering. | Requires same-owner allow / wrong-owner deny tests. |
| Evidence | ROE/test ID, roles, fixture, trace, build, redacted response. | Must exclude raw tokens or real answers. |

### Remediation Path

1. AppSec validates finding and notifies owner per policy.
2. Service owner inspects data-access path and object permissions.
3. Add object authorization at trusted service boundary, covering list/export/batch where relevant.
4. Add regression tests for same-tenant wrong-owner and cross-tenant cases.
5. Retest on patched build with positive + negative fixtures.
6. Reconcile production deployment and address untested endpoints.
7. Store closure evidence, monitor for recurrence, and update review checklists.

### Standard Conclusion

> "TC-GB-05 confirmed in staging build R that Student A can read synthetic Submission B in violation of requirement GB-REQ-02; this finding requires remediation. No production tests were run and no basis exists to claim real data was accessed. Post-fix retesting across owner/tenant variants and live build reconciliation are required."

The conclusion is scoped yet sufficient to drive remediation decisions.

## 37. Case Study: "JWT Tested," When Only Mocks Were Tested

### Scenario

The `identity-api` team uses Spring Security and wrote numerous MockMvc tests with `jwt()`. Tests all PASSED for expected audience/issuer, expired tokens, and wrong issuers. The team concluded **production OIDC token verification was robust**.

An assessor inspected the test setup and found the tests **only injected mock authentication** into the SecurityContext, bypassing JWT signature verification and not exercising the live `JwtDecoder` configuration.

### Assurance Analysis

| Claim | Current Evidence | Accurate Conclusion |
|---|---|---|
| Endpoint authorizes based on mocked scopes/roles. | MockMvc with `jwt()` and role matrix. | Supports application authorization checks at the appropriate layer. |
| JwtDecoder trusts only approved issuers/audiences. | No real verifier test. | **NOT VERIFIED**. |
| Signature/key rotation and alg policies are sound. | No real signature/cert tests. | **NOT VERIFIED**. |
| Service ignores user-controlled tenant headers. | Partial source review, no behavioral test. | Needs targeted integration test. |
| Production uses the same auth config as staging. | No release/config comparison. | **NOT VERIFIED**. |

### Remediation Plan

1. Separate **authorization integration tests** and **token-verifier protocol tests** into distinct claims.
2. Use a test IdP/trusted test signing keys in an authorized isolated environment—never production private keys.
3. Test the real filter chain/JwtDecoder against wrong issuers, wrong audiences, expired tokens, and valid key-rotation semantics.
4. Verify the backend extracts tenant identity from verified claims, never user-controlled headers.
5. Reconcile in-scope runtime environment configs and check for bypass paths.
6. Store distinct tool/source/deployment evidence per claim; retest after fixing.

**Lesson:** Gray-box framework knowledge exposes a gap in **test coverage**; a passing mock-based test does not mean auth code is weak—rather, it represents an **evidence boundary** that must be handled honestly.

## 38. Case Study: Teacher Alters Grades via Batch Path

### Context

In School X, Teacher X may only update grades in Class A. Single-item `PATCH /grades/{gradeId}` enforced class ownership properly. However, a batch feature was recently added to import grades from a CSV sheet:

```text
POST /api/grades/batch-update
Body contains test-only grade IDs and proposed scores.
Caller: Teacher X from School X.
Fixture set:
  - Grade 1: Class A, assigned to Teacher X
  - Grade 2: Class B, not assigned to Teacher X
```

The tester knew the class ownership model and held **two synthetic grade records**. After one staging request per ROE, both grades changed in this **hypothetical scenario**, even though the operation on Grade 2 should have been denied.

### Why UI-Only Testing Is Insufficient

The UI may restrict Teacher X to selecting Class A. Yet the batch API might trust the client-supplied list of IDs and execute an update without checking per-record ownership. Similarly, audit logs and cache invalidations could fire in the wrong context.

### Results and Limitations

| Observation | Meaning |
|---|---|
| Single-item endpoint denied editing Grade 2. | Control exists on single-item path. |
| Batch endpoint updated Grade 2 using Teacher X's token. | Confirmed function/object authorization gap on batch path in fixture. |
| Pre/post DB snapshot on test records. | Proves unauthorized state change; evidence must scrub sensitive data. |
| Did not test all production teachers/tenants. | Broader scale remains unconfirmed. |

### Fix and Retest

Enforce **per-object authorization** at the service/data boundary rather than checking the Teacher role once upfront. For batch operations, define **transaction semantics**: all-or-nothing rollback if any item is unauthorized, or partial success per approved contract. Ensure audit/tenant scoping, idempotency, and no unauthorized writes. Retest allow paths, wrong-class, cross-tenant, and mixed batch fixtures—without altering real grades.

## 39. Assessing Coverage: What Did Testing Actually Cover?

A time-boxed engagement cannot test every input/actor/state. Maintain a **coverage ledger** and **uncertainty report**.

### Coverage Dimensions

| Dimension | Question | Measurement Basis |
|---|---|---|
| **Requirements** | How many GB-REQs have suitable tests/evidence? | Requirements-to-test mapping. |
| **Threat scenarios** | Were high-risk abuse cases tested? | Threat register / risk tier. |
| **Actors** | Student, Teacher, Admin, machine clients, unauthenticated? | Test personas and trust assumptions. |
| **Tenants** | Same-tenant wrong-owner and cross-tenant paths? | Synthetic tenant/object matrix. |
| **Endpoints/actions** | Read, write, batch, export, async, and internal routes? | API spec + authorized discovery. |
| **Business states** | Draft/submitted/graded/published/locked? | Workflow state coverage. |
| **Environments** | Staging, production evidence, DR? | Build/config equivalence and ROE. |
| **Security controls** | Authn, authz, audit, privacy, rate, storage? | Control matrix/tests. |
| **Evidence quality** | Complete observations, version/source, limitations? | Assessor review and reproducibility. |

### Avoid Illusory Coverage

"100% of endpoint URLs called" may omit **role, object, and state combinations**. "100% of security checks PASSED" may cover only **selected checks**, not all requirements. Coverage reports must state the **denominator**, test selection logic, and unexecuted high-risk paths.

### Risk-Based Sampling

When hundreds of endpoints exist, sample across groups sharing the **same security invariant** and validate distinct decision points (role, tenant, ownership, state). Never test one controller and assume all handlers/frameworks enforce identically.

## 40. Effectiveness Metrics and Continuous Gray-box Assurance

Project-based pentests occur at a point in time. To integrate them into continuous assurance, link findings/tests into **release, change, vulnerability remediation, and security verification workflows**.

| KPI / KRI | Meaning | Pitfall |
|---|---|---|
| **Critical threat coverage** | Share of high-value abuse scenarios with evidence. | Incomplete inventory/threat model shrinks denominator. |
| **Authorization matrix coverage** | Actor–resource–action/tenant conditions tested. | Counting endpoints instead of negative combinations. |
| **Confirmed high-risk findings** | Verified unresolved violations. | Higher findings from deeper testing does not mean posture degraded. |
| **Time to triage** | From observation to owner/risk decision. | Do not equate raw scanner alerts with confirmed issues. |
| **Time to verified remediation** | From finding to scoped deployment/retest. | Merging a PR is not a production fix. |
| **Reopened/regression rate** | Issues recurring after closure. | Lacking stable finding IDs skews numbers. |
| **Unverified critical controls** | Requirements lacking tests/evidence. | "Untested" does not become "bug-free." |
| **Exception age** | How long temporary accepted gaps stay open. | Accepted risk is not PASS. |
| **Test environment fidelity** | Staging/prod differences affecting claims. | Staging matches source yet differs in IAM/WAF/IdP. |
| **Test impact/safety incidents** | ROE breaches, cleanup gaps, unexpected state changes. | Never hide incidents to polish pentest KPIs. |
| **Repeatability** | Can an assessor reproduce scrubbed PoCs? | Reports missing fixtures/build IDs. |
| **Root-cause recurrence** | BOLA/BFLA/workflow flaws reappearing across services. | Fast ticket closure does not mean effective prevention. |

### Reassessment Triggers

- Adding roles/tenant models, class permissions, or new workflows.
- Changing OAuth/OIDC issuers, key rotation, or gateway/authorization policies.
- Adding batch/export APIs, GraphQL resolvers, or object-storage presigned URLs.
- Refactoring authz code or repository tenant filtering.
- Deploying service-to-service proxies, queue consumers, or new cloud IAM roles.
- Splitting monolith to microservices, altering network trust boundaries.
- Incidents involving suspected authz bypass, PII leakage, or compromised identity.
- High-risk finding remediation deployed, needing an independent retest.
- Major framework updates or changes in session/cookie/token semantics.
- Third-party provider config or contract changes shifting shared responsibility.

**Not every change demands an immediate full pentest**, yet all require impact assessment and targeted testing for affected threats/controls. Periodic pentests never replace patching, continuous scanning, and incident response.

## 41. Engagement Organization: Roles, Responsibilities, and RACI

| Role | Responsibility |
|---|---|
| **Engagement sponsor/business owner** | Objectives, business impact, scope, and commissioning approval. |
| **Asset/service owner** | Architecture, asset inventory, role model, test data/fixtures, safety constraints. |
| **Gray-box penetration tester** | Follows ROE, designs/executes tests, reports evidence and limitations. |
| **AppSec/security lead** | Threat modeling, validation, triage, and remediation guidance. |
| **Platform/SRE** | Staging environment, monitoring, test traffic budgets, rollback/on-call. |
| **Identity/IAM owner** | Test accounts, token scopes, MFA/revocation, trust boundaries. |
| **Data/privacy owner** | Synthetic data, data minimization, retention, incident handling. |
| **Developer** | Root-cause analysis, code/control fixes, unit/integration regression tests. |
| **Independent assessor** | Reviews findings/evidence, validates scope and retest decisions. |
| **Risk owner** | Risk acceptance, prioritization, and exception approvals within authority. |
| **Incident response** | Containment/escalation upon leaks, outages, or unauthorized side effects. |
| **Vendor owner** | Shared responsibility and third-party scope/authorization verification. |

### Sample RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed. Adapt this sample to actual authority holders.

| Activity | Sponsor/Owner | Tester | AppSec | Platform/Dev | Assessor | Risk Owner |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Define goals, ROE, and authorization | **A** | C | R | C | C | I |
| Supply knowledge pack/test fixtures | **A** | C | C | **R** | I | I |
| Create threat/risk test plan | C | **R** | **A** | C | C | I |
| Execute gray-box tests safely | I | **A/R** | C | C | I | I |
| Triage and severity/risk context | C | R | **A/R** | C | C | C |
| Code/config remediation | C | C | C | **A/R** | I | I |
| Independent retest/closure | C | R | C | C | **A** | I |
| Accepted risk/exception decision | C | C | C | C | C | **A/R** |
| Incident/escalation on test impact | **A** | R | R | R | C | C |
| Continuous assurance follow-up | C | C | **A** | R | R | I |

**Separation of duties:** the code author may run unit/security tests, yet **should not be the sole party verifying closure** of a critical finding they fixed. Independence must match risk/governance.

## 42. Anti-Patterns and Common Confusions

| Confusion | Why It Is Wrong | Resolution |
|---|---|---|
| "Gray box means just getting one user/password." | Both knowledge and privileges must be defined. | Test access matrix + knowledge pack/assumptions. |
| "We have architecture docs, so no discovery needed." | Diagrams/specs age and omit routes. | Reconcile in-scope runtime evidence. |
| "Authenticated scan = full gray-box pentest." | Automated scans miss BOLA/business logic. | Manual hypothesis-driven tests and threat coverage. |
| "Black-box is always more realistic than gray-box." | Attacker capabilities vary; black-box misses protected flows. | Select approach by objectives and ROE. |
| "Gray-box testers know secrets, so they can use them anywhere." | Knowledge ≠ authorization. | Secret minimization, separate credentials/scope. |
| "HTTP 200 proves BOLA." | Request may be valid or body holds an error. | Owner/role fixtures, expected policy, and data response. |
| "HTTP 403 proves object auth works." | May come from expired token or wrong route. | Positive controls and normalized auth context. |
| "Unpredictable UUIDs fix IDOR." | Object-level authorization is still absent. | Server-side per-resource/action checks. |
| "Frontend lacks an Admin button, so skip API testing." | UI is not server authorization. | Direct in-scope API negative tests. |
| "Green mock JWT tests mean verifier is safe." | Mocks bypass cryptographic verification paths. | Separate real verifier/test IdP validation. |
| "Code has @PreAuthorize, so all records are safe." | Function-level role ≠ object/tenant check. | Full call path + behavioral tests. |
| "Pentest found zero bugs, so system is bug-free." | Bounded by scope/time/coverage. | Conditional claims and NOT VERIFIED gaps. |
| "Real data makes a PoC more convincing." | Elevates privacy/legal/impact risk. | Synthetic fixtures and minimal evidence. |
| "If no data leak shows, keep probing until enough leaks." | Violates safety/ROE when over-probing. | Stop at sufficient proof, escalate. |
| "Fix merged means production finding closed." | Prod may still run stale artifact/config. | Deployed digest + targeted retest. |
| "Accepted risk equals PASS." | Technical gap persists; residual risk remains. | Separate exceptions and reassessment. |
| "A report full of screenshots is complete." | Lacks identity, expected result, data context. | Structured evidence with versions and traceability. |
| "Testing one tenant proves multi-tenant isolation." | Cross-tenant boundaries require a negative matrix. | Role×tenant×object×state sampling. |

## 43. Scenario Exercises with Guided Answers

### A. Tester Knows Admin Endpoint, Lacks Admin Account

**Question:** Should they try admin actions using guessed tokens?

**Guidance:** No. Check allowed personas in the ROE, use config/source evidence, or propose provisioning a synthetic scoped admin account after approval. Never escalate privileges or abuse unauthorized info.

### B. Student A Reads Grade B in Staging

**Question:** Can you write "any user can view everyone's grades in production"?

**Guidance:** Report only confirmed unauthorized read on the staging fixture/build and evaluate potential impact. Production equivalence, scope assessment, and further tests are needed before broader claims.

### C. Teacher Views Whole Class Because Logged In

**Question:** Does working authentication mean authorization passes?

**Guidance:** No. Verify class assignment, tenant, object ownership, and operations using positive/negative controls.

### D. A MockMvc Test with `jwt()` Passes

**Question:** What remains unproven?

**Guidance:** Real JWT signature/issuer/audience/key rotation and production filter configs, if the mock bypasses the verifier. Separate claims and test with a real IdP/verifier in a lab.

### E. API Returns 404 When Student A Requests B's Object

**Question:** Can all BOLA requirements be closed?

**Guidance:** One test case may PASS if A's token is valid and a positive control confirmed the route and fixture. List/export/batch/cache/async paths still need dedicated coverage.

### F. Staging Has a WAF, Production Does Not

**Question:** Is finding no injection in staging sufficient?

**Guidance:** Never auto-infer production PASS. Weigh WAF differences, code/DB controls, target build equivalence, and limited production evidence or mark NOT VERIFIED.

### G. Teacher Allowed to Edit Before Deadline, Yet Post-Deadline Test Allows

**Question:** Is this BFLA or a business workflow gap?

**Guidance:** It can be state-dependent authorization; confirm policy/exceptions and impact, documenting the exact violated invariant rather than debating taxonomy while neglecting root-cause remediation.

### H. Test API Inadvertently Returns Real Learner PII

**Question:** Should you keep querying other records to gauge scale?

**Guidance:** No. Halt collection, notify incident/owner, secure minimal evidence, and follow privacy/ROE rules. Use synthetic data for remaining tests.

### I. Scanner Reports "No Critical" Without Testing Teacher/Student Roles

**Question:** How to score assurance?

**Guidance:** Automated scanning has scoped value, yet role authorization remains unverified. Record a coverage gap/NOT VERIFIED and run targeted gray-box tests.

### J. Fix Merged, Production Not Yet Deployed

**Question:** Is reporting "remediated" accurate?

**Guidance:** Source fix may be confirmed; production risk is not closed without deployment/retest evidence on the affected artifact.

### K. Test Case Encounters an Out-of-Scope Internal API

**Question:** Should you proceed because a flaw might exist?

**Guidance:** Stop, verify scope with the engagement owner, and seek authorization via the proper change process if needed. Knowing an internal URL is never permission to call it.

### L. A Flaw Appears Only When Batch Update Contains Two Grade IDs

**Question:** Why did single-object tests miss it?

**Guidance:** Authorization may sit in the single-item handler while missing in the batch path; test mixed ownership, transaction semantics, and shared service boundaries.

### M. Student A's Test Identity Was Mistakenly Given Admin Rights

**Question:** Can the request result against Grade B still be used?

**Guidance:** Verify effective permissions, log the test setup error, and re-run with the proper identity. Never report BOLA when the test config granted the actor permission.

### N. Vendor IdP Is Outside the ROE

**Question:** Can the application's token validation still be assessed?

**Guidance:** Test integration and app-side verifiers using a test IdP/config evidence within owned assets; do not attack vendor endpoints. Out-of-scope provider controls need separate shared-responsibility evidence.

### O. A BOLA Flaw Is Temporarily Accepted by the Risk Owner

**Question:** Does the technical finding flip to PASS?

**Guidance:** No. Keep the confirmed weakness, risk treatment/compensating controls, expiry, owner, and monitoring/retesting active. Close only when resolved per requirements.

## 44. Checklist for Organizing and Reviewing a Gray-box Pentest

### Before Execution

1. **Purpose:** Security objectives, requirements, and risk decisions served by the engagement defined?
2. **Authorization:** ROE with owner, targets, permitted activities, schedule, limits, and stop conditions?
3. **Scope:** Services, environments, APIs, tenants, roles, data stores, and vendors specified?
4. **Knowledge pack:** Versions, sources, and reliability noted for diagrams, API specs, data models, selected code/config?
5. **Threat model:** Attacker assumptions, trust boundaries, impact, abuse scenarios, and priorities established?
6. **Access matrix:** Test accounts/roles/scopes/tenants accurate, with TTLs/MFA and revocation procedures?
7. **Fixtures:** Synthetic users, objects, tenant relationships, business states, and cleanup ready?
8. **Safety:** Non-destructive defaults, traffic limits, rollback, on-call, monitoring, and escalation set?
9. **Privacy:** Real PII/credentials avoided unless necessary; evidence retention/redaction defined?
10. **Coverage:** Expected test matrix for critical actors–objects–actions and integrations approved?

### During Execution

11. **Reconciling context:** APIs/specs/architecture reconciled with in-scope runtime behavior?
12. **Positive controls:** Legitimate permissions verified before interpreting negative tests?
13. **Authentication:** Missing, expired, wrong issuer/audience/scope, and disabled sessions checked at the right layer?
14. **Authorization:** Server-side BOLA/IDOR/BFLA tested by object, tenant, class ownership, and function?
15. **Business state:** Deadlines, publish/lock, overrides, batch, and event workflows tested?
16. **Backend flows:** Storage, queues, service-to-service identity, and caches reviewed within scope?
17. **Input handling:** Safe tests and code/config reviews tied to risk, without destructive proof?
18. **Observability:** Test identity, target revision, request context, and audit traces captured redacted?
19. **Data safety:** No extra real data pulled upon leaks; handled immediately via incident channel?
20. **Control result:** Expected/observed/limitations recorded for PASS, FAIL, and NOT VERIFIED alike?

### After Testing

21. **Findings:** Every confirmed issue states affected asset, preconditions, risk/impact, and minimal PoC?
22. **False positives:** Dispositions carry clear evidence, reviewer, and narrow scope—no global suppressions?
23. **Evidence package:** Complete ROE, accounts/fixtures, test IDs, builds, traces, timestamps, data protection?
24. **Reporting:** Executive risk summary and technical report distinguish observed facts from assumed impact?
25. **Remediation:** Owners/actions/due dates, root causes, and server-side controls proposed?
26. **Risk acceptance:** Compensating controls, approvals, expiries, and residual risks shown separately?
27. **Retest:** Fixes verified via positive + negative cases on the target revision/release?
28. **Production closure:** Deployed artifact/config and runtime scope reconciled before marking fixed?
29. **Cleanup:** Test identities/tokens/files/records cleaned up and evidence retained per policy?
30. **Continuous assurance:** Regression tests, threat model updates, lessons learned, and triggers handed to owners?

**In short:** A quality gray-box pentest is not measured by request volume or bug counts. It earns trust when it **explicitly states granted knowledge and privileges, validates the right trust boundaries using controlled actor/object states, limits conclusions to evidence, and feeds findings into remediation/retest/continuous assurance**.

## 45. References and Next Steps

The references below guide methodology; when applying them to live systems, check **current versions, standard scopes, assessment authority, and organizational requirements**:

- **NIST SP 800-115 – Technical Guide to Information Security Testing and Assessment:** planning, execution rules, result analysis, and reporting for authorized security testing.
- **OWASP Web Security Testing Guide (WSTG):** techniques for testing authentication, session management, authorization, input validation, and business logic, adapted to ROE.
- **OWASP Application Security Verification Standard (OWASP ASVS):** application verification requirements and levels; links claims–tests–evidence by applicable version.
- **OWASP API Security Top 10:** API risk categories such as **Broken Object Level Authorization** and **Broken Function Level Authorization**; not an exhaustive checklist for every app.
- **Penetration Testing Execution Standard (PTES):** structuring scope, intelligence gathering, threat modeling, analysis, validation, and reporting; align with organizational policy.
- **NIST SP 800-53 / SP 800-53A:** security controls and examine/interview/test assessment methods linking pentests to assurance claims.
- **NIST SP 800-218 (SSDF):** secure software development and vulnerability response, routing pentest findings into fixes and regression tests.
- **MITRE CWE:** weakness classification such as incorrect authorization, SQL injection, unsafe deserialization; not every finding has a CVE.
- **FIRST CVSS:** conditional severity scoring; combine with attacker preconditions, business impact, and context.
- **OAuth 2.0/OIDC and JWT specifications:** identity, token audience/issuer, delegation, and verifier principles; evaluate the exact profile/implementation.
- **Spring Security/Spring Boot and `spring-security-test` documentation:** authorization methods, filter chains, JwtDecoder, MockMvc, and test fixtures; note mock JWT vs. real cryptographic token verification.
- **Kubernetes/Cloud IAM/Storage provider security guides:** effective permissions, service identities, network policies, resource access, and shared responsibility per provider version.
- **OWASP SAMM:** organizing security assurance/verification as an iterative improvement program.

### Next Learning Steps

1. Use **threat modeling and DFDs** to pinpoint critical system trust boundaries.
2. Translate **ASVS/API security requirements** into role–object–action–state test cases.
3. Combine **SAST, DAST, SCA, code review, and gray-box pentesting** to cover each method's blind spots.
4. Establish a **finding lifecycle** from validated issue to code fix, deployment evidence, retest, and closure.
5. Track **control operating effectiveness** across releases and handle exceptions/minor incidents with evidence.

**Academic and safety note:** IDs, hosts, URLs, tokens, data fixtures, YAML/HTTP/Java snippets, findings, and case studies in this lesson are **educational samples**, not evidence from live environments. Only test **authorized assets under clear Rules of Engagement**, prepared test data, impact limits, and accountable owners. Whenever testing a component is unauthorized, record the limitation or **NOT VERIFIED**—never attempt unauthorized access.
