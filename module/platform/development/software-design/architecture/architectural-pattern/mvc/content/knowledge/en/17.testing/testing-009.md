# Testing Access Control, Sessions, and User Isolation

## Objectives

An MVC application must ensure each user can perform only the actions they are permitted to perform and view only data within their own scope. An endpoint can work technically yet still leak data if the Controller checks only that the user is authenticated while forgetting to verify permissions on the specific resource. Likewise, mismanaged sessions can cause one person's login state or data to be applied mistakenly to someone else.

Security testing must verify both permitted paths and denied paths. Authorized users must reach valid resources; other users, unauthenticated callers, or lower-privileged roles must be rejected according to policy. Tests must also confirm that sessions are created, rotated, expired, and invalidated properly, and that data never leaks across users or tenants.

This lesson explains how to test authentication, authorization, per-resource permissions, session lifecycles, and user isolation in an MVC application. Examples use Java, Spring Security, MockMvc, and persistence layers.

After this lesson, learners will be able to:

- Distinguish authentication from authorization when designing tests.
- Test permissions at route, method, resource, and field levels.
- Detect horizontal privilege escalation, vertical privilege escalation, and IDOR/BOLA flaws.
- Design tests proving users and tenants cannot access each other's data.
- Test sessions, login, logout, timeouts, and session fixation.
- Use Spring Security Test and MockMvc to establish user security contexts.
- Combine unit tests, MVC tests, and database integration tests.
- Assert both HTTP response status and that data and side effects are not mutated unauthorizedly.

## 1. Why test access control and user isolation?

Suppose a profile management application lets users view and update personal information. Endpoints might accept an ID:

    GET /profiles/42
    PATCH /profiles/42

If the server verifies only that the request is authenticated, Alice can swap the ID to Bob's profile and read or overwrite Bob's data. This is an object-level authorization flaw. Requiring login on an endpoint does not mean every logged-in user may access every resource.

Another defect arises when an application stores `currentUser` in a static variable or reuses an object holding per-request state. Alice's request could accidentally receive Bob's data when concurrent requests run or state is not cleared properly.

Tests must answer:

- Can unauthenticated callers invoke endpoints requiring authentication?
- Can authenticated users lacking privileges invoke administrative endpoints?
- Can User A read or modify User B's resources?
- Can Tenant A access Tenant B's data?
- Can users submit extra fields such as `ownerId` or `role` to escalate their own privileges?
- Does an old session remain valid after logout or login?
- Can a subsequent request inherit identity or data from an earlier request?

These questions must be verified across multiple layers. Asserting HTTP status alone can miss bugs where the server returns 403 after already executing a side effect.

## 2. Distinguishing authentication and authorization

Authentication determines who the caller is. Authorization decides what that caller is allowed to do on which resources.

| Concept | Question | Example |
|---|---|---|
| Authentication | Under which identity is the caller logged in? | Alice has a valid login session |
| Authorization | Is Alice allowed to view admin reports? | Only `ADMIN` can view reports |
| Object-level authorization | Does Alice have access to this specific profile? | Alice can edit only profiles owned by Alice |
| Tenant isolation | Does this data belong to the current tenant? | Tenant A cannot read Tenant B's orders |
| Field-level authorization | Is the user allowed to modify this field? | Users cannot change their own `role` or `ownerId` |

An authentication test proves unauthenticated callers redirect to login or receive 401. It does not prove authenticated users can access only resources within their own permissions.

### Two mandatory test dimensions

For every critical policy, include at least:

1. Positive test: an authorized user succeeds.
2. Negative test: an unauthorized user is rejected and causes no data mutation.

Writing only negative tests risks letting a configuration that blocks everyone pass. Writing only positive tests leaves authorization holes undetected.

## 3. Define access policies before writing tests

Tests must be grounded in an explicit policy. Never infer permissions from endpoint names or default roles.

Example policy for a course management system:

| Actor | View public courses | View own enrollments | View all enrollments | Approve enrollments |
|---|---:|---:|---:|---:|
| Anonymous | Yes | No | No | No |
| Student | Yes | Yes | No | No |
| Instructor | Yes | For assigned courses | No | Yes for assigned courses |
| Admin | Yes | Yes | Yes | Yes |

This table describes feature-level permissions. When accessing a specific enrollment, the application must also check the relationship between actor and resource—for example, an Instructor can approve enrollments only for courses they teach.

### RBAC, permissions, and policies

- RBAC (Role-Based Access Control) assigns access via roles such as `STUDENT`, `INSTRUCTOR`, or `ADMIN`.
- Permission-based access uses fine-grained authorities such as `registration:read` or `course:approve`.
- Attribute-based access control (ABAC) evaluates attributes of the actor, resource, and context, such as owner, tenant, status, or time.

An application may combine these models. Tests must reflect the real policy—for instance, a user with role `INSTRUCTOR` who may approve resources only within assigned courses.

### Deny by default

In the absence of an explicit allow rule, the system should deny access. In tests, check that newly added endpoints or routes without explicit rules do not accidentally become public. Also confirm static assets, login routes, and intentional public endpoints remain accessible within their intended scope.

## 4. Authorization layers to test in MVC

A request can pass through several enforcement layers:

    Browser / API Client
             |
             v
       Security Filter
       Authentication
             |
             v
       URL Authorization
             |
             v
         Controller
             |
             v
       Application Service
             |
             v
       Object / Domain Policy
             |
             v
       Repository / Database

Each layer serves a distinct purpose:

- Security filters authenticate requests and enforce global rules.
- URL authorization protects endpoint groups by path and HTTP method.
- Method security can guard service or controller methods.
- Object-level policies decide whether an actor has rights over a specific resource.
- Repositories can scope queries by owner or tenant to prevent loading out-of-bounds records.
- Database constraints and row-level security add defense-in-depth where used.

You do not need to duplicate every rule at every single layer. However, tests must verify critical boundaries are protected. If an application service is called from multiple adapters, resource permissions must not live solely inside one Controller.

### Do not treat hidden buttons as authorization

Hiding an Edit button in the View improves UX only. Users can still craft requests manually. Tests must invoke the endpoint or use case directly with an unauthorized actor to prove the server rejects it.

## 5. Horizontal access, vertical access, and IDOR/BOLA

Two common classes of authorization flaws:

**Horizontal privilege escalation** occurs when a user accesses data or actions belonging to another user at the same privilege level—for example, Alice viewing Bob's invoice by altering a URL ID.

**Vertical privilege escalation** occurs when a lower-privileged user performs actions restricted to a higher role—for example, a Student calling an enrollment approval endpoint reserved for Instructors.

IDOR (Insecure Direct Object Reference) and BOLA (Broken Object Level Authorization) describe cases where the server fails to enforce permissions when a client references objects by ID or key.

### Testing horizontal access

Set up two users and two resources:

- Alice owns profile A.
- Bob owns profile B.

Verify:

- Alice reads profile A successfully.
- Alice reading profile B is rejected per policy.
- Alice updating profile B is rejected.
- Profile B's data remains unchanged after the rejected request.
- Bob can still read profile B afterward.

That final check is vital: it proves Alice's request caused no silent mutation even if an error response was returned.

### Testing vertical access

Set up a Student and an Admin:

- Student invokes student-level endpoints successfully.
- Student invoking admin endpoints is rejected.
- Student cannot elevate their own role via the request body.
- Admin invokes admin endpoints successfully.
- Other privileges are not implicitly granted just because a user holds one valid role.

### Choosing 403 vs. 404

When an actor lacks permission to access a resource, an application may return `403 Forbidden` or `404 Not Found` per policy. Returning 404 avoids disclosing whether a resource exists. Tests should verify the chosen policy rather than assuming every application uses the same status code.

More important than the status code is that no data is returned, the operation does not execute, and zero side effects occur.

## 6. Designing an actor – resource – action test matrix

A matrix uncovers untested combinations.

| Actor | Own resource | Another user's resource | Another tenant's resource | Admin action |
|---|---|---|---|---|
| Anonymous | No private data access | No access | No access | No access |
| Student A | Permitted per policy | Denied | Denied | Denied |
| Student B | Permitted per policy | Denied | Denied | Denied |
| Instructor A | Per assigned course | Per assignment | Denied | Only assigned permissions |
| Admin | Per admin scope | Per admin scope | Per admin scope | Permitted |

You do not necessarily need one test method per cell. Choose cases covering each rule and high-risk boundary. For systems with many roles, parameterized tests can run the same scenario across multiple actors.

### Covering both action and resource

A user may be permitted to read but not update. An Instructor may view enrollments for assigned courses but not for another Instructor's course. Therefore, combine:

- Actor.
- Action: read, create, update, delete, approve, export.
- Resource: owner, tenant, state, and relationships.
- Context: session, time, or workflow state where relevant.

## 7. Testing route and method security with Spring Security

Spring Security Test lets you populate `SecurityContext` for MockMvc without running a real login flow in every test.

Annotation example:

    @WebMvcTest(AdminController.class)
    @Import(SecurityConfig.class)
    class AdminControllerTest {

        @Autowired
        MockMvc mockMvc;

        @Test
        @WithMockUser(username = "student", roles = "STUDENT")
        void studentCannotOpenAdminPage() throws Exception {
            mockMvc.perform(get("/admin/reports"))
                    .andExpect(status().isForbidden());
        }

        @Test
        @WithMockUser(username = "admin", roles = "ADMIN")
        void adminCanOpenAdminPage() throws Exception {
            mockMvc.perform(get("/admin/reports"))
                    .andExpect(status().isOk());
        }
    }

The example assumes the application returns 403 for authenticated users lacking authority. With form login, unauthenticated requests may redirect to the login page; with REST APIs, they may return 401. Assert your application's actual `AuthenticationEntryPoint` behavior.

`@WithMockUser` injects a mock user into `SecurityContext` to test authorization. It does not execute the login workflow, check password hashing, or prove session fixation and cookies are configured accurately.

### Roles and authorities

In Spring Security:

- Roles are typically mapped to authorities prefixed with `ROLE_`.
- Authorities are explicit permission strings declared directly.

Example:

    @Test
    @WithMockUser(authorities = "course:approve")
    void userWithApprovalPermissionCanApprove() throws Exception {
        mockMvc.perform(post("/courses/42/approve")
                        .with(csrf()))
                .andExpect(status().isOk());
    }

When using the `roles` attribute, Spring Security automatically adds the `ROLE_` prefix. Never pass `ROLE_ADMIN` into `roles`, as that creates a double prefix. When your application uses granular permissions, use `authorities` and test the exact permission names checked by policies.

### Using request post-processors

You can supply users per request:

    mockMvc.perform(get("/admin/reports")
            .with(user("student").roles("STUDENT")))
        .andExpect(status().isForbidden());

Or:

    mockMvc.perform(get("/courses/42")
            .with(user("reviewer")
                    .authorities(
                            new SimpleGrantedAuthority("course:read"))))
        .andExpect(status().isOk());

This is handy when a single test issues multiple requests as different actors or needs an identity with specific authorities.

## 8. Testing method security

Some applications use annotations such as `@PreAuthorize` to protect methods:

    @Service
    public class ReportService {

        @PreAuthorize("hasRole('ADMIN')")
        public Report generateMonthlyReport() {
            return reportRepository.generateMonthlyReport();
        }
    }

Method security must be enabled in application configuration, such as via `@EnableMethodSecurity`. Tests must run through the Spring proxy for annotations to take effect. Calling a plain object created with `new` in a unit test bypasses Spring's security interceptor.

You can verify:

- A user with role `ADMIN` succeeds.
- A user with role `STUDENT` is denied.
- An unauthenticated user is denied when authentication is required.
- The repository or report-generation dependency is never invoked when access is denied.

When testing method security directly, use a Spring integration test or a test context with proxies active. Unit tests for policy logic can still invoke policy objects directly.

### Do not test annotations alone

Annotations can be right while a method is invoked through an internal self-call bypassing the proxy, or a policy checks only roles while overlooking resource ownership. Combine method security tests with real use case and endpoint tests.

## 9. Testing per-resource permissions

Object-level authorization is central to preventing IDOR/BOLA vulnerabilities. Tests must create data owned by multiple actors and confirm queries and mutations are scoped by actor.

A query service might accept an actor ID and a resource ID:

    public record GetProfileQuery(
            UUID actorId,
            UUID profileId) {
    }

    @Service
    public class GetProfile {
        private final ProfileRepository profiles;
        private final ProfileAccessPolicy accessPolicy;

        public GetProfile(
                ProfileRepository profiles,
                ProfileAccessPolicy accessPolicy) {
            this.profiles = profiles;
            this.accessPolicy = accessPolicy;
        }

        public ProfileDetails execute(GetProfileQuery query) {
            Profile profile = profiles.findById(query.profileId())
                    .orElseThrow(ProfileNotFoundException::new);

            accessPolicy.checkCanView(query.actorId(), profile);

            return ProfileDetails.from(profile);
        }
    }

In some applications, queries can be scoped directly in the repository—for example, looking up by both profile ID and owner ID. That reduces the chance of accidentally loading out-of-scope records and blocks certain misrouted access paths.

    Optional<Profile> findByIdAndOwnerId(
            UUID profileId,
            UUID ownerId);

Either way, access must be determined by the application's policy. Never treat a client-supplied ID as proof of ownership.

### Tests must verify more than the response

A test for updating someone else's profile should confirm:

1. The response is denied per policy.
2. The use case or repository update is not invoked when rejected at the web layer.
3. If enforcement happens inside the Application Service, no changes are persisted.
4. Original profile data remains intact.
5. The rightful owner can still read and update their own resource.

Asserting only status 403 can miss bugs where code mutated data before discovering the permission failure.

## 10. Testing tenant isolation

In multi-tenant systems, users typically belong to a tenant or organization. Every query and command must scope data to the active tenant.

For example, Tenant A and Tenant B each have their own orders with distinct IDs. Users in Tenant A must not read, update, or delete Tenant B's orders.

### Resolve tenant from trusted sources

The tenant ID should come from the authenticated principal or security context, or from a tested tenant-resolution mechanism. Never trust a `tenantId` passed in a request body or query parameter if users can alter it arbitrarily.

Example internal command:

    public record GetInvoiceQuery(
            UUID actorId,
            UUID tenantId,
            UUID invoiceId) {
    }

Controller reads actor and tenant from the principal:

    @GetMapping("/invoices/{invoiceId}")
    public InvoiceResponse detail(
            @PathVariable UUID invoiceId,
            @AuthenticationPrincipal AppPrincipal principal) {

        InvoiceDetails details = getInvoice.execute(
                new GetInvoiceQuery(
                        principal.userId(),
                        principal.tenantId(),
                        invoiceId));

        return InvoiceResponse.from(details);
    }

Query repository can scope by tenant:

    Optional<Invoice> findByIdAndTenantId(
            UUID invoiceId,
            UUID tenantId);

### Testing tenant isolation

Create at minimum:

- User A in Tenant A.
- User B in Tenant B.
- Invoice A in Tenant A.
- Invoice B in Tenant B.

Verify:

- User A reads Invoice A successfully.
- User A cannot read Invoice B.
- User A cannot update or delete Invoice B.
- Sending Tenant B's `tenantId` in User A's request does not switch tenant context.
- User B can still read and edit Invoice B as permitted.
- Lists, searches, exports, counts, and autocompletes are all scoped by tenant.

Do not test only ID-based detail endpoints. Tenant leaks frequently appear in search, reporting, statistics, export, and secondary lookup endpoints.

### Checking keys and data constraints

For multi-tenant data, verify whether unique constraints should include tenant ID—for instance, invoice numbers may be unique per tenant rather than globally. Integration tests should confirm queries, indexes, and constraints match the tenant model.

If the database enforces row-level security, test both the database role/session configuration and how transactions set the tenant context—never rely solely on simulated repository tests.

## 11. Testing field-level authorization and mass assignment

A user may be allowed to update their display name while forbidden from changing their role, owner ID, or approval status. If requests bind directly to entities, clients can inject sensitive fields.

Example allowed request:

    public record UpdateProfileRequest(
            String displayName,
            String phoneNumber) {
    }

Keep `role`, `tenantId`, `ownerId`, and `accountStatus` out of public update DTOs whenever users are not permitted to modify them.

### Testing forbidden fields

Send a request containing an extra `role` field:

    mockMvc.perform(patch("/profiles/me")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Alice",
                  "role": "ADMIN"
                }
                """))
        .andExpect(status().is2xxSuccessful());

The example above checks updating the permitted field when the serializer ignores unknown fields. If the API chooses to reject undeclared fields, expect 400. Either way, verify afterward that Alice's role remains unchanged.

Do not treat the serializer ignoring unknown fields as sufficient proof. Tests must read back persisted state to confirm sensitive fields did not change. If a request DTO accidentally includes `role`, this test catches it.

### Testing per-field permissions

Different roles may edit different fields—for example, Instructors can edit course descriptions, while only Admins can change publication status. Separate commands or explicit per-action policies can enforce this. Tests must prove regular users cannot modify privileged fields through any API, form, or secondary endpoint.

## 12. Testing session lifecycle

A session maintains state across multiple HTTP requests. For MVC applications using session cookies, tests must verify the session lifecycle adheres to security policy.

Key milestones:

1. Before login: the caller has no authenticated `SecurityContext`.
2. After login: subsequent requests recognize the authenticated user.
3. On successful authentication: session fixation protection runs.
4. On logout: `SecurityContext` and session are cleared/invalidated per configuration.
5. On session expiration: subsequent requests are no longer treated as logged in.
6. When logging in as a different account: data and permissions from the previous user are not retained.

### Testing login

`@WithMockUser` is handy for testing authorization, yet it skips testing form login, password encoders, authentication providers, and session creation.

To test the login workflow, submit a request through the real login endpoint in the test context using a test user and the configured password encoder:

    mockMvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "test-password"))
        .andExpect(status().is3xxRedirection());

After a successful login, carry the session from the response/request to a follow-up request and confirm the identity is preserved. Exact session extraction depends on your MockMvc setup; `MockHttpSession` and `MvcResult` can preserve state across requests.

### Testing session fixation

Session fixation happens when an application keeps using a client-known session ID even after the user authenticates. An attacker may try to trick a victim into using a session ID known to the attacker.

Spring Security includes session fixation protection in standard servlet configurations. Upon successful authentication, the session ID should rotate or a new session should be created per the configured strategy.

A test should:

- Establish a session before login.
- Send a login request through the filter chain.
- Verify authentication succeeds.
- Verify the session ID changed or the old session is no longer authenticated per strategy.
- Verify subsequent requests carry the right identity.

MockMvc helps test filter behavior, while verifying container-level cookies and session IDs merits an integration test running in a real servlet container when critical to system requirements.

### Testing logout

Logout must clear or invalidate authentication state per configuration. With Spring Security, the default logout endpoint typically expects POST when CSRF protection is enabled.

Tests should:

- Log in successfully.
- Send POST logout with a CSRF token.
- Send a follow-up request using the old session.
- Verify the follow-up request is treated as anonymous or redirected to login/401.
- Verify private data is no longer accessible through the old session.

Never check only the post-logout redirect. Always test the subsequent request.

### Testing timeout

Sessions expire after a configured period of inactivity. MockMvc tests can simulate session state, though real expiration behavior depends on the servlet container and session store.

Integration tests should confirm:

- Expired sessions are rejected.
- Users are prompted to re-authenticate.
- New sessions inherit zero private data from expired sessions.
- Requests arriving after timeout receive the expected response.

You do not need to wait out real production timeouts in every test. Configure a short timeout in a test profile or simulate session invalidation, while keeping at least one integration test covering container behavior where needed.

## 13. Testing session isolation across users

Every request must run with its own matching `SecurityContext` and session. Never store current identity in static variables or singletons that another request could overwrite.

A session isolation test should create two independent sessions:

    MockHttpSession aliceSession = new MockHttpSession();
    MockHttpSession bobSession = new MockHttpSession();

After logging Alice and Bob in through separate flows, send requests with each session and verify:

- Alice's session always represents Alice.
- Bob's session always represents Bob.
- Alice's requests never return Bob's private data.
- Logging Alice out does not log Bob out.
- Mutating Alice's data does not alter what Bob sees.
- Subsequent requests never inherit principals from prior sessions.

This outlines the test structure. In real tests, run through the application's login flow and session repository rather than attaching an empty session and assuming authentication occurred.

### Concurrent testing

Some leaks appear only under concurrent requests. Run two concurrent requests with distinct principals and separate data to catch:

- Uncleaned `ThreadLocal` variables.
- MDC or `SecurityContext` leaking across threads.
- Shared mutable fields holding the current actor.
- Caches not partitioned by user or tenant.
- Repository queries missing owner/tenant filters.
- Session stores overwriting entries across two users.

Spring Security binds `SecurityContext` to the request/thread and provides integration for async tasks. Code spawning custom threads or executors must propagate context explicitly and clear it afterward.

Do not run an uncontrolled parallel test and declare the system safe. Seed isolated data, synchronize start points, and assert outcomes for each actor.

## 14. Testing CSRF alongside sessions and access control

CSRF and authorization solve different problems yet both govern state-changing requests:

- CSRF verifies the request carries a valid token bound to the current session.
- Authorization verifies the actor is permitted to perform the action on the resource.

A request must satisfy both. A valid CSRF token grants no extra privileges. An authorized user still cannot omit the CSRF token when cookie-based sessions require CSRF protection.

With MockMvc, use Spring Security Test:

    mockMvc.perform(post("/profiles/42")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Alice"
                }
                """))
        .andExpect(status().isOk());

Additional cases to test:

- Missing CSRF token: rejected before the Controller.
- Valid token but actor does not own resource: rejected by authorization.
- Authorized actor with invalid payload: returns validation error.
- Authorized actor with valid token: succeeds.
- No session: receives expected authentication challenge.

Separating these cases identifies exactly which layer failed and avoids confusing a 403 from CSRF with a 403 from authorization.

## 15. Testing with MockMvc and Spring Security Test

To use helpers like `@WithMockUser`, `user()`, `csrf()`, or `jwt()`, projects typically include the Spring Security Test dependency matching their Spring Security version.

An MVC test configuration might look like:

    @WebMvcTest(ProfileController.class)
    @Import(SecurityConfig.class)
    class ProfileControllerSecurityTest {

        @Autowired
        MockMvc mockMvc;

        @MockBean
        ProfileService profileService;

        @Test
        void anonymousUserCannotOpenPrivateProfile() throws Exception {
            mockMvc.perform(get("/profiles/me"))
                    .andExpect(status().is3xxRedirection());
        }

        @Test
        @WithMockUser(username = "alice", roles = "USER")
        void authenticatedUserCanOpenOwnProfile() throws Exception {
            when(profileService.getOwnProfile("alice"))
                    .thenReturn(new ProfileResponse("Alice"));

            mockMvc.perform(get("/profiles/me"))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.displayName").value("Alice"));
        }
    }

This is an illustrative example. Endpoint paths, responses, and `AuthenticationEntryPoint` behavior must match your application configuration. In newer Spring Boot versions, `@MockBean` can be replaced with the corresponding bean override annotation; use whichever matches your stack.

### @WithMockUser and @WithUserDetails

- `@WithMockUser` creates a mock user with the declared username, roles, or authorities.
- `@WithUserDetails` loads a user via the test context's `UserDetailsService`, useful when verifying real user mapping.
- `user()` builds an `Authentication` for an individual request.
- `jwt()` builds a mock JWT `Authentication` for OAuth2 Resource Server endpoints.

These helpers do not replace real login tests. Use them to focus on authorization, and use integration tests for authentication providers, sessions, and cookies.

### Testing JWT Resource Servers

If an API uses bearer JWTs instead of sessions, use the `jwt()` request post-processor:

    mockMvc.perform(get("/api/reports")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority("report:read"))))
        .andExpect(status().isOk());

This test verifies permissions after a JWT `Authentication` is constructed in the test. It does not verify token signatures, issuer, audience, or real decoder configuration—those require dedicated integration tests with the decoder and security config.

## 16. Testing across different layers

No single test type covers every requirement. Divide responsibilities across layers:

| Test type | Scope | What it proves |
|---|---|---|
| Policy unit test | Access policies, ownership rules | Allow/deny rules per actor and resource |
| Application service test | Use cases with fake/mock repository ports | No action executed when actor lacks permission |
| MVC slice test | Filters, routes, controllers, and responses | Authentication/authorization at the HTTP boundary |
| Persistence integration test | Repositories, ORM, database | Owner/tenant query scoping and constraints work |
| Full integration test | Login, sessions, cookies, container | Session lifecycle, fixation, logout, and timeouts |
| Concurrency test | Concurrent requests | Zero session or data leaks across actors |

### Policy unit tests

Cover owner, non-owner, admin, cross-tenant, and disallowed-state cases. Tests should run fast with no web server.

### Application service tests

Use fake repositories or mocks to confirm use cases verify permissions before writing data. When the access policy denies, verify `save` is never called.

### MVC slice tests

Verify `SecurityFilterChain`, URL authorization, integrated method security, and response status using simulated users/authorities.

### Persistence integration tests

Use an appropriate test database to verify owner- and tenant-scoped queries really restrict rows. H2 may not faithfully simulate production databases, especially for row-level security, collation, constraints, or dialect-specific SQL. Use Testcontainers or a matching integration environment for database-dependent policies.

### Full integration tests

Verify login/logout, session fixation, cookie flags, and timeouts through a servlet container. This covers behaviors MockMvc does not fully emulate.

## 17. Testing queries, caches, and background jobs

User isolation can break in places not directly visible inside Controllers.

### Repository queries

Verify every read and write query applies owner/tenant filters per policy. Include export, search, count, autocomplete, and reporting endpoints in test coverage.

### Caches

If results are cached by resource ID while data depends on user or tenant, keys missing user/tenant context can leak data. Tests should invoke the same endpoint as two actors and verify one never receives a cached response built for the other.

For instance, a dashboard cache key may need to include tenant ID and permission scope. Never use a single global key for private data.

### Background jobs and message consumers

An asynchronous task can run after the HTTP request finishes. When it needs actor or tenant context, pass the required metadata explicitly in the job/message payload and re-verify permissions or validity per policy. Never depend on the original request's `ThreadLocal` or `SecurityContext` after the request ends.

Tests should confirm a message for Tenant A never lets a worker access Tenant B's data and that context is cleared once processing finishes.

## 18. Safe, repeatable test data

Security tests require controlled data:

- Create users and resources using clearly named factories or fixtures.
- Assign distinct IDs to every user and tenant.
- Never use real accounts or production data.
- Never use real passwords or real tokens.
- Explicitly define each fixture's roles, authorities, owner, and tenant.
- Clean up data or roll back transactions according to test strategy.
- Never depend on test execution order.
- Never share mutable fixtures across parallel tests.

Good fixtures make relationships immediately clear:

    alice = user("alice", tenantA)
    bob = user("bob", tenantA)
    carol = user("carol", tenantB)

    aliceProfile = profile(owner=alice, tenant=tenantA)
    bobProfile = profile(owner=bob, tenant=tenantA)
    carolProfile = profile(owner=carol, tenant=tenantB)

From there, tests clearly express which profiles Alice may view, which are forbidden, and which tenant data must stay isolated.

## 19. Common mistakes in security testing

### Checking only that a route requires login

A route requiring an authenticated user can still expose another user's resources. Test object-level authorization.

### Checking only status 403

The right status does not prove zero side effects occurred. Read back the database or verify the repository was never invoked.

### Using a single user across all tests

Tests cannot catch horizontal access bugs without at least two actors owning separate resources.

### Using @WithMockUser to conclude sessions are secure

This annotation injects a mock `SecurityContext`. It tests neither login, session fixation, cookies, logout, nor timeouts.

### Omitting tenants in tests

Multi-tenant systems need fixtures across multiple tenants and tests for reads, writes, searches, exports, and reports.

### Testing roles alone

A role alone may not decide resource access. Test ownership, assignments, resource state, and tenant scope.

### Trusting client-supplied IDs

A valid ID does not prove permission. Tests must swap IDs to another actor's resource.

### Skipping tests for sensitive fields

Requests can inject `role`, `ownerId`, or `tenantId`. Tests must confirm the server ignores or rejects out-of-contract fields and leaves privileged data untouched.

### Using H2 for all database tests

In-memory databases may not replicate row-level security or specific constraints. Use integration tests with a compatible database when security policies rely on production database features.

### Leaking test state across tests

Shared `SecurityContext`, sessions, or fixtures can make results order-dependent. Clear contexts, sessions, and data after each test, and explicitly test parallel scenarios.

## 20. Workflow for building an access control and session test suite

When adding an MVC feature, follow this sequence:

1. Build an actor, action, resource, and tenant matrix.
2. Identify public, authenticated, and restricted endpoints.
3. Define policies at object, field, and tenant levels.
4. Create fixtures with at least two users and two data scopes where needed.
5. Write positive tests for authorized actors.
6. Write negative tests for anonymous callers, non-owners, lower roles, and other tenants.
7. Verify denied requests neither read nor mutate out-of-scope data.
8. Test CSRF alongside authorization for cookie-session state-changing requests.
9. Test login, session rotation, logout, and timeouts using appropriate tests.
10. Add persistence integration tests for query filters and constraints.
11. Verify caches, exports, searches, and background jobs preserve context properly.
12. Run controlled parallel tests to uncover context leaks.

## 21. Pre-release checklist

- Anonymous users cannot access private endpoints.
- Authenticated users lacking required roles/authorities are denied.
- Users cannot read, edit, or delete another user's resources.
- Object-level permissions are enforced in the appropriate use case or policy.
- Tenant context is derived from authenticated sources, never trusting arbitrary client-sent tenant IDs.
- Lists, searches, counts, exports, and reports are scoped by owner/tenant.
- `role`, `ownerId`, and `tenantId` cannot be modified via mass assignment.
- Denied requests produce no side effects.
- One user's session cannot be used for another user.
- Session IDs are protected on login per session fixation policy.
- Logout invalidates reuse of the old session.
- Session timeouts are handled properly.
- CSRF and authorization are tested both independently and in combination.
- Caches and async jobs do not leak data across actors.
- Tests use mock data, are order-independent, and are repeatable.

## Conclusion

Testing access control and user isolation must prove the server lets actors perform actions only on authorized resources within their proper data scope. Authentication establishes identity; authorization enforces permissions by route, method, object, field, and tenant. Session lifecycle management ensures identities are never retained or misapplied across requests and users.

In MVC, Spring Security Test and MockMvc verify filters, routes, and method security; unit tests verify policies; and integration tests validate real queries, transactions, and sessions. Combining test layers, testing multiple actors across multiple scopes, and confirming rejected requests trigger zero side effects catches IDOR/BOLA, privilege escalation, and data leaks before release.
