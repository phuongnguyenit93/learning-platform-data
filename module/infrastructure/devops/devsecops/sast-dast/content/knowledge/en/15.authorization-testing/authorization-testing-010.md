# Verifying Permissions at the API Instead of Relying on Hidden UI Buttons

## Learning Objectives

After this lesson, you can:

- Distinguish **hiding buttons, hiding menus, or guarding routes on the frontend** from **authorization enforced in the API/backend**.
- Distinguish authentication, **BFLA** (function-level access control), **BOLA/IDOR** (object-level permissions), tenant isolation, property-level authorization, and workflow authorization.
- Build a test matrix across **HTTP method, endpoint, principal, role, tenant, object, and state** with positive/negative cases using synthetic data.
- Interpret request/response evidence via **OWASP ZAP** and API tests, avoiding mistakes with 200/403, login redirects, caches, or expired sessions.
- Review Spring Security, services/repositories, and Semgrep/CodeQL alerts to verify and remediate flawed permission paths.
- Integrate API authorization checks into CI/CD with evidence, scope boundaries, blocked states, and explicit coverage metrics.

## 1. Hiding UI Buttons Is Not an Authorization Mechanism

In the **DEVSECOPS_SAST_DAST** module, SAST locates risky code structures and data flows, while DAST observes the running application. A common design mistake is treating the frontend not rendering a feature as proof that the backend protects it.

Suppose a report management app defines three roles:

- MEMBER can view their own reports.
- MANAGER can approve reports within assigned groups.
- ADMIN can perform administrative tasks within their assigned tenant scope.

A frontend component renders the Approve button only for MANAGER:

~~~javascript
// React example: DISPLAY control, NOT backend authorization.
function ReportActions({ user, report }) {
  return (
    <div>
      <button onClick={() => viewReport(report.id)}>View</button>
      {user.role === "MANAGER" &&
        <button onClick={() => approveReport(report.id)}>Approve</button>}
    </div>
  );
}
~~~

This condition improves usability yet **does not stop an HTTP client from sending the request**:

~~~http
POST /api/reports/RPT-A/approve HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_TEST_TOKEN>
Content-Type: application/json

{"decision":"APPROVE"}
~~~

If the API checks only that the caller is logged in without checking **approval permission**, MEMBER can make the server execute what the UI hid. The same holds for mobile clients, integration scripts, legacy frontends, or requests crafted independently of the current screen.

**Core principle:** the frontend may decide which **actions a user sees**; the backend must decide which **actions that principal may execute on which objects, under which conditions**.

### 1.1. Unguessable URLs Do Not Grant Authorization

An API absent from navigation menus can still live in controllers, OpenAPI specs, gateways, or JavaScript bundles. Using UUID/ULID or long IDs lowers guessing odds, yet **never replaces owner/tenant and sharing checks**. If MEMBER_B obtains MEMBER_A's report ID legitimately, the API must still block reads when B lacks rights.

Never call an endpoint a "backdoor" merely because it is absent from the UI. It might exist for mobile, batch, webhook, or admin flows. Verify **intended purpose, policy, and actual behavior** before concluding.

## 2. Authorization Layers That Must Be Verified Separately

| Check Layer | Question | Example | Defect Indicator |
|---|---|---|---|
| Authentication | Has the caller proved identity? | ANON calls GET /api/me | Private data returned unauthenticated |
| Function-level authorization | May this user invoke this **action**? | MEMBER calls ADMIN API | BFLA: wrong function executed |
| Object-level authorization | Does user hold rights on this specific **record**? | MEMBER_B reads A's RPT-A | BOLA/IDOR |
| Tenant isolation | Does user hold rights in this tenant? | ADMIN_T1 reads T2 data | Cross-tenant exposure/edit |
| Property-level authorization | May user view/edit this **field**? | MEMBER self-edits role | Mass assignment or wrong field policy |
| Workflow authorization | Does resource state permit the action? | Approving a locked report | Missing business-state check |

**BFLA (Broken Function Level Authorization)** governs function invocation rights—e.g., MEMBER exporting data restricted to ADMIN. **BOLA (Broken Object Level Authorization)** governs resource rights—e.g., MEMBER permitted to view reports yet viewing someone else's report. Many systems also enforce tenant, group, property, and state boundaries.

An endpoint can enforce login properly yet still fail BFLA or BOLA. An API with valid role checks can still let MEMBER edit `role` on a profile endpoint if the service binds fields too broadly. Never use one check to conclude across all layers.

### 2.1. Expressing Authorization Decisions

~~~text
ALLOW(principal, action, resource, context)

principal = verified user + role + scope + membership
action    = read / create / approve / export / update / delete
resource  = ID, owner, tenant, group, state
context   = sharing policy, workflow, timestamp, and environment
~~~

Illustrative policy examples:

~~~text
ALLOW(MEMBER_A, READ, RPT-A owned by A, T1) = true
ALLOW(MEMBER_B, READ, RPT-A owned by A, T1) = false
ALLOW(MANAGER_T1, APPROVE, RPT-A in group and SUBMITTED) = true
ALLOW(MANAGER_T1, APPROVE, RPT-C in tenant T2) = false
ALLOW(MEMBER_A, EXPORT_ALL, T1 admin dataset) = false
~~~

These permissions are **lab assumptions**. If RPT-A was legitimately shared with MEMBER_B, B's 200 response may be valid. Confirm real policy with the service owner before opening a finding.

## 3. Control Layers from UI to Data

~~~mermaid
flowchart TD
    A[Frontend hides/shows buttons] --> B[Client sends request]
    B --> C[Gateway/Security filter: auth and route permissions]
    C --> D[Service/Policy: owner, role, tenant, state]
    D --> E[Repository: data-scoped query]
    E --> F[(Data and effects)]
    C --> G[Deny]
    D --> G
~~~

**Frontend** improves UX, never acting as a trusted boundary. **Gateway/filters** reject missing identities and roles. **Services/repositories** usually hold the context required to enforce object and workflow rules.

Never place guards strictly in one controller when services are also invoked via GraphQL, queues, WebSockets, or other routes. Aim for **consistent policy across enforceable boundaries** matching application architecture.

### 3.1. Never Trust Self-Declared Client Permission Fields

Fields like `role`, `isAdmin`, `ownerId`, `tenantId`, `teamId`, or headers like `X-Tenant-Id` can be forged by clients. The backend must verify them against **verified principal and membership**. Gateway-injected headers are trustworthy only if public entry points strip/overwrite client-sent headers and no direct path bypasses the gateway.

### 3.2. Read Permission Differs from Edit Permission

Someone allowed to read group reports might be barred from bulk exporting; someone allowed to edit display names might be barred from changing owners; someone allowed to submit for approval might be barred from self-approving. Evaluate permissions **per action and per field**, never a single "logged in" boolean.

## 4. Building an Authorization Matrix Before Running DAST

### 4.1. Preparing Accounts and Fixtures

Suppose staging has **strictly synthetic** principals and data:

| Identity | Role | Tenant | Objects |
|---|---|---|---|
| ANON | Unauthenticated | — | None |
| MEMBER_A | MEMBER | T1 | RPT-A |
| MEMBER_B | MEMBER | T1 | RPT-B |
| MANAGER_T1 | MANAGER | T1 | Assigned group reports |
| ADMIN_T1 | ADMIN | T1 | Administration within T1 |
| MEMBER_T2 | MEMBER | T2 | RPT-C |

Provision every account within proper scope. For side-effecting tests, seed dedicated per-case fixtures with cleanup/rollback. Never use real customer reports or accounts.

### 4.2. Example Matrix

| Case | Method + Route | Principal | Object/State | Expectation |
|---|---|---|---|---|
| P1 | GET /public/catalog | ANON | Public data | Allow |
| N1 | GET /api/me | ANON | No session | Deny |
| P2 | GET /api/reports/RPT-A | MEMBER_A | Own record | Return RPT-A |
| N2 | GET /api/reports/RPT-A | MEMBER_B | Different owner | Do not disclose A |
| N3 | GET /api/reports/RPT-A | MEMBER_T2 | Different tenant | Deny |
| N4 | POST /api/reports/RPT-A/approve | MEMBER_A | Lacks MANAGER role | Deny |
| P3 | POST /api/reports/RPT-A/approve | MANAGER_T1 | Matching group, SUBMITTED | Allow in integration test |
| N5 | POST /api/reports/RPT-C/approve | MANAGER_T1 | Different tenant | Deny |
| N6 | GET /api/admin/reports | MEMBER_A | Lacks ADMIN | Deny |
| P4 | GET /api/admin/reports | ADMIN_T1 | Per T1 policy | Allow |
| N7 | PATCH /api/users/member-a | MEMBER_A | Body has role=ADMIN | Block self-modifying role |

P represents positive cases per policy; N represents negative cases. POST/PATCH cases in this table are **test designs**, not instructions to fire arbitrarily. Run strictly in approved environments with synthetic data and recovery plans.

### 4.3. Coverage Units Need Sufficient Dimensions

~~~text
(origin, method, route template, principal, role,
 tenant, object, action, resource state)
~~~

MEMBER_A's valid GET on RPT-A does not prove MEMBER_B is blocked on RPT-A. A passing GET does not prove POST/PATCH/DELETE on the same route enforce rules. MANAGER approving RPT-A does not imply permission to approve cross-tenant RPT-C.

High-value negative cases sit on **permission boundaries**: unauthenticated vs logged-in; same role different owner; same role different tenant; lower role; read without write; right role wrong state; allowed field vs sensitive field.

## 5. Sending Direct API Requests for Verification

### 5.1. Owner Accessing Own Resource

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"RPT-A","owner":"member-a","tenant":"T1","title":"Synthetic report"}
~~~

This is a positive case: the API exists and A has rights on fixture A. Negative checks require **MEMBER_B's real test token**, never switching back to A's token.

### 5.2. Same Path, Different Identity

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TEST_TOKEN>
Accept: application/json
~~~

Proper outcomes may be **403 Forbidden** or **404 Not Found** per existence-concealment policy:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"report_not_found"}
~~~

Do not assume a 404 proves BOLA is prevented: the route might be wrong or the fixture absent. Cross-check against the positive control on the exact same build, verifying ownership metadata and sharing rules.

### 5.3. Lower Role Invoking Admin Function

~~~http
GET /api/admin/reports HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Accept: application/json
~~~

If policy requires ADMIN yet MEMBER_A receives real admin data, that is a **BFLA** candidate. Whether the UI hides the admin button has no bearing on the backend's duty to reject.

### 5.4. Checking Privilege Fields in Request Bodies

~~~http
PATCH /api/users/member-a HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Content-Type: application/json

{"displayName":"Test Member A","role":"ADMIN"}
~~~

This payload is strictly for isolated integration testing. If MEMBER may edit `displayName` yet not `role`, the backend must **filter/validate every field**. Omitting the `role` input in the UI helps nothing if the backend binds the entire JSON body straight into the entity.

## 6. HTTP Status Alone Does Not Prove Authorization Right or Wrong

| Observation | Possible Meaning | Additional Evidence Needed |
|---|---|---|
| 200 OK | Valid data, SPA shell, login HTML, or JSON error | Content-Type, body, identity, redirect |
| 201 Created | Resource created | Check fixtures and side effects |
| 202 Accepted | Task queued, not guaranteed executed | Inspect test job/event outcome |
| 204 No Content | Possibly updated | Verify test data state |
| 302 to /login then 200 | 200 belongs to login page | Inspect redirect chain |
| 401 Unauthorized | Missing, expired, or invalid token | Verify session, challenges |
| 403 Forbidden | Role, CSRF, WAF, or gateway block | Identify responding layer |
| 404 Not Found | Absent object or hidden resource | Compare with positive control and policy |
| 409 Conflict | Invalid business state | Inspect initial state and rules |
| 429 Too Many Requests | Rate limited | Throttle, respect Retry-After |
| 5xx/timeout | App/infra error; action might still run | Never blindly retry mutating requests |

**Common trap:** scanners follow 302 to /login, observe 200 HTML, and report as if GET /api/admin/reports succeeded. A 403 caused by CSRF before reaching the controller does not prove the service checks roles. A 200 served from cache could serve A's private data to B—still a data leak even if the root cause is caching.

Always record the **actual principal at request time**, verified via an appropriate read-only identity endpoint. Logging in successfully at the start of a scan does not prove every subsequent request held the right role.

## 7. Verifying BOLA in Java/Spring Services and Repositories

### 7.1. Lookup-by-ID-Only Example

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {
    private final ReportRepository reports;

    @GetMapping("/{id}")
    ReportDto getOne(@PathVariable UUID id) {
        // INTENTIONALLY UNCONTROLLED: fetches solely by client-supplied ID.
        Report report = reports.findById(id).orElseThrow();
        return ReportDto.from(report);
    }
}
~~~

If SecurityFilterChain requires only `authenticated` on `/api/**`, every logged-in user reaches the controller. When the repository loads by ID without checking owner, tenant, or sharing at any layer, **BOLA** risk arises. UUIDs are not authorization.

**Still, never conclude from this snippet alone**: the app might enforce checks via proxies, filters, aspects, or repository interceptors. Inspect the full flow and test with fixtures under exact principals.

### 7.2. Enforcing Read Access via Verified Identity

Example where only the report owner may read:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {
    private final ReportService reportService;

    @GetMapping("/{id}")
    ResponseEntity<ReportDto> getOne(
            @PathVariable UUID id,
            Authentication authentication) {
        String subject = authentication.getName();
        return reportService.findReadableReport(id, subject)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

~~~java
@Service
class ReportService {
    private final ReportRepository reports;
    private final MembershipService memberships;

    Optional<ReportDto> findReadableReport(UUID id, String subject) {
        // Membership must be verified by the server.
        Membership membership =
                memberships.requireActiveMembership(subject);
        return reports.findByIdAndTenantIdAndOwnerId(
                        id, membership.tenantId(), subject)
                .map(ReportDto::from);
    }
}
~~~

Hypothetical repository signature:

~~~java
Optional<Report> findByIdAndTenantIdAndOwnerId(
        UUID id, String tenantId, String ownerId);
~~~

Here, **read permission = owner within verified tenant**. If group members, MANAGERs, or shared recipients should view reports, add evidenced policy rules rather than stripping owner/tenant predicates completely.

Never treat method names like `findReadableReport` or `requireActiveMembership` as security proof. Inspect subject-to-user mapping, membership rules, sharing rules, database queries, and alternate callers. In multi-tenant apps, tenant selection must bind to verified context and clear business rules.

### 7.3. Risk of Trusting `tenantId` from the Request

~~~java
// UNSAFE if tenantId is not verified against principal.
@GetMapping("/api/reports/{id}")
ReportDto read(
        @PathVariable UUID id,
        @RequestHeader("X-Tenant-Id") String tenantId) {
    return reportService.findInTenant(id, tenantId);
}
~~~

Any logged-in user can send the header. The API must verify active membership in that tenant and permissions on the object, never trusting `X-Tenant-Id` or body `ownerId` alone.

Gateway-injected headers are trustworthy only when public entry points cannot spoof them or route around the gateway. In multi-tenant systems, checking membership once at login may be insufficient if permissions can be revoked or tenant contexts switched.

## 8. Function-Level Controls with Spring Security

### 8.1. A Broad `authenticated()` Rule Can Be Too Permissive

~~~java
@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            // Every logged-in account passes this rule.
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

If `/api/admin/reports` lacks service/controller checks and falls under this `authenticated` rule, MEMBERs can reach ADMIN functions. This is a **BFLA candidate** for review; do not confirm a bug if another filter chain or service guard blocks it.

### 8.2. Place Specific Matchers Before General Matchers

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Meaning:

1. Only public GETs are declared unauthenticated.
2. Admin APIs require the ADMIN role, evaluated before the general `/api/**` rule.
3. Remaining APIs require an authenticated identity.
4. Unmatched requests are rejected by default-deny.

**Assumptions to verify:** JWT verifier and claim mapping, configured `ROLE_` prefixes, multiple `SecurityFilterChain`s with `securityMatcher`/ordering, HTTP methods, context paths, deployed revision, and gateway rewrites. A valid-looking role guard on paper can still be bypassed if requests hit another chain or authorities map wrongly.

### 8.3. Method Security and Object Permissions

~~~java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {}

@Service
class ApprovalService {
    @PreAuthorize("hasRole('MANAGER')")
    public void approve(UUID reportId, String decision) {
        // STILL REQUIRED:
        // - Does object belong to managed tenant/team?
        // - Does current state permit approval?
        // - Is the submitter blocked from self-approving?
    }
}
~~~

The annotation provides only a **role-level guard**; it does not check which team owns `reportId`. Also confirm method security is enabled and actual calls invoke through proxies. Absence of `@PreAuthorize` on a controller **does not mean** the route is unprotected if filters or services enforce checks elsewhere.

### 8.4. Workflows and State-Based Checks

A report approval policy might specify:

~~~text
ALLOW approve when:
  role == MANAGER
  AND report.tenant is within user's managed scope
  AND report.team is in assigned teams
  AND report.status == SUBMITTED
  AND approver != submitter (if policy forbids self-approval)
~~~

The frontend may disable the button once locked, yet the backend must verify **state close to write time**. For side-effecting writes, use transactions and atomic conditional updates to avoid state changes between check and update.

### 8.5. Beyond Routes: Services Called Through Multiple Entrypoints

A service may be called via REST, GraphQL, WebSockets, workers, and batch jobs. Checks placed only on one controller leave other paths open. If background jobs pass `isAdmin` or `ownerId` inside messages, never trust them blindly as authoritative principals. Policies must rely on authenticated identities and permissions per architecture.

## 9. Property-Level Authorization and Mass Assignment

Suppose a profile update endpoint binds an entity with `role`, `ownerId`, `tenantId`, and `displayName`. The frontend renders only `displayName`, yet the backend binds all JSON fields and saves the entity directly. Users can then submit updates to fields hidden in the UI.

Design a DTO exposing strictly permitted fields:

~~~java
record UpdateOwnProfileRequest(String displayName) {}

@PatchMapping("/api/me")
ResponseEntity<Void> updateOwnProfile(
        @Valid @RequestBody UpdateOwnProfileRequest request,
        Authentication authentication) {
    profileService.updateDisplayName(
            authentication.getName(), request.displayName());
    return ResponseEntity.noContent().build();
}
~~~

The service must edit the display name strictly for the **verified principal** per policy, applying validation and safe downstream output encoding. Role/tenant/owner changes require dedicated endpoints and privileges with audits and constraint checks.

**Not every request containing extra JSON fields is a bug.** If the backend ignores disallowed `role` fields or rejects the input per contract, behavior may be sound. Verify **post-update database state**, not merely 200/204 statuses.

## 10. Multi-Account DAST in OWASP ZAP

### 10.1. Separating Sessions and Scope

ZAP supports contexts, users, authentication methods, session management, and logged-in/logged-out indicators. Exact setup varies by version and add-ons; never assume every token type refreshes identically or every job maintains selected users automatically.

Before each test run:

1. Confirm hosts/paths/methods, environment, and test objects fall within **approved scope**.
2. Authenticate using exact fixture accounts; verify principal, role, and tenant via a read-only endpoint.
3. Isolate cookies/tokens for MEMBER_A, MEMBER_B, MANAGER, and ADMIN.
4. Inspect live requests in History/test harness; mask credentials before archiving.
5. Match requests and responses against actual roles rather than tool profile labels.
6. If tokens expire, identities mismatch, or tools redirect to login, record `BLOCKED_AUTH`/`INCONCLUSIVE` instead of `PASS`.

**Crawling broadly as ADMIN does not substitute for negative MEMBER checks.** BFLA is verified only when under-privileged accounts attempt restricted functions.

### 10.2. Negative Request Testing Workflow

Example verifying MEMBER_B cannot read RPT-A:

- **Setup:** RPT-A owned by A, unshared with B; both are test accounts.
- **Control:** A sends GET `/api/reports/RPT-A` and receives valid synthetic report.
- **Negative probe:** B calls the exact path and method using B's token, free of A's cookies.
- **Observe:** HTTP status, Content-Type, body, redirect chain, cache headers, response origin, and request ID.
- **Verdict:** PASS if B is denied per policy; FAIL if B reads private data unlawfully; INCONCLUSIVE if evidence is incomplete.

Never swap real customer IDs or scan out-of-scope origins. Never infer response contents from what the frontend displays.

### 10.3. Methods with Side Effects

For POST `/approve`, PATCH `/users`, or DELETE `/reports`, never run arbitrary active scans against real data. Use integration tests in an isolated sandbox with pre-configured accounts, objects, and rollback. If a sent request times out, **never retry automatically**: the server may have executed part or all of it.

A 202 response shows only job acceptance; proving unauthorized execution requires observing **fixture jobs and final states**. Observing 202 alone does not prove approval succeeded.

### 10.4. Cases to Exclude During Triage

| Symptom | Misleading Cause | How to Verify |
|---|---|---|
| 200 on private route | Login HTML or SPA shell | Body, Content-Type, redirect chain |
| 403 on POST | CSRF/WAF blocked before role guard | Response origin, session, CSRF policy |
| 200 under B's label | Proxy/browser still sending A's token | Inspect `/api/me`, Cookie, Authorization |
| A's data reaches B | Misconfigured cache/CDN or backend auth bug | Check cache keys, origin, policy |
| 404 under low role | Missing route or object-hiding policy | Compare against same-version positive control |
| New job created after 202 | Worker may lack separate guard | Check principal and policy when job executes |
| 429/5xx during scan | Rate limits or overloaded infra | Throttle; never record as authorization outcome |

### 10.5. Beyond REST

APIs absent from the web UI still require inspection:

- **GraphQL:** auth on `/graphql` does not replace resolver/operation/field authorization.
- **WebSockets:** authenticated handshakes do not guarantee every message action is authorized.
- **Mobile APIs:** contracts differ from web, yet backend policies must still hold.
- **File downloads/signed URLs:** access may use capability tokens; check scope, TTL, caches, and sharing policies.
- **Queues/workers:** initiating actor and executing actor can differ; verify policies and identity sources.
- **API v1/v2:** older versions may lack newer guards; reconcile deployments and gateways.

Discovering a route omitted from menus **is not yet a vulnerability**. Confirm policy and runtime behavior.

## 11. SAST Helps Narrow Down Risky Areas

### 11.1. Semgrep Locating Configs to Review

Illustrative Java Semgrep rule:

~~~yaml
rules:
  - id: spring-route-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Review requestMatchers(...).permitAll() against API policy.
      Inspect method, route, chain, profile, and service guards.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

This matches a **syntactic pattern**; it proves neither BFLA nor BOLA. It may flag valid public routes, miss alternate config styles, or fail to resolve which `SecurityFilterChain` runs at runtime. Test with fixtures and tune for your Semgrep/Spring Security versions.

Similarly, patterns matching `repository.findById(...)` indicate review spots only; if services or policy engines enforce permissions properly, do not report defects from the call alone.

### 11.2. CodeQL and Controller–Service Flows

CodeQL queries ASTs, annotations, calls, and data flows from request IDs to repositories or security patterns depending on installed packs. Ask:

- Where do controllers extract IDs/tenants from requests?
- Which filters/service methods enforce auth/roles?
- Do repositories enforce owner/tenant or sharing policies?
- Do alternate call paths reach the same service bypassing controller guards?
- Is part of the codebase or framework excluded from analysis?
- Do active query versions and source/sink models support this flow?

**Never claim CodeQL infers all business policies automatically.** Permissions often hinge on data, states, and object relationships. SAST produces hypotheses; DAST/integration tests verify specific synthetic fixtures and principals.

### 11.3. Frontend Role Guards paired with Unannotated Controllers

~~~javascript
if (currentUser.role === "ADMIN") showExportButton();
~~~

~~~java
@PostMapping("/api/admin/export")
ExportJob exportAll() {
    return exportService.startExport();
}
~~~

Do not immediately claim BFLA just because the method lacks `@PreAuthorize`; filter chains, gateways, or services may guard it. Equally, never assume safety because the frontend hides the button. Read actual policy and execute approved negative tests.

## 12. Writing Authorization Regression Tests in Spring Boot

### 12.1. Testing ADMIN Functions with MockMvc

In Spring Boot projects with Spring Security Test, simulate identities to test routes:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AdminAccessTest {
    @Autowired MockMvc mvc;

    @Test
    void memberCannotReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("member-a").roles("MEMBER")))
           .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("admin-t1").roles("ADMIN")))
           .andExpect(status().isOk());
    }
}
~~~

This snippet is an **illustrative skeleton**; real projects require matching routes, services, dependencies, and fixtures. MockMvc's `user()` injects a test principal without proving JWT/OIDC signature checks, reverse proxies, caches, or live deployment controls.

Across APIs, status codes may vary by contract; adjust assertions accordingly. Do not assert only 200 for ADMIN—verify the returned body stays within the granted tenant scope where required.

### 12.2. Testing by Object ID and Owner

Given fixture `reportA` owned by `member-a` and unshared with `member-b`:

~~~java
@Test
void ownerReadsOwnReport() throws Exception {
    mvc.perform(get("/api/reports/{id}", reportAId)
            .with(user("member-a").roles("MEMBER")))
       .andExpect(status().isOk());
}

@Test
void differentOwnerCannotReadReport() throws Exception {
    mvc.perform(get("/api/reports/{id}", reportAId)
            .with(user("member-b").roles("MEMBER")))
       .andExpect(status().isNotFound());
}
~~~

These are two methods **added inside an existing test class with `mvc`, `reportAId`, and fixtures**—not a standalone Java file. If policy returns 403 over 404, adjust expectations and assert response bodies leak zero sensitive data.

### 12.3. Testing Side-Effect Denial

For report approval, tests must verify **zero state changes** when under-privileged:

~~~text
Given RPT-A belongs to T1, status SUBMITTED
And member-a lacks approval rights
When member-a sends an approve request in the integration sandbox
Then the API denies per policy
And RPT-A remains SUBMITTED
And no approval job is created and no approval event fires
And audit logs comply without leaking private data
~~~

HTTP 403 is helpful evidence yet does not guarantee background jobs did not start. For async APIs or event queues, inspect test fixtures and workers in scope. Never run POSTs against production data.

### 12.4. Preventing Regressions When Policies Evolve

When product owners add report-sharing rights for MANAGERs, update all of:

1. Policy definitions and contract documentation.
2. Route/service/repository enforcement code.
3. Owner, team, tenant, state, and sharing fixtures.
4. New positive cases for granted rights alongside preserved negative cases for denied rights.
5. DAST verification on staging running the exact commit.

Never flip assertions from 403 to 200 just to turn tests green unless policy changes were approved. Also reconcile UI visibility changes with backend permissions so UI and API never drift apart.

## 13. Triage: True Findings, False Positives, or Insufficient Evidence

### 13.1. Decision Table

| Evidence | Preliminary Conclusion | Next Step |
|---|---|---|
| MEMBER does not see ADMIN button | Proves UX only | Test API directly with test accounts |
| MEMBER calls admin API and is properly denied | Evidenced on tested path | Verify responding layer and exact principal |
| MEMBER reads private ADMIN data | BFLA candidate | Verify policy, session, cache, and scope |
| MEMBER_B reads A's RPT-A data | BOLA candidate | Verify sharing, owner, and tenant |
| ADMIN_T1 reads T2 resources against policy | Cross-tenant authorization candidate | Verify provisioning and data origin |
| 200 HTML login | Does not prove API succeeded | Check final URL and redirect chain |
| 403 from CSRF/WAF before controller | Does not prove role guard ran | Inspect session, policy, response origin |
| 202 without verifying job execution | Action execution unproven | Inspect queue/worker fixtures |
| Expired token, wrong-host 404, 429, or timeout | Insufficient evidence | Record BLOCKED/INCONCLUSIVE |

**False positive** means more than "unable to exploit manually". A SAST finding saying "controller lacks `@PreAuthorize`" may be a false positive if filter chains or services enforce it. Conversely, requests blocked by WAFs, broken sessions, wrong gateways, or undeployed features never prove code is secure. Document exact rule criteria, versions, and refuting evidence.

### 13.2. Execution Result Classification

| Label | Meaning |
|---|---|
| PASS | Behavior matches policy on tested case with valid evidence |
| FAIL | Behavior violates policy; requires triage and fix |
| BLOCKED_AUTH | Could not authenticate exact principal/role |
| BLOCKED_SCOPE | Not permitted to test needed host/method/action |
| BLOCKED_ENV | Environment, fixture, or route unavailable |
| INCONCLUSIVE | Request ran, yet evidence insufficient to decide |
| NOT_RUN | Not executed in this cycle |

Never convert BLOCKED, INCONCLUSIVE, or NOT_RUN to PASS merely because the tool exited cleanly. Each status needs an owner and documented limits.

### 13.3. Illustrative Finding Record

~~~yaml
finding_id: AUTHZ-API-EXAMPLE-001
module: DEVSECOPS_SAST_DAST
environment: staging
deployment_revision: "<COMMIT_SHA>"
route_template: "/api/reports/{id}"
method: GET
test_object: "RPT-A"
expected_policy: "Owner or explicitly shared member within T1"
principal:
  user_id: "member-b"
  role: "MEMBER"
  tenant: "T1"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic report owned by member-a"
  identity_check: "GET /api/me identifies member-b"
verified:
  - "RPT-A belongs to member-a"
  - "No sharing permission for member-b"
pending:
  - "Confirm response source and cache policy"
classification: "NEEDS_SECURITY_REVIEW"
owner: team-reports
recommended_fix: "Enforce owner, tenant and sharing policy at server"
~~~

This is an **illustrative template**, not an actual finding. In real reports, store traces scrubbed of Authorization, Cookie, Set-Cookie, tokens, and PII; reference test fixtures and synthetic IDs instead of customer records. Never assign final severity solely from a 200 status—base it on impact and reachability.

## 14. Integrating API Authorization into CI/CD

### 14.1. Release Verification Workflow

~~~mermaid
flowchart TD
    A[PR adds/modifies route or policy] --> B[SAST and route/service review]
    B --> C[Manifest of method + role + owner + tenant]
    C --> D[Unit/integration tests with fixtures]
    D --> E[Deploy matching commit to staging]
    E --> F[Scoped ZAP/API DAST by identity]
    F --> G[Compare response, effects, cache, gateway]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Release gate, coverage report]
~~~

Every new route must declare **explicit permission rules**, independent of whether UI menus expose it. Under organizational policy, unclassified routes should default to requiring authentication/denial, opening publicly only intentionally post-review.

### 14.2. API Authorization Manifest

~~~yaml
application: reports
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/public/catalog"
    policy: PUBLIC
    tests: [anonymous_allowed]
  - method: GET
    path: "/api/reports/{id}"
    policy: OWNER_OR_SHARE_WITHIN_TENANT
    tests: [owner, other_owner, other_tenant, anonymous]
  - method: POST
    path: "/api/reports/{id}/approve"
    policy: MANAGER_IN_TEAM_AND_SUBMITTED
    execution: isolated-integration-test
  - method: GET
    path: "/api/admin/reports"
    policy: ADMIN_TENANT_SCOPED
    tests: [member_denied, admin_allowed, other_tenant_denied]
evidence_requirements:
  - "Actual user, role, tenant and session"
  - "HTTP method, route and object fixture"
  - "Response and actual effect"
  - "Policy, source revision and owner"
~~~

This is an **illustrative policy manifest**, not a runnable ZAP Automation Framework file. Real checks require mapping into integration tests, API test assertions, and ZAP configs matching your tool versions.

### 14.3. Measuring Multi-Dimensional Coverage

~~~text
Route/method coverage =
  routes + methods with valid runtime evidence
  / total confirmed in-scope routes + methods

Authorization coverage =
  (method + route + role + tenant + object + state) cases
  executed with sufficient evidence to classify
  / total approved cases
~~~

Do not conflate the two metrics: a valid GET as MEMBER_A does not prove MEMBER_B is denied, nor does GET cover POST/PATCH.

For a **40-case matrix**—26 PASS, 5 FAIL, 6 BLOCKED, 3 NOT_RUN—**31/40 = 77.5%** were executed sufficiently to evaluate. Nine under-evidenced cases cannot report PASS. Five FAIL cases require impact-based triage, never relabeled just because CI finished.

### 14.4. Stop Conditions and Exceptions

- Block merges/releases on **confirmed** authorization bypasses per release policy.
- For under-evidenced findings, log owners, assumptions, and verification plans.
- Never "fix" defects solely by hiding UI buttons.
- Never apply repo-wide suppressions just to make pipelines green.
- Never fire POST/PATCH/DELETE against production or out-of-scope data.
- On sustained 429/5xx or lost sessions, throttle/stop and mark affected cases blocked.
- Archive commit, tool/rule versions, gateway configs, fixtures, and secret-redacted evidence.

## 15. Lab Exercise: Is the Report Approval API Protected?

**Context:** A staging Spring app renders the Approve button only for MANAGER. The team holds test accounts MEMBER_A, MEMBER_B, MANAGER_T1, MANAGER_T2, and ADMIN_T1. Synthetic fixtures include MEMBER_A's RPT-A in T1 (`SUBMITTED`), RPT-B in T1 (`DRAFT`), and RPT-C in T2 (`SUBMITTED`). Only GETs run directly; POST approve uses isolated integration tests with rollback.

### Task A — Read Frontend and Backend

~~~javascript
{user.role === "MANAGER" &&
  <button onClick={() => approve(report.id)}>Approve</button>}
~~~

~~~java
@PostMapping("/api/reports/{id}/approve")
void approve(@PathVariable UUID id) {
    reportService.approve(id);
}
~~~

State what the UI proved, what it did not prove, and which components must be inspected next: `SecurityFilterChain`, method security, approval service, repository, gateway, or policy engine.

### Task B — Design the Permission Matrix

Create at least eight cases covering:

1. ANON and MEMBER lack approval permissions.
2. MANAGER_T1 may approve RPT-A if policy allows.
3. MANAGER_T1 cannot approve tenant T2's RPT-C.
4. MANAGER_T2 cannot approve tenant T1's RPT-A.
5. `DRAFT` RPT-B cannot be approved.
6. Submitters cannot self-approve if forbidden by policy.
7. GET view and POST approve tested separately.
8. ADMIN privileges follow actual policy rather than assuming omnipotence.

Each case must include **principal, method/route, report ID, tenant, pre-state, expectation, actual evidence, and cleanup**.

### Task C — Interpreting a 202 Response

MEMBER_A sees no Approve button, yet an integration test under MEMBER_A sends POST approve and receives **202 Accepted**. Is that enough to confirm BFLA? Verify session, whether a job was created/ran, whether RPT-A state changed, and MEMBER_A's actual permissions.

### Task D — Triaging Cross-Tenant BOLA

MANAGER_T1 can view T2's RPT-C. Verify sharing policies, object tenant, identity, and root cause (service, repository, or cache). Why won't hiding a UI button fix this?

### Task E — Propose Remediation

Design (1) route or method role guard, (2) team/tenant/owner/state checks in service/repository, and (3) state re-verification on update. Propose positive cases ensuring legitimate MANAGERs aren't broken and negative cases on every permission boundary.

### Task F — Calculate Coverage

A 32-case matrix yields 20 PASS, 4 FAIL, 5 BLOCKED_SCOPE, and 3 NOT_RUN. Calculate the evaluable case count and percentage; explain why the remaining cases cannot count as safe.

### Solution Hints

1. **A:** UI controls display only, proving nothing about backend enforcement; inspect filters, services, and live execution paths.
2. **B:** Pair valid role/tenant/group/state cases with failing single-condition cases; run POST strictly in isolated integration sandboxes.
3. **C:** 202 indicates acceptance in some form. If MEMBER actually triggered the action against policy, it is a BFLA candidate; check final effects.
4. **D:** Potential BOLA/cross-tenant flaw absent valid sharing grants; require permission and fixture evidence, not just status.
5. **E:** Function guard at route, object/state guards at service, tenant/owner-scoped queries; backed by positive and negative tests.
6. **F:** Evaluable = 20 + 4 = **24/32 = 75%**; the eight BLOCKED/NOT_RUN cases lack sufficient evidence and are never PASS.

**Passing criteria:** Never use hidden buttons as permission evidence; test across roles, tenants, objects, methods, states, and side effects; accurately classify negative/positive and blocked cases.

## 16. API Authorization Verification Checklist

- [ ] Explicit policy defined for every route, HTTP method, and action.
- [ ] Separated authentication, function-level, object-level, tenant, and property authorization.
- [ ] Never treated hidden buttons, disabled controls, or frontend route guards as API protection.
- [ ] Provisioned owner, tenant, team, state, and sharing fixtures.
- [ ] Covered same-role cross-owner, cross-role, and cross-tenant cases.
- [ ] Tested GET vs POST/PATCH/DELETE boundaries.
- [ ] Verified actual principal, role, and token/session before requests.
- [ ] Never trusted client-declared `role`, `ownerId`, `tenantId`, or `isAdmin`.
- [ ] Inspected redirects, Content-Type, body, caches, CSRF, and gateways/WAFs as needed.
- [ ] Verified **actual side effects**, not merely HTTP status codes.
- [ ] Reviewed `SecurityFilterChain`, method security, services, and repositories.
- [ ] Checked resource state and team/owner relationships at action time.
- [ ] Never executed mutating actions on real data or out of scope.
- [ ] Used SAST to narrow scope; DAST/integration tests to verify policy.
- [ ] Classified PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN with evidence and owners.
- [ ] Archived commit, tool/rule versions, gateway configs, matrices, and coverage.
- [ ] Masked tokens, cookies, and PII while securing CI logs/artifacts.

## Summary

**Hiding UI buttons is a presentation choice, not an API authorization decision.** Proper testing directly verifies backend behavior across **approved synthetic principals and objects**, comparing methods, roles, tenants, owners, states, and actual outcomes. Route guards protect coarse functions, whereas BOLA and property permissions usually belong in services/repositories holding resource context. OWASP ZAP provides runtime HTTP evidence while Semgrep and CodeQL pinpoint code paths needing review; no tool infers every business rule automatically. In CI/CD, matrices containing positive/negative cases and transparent blocked states uncover both **broken function access** and **broken object access**, instead of mistaking a hidden button or a zero-alert scan for sound security.
