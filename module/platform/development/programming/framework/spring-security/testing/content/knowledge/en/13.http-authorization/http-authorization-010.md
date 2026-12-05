# Resource-ID-Swapping Cases to Test Horizontal Access Control

## 1. One User Swaps an ID and Reads Someone Else's Data

Suppose Alice and Bob are both regular users who both hold the `SCOPE_orders.read` authority. Alice accesses:

```http
GET /api/orders/1001
```

The server returns Alice's order. Alice tries swapping the ID:

```http
GET /api/orders/2002
```

If the server returns Bob's order, the application has a **Broken Object Level Authorization (BOLA)** vulnerability, commonly known as **IDOR (Insecure Direct Object Reference)**. This is a horizontal authorization flaw: the user does not escalate roles and does not forge a login—they simply substitute the identifier of an object they do not own.

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protections with `spring-security-test` on Servlet and Reactive applications. This lesson focuses on creating intentional tests that swap resource IDs between identities holding the same permissions, and then verifying that the server returns only data within the current principal's scope.

After this lesson, you will be able to:

- Distinguish horizontal authorization from vertical authorization.
- Test for IDOR by swapping resource IDs in paths, query parameters, bodies, nested routes, or bulk requests.
- Create two users with identical roles/scopes who own different resources.
- Ensure the server derives identity from `Authentication`/SecurityContext and queries by owner.
- Verify responses leak no unauthorized data and denied requests cause no side effects.
- Write tests with MockMvc and WebTestClient; understand the limits of `@WithMockUser` and mocked JWTs.

## 2. How Horizontal Authorization Differs from Vertical Authorization

**Vertical authorization** checks whether a user is allowed to perform a category of action. For instance, `ROLE_USER` may not delete admin accounts; only `ROLE_ADMIN` is permitted.

**Horizontal authorization** checks whether a user is allowed to access a **specific object** within the same privilege level. For instance, Alice and Bob both have `ROLE_USER`, yet Alice may read only Alice's profile and Bob may read only Bob's profile.

| Check type | Question | Example test |
| --- | --- | --- |
| Authentication | Who is calling? | Anonymous cannot read an API requiring login |
| Vertical authorization | Does the caller have permission for this action? | USER cannot call an admin endpoint |
| Horizontal authorization | Does the caller have permission for this specific record/object? | Alice cannot read Bob's order |
| Tenant isolation | Which organization owns the object? | A tenant A member cannot read tenant B data |

A test proving only that `ROLE_USER` can call `GET /api/orders/{id}` **does not prove** ownership enforcement. To test horizontal access, keep roles/scopes identical and change the **subject or resource ID**.

## 3. Designing Fixtures to Catch IDOR

Create two users and two resources:

| Subject | Role/authority | Owned resource |
| --- | --- | --- |
| `alice` | `ROLE_USER`, `SCOPE_orders.read` | Order `1001` |
| `bob` | `ROLE_USER`, `SCOPE_orders.read` | Order `2002` |

Both accounts have identical permissions at the HTTP layer. The business policy is:

- Alice can read order 1001.
- Bob can read order 2002.
- Alice cannot read order 2002.
- Bob cannot read order 1001.
- Anonymous cannot read either order.

Expected matrix:

| Request identity | `GET /api/orders/1001` | `GET /api/orders/2002` |
| --- | ---: | ---: |
| Anonymous | `401` | `401` |
| Alice | `200` | `404` |
| Bob | `404` | `200` |

This example chooses `404` when the resource does not exist **within the scope the caller is permitted to see**. Thus, nonexistent IDs and another user's IDs look identical at the API boundary. An application may instead choose `403` to signal an explicit denial; what matters is consistency and never returning unauthorized resource content.

### ID-Swapping Flow

```mermaid
flowchart TD
    A[Authenticated Alice] --> B[GET /api/orders/1001]
    B --> C{Owner of order 1001?}
    C -- Yes --> D[Return order 1001]
    A --> E[Swap ID to 2002]
    E --> F[GET /api/orders/2002]
    F --> G{Owner of order 2002?}
    G -- No --> H[404 or 403]
    H --> I[Do not return Bob's data]
```

A good test asserts more than just status codes. It must also prove the response body contains no secret data and that denied requests do not alter system state.

## 4. Key Rule: Derive the Owner from the Principal, Never from the Client

Suppose a request body contains an `ownerId` field:

```json
{
  "ownerId": "alice",
  "title": "New order title"
}
```

If the server trusts `ownerId` from the body to decide who the caller is, Bob can send `ownerId=alice` and modify Alice's resources. The owner must be derived from the authenticated identity, such as `Authentication.getName()` or the `sub` claim of a verified JWT.

Input sources that must be treated as **untrusted** until verified server-side:

- Path IDs: `/api/orders/2002`.
- Query IDs: `?orderId=2002`.
- Body IDs: `{"orderId":"2002"}`.
- Custom headers: `X-User-Id`, `X-Owner-Id`, `X-Tenant-Id`.
- Parent/child resource IDs: `/users/alice/orders/2002`.

The client may specify **which target object** it wants to act on. The client must never self-declare identity or ownership relationships to grant itself access.

## 5. Protecting via Owner-Scoped Queries

A safe approach is combining the resource ID with the owner in the data query. With Spring Data JPA:

```java
interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByIdAndOwnerSubject(
        UUID id, String ownerSubject);

    List<OrderEntity> findAllByOwnerSubject(String ownerSubject);
}
```

The service takes the subject from `Authentication`:

```java
@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderView readOwnOrder(UUID orderId, Authentication authentication) {
        return repository.findByIdAndOwnerSubject(
                orderId, authentication.getName())
            .map(order -> new OrderView(order.getId(), order.getTitle()))
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    OrderView createFor(String ownerSubject, CreateOrderRequest request) {
        OrderEntity saved = repository.save(new OrderEntity(
            UUID.randomUUID(), ownerSubject, request.title()));
        return new OrderView(saved.getId(), saved.getTitle());
    }

    List<OrderView> listOwnOrders(Authentication authentication) {
        return repository.findAllByOwnerSubject(authentication.getName())
            .stream()
            .map(order -> new OrderView(order.getId(), order.getTitle()))
            .toList();
    }
}

record OrderView(UUID id, String title) {}
```

The `findByIdAndOwnerSubject` query returns a record only when **both ID and owner match**. If Bob requests Alice's order, the repository returns `Optional.empty()` and the service returns `404`.

The controller passes the `Authentication` provided by Spring Security:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView read(
            @PathVariable UUID id,
            Authentication authentication) {
        return orders.readOwnOrder(id, authentication);
    }

    @GetMapping
    List<OrderView> list(Authentication authentication) {
        return orders.listOwnOrders(authentication);
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        OrderView created = orders.createFor(authentication.getName(), request);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}

record CreateOrderRequest(String title, String ownerSubject) {}
```

Do not call `findById(id)` and load/return the entity first before deciding whether viewing is allowed. Also do not load the entire table and filter in Java when the query can restrict rows directly at the database. Owner-scoped querying reduces the chance of missing a check in another branch and avoids loading out-of-scope data.

### HTTP-Layer Authorization Is Still Required

Owner-scoped queries do not replace authentication or scopes:

```java
@Bean
SecurityFilterChain orderSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/orders", "/api/orders/**",
                "/api/order-detail")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Here the HTTP layer confirms the caller holds the order-reading scope; the service confirms the order belongs to the caller. The two checks answer two different questions.

## 6. Testing MockMvc: Swapping IDs Between Two Same-Role Users

For the test to be meaningful, it must run through the Spring Security filter chain and the real service/repository or controlled data fixtures. If you mock the entire `OrderService`, the test only checks that the controller calls the mock; the ownership logic inside the service is never executed.

Integration test example using Spring Boot, MockMvc, and a test database:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class HorizontalOrderAuthorizationTest {
    private static final UUID ALICE_ORDER =
        UUID.fromString("11111111-1111-1111-1111-111111111111");
    private static final UUID BOB_ORDER =
        UUID.fromString("22222222-2222-2222-2222-222222222222");

    @Autowired MockMvc mvc;
    @Autowired OrderRepository repository;

    @BeforeEach
    void setUp() {
        repository.save(new OrderEntity(
            ALICE_ORDER, "alice", "Alice confidential order"));
        repository.save(new OrderEntity(
            BOB_ORDER, "bob", "Bob confidential order"));
    }

    @Test
    @WithMockUser(username = "alice",
                  authorities = {"ROLE_USER", "SCOPE_orders.read"})
    void aliceCanReadHerOwnOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", ALICE_ORDER))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.title")
               .value("Alice confidential order"));
    }

    @Test
    @WithMockUser(username = "alice",
                  authorities = {"ROLE_USER", "SCOPE_orders.read"})
    void aliceCannotReadBobsOrderAfterChangingId() throws Exception {
        mvc.perform(get("/api/orders/{id}", BOB_ORDER))
           .andExpect(status().isNotFound())
           .andExpect(content().string(
               not(containsString("Bob confidential order"))));
    }

    @Test
    @WithMockUser(username = "bob",
                  authorities = {"ROLE_USER", "SCOPE_orders.read"})
    void bobCanReadHisOwnOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", BOB_ORDER))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.title")
               .value("Bob confidential order"));
    }

    @Test
    @WithMockUser(username = "bob",
                  authorities = {"ROLE_USER", "SCOPE_orders.read"})
    void bobCannotReadAlicesOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", ALICE_ORDER))
           .andExpect(status().isNotFound())
           .andExpect(content().string(
               not(containsString("Alice confidential order"))));
    }

    @Test
    void anonymousCannotReadEitherOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", ALICE_ORDER))
           .andExpect(status().isUnauthorized());
        mvc.perform(get("/api/orders/{id}", BOB_ORDER))
           .andExpect(status().isUnauthorized());
    }
}
```

The example omits `import` statements and entity constructors/getters. You need static imports from MockMvc, MockMvcResultMatchers, and Hamcrest such as `not` and `containsString`; the test context must have a compatible authentication configuration. `@WithMockUser` creates a mock Authentication with the specified username/authorities; it does not verify passwords or JWTs.

Key traits of the Alice/Bob test pair:

- Identical `ROLE_USER` and `SCOPE_orders.read`.
- Identical endpoint and HTTP method.
- Only username or resource ID changes.
- Cross-owner requests must fail.

This is direct proof of horizontal access control.

### Why Not Mock the Service?

If you write:

```java
@MockitoBean OrderService orderService;
```

then `@PreAuthorize` or ownership logic in the real service might never execute. The controller simply invokes a mock programmed to return canned results. Such a test is useful for the controller contract, yet does not prove the server blocks IDOR. To test ownership, keep the real service/policy and mock at the data boundary if needed; better yet, use a test database for repository queries.

## 7. Testing Listings and Search, Not Just By-ID Endpoints

An application might protect `GET /api/orders/{id}` while leaking data through its listing endpoint:

```java
@GetMapping("/api/orders")
List<OrderView> list() {
    return repository.findAll().stream()
        .map(this::toView)
        .toList();
}
```

If this endpoint only checks the read scope, Alice can view everyone's orders. Filter directly in the query:

```java
@GetMapping("/api/orders")
List<OrderView> list(Authentication authentication) {
    return repository.findAllByOwnerSubject(authentication.getName())
        .stream()
        .map(this::toView)
        .toList();
}
```

Test:

```java
@Test
@WithMockUser(username = "alice", authorities = "SCOPE_orders.read")
void listContainsOnlyAlicesOrders() throws Exception {
    mvc.perform(get("/api/orders"))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$[*].id")
           .value(hasItem(ALICE_ORDER.toString())))
       .andExpect(jsonPath("$[*].id")
           .value(not(hasItem(BOB_ORDER.toString()))));
}
```

With pagination, sorting, search, and exports, the owner filter must be applied before paging/aggregation. Do not load all records and filter at the presentation layer; that can corrupt totals, leak metadata, or place out-of-scope data into caches/logs.

## 8. Swapping IDs in Query Parameters, Bodies, and Nested Resources

IDOR does not occur only in path variables. Test every place a client can control an identifier.

| ID location | Example request | Risk |
| --- | --- | --- |
| Path | `GET /api/orders/2002` | Changing ID directly in the URL |
| Query | `GET /api/order-detail?orderId=2002` | Query endpoint uses client-sent ID |
| JSON body | `POST /api/orders/2002/notes` with `{"orderId":"2002"}` | Body carries a different ID than the parent resource in path |
| Nested path | `GET /api/users/alice/orders/2002` | User ID in path does not match principal or order owner |
| Header | `X-Owner-Id: alice` | Client self-declares owner |
| Bulk array | `DELETE /api/orders` with ID list | Some IDs belong to other users |

### Query Parameter

For `GET /api/order-detail?orderId=...`, the service must still query by both ID and owner:

```java
@GetMapping("/api/order-detail")
OrderView detail(
        @RequestParam UUID orderId,
        Authentication authentication) {
    return orders.readOwnOrder(orderId, authentication);
}
```

ID-swap test:

```java
@Test
@WithMockUser(username = "alice", authorities = "SCOPE_orders.read")
void queryParameterCannotSelectAnotherUsersOrder() throws Exception {
    mvc.perform(get("/api/order-detail")
            .queryParam("orderId", BOB_ORDER.toString()))
       .andExpect(status().isNotFound());
}
```

### Body IDs Must Not Override the Owner

When creating a resource, the owner must come from the principal:

```java
record CreateOrderRequest(String title, String ownerSubject) {}
```

In this example, `ownerSubject` in the request DTO should be removed from the contract if clients are not allowed to assign owners; if kept for compatibility, the server must ignore it and never use it for authorization. Better yet:

```java
record CreateOrderRequest(String title) {}
```

Spoofed-owner test:

```java
@Test
@WithMockUser(username = "bob", authorities = "SCOPE_orders.write")
void clientCannotCreateOrderForAliceBySpoofingOwner() throws Exception {
    mvc.perform(post("/api/orders").with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"test\",\"ownerSubject\":\"alice\"}"))
       .andExpect(status().isCreated());

    assertThat(repository.findAllByOwnerSubject("bob"))
        .anyMatch(order -> "test".equals(order.getTitle()));
    assertThat(repository.findAllByOwnerSubject("alice"))
        .noneMatch(order -> "test".equals(order.getTitle()));
}
```

The test sends valid CSRF because the example HTTP Basic configuration keeps default CSRF enabled. The test proves the new resource belongs to Bob even though the request tried to send Alice as owner; the service uses only `authentication.getName()` to set the owner.

### Nested Resources

For `/api/users/{userId}/orders/{orderId}`, the server must validate both the parent user and the order:

```java
OrderView readUserOrder(
        String userId, UUID orderId, Authentication authentication) {
    if (!userId.equals(authentication.getName())) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return readOwnOrder(orderId, authentication);
}
```

Checking `userId` alone is insufficient: the order must still belong to the principal. Checking only order ownership is also insufficient if the response or business logic uses the path user ID to load another user's details.

## 9. Testing Write Operations: Not Just Returning an Error, Also Leaving Data Untouched

For `PATCH`/`DELETE`, negative tests must prove data remained unchanged. Example service loading only records owned by the caller:

```java
@Transactional
void renameOwnOrder(
        UUID orderId, String title, Authentication authentication) {
    OrderEntity order = repository
        .findByIdAndOwnerSubject(orderId, authentication.getName())
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND));

    order.setTitle(title);
}
```

Test:

```java
@Test
@WithMockUser(username = "alice", authorities = "SCOPE_orders.write")
void aliceCannotRenameBobsOrder() throws Exception {
    mvc.perform(patch("/api/orders/{id}", BOB_ORDER).with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"changed by alice\"}"))
       .andExpect(status().isNotFound());

    OrderEntity bobOrder = repository.findById(BOB_ORDER).orElseThrow();
    assertThat(bobOrder.getTitle()).isEqualTo("Bob confidential order");
}
```

The test must re-read from the database within the same test transaction or after flushing/clearing the persistence context so it does not merely read a stale entity from the first-level cache. In transactional tests that roll back, ensure the re-read reflects state after the tested operation.

### Avoiding TOCTOU Bugs

Do not perform:

1. Find order by ID.
2. Check owner in Java.
3. Then run an update matching only by ID.

Between the check and the update, state or ownership may change. For critical mutations, keep the owner condition inside the write query:

```sql
UPDATE orders
SET title = :title
WHERE id = :orderId
  AND owner_subject = :authenticatedSubject
```

Check the affected row count. If it is 0, the resource is out of scope or does not exist. For multi-tenant apps, include `tenant_id` in the condition. Optimistic locking/versioning or proper transaction isolation may also be needed under concurrent updates.

## 10. WebTestClient: Testing Horizontal Access on WebFlux

In Reactive, the repository can declare:

```java
interface ReactiveOrderRepository
        extends ReactiveCrudRepository<OrderEntity, UUID> {
    Mono<OrderEntity> findByIdAndOwnerSubject(
        UUID id, String ownerSubject);

    Flux<OrderEntity> findAllByOwnerSubject(String ownerSubject);
}
```

The service reads identity from Reactor Security Context:

```java
@Service
class ReactiveOrderService {
    private final ReactiveOrderRepository repository;

    ReactiveOrderService(ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderView> readOwnOrder(UUID id) {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Missing authentication")))
            .flatMap(authentication ->
                repository.findByIdAndOwnerSubject(
                    id, authentication.getName())
                .switchIfEmpty(Mono.error(
                    new ResponseStatusException(HttpStatus.NOT_FOUND)))
                .map(order -> new OrderView(
                    order.getId(), order.getTitle())));
    }
}
```

In a reactive pipeline, do not rely on Servlet's `ThreadLocal` `SecurityContextHolder`. Use `ReactiveSecurityContextHolder` or pass the principal according to your service design.

Tests with `WebTestClient`:

```java
@WebFluxTest(ReactiveOrderController.class)
@Import(ReactiveOrderSecurityConfig.class)
class ReactiveHorizontalOrderAuthorizationTest {
    @Autowired WebTestClient client;

    @Test
    void aliceCanReadHerOwnOrder() {
        client.mutateWith(mockUser("alice")
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")))
              .get().uri("/api/orders/{id}", ALICE_ORDER)
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void aliceCannotReadBobsOrderAfterIdSwap() {
        client.mutateWith(mockUser("alice")
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")))
              .get().uri("/api/orders/{id}", BOB_ORDER)
              .exchange()
              .expectStatus().isNotFound();
    }

    @Test
    void bobCanReadHisOwnOrder() {
        client.mutateWith(mockUser("bob")
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")))
              .get().uri("/api/orders/{id}", BOB_ORDER)
              .exchange()
              .expectStatus().isOk();
    }
}
```

This snippet assumes the reactive repository has fixture data for both IDs and `ReactiveOrderController` calls the real service. `mockUser` comes from `SecurityMockServerConfigurers`; if binding `WebTestClient` manually, ensure requests pass through `SecurityWebFilterChain`.

### When the Principal Is a JWT

If the service reads the `sub` or tenant claim from a JWT, use `mockJwt()` instead of `mockUser()`:

```java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.subject("alice"))
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
    .get().uri("/api/orders/{id}", BOB_ORDER)
    .exchange()
    .expectStatus().isNotFound();
```

Similarly on Servlet, MockMvc's `jwt()` can set subject and authorities. These helpers mock a JWT principal to test authorization; they do **not** verify signature, issuer, audience, expiration, or claim conversion of a real decoder. When testing JWT authentication, write integration tests sending Bearer tokens through the real Resource Server.

## 11. Sequential IDs, UUIDs, and Resource Enumeration

Sequential IDs such as `1001` are trivial to increment/decrement to probe records. Switching to UUIDs or random IDs makes guessing harder, yet **does not fix broken authorization**:

| Measure | Effect | Replaces authorization? |
| --- | --- | --- |
| Hard-to-guess UUID | Reduces ID guessability | No |
| Rate limiting | Slows ID probing | No |
| Hiding IDs in the UI | Reduces exposure in some flows | No |
| Owner/tenant-scoped query | Restricts records a principal can access | Yes, part of authorization control |
| ID-swapping test | Catches cross-owner access | Essential test evidence |

Never treat unguessable IDs as a security boundary. IDs can leak via shared URLs, logs, exports, emails, other responses, or client references.

## 12. Bulk Operations, Attachments, and Secondary Paths

Attackers do not always swap a single ID. Cases to test:

- **Bulk delete:** Alice submits `[1001, 2002]` where `2002` belongs to Bob. Policy must define whether the operation is atomic (reject all) or partial; Bob's resource must never be deleted.
- **Attachments:** `/api/orders/2002/attachments/9` must verify that attachment 9 belongs to order 2002 and that order belongs to Alice.
- **Exports/downloads:** file download paths must enforce the exact same ownership checks as read endpoints; never rely on hard-to-guess file URLs.
- **Nested routes:** verify the relationship between parent ID and child ID so Bob's child cannot be returned under Alice's parent.
- **Search/filter:** client-supplied `ownerId` query parameters must be constrained to the principal, never allowing switching to another owner.

For bulk requests, write an owner-scoped query:

```java
int deleteOwnedOrders(
        Collection<UUID> ids, String ownerSubject);
```

The repository must execute the equivalent of `WHERE id IN (:ids) AND owner_subject = :owner`. Verify the affected row count and atomicity policy. Never loop over IDs and call `deleteById(id)` without verifying ownership per record.

## 13. Choosing 403 vs. 404 and Preventing Data Leakage

Two common responses:

| Status | Interpretation | When appropriate |
| --- | --- | --- |
| `403 Forbidden` | Caller is authenticated yet not permitted to access the object | API wants to state authorization denial explicitly |
| `404 Not Found` | Does not disclose whether out-of-scope resources exist | API wants to hide the existence of another user's IDs |

If using `404`, ensure nonexistent records and another user's records return equivalent status and body per contract. Never return the owner's name, title, tenant, count, or metadata of a denied resource.

Negative tests should verify:

- Status matches policy.
- Response body contains no data belonging to another owner.
- No events, emails, notifications, or side effects are emitted.
- Database remains unmodified.
- Audit logs record the principal and attempted resource without logging excessive sensitive data.

Never use status alone as proof that all layers are safe. A controller could return `404` after already loading or logging unauthorized data.

## 14. IDOR Testing Checklist

Before marking an endpoint accepting a resource ID complete, check:

| Question | Test case |
| --- | --- |
| Can the owner read their own resource? | Positive: Alice → Alice's order |
| Is another user with the same role blocked? | Negative: Alice → Bob's order |
| Is swapping the ID in reverse also blocked? | Negative: Bob → Alice's order |
| Is anonymous blocked? | No Authentication |
| Is a principal missing the scope blocked? | Same owner without authority |
| Can IDs in query/body/headers spoof the owner? | Try swapping ID and owner fields |
| Do nested resources match the parent? | Bob's child under Alice's parent |
| Do listings/search/exports contain only permitted data? | Assert IDs in response |
| Do denied writes/deletes preserve existing data? | Re-read DB after request |
| Do bulk operations handle unauthorized IDs per policy? | Mixed list of own and foreign IDs |
| Are unguessable UUIDs relied upon as protection? | Swap ID with another user's valid ID |

An effective regression test keeps HTTP permissions identical for both users and changes only the principal-to-resource relationship. If a negative test fails due to a missing scope, it has not yet proved ownership enforcement.

## 15. Practice: Detect and Fix IDOR on an Invoices API

An API exposes:

```text
GET    /api/invoices/{invoiceId}
PATCH  /api/invoices/{invoiceId}
GET    /api/invoices?customerId=...
POST   /api/invoices/bulk-export
```

Policy: each employee may read/edit invoices only for their assigned customers; managers may access invoices within their team's scope. All users hold the same `SCOPE_invoices.read` at the HTTP layer.

Complete these tasks:

1. Create two principals with the same role/scope but different customer assignments, and at least two invoices.
2. Write tests where an owner reads their own invoice, swaps the ID to another user's invoice and is denied, then reverses the swap to verify symmetry.
3. Try changing `customerId` in the query and `invoiceId` in the body; the server must obtain assignments/ownership from a trusted source.
4. Check nested attachments and bulk exports to ensure no out-of-scope IDs leak.
5. For `PATCH`, verify that another user's invoice remains unchanged after denied requests.
6. Use MockMvc for Servlet or WebTestClient for Reactive; keep the real service/policy in ownership tests.
7. If the API uses JWTs, add separate converter/decoder tests when verifying subject claims; never treat `jwt()`/`mockJwt()` as signature verification.

**Completion criteria:** swapping IDs never lets users with identical permissions read/modify each other's data; ownership is always derived from the authenticated identity; every object-access path checks permissions; negative tests leak no response body and trigger no side effects; and listings, bulk endpoints, and nested resources are protected just like by-ID endpoints.
