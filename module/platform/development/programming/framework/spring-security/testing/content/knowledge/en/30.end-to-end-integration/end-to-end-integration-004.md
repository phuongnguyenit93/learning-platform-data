# Combining HTTP-Layer Testing with Data-Store Side Effects

In the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module, a security test should not stop at confirming HTTP `200`, `401`, or `403`. For data-writing endpoints, a more critical question is: **did an allowed request actually persist the right data, and did a rejected request definitely avoid making any unauthorized changes?** A controller that returns `403 Forbidden` after already updating the database before checking permissions is still a severe security flaw. Conversely, an endpoint returning `200 OK` while its transaction rolls back or the save operation fails to run is also a business bug that status-only tests miss.

This lesson demonstrates combining `spring-security-test` with **database integration tests** on **Servlet/MockMvc** and **Reactive/WebTestClient** applications. Learners verify authentication, authorization, `SecurityContext`, JWT/OAuth2/OIDC fixtures, post-commit data, insufficient-privilege or cross-tenant cases, and side effects such as audit/outbox records. The focus is on **permitted and rejected** cases observable in both HTTP **and the data store**, without needing deployment-environment accounts, keys, or tokens.

## 1. A Two-Part Test Contract: HTTP and Persistent State

Consider an API `POST /api/orders/{id}/approve` that only allows principals with the `SCOPE_orders.approve` authority and only permits approving orders belonging to the principal's own tenant. The initial order status is `PENDING`; upon successful approval, the status becomes `APPROVED` and the system writes an `ORDER_APPROVED` outbox record to publish an event after commit.

```mermaid
flowchart TD
    A[HTTP POST /api/orders/id/approve] --> B[Spring Security filter chain]
    B --> C{Authenticated?}
    C -- No --> R1[401: no DB change]
    C -- Yes --> D{Has SCOPE_orders.approve?}
    D -- No --> R2[403: no DB change]
    D -- Yes --> E{Order belongs to principal's tenant?}
    E -- No --> R3[404: no DB change]
    E -- Yes --> F[Service @Transactional]
    F --> G[Update order and write outbox]
    G --> H[Commit transaction]
    H --> R4[200: verify order and outbox post-commit]
```

With this illustrative policy, each test has **two sets of assertions**:

| Scenario | HTTP response | Order state after request | Outbox after request |
| --- | --- | --- | --- |
| Missing token | 401 | Remains `PENDING` | No new event |
| Authenticated, missing `SCOPE_orders.approve` | 403 | Remains `PENDING` | No new event |
| Has authority, but order belongs to another tenant | 404 | Other tenant's order remains `PENDING` | No new event |
| JWT missing or invalid required `tenant_id` | 403 per illustrative policy | No order change | No new event |
| Has authority, matching tenant, order is `PENDING` | 200, body returns `APPROVED` | Changed to `APPROVED` **in DB** | Exactly one corresponding event |
| Called again when order is already `APPROVED` | 409 per illustrative policy | Remains `APPROVED` | No extra event published |

**Note:** Returning `404` for another tenant's resource is a design choice to avoid leaking ID existence. A system may also choose `403`, provided it is applied consistently. `401` in the table assumes a bearer-token API with an authentication entry point returning 401; form-login apps may redirect instead. The goal is not to force every application to use the same status codes, but to test **both the HTTP contract and storage consequences**.

## 2. Four Testing Layers and What They Do Not Prove

| Test layer | Typical tools | What it can prove | What it does not prove on its own |
| --- | --- | --- | --- |
| Service unit test | JUnit, Mockito | Business branches, whether collaborators are called | HTTP security filters, transactions, and real database writes |
| HTTP security test with mock principal | `MockMvc` + `jwt()`/`@WithMockUser`, or `WebTestClient` + `mockJwt()` | Authentication/authorization in the app pipeline and response | Token signature, expiry, issuer; commit outcome if repository is mocked |
| HTTP + database integration | `@SpringBootTest`, `MockMvc`/`WebTestClient`, test database | HTTP status, method security, transaction, actual persisted state, outbox | Real network/auth provider if using mock principals |
| HTTP over real server + valid test provider/token | Random port, HTTP client, test-signed JWT or IdP stub, real test database | HTTP filters running over socket, decoder/introspection, durable storage, and response | Should not be extrapolated to production accounts/providers |

To test **data-store side effects**, do not `@MockBean`/`@Mock` the very repository the test needs to observe. `verify(repository).save(...)` only shows a method call occurred; **it does not confirm the transaction committed, SQL executed cleanly, constraints passed, or data reads back accurately**. You may mock an unrelated external API to isolate the environment, but the repository and transaction path in the test's scope should be real.

A complete security test suite typically layers complementary approaches: fast mock-principal tests for authorization, real-database tests for side effects, and a smaller group of tests using test-key-signed bearer tokens or OIDC/OAuth2 provider stubs to verify end-to-end authentication mechanisms.

## 3. Domain Example: Orders and Transactional Outbox

Using Spring Data JPA on Servlet. The two entities below are streamlined to focus on the properties under test, backed by a **test-profile** database:

```java
@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    PurchaseOrder(String tenantId) {
        this.tenantId = tenantId;
        this.status = "PENDING";
    }

    Long getId() { return id; }
    String getStatus() { return status; }
    void setStatus(String status) { this.status = status; }
}

@Entity
@Table(name = "approval_outbox")
class ApprovalOutbox {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private Long orderId;

    @Column(nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String eventType;

    protected ApprovalOutbox() {}

    ApprovalOutbox(Long orderId, String tenantId, String eventType) {
        this.orderId = orderId;
        this.tenantId = tenantId;
        this.eventType = eventType;
    }

    Long getOrderId() { return orderId; }
    String getEventType() { return eventType; }
}
```

Real repositories for tests are Spring Data JPA beans, not Mockito stubs:

```java
interface PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long> {
    Optional<PurchaseOrder> findByIdAndTenantId(Long id, String tenantId);
}

interface ApprovalOutboxRepository extends JpaRepository<ApprovalOutbox, Long> {
    long countByOrderId(Long orderId);
    List<ApprovalOutbox> findByOrderId(Long orderId);
}

record OrderView(Long id, String status) {}
```

When `PurchaseOrder` is loaded from the repository inside a transaction, JPA dirty checking can persist `setStatus(...)` when the transaction flushes/commits. `outbox.save(...)` inserts an event record **within the same transaction**. The benefit of an outbox is that the system can publish events post-commit without making direct HTTP/message calls while the transaction is still uncertain. Tests in this lesson verify the outbox record, **not assuming delivery to a message broker has been proven**.

If a domain has multiple state transitions, use enums, versioning/optimistic locking, and corresponding DB constraints; string literals `PENDING`/`APPROVED` are used simply to keep the lesson easy to follow.

## 4. Service: Checking Authority, Tenant, and Two Changes in One Transaction

A service can use `@PreAuthorize` for authorities, while querying the order by both ID and tenant blocks cross-tenant access:

```java
@Service
class OrderApprovalService {

    private final PurchaseOrderRepository orders;
    private final ApprovalOutboxRepository outbox;

    OrderApprovalService(PurchaseOrderRepository orders,
                         ApprovalOutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_orders.approve')")
    public OrderView approve(Long orderId, String tenantId) {
        PurchaseOrder order = orders.findByIdAndTenantId(orderId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));

        if ("APPROVED".equals(order.getStatus())) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Order already approved");
        }

        order.setStatus("APPROVED");
        outbox.save(new ApprovalOutbox(
            order.getId(), tenantId, "ORDER_APPROVED"));

        return new OrderView(order.getId(), order.getStatus());
    }
}
```

`@PreAuthorize` only works when **method security is enabled** and `OrderApprovalService` is invoked through a Spring proxy. `@Transactional` uses the real transaction manager, and repository calls must participate in the same transaction. Direct invocation via `new OrderApprovalService(...)` will not prove either security or transaction aspects work.

Here, the permission check executes before accessing the database from the method body; tenant scoping is enforced **directly inside the query** `findByIdAndTenantId`. This provides defense against IDOR/BOLA flaws: a principal might know another order's ID, yet still cannot read or modify it. Never accept `tenantId` from the request body and trust it as proof of ownership; use a verified claim or validated tenant in the security context.

### Controller extracting the tenant from the authenticated JWT

```java
@RestController
class OrderApprovalController {

    private final OrderApprovalService service;

    OrderApprovalController(OrderApprovalService service) {
        this.service = service;
    }

    @PostMapping("/api/orders/{id}/approve")
    OrderView approve(@PathVariable Long id,
                      @AuthenticationPrincipal Jwt jwt) {
        Object rawTenant = jwt.getClaim("tenant_id");
        if (!(rawTenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Invalid tenant claim");
        }
        return service.approve(id, tenantId);
    }
}
```

In this example, `Jwt` is the principal of an **OAuth2 Resource Server accepting bearer JWTs**, not an `OidcUser` from OAuth2 Login. The `tenant_id` claim comes from an authentication already established by Spring Security; production also requires configuring **real token decoding and validation** so client-tampered data is never trusted. The test suite below uses `jwt()` to simulate that authentication and test the downstream logic.

## 5. Security Filter Chain and Required Test Configuration

For a completely stateless API using bearer tokens (without cookies/sessions for authentication), an illustrative Servlet configuration:

```java
@Configuration
@EnableMethodSecurity
class OrderApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sessions -> sessions
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                    .authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

**Do not disable CSRF just to make POST tests pass.** This example intentionally disables CSRF because the contract assumes endpoints accept only bearer tokens via `Authorization` and do not use cookie-based authentication. If the real application uses sessions/form login, keep CSRF protection enabled and use `.with(csrf())` in appropriate tests; without CSRF, requests may get 403 **before** reaching the authorization logic under test.

With `@SpringBootTest` and `@AutoConfigureMockMvc`, Spring Security filters are applied unless explicitly disabled. When constructing `MockMvcBuilders` manually, configure security properly, typically with `.apply(springSecurity())`. Verify with an anonymous 401 case and a missing-authority 403 case to catch bypassed filter chains.

## 6. MockMvc + Real Database: Verifying Successful Outcomes

Use an isolated test database with proper schema/migrations and real Spring Data JPA repositories. This is the test skeleton **using the entities and service above**:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class OrderApprovalIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired PurchaseOrderRepository orders;
    @Autowired ApprovalOutboxRepository outbox;

    // Only supplies the decoder bean needed for context startup.
    // .with(jwt()) requests do not execute this JwtDecoder.
    @MockBean JwtDecoder jwtDecoder;

    private PurchaseOrder tenantAOrder;
    private PurchaseOrder tenantBOrder;

    @BeforeEach
    void seedData() {
        outbox.deleteAll();
        orders.deleteAll();
        tenantAOrder = orders.saveAndFlush(new PurchaseOrder("tenant-a"));
        tenantBOrder = orders.saveAndFlush(new PurchaseOrder("tenant-b"));
    }

    @AfterEach
    void cleanUp() {
        outbox.deleteAll();
        orders.deleteAll();
    }

    @Test
    void authorizedRequestPersistsOrderAndOutbox() throws Exception {
        mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId())
                .with(jwt().jwt(token -> token
                    .subject("fixture-approver")
                    .claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.approve"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(tenantAOrder.getId()))
            .andExpect(jsonPath("$.status").value("APPROVED"));

        assertEquals("APPROVED", orders.findById(tenantAOrder.getId())
            .orElseThrow().getStatus());
        assertEquals("PENDING", orders.findById(tenantBOrder.getId())
            .orElseThrow().getStatus());

        assertEquals(1L, outbox.countByOrderId(tenantAOrder.getId()));
        assertEquals("ORDER_APPROVED", outbox
            .findByOrderId(tenantAOrder.getId()).get(0).getEventType());
        assertEquals(0L, outbox.countByOrderId(tenantBOrder.getId()));
    }
}
```

The classes/imports belong to Spring Boot Test, MockMvc, JUnit 5, Spring Data JPA, and `spring-security-test`. `@MockBean JwtDecoder` is common in Spring Boot 3.x; in versions supporting `@MockitoBean`, use the corresponding replacement annotation. **Do not mock repositories**, because the goal is to verify real SQL and commits. This pattern also requires a test database dependency (e.g., Testcontainers with PostgreSQL) and the project's standard migrations/schema.

**Do not place `@Transactional` at the class level on this test** when you want to observe state after the request/transaction finishes. If the test opens a transaction wrapping the entire method, synchronous MockMvc sometimes runs on the same thread/transaction and sees uncommitted data; false positives can mask commit bugs, especially when later moving to a real HTTP server or asynchronous processing. Seeding/cleaning up via independent repository transactions and re-reading after the request proves results were persisted outside the request-handling transaction.

In the happy-path test, beyond status `200`, assert **the exact target order changed**, **another tenant's order remained untouched**, and **outbox count/content**. This catches bugs involving wrong-record writes, mass updates, or duplicate event emission that the HTTP body alone cannot reveal.

## 7. Rejected Cases Must Prove No Database Changes Occurred

Test negative paths against the same initial data. Use an assertion helper instead of checking only HTTP status:

```java
private void assertNoStorageChange() {
    assertEquals("PENDING", orders.findById(tenantAOrder.getId())
        .orElseThrow().getStatus());
    assertEquals("PENDING", orders.findById(tenantBOrder.getId())
        .orElseThrow().getStatus());
    assertEquals(0L, outbox.count());
}

@Test
void anonymousCannotApproveAndCannotWrite() throws Exception {
    mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId()))
        .andExpect(status().isUnauthorized());

    assertNoStorageChange();
}

@Test
void authenticatedButMissingScopeCannotWrite() throws Exception {
    mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId())
            .with(jwt().jwt(token -> token
                .subject("fixture-reader")
                .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isForbidden());

    assertNoStorageChange();
}

@Test
void approverFromOtherTenantCannotWrite() throws Exception {
    mvc.perform(post("/api/orders/{id}/approve", tenantBOrder.getId())
            .with(jwt().jwt(token -> token
                .subject("fixture-approver")
                .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.approve"))))
        .andExpect(status().isNotFound());

    assertNoStorageChange();
}

@Test
void missingTenantClaimCannotWrite() throws Exception {
    mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId())
            .with(jwt().jwt(token -> token
                .subject("fixture-approver"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.approve"))))
        .andExpect(status().isForbidden());

    assertNoStorageChange();
}
```

In each test, **both orders start as `PENDING` and the outbox is empty** because seeding runs fresh. If test databases run concurrently against the same schema, this invariant breaks; isolate databases/schemas or use distinguishing keys to query per test. On negative paths, asserting an empty outbox also proves not only that the status column stayed unchanged, but that downstream outbox-driven effects were never triggered.

### Repeated calls and idempotency

```java
@Test
void repeatedApprovalDoesNotDuplicateOutbox() throws Exception {
    RequestPostProcessor approver = jwt().jwt(token -> token
        .subject("fixture-approver")
        .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.approve"));

    mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId())
            .with(approver))
        .andExpect(status().isOk());

    mvc.perform(post("/api/orders/{id}/approve", tenantAOrder.getId())
            .with(jwt().jwt(token -> token
                .subject("fixture-approver")
                .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.approve"))))
        .andExpect(status().isConflict());

    assertEquals("APPROVED", orders.findById(tenantAOrder.getId())
        .orElseThrow().getStatus());
    assertEquals(1L, outbox.countByOrderId(tenantAOrder.getId()));
}
```

This is an **illustrative policy**: the second call returns `409 Conflict` without adding another event. A real system might define an idempotent retry returning `200` or `204`, yet still must avoid creating duplicate side effects. For concurrent requests, checking `status` in Java before `save` is insufficient to prevent race conditions; database constraints, optimistic locking, or proper synchronization are required, backed by dedicated concurrency tests.

## 8. Transaction Rollback: Do Not Confuse "Service Executed" with "Committed"

`@Transactional` on `OrderApprovalService` ensures updating the order and writing the outbox happen in one transaction **if both repositories participate in the same transaction manager**. If a runtime exception occurs before commit, the transaction normally rolls back. A test that only does `verify(outbox).save(...)` or inspects entities inside a persistence context may miss commit failures, unique constraint violations, or subsequent rollbacks.

Include an integration test verifying rollback using a **controllable failure point** in the test, for example: a test implementation of an outbox write port throwing an exception after the order is modified but before commit; a deliberately violated database constraint fixture; or a dedicated test service performing both operations and throwing a runtime error. Never create a security-bypassing endpoint just to test rollback in production.

A rollback test should assert in sequence:

1. Set up a `PENDING` order in a completed fixture transaction.
2. Send an authenticated/authorized HTTP request reaching the service.
3. Force the second operation to fail after the order has been modified within the transaction.
4. Verify the error response **matches the application's exception handler**; do not assume every failure produces HTTP 500.
5. Re-read the database in a fresh transaction: the order remains `PENDING`, with no new outbox entry.
6. If an event publisher exists, confirm **no events are emitted outside the transaction** when the transaction rolls back.

If using a mock to induce failure, mock only **an injection point outside the data store being verified**, or a deliberate write port; keep the transaction and order/outbox repositories running for real. Never do this:

```java
@MockBean PurchaseOrderRepository orders;

// verify(orders).save(any()) is not proof that the database committed.
// Replacing the repository with a mock also defeats the purpose of rollback testing.
```

With JPA, a managed entity can mutate in memory even before SQL flushes. When tests observe durable state, re-read via a repository/`EntityManager` in a new transaction and consider `flush`/`clear` if the test holds its own persistence context. For requests over a real HTTP socket, the server's transaction and the test's transaction are always separate scopes; make sure seeded data is **committed** before sending the request.

## 9. Real HTTP, Mock Authentication, and the Boundary of `jwt()`

In the MockMvc tests above, `.with(jwt())` from `SecurityMockMvcRequestPostProcessors` creates an authenticated `JwtAuthenticationToken` to test **post-authentication rules**. It does not prove a JWT is properly signed, unexpired, has valid issuer/audience claims, or that `JwtDecoder` performs validation. Likewise, `@WithMockUser` does not prove HTTP Basic/passwords work; `opaqueToken()` does not send introspection requests; `oidcLogin()` does not run the Authorization Code flow.

When the goal shifts to **authentication over real HTTP**, you can use:

- `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `TestRestTemplate`, `WebTestClient.bindToServer()`, or an appropriate HTTP client sending requests over sockets.
- A JWT signed with a **test private key** and a real decoder configured to trust the **test public key**. Test valid, invalid-signature, and expired tokens separately.
- Opaque bearer tokens with an **HTTP introspection stub**; OIDC Login with an **OIDC provider stub** when verifying callbacks, issuers, nonces, or ID tokens.
- A test database via Testcontainers or an isolated DB matching production's engine/schema/migrations when database behavior or constraints matter.

Crucially, `@WithMockUser`, `.with(jwt())`, `mockJwt()`, and test-side post-processors **do not cross TCP to a real server**. If a test uses `RANDOM_PORT`, it must send credential/token fixtures that the server can actually verify. Do not use deployment-environment accounts or access tokens for standalone integration tests.

A real HTTP request normally runs on a different thread/transaction than the JUnit thread. Therefore, you cannot expect `@Transactional` rollback on the test method to roll back changes already committed by the server. Clean up data via isolated fixtures/migrations/schemas and delete only test-owned data.

## 10. Reactive: `WebTestClient` and R2DBC Persistence Consequences

For WebFlux, the approach is similar but uses **reactive repositories** and reactive transactions, such as R2DBC. Never use blocking `EntityManager`/JPA on the event loop; never call `.block()` inside a WebFlux handler. An illustrative service with `TransactionalOperator`:

```java
@Service
class ReactiveOrderApprovalService {

    private final ReactiveOrderRepository orders;
    private final ReactiveApprovalOutboxRepository outbox;
    private final TransactionalOperator tx;

    ReactiveOrderApprovalService(ReactiveOrderRepository orders,
            ReactiveApprovalOutboxRepository outbox,
            TransactionalOperator tx) {
        this.orders = orders;
        this.outbox = outbox;
        this.tx = tx;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.approve')")
    public Mono<ReactiveOrder> approve(String id, String tenantId) {
        return orders.findByIdAndTenantId(id, tenantId)
            .switchIfEmpty(Mono.error(new ResponseStatusException(
                HttpStatus.NOT_FOUND)))
            .flatMap(order -> {
                order.setStatus("APPROVED");
                return orders.save(order);
            })
            .flatMap(saved -> outbox.save(new ReactiveApprovalEvent(
                saved.getId(), tenantId, "ORDER_APPROVED"))
                .thenReturn(saved))
            .as(tx::transactional);
    }
}
```

`ReactiveOrderRepository`, `ReactiveApprovalOutboxRepository`, `ReactiveOrder`, and `ReactiveApprovalEvent` are the corresponding domain components declared in a Spring Data R2DBC application; the code focuses on **publisher ordering and transaction scope**. `@EnableReactiveMethodSecurity` must be enabled for `@PreAuthorize` to run, and calls must pass through the Spring bean proxy. `TransactionalOperator` wraps the entire order/outbox operation publisher, not individual `save` calls in isolation.

For a WebFlux API protected by `SecurityWebFilterChain`, requests can be tested via `WebTestClient` with an appropriate mock principal:

```java
webTestClient.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_orders.approve")))
    .post().uri("/api/orders/{id}/approve", orderId)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("APPROVED");

StepVerifier.create(orders.findById(orderId))
    .assertNext(saved -> assertEquals("APPROVED", saved.getStatus()))
    .verifyComplete();
```

This example assumes the WebFlux controller, JSON response, and repository are declared, data is seeded and committed, the security chain uses a JWT resource server, and `WebTestClient` is bound to an application context with `springSecurity()` or an equivalently configured test client. `mockJwt()` is a mock for **authorization testing**, not a JWT decoder test. When calling a real HTTP server, replace the mock with a valid bearer JWT fixture.

In `401`/`403` or tenant-mismatch cases, do not check only the status: use `StepVerifier` to read **the unchanged order and absence of events** from reactive repositories. `WebTestClient.expectBody(...)` consumes the HTTP response, while subsequent database verification publishers must still be **subscribed** via `StepVerifier` or an equivalent test harness. Creating a `Mono` and calling `assertNotNull` is a false positive because the query never executed.

### Notes on errors and side effects in Reactive

Never call `.subscribe()` separately inside a controller/service for a write operation and return `Mono.just("done")`: the request might return 200 before the database write fails, and exceptions and transaction contexts can become detached. Compose publishers using `flatMap`, `then`, or `TransactionalOperator` so the HTTP response depends on the write outcome. Verify both **completion and post-request state**, especially when retries/backpressure or post-commit event publishing are involved.

## 11. Choosing the Right Data Store and Test Isolation

| Option | Advantages | Risks or limitations |
| --- | --- | --- |
| In-memory test database | Fast, minimal environment dependencies | Differs in SQL dialect, transaction isolation, and constraints from deployment DB |
| Testcontainers with production engine (PostgreSQL, MySQL...) | Transaction, lock, index, and SQL behavior closer to production | Slower startup; CI requires Docker/compatible runtime |
| Shared test database | Easy environment reuse | Test data collisions, false positives, or risky cleanup |
| Per-test-class or per-run schema/database | Reduces collisions, easier parallel execution | Requires clear migration and lifecycle management |

A reproducible data workflow:

1. Create the schema using the same migrations as the real application or a controlled test schema mechanism.
2. Use fixture IDs/tenants that do not collide with other tests; seed `PENDING` state and an empty outbox.
3. Commit the seeded data before sending requests to the test server.
4. Send the request and assert HTTP status/body.
5. Re-read the database in an independent transaction, asserting the target record updated and unrelated records stayed unchanged.
6. Clean up data by fixture keys or reset the dedicated test schema/database; never delete shared data outside test scope.

**Warning about `@Transactional` on tests:** with synchronous MockMvc, the test method and request sometimes share a thread/transaction; uncommitted data may appear visible immediately in the test. With `@SpringBootTest(RANDOM_PORT)`, async workers, or Reactive pipelines, request-side transactions generally do not participate in the test's transaction. Do not write a test that passes only thanks to automatic test-method rollback and claim production commit/rollback is proven.

For tests needing to verify `@Version`, unique constraints, foreign keys, locks, or concurrent updates, a database matching the production engine provides stronger evidence than H2 in default mode. However, never rely on staging/production systems to test security flaws or race conditions.

## 12. Common Sources of False Positives

| Symptom in tests | Possible cause | How to re-verify |
| --- | --- | --- |
| HTTP 200 but DB unchanged | Repository mocked, code did not commit, async write detached from response | Use real repository, check post-request state and completion |
| HTTP 403 but row changed | Authorization occurred after side effect or async bug | Assert row and outbox unchanged for every rejected case |
| Test passes even with expired token | `.with(jwt())` or `mockJwt()` bypasses decoder | Use test-signed JWT and real decoder for validation suite |
| `save()` called but transaction rolled back | Test only ran `verify(repository).save` or read entity from persistence context | Read DB in a fresh transaction after the request |
| Test still passes for another tenant | Only checked `hasAuthority`, failed to scope record by tenant | Use `findByIdAndTenantId`, test IDs belonging to other tenants |
| Event emitted twice | Retry or repeated approval created duplicate outbox entries | Check event count, unique constraints, and concurrency tests |
| Test passes only on dev machine | Shared database, leftover data from prior runs, vague timeouts | Independent seed/cleanup, container DB, deterministic assertions |
| Request gets 403 before reaching permission rule | CSRF enabled but test lacked token | Check CSRF policy, distinguish CSRF filter from scope/role |
| WebTestClient 200 but no R2DBC write observed | Write publisher not subscribed or `.subscribe()` detached from HTTP chain | Chain publishers, assert repositories with `StepVerifier` |
| `@WithMockUser` has no effect over RANDOM_PORT | Security context on test thread does not cross sockets | Send Basic/Bearer fixtures verified by the server |

A practical sanity check: when intentionally removing `@PreAuthorize` or replacing `findByIdAndTenantId` with `findById`, **at least one negative test must fail**. If the entire suite stays green, it is not effectively verifying the protection layers you think you have.

## 13. Hands-on Practice: From HTTP Response to Committed Data

Build the order-approval API as in the sections above, using an isolated test database, a `SecurityFilterChain` with a JWT resource server, `@EnableMethodSecurity`, a transactional `OrderApprovalService`, and an outbox table.

1. **Happy path:** Create two orders belonging to two tenants. Send a mock JWT principal with `SCOPE_orders.approve` and `tenant_id=tenant-a` for order A. Assert HTTP 200, order A is `APPROVED`, order B remains `PENDING`, and the outbox has exactly one event for A.
2. **Unauthenticated:** Omit the Bearer token; assert 401 per the active entry point and confirm both orders and the outbox remain unchanged.
3. **Insufficient authority:** Use an authenticated principal with only `SCOPE_orders.read`; assert 403 and verify zero DB changes.
4. **IDOR/cross-tenant:** A tenant-A principal attempts to approve order B despite holding the scope. Assert 404 or 403 per contract, order B stays unchanged, and no outbox event is created.
5. **Invalid tenant claim:** Omit `tenant_id` or pass a wrong type; verify the controller/policy rejects it and the DB stays unchanged.
6. **Repeated request:** Approve the same order twice. Assert the second response matches the contract and the outbox does not grow from one event to two.
7. **Rollback:** Force a transactional step to fail after modifying the entity in memory, then re-read the database in a new transaction to verify both order and outbox roll back.
8. **Separate token validation:** Write a real-server HTTP test signing bearer JWTs with a test RSA key, testing valid, expired, and invalid-signature tokens; do not use `.with(jwt())` when verifying the decoder.
9. **Reactive counterpart:** With WebFlux/R2DBC, use WebTestClient to check status/body and `StepVerifier` to check DB records; 403 cases must ensure the write publisher does not execute.
10. **CI repeatability:** Keep seed/cleanup consistent, independent of previous runs, and free of production credentials, tokens, or databases.

### Completion criteria

| Criterion | Evidence |
| --- | --- |
| HTTP security effective | Anonymous rejected, missing-authority principal rejected, authorized principal receives success response |
| No unauthorized writes | Every 401/403/cross-tenant case leaves orders intact and creates no outbox entry |
| Accurate side effects | 200 case updates the exact target order and inserts one event; unrelated orders remain unchanged |
| Real transactions | Commit verified on happy path and rollback verified when a mid-transaction operation fails |
| No mock-induced false positives | Uses real repositories/databases; mock principals are separated from real token verification |
| Works on Reactive if applicable | Publishers properly subscribed, `TransactionalOperator` wraps writes, R2DBC state re-read |
| Reproducible | Dedicated database/fixtures, standard migrations, and CI-safe cleanup |

## Key Takeaways

**End-to-end integration tests must observe both HTTP and persisted data.** `200 OK` is not enough if the DB failed to update properly, and `401/403` is not enough if a transaction or async branch still wrote unauthorized data. With **SPRING_SECURITY_TESTING**, send requests through the real Spring Security filter chain, use `MockMvc` or `WebTestClient` within their proper scopes, and re-read repositories/databases and the outbox to prove side effects. Use mock JWT/OAuth2/OIDC for **post-authentication permission testing**, and add tests with real tokens/provider stubs when the goal is verifying the authentication mechanism itself. A strong test suite must catch both **permitting the wrong actor** and **writing the wrong data**, while verifying commit/rollback against an isolated test data store.
