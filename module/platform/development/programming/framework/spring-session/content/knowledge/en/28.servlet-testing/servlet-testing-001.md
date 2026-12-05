# Testing Business Logic Independently of Filters and Session Stores

A Servlet application using Spring Session typically has many components running around a request: Servlet filters, Spring Security, `SessionRepositoryFilter`, controllers, business services, and a Redis/JDBC session repository. When testing business rules, starting the entire filter chain and datastore slows down tests, makes it harder to isolate the root cause of failures, and ties tests to infrastructure. Most business logic does not need to know which filter a request went through or whether the session is stored in Redis or JDBC; it only needs authenticated inputs and business data access ports.

Therefore, you should separate the boundaries: the web layer extracts the principal, session attributes, and request data; the application/service layer receives strongly typed values and executes rules; and the business repository reads/writes business data. Service unit tests can run with JUnit and Mockito without starting a Servlet container, Spring Security filter chain, or Spring Session store. Filter, session persistence, and Redis/JDBC tests are carried out in separate layers with specific goals.

In `SPRING_SESSION`, this separation keeps tests fast and reliable while avoiding confusing `MockHttpSession` with sessions persisted through Spring Session. This lesson focuses on designing services independent of Servlet/session APIs, testing techniques for each layer, and how to add integration tests when you need to verify filters or a real session store.

## 1. Distinguishing layers in a Servlet request

A request can pass through a chain of components like this:

```mermaid
flowchart TD
    A[HTTP request] --> B[Servlet filters]
    B --> C[Spring Security filters]
    C --> D[SessionRepositoryFilter]
    D --> E[DispatcherServlet]
    E --> F[Controller / Web adapter]
    F --> G[Application service]
    G --> H[Business repository]
    D --> I[Spring Session Redis/JDBC repository]
```

The actual order among filters depends on configuration; the diagram shows responsibilities at a high level. `SessionRepositoryFilter` wraps the request/response so `HttpSession` works with the Spring Session repository. Spring Security authenticates and places `Authentication` into the security context. The controller reads request/session information and calls the service. The service enforces business rules and accesses the business data store.

Not every layer needs to be instantiated in every test:

| Layer | Responsibility | Appropriate test |
|---|---|---|
| Domain/service | Business rules, condition checks, outcome decisions | JUnit unit tests, mocked business repository |
| Controller | HTTP mapping, validation, converting web data into commands | MVC slice or standalone `MockMvc` |
| Security/filter chain | Authentication, authorization, CSRF, session fixation | Security integration tests with filters enabled |
| Spring Session repository | Creating/reading/saving/deleting sessions, TTL, serialization | Repository integration tests with Redis/JDBC |
| Whole application | Configuration, filter order, cookies, and end-to-end interaction | `@SpringBootTest` and datastore tests |

A service test that does not run the filter chain is right for its purpose. That test does not prove the endpoint is properly protected or the session is persisted; those require other tests.

## 2. Designing services independent of HttpServletRequest or HttpSession

A business service should receive the data it needs, such as `userId`, `cartId`, `workflowId`, or a command object. Avoid letting the service directly read:

- `HttpServletRequest`, `HttpServletResponse`, or `HttpSession`.
- `SecurityContextHolder` or `RequestContextHolder` statically.
- Cookie names, session IDs, or request headers.
- `SessionRepository` if the business logic does not actually manage the session lifecycle.

These dependencies couple the service to the web environment and force unit tests to build extra context. Instead, the web adapter extracts data from the principal/session and passes the required values into the service.

For example, a temporary shopping cart has a `cartId` kept in the session. The controller can retrieve `cartId` using `@SessionAttribute`, while the service only accepts the user ID and cart ID:

```java
@RestController
@RequestMapping("/api/cart")
public class CartController {

    private final CartService cartService;

    public CartController(CartService cartService) {
        this.cartService = cartService;
    }

    @PostMapping("/items")
    public CartView addItem(
            Principal principal,
            @SessionAttribute("app.cart.id") UUID cartId,
            @Valid @RequestBody AddItemRequest request) {

        Cart cart = cartService.addItem(
                principal.getName(), cartId,
                request.sku(), request.quantity());

        return CartView.from(cart);
    }
}
```

The illustrative request/response types can be declared as follows:

```java
public record AddItemRequest(
        @NotBlank String sku,
        @Positive int quantity) {
}

public record CartView(UUID cartId, int totalItems) {
    public static CartView from(Cart cart) {
        int total = cart.quantities().values().stream()
                .mapToInt(Integer::intValue)
                .sum();
        return new CartView(cart.id(), total);
    }
}
```

The controller is the translation boundary: the principal becomes the user identifier, the session attribute becomes `cartId`, and the request body becomes service parameters. The service does not need to know whether `cartId` came from a session, a URL, or another workflow. In a real application, `principal.getName()` must be mapped to a trusted canonical identifier; never use a username supplied by the client.

### 2.1. Extracting session context into an explicit data type

If multiple endpoints need the same group of information from the session, you can create a value object in the application layer:

```java
public record CartContext(String userId, UUID cartId) {
}
```

The controller or an adapter/resolver creates `CartContext` from authentication and the session. The service accepts that context:

```java
public CartView getCart(CartContext context) {
    return cartRepository.findByIdAndOwnerId(
                    context.cartId(), context.userId())
            .map(CartView::from)
            .orElseThrow(CartNotFoundException::new);
}
```

`CartContext` should not contain `HttpSession`, cookies, or the full `Authentication`. It only contains the data needed for the use case. This makes the service API easy to understand and easy to test.

### 2.2. Do not use the session as the primary business data store

The session can hold a reference ID, the current step of a wizard, or UI preferences. Data such as orders, balances, inventory, approvals, and ownership must be stored in a business datastore with appropriate transaction/consistency guarantees. If the service only interacts with a business repository, unit tests do not need a Spring Session repository.

If a use case genuinely manages a stateful workflow in the session, model the state as a plain object, such as `CheckoutState`, and test its state transitions independently. Serializing/deserializing that object into `HttpSession` is tested separately in the adapter/persistence layer.

## 3. Unit testing services with JUnit and Mockito

Service unit tests instantiate only the object under test and its direct dependencies. They do not need `@SpringBootTest`, starting Redis, `MockHttpSession`, or running the filter chain.

Example domain and repository:

```java
public record Cart(
        UUID id,
        String ownerId,
        Map<String, Integer> quantities) {

    public Cart add(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        Map<String, Integer> updated = new HashMap<>(quantities);
        updated.merge(sku, quantity, Integer::sum);
        return new Cart(id, ownerId, Map.copyOf(updated));
    }
}
```

```java
public interface CartRepository {
    Optional<Cart> findByIdAndOwnerId(UUID cartId, String ownerId);
    void save(Cart cart);
}
```

The service works only with Java types and the business repository:

```java
@Service
public class CartService {

    private final CartRepository cartRepository;

    public CartService(CartRepository cartRepository) {
        this.cartRepository = cartRepository;
    }

    public Cart addItem(
            String ownerId, UUID cartId, String sku, int quantity) {

        if (ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("Missing user");
        }

        Cart current = cartRepository
                .findByIdAndOwnerId(cartId, ownerId)
                .orElseThrow(CartNotFoundException::new);

        Cart updated = current.add(sku, quantity);
        cartRepository.save(updated);
        return updated;
    }
}
```

The business exception can be a small runtime exception type:

```java
public class CartNotFoundException extends RuntimeException {
    public CartNotFoundException() {
        super("Cart not found");
    }
}
```

`findByIdAndOwnerId` pushes the ownership condition into the repository query, preventing reading a cart by ID and forgetting to check its owner. The service does not know whether `ownerId` came from an OIDC principal, a session, or a test fixture.

### 3.1. Testing the happy path

```java
@ExtendWith(MockitoExtension.class)
class CartServiceTest {

    @Mock
    CartRepository cartRepository;

    @InjectMocks
    CartService cartService;

    @Test
    void addsItemToOwnedCart() {
        UUID cartId = UUID.randomUUID();
        Cart existing = new Cart(
                cartId, "user-42", Map.of("sku-a", 1));

        when(cartRepository.findByIdAndOwnerId(cartId, "user-42"))
                .thenReturn(Optional.of(existing));

        Cart result = cartService.addItem(
                "user-42", cartId, "sku-b", 2);

        assertThat(result.quantities())
                .containsEntry("sku-a", 1)
                .containsEntry("sku-b", 2);
        verify(cartRepository).save(result);
    }
}
```

This test verifies the rule for adding an item and the interaction with the business repository. It does not need to create a Spring application context. `MockitoExtension` initializes the mock and injects dependencies for the test.

### 3.2. Testing ownership and invalid input

```java
@Test
void doesNotUpdateCartOwnedByAnotherUser() {
    UUID cartId = UUID.randomUUID();
    when(cartRepository.findByIdAndOwnerId(cartId, "user-42"))
            .thenReturn(Optional.empty());

    assertThatThrownBy(() -> cartService.addItem(
            "user-42", cartId, "sku-a", 1))
            .isInstanceOf(CartNotFoundException.class);

    verify(cartRepository, never()).save(any());
}

@Test
void rejectsNonPositiveQuantity() {
    UUID cartId = UUID.randomUUID();
    Cart existing = new Cart(cartId, "user-42", Map.of());
    when(cartRepository.findByIdAndOwnerId(cartId, "user-42"))
            .thenReturn(Optional.of(existing));

    assertThatThrownBy(() -> cartService.addItem(
            "user-42", cartId, "sku-a", 0))
            .isInstanceOf(IllegalArgumentException.class);

    verify(cartRepository, never()).save(any());
}
```

Ownership tests should verify that the query is called with the exact user ID. If the system returns `404` for both non-existent resources and resources not owned by the caller, tests must verify that neither case leaks the existence of the resource.

## 4. Unit tests do not need to mock Spring Session repositories

A common design mistake is injecting `SessionRepository` into every service simply because the application uses Spring Session. This couples services to how sessions are stored even when the use case only needs `userId` or `cartId`.

You should not write a service like this if the goal is simply processing a cart:

```java
public Cart addItem(HttpServletRequest request, String sku, int quantity) {
    HttpSession session = request.getSession(false);
    String userId = (String) session.getAttribute("userId");
    // Business rules are mixed with how the session is retrieved.
    ...
}
```

This design forces unit tests to create a request/session or mock static context. It also makes the service hard to reuse from a message consumer, scheduler, or stateless REST API.

Move retrieving the user/cart context up to the web adapter. If a service genuinely must manipulate the session, extract that into a component with a clear responsibility, such as `CheckoutSessionStore`, and test that component separately with a fake repository or an integration test. Do not let every business rule know about Spring Session.

## 5. Testing controllers independently of the filter chain

Once the service is unit tested, you can test controller mappings separately. `MockMvcBuilders.standaloneSetup(...)` sets up the controller and required MVC infrastructure without automatically registering the entire Spring Security filter chain or Spring Session filter.

The controller example above accepts `Principal` and `@SessionAttribute`. A standalone test can supply the principal and session attribute directly:

```java
@Test
void mapsSessionContextToServiceArguments() throws Exception {
    UUID cartId = UUID.randomUUID();
    CartService service = mock(CartService.class);
    Cart cart = new Cart(cartId, "user-42", Map.of("sku-a", 2));
    when(service.addItem("user-42", cartId, "sku-a", 2))
            .thenReturn(cart);

    CartController controller = new CartController(service);
    MockMvc mvc = MockMvcBuilders.standaloneSetup(controller).build();

    mvc.perform(post("/api/cart/items")
            .principal(() -> "user-42")
            .sessionAttr("app.cart.id", cartId)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"sku-a","quantity":2}
                    """))
            .andExpect(status().isOk());

    verify(service).addItem("user-42", cartId, "sku-a", 2);
}
```

This test verifies that the controller receives the principal, extracts the right session attribute, parses the request body, and calls the service with the converted arguments. It does not verify that the user actually logged in, that CSRF is valid, or that the session attribute is stored in Redis.

`standaloneSetup` fits well when the controller has explicit dependencies and you need fast mapping tests. For validation, exception advice, converters, or custom MVC configuration, you may need to register those components in standalone setup or use `@WebMvcTest` to test the MVC slice configuration.

## 6. What are MockMvc sessions and MockHttpSession for?

`MockHttpSession` is an in-memory session object for Servlet testing. It lets you attach attributes to a request without starting a real session repository.

Example:

```java
MockHttpSession session = new MockHttpSession();
session.setAttribute("app.cart.id", cartId);

mvc.perform(get("/api/cart")
        .session(session)
        .principal(() -> "user-42"))
    .andExpect(status().isOk());
```

Or use `.sessionAttr("app.cart.id", cartId)` to add an attribute to the session managed by MockMvc.

These tests are useful for verifying how controllers/argument resolvers handle session attributes. However:

- `MockHttpSession` does not write sessions to Redis or JDBC.
- It does not check whether `SessionRepositoryFilter` is registered in the correct order.
- It does not check cookie serializer settings, cookie name, domain, path, or SameSite.
- It does not check TTL, expiration events, or session sharing across instances.
- Using `.session(mockSession)` keeps the mock object inside the test; it is not equivalent to a browser sending a session ID cookie and the server restoring the session from a repository.

Do not use a `MockHttpSession` test to conclude that Spring Session Redis/JDBC is working. Use the right kind of test for what needs to be proven.

## 7. When to use @WebMvcTest?

`@WebMvcTest` creates an MVC slice with selected controllers, MVC converters, validation, and web components. It does not load the full application context and usually mocks service dependencies.

There are two different testing approaches:

### 7.1. Testing MVC only, without running filters

If the goal is route mapping, JSON serialization, validation, and data conversion, you can use:

```java
@WebMvcTest(CartController.class)
@AutoConfigureMockMvc(addFilters = false)
class CartControllerMvcTest {
    // Mock CartService and test mapping/validation.
}
```

`addFilters = false` removes filters from the MockMvc test. This isolates the controller, but it means the test does not verify authentication, authorization, CSRF, session fixation, `SessionRepositoryFilter`, or other filters. Do not treat this test as a security test.

### 7.2. Testing the security filter chain

When you need to verify endpoint security, keep filters enabled and provide the required security configuration:

```java
@WebMvcTest(CartController.class)
@Import(SecurityConfiguration.class)
class CartControllerSecurityTest {
    // Mock service, enable Spring Security filters.
}
```

You can use Spring Security test support such as `@WithMockUser`, `user(...)`, and `csrf()` to construct test requests. For example, with a POST endpoint using cookie/session authentication, tests should verify:

- Anonymous requests are rejected or redirected to login according to policy.
- Authenticated users can call allowed endpoints.
- Users lacking the required authority cannot access restricted functionality.
- POST requests without a CSRF token are rejected when CSRF is enabled.
- POST requests with a valid CSRF token proceed to the controller.
- Session fixation protection and logout are verified in appropriate integration tests.

These tests can still mock the service and do not require Redis. The goal is to test filter/security behavior, not session persistence.

## 8. Distinguishing filter tests from business logic tests

An endpoint can be rejected before the controller is invoked. If a test only wants to check calculation rules, there is no need to set up security filters. If a test wants to prove that anonymous requests are blocked, filters must run.

| Testing question | Filters | Real Spring Session store | Recommended approach |
|---|---:|---:|---|
| Is the cart total formula correct? | No | No | Service/domain unit test |
| Is a user who does not own the cart rejected? | Not required if service accepts user ID and repository checks ownership | No | Service unit test + repository behavior |
| Does the controller extract the right cart ID from the session attribute? | No | No | Standalone MockMvc or MVC slice |
| Are anonymous users prevented from accessing protected endpoints? | Yes | Not necessarily | Security MockMvc test |
| Does the CSRF filter reject POST without a token? | Yes | Not necessarily | Security MockMvc test |
| Is `HttpSession` persisted in Redis? | Spring Session filter enabled | Yes | Integration test with Redis |
| Is the session shared between two instances? | Yes | Yes | Multi-instance integration test |
| Do TTL and expiration events work? | Session integration enabled | Yes | Redis/JDBC repository integration test |

Do not add a Redis container to every unit test. Conversely, do not mock the session repository in a test and claim that TTL or cross-instance behavior has been verified.

## 9. Testing the Spring Session repository in a separate layer

When the goal is to verify session persistence, create an integration test with a real repository. You can use Redis Testcontainers or a database test suitable for a JDBC repository. Tests should check repository operations directly or send requests through the filter chain depending on scope.

With a synchronous `SessionRepository`, you can check the basic contract:

```java
@SpringBootTest
class SessionRepositoryIntegrationTest {

    @Autowired
    SessionRepository<? extends Session> sessionRepository;

    @Test
    void savesAndLoadsSession() {
        verifyRepositoryContract(sessionRepository);
    }

    private static <S extends Session> void verifyRepositoryContract(
            SessionRepository<S> repository) {
        S session = repository.createSession();
        session.setAttribute("app.test.marker", "value-1");
        repository.save(session);

        S loaded = repository.findById(session.getId());
        assertThat(loaded).isNotNull();
        assertThat(loaded.getAttribute("app.test.marker"))
                .isEqualTo("value-1");
    }
}
```

Generic types and injected APIs may need to be adjusted for the specific repository/version. For Redis, use a dedicated test namespace; for JDBC, use a test schema and clean up data after the test. Never run repository tests against a production datastore.

A repository contract test can verify create/find/save/delete, attributes, max inactive interval, and expiration behavior. If a test needs to prove cookie and filter integration, send HTTP requests through MockMvc with the Spring Session filters registered.

## 10. Testing through the Spring Session filter and real cookies in MockMvc

To test that the first request creates a session, the response issues a cookie, and the next request restores the session from the repository, the test must use a filter chain containing `SessionRepositoryFilter` and a real session repository.

High-level flow:

1. Send a request to an endpoint that creates a session attribute.
2. Extract the session cookie from the response using the configured cookie name.
3. Send a second request with only that cookie, without passing `MockHttpSession`.
4. Verify that the endpoint reads back the attribute from the repository.
5. If running two instances, send the first request to instance A and the second request to B.

Example test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SpringSessionHttpIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void sessionSurvivesAcrossHttpRequests() throws Exception {
        MvcResult created = mockMvc.perform(post("/test/session")
                        .with(csrf()))
                .andExpect(status().isOk())
                .andReturn();

        Cookie sessionCookie = created.getResponse()
                .getCookie("SESSION"); // replace with the application's cookie name

        assertThat(sessionCookie).isNotNull();

        mockMvc.perform(get("/test/session")
                        .cookie(sessionCookie))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.marker").value("value-1"));
    }
}
```

This is an illustrative skeleton; the test endpoint, security credentials, and cookie name must be configured for the project. If the POST endpoint requires authentication, supply a test user or perform a test login through the filter chain. Do not add `.session(mockHttpSession)` to the second request, because doing so defeats the purpose of testing the cookie/repository.

If the response does not issue a cookie, check whether the endpoint actually creates a session, the cookie serializer, filter order, and the session save lifecycle. If the cookie is present but the next request does not see the attribute, check the namespace, repository, serializer, and datastore connection.

## 11. Separating logic testing from filter testing with a port/adapter architecture

A testable design can be structured into:

- **Web adapter:** reads `Principal`, `@SessionAttribute`, path/query/body, and validation.
- **Application service:** orchestrates the use case using plain data types.
- **Domain model:** enforces business rules and invariants.
- **Business repository port:** interface for reading/writing business data.
- **Infrastructure adapter:** implements the repository using JDBC/JPA or external APIs.
- **Session adapter:** reads/saves session state when the use case genuinely requires it.

```mermaid
flowchart LR
    W[Servlet controller] --> C[Application command/context]
    W --> SA[Session adapter]
    SA --> SS[Spring Session repository]
    C --> S[Business service]
    S --> D[Domain rules]
    S --> P[Business repository port]
    P --> DB[(Business database)]
```

Unit tests can instantiate the service and mock `Business repository port`. Adapter tests check how `HttpSession` or Spring Session is converted. Integration tests verify the real repository. This layering prevents business bugs from being confused with cookie, filter, or Redis issues.

You do not need to create many interfaces just to mock them. Create an abstraction when it represents a meaningful boundary: a business repository, a session context provider, or an external identity provider. If a service only needs a `String userId`, passing that value directly is usually simpler than creating a generic `SessionService`.

## 12. Testing use cases with state in the session

Some business flows keep temporary state in the session, such as a multi-step wizard:

```java
public record CheckoutState(
        UUID cartId,
        int currentStep,
        boolean addressConfirmed) {

    public CheckoutState confirmAddress() {
        if (currentStep < 2) {
            throw new IllegalStateException("Address step has not been completed");
        }
        return new CheckoutState(cartId, currentStep, true);
    }
}
```

The `confirmAddress()` rule can be unit tested without `HttpSession`:

```java
@Test
void confirmsAddressOnlyAfterAddressStep() {
    CheckoutState state = new CheckoutState(UUID.randomUUID(), 2, false);

    CheckoutState updated = state.confirmAddress();

    assertThat(updated.addressConfirmed()).isTrue();
}
```

Then separately test the adapter that reads `CheckoutState` from the session, updates the state, and writes it back. With `SaveMode.ON_SET_ATTRIBUTE`, replacing the attribute with a new object in the session helps the repository detect the change more reliably than mutating an object in place.

If two requests can update the workflow state concurrently, unit testing the state transition is not enough. You need concurrency tests to verify lost updates, versioning, or conflict-handling rules. Do not store the sole copy of a critical business process in the session if strong durability and consistency are required.

## 13. Testing errors and exception mapping

Service unit tests should verify business errors such as:

- Cart or workflow does not exist.
- User does not own the resource.
- Invalid input.
- Current state does not allow the transition.
- Version conflict in the business repository.

Controller tests verify that exceptions are mapped to appropriate HTTP statuses/bodies via `@ControllerAdvice`. Filter tests verify authentication/authorization errors. Session repository integration tests verify Redis/JDBC failures, serialization errors, or timeouts.

Do not turn datastore errors into "session does not exist" unless you have verified that the repository returns `null`/empty according to its contract. A Redis/JDBC connection error is different from an expired session. In service unit tests, a mock repository can throw an exception to verify the service does not swallow errors; in integration tests, simulate a datastore outage to check error handling across the full request path.

## 14. Using `@Transactional` in tests within the right scope

`@Transactional` on a test normally rolls back changes within the database transaction managed by the test. It does not automatically roll back Redis, message brokers, files, or side effects outside the transaction.

Therefore:

- Unit tests with mocked repositories do not need `@Transactional`.
- JPA repository tests can use transaction rollback when appropriate.
- Spring Session Redis tests must delete the sessions/keys created or use a dedicated test namespace.
- JDBC session tests must verify the transaction manager/schema and clean up the right tables.
- If a service calls multiple resources, do not assume rolling back one database reverses every side effect.

Do not rely on `@Transactional` to clean up Spring Session Redis. Use the session ID created in the test and call repository delete, or create an isolated keyspace/namespace per test run.

## 15. Parallel testing and avoiding shared test data

When JUnit runs tests in parallel, tests can collide on the same session ID, user ID, or Redis namespace if fixtures are hardcoded. That creates flaky tests and causes one test to delete another test's session.

Best practices:

1. Generate a unique UUID for the cart, test user, or session per test.
2. Use a separate Redis namespace per test suite/build run if needed.
3. Clean up sessions/keys after the test, even if an assertion fails.
4. Do not share mutable `MockHttpSession` instances across test methods.
5. Do not depend on test execution order.
6. When testing concurrency, use barriers/latches to explicitly coordinate read and write timing.
7. Distinguish real race-condition failures from interference caused by shared fixtures.

If a test needs to prove two requests share the same session, share the cookie/session fixture only within that test. All other tests must use independent sessions.

## 16. Testing security while still avoiding Redis

The Spring Security filter chain can be tested with MockMvc and mocked services. `@WithMockUser`, the `user(...)` request post-processor, and `csrf()` help create authentication/CSRF state for tests. These tests can run real Spring Security filters without needing Spring Session Redis if the goal is only to verify authorization/CSRF.

Example matrix:

| Request | Configuration | Expected result |
|---|---|---|
| GET protected endpoint anonymously | Filters enabled | Redirect to login or 401 depending on entry point |
| POST without CSRF token | Authenticated user, CSRF enabled | 403 |
| POST with CSRF token | Authorized user | Controller is invoked |
| POST by user lacking authority | Valid CSRF | 403 from authorization layer |
| POST by valid user | Valid CSRF | Service is invoked exactly once |
| Request missing required session attribute | Valid user | Input/session context error mapped per policy |

Mock authentication does not prove the OIDC login flow or that `SecurityContext` is persisted through Spring Session. It only provides authentication for the test request. If you need to verify session-based login persistence, write an integration test through the login flow/cookie with a real repository.

## 17. Things you should not assert in business unit tests

Service unit tests should not check:

- What the session cookie is named or whether it has `HttpOnly`.
- Which filter runs before which filter.
- Whether the Redis TTL is exactly 30 minutes.
- Whether `SessionExpiredEvent` is published.
- Whether the session ID changes after login.
- Whether a request on instance B reads instance A's session.
- Whether Spring Security restores `SecurityContext` from a cookie.

Those are behaviors of the web/security/session infrastructure. Putting these assertions into service unit tests forces the test to set up the wrong layer or mock so heavily that it no longer verifies real behavior.

Conversely, session integration tests should not repeat every branch of business calculation. Test a few representative integration flows and keep the full rule matrix in fast unit tests.

## 18. Test selection matrix by goal

| Goal | Tool/annotation | Start datastore? | Run filter chain? |
|---|---|---:|---:|
| Domain rules | JUnit, AssertJ | No | No |
| Service and repository port | JUnit, Mockito | No | No |
| Controller mapping | `MockMvcBuilders.standaloneSetup` | No | No |
| MVC slice | `@WebMvcTest` | No | Depends on configuration |
| Security authorization/CSRF | MockMvc + Spring Security test | Not necessarily | Yes |
| Spring Session repository contract | `@SpringBootTest` or repository test configuration | Yes, test Redis/JDBC | Not necessarily |
| Cookie and `SessionRepositoryFilter` | `@SpringBootTest` + MockMvc | Yes | Yes |
| Multiple instances sharing sessions | Two app nodes + shared Redis/JDBC | Yes | Yes |
| TTL/expiration events | Repository integration test | Yes | Not necessarily |
| Session race conditions | Concurrent integration test | Yes | Depends on goal |

A balanced test suite typically has many unit tests, several MVC/security slice tests, and fewer integration tests running against Redis/JDBC. This structure keeps feedback fast while verifying critical infrastructure boundaries.

## 19. Common mistakes and how to fix them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Unit test needs to start Redis | Service depends directly on `SessionRepository` or `HttpSession` | Move session lookup to a web/session adapter; pass plain context to the service |
| Service test fails due to empty SecurityContext | Service reads `SecurityContextHolder` statically | Pass the mapped user ID/principal as a service parameter |
| `MockHttpSession` test passes but production loses sessions | Test does not run the real Spring Session filter/repository | Add a cookie-based integration test with Redis/JDBC |
| `addFilters=false` makes tests pass but production endpoint returns 403 | Test skipped security filters | Add security tests with filters enabled and CSRF/user post-processors |
| `@Transactional` does not clean up Redis | Redis does not participate in the test's JDBC transaction | Delete sessions/keys explicitly or use a dedicated test namespace |
| Controller test instantiates too many beans | Using full application context for simple mappings | Use standalone MockMvc or `@WebMvcTest` |
| Integration tests are slow and hard to diagnose | Mixing unit, security, Redis, and business assertions in one test | Separate tests by boundary and goal |
| Parallel tests delete each other's sessions | Sharing session ID/namespace | Use unique UUIDs, isolated namespaces, and cleanup |
| Test does not verify the session cookie | Passing `.session(mockSession)` on every request | Extract the cookie from the response and send it in the next request |
| Security test uses `user()` and assumes login is tested | Mock user bypasses the authentication flow | Test OIDC/form login separately if you need to verify the authentication protocol |

## 20. Workflow for organizing tests in a Spring Session application

When building or maintaining a Servlet application using Spring Session, you can organize testing in this order:

1. Put business rules in a domain/service that does not depend on the Servlet API or session repository.
2. Pass the user ID, session-derived context, and commands to the service using explicit data types.
3. Write unit tests for success, validation, ownership, state transitions, and business errors with JUnit/Mockito.
4. Write controller tests to verify request mapping, validation, `Principal`, `@SessionAttribute`, and response DTOs.
5. Write separate security tests with filters enabled to check authentication, authorization, and CSRF.
6. Write repository integration tests with Redis/JDBC to check create/find/save/delete, serialization, and TTL.
7. Write HTTP integration tests via cookies to verify `SessionRepositoryFilter` and session persistence across requests.
8. If deploying multiple instances, send consecutive requests to different nodes using the same cookie.
9. Use isolated namespaces/users/session IDs and explicit cleanup so tests can run in parallel.
10. Use full `@SpringBootTest` only when you need to verify wiring or multi-component interactions; do not use it for every service rule.

Testing business logic independently of filters and session stores does not reduce system coverage; it puts each assertion in the right layer. Services are tested quickly with plain data and mocked business repositories, controllers are tested with MockMvc, security filters are tested with the filter chain enabled, and Spring Session Redis/JDBC is verified by integration tests with a real datastore. Separating layers clearly helps pinpoint whether a failure lies in business rules, HTTP/security, or persistence, while keeping the test suite fast enough to run frequently.
