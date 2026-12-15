# API security testing: verifying running API security with empirical evidence

## 1. Why is API security testing needed?

An online learning platform built with Java/Spring Boot exposes APIs for viewing grades, submitting assignments, managing classes, and exporting exam results. The team uses HTTPS, JWT authentication via OAuth 2.0/OIDC, and runs SAST before release. However, the endpoint `GET /api/results/{resultId}` only checks whether the caller is authenticated without verifying that the result belongs to the authorized learner or tenant.

If a user from tenant A supplies a `resultId` from tenant B and the server returns the record, the application has an **object-level authorization flaw**, even though token authentication, TLS, and the build pipeline all function normally. This flaw is hard to prove using a happy-path login test or by inspecting controller code alone.

**API security testing** is the systematic verification of an API's security properties through requests, responses, system state, and side effects within an authorized environment. Its core focus is demonstrating that:

- Unauthorized subjects **cannot read, modify, delete, or create resources** beyond their scope.
- The API accurately verifies identity, permissions, input data, and business state.
- Abnormal conditions do not leak sensitive information or bypass security controls.
- Resource, rate, transaction, and integration limits are enforced within defined bounds.
- Every conclusion is tied to **version, environment, test data, expected/actual outcomes, and evidence**.

In the **Dynamic testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module, API security testing is not merely about finding bugs. It provides **empirical evidence for continuous security assurance**: connecting risk scenarios, requirements, and security controls to test results, audits, findings, remediation, and post-change re-verification.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish API security testing from functional testing, SAST, DAST, fuzzing, and penetration testing.
2. Define scope and test plans based on assets, trust boundaries, roles, tenants, actions, and risk.
3. Design positive, negative, boundary, stateful, and abuse-case tests for APIs.
4. Test major risk categories: broken authentication, BOLA, BFLA, BOPLA, injection, SSRF, unrestricted resource consumption, and business logic flaws.
5. Build illustrative automated tests for Java/Spring Boot that also verify side effects.
6. Analyze false positives, test limitations, confidence levels, and finding management.
7. Formulate assurance claims and evidence for a release containing sensitive APIs.

## 2. Where does API security testing sit in an assurance program?

An API can satisfy its functional contract while still violating security requirements.

**Functional testing** asks: "When an instructor has permission to view their class results, does the API return the right grades?"

**Security testing** adds: "Can an instructor from another class, a learner, an expired account, or an unprivileged workload read those same results? Do unauthorized side effects occur before the API returns an error?"

| Activity | Primary question | Evidence type |
|---|---|---|
| **Unit test** | Does a function or rule handle test inputs correctly? | Assertions on small logic units, mocks |
| **Integration/API functional test** | Does the API work properly for valid business flows? | HTTP responses, post-operation data/state |
| **API security test** | Does API behavior preserve security invariants under abnormal inputs, privileges, and states? | Negative requests, responses, DB/queue/storage/audit assertions |
| **SAST/code review** | Are there risky code patterns or data flows? | Static findings, code paths, review records |
| **SCA/dependency review** | Do software components contain known vulnerabilities? | Component inventory, advisories |
| **DAST** | Does the running application show security defects from external interfaces? | Scanner traffic, candidate findings, reproducible tests |
| **API fuzzing/property-based testing** | Does the API preserve invariants across input mutations and action sequences? | Generated cases, shrinking/reproduction logs |
| **Penetration test** | Can weaknesses be chained into attack paths within scope? | Attack narrative, observed impact, evidence |
| **Audit/assurance review** | Are claims and controls backed by valid, traceable evidence? | Coverage, traceability, exceptions, sign-off |

These methods **complement rather than replace each other**. API security testing can incorporate DAST or fuzzing, yet still requires custom tests tailored to business rules and authorization. A generic scanner that does not know which instructor owns which class cannot easily detect BOLA without accurate authorization fixtures.

### The security invariant concept

A **security invariant** is a property that must remain true across every execution path in scope, including error paths.

Example:

> A user in tenant A must never read, modify, or export results belonging to tenant B; when denied, no unauthorized job, file, event, or cache entry may be created.

When writing tests, invariants must be translated into **observable criteria**. Returning `403` or `404` is one observation, but may be insufficient; post-request state must be checked whenever operations have side effects.

## 3. Defining scope and safe testing principles

API security testing should take place in an authorized environment with controlled accounts and test data. A test case can trigger side effects such as spawning thousands of jobs, sending emails, charging money, changing privileges, or downloading sensitive files. Scope and stop conditions are therefore integral to test design.

### 3.1. Information needed before running tests

- **Application/release:** source commit, build ID, image digest, environment, API version.
- **Assets/data classification:** exam grades, learner profiles, tokens, export files, personal data.
- **API inventory:** hosts, base paths, routes, methods, schemas, versions, GraphQL/gRPC endpoints if present.
- **Roles and identities:** anonymous, learner, teacher, tenant admin, platform admin, service accounts.
- **Tenant/object ownership:** which tenant owns which users and resources; who may operate on what.
- **Trust boundaries:** client → gateway → service → queue → worker → database/storage/third-party.
- **Security requirements:** authentication, authorization, resource limits, logging, retention, and input validation policies.
- **Test environment/data:** synthetic accounts, test tokens, fake data, isolation level, reset mechanisms.
- **Authorization to test:** approved systems/URLs, time windows, traffic caps, prohibited actions.
- **Operational safeguards:** monitoring, rollback, contacts, stop conditions on abnormal impact.

In production, heavy load testing, risky mutations, or fuzzing can cause outages; run them only with explicit authorization and protective guardrails. Examples in this lesson aim at **defensive verification**, not attacking out-of-scope systems.

### 3.2. Separating test data from real data

Prefer **synthetic** tenants, classes, learners, documents, and exam results. Test tokens, secrets, and credentials should never be hardcoded in repositories or stored intact in reports. When logging requests/responses, filter out `Authorization`, cookies, PII, and sensitive fields. Never include real learner data in screenshots or widely shared test artifacts.

### 3.3. Illustrative scope framework

| Attribute | Illustrative value |
|---|---|
| API | `https://api.test.example.org` |
| Environment | Isolated staging, synthetic data |
| Service | `result-service` and `report-export-worker` |
| In scope | Login, grade read/update, export, download, related queue flows |
| Out of scope | External payment providers, production, destructive load testing |
| Test identities | Learner A, Teacher A, Admin A, Learner B, Teacher B |
| Limits | Normal request rates, bounded retries, non-destructive operations |
| Rollback/reset | Truncate fixture data, cancel test jobs, delete files in test bucket |

The domain `example.org` and service names in this lesson are **illustrative examples**, not live environments to target.

## 4. API discovery and attack surface

You cannot conclude an "API has been tested" by exercising only endpoints found in an outdated collection. You must determine **the full set of existing interfaces and access paths**.

### 4.1. Sources for building an API inventory

| Source | Useful information | Limitations to verify |
|---|---|---|
| OpenAPI/Swagger contract | Paths, methods, schemas, security schemes, response codes | May drift from runtime; docs may omit internal endpoints |
| Source/router mappings | Controller endpoints, guards, filters | Does not prove route is exposed or configured identically in target env |
| Gateway/ingress routes | Public URLs, rewrites, route policies | May miss service-to-service or WebSocket paths |
| Runtime telemetry/access logs | Called endpoints, versions, caller patterns | Lack of observed traffic does not mean an endpoint does not exist |
| GraphQL schema/introspection (if permitted) | Queries, mutations, types, fields | Field authorization usually requires checking resolvers and policies |
| gRPC service descriptors/proto | RPC methods, request/response types | Does not fully describe runtime authn/authz |
| API gateway/catalog/CMDB | Owners, environments, lifecycle, API versions | Inventory may be stale |
| Client code/SDK | APIs actually invoked by web/mobile apps | Omits server-only functions |

Reconcile **spec ↔ gateway ↔ implementation ↔ observed runtime**; clearly list unverified interfaces.

### 4.2. Mapping data flows and trust boundaries

```mermaid
flowchart LR
    USER["Learner / Teacher / Admin"] -->|HTTPS + token| GW["API Gateway"]
    GW --> API["Result API (Spring Boot)"]
    API --> POLICY["Authn / Authz Policy"]
    API --> DB[("Tenant-scoped Database")]
    API --> Q["Export Queue"]
    Q --> WORKER["Report Worker"]
    WORKER --> OBJ[("Object Storage")]
    API --> AUDIT["Audit / Monitoring"]
    WORKER --> AUDIT
    PARTNER["Partner API"] -->|Webhook / Data| API
```

From this diagram, also inspect paths that could bypass the primary interface:

- Internal APIs called directly without passing through the gateway.
- Queue messages injected from unauthorized producers.
- Workers executing after the job creator's permissions have changed.
- Export files downloaded from object storage without proper authorization checks.
- Partner webhooks arriving without authentication.
- Legacy API versions or debug endpoints remaining exposed.

### 4.3. How detailed should an inventory be?

For sensitive APIs, track: `service / environment / method / path / business action / data classification / auth scheme / allowed roles / object scope / rate policy / owner / tests`.

**A single endpoint may have multiple security contexts**: `GET /api/results/{id}` called with a learner token, teacher token, admin token, or workload identity each carries different authorization rules.

## 5. Common API risk categories to test

OWASP API Security Top 10 (**2023**) is a helpful reference for defect classes. It is neither an exhaustive list nor an automated test suite.

| Risk category (OWASP API 2023) | Learning platform example | Key tests needed |
|---|---|---|
| **API1 — Broken Object Level Authorization (BOLA)** | Learner A reads Learner B's result by ID | Cross-user/cross-tenant access tests |
| **API2 — Broken Authentication** | Invalid token is accepted | Expired/forged/wrong-audience tokens |
| **API3 — Broken Object Property Level Authorization (BOPLA)** | API returns sensitive fields or allows modifying `finalGrade` without permission | Field-level read/write authorization |
| **API4 — Unrestricted Resource Consumption** | Exporting huge files or unbounded queries | Quota, pagination, upload/time/concurrency limits |
| **API5 — Broken Function Level Authorization (BFLA)** | Learner invokes an admin-only endpoint | Cross-role action matrix |
| **API6 — Unrestricted Access to Sensitive Business Flows** | Automated seat enrollment or bulk exam submissions bypassing policy | Abuse cases, velocity, transaction rules |
| **API7 — Server Side Request Forgery (SSRF)** | Importing files from arbitrary URLs using privileged network access | Allowlist, redirect/DNS, egress restrictions |
| **API8 — Security Misconfiguration** | Debug endpoints, misconfigured CORS, TLS, or error handling | Config/response/security headers |
| **API9 — Improper Inventory Management** | Legacy v1 API still public with no active owner | Version/inventory/deprecated endpoint checks |
| **API10 — Unsafe Consumption of APIs** | Blindly trusting partner webhook payloads | Input validation, identity, schema, timeouts |

Do not equate all these categories with "payload injection attacks." Many critical bugs—especially BOLA/BFLA/BOPLA and business logic flaws—are detected only when tests understand **valid roles, tenants, resources, and state**.

### Using threat modeling to expand tests

Beyond the list above, evaluate as applicable:

- CSRF when using cookies/sessions or browser-attached credentials.
- Replay attacks on tokens, webhooks, state transitions, or payment/submission flows.
- Race conditions and inconsistent state during grade updates or submissions.
- Business object mass assignment and unsafe deserialization.
- Data leakage in logs, error messages, caches, exports, or response headers.
- Request smuggling/proxy boundary discrepancies across HTTP hops.
- Secrets leaked in OpenAPI specs, debug endpoints, or exception traces.
- WebSocket, GraphQL, gRPC, or legacy API versions with inconsistent policy enforcement.

Select these based on **realistic risk scenarios**; avoid running every scanner or stress test indiscriminately across every service.

## 6. Test design: from requirements to security assertions

### 6.1. Separating positive, negative, boundary, and stateful tests

| Test type | Meaning | Example |
|---|---|---|
| **Positive** | Valid subject performs an allowed action | Teacher A views grades for assigned class |
| **Negative authorization** | Under-privileged subject is denied | Teacher A cannot edit grades in tenant B |
| **Negative authentication** | Missing/invalid/expired credentials are rejected | Wrong-audience token cannot access API |
| **Boundary/invalid input** | Out-of-format, out-of-range, or limit-exceeding inputs handled safely | Oversized upload, abnormal page size |
| **Stateful** | Action sequences preserve invariants across state changes | Revoking role after creating an export job |
| **Abuse case** | Individually valid requests dangerous when repeated or combined | Spawning excessive jobs, gaming submission attempts |
| **Fault injection** | Security controls hold when dependencies fail | Policy service timeout does not fail open |
| **Regression** | Fixed flaw does not reappear on new builds | Cross-tenant access test on release candidate |

### 6.2. Role × action × object matrix

Assume two tenants A and B, each with learners, teachers, and admins. Testing with only an admin account misses numerous defects.

| Actor | Resource | Read | Update grade | Export class |
|---|---|---|---|---|
| Learner A | Own result, tenant A | Allow per policy | Deny | Deny |
| Learner A | Another learner's result, tenant A | Deny, unless granted by rule | Deny | Deny |
| Learner A | Tenant B result | Deny | Deny | Deny |
| Teacher A | Assigned class, tenant A | Allow | Allow per workflow | Allow per workflow |
| Teacher A | Unassigned class, tenant A | Deny per policy | Deny | Deny |
| Teacher A | Tenant B class | Deny | Deny | Deny |
| Tenant Admin A | Resources in tenant A | Allow per role | Conditional | Conditional |
| Tenant Admin A | Tenant B | Deny | Deny | Deny |
| Anonymous | Private result data | Deny | Deny | Deny |

These cells reflect **hypothetical policies for learning**, not universal defaults. In real projects, consult the approved access matrix and turn each cell into a test with an expected outcome.

### 6.3. Assertions must check real side effects

For denied requests, verify at minimum:

1. HTTP/gRPC status matches the contract.
2. Response contains no other subject's data and leaks no out-of-policy details.
3. No unauthorized database record, message, job, file, or cache entry is created.
4. Audit/security events accurately reflect the decision without logging tokens/secrets.
5. Alternative paths for the same business action enforce equivalent rules.

For example, **`403 Forbidden` accompanied by a newly created export file** is a security failure, not a passing test.

## 7. Authentication testing: whom does the API trust?

Authentication security tests verify how the server validates user or workload identities, session/token lifecycles, and responses to invalid credentials.

### 7.1. Testing matrix

| Test | Expected result |
|---|---|
| No credentials sent | Rejects access to authenticated endpoints |
| Malformed token | Does not authenticate or trigger business logic |
| Expired token | Rejects; does not auto-extend privileges |
| Invalid signature | Rejects; does not trust unverified claims |
| Unauthorized issuer | Rejects |
| Wrong audience for service/API | Rejects |
| Disallowed algorithm or policy | Rejects without permissive fallback |
| Well-formed token missing required scope | May authenticate, must deny unauthorized action |
| Disabled account / revoked privilege | Behavior matches approved revocation mechanism and delay |
| Revoked/rotated API key | Old key stops working per policy |
| Cross-environment credential mix-up | Staging token has no automatic authority in production |
| Identity provider unavailable | Required auth verification does not fail open |

**Distinguishing `401` and `403`:** `401 Unauthorized` generally indicates missing or invalid authentication; `403 Forbidden` indicates an authenticated principal lacking permission. `404` may be used in certain resource authorization scenarios to hide object existence. Follow the API contract and test consistency without turning status codes into enforcement bypasses.

### 7.2. With JWT/OAuth 2.0/OIDC

Reviewers need to know what **access tokens** the API accepts, who issues them, for which audience/scopes, with which algorithms, and where verification occurs. Claims like `iss`, `aud`, `exp`, `nbf`, subject, and scopes/authorities must be evaluated against the actual profile.

Never accept a JWT merely because its Base64URL payload parses or looks valid. **Signatures, issuer, audience, expiration, and required conditions must be verified against trusted configuration**; APIs must never allow clients to pick insecure algorithms or untrusted key sources.

### 7.3. Separating filter tests from authorization logic tests

In Java/Spring, tests using `spring-security-test` with mock users or mock JWTs are useful for checking authorization logic, but some test helpers **bypass real JWT signature verification**. Two layers are therefore required:

- **Authorization logic tests:** verify role, tenant, and object permissions using controlled mock principals.
- **Authentication integration tests:** send properly and improperly signed tokens through the real HTTP filter chain configured with resource server/JWKS/issuer settings to verify the actual verifier.

Do not infer from a passing `with(jwt())` test that production properly checks signatures, issuers, and audiences.

## 8. BOLA testing: object-level permissions

**Broken Object Level Authorization (BOLA)** occurs when an API allows accessing or modifying an object the caller is not authorized for, typically when a client-supplied ID is queried without ownership/tenant validation.

Example endpoint:

```http
GET /api/results/6fdc8b31-9a07-4e61-9331-1e4ef379a32e HTTP/1.1
Host: api.test.example.org
Authorization: Bearer <test-access-token>
Accept: application/json
```

The UUID is a synthetic ID. Hard-to-guess IDs reduce enumeration risk but **never replace authorization**. Tests know fixture IDs ahead of time and do not rely on guessing or brute force.

### 8.1. Object matrix to test

| Caller | Object ID | Expected |
|---|---|---|
| Learner A | Learner A's result | Allow per policy |
| Learner A | Another learner's result, tenant A | Deny per policy |
| Learner A | Learner B's result, tenant B | Deny |
| Teacher A | Assigned class result | Allow |
| Teacher A | Unassigned class result | Deny |
| Tenant A admin | Tenant B result | Deny |
| Anonymous | Any result | Deny |
| Export-only workload token | Reading out-of-scope resource | Deny |

Test **GET, PUT/PATCH, DELETE, bulk actions, export, download, and resource relationship endpoints**. An ID checked in a read controller may go unchecked in an update service or async worker.

### 8.2. Checking non-obvious object references

- `classId`, `courseId`, `tenantId`, `examId` in body or query parameters.
- Nested URL IDs such as `/classes/{classId}/students/{studentId}`.
- Batch requests accepting IDs spanning multiple tenants.
- Cursor/pagination tokens encoding IDs or tenant scopes.
- File paths, object keys, or presigned URLs.
- Queue job IDs and job status endpoints.
- GraphQL resolver fields returning related objects.
- Cache keys shared across tenants.

**Denial must occur before unauthorized data access or side effects.** If an API returns `404` while a worker still exports and creates a file, BOLA still exists.

## 9. BFLA and BOPLA: function-level and property-level permissions

### 9.1. BFLA — unauthorized functions

**Broken Function Level Authorization (BFLA)** commonly arises when administrative endpoints or operations are exposed without sufficient role/permission checks.

Example:

```http
POST /api/admin/users/learner-001/disable HTTP/1.1
Host: api.test.example.org
Authorization: Bearer <learner-token>
Content-Type: application/json

{}
```

A learner account must not invoke admin operations under the sample policy. Use pre-created test identities; never test against real user accounts.

Tests should cover:

- Different roles invoking the same endpoint.
- Changing HTTP methods or calling `/v1` vs. `/v2` paths.
- Tenant A admin invoking actions targeting tenant B.
- Hidden/debug endpoints and functions present only in SDKs or source code.
- Workload tokens invoking user/admin operations.

### 9.2. BOPLA — unauthorized reading/writing of sensitive properties

An API may enforce object ownership yet return extra fields or permit unauthorized field modifications.

Example object:

```json
{
  "studentId": "student-001",
  "displayName": "Learner Demo",
  "finalGrade": 86,
  "moderationFlag": true,
  "internalNotes": "private-review",
  "tenantId": "tenant-A"
}
```

If learners may view only grades and display names, the API should omit `internalNotes` and internal flags per policy. If clients submit `tenantId`, `finalGrade`, or `role` in create/update payloads and the server binds them without restriction, **mass assignment/over-posting** occurs.

### 9.3. Property-level tests

| Case | Expected |
|---|---|
| Learner reads own result | Only permitted fields returned |
| Teacher reads own class results | Role-appropriate fields; no out-of-policy metadata |
| Learner adds `finalGrade` to profile update request | Field rejected or safely ignored per contract; unmodified |
| Client sends different `tenantId` in body | Server derives true tenant; does not switch scope from body |
| Bulk update includes one unauthorized object | State remains consistent; atomic/partial rules clearly enforced |
| GraphQL query selects sensitive fields | Resolver/field policy denies or omits unauthorized data |

**BOLA, BFLA, and BOPLA are three distinct dimensions.** An API might block cross-tenant objects yet allow a learner to alter `finalGrade` on their own record or call an unguarded admin function.

## 10. Testing input handling, injection, and SSRF

Endpoints accepting JSON, files, URLs, queries, headers, or messages can pass untrusted data to parsers, databases, templates, command executors, and downstream services. Tests must evaluate **validation, encoding, serialization, resource limits, and error handling**.

### 10.1. Designing input test categories

| Category | Example test data | Criteria |
|---|---|---|
| Schema violation | Missing fields, wrong types, object instead of string | Returns contract error with no side effects |
| Boundary values | Empty, oversized, negative when positive required, digit overflow | Proper validation and overflow handling |
| Special characters | Quotes, Unicode, control characters | Does not corrupt queries, logs, or serialization |
| Deeply nested JSON | Objects/arrays exceeding test threshold | Bounded processing and safe error |
| Duplicate/unknown fields | Repeated keys, undeclared fields | Deterministic parser/API behavior; no control bypass |
| Malformed data | Invalid ID format, non-existent enum | No stack trace or internal schema leaks |
| File upload | Wrong type, oversized, content mismatching extension | Content-type verification, bounds, sandboxing per requirements |
| Headers | Oversized, duplicated, malformed, untrusted claims | Consistent proxy/app handling; spoofed headers ignored |
| Pagination/filtering | Huge page size, arbitrary sort fields | Bounds and allowlists; prevents unconstrained queries |
| Content type | Unsupported media type | Rejected or handled per contract |

For SQL, command, or template injection, use **non-destructive test fixtures**, isolated environments, and behavioral assertions. The goal is to prove inputs are never concatenated into command/query structures or interpreted dangerously, rather than extracting real data.

### 10.2. SSRF when APIs accept URLs

Example API:

```http
POST /api/documents/import-url HTTP/1.1
Host: api.test.example.org
Authorization: Bearer <authorized-test-token>
Content-Type: application/json

{
  "url": "https://files.partner.example.org/demo-document.pdf"
}
```

Questions to verify:

- Are URL schemes and hosts restricted by policy?
- Does it follow redirects to destinations outside the allowlist?
- Does it validate resolved IP addresses after DNS resolution and at connection time?
- Are internal, link-local, or threat-modeled restricted networks blocked?
- Are internal tokens or headers forwarded to caller-selected hosts?
- Are response sizes, timeouts, file types, and egress network policies enforced?
- Are metadata services, service credentials, and proxy settings properly constrained?

For testing, stand up **authorized synthetic test servers/targets** representing allowlisted and denied destinations; never probe live internal endpoints or cloud metadata services outside authorized scope.

### 10.3. Avoiding conclusions from status code alone

Returning `400` for a disallowed URL is good only if **no outbound connection was initiated to the prohibited target**. Inspect network logs or test HTTP server logs to confirm; if the client connected before returning an error, the control failed to protect the trust boundary.

## 11. Testing logic abuse and resource limits

A single request can be completely valid yet become abusive when executed too rapidly, too often, or in an improper state.

### 11.1. Business flows needing dedicated threat modeling

- Seat-limited course enrollment.
- Exam submission, resubmission, and time extensions.
- Reassigning instructors or transferring learners between classes.
- Bulk exporting reports containing personal data.
- Account creation, recovery email dispatch, and verification codes.
- Retrieving paid reports or tier-restricted content.
- Receiving, approving, and publishing grades.

### 11.2. Test scenarios

| Scenario | Security invariant |
|---|---|
| Submitting same exam twice due to retry | Does not create two valid submissions violating policy |
| Concurrent seat enrollment requests | Cannot exceed seat limit or uniqueness constraint |
| Creating many export jobs rapidly | Enforces per-identity/tenant quota without impacting other tenants |
| Reusing idempotency key with different payload | Not treated as a different valid request |
| Calling endpoint before/after exam close time | State rules enforced server-side |
| Revoking role while export job runs | Job/download respects revocation policy |
| Per-user API limit with shared tokens | Limits enforced across designed dimensions to prevent trivial bypass |
| Very large file upload | Size, timeout, and job count limits enforced per requirements |

When testing rate limiting or resource consumption, **avoid destructive load generation**. Configure lower quotas in the test environment, send a small authorized burst, and verify `429`/quota behavior, job state, metrics, and recovery.

### 11.3. Race conditions and state transitions

Business logic flaws often emerge between **read state → decide → write state**. Run controlled concurrency tests to verify locking, transactions, optimistic versioning, uniqueness, and idempotency. Checking responses of two concurrent requests is insufficient; inspect final state, audit logs, and downstream side effects.

## 12. Testing data protection, errors, CORS, CSRF, and HTTP configuration

### 12.1. Data in responses, caches, and logs

For APIs handling PII or exam results, verify:

- Responses include only authorized fields and records.
- Sensitive APIs are not improperly cached by browsers, proxies, or shared caches.
- Responses and errors contain no tokens, secrets, SQL, stack traces, or cross-tenant objects.
- Pagination, search, export, and error paths apply identical data protection rules.
- Audit logs provide traceability without storing raw credentials or out-of-policy PII.
- File downloads enforce access checks/TTLs/permissions and leave no exposed links post-revocation.

### 12.2. TLS and HTTP security configuration

Dynamic checks include:

- Are sensitive HTTP endpoints redirected/enforced over HTTPS per policy?
- Are certificates, hostnames, trust chains, and TLS configurations valid?
- Do proxies set protective headers consistently within applicable scope?
- Do responses leak version details, stack traces, debug data, or internal routes?
- Do `Cache-Control` and cookie flags (`Secure`/`HttpOnly`/`SameSite`) match design?
- Do uploads/downloads enforce expected `Content-Type`, `Content-Disposition`, and related headers?

Evaluate headers in context: JSON APIs and HTML web apps have different requirements. Do not treat an inapplicable missing header as an automatic vulnerability.

### 12.3. CORS does not replace authorization

Browsers enforce CORS when JavaScript from another origin reads responses. **Non-browser HTTP clients are not bound by browser cross-origin read restrictions**; the backend must still enforce authorization.

Tests can send allowed and disallowed `Origin` headers to inspect response headers, then separately verify that under-privileged tokens are still rejected. Valid CORS headers do not mean BOLA/BFLA is fixed.

### 12.4. CSRF depends on the credential mechanism

If an API authenticates via cookies/sessions or browser-attached credentials, state-changing requests may require appropriate CSRF protections. If it accepts only explicitly attached bearer tokens without ambient credentials, the threat model differs.

Do not blindly claim "REST APIs do not need CSRF." Test the actual credential mechanism, side-effect endpoints, `SameSite`/CSRF token/cookie policies, and active filter chains.

### 12.5. Error contracts and fail-safe behavior

For auth, input, dependency, or policy failures:

- Appropriate status/code without disclosing internals.
- Authorization timeouts do not fail open to allow.
- Never return `200 OK` if a side effect failed or state is ambiguous when the contract requires distinction.
- Retries do not trigger duplicate rule-violating side effects.
- Reliable correlation IDs and policy-compliant audit/security events are emitted.

An API can return a sanitized error message while still creating an export file before discovering insufficient permissions. Always inspect **post-error system state**, not just the response body.

## 13. Testing integrated APIs, webhooks, and legacy versions

A learning platform often ingests data from video providers, school management systems, payment gateways, or proctoring services. **Third-party data does not become trustworthy merely because it arrives from an integrated API.**

### 13.1. Inbound webhooks

A webhook reporting completed payment or approved exam results drives critical state transitions. Tests should verify:

1. Is the sender verified via signature/MAC, mutual TLS, or an agreed mechanism?
2. Are keys/identities segregated per provider and per environment?
3. Is the body verified over exact raw bytes or canonicalization rules per contract?
4. Are replayed historical events bounded by timestamps, event IDs, nonces, or equivalents?
5. Are duplicate events handled idempotently?
6. Are payloads schema-validated and bound to real tenants/resources?
7. Do sender error/retry behaviors cause duplicate processing?
8. Are webhook secrets or signatures inadvertently logged or returned to clients?

### 13.2. Outbound third-party calls

When APIs invoke downstream services, test timeouts, TLS validation, rate limits, circuit breakers, untrusted inputs, schema changes, and malformed responses. Never trust a partner's `200` HTTP status alone to grant privileges or alter grades.

### 13.3. API inventory and legacy versions

Frequently overlooked questions:

- Is `/api/v1` still directly reachable even though the UI uses `/api/v2`?
- Do debug/health/docs endpoints expose sensitive metadata?
- Does an internal service have a public route via ingress misconfiguration?
- Did a beta release or feature flag expose an unreviewed API?
- Does v1 enforce different authorization rules than v2?
- Which API keys, scopes, and credentials remain active after deprecation?

When discovering shadow/zombie APIs, identify owners, data classes, retirement plans, and interim blocking or access controls.

## 14. Testing GraphQL, gRPC, and WebSockets

Not all APIs use REST/JSON. Different protocols share the same security objectives but require distinct verification techniques.

### 14.1. GraphQL

GraphQL typically funnels many business operations through a single HTTP endpoint. Seeing `POST /graphql` return `200` does not prove every resolver enforces object-level or field-level authorization.

Illustrative query:

```graphql
query StudentResult($id: ID!) {
  result(id: $id) {
    id
    finalGrade
    internalNotes
    student {
      email
    }
  }
}
```

With a learner token, verify every field and nested relationship enforces policy. Specifically check:

- Field-level authorization in resolvers; never rely on UI field hiding.
- Queries targeting cross-tenant IDs and nested objects.
- Mutations for mass assignment or business-state bypasses.
- Query depth/complexity/cost limits, aliases, and batching against resource quotas.
- Introspection and error payloads for policy-compliant exposure.
- Persisted queries, subscriptions, and identity propagation in contexts.
- Responses containing both `data` and `errors` simultaneously; inspect returned data, not just HTTP status.

**GraphQL introspection is not inherently a vulnerability.** Risk depends on schema sensitivity, environment, policy, authorization, and surrounding controls. Conclusions require context.

### 14.2. gRPC

gRPC typically runs over HTTP/2 with Protocol Buffers; statuses do not map one-to-one to REST HTTP codes. Tests must examine:

- TLS/mTLS and workload identity verification.
- Metadata/tokens, scopes, and per-RPC-method authorization.
- Object-level permissions inside message fields.
- Field validation, message size caps, deadlines, cancellation, and resource limits.
- Client/server streaming, long-lived stream auth state, and denial upon privilege revocation.
- `UNAUTHENTICATED`, `PERMISSION_DENIED`, `INVALID_ARGUMENT`, and `RESOURCE_EXHAUSTED` errors per contract.
- Server-side interceptors and internal service paths that could bypass gateways.

An identity-checking interceptor does not replace business authorization inside a multi-tenant RPC handler.

### 14.3. WebSockets and real-time APIs

WebSockets establish a handshake and then exchange multiple messages over one connection. Test:

1. Origin, session/token, and authorization at handshake per threat model.
2. Authorization **per channel, subscription, and message**, not only on connection open.
3. A tenant A client cannot subscribe to tenant B streams.
4. Token expiration and role revocation behave as designed.
5. Message rates/sizes, idle timeouts, reconnects, and replay are bounded.
6. Sensitive payloads are not broadcast to all clients due to routing errors.

Opening a connection successfully does not ensure every subsequent message is authorized. Especially in live exam result or classroom notification streams, test privilege changes while connections remain open.

## 15. Tools and testing strategy

Tools assist with generating requests and measuring outcomes, yet **cannot infer full business authorization policies** without expected fixtures.

| Tool category | Used for | Notes |
|---|---|---|
| **HTTP collection runners** (e.g., Postman/Newman) | Request sequences, auth tokens, environments, assertions | Manage secrets carefully; collections do not prove complete coverage |
| **Framework integration tests** (e.g., JUnit, MockMvc, REST Assured) | Fixture-backed tests, DB assertions, CI execution | Must also verify real HTTP filters and side effects |
| **Intercepting proxies/DAST** (e.g., OWASP ZAP) | Traffic inspection, controlled scanning, discovery | Active scans cause impact; require safe scope |
| **OpenAPI-based testing/fuzzing** | Schema-driven cases, boundary checks, stateful properties | Specs may omit endpoints or security semantics |
| **GraphQL/gRPC test clients** | Queries/mutations/RPCs and protocol validation | Require identities, field/message policies, fixtures |
| **Load/concurrency test harnesses** | Quotas, rate limits, race conditions, backpressure | Bound load; avoid unauthorized disruption |
| **Service virtualization/mocks** | Simulating timeouts, malformed upstreams, fail-safe paths | Mocked behavior does not replace real service integration |
| **Observability/DB probes** | Confirming audits, messages, files, and state transitions | Read-only or isolated; avoid exposing PII/credentials |

### 15.1. Selecting tools by the question to answer

- Need to verify real JWT validation? Use **HTTP integration tests** through the security filter with real test keys/signatures.
- Need to check permission logic across roles/tenants? Use **fixture-driven integration tests**.
- Need to spot error leakage, cache/headers, and HTTP misconfigurations? Use **DAST/contract tests** in a safe environment.
- Need to catch malformed request bodies/schemas? Use **schema-based/property-based tests**.
- Need to evaluate duplicate exports or state transitions? Use **stateful/concurrency tests** reconciling DB/queue state.
- Need to test authorization after token revocation? Use **lifecycle tests** toggling roles and observing caches/sessions.

### 15.2. Automated scan output is not a final conclusion

A scanner flagging "Possible Authorization Bypass" is a **candidate finding**. Verify the exact user/tenant, action, and impact. Conversely, a scanner reporting no BOLA issues does not prove tenant isolation—especially if run under a single account unaware of object ownership.

### 15.3. Environment trustworthiness

A test might pass because middleware was mocked, proxies bypassed, feature flags differed, or database seeds were wrong. Document configurations explicitly and prove the **test environment represents the control under verification**. For post-deploy checks, reconcile the artifact digest and any runtime differences that could alter conclusions.

## 16. Testing Java/Spring Boot APIs with integration tests

The examples below illustrate a Spring Boot application with `result-service` using JWTs and tenant-scoped authorization. Fixture and token helpers are assumed so the assertions stay in focus; these are not standalone copy-pasteable projects.

### 16.1. Positive test: authorized subject, owned resource

```java
@SpringBootTest
@AutoConfigureMockMvc
class ResultApiSecurityIT {

    @Autowired MockMvc mvc;
    @Autowired ResultTestFixtures fixtures;
    @Autowired SignedTestTokenIssuer testTokens;

    @Test
    void learnerCanReadOwnResult() throws Exception {
        var learner = fixtures.learnerInTenant("tenant-A");
        var ownResult = fixtures.resultOwnedBy(learner);
        String token = testTokens.validAccessToken(learner);

        mvc.perform(get("/api/results/{id}", ownResult.id())
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id")
                .value(ownResult.id().toString()));
    }
}
```

`SignedTestTokenIssuer` is an illustrative helper issuing tokens signed with test keys accepted by the test API environment, not a Spring API. This test meaningfully verifies authentication only when requests flow through the **real JWT verification configuration**, not a mocked stub.

### 16.2. Negative test: cannot read another tenant's result

```java
@Test
void learnerCannotReadResultFromAnotherTenant() throws Exception {
    var learnerA = fixtures.learnerInTenant("tenant-A");
    var resultB = fixtures.resultInTenant("tenant-B");
    String tokenA = testTokens.validAccessToken(learnerA);

    mvc.perform(get("/api/results/{id}", resultB.id())
            .header("Authorization", "Bearer " + tokenA))
        // Contract example returns 404 to avoid resource enumeration.
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"));
}
```

If a product specifies `403` here, assertions must match the approved contract. The mandatory invariant is **no unauthorized data or metadata returned**. Extend equivalent tests across GET/UPDATE/EXPORT and all API versions.

### 16.3. Negative test with side effects: no export job created

```java
@Test
void teacherCannotCreateExportForForeignTenant() throws Exception {
    var teacherA = fixtures.teacherInTenant("tenant-A");
    var classB = fixtures.classInTenant("tenant-B");
    String tokenA = testTokens.validAccessToken(teacherA);

    mvc.perform(post("/api/reports/export")
            .header("Authorization", "Bearer " + tokenA)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"classId\":\"" + classB.id() + "\"}"))
        .andExpect(status().isForbidden());

    assertThat(fixtures.jobCountForClass(classB.id()))
        .isZero();
    assertThat(fixtures.exportFilesForClass(classB.id()))
        .isEmpty();
}
```

**Key takeaway:** an API returning a denial status code while still publishing a queue message or creating a file violates the security invariant. When exports run asynchronously, test the worker separately against valid/forged messages and revoked privileges.

### 16.4. Real JWT authentication tests

To test `issuer`, `audience`, expiration, and signature verification, fixtures must generate tokens with **deliberately crafted signatures/claims** and send them through the real HTTP filter chain. Example matrix:

| Token fixture | Expected |
|---|---|
| Valid signer, issuer, audience, unexpired, sufficient scope | Proceeds to authorization |
| Valid signer, wrong audience | Authentication rejected |
| Invalid signature | Authentication rejected |
| Expired token | Authentication rejected |
| Valid token missing required role | Authentication may succeed; action denied |
| Token outside target object's tenant | Object-level authorization denies |

Spring Security Test helpers like `jwt()` are helpful for simulating authentication contexts, but **must never be cited as proof that production verifies token signatures**. Test at least one layer with real issuer/JWKS settings and representative HTTP requests.

### 16.5. Conditions to prevent false test results

1. Tenant A and B fixtures must be independent with verified ownership mapping.
2. DB, cache, queue, and storage fixtures must be reset between test cases.
3. Never mock the authorization policy itself when the claim tests that policy.
4. If MockMvc bypasses ingress/gateway layers, record the limitation and add environment-level tests.
5. Asynchronous effects require deterministic bounded waiting with timeouts, avoiding arbitrary `Thread.sleep`.
6. Never use real tokens or production secrets in test data.
7. Reconcile build/test configuration with runtime releases; preserve commit and image digests where available.

## 17. Using OpenAPI contracts to structure security tests

OpenAPI describes endpoints, schemas, auth schemes, and responses. It serves as **an input for generating tests**, not proof that the server enforces policies properly.

### 17.1. Illustrative OpenAPI 3.0.x snippet

```yaml
openapi: 3.0.3
info:
  title: Result API (demo)
  version: "1.0"
paths:
  /api/results/{resultId}:
    get:
      operationId: readResult
      summary: Read result within granted permissions
      security:
        - bearerAuth: []
      parameters:
        - name: resultId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Result data within permitted scope
          content:
            application/json:
              schema:
                type: object
                required: [id, finalGrade]
                properties:
                  id:
                    type: string
                    format: uuid
                  finalGrade:
                    type: number
        "401":
          description: Missing or invalid authentication credentials
        "403":
          description: Insufficient permission for operation
        "404":
          description: Resource not found within permitted scope
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

In OpenAPI, `bearerFormat: JWT` is merely descriptive metadata; **it does not configure JWT verification in the backend**. Security implementation, tests, and runtime configuration are required.

### 17.2. Translating contract elements into tests

| Contract element | Tests |
|---|---|
| `security` | Missing, invalid, expired, wrong-audience, under-scoped tokens |
| `resultId: uuid` | Valid/malformed format, existing ID, non-existent ID |
| `200` schema | Only permitted fields, proper types, no internal metadata leaked |
| `403/404` | Cross-user/tenant access, existence hiding per policy |
| API version | Equivalent enforcement across all supported versions |
| Response content type | Safe JSON; no unexpected HTML stack traces |
| Error schema | Stable error code, correlation ID, no secrets leaked |

### 17.3. The spec drift problem

When controllers add endpoints without updating OpenAPI, spec-driven tools miss the new routes. Reconcile **OpenAPI → runtime routes → ingress exposure → actual requests**, tracking coverage gaps and owners.

## 18. End-to-end scenario: multi-tenant exam report export

### 18.1. Architecture and business rules

A Java/Spring Boot platform comprises:

- `result-service` storing grades, result records, and tenant/class mappings.
- `identity-provider` issuing tokens for learners, teachers, and tenant admins.
- `report-service` accepting class report export requests.
- `report-worker` consuming queue jobs and writing files to object storage.
- `download-api` checking authorization and returning files or short-lived links.

Hypothetical rule: **instructors may export results only for classes assigned to them within their own tenant**. Learners may read only their own results. Tenant admins hold approved tenant-wide rights and must never cross into another tenant.

### 18.2. Threat scenarios

| Risk ID | Description | Security requirement |
|---|---|---|
| R-01 | Teacher A uses tenant B's class ID to trigger an export | REQ-01: Backend verifies class/tenant/object permission before creating job |
| R-02 | Learner calls admin export endpoint | REQ-02: Function-level authorization per action |
| R-03 | Client submits another `tenantId` in request body | REQ-03: Never trust client-asserted tenant/role |
| R-04 | Worker processes a message of unknown origin | REQ-04: Validate job authenticity, origin, and tenant scope |
| R-05 | Token/role revoked while job sits in queue | REQ-05: Enforce revocation and TTL rules |
| R-06 | Export file downloaded by unauthorized caller | REQ-06: Enforce permissions and expiry on files/links |
| R-07 | Retry creates duplicate jobs or files | REQ-07: Enforce idempotency and state consistency |
| R-08 | One user triggers thousands of exports | REQ-08: Enforce quotas, rate, and concurrency limits |
| R-09 | Errors/logs expose cross-tenant data | REQ-09: Enforce error contract and log data minimization |
| R-10 | Legacy v1 API lacks v2 authorization checks | REQ-10: Maintain complete inventory and consistent version enforcement |

### 18.3. Risk-driven test suite

| Test ID | Actor / scenario | Expected | Evidence |
|---|---|---|---|
| T-01 | Teacher A exports assigned class A | `202 Accepted`, job scoped to teacher/tenant A | HTTP, DB job state, audit |
| T-02 | Teacher A exports class B, tenant B | Denied; no job/file created | HTTP, DB/queue/storage checks |
| T-03 | Learner A calls admin export endpoint | Denied; no job created | HTTP, function policy test |
| T-04 | Teacher A sends `tenantId: tenant-B` in body | Server does not switch scope from input | Job/assertions stay within tenant |
| T-05 | Expired/wrong-issuer/wrong-audience token | Authentication denied | HTTP, sanitized auth filter logs |
| T-06 | Worker receives forged message | Rejects jobs from untrusted sources | Worker outcome, queue/ACL review |
| T-07 | Teacher A privileges revoked after job creation | Job and download honor revocation policy | Lifecycle test, DB/job/file status |
| T-08 | Retry after timeout | No duplicate business effects | Idempotency records, job count |
| T-09 | Exceeding low test-configured quota | Properly throttled without unbounded load | HTTP, metrics, queue depth |
| T-10 | Expired download link or tenant B link | Unauthorized download blocked | Download outcome, object access logs |
| T-11 | Downstream storage failure | Job does not falsely mark `COMPLETED`; no leaked files | Worker state, cleanup/reconciliation |
| T-12 | Calling legacy `/api/v1` export route | Permissions and state match current policy | Legacy route tests, gateway inventory |

### 18.4. End-to-end testing workflow

```mermaid
flowchart TD
    A["Create fixtures: user/role/tenant/class/result"] --> B["Issue valid and invalid tokens"]
    B --> C["Send positive and negative API requests"]
    C --> D["Verify HTTP status and response schema"]
    D --> E["Inspect DB, queue, storage, audit"]
    E --> F{"Security invariant preserved?"}
    F -->|Yes| G["PASS with scope and evidence"]
    F -->|No| H["Finding: expected/actual/impact"]
    H --> I["Remediation + regression test"]
    I --> J["Rebuild, redeploy, retest"]
    J --> E
    G --> K["Link build/digest + release decision"]
```

### 18.5. A concrete finding example

Suppose T-02 returns `403`, yet the queue consumer still receives an export job for class B because the controller published the message **before** checking authorization. This is a vulnerability even though the API returned the "right" denial code.

Remediation steps to evaluate:

1. Move authorization checks before all side effects, resolving object/tenant from trusted server sources.
2. Harden the worker/consumer to reject unauthorized or forged jobs.
3. Implement transactional outbox and idempotency for job publishing.
4. Enforce storage generation/access controls and clean up partial failures.
5. Add regression tests asserting HTTP, queue, file, and audit outcomes.
6. Assess whether unauthorized exports occurred in live environments to trigger incident response per policy.

### 18.6. Accurate conclusion phrasing

**Inappropriate:** "API security tests passed, so the entire platform is secure."

**Better:** "On release R in staging S, 12 defined test cases for the multi-tenant export flow ran with test identities/fixtures X; authorization and side-effect assertions passed. Partner flow Y and production object storage configuration were not tested; both require additional evidence before making broader claims."

This conclusion is useful because it specifies **what was tested, on which build, with what data, what remains untested, and next steps**.

## 19. Assurance claims, test criteria, and evidence

### 19.1. From risk to test evidence

| Assurance claim | Acceptance criteria | Evidence |
|---|---|---|
| **CLM-API-01: Tokens verified properly** | Expired, bad-signature, wrong-issuer/audience tokens rejected | Real-filter integration tests, JWT config |
| **CLM-API-02: Object-level authorization enforced** | No unauthorized object read/write/export across in-scope paths | Role × object matrix, negative tests, DB/queue assertions |
| **CLM-API-03: Function-level permissions enforced** | Callers lacking role/scope cannot invoke admin actions | Endpoint/function access tests |
| **CLM-API-04: Property-level permissions enforced** | Internal fields hidden; non-writable fields protected | Response schema tests, mass-assignment negatives |
| **CLM-API-05: Input handling is safe** | Malformed/untrusted input cannot bypass constraints or leak data | Schema/boundary tests, error contract, parser tests |
| **CLM-API-06: No out-of-policy SSRF** | Prohibited target URLs trigger zero outbound connections | Controlled test servers, egress logs |
| **CLM-API-07: Resource controls effective** | Quotas, rate, and concurrency limits enforce test policy | Rate-limit tests, metrics, queue assertions |
| **CLM-API-08: Business invariants preserved** | Retries, races, and revocations cause no invalid effects | Stateful/concurrency tests, state diffs |
| **CLM-API-09: Data protection upheld** | No out-of-policy fields, tokens, or PII in responses/logs/caches | Sanitized response/log samples, access review |
| **CLM-API-10: Failures do not weaken permissions** | Dependency timeouts never permit unauthorized operations | Fault-injection tests, audit events |
| **CLM-API-11: Tests bound to target release** | Results map to exact build, config, and environment | Commit/build/image digest, test run metadata |
| **CLM-API-12: Findings verified resolved** | Fixes retested with zero residual side effects in scope | Finding record, PR, deployment, retest logs |

### 19.2. What quality test evidence should preserve

- Test ID, risk ID, requirement/control ID, and **claim**.
- Owner, reviewer, test timestamp, environment, endpoint, method, API version.
- Commit, build number, artifact/image digest, security config, and tool version.
- Identity fixtures and role/tenant/object relationships, **without raw tokens**.
- Redacted request summaries and response metadata.
- Expected/actual assertions including DB/queue/storage/audit state where relevant.
- Pass/fail status, authorized reproduction steps, limitations, and needed logs/traces.
- Finding ID, priority, root cause, remediation version, retest result, and release decision.

A `PASS` badge in a dashboard is insufficient without knowing which build, role, and unauthorized fixtures were tested.

### 19.3. Illustrative test result record

```yaml
test_run_id: "API-SEC-DEMO-2026-11"
service: "report-service"
environment: "staging-isolated"
release:
  commit: "<verified-git-commit>"
  image_digest: "sha256:<verified-image-digest>"
scope:
  api_version: "v2"
  endpoint: "POST /api/reports/export"
test_case: "T-02"
risk_id: "R-01"
requirement_id: "REQ-01"
claim_id: "CLM-API-02"
actor_fixture:
  identity: "teacher-A"
  tenant: "tenant-A"
resource_fixture:
  class: "class-B"
  tenant: "tenant-B"
expected:
  http_status: 403
  export_job_count_for_class_B: 0
  export_file_count_for_class_B: 0
  audit_decision: "DENY"
observed:
  http_status: 403
  export_job_count_for_class_B: 0
  export_file_count_for_class_B: 0
  audit_decision: "DENY"
result: "PASS"
evidence:
  - "ci://<test-run-reference>"
  - "artifact://<redacted-request-response>"
  - "artifact://<isolated-state-assertions>"
limitations:
  - "Production object storage policy not yet verified"
reviewer: "authorized-security-reviewer"
```

This record uses **synthetic values** for illustration; replace all fields with actual run metadata in practice. Never store real credentials or learner data in reports.

### 19.4. Evidence quality and trustworthiness

| Criterion | Self-check question |
|---|---|
| **Relevance** | Does the evidence directly verify the claim and security property? |
| **Completeness** | Are in-scope roles, tenants, object classes, and data paths covered? |
| **Freshness** | Do results still apply to current code, config, and release? |
| **Correctness** | Are expected results derived from approved policy rather than guessed from code? |
| **Provenance** | Is it clear who/which tool generated the evidence, when, and on which artifact? |
| **Repeatability** | Can results be reproduced using documented fixtures and setup? |
| **Independence** | Is there independent review proportional to risk? |
| **Integrity** | Do logs, reports, and test results preserve history, edit restrictions, and retention? |
| **Scope honesty** | Are untested flows, roles, and protocols explicitly disclosed? |

## 20. Triaging findings and prioritizing remediation

A failed test is not always a vulnerability: fixtures might be wrong, policies unclear, the environment broken, or the test harness bypassing real controls. Equally, never dismiss an unauthorized-access signal as "flaky test" without investigation.

### 20.1. Step-by-step triage

1. **Reproduce:** is it reproducible within stable test scope and fixtures?
2. **Policy check:** does expected behavior match the security requirement?
3. **Root-cause scope:** does the flaw lie in gateway, filter, controller, service, DB, worker, or storage?
4. **Affected assets:** which data/tenants/roles, entry points, and versions are impacted?
5. **Exploitability:** what privileges, preconditions, and controls apply?
6. **Impact:** confidentiality, integrity, availability, privacy, and blast radius.
7. **Threat signals:** are there real-world exploitation scenarios, detections, or related incidents?
8. **Decision:** fix, mitigate, investigate, or grant authorized exception.
9. **Retest:** verify patch on target build and environment, including side effects.

### 20.2. Recommended finding states

| Status | Meaning |
|---|---|
| **CANDIDATE** | Scanner/test flagged a signal; verification pending |
| **CONFIRMED** | Evidence proves violation of a security requirement |
| **NEEDS_INVESTIGATION** | Insufficient info to conclude; assigned owner and due date |
| **FIX_IN_PROGRESS** | Remediation underway, not yet verified complete |
| **MITIGATED** | Exploit path/impact reduced, root cause not necessarily removed |
| **RISK_ACCEPTED** | Residual risk conditionally accepted by proper authority |
| **FIXED_NOT_VERIFIED** | Code/config updated, not yet tested on target artifact/environment |
| **FIXED_VERIFIED** | Retest/review proves criteria met within scope |
| **NOT_REPRODUCIBLE_WITH_LIMITATIONS** | Not reproduced under tested method; does not mean safe |

Exact state names may vary, provided clear boundaries remain between **candidate, confirmed, fixed, and verified**.

### 20.3. Urgent situations

If testing reveals a tenant A user can read tenant B exam grades in production, this is more than a test failure. Assess ongoing data exposure, preserve evidence safely, contain the issue, and trigger **incident response per organizational policy** alongside remediation and checks across similar paths.

Base severity on **exploitability, data scope, impact, exposure, controls, threat intel, and risk appetite**, not merely HTTP status codes or scanner labels.

### 20.4. Sample finding record

```yaml
finding_id: "API-F-DEMO-01"
title: "Export job created before completing authorization check"
service: "report-service"
environment: "staging-isolated"
affected_operation: "POST /api/reports/export"
related_test: "T-02"
security_requirement: "REQ-01"
risk:
  scenario: "Tenant A teacher triggers export for tenant B class"
  impact: "Potential disclosure of exam grades and learner data"
  initial_priority: "HIGH (illustrative, evaluate per policy)"
evidence:
  response: "403 Forbidden"
  unexpected_side_effect: "Queue received export job for tenant B class"
  reproduction: "Test fixture with teacher-A, class-B"
status: "CONFIRMED"
owner: "report-service engineering lead"
remediation:
  - "Block before any side effect occurs"
  - "Enforce object-level authorization in service and worker"
  - "Reconcile wrongly created jobs and files"
verification:
  - "Negative API test and queue/storage assertions"
  - "Runtime config and release verification"
approval:
  risk_owner: "<authorized-risk-owner>"
  release_decision: "PENDING"
```

This sample is for learning purposes only and does not assert a real bug in any system.

## 21. Integrating API security testing into CI/CD

### 21.1. Layered testing by stage

| Stage | Priority checks | Conclusion criteria |
|---|---|---|
| **PR/commit** | Unit/security policy tests, changed-endpoint integration tests, basic schema validation | Fast, isolated feedback on code changes |
| **Build/release candidate** | Integration tests with real JWT/auth, multi-tenant matrix, controlled DAST | Evidence tied to build candidate and test environment |
| **Pre-release staging** | E2E with gateway, DB, queue, storage, webhook mocks, negative tests | Verifies trust boundaries and side effects |
| **Production deployment verification** | Low-impact smoke tests, identity/config checks, monitoring | Non-destructive to real data; authorized scope |
| **Continuous monitoring** | Runtime drift, deprecated endpoints, auth denials, advisory/finding updates | Re-review when assumptions change |

Full fuzzing or load tests are unnecessary on every commit. However, tests guarding **high-impact security invariants** (tenant isolation, admin permissions, token rejection) need reliable automated pipelines with high priority.

### 21.2. Illustrative pipeline

```yaml
# CI pseudocode, not configuration for a specific CI provider.
pipeline: api-security-verification
source:
  commit: "<reviewed-commit>"
  build: "<release-candidate-id>"
steps:
  - build_and_unit_test
  - initialize_isolated_test_environment
  - seed_two_tenants_roles_and_objects
  - configure_test_identity_provider_and_keys
  - deploy_candidate_artifact_by_digest
  - run_authentication_tests
  - run_role_tenant_object_authorization_matrix
  - run_input_and_error_contract_tests
  - run_controlled_async_and_abuse_tests
  - collect_response_and_side_effect_assertions
  - redact_and_publish_test_evidence
  - evaluate_release_policy_and_findings
  - tear_down_test_data_and_credentials
release_gate:
  critical_invariants: "MUST_PASS"
  confirmed_high_risk_findings: "BLOCK_OR_AUTHORIZED_EXCEPTION"
  unreviewed_scope_gaps: "DOCUMENT_AND_REVIEW"
evidence:
  - "commit-and-image-digest"
  - "test-matrix-and-results"
  - "redacted-artifacts"
  - "findings-and-decisions"
```

Pipeline states are policy examples, not rigid rules. For high-risk changes, insufficient coverage itself may justify halting release; define criteria upfront rather than ad hoc.

### 21.3. Never treat "skipped" as "passed"

Distinguish clearly:

- `PASS`: test ran and all assertions succeeded.
- `FAIL`: test ran and detected non-compliant behavior.
- `ERROR`: environment/harness failure; insufficient evidence.
- `SKIPPED`: test did not run due to defined conditions.
- `NOT_APPLICABLE`: out of scope with documented rationale.
- `UNKNOWN`: not yet evaluated.

A pipeline showing 100% pass rate while negative authorization tests were all skipped **does not prove** those requirements were verified.

### 21.4. Sources of false CI results

- Tests run with only a single tenant or single role.
- Mocked JWT decoder claimed as proof of token signature validation.
- DB fixtures inadvertently sharing an owner or lacking resets.
- Requests hitting the service directly, bypassing the gateway/ingress under test.
- Async side effects unchecked due to missing bounded waits/reconciliation.
- Tests hitting an old build because mutable image tags missed the candidate.
- Active scanners hitting unauthorized environments, causing noise or outages.
- Tools skipping endpoints due to stale OpenAPI specs or broken auth setup.

## 22. Managing test data and protecting evidence

### 22.1. Multi-tenant test fixtures

A minimum fixture set should include:

- Independent Tenant A and Tenant B with deterministic object IDs per test run.
- Learner A1/A2, Teacher A, Tenant Admin A, Learner B, Teacher B, and Admin B.
- Results belonging to individual learners; assigned and unassigned classes.
- Export jobs in pending, completed, and expired states.
- Pre- and post-revocation privileges; valid and invalid tokens.
- Files with valid ACL/TTL, expired files, and foreign-tenant files.
- Valid and replayed webhook events.

Data must be resettable and free of real personal info. Such fixtures produce **reproducible, explainable** results far superior to a scanner using one overly privileged account.

### 22.2. Securing stored evidence

- Mask credentials, refresh tokens, cookies, API keys, and secrets.
- Use synthetic IDs/identity references instead of real identifiers wherever possible.
- Never store responses containing PII in public logs or unrestricted downloads.
- Restrict access to test reports and apply organizational retention rules.
- Maintain audit trails for finding state updates and exception approvals.
- Ensure authorized auditors can trace exact builds, policies, and evidence.

### 22.3. Replay and re-testing

When saving reproduction requests, avoid storing long-lived raw tokens. Document **how to provision test identities and fixtures**, and let the pipeline mint fresh test tokens. For fixed bugs, preserve both pre-fix FAIL and post-fix PASS records instead of overwriting historical failures.

## 23. Coverage, limitations, and interpreting conclusions

**API security test coverage is more than the percentage of endpoints called.** A single endpoint can span ten action/role/object contexts and multiple failure modes; hitting it once with an admin token is not enough.

### 23.1. Multiple dimensions of coverage

| Dimension | Example question |
|---|---|
| Endpoint/operation | How many routes/methods in the inventory were exercised? |
| Roles/identities | Were anonymous, learner, teacher, admin, and workload identities tested? |
| Tenant/object ownership | Same user, different user same tenant, cross-tenant, unassigned class? |
| Property-level | Were sensitive and writable fields verified? |
| Input classes | Valid, invalid, boundary, malformed, deeply nested, oversized? |
| Business state | Draft, submitted, locked, revoked, expired, cancelled? |
| Error/failure | Timeouts, retries, dependency outages, unexpected exceptions? |
| Protocol | REST, GraphQL, gRPC, WebSocket/subscriptions? |
| Environment | Gateway, staging, production config, worker, and storage? |
| Version | API v1/v2, active/deprecated endpoints, release candidates? |
| Side effects | Database, queue, audit, cache, file storage, external calls? |
| Security control | Authentication, authorization, resource quotas, logging, input validation? |

### 23.2. Avoiding overbroad conclusions

Passing tests on staging with one tenant proves behavior only for the tested configuration and data. Never extrapolate that:

- No other API vulnerabilities exist.
- Production matches staging identically.
- All clients (GraphQL, mobile, gRPC) were tested.
- No data leaks through out-of-scope logs or downstream services.
- All known vulnerabilities are patched or dependencies secure.

Strong conclusions record **scope, version, coverage, limitations, timestamp, and assumptions**, alongside items needing further verification.

## 24. Program improvement metrics

| Metric | Governance objective | Interpretation caveat |
|---|---|---|
| **Critical invariant coverage** | Share of key security requirements backed by tests and evidence | Having a test does not ensure the test is right |
| **Role × tenant × object coverage** | Identifies missing authorization matrix combinations | High combination counts require risk-based prioritization |
| **Endpoint/version inventory coverage** | Exposes unscanned/untested APIs | Inventory itself may be incomplete |
| **Confirmed findings by category** | Tracks BOLA/BFLA/BOPLA and other flaw trends | Low finding counts may indicate weak testing |
| **Mean time to triage** | Speed from candidate signal to owned disposition | Rushed triage may lack evidence |
| **Time to verified remediation** | Speed from finding to release-verified fix/retest | PR merge alone is insufficient to close |
| **Security regression pass rate** | Tracks control health across changes | Skips and errors must be separated |
| **False positive/unknown backlog** | Tunes harness accuracy and trustworthiness | Never downgrade labels just to polish dashboards |
| **Async side-effect assertion coverage** | Checks whether API tests inspect jobs/files/state | Do not count HTTP status assertions alone |
| **Evidence traceability** | Links releases back to tests, risks, and controls | Existing links do not guarantee valid underlying data |
| **Deprecated API exposure** | Identifies legacy routes remaining public | Counting APIs does not replace testing their authz |
| **Re-test trigger compliance** | Ensures policy/tenant/data-flow changes trigger re-testing | Requires an accurate change inventory |

Never optimize for "0 security findings" by shrinking coverage, omitting negative tests, or dismissing scanner outputs as false positives. Program value lies in **reducing risk and increasing demonstrability**, not green dashboards.

## 25. Common pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Testing endpoints only with admin | Misses regular user permission bugs | Roles × tenants × objects matrix |
| Treating a valid JWT as sufficient authorization | Resource/function/property checks skipped | Test authn and authz independently |
| Asserting only `401/403/404` | Unauthorized side effects may still occur | Verify DB, queue, storage, audit |
| Scanning only stale OpenAPI specs | Misses new routes and legacy API versions | Reconcile spec, runtime, and ingress |
| Mocking token verifier and claiming JWT validation | Runtime signature/issuer/audience unverified | Real-filter integration tests |
| Relying on CORS to block unauthorized callers | Non-browser clients call API freely | Enforce server-side authorization |
| Assuming REST APIs never need CSRF | Overlooks cookie/ambient credential flows | Threat-model authentication flows |
| Sending oversized requests or active scans to unapproved prod | Causes outages or corrupts real data | Scoped rate limits and isolated staging |
| Storing tokens and learner data in test artifacts | Credential and PII leakage | Synthetic identities, redaction, access controls |
| Testing single status codes instead of flows | Business workflows remain unverified | Security invariants and stateful tests |
| Closing findings upon source merge | Deployed build may still be vulnerable | Artifact-linked verification and retest |
| Equating scanner alerts with confirmed vulnerabilities | Noise and misprioritization | Evidence-backed triage and reproduction |
| Counting `SKIPPED` as `PASS` | False assurance reporting | Separate test outcomes strictly |
| Skipping tests after role revocation | Stale tokens, caches, and workers missed | Lifecycle tests and expiry policies |
| Ignoring GraphQL nested fields/gRPC streams | Authorization bypassed on alternate protocols | Protocol-aware testing |
| Calling passing tests "absolute security" | Masks coverage gaps and uncertainty | Scoped claims, limitations, and monitoring |

## 26. Practical API security testing checklist

### A. Scope and preparation

- [ ] Testing authorization, environment, accounts/fixtures, and limits clearly approved?
- [ ] Complete inventory of API routes, methods, protocols, versions, and owners?
- [ ] Asset classification, trust boundaries, and security requirements defined?
- [ ] Role/tenant/object/action matrix reviewed and approved?
- [ ] Test data free of real secrets/PII with reliable reset mechanisms?
- [ ] Mechanisms in place to capture builds/digests/configs and store evidence?

### B. Authentication and authorization

- [ ] Tested missing, bad-signature, wrong-issuer, wrong-audience, expired, under-scoped tokens?
- [ ] Verified both authorization logic and real token verification at appropriate layers?
- [ ] Sensitive APIs have positive/negative role, same-tenant, and cross-tenant cases?
- [ ] Tested BOLA across GET/PUT/PATCH/DELETE/export/download/bulk/async paths?
- [ ] Tested BFLA across admin, internal, and privileged functions?
- [ ] Tested BOPLA across field exposure, mass assignment, and GraphQL resolvers?
- [ ] Access denials produce zero unauthorized side effects?
- [ ] Privilege/token revocation and policy engine failures behave per design?

### C. Input, business logic, and resilience

- [ ] Schema, malformed, boundary, and input-type tests included?
- [ ] File uploads, URL inputs, webhooks, and external API responses checked?
- [ ] SSRF, injection, parser failures, and error disclosures tested per risk?
- [ ] Quotas, rate limits, pagination, upload sizes, and concurrency tested safely?
- [ ] Races, retries, duplicate requests, and idempotency preserve business invariants?
- [ ] Dependency failures, async workers, DLQs, and cleanup tested where applicable?
- [ ] Assertions inspect DB/queue/storage/cache/audit beyond HTTP responses?

### D. Evidence and decisions

- [ ] Every test maps to risk, requirement, control, and claim?
- [ ] Expected/actual outcomes, run ID, tool, timestamp, commit/build/digest recorded?
- [ ] Reports clearly separate PASS/FAIL/ERROR/SKIP/UNKNOWN?
- [ ] Findings include reproduction, impact, owner, severity, and remediation plan?
- [ ] Fixes retested on target artifact and environment?
- [ ] Release gate reflects real risk and coverage gaps, not raw scan counts?
- [ ] Evidence protected with redaction, access controls, and retention?
- [ ] Retest triggers defined for policy, tenant model, API version, or config changes?

Checklists guard breadth. **API security testing quality is determined by verifiable security invariants, accurate fixtures, and honest reporting of limitations**, not request volume.

## 27. Scenario exercise

A learning platform team operates three APIs:

1. `GET /api/results/{id}`: learners view grades.
2. `POST /api/classes/{classId}/exports`: instructors export grade sheets asynchronously.
3. `PATCH /api/users/{userId}`: users edit their own profiles.

The system uses JWTs, PostgreSQL, Redis cache, a message queue, and object storage. Data is partitioned by tenant. The API gateway validates JWT signatures, but the service reads `tenantId` from the request body. The worker only checks that messages arrived from the queue without verifying the job creator's permissions. Legacy endpoints remain active under `/api/v1`.

**Tasks:**

1. Diagram key trust boundaries and list assets needing protection.
2. Build an authorization matrix for learner, teacher, and tenant admin across tenants A/B for the three APIs.
3. Write at least four negative tests for BOLA, two for BFLA, and two for BOPLA.
4. Design one wrong-audience token test and one expired-token test hitting the real security filter.
5. Explain how to verify `GET /api/results/{id}` does not leak cross-tenant data via Redis cache.
6. Design a concurrency test for two export requests sharing the same idempotency key.
7. Write expected assertions across HTTP, DB, queue, and object storage when an export request is denied.
8. Outline a plan to ensure `/api/v1` does not bypass `/api/v2` enforcement.
9. Draft an assurance claim for "no cross-tenant exports" with tests, evidence, and limitations.
10. If a test returns `403` yet a tenant B job enters the queue, write the finding and remediation/retest plan.

**Self-check hint:** Strong answers highlight that gateway identity verification does not ensure object authorization; workers must never trust queue presence alone; client-supplied request bodies are untrusted sources of tenant identity; and an HTTP denial does not prove absence of side effects.

## 28. Self-review questions

1. How does API security testing differ from API functional testing and SAST?
2. Why can BOLA still exist even when JWT verification is 100% accurate?
3. Distinguish BOLA, BFLA, and BOPLA with one concrete example each.
4. When a negative test on a job-creation endpoint returns `403`, what additional assertions are required?
5. When are mocked JWT tests helpful, and when must the real token verifier be tested?
6. Why can an API inventory built solely from OpenAPI miss coverage?
7. Is a partner-supplied URL inherently safe for the server to fetch?
8. Why does GraphQL require authorization checks inside field/nested resolvers rather than solely at the HTTP endpoint?
9. For gRPC streaming and WebSockets, why is handshake-only authorization often insufficient?
10. How should a rate-limit test be designed without generating destructive load?
11. During a timeout retry, what evidence proves no duplicate export occurred?
12. Why is CORS not a substitute for server-side authorization?
13. When is CSRF relevant for browser-consumed APIs?
14. When a test is `SKIPPED`, why must it never count as `PASS`?
15. Which metadata fields are mandatory for a test result to hold audit value?
16. If a fix is merged in source but production still runs an old image, can the finding be closed?
17. What factors prevent staging security test results from applying directly to production?
18. Name three change triggers requiring security re-testing.

## 29. Key takeaways

- **API security testing is dynamic security verification on a running API**, validating responses, state, and side effects within a clear scope.
- Effective testing flows from **assets → risk scenarios → requirements → controls → security invariants → test cases → evidence**.
- **Authentication does not replace authorization**: test object-level, function-level, and property-level access, especially in multi-tenant systems.
- **Positive tests are insufficient**: add negative, boundary, stateful, fault-injection, and business-abuse tests proportional to risk.
- A `401`/`403`/`404` status code does not prove safety if unauthorized side effects occurred in DBs, queues, caches, or storage.
- Testing must fit the protocol: REST, GraphQL, gRPC, WebSockets, async workers, and third-party webhooks carry distinct trust boundaries.
- **DAST scanners and OpenAPI are supporting tools**; threat modeling, fixtures, and domain semantics remain essential for authorization testing.
- Assurance conclusions must bind to **commit/build/artifact digest, environment, fixtures, expected/actual outcomes, coverage, limitations, and reviewer**.
- When defects emerge, follow **triage → remediation/mitigation → retest → evidence → release decision**, rather than merely patching status codes to turn pipelines green.
- API security testing is an integral part of **continuous security assurance** across development, deployment, and operations—not a one-off pre-release scan.

### Orientation references

- **OWASP API Security Top 10 (2023):** API risk taxonomy covering BOLA, broken authentication, BOPLA, resource consumption, BFLA, business flows, SSRF, misconfiguration, inventory, and unsafe consumption.
- **OWASP Web Security Testing Guide (WSTG):** methodology for testing authentication, authorization, input validation, business logic, and sessions.
- **OWASP Application Security Verification Standard (ASVS):** application security requirements reference for deriving acceptance criteria.
- **OWASP REST Security Cheat Sheet:** guidance on API authentication, access control, content handling, and error behavior.
- **OWASP GraphQL Cheat Sheet:** authorization, input validation, query limits, and abuse prevention for GraphQL.
- **OWASP ZAP documentation:** practices for DAST observation and testing in authorized environments.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** integrating security verification, issue tracking, and remediation into the SDLC.
- **RFC 9110 — HTTP Semantics:** authoritative reference for HTTP methods and status codes.
- **RFC 9457 — Problem Details for HTTP APIs:** structured error response format.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT security best practices.
- **Spring Security and Spring Boot testing documentation:** configuring JWT verification and testing authentication/authorization layers in Java applications.

When applying these in production systems, reconcile against exact standard versions, tool documentation, API contracts, and organizational security policies. **API security testing creates assurance value only when verifying real security behaviors, maintaining safe test boundaries, and preserving traceable evidence tied to the exact software release evaluated.**
