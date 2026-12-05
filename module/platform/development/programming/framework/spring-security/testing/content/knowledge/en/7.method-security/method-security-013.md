# Verifying Side Effects That May Have Occurred Before @PostAuthorize Denies Access

In Spring Security Method Security, `@PostAuthorize` makes its decision **after the target method has executed and produced a result**. When the expression is not satisfied, Spring Security can block the result and return HTTP `403 Forbidden`, yet database writes, messages sent, or external system calls **may have already executed beforehand**. Tests that assert only `403` are insufficient to prove a denied operation caused no side effects.

This lesson focuses on Servlet applications using `MockMvc` and `spring-security-test`, and extends verification to Reactive applications with `WebTestClient`. The goal is to distinguish **permission to receive a result** from **permission to perform an action**, write tests measuring both HTTP status and post-call state, and place permission checks ahead of operations that cause side effects.

## 1. When Does `@PostAuthorize` Actually Check?

Once `@EnableMethodSecurity` is enabled, Spring Security uses Spring AOP to apply authorization interceptors to Spring bean methods. The two common annotations have different semantics:

- `@PreAuthorize`: checks before allowing the method body to run; if denied, the method body never executes.
- `@PostAuthorize`: checks the return value via `returnObject` **after the method body has executed**; if denied, the result does not reach the caller through normal flow.

Example:

```java
@PostAuthorize("returnObject.owner().equals(authentication.name)")
public DocumentView preview(long documentId) {
    recordView(documentId);               // Already ran before permission check
    return new DocumentView(documentId, "alice");
}
```

When user `bob` calls `preview` for a document owned by `alice`, the post-method expression evaluates to `false`. In a Servlet HTTP request protected by Spring Security, the authorization failure is typically translated to `403`. Even so, `recordView` was already invoked.

```mermaid
sequenceDiagram
    participant Client
    participant Security as Spring Security
    participant Service as Service bean
    participant Effect as Counter / DB / external system
    Client->>Security: GET /documents/42/preview (bob)
    Security->>Service: Call method via proxy
    Service->>Effect: Record view
    Effect-->>Service: Executed
    Service-->>Security: DocumentView(owner=alice)
    Security->>Security: @PostAuthorize checks returnObject
    Security-->>Client: 403 Forbidden
    Note over Client,Effect: Response is blocked yet side effects may remain
```

**Key takeaway:** A `403` response proves the caller did not receive the result at the tested HTTP boundary; it **does not prove** all changes inside the method were reverted.

### Types of Side Effects to Consider

| Side effect before returning | When `@PostAuthorize` denies |
| --- | --- |
| Incrementing `AtomicInteger` or mutating in-memory state | Still mutated; DB transactions do not roll back Java heap state |
| DB writes via repository/JDBC/JPA | May have committed, remain in an active transaction, or roll back; actual transaction boundaries must be examined |
| Sending email, calling REST API, publishing to Kafka/RabbitMQ | External effects do not automatically revert when Java throws an authorization error |
| Writing outbox/event rows in DB | Depends on the transaction enclosing the write and when the publisher reads the outbox |
| Writing audit/metrics/tracing | May be an intentionally retained trail; clarify which policies are acceptable |
| Creating files, updating cache, calling `REQUIRES_NEW` | Can survive independently of an outer transaction rollback |

Not every side effect is a bug. For example, auditing a **denied access attempt** may be a security requirement. The question to verify is: *which business side effects must strictly never occur when a user lacks permission?*

## 2. Minimal Servlet Model to Observe the Issue

The example uses Spring Boot 3.x, Java 17+, Spring MVC, Spring Security, and JUnit 5. Test dependencies require `spring-boot-starter-test` and `spring-security-test`; the snippets below omit `package` and `import` lines to emphasize execution flow. Test configuration must load **real Spring beans through the Method Security proxy**, rather than replacing the entire service with a mock.

Enable method security and require authenticated requests:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/documents/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
```

Create the return type and a side-effect probe. `AtomicInteger` makes execution order observable without requiring database assumptions:

```java
record DocumentView(long id, String owner) {}

@Component
class ViewProbe {
    private final AtomicInteger recordedViews = new AtomicInteger();

    void recordView() {
        recordedViews.incrementAndGet();
    }

    int count() {
        return recordedViews.get();
    }

    void reset() {
        recordedViews.set(0);
    }
}
```

A service illustrating the **risky pattern**: checking ownership only after incrementing the counter.

```java
@Service
class DocumentService {
    private final ViewProbe probe;

    DocumentService(ViewProbe probe) {
        this.probe = probe;
    }

    @PostAuthorize("returnObject.owner().equals(authentication.name)")
    public DocumentView preview(long id) {
        probe.recordView();                 // Side effect happens first
        return new DocumentView(id, "alice");
    }
}
```

Controller invoking the service through an injected bean, ensuring calls pass through Spring Security's proxy:

```java
@RestController
@RequestMapping("/documents")
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}/preview")
    DocumentView preview(@PathVariable long id) {
        return service.preview(id);
    }
}
```

`GET` is used here to illustrate recording a view count. In real applications, `GET` should preserve HTTP safety semantics; never use it for meaningful business state changes such as payments or ownership transfers.

## 3. `MockMvc` Must Assert Both HTTP Status and Side Effects

`@WithMockUser` prepares a mock `Authentication` in `SecurityContext`. It suits service authorization tests without verifying real passwords or JWT signatures. `@SpringBootTest` + `@AutoConfigureMockMvc` traverses the filter chain and controller in a real Spring context.

```java
@SpringBootTest
@AutoConfigureMockMvc
class PostAuthorizeSideEffectMvcTest {

    @Autowired MockMvc mvc;
    @Autowired ViewProbe probe;

    @BeforeEach
    void resetProbe() {
        probe.reset();
    }

    @Test
    @WithMockUser(username = "bob")
    void deniedResultButBodyAlreadyRecordedView() throws Exception {
        mvc.perform(get("/documents/42/preview"))
            .andExpect(status().isForbidden());

        // This is the existing behavior of the @PostAuthorize-only design.
        assertThat(probe.count()).isEqualTo(1);
    }

    @Test
    @WithMockUser(username = "alice")
    void allowedResultAlsoRecordsView() throws Exception {
        mvc.perform(get("/documents/42/preview"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.owner").value("alice"));

        assertThat(probe.count()).isEqualTo(1);
    }
}
```

The first case intentionally **demonstrates a design flaw**, so it asserts the counter equals `1`. Do not mistake a test documenting this behavior for the desired safety guarantee.

A test requiring **zero side effects for unauthorized callers** looks like this:

```java
@Test
@WithMockUser(username = "bob")
void deniedRequestMustNotCauseBusinessSideEffect() throws Exception {
    mvc.perform(get("/documents/42/preview"))
        .andExpect(status().isForbidden());

    assertThat(probe.count()).isZero(); // RED with the implementation in section 2
}
```

This test **must fail** on a service lacking protection before running the method body. It provides reproducible evidence of the bug to be fixed.

| Scenario | Expected HTTP | Counter with `@PostAuthorize` alone | Desired safe policy |
| --- | --- | ---: | ---: |
| `alice` views her own data | `200` | 1 | 1 |
| `bob` views `alice`'s data | `403` | 1 | 0 |
| Unauthenticated | `401` or redirect to login page per entry point | 0 if blocked at HTTP | 0 |
| Authorized, yet service errors before writing | Depends on exception mapping | 0 | 0 |

**Testing note:** use `@WithMockUser(username = "bob")` to isolate "authenticated but unauthorized" from authentication failures. Testing anonymous/`401` requires an explicit entry point configuration to guarantee a deterministic HTTP status, because form-login apps may redirect.

## 4. Fixing the Design: Check Permissions Before Touching State

If ownership can be determined from the `id` parameter, move the necessary condition to `@PreAuthorize`. `@PostAuthorize` can still be kept as an additional check on the returned object.

Simple policy example for the illustrative data:

```java
@Component("documentPermission")
class DocumentPermission {

    public boolean canPreview(long documentId, Authentication auth) {
        return documentId == 42L && "alice".equals(auth.getName());
    }
}
```

In a real system, this policy must query trusted metadata/ACLs from a repository using `documentId` and the current account; `42` and `alice` simply keep this illustration self-contained.

Update the service annotations:

```java
@PreAuthorize("@documentPermission.canPreview(#p0, authentication)")
@PostAuthorize("returnObject.owner().equals(authentication.name)")
public DocumentView preview(long id) {
    probe.recordView();
    return new DocumentView(id, "alice");
}
```

`#p0` refers to the first argument without relying on compiler parameter-name retention. Now the pre-method interceptor denies `bob` **before** `recordView()` is called, so `deniedRequestMustNotCauseBusinessSideEffect` turns PASS.

Do not rely solely on `@PreAuthorize("isAuthenticated()")`, because it does not check permissions on the specific resource. Furthermore, if permissions can change between querying the ACL and writing, enforce consistency with appropriate transactions/locks/conditional updates. `@PostAuthorize` detects a stale result, yet cannot undo side effects from a state race.

### When Ownership Is Only Known After Reading Data

Sometimes a resource must be loaded before its owner is known. **Read and verify permissions first**, and only then call the service that causes side effects. Calls must cross two separate Spring beans for the interceptor to apply.

```java
@Service
class AuthorizedDocumentReader {
    @PostAuthorize("returnObject.owner().equals(authentication.name)")
    public DocumentView load(long id) {
        // In practice: read from repository without performing business side effects.
        return new DocumentView(id, "alice");
    }
}

@Service
class DocumentActionService {
    private final AuthorizedDocumentReader reader;
    private final NotificationPort notifications;

    DocumentActionService(AuthorizedDocumentReader reader,
                          NotificationPort notifications) {
        this.reader = reader;
        this.notifications = notifications;
    }

    public void notifyOwner(long id) {
        DocumentView document = reader.load(id); // Can be denied here.
        notifications.send(document);            // Only called after passing check.
    }
}
```

`NotificationPort` is the application's notification-sending adapter interface. In tests, use a mock port and `verifyNoInteractions(notifications)` when `bob` is denied; no real emails or messages are sent. If `load` and `notifyOwner` are placed in the same bean and called via `this.load(id)`, normal **self-invocation** bypasses the AOP proxy—a common reason `@PostAuthorize` fails to run.

For complex write operations, the cleaner approach is verifying permissions and guarding mutations inside the business transaction before any writes or event emissions; response-level authorization serves only as defense-in-depth.

## 5. `@Transactional` Does Not Guarantee Rollback After `@PostAuthorize`

This is the sharpest hazard when side effects are persistent data changes. `@Transactional` and `@PostAuthorize` both rely on advisors/interceptors. **Interceptor ordering decides** whether denial happens before or after the transaction commit point.

Two orderings produce opposite results:

```text
Case A - post-method check sits outside the transaction:
@PostAuthorize [
    @Transactional [ begin -> DB write -> commit ]
    -> check returnObject -> DENY
]
Result: HTTP 403 may occur while the record is already committed.

Case B - transaction wraps the post-method check:
@Transactional [ begin ->
    method writes DB -> @PostAuthorize DENY -> rollback
]
Result: DB changes within the same transaction can be rolled back.
```

Never infer Case B just from seeing the two annotations stacked together:

```java
@Transactional
@PostAuthorize("returnObject.owner().equals(authentication.name)")
public DocumentView updateAndReturn(...) {
    // database update
    // ...
}
```

Spring Security documentation advises against `@PostAuthorize` on DB-writing methods because mutations have already occurred before the check. When you must rely on a transaction for rollback, explicitly configure **transaction advice ordering** so it encloses after-method authorization, ensure the exception triggers rollback, and verify with integration tests against a real DB. Even then, a `REQUIRES_NEW` transaction already committed in a sub-service will persist, and outbound email/HTTP/MQ calls will not roll back automatically.

Specifically verify:

1. Spring AOP advisor ordering for your exact framework version and `@EnableTransactionManagement` configuration.
2. Which transaction actually encloses the write; whether `REQUIRES_NEW`, `@Async`, or publishers run outside the transaction.
3. Whether the authorization error propagates across the transaction boundary or is caught by a handler and converted into another result.
4. **Committed** state after the request, not merely entities sitting in a persistence context or a test-managed transaction.

Therefore, prefer **authorizing before write operations**. Proper rollback configuration is a secondary safeguard, not a substitute for checking permissions prior to business actions.

## 6. Verifying DB and External Systems Instead of Only Counters

`AtomicInteger` is great for proving the method body ran, yet it does not prove records were committed. For real operations, add integration tests observing persistence boundaries.

For example, suppose an application has a `document_access_log` table and the desired behavior is creating no business log when denied:

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentPersistenceSecurityTest {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    @WithMockUser(username = "bob")
    void deniedRequestMustNotPersistAccessLog() throws Exception {
        long id = 42L;

        int before = jdbc.queryForObject(
            "select count(*) from document_access_log where document_id = ?",
            Integer.class, id);

        mvc.perform(get("/documents/{id}/preview", id))
            .andExpect(status().isForbidden());

        int after = jdbc.queryForObject(
            "select count(*) from document_access_log where document_id = ?",
            Integer.class, id);

        assertThat(after).isEqualTo(before);
    }
}
```

This snippet is a **skeleton pattern for DB-backed applications**; it does not run directly against the `AtomicInteger` service from section 2. Real schema, repository, and write logic are needed. Seed fixed fixtures or use isolated test databases/containers so tests do not interfere with one another; never rely on global counter values left by another environment.

Avoid annotating the entire integration test with `@Transactional` when the goal is checking committed state after an HTTP request: a test-managed transaction that rolls back at test end can hide commit bugs. Execute the request, then inspect the DB via an independent connection/read transaction appropriate to the application. For async flows, check outboxes, queues, consumers, or use mock/fake adapters to observe whether events were published.

For outbound email or HTTP:

```java
@Test
@WithMockUser(username = "bob")
void rejectedCommandMustNotSendNotification() {
    assertThatThrownBy(() -> documentActionService.notifyOwner(42L))
        .isInstanceOf(AccessDeniedException.class);

    verifyNoInteractions(notificationPort);
}
```

This test requires `documentActionService` and `notificationPort` injected from the Spring test context, with `notificationPort` replaced by a test double; the reader bean must remain the real bean carrying method security. Never mock the annotated service itself and claim the annotation was tested.

## 7. Reactive: Checking Emitted Values and Observing Side Effects Upon Subscribe

In WebFlux, use `@EnableReactiveMethodSecurity` and return `Mono`/`Flux` so the interceptor works with Reactor Context. For `Mono<DocumentView>`, post-authorization checks the value when the `Publisher` emits it. Creating a `Mono` does not mean inner operations executed; observe **subscription time**.

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveSecurityConfig {}

@Service
class ReactiveDocumentService {
    private final ViewProbe probe;

    ReactiveDocumentService(ViewProbe probe) {
        this.probe = probe;
    }

    @PostAuthorize("returnObject.owner().equals(authentication.name)")
    public Mono<DocumentView> preview(long id) {
        return Mono.fromSupplier(() -> {
            probe.recordView();  // Runs when Mono is subscribed.
            return new DocumentView(id, "alice");
        });
    }
}

@RestController
class ReactiveDocumentController {
    private final ReactiveDocumentService service;

    ReactiveDocumentController(ReactiveDocumentService service) {
        this.service = service;
    }

    @GetMapping("/reactive/documents/{id}/preview")
    Mono<DocumentView> preview(@PathVariable long id) {
        return service.preview(id);
    }
}
```

In a **separate WebFlux application** (do not mix in the Servlet configurations from earlier sections), bind `WebTestClient` to the Spring `ApplicationContext` and apply test security configuration. Test with `mockUser("bob")`:

```java
@SpringBootTest
class ReactivePostAuthorizeSideEffectTest {
    @Autowired ApplicationContext context;
    @Autowired ViewProbe probe;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        probe.reset();
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void deniedReactiveResultStillTriggeredSideEffect() {
        client.mutateWith(mockUser("bob"))
            .get().uri("/reactive/documents/42/preview")
            .exchange()
            .expectStatus().isForbidden();

        assertThat(probe.count()).isEqualTo(1);
    }
}
```

`springSecurity()` and `mockUser` here are helpers from `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers`. The application's `SecurityWebFilterChain` must allow authenticated users to reach the controller so method security's denial is exercised. Using `Mono.fromSupplier` ensures the example does not trigger side effects eagerly when the `Publisher` is constructed.

For flows that must guarantee zero side effects before permission is granted, verify permissions **before creating or subscribing to a mutating pipeline**, such as `@PreAuthorize` with an appropriate reactive policy or an explicitly ordered `load → authorize → mutate` chain. With reactive databases, also verify `TransactionalOperator`/reactive transaction commit points and external system interactions.

## 8. Recommended Test Matrix

A thorough method security test suite checks not only "allowed/denied," but also proves **post-request state**.

| Test case | Identity | Outcome | Side-effect assertion |
| --- | --- | --- | --- |
| Valid access | Owner or matching role/scope | `200` or expected business result | Exact expected number of operations |
| Cross-owner access | Authenticated user lacking permission | `403`/`AccessDeniedException` | Zero prohibited business side effects |
| Unauthenticated | Anonymous | `401`/redirect per config | Does not enter business method |
| Missing authority | User with identity, missing scope/role | `403` | No writes and no outbound calls |
| Result belongs to wrong owner after read | Permission checked on return value | `403` | Only explicitly approved reads/telemetry allowed |
| Data/transaction race | Ownership changes between check and write | Denied or conflict per business rules | Unauthorized changes not committed |
| Exception after write | Valid caller, yet service fails | Appropriately mapped status | Rollback/compensation matches expectations |
| Reactive path | `mockUser` or `mockJwt` | `403` for unauthorized | No events/DB writes upon subscription when policy denies |

For endpoints using JWT/OAuth2, replace `@WithMockUser` with `jwt()` from `spring-security-test` in `MockMvc`, or `mockJwt()` in `WebTestClient`, to test `claim → authority/principal` mapping without signing real tokens. Do not treat these helpers as tests of JWT signature verification or end-to-end OIDC login; test security filters/decoders/providers separately when that is the target.

Mistakes that make tests worthless:

- Asserting only `andExpect(status().isForbidden())` and concluding nothing changed.
- Mocking or calling `new DocumentService(...)` instead of the Spring proxy, skipping the interceptor.
- Making internal `this.methodAnnotated()` calls on the same bean, bypassing AOP.
- Checking only a mock repository call and assuming a transaction rolled back; inspect the DB at a committed boundary.
- Letting tests run concurrently on shared state without isolating fixtures or probes.
- Using `@WithMockUser` when production policies inspect specific JWT claims; test identities must reflect the actual principal/authorities being tested.
- Confusing permitted security audit logging with business side effects that must be blocked.

## 9. Self-Verification Practice

1. Run the service in section 2 and the first two tests in section 3. Observe that `bob`'s request returns `403` **yet** `probe.count() == 1`.
2. Add the test expecting `probe.count() == 0` for `bob`. Confirm it fails against the `@PostAuthorize`-only version.
3. Add the policy and `@PreAuthorize` from section 4. Rerun the tests: `bob` is blocked before the method runs, while `alice` still gets `200`.
4. Replace `ViewProbe` with a DB-writing adapter, run an integration test not wrapped in a test transaction, and inspect rows after the request.
5. Add a fake outbound adapter and assert unauthorized callers trigger zero notification calls.
6. If your application uses WebFlux, create the `Mono` version in section 7 and prove the side effect runs before `@PostAuthorize` signals an error to the subscriber; then move the permission check ahead of the side effect.

**Completion criteria:** For any operation **prohibited from causing side effects**, tests must simultaneously verify (a) the caller is denied and (b) persisted data, messages/outbound actions, and post-request business state still obey the policy. `403` is only half the proof.

## References

- [Spring Security — Method Security (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`/`@PostAuthorize` lifecycle, guidance against `@PostAuthorize` on DB-writing methods.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser` and service testing.
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): attaching mock identities to HTTP requests.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): reactive methods and authorization interceptors.
- [Spring Security — WebTestClient Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `springSecurity()`, `mockUser()`, and mocking authentication in reactive tests.
