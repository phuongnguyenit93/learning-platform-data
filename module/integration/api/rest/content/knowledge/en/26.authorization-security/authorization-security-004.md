# Preventing Administrative Function Access via Uncontrolled Endpoints

An API can properly authenticate callers and still let ordinary users perform operations intended only for administrators. A common cause is a new endpoint, legacy endpoint, or alternate path added without a **function-level authorization** step. This is *Broken Function Level Authorization* (BFLA): the system knows who is sending the request, but fails to check whether that caller has permission to execute the requested action.

In the **INTEGRATION_API_REST** module, we design APIs around resources, URIs, HTTP methods, and data contracts. For privileged operations such as suspending accounts, approving refunds, rebuilding reports, changing configurations, or exporting sensitive data, the API contract must also include **who is allowed to call them**. Placing paths under `/admin`, hiding buttons in the UI, or requiring the caller to be logged in does not constitute a complete authorization policy.

## 1. Learning Outcomes

After this lesson, learners can:

1. Identify BFLA and distinguish it from unauthorized data object access (BOLA/IDOR).
2. Build a permission table for administrative functions, including easily overlooked endpoints such as import, export, retry, bulk actions, and internal APIs.
3. Combine HTTP filter checks with service-level checks using Spring Security, while scoping data by tenant when required.
4. Design HTTP responses, logs, and tests that prove a request is denied **before** producing side effects.

## 2. How Does the Vulnerability Arise?

Suppose a system has two endpoints for rebuilding reports:

~~~http
POST /api/v1/admin/reports/6c84.../rebuild HTTP/1.1
Authorization: Bearer <admin-token>

POST /api/v1/reports/6c84.../rebuild HTTP/1.1
Authorization: Bearer <ordinary-user-token>
~~~

The first endpoint is configured only for operations staff. The second endpoint was introduced when a mobile app needed to trigger a similar task; a developer added `@PostMapping` relying only on the rule "all remaining URLs require authentication." Ordinary users can call the second endpoint and trigger the same privileged operation. This is BFLA even though token authentication succeeds.

Another variant occurs when the function sits on a benign-looking URL:

~~~http
POST /api/v1/reports/6c84.../rebuild
POST /api/v1/jobs/72f1.../retry
DELETE /api/v1/users/104
POST /api/v1/refunds/293/approve
GET /api/v1/users/export
~~~

The keyword "admin" does not appear in the URL, yet the function carries high privilege. Therefore, **permissions bind to business actions**, not merely path structure.

| Scenario | Question to check | Risk type |
| --- | --- | --- |
| Ordinary user calls account suspension API | Does the caller have `users.suspend` permission? | BFLA (function-level privilege escalation) |
| Ops staff reads a report from another tenant | Does the caller have permission for **this specific object/tenant**? | BOLA, potentially coexisting with BFLA |
| Logged-in user calls refund approval API | Does read permission for refunds imply approval permission? | BFLA |
| `/internal/jobs/retry` exposed publicly due to gateway config | Who is allowed to invoke internal functions, regardless of network origin? | BFLA and infrastructure misconfiguration |
| UI hides "Delete all" button, manual request still works | Does the backend enforce permissions independently of the UI? | BFLA |

**Authentication** answers "who is the caller?". **Function-level authorization** answers "is this caller allowed to perform this action?". **Object-level authorization** then answers "is this caller allowed to act on this record/tenant?". A secure administrative API usually needs all three questions.

## 3. Building the Policy Before Writing Controllers

List endpoints by **action** and define the minimum permission for each action. For example:

| Endpoint and method | Meaning | Required permission | Additional constraints |
| --- | --- | --- | --- |
| `GET /api/v1/reports/{id}` | Read report | `reports.read` | Within granted tenant only |
| `POST /api/v1/reports/{id}/rebuild` | Request report rebuild | `reports.rebuild` | Report belongs to valid tenant only |
| `POST /api/v1/refunds/{id}/approve` | Approve refund | `refunds.approve` | Amount limit, separation between creator and approver if required |
| `GET /api/v1/users/export` | Export user data | `users.export` | Data scope and intended purpose |
| `POST /api/v1/jobs/{id}/retry` | Retry internal job | `ops.jobs.retry` | Right environment, right job type |
| `GET /actuator/health` | Check liveness/health | Per public health policy | Do not leak sensitive info |

In this table, permission names represent a **system-defined contract**. If the API uses OAuth 2.0 access tokens with scopes, they can be represented as the `SCOPE_reports.rebuild` authority in Spring Security. Other organizations may use RBAC or ABAC with different permission sets, but the core rule stays the same: read, modify, approval, and administrative permissions must be separated when risk levels differ.

Several design principles worth applying:

- **Deny by default:** routes without an explicit policy are not automatically accessible.
- **Least privilege:** staff who can view reports do not automatically get permission to rebuild or export them.
- **Centralized policy:** the same business action has a single authorization enforcement point, even when invoked by multiple controllers, API versions, or internal mechanisms.
- **Independent data scoping:** `reports.rebuild` permission does not automatically permit modifying reports across all tenants.
- **Privileged surface inventory:** legacy endpoints, bulk actions, imports/exports, callbacks, retries, admin consoles, actuators, and operational tools must be included in reviews.

Avoid using a single blanket `ADMIN` label for all tasks when support, finance, and operations teams hold distinct privileges. If using roles, map roles to permissions and check permissions at the action level. Organizational job titles do not necessarily equate to permissions inside a tenant.

## 4. Where Should the Execution Flow Block?

A typical administrative request passes through these steps:

~~~mermaid
flowchart TD
    A["HTTP request: POST /reports/{id}/rebuild"] --> B["Verify token, issuer, audience, expiry"]
    B --> C{"Does route have matching permission?"}
    C -- "No" --> X["401 or 403; do not invoke business logic"]
    C -- "Yes" --> D["Controller calls application service"]
    D --> E{"Does service check function permission?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Does record belong to tenant/object scope?"}
    F -- "No" --> Y["403 or 404 per policy"]
    F -- "Yes" --> G["Create job / mutate state"]
    G --> H["202 Accepted and audit log"]
~~~

Checking at the HTTP layer blocks requests early and makes the API's permission contract visible to operators. Checking in the service protects the same function when another controller, legacy endpoint, `v2` version, or internal caller reuses the service. When object permissions depend on database state, check before writing; querying by `id + tenantId` also limits cross-tenant record leaks.

Do not rely on weak conditions like "path contains `/admin`", "request comes from VPN", "header `X-Internal: true`", "parameter `isAdmin=true`", "user cannot see the button", or "already logged in". Client-sent headers and parameters are not proof of authorization. Only attributes verified and authenticated by a trusted mechanism may serve as evidence.

## 5. Applying with Java and Spring Security

The example below uses Spring Boot 3, Spring Security 6, and a stateless REST API accepting Bearer JWTs issued by a trusted authorization server. Access tokens must be verified for signature, issuer, expiration, and **audience intended for this API**. Default resource server configuration does not replace explicitly defining the application's audience/scope contract.

### 5.1. Blocking Early at the HTTP Layer

~~~java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/catalog/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/reports/*")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST, "/api/v1/reports/*/rebuild")
                    .hasAuthority("SCOPE_reports.rebuild")
                .requestMatchers("/api/v1/admin/**")
                    .hasAuthority("SCOPE_admin.access")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

This is a **minimal route table for the example**, not a complete production configuration. When adding another valid API, developers must declare its rule before `anyRequest().denyAll()`. Specific rules should precede general rules and be tested whenever paths change. `@EnableMethodSecurity` activates processing of annotations like `@PreAuthorize`.

In the example, permissions are read from verified **scopes**, using the default mapping from scope to `SCOPE_`-prefixed authorities. If the system uses custom role/permission claims, configure an appropriate `JwtAuthenticationConverter`; never assume `ROLE_ADMIN`, `ADMIN`, and `SCOPE_admin.access` are identical. Issuer/audience checks can be configured on `JwtDecoder` or validators matching the authorization server.

Disabling CSRF above is appropriate only for stateless APIs using Bearer tokens in headers, **not browser cookies sent automatically for authentication**. If web sessions rely on cookies/sessions, maintain CSRF protection for state-changing operations. When deploying multiple `SecurityFilterChain` beans, verify order and `securityMatcher` so no route falls into a looser chain unexpectedly. Actuator ports require dedicated exposure and security policies; only expose public health as explicitly needed.

### 5.2. Placing Permission Controls Directly at Business Logic

Controllers simply receive HTTP and forward requests. The service executing privileged operations is what needs long-term protection:

~~~java
@RestController
@RequestMapping("/api/v1/reports")
public class ReportAdminController {
    private final RebuildService rebuildService;

    public ReportAdminController(RebuildService rebuildService) {
        this.rebuildService = rebuildService;
    }

    @PostMapping("/{id}/rebuild")
    public ResponseEntity<Void> rebuild(@PathVariable UUID id) {
        rebuildService.requestRebuild(id);
        return ResponseEntity.accepted().build();
    }
}

@Service
public class RebuildService {
    private final ReportRepository reports;
    private final RebuildJobRepository jobs;
    private final CurrentTenant currentTenant;

    public RebuildService(ReportRepository reports,
                          RebuildJobRepository jobs,
                          CurrentTenant currentTenant) {
        this.reports = reports;
        this.jobs = jobs;
        this.currentTenant = currentTenant;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.rebuild')")
    @Transactional
    public void requestRebuild(UUID reportId) {
        // CurrentTenant retrieves tenant from verified identity/token.
        String tenantId = currentTenant.requiredTenantId();

        Report report = reports.findByIdAndTenantId(reportId, tenantId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        // Save job in DB in the same transaction; worker processes later.
        jobs.save(new RebuildJob(report.getId(), tenantId));
    }
}
~~~

`ReportRepository`, `RebuildJobRepository`, `CurrentTenant`, and entities in the snippet are application components to be implemented; the example assumes `ReportRepository` provides `findByIdAndTenantId(UUID, String)`. `CurrentTenant` must obtain the tenant from a verified principal or claim, never trusting `tenantId` taken directly from request body/query string. If the token lacks a tenant or the tenant is invalid, reject the request.

Here, `202 Accepted` reflects **acknowledging the processing request**, not that the report has finished rebuilding. If jobs must be sent to a broker outside the database, use a transactional outbox or suitable delivery guarantee to avoid returning `202` while losing the job. Background tasks must also carry valid tenant scope and operational permissions.

A key note on Spring AOP: `@PreAuthorize` relies on proxies. Calls from one method to another on the **same instance** (self-invocation), or objects instantiated with `new` instead of Spring-managed beans, can bypass proxy checks. Therefore, invoke protected services via Spring beans, test real call paths, and avoid placing the sole check on a method susceptible to unproxied internal calls. Do not assume schedulers or message consumers are safe just because they bypass HTTP; design dedicated services or policies for each caller principal type.

### 5.3. Alternate Endpoints Must Use the Same Controls

Suppose there is a legacy controller:

~~~java
@RestController
@RequestMapping("/api/v1/legacy")
class LegacyReportController {
    private final RebuildService rebuildService;

    LegacyReportController(RebuildService rebuildService) {
        this.rebuildService = rebuildService;
    }

    @PostMapping("/rebuild/{id}")
    ResponseEntity<Void> rebuildOld(@PathVariable UUID id) {
        rebuildService.requestRebuild(id);
        return ResponseEntity.accepted().build();
    }
}
~~~

If `/api/v1/legacy/rebuild/{id}` is not permitted at the HTTP layer in the example, `anyRequest().denyAll()` will reject it. If the project allows the legacy route through the filter, `@PreAuthorize` on `RebuildService` still acts as the next defense layer. When an alias is no longer needed, deprecate or remove it cleanly; avoid maintaining two diverging permission policies for the same function.

## 6. HTTP Responses and Error Contracts

Clients need to distinguish missing authentication, missing permissions, and missing resources. Returning the same code for every case breaks semantics and makes tests harder to diagnose.

| Case | Common response | Explanation |
| --- | --- | --- |
| Missing or invalid token | `401 Unauthorized` | Resource server may send `WWW-Authenticate: Bearer` |
| Valid token but missing `reports.rebuild` permission | `403 Forbidden` | Authentication alone is insufficient to act |
| Has function permission but report belongs to another tenant | `404 Not Found` or `403 Forbidden` | Choose consistently per object-existence hiding policy |
| Authorized, job successfully recorded | `202 Accepted` | Asynchronous processing; may return `Location` to job if supported |
| Wrong HTTP method on existing route | `405 Method Not Allowed` if router permits disclosing route | Do not use this error in place of authorization checks |

Example request from an insufficiently privileged user:

~~~http
POST /api/v1/reports/6c84f5b0-2dcc-49e1-9d6b-aa113b8c2d90/rebuild HTTP/1.1
Authorization: Bearer <token-with-reports.read-only>
Content-Type: application/json

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You do not have permission to perform this operation."
}
~~~

This is a bidirectional request/response example; `<token-with-reports.read-only>` is illustrative notation. RFC 9457 Problem Details can provide a consistent error structure. Avoid returning stack traces, internal policy expressions, other accounts' permission details, or system secrets. Depending on the OAuth Bearer mechanism, `403` responses may also carry `WWW-Authenticate` with `error="insufficient_scope"`; weigh how much detail should be exposed.

When the backend rejects a request, **it must not execute partial side effects before returning 403**. Permission checks must occur before DB writes, external service calls, queue publishing, account state transitions, or file exports. If an operation has multi-step effects, include transaction management, idempotency, retry policies, and corresponding authorization checks.

## 7. Process for Reviewing the Entire Administrative Surface

Vulnerabilities often hide in less visible access paths. A review should start from **potentially harmful functions** and trace backward to every way those functions can be invoked.

1. **Inventory sensitive actions:** suspend/unsuspend accounts, change permissions, modify configs, approve actions, export data, retry jobs, delete data, reindex, deploy, debug, flush caches. Do not search only for `/admin`.
2. **Locate all entry points:** `@RequestMapping`/`@PostMapping`/`@DeleteMapping`, older API versions, aliases, reverse proxy rewrites, callbacks, actuators, experimental endpoints, batch operations, and internal service entry points.
3. **Trace back to shared services:** which methods directly cause side effects? Do all controllers invoke the same protected service? Are there bypasses via self-invocation or direct repository calls?
4. **Attach explicit policies:** define permissions, objects, tenants, contextual conditions, and authorized users/groups. For high-risk operations, check separation of duties or limits on amounts, times, and environments.
5. **Cross-check deployment configuration:** gateway routes, load balancers, reverse proxies, management ports, and filter chains. Never let the network layer be the sole authorization control.
6. **Test denials and side effects:** unauthenticated user, ordinary user, properly authorized user, authorized user in wrong tenant; verify that after `403` no job, record, or event is created.
7. **Monitor in operations:** emit audit events for privileged actions and denials, keeping `requestId`, actor identity, tenant, action, resource, and outcome. Do not log raw JWTs, passwords, or sensitive data.

In Spring MVC, `RequestMappingHandlerMapping` can list actual runtime mappings to cross-check against the permission matrix and gateway config. Static annotation grep is only a starting point: routing can be generated via interfaces, config, or libraries, so runtime inspection and HTTP tests prove routes are truly protected.

Commonly missed cases:

- `GET` with side effects due to poor design; crawlers or ordinary users can trigger privileged actions. Use proper HTTP methods and function-level authorization.
- `HEAD`, `OPTIONS`, CORS preflight, method override, or path normalization/rewrites differing between proxy and backend. Never treat an allowed preflight as permission to call the actual API.
- Swagger/OpenAPI declares security schemes that the backend fails to enforce. Documentation explains the contract to clients; it does not replace runtime policy enforcement.
- Endpoints named `internal`, reachable only on corporate networks or with mTLS: evaluate both service identity and function permission. mTLS authenticates the peer at the transport layer, not all business permissions automatically.
- Checking `hasRole('ADMIN')` in a controller while another code path calls the service directly, or prefix mismatches in role/authority mapping causing inconsistent policies across versions.
- Revoked permissions while tokens remain valid. Use reasonable token lifetimes and revocation/blocking mechanisms when business rules require immediate effect.

## 8. Repeatable Security Testing

Tests must verify **both HTTP status and absence of side effects**, exercising real endpoints. In Spring, `spring-security-test` offers `jwt()` and `@WithMockUser`; combine HTTP tests with service tests to catch both filter and annotation bugs.

Minimum matrix for `POST /api/v1/reports/{id}/rebuild`:

| Test identity | Expected | Post-request invariant |
| --- | --- | --- |
| No token sent | `401` | No new job created |
| Token with `reports.read` but lacking `reports.rebuild` | `403` | No new job created |
| Token with `reports.rebuild`, report in matching tenant | `202` | Exactly one valid job created |
| Token with `reports.rebuild`, report in another tenant | `404` per example policy | No new job created |
| Authorized user calling unpermitted legacy alias endpoint | `403` via `denyAll` rule | No new job created |
| Token with invalid signature, issuer, audience, or expired | `401` | No new job created |

Example test verifying a read-only user is rejected at the HTTP filter:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationHttpIT {
    @Autowired MockMvc mvc;
    @Autowired RebuildJobRepository jobs;

    @Test
    void userWithReadScopeCannotCreateRebuildJob() throws Exception {
        UUID id = UUID.randomUUID();
        long before = jobs.count();

        mvc.perform(post("/api/v1/reports/{id}/rebuild", id)
                .with(jwt()
                    .jwt(j -> j.claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isForbidden());

        assertThat(jobs.count()).isEqualTo(before);
    }
}
~~~

The snippet assumes corresponding static imports for MockMvc, Spring Security Test, and AssertJ, plus repositories in context. Do not replace services with mocks in *every* authorization test: doing so can bypass the `@PreAuthorize` proxy and test only one defense layer. An additional test should call the real `RebuildService` bean with a principal lacking `SCOPE_reports.rebuild` and assert `AccessDeniedException`, protecting against future HTTP entry-point changes.

Important: Spring Security Test's `jwt()` creates an authentication principal for testing; it **does not verify real token signatures, issuers, or audiences**. To test those checks, add dedicated tests going through `JwtDecoder`/resource server with valid, tampered, and invalid-claim tokens, or integration tests with a test authorization server. Cross-tenant test data must include at least two tenants and two reports to prove denial stems from object policy.

In CI, add tests that detect **new administrative routes missing a policy** and test every endpoint alias. Runtime route inventories from `RequestMappingHandlerMapping`, gateway mappings, and the permission matrix are three sources to reconcile when reviewing changes.

## 9. Practice Exercises

**Exercise 1 — Spot the vulnerability.** An API uses `.anyRequest().authenticated()`. A controller has `POST /api/v1/refunds/{id}/approve` calling `refundService.approve(id)`; the frontend shows the approve button only to finance staff. Explain why an ordinary user can still approve refunds using cURL. Propose a specific permission, where to place checks in filter and service, and two negative test cases.

**Exercise 2 — Protecting alternate entry points.** The `rebuild` function currently has two routes, `/api/v1/admin/reports/{id}/rebuild` and `/api/v1/reports/{id}/rebuild`, backed by the same service. Redesign so a user with `reports.read` cannot invoke either route, and a user with `reports.rebuild` can only act on reports in the same tenant. Specify responses for three cases: missing token, missing permission, and wrong tenant. Verify no jobs are created after each denial.

**Exercise 3 — Auditing a Spring project.** Use runtime mapping lists and call trees into side-effecting services to find at least five privileged actions. Build a table `HTTP method + path → action → permission → tenant/object condition → negative test`. Add an automated test for routes without an assigned policy. Write a brief vulnerability description with before/after sample requests.

### Acceptance Criteria

A solution passes when (1) every endpoint executing the same administrative action enforces a consistent functional policy; (2) the business service cannot be invoked by an ordinary user through an alternate path; (3) object/tenant authorization runs before side effects; (4) `401`, `403`, `404`, and `202` are used intentionally; and (5) tests prove denied operations neither mutate data nor enqueue jobs.

## 10. Pull Request Review Checklist

- Every new route has a permission classification, is declared in policy, and is reflected in OpenAPI documentation.
- Legacy endpoints, internal endpoints, and alias paths have controls equivalent to primary endpoints.
- Sensitive business methods check permissions before writing data; self-invocation and non-proxied call paths have been examined.
- Function permissions and tenant/object scopes are verified independently; client-supplied parameters never grant permissions.
- Tests cover `401`, `403`, cross-tenant access, happy paths, and side-effect invariants on denial.
- Logs/audits provide traceability without containing tokens or secrets; gateway, security chain, and management endpoint configs match policy.

**Core takeaway:** an administrative function must be protected across **every path that invokes it**. A single endpoint missing authorization checks can become a privilege escalation path even when login, UI, and other admin endpoints are configured properly.
