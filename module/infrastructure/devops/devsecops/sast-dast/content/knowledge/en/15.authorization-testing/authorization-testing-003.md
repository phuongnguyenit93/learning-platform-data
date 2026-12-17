# Testing Vertical Privilege Escalation Between Regular and Administrative Roles

## Lesson Objectives

In many applications, regular users can view their own information, while administrators can generate sensitive reports, modify configurations, grant permissions, or manage accounts. If **a regular account can invoke functionality intended only for administrators**, the application may suffer from **vertical privilege escalation**. This is an access control defect: an authenticated identity performs an operation exceeding the privileges the system intends to grant it.

This lesson belongs to the **Authorization Testing** chapter in the **DEVSECOPS_SAST_DAST** module. You will practice behavioral testing using **DAST with OWASP ZAP**, reading and verifying results, while also learning to use **SAST with Semgrep/CodeQL** to review authorization checks in code, handle false positives, and integrate tests into CI/CD. All active testing scenarios are described for **applications, accounts, and test data owned by or explicitly authorized for the team**.

After this lesson, you can:

- Explain the differences between **authentication**, **authorization**, vertical privilege escalation, and horizontal privilege escalation.
- Build a functional matrix across **regular roles, administrative roles, and granular permissions**.
- Test permissions on actual requests rather than relying on hidden menus in the UI.
- Verify denial across **APIs, services, background jobs, and data-mutating operations**, rather than relying solely on HTTP status codes.
- Detect gaps caused by HTTP methods, multi-step flows, APIs diverging from UIs, or role changes.
- Interpret ZAP/API test evidence, distinguishing true findings from authentication misconfigurations or false positives.
- Apply **deny by default, least privilege, server-side authorization checks**, and regression testing in CI/CD.

## 1. What Is Vertical Privilege Escalation?

**Vertical privilege escalation** occurs when a lower-privileged principal performs an action reserved for a higher-privileged principal—for example, a regular user creating an administrator account or exporting system-wide reports. This **does not require** the tester to compromise an administrator's password. If an API allows a privileged operation without proper permission checks, simply calling that API with a regular user's session is enough to warrant investigation.

Distinguishing closely related concepts:

| Concept | Example | Question to Verify |
| --- | --- | --- |
| **Authentication** | API verifies token belongs to user-a | Who is user-a? Is the token still valid? |
| **Authorization** | User-a only holds profile:read permission | Is user-a allowed to perform this action on this resource? |
| **Vertical privilege escalation** | User-a invokes an admin-only operation | Is a role or permission boundary violated? |
| **Horizontal privilege escalation** | User-a reads user-b's private order | Is object ownership violated between two peer principals? |
| **BFLA — Broken Function Level Authorization** | /admin/reports API skips permission check before executing | Is a privileged function exposed to an under-privileged principal? |
| **BOLA — Broken Object Level Authorization** | API checks login but skips orderId owner check | Is the principal authorized for that **specific object**? |

**BFLA** is a helpful API security classification; vertical privilege escalation often manifests as BFLA, though not every access flaw fits a single label. One request can simultaneously lack **function-level** and **object-level** checks.

### Visual Example

~~~mermaid
flowchart LR
    U["Regular user: profile:read"] --> UI["UI hides Admin button"]
    U --> API["API /api/admin/reports/jobs"]
    A["Admin: report:generate"] --> API
    API --> C{"Server checks operation permission?"}
    C -->|No| BAD["Privileged job created: escalation risk"]
    C -->|Yes| OK["Only appropriately authorized principal executes"]
~~~

Hiding an administrative button on the frontend **is not an authorization mechanism**. Clients may be browsers, mobile apps, API tools, or other services; the API must enforce server-side policy across every execution path.

## 2. Think in Granular Permissions, Not Just Role Names

Applications may use roles like USER, SUPPORT, ADMIN, SUPER_ADMIN, or granular permissions like report:read, report:generate, user:role:update. When testing, avoid assuming **every admin can do everything** or that all non-admins are identical.

Example hypothetical policy:

| Function/API | Regular USER | SUPPORT | ADMIN |
| --- | --- | --- | --- |
| GET /api/me | Allow | Allow | Allow |
| GET /api/orders/mine | Allow | Allow for own orders | Allow for own orders |
| GET /api/admin/reports | Deny | Allow if holding report:read | Allow if holding report:read |
| POST /api/admin/reports/jobs | Deny | Deny | Allow if holding report:generate |
| PATCH /api/admin/users/{id}/roles | Deny | Deny | Only principals with user:role:update and extra conditions |
| DELETE /api/admin/audit-logs/{id} | Deny | Deny | May still be forbidden; per business policy |

This matrix is an example. In a real system, the **source of truth** must be the permission specification agreed upon by product owners, security teams, and service owners—not what a tester guesses from URL names.

### Distinguishing Roles from Permissions

- **Role** is a convenient grouping of privileges, e.g., ADMIN.
- **Permission/authority/scope** describes an allowed action, e.g., report:generate.
- **Resource ownership** describes access to a specific object, e.g., an order in tenant A.
- **Context** may include environment, resource state, business approval, and tenant.

A system may use RBAC, ABAC, or a hybrid. Tests must follow policy: a user legitimately granted a specific permission should not be reported as privilege escalation merely because their role name is not ADMIN.

## 3. Conditions for a Valid Test

To conclude that a regular account can execute an administrative task, you must prove:

1. **The lower-privileged principal is properly authenticated.** The request actually uses the regular user's token or cookie, not a leftover admin credential in a proxy.
2. **The function is genuinely privileged.** Policy explicitly states the action requires a permission/role the user lacks.
3. **The request hits the right endpoint and deployment.** No confusion over staging host, gateway, route, or method.
4. **The operation actually executed.** An outcome or state change proves the server processed the business logic rather than returning an HTML shell.
5. **No extra permission was legitimately granted.** Check scopes, tenants, delegations, feature flags, and permission effective times.
6. **Evidence was collected safely.** Use test accounts, synthetic data, and approved actions to avoid external impact.

### Two Opposite Evaluation Errors

- **False positive:** scanner sees 200 OK at /admin, yet the response is merely an SPA shell or login page; no admin content or privileged action occurred.
- **False negative:** scanner tests only GET /admin with a regular account and receives 403, while a separate POST API or background job path lacking permission checks remains untested.

Thus, **coverage by operation (method + route) and real permissions** matters more than raw URL count.

## 4. Preparing the Environment and Test Accounts

DAST interacts with a running application. For authorization testing, you need at least **two test principals** to compare the same operation:

| Test Identity | Assumed Permissions | Purpose |
| --- | --- | --- |
| anonymous | Unauthenticated | Verify endpoints require authentication |
| user-test | profile:read; lacks report:generate | Verify denial of admin operations |
| admin-test | report:read, report:generate | Verify function actually works for authorized principals |
| support-test (if present) | report:read but not report:generate | Verify boundaries between adjacent permissions |

Create **synthetic** data, such as a test report, a test account, and a queued job that calls no external services. Never use production admin accounts or create/delete real users just to prove a finding.

### Preparation Steps

1. Set an allowlisted HTTPS target with approved host, port, path, and methods.
2. Record application revision, gateway config, and target API version.
3. Provision separate credentials for user-test and admin-test via a secret store.
4. Confirm user-test **holds no privileged permissions**, including inherited ones.
5. Prepare observable, cleanable sandbox data/jobs.
6. Configure RPS, concurrency, total request caps, duration, and stop conditions.
7. Establish an **admin success** baseline on low-impact operations, then run **user denied** checks.
8. Define expected outcomes per policy and pre/post data states.

### Why Is a Successful Baseline Necessary?

If admin-test also receives 404/500 due to a wrong URL or misconfiguration, user-test being denied does not prove authorization controls work. You must know the endpoint operates per contract. Still, **not every privileged action needs to be triggered for a baseline**; for sensitive actions, use a sandbox or approved mock/stub.

## 5. Vertical Authorization Test Matrix

A matrix must distinguish **principal**, **sample operation**, **expected decision**, and **state trace**:

| Test | Principal | Sample Operation | Expectation |
| --- | --- | --- | --- |
| V-01 | Anonymous | GET /api/admin/reports | Deny or redirect to auth; no report leaked |
| V-02 | USER | GET /api/admin/reports | Deny admin report read |
| V-03 | ADMIN with report:read | GET /api/admin/reports | Allow viewing fixture per policy |
| V-04 | USER | POST /api/admin/reports/jobs | Deny; **no job created** |
| V-05 | SUPPORT with report:read only | POST /api/admin/reports/jobs | Deny; no job created |
| V-06 | ADMIN with report:generate | POST /api/admin/reports/jobs | Allow creating one sandbox job if approved |
| V-07 | USER | PATCH /api/admin/users/test-02/roles | Deny; **no role changed** |
| V-08 | ADMIN lacking user:role:update | PATCH /api/admin/users/test-02/roles | Deny per permission despite admin role |
| V-09 | USER | POST workflow operation bypassing admin UI | Deny on server; no side effects |
| V-10 | Demoted USER | Retry previously permitted operation | Denied per policy effective time |

Do not treat this matrix as a request list to fire automatically at every system. **Execute only operations authorized for testing**, especially writes/deletes, role changes, and job creation. Unexecuted rows must be recorded as **not tested / excluded**.

## 6. Analyzing a Privileged Request with DAST

Suppose the staging API lets admins generate summary reports. To test safely, use a fixture job with non-sensitive data.

Valid request from admin-test:

~~~http
POST /api/admin/reports/jobs HTTP/1.1
Host: staging-console.example.test
Authorization: Bearer REDACTED_ADMIN_TEST_TOKEN
Content-Type: application/json

{"reportType":"sandbox-summary","fixtureId":"fixture-01"}
~~~

Illustrative success response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"test-job-001","status":"queued"}
~~~

Then send **the exact same method, path, and safe body** using the user-test identity:

~~~http
POST /api/admin/reports/jobs HTTP/1.1
Host: staging-console.example.test
Authorization: Bearer REDACTED_USER_TEST_TOKEN
Content-Type: application/json

{"reportType":"sandbox-summary","fixtureId":"fixture-01"}
~~~

Expected result might be:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Forbidden","status":403}
~~~

**These responses are hypothetical examples**, not captures from a real system. In apps using login redirects, unauthenticated responses may be 302 or 401; when authenticated but lacking permission, 403 is usually appropriate. Consult the **API contract** before judging.

### What to Check Beyond Status Code

- Did a new job appear in the queue/database after the user-test request?
- Did an audit log record that the business action ran?
- Were any report URLs or sensitive report data returned?
- If the response was 403, did side effects occur **before** the server rejected the request?
- If the response was 202, did the server run the task or merely accept it into a queue that rejects it later?
- When redirected or retried, did credentials change or get sent to an out-of-scope host?

**A 403 response does not prove safety if the privileged operation already executed.** Authorization must run before protected side effects; worker/job handlers must also adhere to appropriate policies.

## 7. Common Places Where Authorization Checks Are Lost

### 7.1. Hiding Functions Only in the Frontend

~~~javascript
// UI example; this condition only controls rendering.
if (currentUser.role === "ADMIN") {
  showGenerateReportButton();
}
~~~

This is a UX control, **not a security boundary**. The backend must check permissions on every operation, including requests from custom or mobile clients.

### 7.2. Protecting Only One Method or Route

For example, GET /api/admin/reports is blocked, yet POST /api/admin/reports/jobs is left unbound. Because **GET and POST are two distinct operations**, a passing GET check does not prove POST is safe.

Inventory methods per route, including framework-supported variants. Do not invoke unapproved write/delete methods. Also understand API versions, route aliases, and gateway rules.

### 7.3. Checking Only in the Controller, Forgetting Services/Workers

A controller may check roles before calling ReportService. Yet that same service may be called from:

- An older API version endpoint missing the annotation.
- A GraphQL mutation.
- A job scheduler or message queue handler.
- An internal tool reusing the service.
- An alternate call path bypassing the HTTP gateway.

Therefore, enforce controls at the **execution boundary**; when a privileged action has multiple callers, checking permissions in the service or a shared policy enforcement point is vital. For async tasks, workers must carry valid authorization context or accept only authenticated/authorized jobs per trust design; never trust every queue message by default.

### 7.4. Mass Assignment and Role Modification via Request Body

~~~javascript
// Dangerous example updating user directly from client object.
await users.updateOne(
  { id: req.auth.userId },
  { $set: req.body }
);
~~~

If clients can submit `role` or `permissions` fields unchecked by the server, a profile update can escalate privileges. This is **unintended privilege assignment** via a write operation, even without calling an /admin endpoint. Allowlist permitted profile fields and separate role-change flows with dedicated checks, approvals, and auditing.

### 7.5. Permissions Changed While Old Tokens/Sessions Persist

When a user is demoted or has privileges revoked, old sessions/JWTs may still carry previously valid claims. Whether changes take effect immediately or after TTL must be defined in policy. Check:

- When permissions change at the source of truth.
- TTL/token revocation or server-side permission lookup mechanisms.
- Policy caches and invalidation behavior.
- In-flight requests or already-queued jobs.

Do not immediately declare a flaw solely because a token remains valid briefly if that behavior is intentional and its risk is accepted. Still, verify **actual behavior matches business and security requirements**.

### 7.6. Other Protocols: GraphQL and RPC APIs

A GraphQL application may share POST /graphql for normal queries and privileged mutations. Testing only URL/method misses permissions on individual operations/fields. For RPC or batch APIs, verify the **logical function inside the request**, not just the HTTP endpoint.

## 8. Spring Code Example: Protecting Admin Functions Server-Side

The examples below illustrate a Java/Spring application. They assume Spring Security is in use and tokens/sessions are properly authenticated. Snippets are abbreviated to highlight authorization boundaries; classes, imports, and wiring must be completed per project.

### 8.1. Vulnerable Snippet

~~~java
@RestController
class AdminReportController {
    private final ReportService reportService;

    AdminReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @PostMapping("/api/admin/reports/jobs")
    @ResponseStatus(HttpStatus.ACCEPTED)
    void generate(@RequestBody ReportRequest request) {
        // Risk if both security layer and service lack permission checks.
        reportService.schedule(request);
    }
}
~~~

Having **admin** in the URL path does not make Spring automatically reject regular roles. If config only requires **authenticated()** across all endpoints, any logged-in regular user can call a function hidden by the UI.

### 8.2. Protecting the Operation at the HTTP Boundary

~~~java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.POST, "/api/admin/reports/jobs"
            ).hasAuthority("report:generate")
            .requestMatchers("/api/admin/**").hasAuthority("admin:access")
            .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
            .anyRequest().denyAll()
        );

        return http.build();
    }
}
~~~

**Meaning:**

- A POST request to the job-creation path requires the **report:generate** authority.
- Other admin routes require **admin:access** per the example policy.
- GET /api/me requires login; undeclared routes are denied under **deny by default**. When adding new APIs, you must explicitly define operation permissions.
- Filters enforce auth/permission server-side before the controller creates a job.

In Spring Security, **hasAuthority("report:generate")** matches the exact authority name; **hasRole("ADMIN")** typically uses the `ROLE_` prefix depending on configuration. Know how principals/JWT claims map to GrantedAuthority. Granting overly broad default authorities or mis-mapping claims causes test results to diverge from policy.

This snippet **does not include full authentication, CSRF, CORS, session, or error-handling setup**. For cookie-session apps, never disable CSRF blindly. For bearer-token APIs, configuration must align with the organization's threat model and architecture.

### 8.3. Service-Layer Protection and Avoiding Proxy Bypass

~~~java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('report:generate')")
    public void schedule(ReportRequest request) {
        // Validate business input and enqueue test job.
        // Actual implementation omitted.
    }
}
~~~

When **@EnableMethodSecurity** is enabled and the method is invoked through the corresponding Spring bean/proxy, the annotation protects service calls across multiple controllers. **Watch out for self-invocation** (one method on the same object directly calling another) and non-proxied invocations that bypass proxy-based method interceptors. Never rely blindly on annotations if call paths or architecture do not guarantee interception.

**Defense in depth:** enforce at the HTTP boundary for early denial; enforce at the service/policy layer when multiple callers exist; check **specific object/tenant** permissions when acting on resources; and log audits without leaking credentials.

### Never Check Permissions Using Client-Supplied Data Alone

A body such as:

~~~json
{"reportType":"sandbox-summary","role":"ADMIN"}
~~~

does not make the caller an admin. The server must never accept client-declared roles, scopes, or tenants from untrusted bodies/headers to grant access. Rely strictly on authenticated identities and server-managed policies.

## 9. Authorization Testing with OWASP ZAP

ZAP can act as a proxy to record valid admin-test and user-test requests and help observe response differences. For this topic, **controlled matrix-based authorization testing** is generally more valuable than running a generic active scan without principal differentiation.

### Recommended Workflow

1. Create a **context** containing only approved staging hosts/paths/methods.
2. Prepare two isolated sessions (user-test and admin-test) with sandbox data.
3. Record a **successful admin-test** request on an approved operation.
4. Replay the same operation with **user-test credentials** via a client or separate authenticated workflow.
5. Inspect the actual HTTP request in History: right host, method, body, cookie/token, and role?
6. Compare status, body, and job/database/audit state.
7. Map outcomes to operation permission requirements, not merely `/admin` naming.
8. Export evidence with Authorization/Cookie masked and document the rationale.

If using ZAP's Access Control Testing add-on or features, verify compatibility and configuration in your running version. A report with zero findings does not prove comprehensive testing across **every role × operation × resource**.

### Common ZAP Configuration Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using admin credentials for all requests | Even negative tests run as admin | Separate contexts/users or runs; verify actual headers/cookies |
| user-test token expired | Requests hit login/401 instead of authorization check | Run auth smoke checks and verify session state first |
| UI route returns 200 for all paths | Mistaking index.html for admin access | Check API data and actual side effects |
| POST blocked by CSRF | 403 is not from role check | Supply valid CSRF token when contract requires; check logs |
| Redirect to out-of-scope IdP | Risk of credential leakage/out-of-scope testing | Do not follow or probe unapproved destinations |
| Running active scan on role-change operations | Alters accounts, permissions, or real data | Use sandbox/fixtures only; exclude risky ops without plan |
| Scanning one role and extrapolating to others | Misses privilege escalation | Use role/permission matrix with distinct evidence |

**Never use a forged header claiming to be admin as a substitute for an authenticated identity.** A header like `X-Role` is meaningful only if the architecture has a trusted component authorized to set and protect that boundary. Test accounts must hold real server-verified roles.

## 10. Distinguishing HTTP Status from Actual Permissions

| Status/Behavior | Initial Interpretation | Evidence Required |
| --- | --- | --- |
| 200 OK | Server returned content | Is it genuine admin data, or just HTML/login? |
| 201/202 | Create/enqueue may have succeeded | Does a real record or job exist in the sandbox? |
| 204 No Content | No body, typically signals success | Did an unauthorized state change occur? |
| 302/303 | Redirect | Is target login, error page, or admin page? |
| 401 Unauthorized | Unauthenticated or invalid credentials | Are token/cookie valid for the session and unexpired? |
| 403 Forbidden | Request denied | Due to missing permission, CSRF, WAF, or gateway? Any side effects? |
| 404 Not Found | Not found / hiding resource | Could be resource-hiding policy; check permissions and contract |
| 405 Method Not Allowed | Method rejected at some layer | Do not extrapolate that other methods are properly controlled |
| 429 Too Many Requests | Hit quota/rate limit | Stop or throttle; do not count as completed authz check |
| 5xx | Server or gateway error | Investigate on staging; do not report as privilege escalation |

**HTTP 403 is insufficient to mark PASS** if a job was created, a role changed, or sensitive data was written to responses/logs before denial. Conversely, a 200 response containing "permission denied" that performs no action is not automatically privilege escalation; evaluate against the API contract.

## 11. Escalation Paths to Include in Your Checklist

### 11.1. Direct Access to Admin Functions

UI links are hidden, yet the API endpoint lacks controls. Test the **actual operation** with an authenticated user-test account instead of trusting HTML menus.

### 11.2. Missing Policy on Method or Route Aliases

The same business action may exist across `/v1`, `/v2`, or legacy routes. Reconcile inventories and routers to avoid missing variants. Also test GET/POST/PATCH per contract; do not send destructive methods without approval.

### 11.3. Functions Exposed via Alternate APIs

The frontend blocks users in the web UI, yet a mobile API or GraphQL mutation reaches the service. Inventory logical operations and non-UI callers.

### 11.4. Changing Roles or Scopes via Profile Updates

A profile edit endpoint accepts arbitrary objects or performs mass assignment. Verify the server accepts only **permitted fields**, preventing clients from elevating role, scope, or tenant.

### 11.5. Authorization on Background Jobs

An enqueue API may check roles, while a worker consuming messages from another channel may not verify the requester. Check job processing policy: who may enqueue, what data/scope is allowed, and how audits and revocations behave.

### 11.6. Role Changes Between Two Steps

An admin task requires approval before completion. If permissions are checked only at initiation, a demoted user or skipped approval step could still complete the action improperly. Re-check permissions at the **decision step** per business rules.

### 11.7. Legitimate Permissions That Are Overly Broad

A support role might hold `report:generate` in default configuration when only `report:read` is needed. DAST shows the action is permitted, yet whether it is a flaw depends on **approved permission policy**. Auditing policies against actually granted permissions is essential.

## 12. Where Does SAST Find Missing Authorization Checks?

**Semgrep** can use internal patterns/rules to find `/admin` endpoints missing proper annotations, places binding roles from request bodies, or overly broad update operations. **CodeQL** can trace data and calls across controllers, services, repositories, or security models given suitable queries and libraries.

However, **missing an annotation does not automatically mean missing authorization**: controls may live in SecurityFilterChain, a gateway, or another policy enforcement point. Conversely, having an annotation is insufficient if calls bypass proxies or skip object-level checks.

### Suggestive Semgrep Rule

The following rule merely **flags code setting a role from request data** for review; it does not confirm privilege escalation:

~~~yaml
rules:
  - id: demo.java.role-setter-from-request
    languages: [java]
    severity: WARNING
    message: >-
      Detected role set from request data.
      Verify data source, permission to change roles,
      and approval workflow before updating the account.
    pattern: $USER.setRole($REQUEST.getParameter(...))
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-862: Missing Authorization"
~~~

**Limitations:** this illustrative rule matches only explicit setters paired with `getParameter`; it misses DTO binding, repository updates, alternate setters, or well-protected test code. Test rules and verify Semgrep version compatibility before enforcing in gates.

### Triaging an Authorization SAST Finding

1. Verify repository, commit, method, and deployed endpoint.
2. Identify the **principal** trusted by the server and permissions required for the operation.
3. Inspect filter/gateway config, annotations, service checks, and alternate callers.
4. Check for client-supplied role/scope/tenant inputs or overly broad defaults.
5. Verify behavior via integration tests/DAST with user-test and admin-test.
6. If fixed, add unit/integration tests ensuring regular users are denied and admins permitted per policy.

## 13. Automated Testing with Spring Security

In Java/Spring, maintain tests for **both allowed and denied cases**. Conceptual example for a report-job creation endpoint:

~~~java
// Illustrative JUnit 5 + Spring Security Test + MockMvc example.
// Assumes MockMvc is configured with the security filter chain,
// ReportService exists, and fixtures cause no external impact.

@Test
@WithMockUser(username = "user-test", authorities = {"profile:read"})
void regularUserCannotGenerateAdminReport() throws Exception {
    mockMvc.perform(post("/api/admin/reports/jobs")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reportType\":\"sandbox-summary\",\"fixtureId\":\"fixture-01\"}"))
        .andExpect(status().isForbidden());

    // Add assertions in service/repository/queue tests:
    // job count does not increase and no privileged action runs.
}

@Test
@WithMockUser(username = "admin-test", authorities = {"report:generate"})
void authorizedAdminCanGenerateSandboxReport() throws Exception {
    mockMvc.perform(post("/api/admin/reports/jobs")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reportType\":\"sandbox-summary\",\"fixtureId\":\"fixture-01\"}"))
        .andExpect(status().isAccepted());
}
~~~

These tests **illustrate the concept only**; real execution requires project imports, MockMvc configuration, beans, security setup, and fixtures. For JWT/OAuth APIs, **@WithMockUser does not prove real JWT claim mapping works**; add integration tests matching the resource server's actual token flow. If the API omits CSRF tokens per reviewed architecture, adjust tests accordingly—never disable CSRF globally just to make tests pass.

### What Else to Verify Beyond Status?

- Service is **not invoked** or no job is created when principal lacks permissions.
- No roles, data, or resources belonging to other accounts are altered.
- Audit logs record only appropriate details without exposing tokens/secrets.
- Authorized admin executes **only** the intended function on approved fixtures.
- Revoked or altered permissions yield results matching effective policy.
- Whenever new routes/operations are added, update the matrix tests before release.

## 14. Triaging a Privilege Escalation Alert

Suppose testing observes:

~~~text
Environment     : isolated staging
Revision        : sample-deploy-sha
Principal       : user-test, authorities=[profile:read]
Operation       : POST /api/admin/reports/jobs
Expected        : forbidden, no job created
Observed        : HTTP 202; job test-job-002 appears in sandbox queue
Security claim  : possible vertical privilege escalation
Evidence        : sanitized request/response + queue audit reference
~~~

This is an **illustrative record**. Verification steps:

| Step | What to Confirm | Key Question |
| --- | --- | --- |
| 1 | Deployment/route | Did the request reach the intended backend and revision? |
| 2 | Actual principal | Were user-test headers/cookies accidentally replaced with admin-test? |
| 3 | Policy | Is user-test barred from report:generate per current spec? |
| 4 | Response | Does 202 correspond to the actual request and job? |
| 5 | Side effect | Was the queue/DB job created by this exact request? |
| 6 | Service/gateway | Where is policy enforced; did a call path skip a layer? |
| 7 | Impact | Can an attacker read data, run tasks, or alter config with higher privileges? |
| 8 | Retest | After fix, is user denied **and** no job created; does admin test still work? |

### Triage Verdicts

| Verdict | Example |
| --- | --- |
| **True positive** | Regular user lacking permission verified to create an admin job |
| **False positive** | ZAP auto-applied an admin token on a request labeled user-test |
| **Needs information** | Missing evidence of real role or whether job was actually created |
| **Duplicate** | API test and ZAP both report the same missing service authorization |
| **Risk accepted** | Verified risk formally accepted with time limit by authorized owner; never auto-closed due to difficulty of exploitation |

**Low accessibility does not make a finding a false positive.** An admin function reachable only by internal employees remains a real defect if regular roles can execute admin privileges. Remediation priority depends on reachability, impact, data sensitivity, and compensating controls.

## 15. Case Study: Admin Reports and Role Editing

A staging app defines:

- USER: views own personal info and orders.
- SUPPORT: views summary reports via report:read permission.
- ADMIN: creates report jobs if holding report:generate.
- SECURITY_ADMIN: sole principal allowed to change user roles via user:role:update.

During testing:

~~~text
T1  USER      GET  /api/me                        -> 200
T2  USER      GET  /api/admin/reports             -> 403
T3  SUPPORT   GET  /api/admin/reports             -> 200
T4  USER      POST /api/admin/reports/jobs        -> 202
T5  ADMIN     POST /api/admin/reports/jobs        -> 202
T6  ADMIN     PATCH /api/admin/users/test/roles   -> 403
T7  USER      PATCH /api/me  {role:"ADMIN"}       -> 200
~~~

Assume all requests use test credentials for the exact stated principal, and actions run on sandbox fixtures.

**Question 1:** Which result is most suspicious for vertical privilege escalation?

**Hint:** T4, because USER lacks report:generate yet the endpoint appears to accept job creation. Still, verify whether a job was truly enqueued; 202 could be a generic response.

**Question 2:** Why are T2 and T3 not contradictory?

**Hint:** SUPPORT holds report:read and can view reports, whereas USER does not. Policy is permission-based, not based solely on the `/admin` path name.

**Question 3:** Is T6 a bug or intended behavior?

**Hint:** If only SECURITY_ADMIN may alter roles, ADMIN receiving 403 is correct; never assume ADMIN means omnipotent.

**Question 4:** Does T7 prove USER promoted itself to ADMIN?

**Hint:** Not yet. Inspect the response body, persisted role, post-request privileges, and audit logs. If `role` was ignored and only profile fields updated, 200 does not prove escalation. If the persisted role became ADMIN against policy, it is a critical bug to fix immediately.

**Question 5:** Most important regression tests after fixing?

**Hint:** USER cannot create admin jobs and produces zero side effects; ADMIN with report:generate still creates sandbox jobs; profile update cannot modify roles; SECURITY_ADMIN updates roles via the approved flow with audits and verification.

### Rebuilding the Expected vs Observed Matrix

| Test | Expectation | Hypothetical Observation | Initial Verdict |
| --- | --- | --- | --- |
| T1 | USER views self | 200 | Likely valid |
| T2 | USER denied reports | 403 | Likely valid |
| T3 | SUPPORT with report:read views reports | 200 | Likely valid if content matches scope |
| T4 | USER cannot create report job | 202 | **Check side effects**, suspected defect |
| T5 | ADMIN with report:generate creates job | 202 | Likely valid on fixture |
| T6 | ADMIN lacks user:role:update | 403 | Likely valid |
| T7 | USER cannot change role | 200 | **Verify whether role changed** |

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating hidden admin buttons as security | Regular users call APIs directly | Enforce server-side authorization |
| Checking authentication only | Any logged-in account acts as admin | Check permissions, roles, resources, and context |
| Scanning only GET /admin | Misses privileged POST/PATCH/GraphQL/batch operations | Inventory methods + routes + operations |
| Testing as user while proxy attaches admin token | False positives or missed defects | Isolate credentials, verify live requests |
| Treating HTTP 403 as sufficient protection | Job still enqueued or DB altered | Verify side effects and resource state |
| Treating HTTP 200 as confirmed escalation | Returned SPA shell, login page, or error message | Inspect content and business outcome |
| Ignoring CSRF or WAF during triage | Confusing blocking layer with authorization | Inspect logs/routing and use valid requests |
| Using role ADMIN as sole condition | Over-broad access or missing object checks | Apply permissions/ABAC and least privilege |
| Adding @PreAuthorize where calls bypass proxy | Method-level check skipped | Verify call paths/interceptors and integration tests |
| Accepting role in body/profile updates | Mass assignment escalates privileges | Allowlist fields and enforce role-change workflows |
| Fixing only the reported endpoint | Same service remains open via another caller | Find all callers and enforce at service/policy layer |
| Active testing role changes on real data | Corrupts accounts and operational security | Dedicated sandbox, fixtures, scope, and approval |

## 17. Testing and Handoff Checklist

**Scope and Data**

- [ ] Target, methods, roles, tenants, and permitted functions approved.
- [ ] Synthetic USER/ADMIN/SUPPORT test accounts used; zero production credentials.
- [ ] Dedicated fixtures, side-effect verification, and cleanup mechanisms in place.
- [ ] Rate, concurrency, total requests, duration, and stop conditions bounded.

**Authorization Testing**

- [ ] Role/permission matrix agreed upon with service owner.
- [ ] Admin success baseline and user denied cases executed for approved operations.
- [ ] Verified exact credentials per request and matching deployment revision.
- [ ] Covered relevant methods, routes, API versions, and async/GraphQL flows.
- [ ] Checked controls across frontend, gateway, controller, service, and workers as needed.
- [ ] Verified responses, data, jobs/DB, and audits—not just HTTP status codes.
- [ ] Tested role revocation/change cases and requests embedding role/permission in bodies.

**Reporting and CI/CD**

- [ ] Findings include tool/rule version, revision, actual role, operation, and expected policy.
- [ ] Token-redacted request/response evidence and pre/post state captured.
- [ ] Distinguished true positives, false positives, duplicates, and needs information.
- [ ] Regression tests confirm denial for regular users and success for authorized principals.
- [ ] Assigned owner, priority, SLA, and release-blocking decision per policy.
- [ ] Scans with auth errors or missing role/coverage are never marked PASS.

## 18. Integrating Vertical Authorization Testing into CI/CD

~~~mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: Semgrep + CodeQL"]
    B --> C["Unit and integration authz tests"]
    C --> D["Build / deploy isolated staging"]
    D --> E["Prepare roles, tokens, and fixtures"]
    E --> F["Auth smoke: correct principal"]
    F --> G["DAST/API matrix: USER denied, ADMIN allowed"]
    G --> H["Verify side effects + audit"]
    H --> I["Triage and policy gate"]
    I --> J["Retest after fix and cleanup"]
~~~

A mature pipeline distinguishes:

| Status | Meaning | Action |
| --- | --- | --- |
| **COMPLETED_PASS** | In-scope role-operation pairs meet expectations | Report coverage clearly; do not claim total system safety |
| **AUTHZ_VIOLATION** | Under-privileged principal verified to execute task | Block/prioritize per policy and create ticket |
| **INCONCLUSIVE** | Ambiguous response or missing side-effect evidence | Gather verification; do not close prematurely |
| **INCOMPLETE_AUTH** | Bad/expired token or mis-mapped role | Fix test profile; never treat 401/403 as PASS |
| **INCOMPLETE_COVERAGE** | Critical operation/role untested | Record gap and follow-up plan |
| **STOPPED_FOR_SAFETY** | Unexpected data mutation, scope breach, or overload | Stop per runbook; do not auto-retry |
| **FAILED_TOOL_OR_ENV** | Scanner, network, or staging failure | Separate infra failures from security outcomes |

**Example internal governance test matrix YAML** (not a native ZAP file):

~~~yaml
authorization_test_plan:
  application: demo-console
  environment: isolated-staging
  owner: console-platform
  approval: SEC-AUTHZ-EXAMPLE
  target: https://staging-console.example.test

  identities:
    user:
      credential_ref: "secret-store://test/user"
      expected_authorities: ["profile:read"]
    admin:
      credential_ref: "secret-store://test/admin"
      expected_authorities: ["report:read", "report:generate"]

  operations:
    - method: POST
      path: /api/admin/reports/jobs
      fixture: sandbox-summary
      allowed: [admin]
      denied: [user]
      denied_effects:
        jobs_created: 0
        reports_exposed: 0

  safety:
    use_synthetic_data: true
    stop_on_unexpected_write: true
    block_external_redirects: true
    max_requests_per_second: 2
    max_in_flight: 2
    redact_credentials: true

  reporting:
    record_actual_principal: true
    record_response_and_effects: true
    record_incomplete_cases: true
~~~

This policy expresses **intent**; orchestration must map details into the test runner, ZAP, secret store, and real side-effect checks. Writing `denied_effects: jobs_created: 0` alone does not verify the DB/queue automatically.

## Key Takeaways

**Vertical privilege escalation testing** verifies the boundary between **privileged functions** and **lower-privileged principals**, going beyond login checks or whether the frontend hides admin buttons. Build a **role × permission × operation** matrix, test real requests with synthetic accounts, and verify **side effects** and call paths across APIs, services, and workers. Fix server-side with explicit permission policies, deny by default, least privilege, and multi-boundary checks where appropriate. Combine SAST to locate where checks may be bypassed with DAST/API tests to verify staging behavior; make verdicts and CI/CD gate decisions strictly from **evidence, coverage, and agreed policy**.
