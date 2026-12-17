# Testing Function-Level and HTTP-Method Authorization

A user may be permitted to **view an order** yet barred from **deleting an order**; a support agent may **view reports** yet be forbidden from **bulk exporting data**; a tenant A administrator may manage tenant A's resources without automatically holding system-wide admin privileges. These rules must be enforced **server-side** for every function and action, never relying on whether the UI hides a button.

Within the **Authorization Testing** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson focuses on **Broken Function Level Authorization (BFLA)**: an application allows a principal to execute a function not granted by policy, particularly when **HTTP methods, routes, handlers, or service methods** are inconsistently protected. We will design test matrices, apply them to REST APIs/Spring Security, use **ZAP** for controlled observation and testing, and connect **Semgrep/CodeQL** to inspect code paths needing review.

This knowledge complements BOLA/IDOR: **BFLA answers "who may invoke this function?"; BOLA answers "who may act on this specific object?"**. A single request can cross both boundaries; blocking one does not resolve the other.

> **Safety Goal:** Use only authorized systems/local labs/staging environments, synthetic accounts and data, and approved HTTP methods. Never use real accounts or attempt delete, payment, or sensitive export actions in non-isolated environments.

## Learning Objectives

After this lesson, you can:

1. Distinguish authentication, **function-level authorization**, **object-level authorization**, and role/scope/attribute-based authorization.
2. Build a **route × HTTP method × principal × business condition** matrix specifying which operations are allowed and denied.
3. Spot errors caused by protecting only GET, hiding buttons in UI, overly broad Spring Security matchers, authority mismatches, and missing service checks.
4. Analyze **GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS** individually along with method override, proxy rewrites, and equivalent path risks.
5. Design tests with **positive controls** and **negative controls** to distinguish 401/403/404/405/302, CSRF, and test-data errors.
6. Use **MockMvc, API tests, and ZAP** to check real behavior without out-of-scope side effects.
7. Use **Semgrep/CodeQL** findings as signals to cross-check against routes, methods, principals, and policies.
8. Record triage evidence, remediate at the right boundary, and integrate regression tests into CI/CD.

## 1. What Is BFLA and Where Does It Sit in the Request Lifecycle?

**BFLA** is an access control failure class commonly categorized as **OWASP API5:2023 Broken Function Level Authorization**. The core issue is a caller overstepping privileges to execute **a function**: invoking admin endpoints, triggering deletes, mutating states, or accessing operations intended for another role.

Examples:
- A regular buyer calls `POST /api/admin/users` even though the UI hides admin pages.
- `GET /api/orders/{id}` enforces read permissions while `DELETE /api/orders/{id}` omits delete checks.
- `POST /api/reports/export` requires only `authenticated()`, whereas exporting requires a dedicated authority.
- A controller protects one route, yet a job, message handler, or alternate service invokes the function bypassing policy.
- A gateway blocks one method while the backend accepts an equivalent operation via another route.

### 1.1. Request Flow and Control Points

```mermaid
flowchart TD
    U["Client: principal, URL, HTTP method"] --> G["Gateway / reverse proxy"]
    G --> S["Security filter chain"]
    S --> R{"Authorized to call operation?"}
    R -- "No" --> D["Deny per policy"]
    R -- "Yes" --> C["Controller / route handler"]
    C --> M["Service method"]
    M --> B{"Authorized for business action?"}
    B -- "No" --> D
    B -- "Yes" --> O{"Permitted for object/tenant/state?"}
    O -- "No" --> D
    O -- "Yes" --> DB["Repository / side effect"]
    DB --> OUT["Response DTO / event"]
```

A solid policy suite can place checks at multiple layers, provided **every call path to the same function** is covered. You do not need to duplicate every check everywhere; what matters is a **trusted policy enforcement point** executed before side effects.

### 1.2. BFLA Does Not Mean "Unauthenticated Endpoint"

| Concept | Question to Verify | Example |
| --- | --- | --- |
| **Authentication** | Which user/app is this? | Valid cookie/JWT for Alice |
| **Function-level authorization** | May Alice invoke the "export report" function? | Authority `REPORT_EXPORT` |
| **Object-level authorization (BOLA)** | May Alice export/view tenant B's report? | Tenant/object policy |
| **Field/property authorization** | May Alice change `status`, `role`, or `ownerId`? | DTO and per-field permissions |
| **Business-state authorization** | May Alice cancel an already shipped order? | `SHIPPED` state rule |
| **Code-level method security** | Which service calls are guarded? | Spring `@PreAuthorize` or permission service |

One function may simultaneously require **authority + tenant + business state**. For example, a user holding `ORDER_CANCEL` still cannot cancel a delivered order if policy forbids it.

### 1.3. Common Classification Codes

- **CWE-862 – Missing Authorization:** authorization check omitted on a protected operation.
- **CWE-863 – Incorrect Authorization:** check exists with wrong condition or improper scope.
- **CWE-284 – Improper Access Control:** broader category used when evidence for a narrower code is incomplete.
- **CWE-639 – Authorization Bypass Through User-Controlled Key:** privilege bypass via object key/ID, typically associated more with BOLA than BFLA.

CWE identifiers help group and track issues; **they do not determine severity, exploitability, or CVSS automatically**.

## 2. Distinguishing Functions from Resources and HTTP Methods

In REST APIs, the **URL** represents a resource while the **HTTP method** specifies the operation type. Yet never mechanically assume "GET is always harmless" or "POST is always admin": applications define the business semantics of each operation.

Example:

| Request | Business Function | Expected Authorization |
| --- | --- | --- |
| `GET /api/orders/A1` | View order details | `ORDER_READ` and object permission |
| `POST /api/orders` | Create order | `ORDER_CREATE` and tenant permission |
| `PATCH /api/orders/A1` | Edit address/status | `ORDER_UPDATE`, object and field permissions |
| `DELETE /api/orders/A1` | Delete/cancel order | `ORDER_DELETE` or denied per policy |
| `POST /api/orders/A1/cancel` | Execute cancel workflow | `ORDER_CANCEL`, owner and state |
| `GET /api/reports` | View summary report | `REPORT_READ` |
| `POST /api/reports/export` | Export data | `REPORT_EXPORT` and data scope |
| `POST /api/admin/users` | Create user account | `USER_ADMIN_CREATE` |

**Do not treat GET/POST/PUT/PATCH/DELETE as roles.** HTTP method is one dimension identifying the **operation**, whereas permission is the business rule binding operation and principal.

### 2.1. "Just Hiding the Button" Is Presentation Control, Not Authorization

The frontend might show the "Delete Order" button only for admin roles. Users can still issue requests via HTTP clients, test harnesses, or direct API calls. Thus:
- UI may show/hide buttons for UX.
- Server **must independently decide** permissions on every request, never trusting a browser-sent `isAdmin` flag.
- Switching routes/clients must never weaken server permissions.
- Tests must send requests from under-privileged principals **even when the UI prevents navigating to that function**.

A request never sent because the frontend withheld a button **is not** proof the server blocks it.

## 3. HTTP Methods and Testing Pitfalls

### 3.1. GET and HEAD

`GET` retrieves a resource, whereas `HEAD` requests only metadata/headers without a response body. Frameworks may automatically support HEAD for GET handlers, though exact behavior depends on framework and configuration.

**What to check:**
- Does server/gateway/framework route `HEAD` through the `GET`-associated handler?
- Do authorization checks apply across every method the route actually accepts?
- Does `HEAD` inadvertently expose sensitive metadata such as existence or size of unauthorized resources?
- Is the request blocked before the handler, or does the handler run and merely strip the body?

In Spring MVC, a `@GetMapping` handler may support HEAD via framework mapping rules. If policy matches only `HttpMethod.GET`, **test HEAD explicitly**; never assume GET security rules handle HEAD identically.

### 3.2. POST

`POST` typically submits a creation or state-changing action. Registration, account creation, report export, password reset, or order cancellation may all use POST; tie permissions to the **function**, not just the method name.

**Risk:** automated active scanners repeating POSTs can create hundreds of orders, send emails, or fire webhooks. Run strictly against synthetic data, sandboxes, and approved request caps.

### 3.3. PUT and PATCH

`PUT` generally represents replacing/writing resource state per API semantics; `PATCH` applies partial modifications. These two methods may require **different permissions** and field-level policies.

For instance, a user can edit `deliveryAddress` without being allowed to set `status="PAID"` or `ownerId`. Receiving 200 from PATCH does not prove per-field enforcement; inspect **what values actually changed** in test data.

### 3.4. DELETE

`DELETE` carries clear destructive side effects. When testing:
- Never send DELETE to real user data or production without explicit approval.
- Use recreatable/deletable test objects with a reset mechanism.
- For unauthorized requests, verify **state remains unchanged**.
- For authorized requests, execute only after agreeing on impact and rollback.

Never treat "403 on DELETE" as sound authorization if the API never supported DELETE or CSRF blocked it.

### 3.5. OPTIONS and CORS Preflight

Browsers may send `OPTIONS` before certain cross-origin requests to query CORS policy. **Permitting preflight appropriately does not mean permitting the business operation**. Ensure:
- CORS allows only valid origins, methods, and headers.
- Authorization checks the **actual request** following preflight.
- `OPTIONS` cannot act as a backdoor to admin routes.
- `Access-Control-Allow-Methods` is never confused with a list of methods protected by **server-side authorization**.

**CORS does not replace authorization.** Browser policies govern cross-origin reads/sends; the API must still verify principal and permissions itself.

### 3.6. TRACE, CONNECT, and Uncommon Methods

Less common methods may be handled by web servers/proxies/frameworks. Applications should define supported methods and reject out-of-contract ones. During review:
- Never assume the backend treats uncommon methods like GET.
- Check whether gateways/proxies rewrite methods or return different statuses than the app.
- Never fire exotic methods indiscriminately at production or out-of-scope systems.

**The goal is verifying exact policy**, not unbounded fuzzing.

## 4. Building a Function–Role Matrix Before Testing

An authorization matrix starts from **business rules**, not annotations or current server responses. Consider an order app with four principals:

- **Anonymous:** unauthenticated.
- **Buyer:** reads/creates own orders, may edit select fields depending on state.
- **Support:** reads/adjusts orders within assigned tenant.
- **System admin:** performs specific administrative tasks, not automatically every business action.

### 4.1. Role × Operation Matrix

| Operation | Anonymous | Buyer | Tenant Support | System Admin |
| --- | --- | --- | --- | --- |
| `GET /api/catalog` | Allow | Allow | Allow | Allow |
| `GET /api/orders/{id}` | Deny | Own objects only | Per support policy | Per admin policy |
| `POST /api/orders` | Deny | Allow | Per policy | Per policy |
| `PATCH /api/orders/{id}/address` | Deny | Own editable orders | Role-dependent | Per policy |
| `POST /api/orders/{id}/cancel` | Deny | Own eligible orders | Per support workflow | Per policy |
| `DELETE /api/orders/{id}` | Deny | Deny | Deny | Only if approved delete exists |
| `GET /api/reports` | Deny | Deny | If holding `REPORT_READ` | If holding `REPORT_READ` |
| `POST /api/reports/export` | Deny | Deny | Only if holding `REPORT_EXPORT` | Only if holding `REPORT_EXPORT` |
| `POST /api/admin/users` | Deny | Deny | Deny | If holding `USER_ADMIN_CREATE` |

The word "admin" must never imply unrestricted access. Even admins may be bound by **segregation of duties**, organizational scopes, or dual-control approvals.

### 4.2. Adding Data and State Dimensions

The table above is incomplete for live testing. For `PATCH /orders/{id}` also specify:
- Order owner/tenant.
- State `DRAFT`, `PAID`, `SHIPPED`.
- Editable fields.
- Principal permissions.
- CSRF and session conditions for cookie-based APIs.
- Expected response and post-operation data state.

For instance, "buyer may PATCH own order" must include **"and only fields/states allowed by policy"**.

## 5. Positive Controls and Negative Controls

**Positive control:** a valid, authorized, precondition-satisfied request must succeed. **Negative control:** the same function or context invoked by an under-privileged principal must be denied.

| Test | Principal | Request | Expected | Purpose |
| --- | --- | --- | --- | --- |
| P1 | Buyer Alice | `GET /orders/A1` | 200, exact A1 data | Prove route and session work |
| N1 | Anonymous | `GET /orders/A1` | Blocked per auth contract | Verify login requirement |
| N2 | Buyer Alice | `GET /reports` | 403 or equivalent policy | Verify reports function blocked |
| P2 | Support with `REPORT_READ` | `GET /reports` | Succeeds within scope | Prove reports exist and read right works |
| N3 | Support with `REPORT_READ` only | `POST /reports/export` | Denied, no artifact created | Prove export differs from read |
| P3 | Principal with `REPORT_EXPORT` | Export synthetic data | Succeeds with fixture | Prove operation works when permitted |
| N4 | Buyer Alice | `DELETE /orders/A1` | Denied, DB unchanged | Verify delete blocked |
| N5 | Buyer Alice | `GET /orders/B2` | Denied | Test BOLA **separately** |

**Never mark N3 "pass" merely because the endpoint returned 404** if P3 also returns 404 because the route does not exist. You must prove the functional path is supported and reachable by an authorized principal.

### 5.1. Interpreting Status Codes in Context

| HTTP Status | Possible Meaning | What Status Alone Cannot Prove |
| --- | --- | --- |
| **200/201/204** | Request processed successfully | Whether caller was authorized per policy or side effects were valid |
| **401** | Missing/invalid auth in APIs using these semantics | Whether function-level control ran |
| **403** | Denied; due to permissions, CSRF, or other policy | Whether function-level check actually enforces policy |
| **404** | Route/object absent or app intentionally hides existence | Whether function is properly authorized |
| **405** | Method unsupported on route per current handling | Whether method works via another route or override |
| **302/303** | Redirect, often to login in web apps | Whether request authenticated and reached handler |
| **500** | Server error | Whether an authorization flaw exists |

**405 Method Not Allowed** and **403 Forbidden** answer different questions. Furthermore, statuses may originate from a gateway, filter, or framework before business logic executes. Good testing examines **the entire execution path**.

## 6. Common BFLA Symptoms in REST APIs

### 6.1. Guarding Only the Read Path

Example:
- `GET /api/orders/{id}` requires `ORDER_READ`.
- `PATCH /api/orders/{id}` requires only login.
- `DELETE /api/orders/{id}` was omitted from policy and hits a default handler.

This represents **inconsistent policy across methods**. Depending on routes and filter chains, an unconfigured method might be denied or allowed; inspect the **fallback policy** and test live behavior.

### 6.2. Securing Admin URLs via Frontend Routing

The frontend hides the `/admin` menu and never calls admin APIs for buyer accounts. Yet backend `POST /api/admin/users` checks only `authenticated()` or skips authority checks. This is classic BFLA since any logged-in user can invoke admin functions.

### 6.3. Assuming "Path Name Enforces Permission"

A path like `/api/internal/reports` does not make a route internal; hosts can be mis-published or gateways mis-rewritten. Relying on path names instead of **real network/auth/authorization controls** fails.

### 6.4. Adding a New Route Without Updating Policy

A PR adds `POST /api/reports/export`, while SecurityFilterChain configures only `GET /api/reports/**`. If fallback is `authenticated()`, any logged-in user can invoke export without the proper authority.

**Solution:** update the function matrix and regression tests alongside every new route; enforce a default-deny fallback for unapproved operations.

### 6.5. Overly Broad Roles

`hasRole("USER")` identifies a broad group without separating create, approve, export, delete, or account-lock actions. When separation is needed, enforce granular authorities/permissions from verified principals along with object/tenant checks.

## 7. Spring Security: Configuring by HTTP Method and Route

This Java/Spring Security 6 example focuses on **authorization**. Classes/imports, JWT/session providers, auth errors, and other data policies must be configured in real applications; this snippet illustrates design.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            // Public data.
            .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                .permitAll()

            // Specific routes must precede broad patterns.
            .requestMatchers(HttpMethod.GET, "/api/orders/export")
                .hasAuthority("ORDER_EXPORT")
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("ORDER_READ")
            .requestMatchers(HttpMethod.HEAD, "/api/orders/**")
                .hasAuthority("ORDER_READ")

            // Separate create, update, and cancel authorities.
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("ORDER_CREATE")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                .hasAuthority("ORDER_UPDATE")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("ORDER_CANCEL")

            // Reports and admin require dedicated permissions.
            .requestMatchers(HttpMethod.GET, "/api/reports")
                .hasAuthority("REPORT_READ")
            .requestMatchers(HttpMethod.POST, "/api/reports/export")
                .hasAuthority("REPORT_EXPORT")
            .requestMatchers(HttpMethod.POST, "/api/admin/users")
                .hasAuthority("USER_ADMIN_CREATE")

            // Undeclared admin routes and operations are denied.
            .requestMatchers("/api/admin/**")
                .denyAll()
            .anyRequest()
                .denyAll()
        );

        // Authentication, CORS, CSRF, and exception handling
        // must be designed separately per application architecture.
        return http.build();
    }
}
```

### 7.1. Points Requiring Review

1. **Matcher ordering:** specific matchers like `GET /api/orders/export` must evaluate before `GET /api/orders/**`; otherwise `ORDER_READ` accidentally grants export access.
2. **Per-method rules:** `GET` and `PATCH` do not share policies automatically; declare each valid method.
3. **Fallback:** `anyRequest().denyAll()` blocks undeclared routes/methods. `authenticated()` verifies only login, insufficient for privileged actions.
4. **Unsupported paths:** omitting `DELETE` above denies it at security level; it does not imply controllers must implement DELETE.
5. **HEAD:** this illustrative policy assigns `ORDER_READ` to HEAD on orders to avoid GET/HEAD mapping gaps; still verify runtime behavior.
6. **Role vs authority:** `hasRole("ADMIN")` usually expects the `ROLE_ADMIN` prefix by default; `hasAuthority("USER_ADMIN_CREATE")` matches the literal string.
7. **Multiple filter chains:** when using `securityMatcher` and `@Order` across multiple `SecurityFilterChain`s, verify which chain actually handles the route.
8. **CORS preflight:** configure valid browser CORS; never open the entire API for `OPTIONS` as a substitute for real-request policy.
9. **Session/CSRF:** never disable CSRF unconditionally. For automatic cookies, test CSRF tokens; for stateless bearer APIs, assess against the actual threat model.
10. **Gateway/path rewrite:** if a reverse proxy rewrites paths, matchers must reflect paths seen by the security framework, not merely external URIs.

**Note:** This configuration is a general example, not a drop-in file ignoring authentication, CORS, CSRF, paths, and business rules.

## 8. Java Method Security vs HTTP Methods

The word "method" can cause confusion:

- **HTTP method:** GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS — part of the HTTP request.
- **Java/service method:** `OrderService.cancel()`, `ReportService.export()` — business functions in code.

One HTTP route can call one or more Java methods; one Java method can be invoked by **multiple routes, jobs, or message listeners**. Endpoint checks and service checks complement each other.

### 8.1. Guarding a Business Function

```java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public ReportSummary summary() {
        return loadSummary();
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] exportForCurrentScope() {
        // Object/tenant query scoping still requires separate checks.
        return createExport();
    }

    private ReportSummary loadSummary() {
        throw new UnsupportedOperationException("Example");
    }

    private byte[] createExport() {
        throw new UnsupportedOperationException("Example");
    }
}
```

When method security is enabled and calls pass through the matching interceptor, the two functions require **two distinct authorities** despite sharing the report resource.

**Never add `@PreAuthorize` and assume safety automatically.** Verify the annotation is active, the principal carries accurate authorities, the service is Spring-managed, and object/tenant scope is enforced.

### 8.2. Self-Invocation Can Bypass Interceptors

Under Spring's proxy-based AOP method security, an internal `this.exportForCurrentScope()` call from another method in the same bean can skip the proxy, leaving the annotation unenforced.

```java
@Service
class ReportFacade {

    public byte[] quickExport() {
        // If guard sits only on the inner method, internal calls
        // via `this` can bypass the method security proxy.
        return this.securedExport();
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] securedExport() {
        return new byte[0]; // Minimal example.
    }
}
```

Mitigations include placing controls at the **invoked business entrypoint**, separating beans to call through a proper Spring proxy, or calling an explicit permission service. Test inside a **Spring application context**, not simply with `new ReportFacade()`.

### 8.3. Jobs and Message Handlers Bypass HTTP Filters

If `ReportService.exportForCurrentScope()` is also called by a scheduled job, event listener, or queue consumer, controller HTTP authorization **does not run** on that path. Enforce **service identity, permissions, tenant context, and policy** for each entrypoint.

That is why BFLA can still exist **even when every HTTP route uses `authorizeHttpRequests`**.

## 9. Route Matching and Path Normalization

A recurring risk is accessing the same function via **multiple URL shapes or proxy layers**. Testing must inspect **how the gateway and framework actually interpret the live request path**.

### 9.1. Variants to Reconcile Within Scope

- Paths with/without trailing slashes per router behavior.
- Query strings and matrix/path parameters where supported by framework.
- Context paths and servlet paths.
- Reverse proxies adding or stripping `/api` prefixes.
- Versioned APIs such as `/v1/...` and `/v2/...`.
- Backwards-compatible endpoint aliases.
- Custom error/forward/include routes.
- Intentionally published management/actuator routes.

Never assume a path variant automatically bypasses security; routers/proxies may reject, normalize, or redirect it. **Conclusions must rest on actual requests, actual handlers, and actual policies**.

### 9.2. Multiple Filter Chains Easily Leave Gaps

Suppose one chain targets `/api/admin/**` and another `/api/**`. Incorrect `@Order` or `securityMatcher` values may route a request through a less restrictive chain than intended.

During triage:
1. List chains matching the route.
2. Inspect chain ordering and matchers.
3. Inspect rules inside the selected chain.
4. Verify live requests in staging.
5. Add tests proving low roles are blocked on sensitive routes.

Never rely solely on seeing `hasRole("ADMIN")` inside a `SecurityFilterChain` in source.

## 10. Method Override: A Distinct Dimension to Review

Some frameworks/middlewares support **method override**—accepting a POST and interpreting the effective method as PUT, PATCH, or DELETE via configured parameters/headers. Other systems **disable** this feature.

### 10.1. Why Care?

Suppose:
- The gateway has a rule blocking DELETE.
- The backend has middleware treating a POST as DELETE when receiving an override.
- Authorization at one layer checks the **pre-override method**, while another checks the **post-override method**.

If the two layers disagree, **policy drift** occurs. This is a configuration risk, **not proof that every system supporting overrides is vulnerable**.

### 10.2. Controlled Verification

- Verify in config/source whether overrides are enabled.
- Determine which methods can be overridden and whether restricted to POST.
- Inspect execution order across middlewares, filters, proxies, and method resolvers.
- Use **dedicated fixtures** in staging; never attempt DELETE overrides on real data.
- Compare permissions between original request and effective method.
- Remediate by enforcing **consistent authorization on the effective operation**, tightening override config, or disabling unused overrides.

**Never fire an automated override payload suite at every host** merely because documentation notes the framework supports it.

## 11. Diagnosing 401, 403, 404, 405, and CSRF

An under-privileged function test may return **403** from a missing CSRF token, or **404/405** because the route/method is unconfigured. Such outcomes do not prove sound authorization.

### 11.1. Diagnostic Flowchart

```mermaid
flowchart TD
    A["Negative test gets 401/403/404/405"] --> B{"Positive control on same operation works?"}
    B -- "No" --> C["Check route, method, auth, CSRF, fixture, gateway"]
    B -- "Yes" --> D{"Negative principal has exact identity?"}
    D -- "No" --> E["Fix session/token, role mapping"]
    D -- "Yes" --> F{"Request reached right handler/policy?"}
    F -- "Unclear" --> G["Inspect source, logs, sanitized traces"]
    F -- "Yes" --> H["Compare expected, response, and side effects"]
    H --> I["Pass / finding / inconclusive with evidence"]
```

### 11.2. CSRF Does Not Replace Function Authorization

In cookie-based apps, POST/PATCH/DELETE requests may require a CSRF token. If a buyer lacks `REPORT_EXPORT`, an export permission test needs:
1. A valid buyer session.
2. A valid CSRF token (if required by app).
3. Valid body/fixture so execution reaches the authorization check on the intended path.
4. Denial due to missing functional permission.
5. No export file or unintended events created.

**Never disable CSRF** just to make tests pass cleanly; keep CSRF tests separate from BFLA tests.

### 11.3. A "404" Can Be Intentional Policy

Some systems return 404 to avoid disclosing a function or resource's existence. That can be valid per API contract. During testing, do not force every system to return 403; instead verify:
- Right principal.
- Operation works for authorized users.
- Under-privileged users receive no data and trigger no side effects.
- No alternate path bypasses the same function.

## 12. Separating BFLA from BOLA Within the Same API

Consider `PATCH /api/orders/B2`:
- **BFLA:** may a buyer edit orders at all, or is PATCH strictly for support?
- **BOLA:** if a buyer may PATCH their own order, can Alice PATCH Bob's order B2?
- **Property authorization:** if PATCH is allowed, can Alice set `status=PAID` or only `deliveryAddress`?
- **Business state:** can a delivered order still have its address updated?

### 12.1. Four Independent Tests

| Test | Principal | Object/Input | Objective |
| --- | --- | --- | --- |
| T1 | Buyer with `ORDER_UPDATE` | Order A1, valid address | Positive function+object |
| T2 | Buyer without `ORDER_UPDATE` | Order A1, valid address | **BFLA negative** |
| T3 | Buyer with `ORDER_UPDATE` | Bob's order B2 | **BOLA negative** |
| T4 | Buyer with `ORDER_UPDATE` | Order A1, forbidden `status` field | **Property/business negative** |

Passing T2 **does not imply** T3 or T4 are protected. Likewise, sound permissions on GET do not prove sound permissions on PATCH.

### 12.2. Strict Data Preconditions

- A1 must genuinely belong to Alice, B2 to Bob.
- Alice and Bob must use distinct sessions/tokens.
- Roles/authorities must match the test case—never reuse admin for everything.
- Endpoints and objects must exist in the expected state.
- Mutation tests require reset mechanisms and DB/event readbacks confirming zero unauthorized edits.

## 13. Testing with Spring Boot MockMvc

An effective technique is writing **integration tests** running through the Spring security filter chain and controllers. The example below illustrates test logic only, assuming Spring Boot Test, Spring Security Test, endpoints, services, and test data already exist.

### 13.1. Testing Admin and Report Functions

```java
@SpringBootTest
@AutoConfigureMockMvc
class FunctionAuthorizationIT {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(
        username = "buyer-a",
        authorities = {"ORDER_READ"}
    )
    void buyerCannotReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(
        username = "support-a",
        authorities = {"REPORT_READ"}
    )
    void supportCanReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(
        username = "support-a",
        authorities = {"REPORT_READ"}
    )
    void reportReadDoesNotGrantExport() throws Exception {
        mvc.perform(post("/api/reports/export").with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(
        username = "buyer-a",
        authorities = {"ORDER_READ"}
    )
    void buyerCannotCreateAdminUser() throws Exception {
        mvc.perform(post("/api/admin/users")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"username\":\"test-user\"}"))
            .andExpect(status().isForbidden());
    }
}
```

**Important caveats:**
- `@WithMockUser` creates a simulated security context; these tests **do not verify JWT signatures, login flows, or real claim mapping**.
- `csrf()` shows how to supply a CSRF token in Spring Security Test when required by web models; adjust to your app.
- `status().isOk()` for reports requires an actual controller/fixture returning 200; never copy assertions blindly assuming another project passes.
- For side-effecting functions, assert **zero DB or event mutations** when lacking authority.
- To verify method interceptors, invoke through **Spring-managed beans/proxies** in context.
- For OAuth2/JWT resource servers, supplement with HTTP tests using real tokens/mappings or matching resource-server test config.

### 13.2. Testing Permissions by HTTP Method

```java
@Test
@WithMockUser(username = "buyer-a", authorities = {"ORDER_READ"})
void readPrivilegeMustNotAllowOrderPatch() throws Exception {
    mvc.perform(patch("/api/orders/{id}", "A1")
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"deliveryAddress\":\"Test address\"}"))
        .andExpect(status().isForbidden());

    // Real test must verify fixture A1 remains unchanged.
}
```

Read permission must not grant update permission. If PATCH returns `404` due to a missing route/body/fixture, run a **positive control** with an `ORDER_UPDATE` principal to eliminate noise.

### 13.3. Checking HEAD and Out-of-Contract Methods

```java
@Test
@WithMockUser(username = "buyer-a", authorities = {"ORDER_READ"})
void headDoesNotExposeUnexpectedPrivilege() throws Exception {
    mvc.perform(head("/api/orders/{id}", "A1"))
        .andExpect(status().isOk());
}
```

This illustrates an **allowed case** when an app intentionally supports HEAD on a resource. Another app may intentionally reject HEAD; tests must match the API contract rather than forcing 200 everywhere. Also test HEAD with principals lacking `ORDER_READ` and check for sensitive metadata leaks.

### 13.4. When Are Unit Tests Insufficient?

Testing `new OrderService(...)` directly skips the filter chain and can bypass method security proxies. It validates **service logic**, not HTTP route policies. To verify BFLA on routes:
- Execute tests via `MockMvc`/HTTP clients with the real filter chain.
- Verify authorities inside the principal.
- Enable method security matching production configuration.
- Test both positive/negative roles and methods.
- Check all chains/matchers when multiple configurations exist.

## 14. Controlled External API Testing

When verifying staging, write a small test harness using **synthetic accounts**. Below is a **GET-only example** producing zero data mutations; the bearer token is supplied at runtime.

```python
# Example: read-only staging authorization check.
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
TOKEN = os.environ["BUYER_A_TEST_ACCESS_TOKEN"]

target = urlparse(BASE)
if target.scheme != "https" or target.hostname != "staging.example.test":
    raise RuntimeError("Target must be approved staging")

headers = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/json",
}

def get_status(path):
    # path is hardcoded from the test plan, never accepted from user input.
    response = requests.get(
        BASE + path,
        headers=headers,
        timeout=10,
        allow_redirects=False,
    )
    return response.status_code

# Positive control: buyer A has permission to read order A1 (seeded in fixture).
if get_status("/api/orders/A1") != 200:
    raise AssertionError("Positive control failed; do not claim a pass")

# Negative function test: buyer A lacks permission to read reports.
if get_status("/api/reports") != 403:
    raise AssertionError("Report permission requires triage")

print("Read-only function authorization checks completed")
```

**Limitations of this example:**
- `staging.example.test` is purely an illustrative hostname. Substitute only approved targets under explicit scope policy.
- Never hardcode tokens; never write `Authorization` to reports/logs.
- `403` reflects the hypothetical API contract; systems using 404 or other behavior must adjust assertions precisely.
- If multiple apps share a host, a host allowlist is insufficient; enforce **path and method** scope as well.
- If error responses leak sensitive data, asserting status alone is insufficient; real tests must inspect outputs and apply redaction.
- Never follow redirects or attach bearer tokens automatically across domains.
- This test does not verify JWT validation: real testing requires a separate authentication/token-mapping suite.

### 14.1. Mutating Operations Require Fixtures and Cleanup

For `POST`, `PUT`, `PATCH`, `DELETE`:
1. Confirm route ownership and approved test data.
2. Seed synthetic objects with known state.
3. Run with authorized-role token (positive) and under-privileged token (negative).
4. Block sending requests if rollback/cleanup is absent.
5. Compare DB state/audits or events post-request.
6. Stop immediately on unexpected side effects.
7. Record sanitized results and restore fixtures.

**Never run active scans or blind all-method sweeps** against side-effecting endpoints.

## 15. Using OWASP ZAP to Verify Function-Level Authorization

ZAP helps inspect requests/responses, capture traffic while test users step through workflows, and replay controlled requests. Yet it **does not know business policy**: a scanner may observe both 403 and 200 without knowing which status belongs to which role.

### 15.1. ZAP Configuration Plan

- **Context:** exact host, paths, API schema, and exclusions in scope.
- **Authentication:** appropriate cookie/token mechanism with principal verification healthcheck.
- **Users:** at least buyer A, buyer B, and test support/admin **as required by test cases**; each account least-privileged.
- **Session handling:** never mix cookie jars or tokens across roles.
- **Operation inventory:** import OpenAPI or record real traffic to discover methods/routes.
- **Rules/scan policy:** select approved checks; active scanning never replaces functional authorization assertions.
- **API scenarios:** one positive and one negative request per critical function.
- **Evidence:** method, URL, principal alias, status, sanitized response, and side effects.
- **Cleanup:** sessions/credentials, test records, proxy history, and sensitive artifacts.

### 15.2. Baseline Scan and BFLA Answer Different Questions

```bash
# Illustrative only on approved staging; NOT a complete BFLA test.
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Baseline/passive-oriented scans inspect HTTP indicators on discovered traffic, yet **cannot verify role × method**. If ZAP sees only the login page and catalog, zero alerts **do not allow** concluding `POST /api/admin/users` was tested.

### 15.3. Comparing Principals Scenario

```mermaid
sequenceDiagram
    autonumber
    actor T as Tester
    participant Z as ZAP / API test client
    participant A as Staging API
    T->>Z: Session buyer-a-test
    Z->>A: GET /api/me
    A-->>Z: Buyer A, tenant A
    Z->>A: GET /api/reports
    A-->>Z: 403 (expected)
    T->>Z: Session support-a with REPORT_READ
    Z->>A: GET /api/me
    A-->>Z: Support A, tenant A
    Z->>A: GET /api/reports
    A-->>Z: 200 (positive control)
    Z->>A: POST /api/reports/export
    A-->>Z: Denied without REPORT_EXPORT
```

The export request above should run only in an **approved synthetic-data environment**, as it may generate artifacts. For CSRF-protected APIs, supply valid tokens to distinguish missing-permission 403 from CSRF 403.

### 15.4. Automation Requires an Oracle

Certain ZAP add-ons or scripts assist access control testing depending on version, provided:
- You do not assume they are pre-installed/enabled.
- Users and expected URL/operation permissions are explicitly defined.
- You verify the scanner sent the right HTTP methods.
- Valid test data and business states exist.
- Tenant/object or field policies may still require dedicated integration tests.

**Manual tests can be automated** once expected/actual oracles and fixtures are clear. DAST then handles repeatability and observation while humans remain responsible for policy design.

## 16. API Discovery: Enough Paths Does Not Mean Enough Operations

A URL counter may report "`/api/orders/A1` scanned" when only GET was sent. PATCH, DELETE, or POST actions remain untested.

### 16.1. Using OpenAPI as an Initial Inventory

Illustrative OpenAPI excerpt:

```yaml
openapi: 3.0.3
info:
  title: Training Order API
  version: "1.0"
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order found
    patch:
      operationId: updateOrderAddress
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                deliveryAddress:
                  type: string
      responses:
        "200":
          description: Updated
```

A specification lists operations and shapes. It **does not state** which roles/tenants are permitted, who owns an ID, or which states allow PATCH. Supplement it with an authorization matrix and test fixtures.

### 16.2. Recommended Operational Inventory

| Field | Purpose |
| --- | --- |
| Route pattern + HTTP method | Operation identifier |
| Handler/controller | Link to source code |
| Required authority/permission | Function-level policy |
| Object/tenant guard | Data policy |
| State guard | Business preconditions |
| Authentication mechanism | Cookie, bearer, or service identity |
| Side-effect class | Read-only, write, delete, external service |
| Test principal aliases | Roles/permissions used |
| Fixture IDs | Objects with known owners/states |
| Expected response/state | Verification oracle |
| DAST/SAST evidence | Proof and coverage level |

Only with this inventory can you state **which parts were tested under valid conditions**.

## 17. SAST: Reviewing Route–Method–Permission in Source Code

Because SAST needs no live requests, it can inspect routes DAST never reached. Still, SAST **cannot automatically infer full business policy**, especially in apps with custom permission services, gateways, or DB RLS.

### 17.1. Places to Read

- `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, `@DeleteMapping`, `@RequestMapping`, and router functions.
- `SecurityFilterChain`: `authorizeHttpRequests`, `requestMatchers`, `anyRequest`, `securityMatcher`, and chain order.
- Method security: `@PreAuthorize`, `@PostAuthorize`, `@Secured`, `@RolesAllowed`, or programmatic checks.
- Code mapping JWT claims to authorities, role hierarchies, and tenant permissions.
- Shared services invoked from non-HTTP entrypoints.
- Gateway route policies, security headers, or method override middlewares.
- Side-effecting repositories/sinks: create, update, delete, export, publish event, send email.

### 17.2. Manual Analysis Example

```java
@GetMapping("/reports")
@PreAuthorize("hasAuthority('REPORT_READ')")
ReportSummary summary() { /* ... */ }

@PostMapping("/reports/export")
@PreAuthorize("isAuthenticated()")
byte[] export() { /* ... */ }
```

This is a **review signal**: export requires only authentication. Yet a vulnerability cannot be confirmed if the underlying service enforces `REPORT_EXPORT`. Trace:
1. Which service does the controller call?
2. Is export policy enforced in the service or gateway?
3. Are there self-invocations or alternate bypass paths?
4. Which principals can reach the handler?
5. Which data scope can the export access?
6. What does DAST observe with a principal holding only `REPORT_READ`?

**Fixing only the controller annotation** may be insufficient if export is also triggered via another message handler.

## 18. Semgrep: Structural Rules as Review Signals

Example Semgrep rule flagging `@PostMapping` handlers annotated with `@PreAuthorize("isAuthenticated()")` for prioritized review. This is **not a complete BFLA detector** and does not prove every match lacks authorization.

```yaml
rules:
  - id: training.spring.review-post-only-authenticated
    languages:
      - java
    severity: WARNING
    message: >-
      Review POST handler checking only isAuthenticated().
      Verify function-level permissions at service/gateway.
    metadata:
      category: security
      cwe:
        - "CWE-862"
      confidence: LOW
    patterns:
      - pattern: |
          @PostMapping(...)
          @PreAuthorize("isAuthenticated()")
          $RET $METHOD(...) {
            ...
          }
```

**Limitations to document:**
- Annotation order, class-level annotations, meta-annotations, and coding styles vary; test rules against your active Semgrep version.
- Permissions may live in services, gateways, or custom filters.
- A POST method may legitimately be open to any authenticated user without special roles.
- The rule misses `@RequestMapping(method=POST)`, router functions, and service methods.
- A filter chain policy may protect the route even when the handler lacks annotations.
- Multi-layer/call-graph analysis requires stronger techniques than simple structural rules.

Illustrative command on a repo **containing the rule file**:

```bash
semgrep scan \
  --config security/review-post-authz.yml \
  --json --output semgrep-authz-review.json .
```

**Never escalate a heuristic rule's severity to "confirmed critical"** simply because it matched a POST handler.

### 18.1. Positive/Negative Rule Tests

| Test | Code or Scenario | Expectation |
| --- | --- | --- |
| P1 | POST handler checks only `isAuthenticated()` | Heuristic may flag for review |
| P2 | POST export calls service lacking dedicated permission | Advanced rule should detect when modeled |
| N1 | Valid POST creating cart for any authenticated user | Must not be called a flaw just for matching |
| N2 | POST handler calls service `requirePermission('EXPORT')` | Recognize check or triage FP |
| N3 | Controller unannotated while filter chain requires `REPORT_EXPORT` | Do not assume missing permission |
| R1 | `@PreAuthorize` bypassed via self-invocation | Inspect call paths and runtime |
| R2 | `@RequestMapping(method=POST)` instead of `@PostMapping` | Structural rule may miss it |

Never treat `0 findings` from a heuristic as proof that all functions are protected.

## 19. CodeQL: Call Paths and Authorization Controls

CodeQL extracts Java/Kotlin source and supports queries over calls, types, annotations, or data flows. Built-in queries covering an app's custom BFLA policies **cannot be assumed**; combine queries, code review, and tests.

Reference CLI commands for a Java project using Maven Wrapper:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-java.sarif
```

Commands assume matching CLI version, Maven Wrapper, and clean build. Databases may omit modules/code if extraction/builds are incomplete. **Never infer zero BFLA from an empty SARIF**.

### 19.1. What to Inspect in Results

- Which entrypoints accept which HTTP methods?
- Which filter chains/matchers apply?
- How are principal authorities/roles mapped?
- Which Java service methods execute the function?
- Are permission guards placed before side effects?
- Can guards be skipped via self-invocation or alternate entrypoints?
- Do code paths enforce tenant/object scoping?
- Do branches or exception paths bypass checks?
- Which modules were extracted, and which rule packs actually ran?

A `repository.deleteById(id)` call is valid when properly guarded; it is merely a **sink to inspect**. Policy or test evidence is required to confirm a defect.

## 20. HTTP Method Override, CORS, and Method Confusion in Real Architectures

Applications frequently span multiple layers:

```text
Client → CDN/WAF → API gateway → reverse proxy → Spring Security
       → Controller → Service → Database / queue
```

Each layer can:
- Decide whether an HTTP method is permitted.
- Normalize paths or rewrite prefixes.
- Emit CORS responses.
- Process method overrides (if enabled).
- Enforce authentication/authorization.
- Issue redirects/forwards.

### 20.1. Testing Must Determine the "Effective Method"

If a client sends POST and middleware turns it into PATCH, reviewers must verify:
1. Which method did the gateway record?
2. Which method did the framework dispatch to the handler?
3. Which method did authorization policy evaluate?
4. What is the actual operation behavior/side effect?
5. Did the test harness observe the exact request or a redirect?

Never declare a bypass simply because an override header echoes in logs. **Prove the request actually executed the unauthorized operation** in a test environment.

### 20.2. CORS Preflight Is Not a Permission Grant

If the server returns:
```http
Access-Control-Allow-Methods: GET, POST, PATCH
```

you cannot infer buyers are authorized for POST/PATCH in business logic. CORS governs **browser cross-origin communication**; APIs must still check permissions on authenticated requests. Function tests need dedicated permissions, not preflight inferences.

### 20.3. Checking Route Aliases and Versioned APIs

An admin endpoint may coexist across:
- `/api/v1/admin/reports`.
- `/api/v2/admin/reports`.
- `/internal/reports` via gateway.
- `/reports/export` in a legacy controller.

Patching only one route leaves others misconfigured. Inventory by **function**, not merely URLs in current docs.

## 21. Side Effects: Verifying Denial Through Data, Not Just HTTP Status

BFLA on mutating endpoints can alter data **before** returning an error. For example, a service saves a record and then throws an exception; the client sees 403/500 while the transaction or event already committed.

### 21.1. Invariants to Verify

| Function | Under-Privileged Principal | Evidence to Check |
| --- | --- | --- |
| Create user | Buyer lacking `USER_ADMIN_CREATE` | No new user in DB |
| Export report | Support holding only `REPORT_READ` | No artifact/export job created |
| Cancel order | Buyer lacking `ORDER_CANCEL` | Order status unchanged, no email sent |
| Delete file | Principal lacking `FILE_DELETE` | File/object still exists |
| Edit role | User lacking `ROLE_ASSIGN` | Role, audit events, and token scopes unchanged |
| Approve transaction | Creator lacking approve right | No approved state or downstream event |

You may need to **read back DB/test fixtures**, audit events, or queue snapshots without touching real data. For async systems, wait with bounded conditions or inspect correlation IDs via a test harness—avoid infinite sleeps.

### 21.2. Why Not Fire DELETE as a "Quick Check"?

If DELETE takes effect, recovery may be difficult. Responsible testing requires one of:
- In-memory local database.
- Staging sandbox holding strictly synthetic data with restorable snapshots.
- Per-job creatable/deletable test fixtures under explicit approval.
- A mock/service stub emitting zero external side effects.

Without these, prefer **code review, MockMvc/integration tests, or planned-unexecuted status**, documenting coverage gaps instead of probing out-of-scope data.

## 22. BFLA Triage Record Template

A finding must demonstrate not just "low role called route", but **function executed against policy**.

```yaml
# Triage template; NOT a required ZAP schema.
finding:
  id: AUTHZ-FUNCTION-006
  category: broken-function-level-authorization
  primary_cwe: CWE-862
  operation: "POST /api/reports/export"
  principal_alias: "buyer-a-test"
  expected_permission: "REPORT_EXPORT"
  actual_permissions: ["ORDER_READ"]
  environment: "isolated-staging"
  deployment_revision: "record-real-commit-and-image"
  preconditions:
    - "valid buyer session"
    - "valid CSRF token if required"
    - "fake report data seeded"
  expected:
    response: "deny according to API contract"
    artifact_created: false
  observed:
    response: "record-after-execution"
    artifact_created: "record-after-execution"
  status: "not-yet-tested"
  evidence:
    - "redacted-request-and-response"
    - "test-artifact-state-or-audit-record"
  source_review:
    controller: "ReportController"
    service: "ReportService"
    policy: "authorization-rule-location"
  remediation:
    - "require REPORT_EXPORT at trusted function boundary"
    - "ensure every entrypoint uses the policy"
    - "add positive and negative regression tests"
```

This is a sample template; never mark `confirmed` without sufficient test or code-review evidence. For real findings, record only **principal alias**—never cookies, bearer tokens, passwords, or sensitive report payloads.

### 22.1. Result Classification

| Outcome | Criteria |
| --- | --- |
| **Confirmed** | Under-privileged principal proven to execute function against policy |
| **False positive** | Policy enforced accurately and alert misinterpreted call path/role, with proof |
| **Inconclusive** | Missing account/fixture/CSRF/route or undefined expected outcome |
| **Not tested** | Check not run; planned only |
| **Scanner coverage gap** | Scanner failed to reach right operation, user, or rule |
| **Fixed in code, not deployed** | Patch/tests exist, yet staging/production has not received the fix |

Never call a finding a false positive simply because the caller must log in. **An authenticated account lacking functional permission** can still perform unauthorized actions.

## 23. Sustainable Remediation Strategies

### 23.1. Define Functional Permissions Explicitly

Instead of relying solely on coarse roles, define clear permissions:
- `ORDER_READ`.
- `ORDER_CREATE`.
- `ORDER_UPDATE_ADDRESS`.
- `ORDER_CANCEL`.
- `ORDER_DELETE`.
- `REPORT_READ`.
- `REPORT_EXPORT`.
- `USER_ADMIN_CREATE`.

Authorities are meaningful only when issued by a trusted identity/authorization system; never accept permission arrays from client JSON bodies.

### 23.2. Deny by Default, Grant Explicitly

- Define route–method policies with a `denyAll` fallback for unlisted operations.
- Enforce checks at trusted functional boundaries.
- Guard alternate service/job entrypoints invoking the same function.
- Separate read, write, approve, export, and delete permissions.
- Enforce object/tenant/state checks at appropriate layers.
- Never grant admin roles unlimited default access.

### 23.3. Never Fix with Frontend-Only Changes

Hiding buttons, disabling forms, renaming routes, or obscuring URLs does not fix backend defects. The server must check principal/authority on real requests. Frontends only mirror permissions for UX.

### 23.4. Never Rely Solely on CORS, CSRF, or WAF

- **CORS:** browser cross-origin access rules, not business authorization policy.
- **CSRF:** protects auto-attached credential requests per model, does not separate roles for report exports.
- **WAF:** helpful defense, yet lacks full tenant and business-permission awareness.
- **Network ACL:** narrows network reachability, does not restrict privileges among network-permitted users.

These layers add value yet **cannot replace server-side functional authorization**.

### 23.5. Maintain Consistency Across API Versions

A `REPORT_EXPORT` check must apply to every entrypoint leading to export—including `/v1`, `/v2`, admin routes, jobs, and GraphQL mutations. Use test inventories to catch new routes exposing old functions without guards.

## 24. Testing BFLA Beyond HTTP REST

While this lesson focuses on HTTP methods, functional authorization applies equally to other protocols.

### 24.1. GraphQL

One `POST /graphql` endpoint can serve multiple **queries and mutations**:
- Buyers can call `getOrder` yet not `approveRefund`.
- Support can read select fields yet not invoke admin mutations.
- Authorization must check operation/resolver and object, not just allow POST.

Counting `POST /graphql` as a single operation **misses GraphQL functional authorization**.

### 24.2. WebSockets

An HTTP 101 handshake does not prove a principal can send `admin.deleteUser` messages or subscribe to another tenant's channel. Enforce permissions per **message/command/subscription** tied to verified identity.

### 24.3. Queue Consumers and Scheduled Jobs

No HTTP methods exist here, yet **service identity, scope, and invocation rights** still apply. Web DAST cannot easily reach these paths; SAST and integration harnesses fit better.

These examples show the limits of pure HTTP matrices: comprehensive BFLA testing treats the **business operation** as the fundamental unit.

## 25. Integrating Function-Level Authorization Testing into CI/CD

A workflow suited to **DEVSECOPS_SAST_DAST** combines static and dynamic verification.

```mermaid
flowchart LR
    A["PR: route/method/service change"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Verify permission matrix / route inventory"]
    C --> D["MockMvc / unit / integration: role×method"]
    D --> E["Build and deploy isolated staging"]
    E --> F["Authenticated ZAP/API tests"]
    F --> G["Triage BFLA/BOLA, check side effects"]
    G --> H["Fix + regression + release decision"]
```

### 25.1. Choosing Tests per Stage

| Stage | Checks | Rationale |
| --- | --- | --- |
| **PR** | SAST, method/route authorization tests, permission matrix review | Fast and repeatable |
| **Build/integration** | Spring context, JWT authority mapping, CSRF, and role tests | Tests real interceptors/filter chains |
| **Staging** | API tests with test buyer/support/admin and fixtures | Observes live runtime/gateway behavior |
| **Nightly/periodic** | Extended role×method matrix, route inventory diff | Catches gaps outside PRs |
| **Pre-release** | Review sensitive write/delete/export functions in sandbox | Evaluates residual risk |
| **Post-incident** | Add regressions for the function across every entrypoint | Prevents recurrence |

**Destructive active scans are unnecessary on every PR.** Scripted checks and mock/integration tests verify many authorization invariants much more safely.

### 25.2. Policy Pseudocode

```yaml
# Internal pseudocode; NOT runnable ZAP/GitHub Actions YAML.
authorization_validation:
  required_inventory:
    - routes_and_http_methods
    - function_to_permission_mapping
    - object_and_tenant_policy
    - state_changes_and_side_effects

  pull_request:
    run:
      - sast_route_method_review
      - unit_and_mockmvc_permission_tests
      - negative_authorization_regression
    require:
      - scanner_completed_expected_source_scope
      - critical_security_invariants_pass

  staging:
    target: "approved-isolated-staging"
    users: [buyer_a_test, support_a_test, admin_test]
    require:
      - valid_authentication_and_role_healthcheck
      - test_data_fixture_and_cleanup
      - correct_deployment_revision
    tests:
      - route_method_permission_matrix
      - read_only_zap_probes
      - approved_write_operation_tests
    safety:
      - limit_hosts_methods_and_request_rate
      - stop_on_unexpected_side_effect
      - redact_http_reports

  report:
    include:
      - operations_tested_by_method_and_role
      - confirmed_findings
      - false_positives_with_evidence
      - inconclusive_and_untested_cases
      - deployment_and_scanner_versions
```

This is a workflow design, **not an executable config**. Translate it into CI jobs, test harnesses, ZAP Context/Automation Framework configs, and active rules.

### 25.3. When Should a Security Gate Fail?

- **Regression failure:** under-privileged principal executes a restricted function in tests.
- **Incomplete scanner job:** tool failed to load rules, skipped source/modules, or API tests failed to authenticate.
- **Deployment skew:** SAST scanned a new commit while DAST hit an older image.
- **Sensitive function untested:** residual risk must be addressed per policy before release.
- **Unverified findings:** triage on evidence—neither auto-escalating heuristics to critical nor ignoring them.

A green pipeline with zero findings that **never tested POST/PATCH/DELETE operations** is no proof that write actions are secure.

## 26. Practice Scenarios

### Scenario A — UI Hides Button, API Is Open

Buyers do not see a "Create user" button, yet backend `POST /api/admin/users` checks only `authenticated()`.

**Analysis:** Suspected BFLA. Confirm policy, use an under-privileged test account and fixture to prove server execution; fix authorization in the backend rather than hiding UI buttons.

### Scenario B — View Permission Reused for Export

`GET /api/reports` requires `REPORT_READ`, and `POST /api/reports/export` also checks only `REPORT_READ`.

**Analysis:** If policy grants export separately, authorization logic is flawed. Test that support holding only READ is denied export, while support granted EXPORT succeeds on in-scope synthetic data.

### Scenario C — DELETE Returns 405

Buyer attempts `DELETE /api/orders/A1` and receives 405; reviewer marks "authorization test passed".

**Analysis:** 405 indicates the method is unsupported on that handled route. It does not prove role policy for order deletion if deletion lives at another route. Inventory real delete/cancel operations and test the right endpoints.

### Scenario D — POST Returns 403 Due to CSRF

A cookie-session API receives a buyer test `POST /api/reports/export` missing a CSRF token and returns 403.

**Analysis:** Add a positive control with a valid CSRF token, then test under-privileged vs authorized principals. Never disable CSRF or treat CSRF 403 as the final BFLA result.

### Scenario E — GET Protected, HEAD Leaks Metadata

`GET /api/private/reports/R1` is protected, yet HEAD returns status or file size to unauthorized callers.

**Analysis:** Check whether the framework maps HEAD→GET and enforces policy properly. If unauthorized metadata leaks under the threat model, guard HEAD identically or reject unsupported methods.

### Scenario F — Path Altered by Gateway

Public route `/v2/admin/users` is rewritten by the gateway to `/api/admin/users`, yet backend security matchers cover only one path form.

**Analysis:** Verify the exact path reaching backend handlers and policies; fix matchers/route inventories and test both via gateway and backend in authorized environments.

### Scenario G — Method Override Enabled

Backend middleware converts POST to PATCH via override. Gateway policy evaluates only the original method.

**Analysis:** Review configs and filter ordering, testing only with sandbox fixtures. Ensure authorization evaluates the **effective operation**, avoiding method mismatches between gateway and controller.

### Scenario H — Admin Role Prefix Mismatch

Token contains authority `ADMIN`, code checks `hasRole("ADMIN")` with default prefix conventions; admin tests get 403.

**Analysis:** Likely a role-mapping bug rather than privilege-escalation BFLA. Inspect actual authorities, prefix rules, and regression tests; never switch rules to `permitAll` to silence 403s.

### Scenario I — Service Called Outside HTTP

Controller uses `@PreAuthorize` before export, yet a message listener calls `ReportService.export()` without checking service-identity privileges.

**Analysis:** HTTP filters do not cover queue paths. Enforce policy at the service boundary or a trusted permission guard covering every entrypoint.

### Scenario J — MockMvc Passes While Real JWT Fails

Tests using `@WithMockUser(authorities={"REPORT_EXPORT"})` pass. At runtime, JWT `scope` claims fail to map to authorities.

**Analysis:** Mock principal tests validate policy assuming authorities exist. Add integration tests exercising the resource server's actual token/authority converter.

### Scenario K — PATCH Blocked While Legacy PUT Still Writes

Official docs publish only PATCH to update addresses, yet the backend retains an older PUT route updating the whole entity for low-privileged roles.

**Analysis:** Inventory versioned/deprecated endpoints. Fix or disable legacy routes and check field authorization rather than patching only the newest endpoint.

### Scenario L — 403 Returned After Event Emitted

An under-privileged buyer triggers export and gets 403 after a worker job was already queued.

**Analysis:** Authorization must run before side effects. Tests must inspect queues/artifacts alongside responses; fix transaction boundaries and check ordering.

### Scenario M — GraphQL Mutation Over POST

`POST /graphql` permits all authenticated users, yet an admin mutation lacks a permission guard.

**Analysis:** Authorize per operation/resolver, not solely HTTP POST. Test permissions per mutation alongside associated objects/tenants.

### Scenario N — ZAP Reports Zero BFLA Alerts

ZAP baseline crawled only the catalog without logging into admin or sending POSTs.

**Analysis:** Zero alerts say nothing about admin POST function-level authorization. Run authenticated scenarios with policy oracles.

### Scenario O — An "Admin" Should Not Hold All Rights

Tenant A admin may manage tenant A users, yet must not trigger system-wide report distribution.

**Analysis:** Authorize by scope, tenant, and granular permission rather than broad role names. Test valid in-scope actions and denial out of scope.

## 27. Function-Level Authorization Testing Checklist

### Before Testing

- [ ] Enumerated **route × HTTP method**, including versioned/alias/admin/export/bulk endpoints.
- [ ] Obtained function–permission matrix from business owners.
- [ ] Separated functional permissions, object/tenant permissions, field permissions, and business states.
- [ ] Verified login flow and actual roles/authorities for every test account.
- [ ] Defined positive controls for each sensitive function.
- [ ] Defined negative controls for under-privileged principals.
- [ ] Confirmed staging/local sandbox, synthetic data, reset mechanisms, and approved scope.
- [ ] Evaluated side-effect risks for POST/PUT/PATCH/DELETE.
- [ ] Checked impact of gateway/path rewrites, CORS, CSRF, and method overrides.

### During Execution

- [ ] Verified exact sent methods and invoked handlers.
- [ ] Did not confuse 401/302 login or 403 CSRF with BFLA verdicts.
- [ ] Did not confuse 404/405 for missing routes with authorization denial.
- [ ] Tested both under-privileged and authorized roles with valid sessions/identities.
- [ ] For write functions, verified **state remained unchanged on denial**.
- [ ] For HEAD/OPTIONS, distinguished metadata/preflight from operation permissions.
- [ ] Never sent method overrides or delete requests into out-of-scope environments.
- [ ] Collected sanitized logs/traces showing which gateway/filter/controller/service decided.
- [ ] Never saved tokens/cookies/PII or sensitive response payloads in reports.

### After Remediation

- [ ] Policy enforced at trusted functional boundaries before any side effects.
- [ ] Default-deny fallback blocks undeclared operations.
- [ ] Read, write, export, approve, and delete permissions separated per policy.
- [ ] Every entrypoint to the same function applies consistent controls.
- [ ] Spring method security/proxies and JWT authority mapping covered by realistic tests.
- [ ] Regression tests cover method/role, object/tenant, and related fields/states.
- [ ] Re-scanned SAST on exact commit and verified fixed artifact on staging.
- [ ] Classified confirmed/FP/inconclusive/coverage gap with evidence.
- [ ] Cleaned up environments and revoked temporary test credentials as needed.

### Key Takeaways

- **BFLA** controls **who may invoke a function**; **BOLA** controls **who may act on a specific object**. Both can coexist.
- **Same URL, different HTTP methods** may demand distinct permissions. Never guard only GET and forget POST/PATCH/DELETE/HEAD.
- **Hidden UI buttons, CORS, CSRF, and 405** do not replace server-side functional authorization.
- **Spring Security filter chains and method security** must be verified along **real call paths**, including matcher order, role mapping, and self-invocation.
- **Positive + negative controls** and **side-effect observation** determine evidence quality, never HTTP status alone.
- **ZAP/DAST** sends and observes authenticated requests within approved scope; **Semgrep/CodeQL** surface review-worthy code paths.
- **0 alerts does not mean 0 BFLA** if scanners never reached target operations or roles.
- A sound test requires **authorization to test, synthetic data, an oracle, safety bounds, regressions, and transparent reporting of untested areas**.
