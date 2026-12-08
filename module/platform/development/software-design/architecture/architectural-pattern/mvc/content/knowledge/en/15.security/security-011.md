# Testing Unauthorized Access and Data Leakage

An MVC application can authenticate users successfully and still leak data if permission checks are incomplete. For example, a logged-in user alters an order ID in the URL to view someone else's order; a regular employee invokes an admin endpoint; or an API returns an entire entity, exposing internal emails, private addresses, or status fields never intended for the client.

**Testing unauthorized access and data leakage** verifies that every request executes only when identity and permissions match, and that responses contain only data the caller is permitted to view. In the **Model–View–Controller (MVC)** architecture, this spans security filters, Controllers, business services, data queries, and View/API contracts. Checking at only one layer is rarely sufficient.

This lesson focuses on building permission matrices, testing horizontal and vertical access violations, detecting IDOR/BOLA, inspecting returned data, and writing negative and positive tests for web applications. The goal is turning security policies into repeatable test cases.

## 1. Distinguishing Authentication and Authorization

Two questions must be answered for every request:

- **Authentication:** Who is sending the request? Can the application verify that identity?
- **Authorization:** Is this identity allowed to perform the action on the specific resource?

Successfully logging in proves only that the application recognizes the user. It does not mean they can view every order, edit every profile, or invoke every feature.

Examples:

| Scenario | Expected Outcome |
|---|---|
| Unauthenticated request to a private endpoint | Rejected or redirected to login per application type |
| Regular user accessing an admin-only feature | Rejected |
| User A viewing a resource owned by User B | Rejected per object access policy |
| User A viewing their own resource | Allowed if role and state satisfy policy |
| Administrator accessing an admin feature | Allowed if the account holds the matching permission |

For APIs, unauthenticated requests typically receive `401`; authenticated users lacking permissions typically receive `403`. Applications may return `404` consistently to hide a resource's existence per policy. For HTML applications, unauthenticated requests may redirect to a login page.

## 2. Protection Layers in an MVC Application

Never place all security inside a single check in the Controller. A request may pass through multiple layers:

1. Filters or security middleware authenticate the request and establish the security context.
2. URL rules verify endpoint-level access permissions.
3. The Controller receives the request and invokes the use case.
4. The application service checks permissions on the action or resource.
5. The repository queries data within the permitted user or tenant scope.
6. DTOs/View Models restrict returned fields.

~~~mermaid
flowchart TD
    R[HTTP request] --> F[Security Filter]
    F -->|Unauthenticated| U[401 or login redirect]
    F -->|Authenticated| P[URL / Method Authorization]
    P -->|Insufficient permission| D[403 or 404 per policy]
    P -->|Allowed into endpoint| C[Controller]
    C --> A[Application Service]
    A --> O[Object-level permission check]
    O -->|Unauthorized| X[Deny]
    O -->|Authorized| Q[Scoped Repository query]
    Q --> M[DTO / View Model]
    M --> V[Safe HTML or JSON]
~~~

Each layer addresses a distinct risk:

- Filters and URL authorization guard entry gates.
- Method/service authorization guards business operations.
- Object-level permission checks protect individual records.
- User/tenant-scoped queries reduce accidental over-fetching.
- DTOs and View Models restrict field exposure.

These layers reinforce one another. An endpoint requiring `ADMIN` can still harbor horizontal access flaws if a user holding that role is only allowed to manage a specific subset of resources.

## 3. Building a Permission Matrix Before Writing Tests

An authorization matrix enumerates actors, resources, actions, and expected outcomes. It uncovers overlooked cases such as authenticated users who are not owners.

Order feature example:

| Actor | View Own Order | View Others' Orders | Cancel Own Order | Manage All Orders |
|---|---:|---:|---:|---:|
| Anonymous | Deny | Deny | Deny | Deny |
| Customer A | Allow | Deny | Per order state | Deny |
| Customer B | Allow | Deny | Per order state | Deny |
| Support agent | Per support scope | Per support scope | Per policy | Not by default |
| Administrator | Allow | Allow | Per policy | Allow |

The matrix must reflect the product's actual policies. For example, support staff may view orders in their assigned region, yet lack permission to view all orders. State that scope explicitly instead of assuming a generic role grants universal access.

For each cell or row in the matrix, write:

- A positive test confirming permitted actions succeed.
- One or more negative tests confirming forbidden actions are rejected.
- Assertions verifying responses leak no out-of-scope data.
- Assertions confirming persisted state remains unchanged when rejected.

## 4. Vertical and Horizontal Unauthorized Access

### 4.1. Vertical Privilege Escalation

Vertical privilege escalation occurs when a lower-privileged user executes functionality reserved for a higher role.

Examples:

- A customer invokes an account-locking endpoint.
- A regular employee opens an administrative page.
- An unauthorized user changes product prices.
- A request appends `role=ADMIN` to a profile-update payload.

Tests must verify both HTML endpoints and APIs, as well as operations callable directly without going through the UI.

### 4.2. Horizontal Privilege Escalation

Horizontal privilege escalation occurs when users with the same role access one another's data.

Examples:

- Customer A swaps `orderId` in the URL to view Customer B's order.
- A user swaps `userId` in the request body to update someone else's profile.
- One tenant reads reports belonging to another tenant.

Role checks alone cannot prevent this flaw. The system must verify permission on the specific object, typically using authenticated identity, ownership, shared relationships, or tenant context.

## 5. What Are IDOR and BOLA?

**IDOR (Insecure Direct Object Reference)** is a flaw where an application uses a client-supplied identifier to access an object without verifying whether the caller is authorized for that object.

**BOLA (Broken Object Level Authorization)** is the common term in API security for missing object-level authorization. Both terms emphasize the same flaw: knowing an ID does not grant permission to access a resource.

Endpoint example:

~~~http
GET /api/orders/10042
~~~

If the application simply loads the order by ID:

~~~java
Order order = orderRepository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
return mapper.toResponse(order);
~~~

then a user can try substituting `10042` with other IDs. UUIDs are harder to guess than sequential integers, yet they are not an authorization control. Identifiers cannot substitute for permission checks.

### 5.1. Enforcing Ownership at the Query Layer

A clear approach is scoping queries by both resource ID and owner identity:

~~~java
public interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndOwnerId(Long id, Long ownerId);
}
~~~

The query service receives the user ID from the authenticated security context:

~~~java
@Transactional(readOnly = true)
public OrderDetailView getVisibleOrder(Long orderId, Long currentUserId) {
    Order order = orderRepository
            .findByIdAndOwnerId(orderId, currentUserId)
            .orElseThrow(OrderNotFoundException::new);

    return mapper.toDetailView(order);
}
~~~

Never read `currentUserId` from a query parameter or client-supplied body. Identity must come from the verified principal/security context. If staff or delegates must also be supported, extend policy via an explicit authorization service.

### 5.2. Checking Permissions After Loading the Object

Another approach loads the object and then invokes an authorization policy:

~~~java
Order order = orderRepository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

authorizationService.checkCanRead(currentUser, order);
return mapper.toDetailView(order);
~~~

This fits policies richer than a single owner ID check. Ensure every access path to the object passes through the check, including other use cases like exports, file downloads, or background operations.

## 6. URL and Method Authorization in Spring Security

Spring Security can protect endpoints by role or authority. Example:

~~~java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/", "/login", "/assets/**").permitAll()
                        .requestMatchers("/admin/**").hasRole("ADMIN")
                        .requestMatchers("/account/**").authenticated()
                        .anyRequest().denyAll()
                )
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
~~~

In this example, only the home page, login page, and static assets are public; admin paths require the `ADMIN` role, account paths require an authenticated user, and undeclared routes are denied by default. Real configurations must add CSRF, session policies, API authentication, and other controls suited to the application. Never mark an endpoint `permitAll` merely because the Controller intends to check permissions later.

Method security can guard use cases:

~~~java
@PreAuthorize("hasAuthority('ORDER_CANCEL')")
public void cancelOrder(Long orderId, Long currentUserId) {
    // Permission on the specific order still must be checked.
}
~~~

The `ORDER_CANCEL` authority states what category of action the actor may perform. The service still must check order state and permissions on the specific `orderId`. Functional roles/authorities and object-level permissions are two separate checks.

## 7. Never Trust Client-Supplied userId, role, or tenantId

A common flaw is relying on request fields to identify who is performing an operation:

~~~java
@PostMapping("/api/profile")
public void update(@RequestBody ProfileUpdateRequest request) {
    profileService.update(request.userId(), request.displayName());
}
~~~

If clients can choose `userId`, they can try updating someone else's profile. Likewise, never trust `role`, `isAdmin`, `ownerId`, `accountBalance`, or `tenantId` sent by the client.

Obtain the actor from the security context:

~~~java
@PostMapping("/api/profile")
public void update(
        @AuthenticationPrincipal AppPrincipal principal,
        @Valid @RequestBody ProfileUpdateRequest request
) {
    profileService.updateOwnProfile(
            principal.userId(),
            request.displayName()
    );
}
~~~

The Request DTO contains only editable fields:

~~~java
public record ProfileUpdateRequest(
        @NotBlank @Size(max = 100) String displayName
) {}
~~~

If changing email or phone number is required, define a dedicated use case with additional verification. Never accept roles, owner IDs, or internal state in ordinary profile-update DTOs.

## 8. Testing Tenant Isolation

In multi-tenant applications, access must typically be scoped to the user's tenant. Holding a valid role in Tenant A does not grant permission to read Tenant B's data.

Example:

- Tenant A has its own customers, orders, and invoices.
- A Tenant A user sends a request targeting an invoice ID belonging to Tenant B.
- The application must deny the request and reveal no invoice information.

The tenant ID must come from the security context or a trusted tenant-routing mechanism. Never rely on a query parameter `tenantId` as the sole authority scoping queries.

A tenant-scoped query:

~~~java
Optional<Invoice> findByIdAndTenantId(
        UUID invoiceId,
        UUID trustedTenantId
);
~~~

Tests should set up at least two tenants, each with distinct users and data. Then verify Tenant A users cannot read, update, delete, or export Tenant B data. Test both list queries and detail endpoints; occasionally detail endpoints are protected while aggregate reports omit the tenant filter.

## 9. Data Leakage Through Responses

A request may be properly authorized and still return excessive data. For instance, a Controller returns an entity directly:

~~~java
@GetMapping("/api/profile")
public UserEntity profile(@AuthenticationPrincipal AppPrincipal principal) {
    return userRepository.findById(principal.userId()).orElseThrow();
}
~~~

An entity may carry password hashes, verification tokens, internal statuses, support notes, or relationships not meant for clients. Serializers can expose these fields in JSON unless constrained.

Create a Response DTO containing only permitted fields:

~~~java
public record ProfileResponse(
        String displayName,
        String publicEmail,
        String avatarUrl
) {}
~~~

A mapper converts the entity to the DTO per public contract:

~~~java
public ProfileResponse toResponse(UserEntity user) {
    return new ProfileResponse(
            user.getDisplayName(),
            user.getPublicEmail(),
            user.getAvatarUrl()
    );
}
~~~

Do not rely on hiding a field in the UI. Once a field exists in JSON or HTML, users can inspect it with DevTools or HTTP clients. Data must be restricted when building the response on the server.

## 10. Checking Leakage Across HTML, JSON, and Files

Different response channels can leak data in different ways:

| Channel | Leakage Risks to Check |
|---|---|
| JSON API | Entity serialization, internal fields, nested relations, another user's data |
| HTML View | Sensitive data in DOM, hidden inputs, HTML comments, inline scripts, or `data-*` attributes |
| File download | Downloading invoices, reports, or images belonging to another user |
| Error response | Stack traces, SQL, class names, request data |
| Export/report | Queries missing owner or tenant predicates |
| Cache | Private responses cached and served to another user |
| Log/trace | Tokens, cookies, personal data, or request bodies |

Inspect HTML by examining raw response source/DOM, not just visual rendering. Inspect JSON by asserting permitted fields are present and sensitive fields are absent. For files, verify metadata, filenames, content, and access permissions.

## 11. Testing Unauthorized Access with MockMvc

Spring Security Test provides annotations such as `@WithMockUser` to execute requests under a simulated identity. Tests must verify both authorized and unauthorized users.

Admin-only endpoint example:

~~~java
@WebMvcTest(AdminReportController.class)
@Import(SecurityConfiguration.class)
class AdminReportAuthorizationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "customer-a", roles = "CUSTOMER")
    void customerCannotOpenAdminReport() throws Exception {
        mockMvc.perform(get("/admin/reports"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "admin-a", roles = "ADMIN")
    void administratorCanOpenAdminReport() throws Exception {
        mockMvc.perform(get("/admin/reports"))
                .andExpect(status().isOk());
    }
}
~~~

This illustrates testing URL roles. Real setups may redirect unauthenticated users to a login page instead of returning `401`/`403`; assert against your chosen HTML or API contract. The positive test for admin is crucial: it proves the endpoint still works for authorized actors rather than blocking everyone.

## 12. Testing IDOR/BOLA with Two Users

To test ownership enforcement, prepare at least two users and two resources:

- Customer A owns Order A.
- Customer B owns Order B.
- Customer A is permitted to view Order A.
- Customer A is not permitted to view Order B.

Query service test example:

~~~java
@DataJpaTest
class OrderOwnershipQueryTest {

    @Autowired
    OrderRepository orderRepository;

    @Test
    void userCannotLoadAnotherUsersOrder() {
        Long ownerA = 10L;
        Long ownerB = 20L;
        Order orderB = persistOrder(ownerB);

        Optional<Order> result = orderRepository
                .findByIdAndOwnerId(orderB.getId(), ownerA);

        assertThat(result).isEmpty();
    }
}
~~~

MVC integration tests should verify HTTP behavior and response bodies:

~~~java
@Test
@WithMockUser(username = "customer-a", roles = "CUSTOMER")
void customerCannotReadAnotherUsersOrder() throws Exception {
    mockMvc.perform(get("/api/orders/{id}", orderOwnedByB))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                    not(containsString("customer-b@example.test"))
            ));
}
~~~

This example uses `404` to hide resource existence. If your application policy chooses `403`, assert `403` consistently. Critically, the response must not contain the other user's order data.

## 13. Testing Sensitive Field Leakage

Response tests should verify both that allowed fields are present and forbidden fields are absent.

JSON example:

~~~java
@Test
@WithMockUser(username = "customer-a", roles = "CUSTOMER")
void profileResponseContainsOnlyPublicFields() throws Exception {
    mockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.displayName").exists())
            .andExpect(jsonPath("$.publicEmail").exists())
            .andExpect(jsonPath("$.passwordHash").doesNotExist())
            .andExpect(jsonPath("$.role").doesNotExist())
            .andExpect(jsonPath("$.internalNotes").doesNotExist());
}
~~~

When a field must never appear, also check nested paths. For instance, `account.owner.email` can leak an email even if `ownerEmail` does not exist at the root.

For HTML, check the response body string:

~~~java
mockMvc.perform(get("/account"))
        .andExpect(status().isOk())
        .andExpect(content().string(
                not(containsString("passwordHash"))
        ))
        .andExpect(content().string(
                not(containsString("internalNotes"))
        ));
~~~

This test does not replace XSS or escaping tests. It verifies specific sensitive values are not rendered into responses.

## 14. Testing That Rejected Requests Leave Data Unchanged

A rejected request must produce no side effects. For example, Customer A tries to cancel Customer B's order. The test should assert not only the HTTP status, but also that the order's state remained intact.

~~~java
@Test
@WithMockUser(username = "customer-a", roles = "CUSTOMER")
void forbiddenCancelDoesNotChangeOrderState() throws Exception {
    mockMvc.perform(post("/api/orders/{id}/cancel", orderOwnedByB)
                    .with(csrf()))
            .andExpect(status().isNotFound());

    Order reloaded = orderRepository.findById(orderOwnedByB).orElseThrow();
    assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
}
~~~

With Spring Security CSRF enabled, POST tests must attach a valid CSRF token to reach endpoint authorization. Without a token, the CSRF filter blocks the request before object-level authorization runs, so the test would not prove object-level checks work.

## 15. Testing CSRF and CORS for Their Proper Purposes

CSRF and CORS solve separate problems:

- **CSRF:** prevents external sites from abusing an authenticated browser to trigger unintended actions via user cookies/sessions.
- **CORS:** specifies whether browsers allow JavaScript on another origin to read responses.

CORS is not an authorization mechanism and does not block unauthorized requests. Non-browser clients can call APIs directly. CSRF tests must verify state-changing requests missing tokens are rejected when using cookie/session authentication.

Example:

~~~java
@Test
@WithMockUser
void postWithoutCsrfTokenIsRejected() throws Exception {
    mockMvc.perform(post("/account/email")
                    .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
}

@Test
@WithMockUser
void postWithCsrfTokenReachesApplication() throws Exception {
    mockMvc.perform(post("/account/email")
                    .with(csrf())
                    .param("email", "new@example.test"))
            .andExpect(status().is3xxRedirection());
}
~~~

Exact results depend on controller and configuration. Tests with tokens prove requests clear the CSRF filter; keep separate tests for user permissions and validation.

## 16. Testing Permissions on File Downloads and Exports

File download endpoints are often overlooked because URLs may contain filenames or document codes:

~~~http
GET /documents/invoice-1001.pdf
~~~

Checking only that the user is logged in is insufficient. Before returning the file, the application must verify permission on the document, related invoice, and tenant scope.

Tests should cover:

- Owners can download their own files.
- Other users cannot download those files.
- Unauthorized users cannot guess URLs and download files.
- Temporary files or signed URLs enforce appropriate lifetimes and scopes.
- Responses never disclose internal storage paths.
- Filenames and `Content-Disposition` contain no arbitrary values enabling header injection.

For CSV/XLSX exports, verify source queries enforce owner/tenant predicates and export only allowed columns. Never expose a system-wide export endpoint and hide rows with browser-side JavaScript.

## 17. Caching Can Leak Data Between Users

An improperly cached private response can be served to another user. This risk appears in browser caches, reverse proxies, CDNs, or application caches.

For personal data or session-dependent responses, define caching policies explicitly. Example:

~~~http
Cache-Control: private, no-store
~~~

Not every private response requires `no-store`; policies depend on data sensitivity and performance goals. However, never let shared caches store personal responses without proper cache keys and controls. Never implicitly key caches on cookies or `Authorization` headers unless the caching infrastructure supports those policies explicitly.

Tests can request the same URL sequentially as two distinct users and verify the second response contains none of the first user's data. Verify both cache headers and CDN/reverse-proxy behavior in integrated environments.

## 18. Testing Logs and Error Responses Against Leakage

Even when primary HTML/JSON responses are clean, sensitive data can surface in:

- Stack traces or exception messages returned to clients.
- Request/response logs.
- Trace spans and baggage.
- Debug headers or correlation metadata.
- Redirect URLs and query strings.
- Validation messages echoing rejected values.

Plant sentinel strings in tests—such as `PRIVATE_MARKER_42`—and assert they never appear in unauthorized responses. For logs, use test appenders or controlled log inspection to confirm tokens, passwords, and session IDs are stripped.

Trace IDs can be returned to users for support lookup, yet trace IDs are not credentials. Never treat them as authorization to read logs or resources.

## 19. Designing a Test Suite from the Permission Matrix

A test suite can be structured by actor, action, and resource relationship:

| Test Group | Identity | Resource | Action | Verification Target |
|---|---|---|---|---|
| Anonymous | Unauthenticated | Private resource | Read | `401` or login redirect |
| Low privilege | Customer | Admin feature | Read/modify | `403` |
| Owner | Customer A | A's order | Read | Success, permitted data only |
| Non-owner | Customer A | B's order | Read | `403`/`404`, no data leaked |
| Non-owner | Customer A | B's order | Update/delete | Rejected, data unchanged |
| Cross-tenant | Tenant A user | Tenant B resource | Any operation | Rejected, no data leaked |
| Authorized admin | Admin | In-scope resource | Manage | Succeeds per policy |

For each endpoint, test:

1. Missing credentials.
2. Valid credentials with insufficient role.
3. Sufficient role without object-level access.
4. Authorized object-level access.
5. Payloads with fields outside the allowlist.
6. Responses excluding sensitive fields.
7. Rejected requests leaving state unchanged.

Not every endpoint needs every combination. Prioritize endpoints handling personal data, finances, administration, state mutations, and ID-addressed resources.

## 20. Common Testing Mistakes

### Testing Only Unauthenticated Users

This misses horizontal flaws between two authenticated users. Always test both owners and non-owners.

### Testing Only Roles Without Object Permissions

Two users sharing the `CUSTOMER` role still own separate data. Verify ownership or sharing relationships.

### Relying on Hard-to-Guess IDs Instead of Authorization

UUIDs or random codes merely make guessing harder; they do not prove the caller has permission.

### Checking Only Status Codes

A `404` response body might still leak partial data. Tests must inspect bodies, headers, and post-request persisted state.

### Skipping Positive Tests

If everything gets blocked, negative tests still pass. Prove authorized users can still complete legitimate workflows.

### Mocking Away the Authorization Layer

If mocked services always return data, Controller tests bypass real policies. Include service/repository tests and integration tests using real security configurations.

### Omitting CSRF Tokens in POST Tests

Requests may be rejected by the CSRF filter before reaching authorization checks. Include valid tokens when testing object permissions; keep dedicated tests for CSRF.

### Testing the UI Instead of Real Responses

Hiding buttons in the UI does not protect endpoints. Users can call URLs or APIs directly. Verify server-side requests and responses.

## 21. MVC Security Review and Testing Checklist

- [ ] Distinguished authentication from authorization.
- [ ] Created an authorization matrix for actors, resources, and actions.
- [ ] Protected private endpoints in security filters or equivalent layers.
- [ ] Enforced object-level permissions rather than relying on roles alone.
- [ ] Sourced user IDs and tenant IDs from trusted security context.
- [ ] Rejected client-supplied roles, `ownerId`, prices, or statuses.
- [ ] Restricted input DTOs to editable fields only.
- [ ] Used response DTOs/View Models without exposing internal entities.
- [ ] Tested anonymous, low-privilege, owner, non-owner, and authorized actors.
- [ ] Tested IDOR/BOLA across reads, updates, deletes, and exports.
- [ ] Verified rejected requests produce no side effects.
- [ ] Tested tenant isolation if the application is multi-tenant.
- [ ] Verified HTML, JSON, file downloads, error responses, and logs appropriately.
- [ ] Tested CSRF separately when using cookie/session authentication.
- [ ] Verified caches do not share private responses across users.
- [ ] Verified both permitted fields present and forbidden fields absent.

## Conclusion

MVC security testing must verify both permission to invoke an endpoint and permission to access specific resources. Use an authorization matrix to cover unauthenticated callers, insufficient roles, owners, non-owners, and distinct tenants. Hard-to-guess IDs, hidden buttons, and valid roles never replace object-level permission checks. Beyond status codes, verify HTML/JSON/file responses, database state after rejected requests, caching, and logs. When Controllers, business services, repositories, and DTOs enforce clear boundaries together, the application reduces unauthorized access and data leakage.
