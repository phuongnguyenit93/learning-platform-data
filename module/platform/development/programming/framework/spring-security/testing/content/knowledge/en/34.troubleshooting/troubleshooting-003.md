# UserDetails Does Not Exist at the Time the Annotation Is Processed

A Spring Security test can fail **before the first statement in `@Test` runs**. The test has `@WithUserDetails("alice")`; the database also has code creating user `alice` in `@BeforeEach`; yet the result is `UsernameNotFoundException` or a `SecurityContext` creation error from the test listener. The problem is usually not the controller returning the wrong 401/403, but rather that **Spring Security Test looks up `UserDetails` too early**, before test data or mocks have been prepared.

Within the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module, this lesson focuses on when the annotation is processed, how `@WithUserDetails` loads data from `UserDetailsService`, and how to fix it at the right layer. The module's goal is to verify real authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** via `MockMvc` and **Reactive** via `WebTestClient`, along with `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases.

**Key takeaway:** `@WithUserDetails` is not responsible for creating users. It **calls `UserDetailsService` to look up an existing user** at a specific point in the test lifecycle. For the test to succeed, **the lookup bean, the user data, and the lookup timing** must all be right.

## 1. Recognizing That the Error Comes from the Test Listener, Not HTTP Authorization

Common symptoms:

- The test has `@WithUserDetails("alice")`, yet throws `UsernameNotFoundException: alice` or an equivalent exception from `loadUserByUsername("alice")`.
- Breakpoints/logs inside the `@Test` method never run; `MockMvc.perform(...)` or `WebTestClient.exchange()` is never called.
- Placing a breakpoint in `@BeforeEach` reveals the user-creation method has not executed yet when the lookup occurs.
- A Mockito `UserDetailsService` is not stubbed yet, so `loadUserByUsername(...)` returns `null`, causing the context factory to fail.
- Using `@WebMvcTest` or a test slice where the application's real `UserDetailsService` does not appear in the application context.
- Multiple `UserDetailsService` beans exist, or the bean name differs from the one specified in the annotation.

A typical failing test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AccountSecurityTest {

    @Autowired UserRepository userRepository;
    @Autowired MockMvc mockMvc;

    @BeforeEach
    void createUser() {
        userRepository.save(
            new AppUser("alice", "encoded-password"));
    }

    @Test
    @WithUserDetails("alice")
    void aliceCanReadProfile() throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isOk());
    }
}
```

This is an **ordering bug pattern**, not a standalone test with complete `AppUser`, repository, mapping, and security configuration. Under the default configuration of `@WithUserDetails`, the listener may look up `alice` **before** `@BeforeEach.createUser()`; thus even valid data-creation code cannot help a lookup at that point.

### Distinguishing from Other Failure Types

| Symptom | Most likely failure layer | Investigation direction |
|---|---|---|
| `UsernameNotFoundException` when annotation builds context | Fixture/listener/`UserDetailsService` | Setup timing and user data |
| `NoSuchBeanDefinitionException` or `UserDetailsService` not found | Spring TestContext | Test slice, beans/imports |
| Multiple services and ambiguous bean lookup | Spring bean selection | `userDetailsServiceBeanName` |
| `MockMvc` returns 401 after reaching endpoint | Authentication/filter chain | Was the principal attached to the request properly? |
| `MockMvc` returns 403 | Authorization/CSRF | Roles/authorities, CSRF policy |
| Test reports 404 | Routing or domain data | Route mapping, resource existence |
| JWT/OIDC test fails on issuer, signature, nonce | Real token validation | Decoder/IdP, do not confuse with `UserDetails` lookup |

Do not fix an early-annotation-processing error by loosening `authorizeHttpRequests(...).permitAll()`. That strips endpoint protection while **failing to solve why `UserDetails` does not exist**.

## 2. @WithMockUser and @WithUserDetails Are Truly Different

These two annotations are not interchangeable ways of writing the same thing:

| Characteristic | `@WithMockUser` | `@WithUserDetails` |
|---|---|---|
| Principal source | Spring Security Test builds a fake principal from the annotation | `UserDetailsService.loadUserByUsername(...)` |
| Requires user in database? | **No** | **Yes**, if the service queries the database |
| Requires `UserDetailsService` bean? | No for default mock behavior | **Yes**, bean of the right name/type |
| Which role/authority config is checked? | Per declared `roles` or `authorities` | Per returned `UserDetails.getAuthorities()` |
| Custom application principal | Does not automatically use a custom domain principal | Can use the principal returned by `UserDetailsService` |
| Verifies password or whether locked user can log in? | No | **Also does not prove** login authentication mechanisms |
| Setup timing | Spring Security Test listener | Spring Security Test listener; data must exist at lookup time |

Example requiring no real user:

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = {"ROLE_READER"})
void canReadWithMockPrincipal() throws Exception {
    mockMvc.perform(get("/api/me"))
            .andExpect(status().isOk());
}
```

Example requiring `UserDetailsService`:

```java
@Test
@WithUserDetails("alice")
void canReadWithPrincipalFromUserDetailsService()
        throws Exception {
    mockMvc.perform(get("/api/me"))
            .andExpect(status().isOk());
}
```

If you only need to test a controller and a `hasRole("READER")` rule, `@WithMockUser` may be simpler. If the controller requires a `CustomUserDetails` with `tenantId`, `accountId`, or service-specific data, `@WithUserDetails` is closer to the application's real principal **provided the fixture exists at the right moment**.

**Important limitation:** Even if `UserDetailsService` returns a locked user, building a mock authentication from `@WithUserDetails` does not automatically pass through `AuthenticationManager`, password checks, or real login account-locking checks. To prove login rejects disabled/locked users, test the real authentication provider/HTTP login.

## 3. When Is the Annotation Processed?

Spring Security Test uses `WithSecurityContextTestExecutionListener` to read supported annotations, build the `SecurityContext`, and clean up the context after the test. The decisive setting is the `setupBefore` attribute.

Normally, `@WithUserDetails` defaults to:

```java
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_METHOD)
```

`TEST_METHOD` corresponds to the **Spring `TestExecutionListener.beforeTestMethod`** callback. In a properly Spring-integrated JUnit Jupiter test, this callback runs **before JUnit's `@BeforeEach`**.

If you choose:

```java
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
```

the context is created in **`beforeTestExecution`**, which normally runs **after `@BeforeEach` and before the `@Test` method body**.

### Timeline

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant S as Spring TestContext
    participant W as WithSecurityContextTestExecutionListener
    participant DB as Repository / UserDetailsService
    J->>S: Create test instance and dependency injection
    J->>S: beforeTestMethod callbacks
    S->>W: setupBefore=TEST_METHOD (default)
    W->>DB: loadUserByUsername("alice")
    Note over W,DB: May fail because @BeforeEach has not run yet
    J->>J: @BeforeEach prepares user or Mockito stubbing
    J->>S: beforeTestExecution callbacks
    S->>W: setupBefore=TEST_EXECUTION (if selected)
    W->>DB: loadUserByUsername("alice")
    Note over W,DB: @BeforeEach data is now ready
    J->>J: Run @Test and request assertions
    J->>S: After-test callbacks / security context cleanup
```

This diagram illustrates the two setup **options**; a single annotation on a test uses the timing it is configured with, not necessarily performing both lookups.

| Milestone | Event | Does the user created in `@BeforeEach` exist yet? |
|---|---|---|
| Before `beforeTestMethod` | Spring context/injection ready | Not yet, if only created in `@BeforeEach` |
| `beforeTestMethod` | Listener processes `TEST_METHOD` | **No** |
| `@BeforeEach` | Test creates fixture/stubs service | **Yes**, once setup finishes |
| `beforeTestExecution` | Listener processes `TEST_EXECUTION` | **Yes**, if setup succeeded |
| `@Test` | Method testing HTTP/service | Yes, unless cleaned up or hidden by another transaction |

**Distinction:** `TEST_METHOD` and `TEST_EXECUTION` are `TestExecutionEvent` values in Spring Security Test, not JUnit `@TestInstance` lifecycle settings. Changing `@TestInstance(PER_CLASS)` does not change the listener's ordering before `@BeforeEach`.

## 4. Most Common Fix: setupBefore = TEST_EXECUTION

When data is only prepared in `@BeforeEach`, shift the context creation timing:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;

@SpringBootTest
@AutoConfigureMockMvc
class AccountSecurityTest {

    @Autowired UserRepository users;
    @Autowired MockMvc mvc;

    @BeforeEach
    void prepareAlice() {
        users.save(UserFixtures.aliceReader());
    }

    @Test
    @WithUserDetails(
        value = "alice",
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
    void aliceHasReadAccess() throws Exception {
        mvc.perform(get("/api/me"))
                .andExpect(status().isOk());
    }
}
```

This is an **integration pattern**; `UserRepository`, `UserFixtures`, and the `/api/me` endpoint belong to the illustrative application and must be implemented separately to run. The point to verify is that **the annotation does not look up Alice before `prepareAlice()` completes**.

When switching to `TEST_EXECUTION`, still ensure:

- `users.save(...)` actually makes the data readable under `UserDetailsService`'s transaction visibility.
- The username used by the service is genuinely `alice`; do not confuse email/display name.
- The `UserDetailsService` bean in the test context queries the **same database/schema** where `@BeforeEach` saved the user.
- No other test deletes the record while the listener performs its lookup.
- The user data has authorities matching the endpoint's rules.

**Important:** `TEST_EXECUTION` fixes **fixture preparation timing in `@BeforeEach`**; it does not fix a wrong lookup bean, wrong username, different DB, or broken `UserDetailsService` mapping.

### When Using @BeforeEach to Stub a Mock UserDetailsService

The same failure occurs even without a database:

```java
// In a Spring test where the UserDetailsService bean is mocked
// with @MockitoBean (newer) or @MockBean (older projects).

@MockitoBean
UserDetailsService userDetailsService;

@BeforeEach
void stubAlice() {
    UserDetails alice = User.withUsername("alice")
            .password("{noop}not-real")
            .authorities("ROLE_READER")
            .build();

    when(userDetailsService.loadUserByUsername("alice"))
            .thenReturn(alice);
}

@Test
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void readWithStubbedUserDetails() throws Exception {
    mvc.perform(get("/api/me"))
            .andExpect(status().isOk());
}
```

With `setupBefore=TEST_METHOD`, Spring Security Test calls the mock **before `stubAlice()` runs**. Mockito returns its default value (typically `null`), causing Authentication creation to fail. Switching to `TEST_EXECUTION` ensures stubbing completes before the factory invokes the service.

This pattern requires a Spring test class with `MockMvc` and an actually configured security chain. `@MockitoBean` is Spring Framework's annotation in supported versions; older Spring Boot projects may use `@MockBean`, which has been replaced/deprecated in newer generations. Do not declare both on the same bean without a specific reason.

### Why Not Stub Inside the @Test Body?

```java
@Test
@WithUserDetails("alice")
void wrongOrder() {
    when(userDetailsService.loadUserByUsername("alice"))
        .thenReturn(alice);
    // Too late: the listener already looked up the user before this line.
}
```

An exception in the test listener **cannot be caught by `assertThrows(...)` inside the `@Test` body**, because the method body has not started yet. To test context-creation behavior, write a separate unit test for the factory/service or configure the fixture properly before the listener.

## 5. Another Stable Option: User Already Exists When the Context Is Built

If tests use a fixed set of users, you can configure a test `UserDetailsService` with data **ready at bean creation time**, independent of `@BeforeEach`:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@TestConfiguration
class FixedUsersTestConfig {

    @Bean
    UserDetailsService testUserDetailsService() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}test-only")
                .authorities("ROLE_READER")
                .build(),
            User.withUsername("bob")
                .password("{noop}test-only")
                .authorities("ROLE_GUEST")
                .build());
    }
}
```

Import this configuration into an appropriately scoped test context:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(FixedUsersTestConfig.class)
class FixedPrincipalSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    @WithUserDetails("alice")
    void aliceCanRead() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk());
    }
}
```

Users are already inside `InMemoryUserDetailsManager` when the bean is initialized, so the default lookup before `@BeforeEach` succeeds. This is a clean option when you do not need to test production repository persistence.

**Watch out for multiple beans of the same type:** if the application already defines a production `UserDetailsService` and the test imports another service, bean selection can become ambiguous. Decide whether the test config replaces it or explicitly specify the bean by name; do not add another bean and assume the annotation will automatically pick the right one.

### Pre-Seeded Database Data

A database test can create users via migrations/fixture setup when the application context starts, or via a test preparation step running **before the listener**. The core requirement is: when `@WithUserDetails` performs its lookup, the user **is already committed/visible in the right transaction/schema**.

With `@Sql`, script execution timing also depends on `SqlScriptsTestExecutionListener` and the execution phase. If you must rely on setup inside `@BeforeEach`, `TEST_EXECUTION` is clearer and less sensitive to listener ordering interactions. Do not assume every `@Sql` script always finishes before every security listener, especially when a project customizes ordering or listeners.

## 6. UserDetailsService Bean Not Found in the Test Context

Another kind of failure occurs **even when the user exists in the database**: the annotation runs in a Spring application context **that does not contain the `UserDetailsService` bean you think it is using**.

This often appears with test slices:

```java
@WebMvcTest(controllers = MeController.class)
class MeControllerTest {

    @Autowired MockMvc mvc;

    @Test
    @WithUserDetails("alice")
    void readsAlice() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk());
    }
}
```

`@WebMvcTest` only loads an MVC slice, not the application's full component graph/repositories. A `CustomUserDetailsService` declared in the service layer may **not be discovered**. Depending on auto-configuration and current settings, the test may lack a matching bean or get a default service **that does not contain alice**. Verify your specific case.

**Two intentional solutions:**

1. If you only want to test **controller + HTTP authorization**, create a mock user with `@WithMockUser` or `.with(user(...))`; do not pull a database/repository into an MVC slice just to get a principal name.
2. If you need the exact `UserDetails` principal from the service, bring a test `UserDetailsService` into the slice with `@Import(...)` or test configuration, and ensure user `alice` exists before the annotation lookup.

Example adding beans to an MVC slice:

```java
@WebMvcTest(controllers = MeController.class)
@Import({
    FixedUsersTestConfig.class,
    MvcSecurityTestConfig.class
})
class MeControllerSliceTest {

    @Autowired MockMvc mvc;

    @Test
    @WithUserDetails("alice")
    void aliceCanRead() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));
    }
}
```

`FixedUsersTestConfig` was described in section 5. `MvcSecurityTestConfig` is a test `SecurityFilterChain` configuration, for example:

```java
@TestConfiguration
class MvcSecurityTestConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/me").hasRole("READER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Illustrative controller, using the request's `Authentication` directly:

```java
@RestController
class MeController {
    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }
}
```

These snippets combine into a Spring MVC fixture once appropriate imports (`MockMvc`, Spring MVC annotations, `HttpSecurity`, `SecurityFilterChain`, `Customizer`, `Map`) are added. It tests the `ROLE_READER` policy through the filter chain; it does **not** perform login/password checks.

### Do Not Automatically Escalate Scope to @SpringBootTest

Switching every test to `@SpringBootTest` may make the bean appear, but it also initializes databases, IdP clients, caches, and unrelated infrastructure. Tests become slower and more environment-dependent. Pick the smallest scope sufficient for verification:

| Goal | Suitable test |
|---|---|
| Controller returns identity info from a mock user | `@WebMvcTest` + `@WithMockUser` |
| Controller needs `CustomUserDetails` and real fixture authorities | `@WebMvcTest` + service fixture + `@WithUserDetails` |
| Verify `UserDetailsService` mapping from repository | Service/repository integration test |
| Verify filter chain with real database and session | `@SpringBootTest` + `@AutoConfigureMockMvc` |
| Verify real login/password | `AuthenticationManager` or end-to-end HTTP login |

If the application's service is created via bean conditions/profiles, check profiles, `@ConditionalOn...`, and test slice configuration. Importing a service with many dependencies does not automatically provide those dependencies; you may need scoped test replacement beans.

## 7. Multiple UserDetailsService Beans: Specify Which Bean to Use

An application may have separate services for employees and partners:

```java
@Bean("employeeUserDetailsService")
UserDetailsService employeeUsers() {
    return new InMemoryUserDetailsManager(
        User.withUsername("alice")
            .password("{noop}test-only")
            .authorities("ROLE_EMPLOYEE")
            .build());
}

@Bean("partnerUserDetailsService")
UserDetailsService partnerUsers() {
    return new InMemoryUserDetailsManager(
        User.withUsername("partner-1")
            .password("{noop}test-only")
            .authorities("ROLE_PARTNER")
            .build());
}
```

When multiple beans of the same type exist, the annotation should specify the bean:

```java
@Test
@WithUserDetails(
    value = "alice",
    userDetailsServiceBeanName = "employeeUserDetailsService")
void usesEmployeeDirectory() throws Exception {
    mvc.perform(get("/employee/me"))
        .andExpect(status().isOk());
}
```

If `userDetailsServiceBeanName` is misspelled, the factory may fail to find the service even if the user exists in another service. If the bean is right but the lookup username does not exist in that service, it still reports user not found.

**Distinguish the names:**

- `value = "alice"` in `@WithUserDetails` is the **username passed to `loadUserByUsername`**, not the bean name.
- `userDetailsServiceBeanName = "employeeUserDetailsService"` is the **Spring bean name**, not a role or registration ID.
- `@WithUserDetails` does not automatically deduce which service holds the user based on request path or tenant claim.

When the actual role is `ROLE_EMPLOYEE`, `hasRole("EMPLOYEE")` checks that authority string using the standard role prefix. Do not use `hasAuthority("EMPLOYEE")` and then blame a 403 on the user not existing.

## 8. Username, Email, and Tenant: "Record Exists" Does Not Mean Lookup Succeeds

A system may log in by email while the test passes a nickname:

```java
// Repository has record:
// username = "alice"
// email    = "alice@example.test"

@WithUserDetails("alice@example.test")
```

If `UserDetailsService.loadUserByUsername(...)` only queries the `username` column, it will not find the record. Conversely, if the service queries by email, `@WithUserDetails("alice")` may fail.

Additional commonly overlooked causes:

- **Case sensitivity:** `Alice` does not automatically equal `alice`; depends on normalizer logic / SQL collation.
- **Whitespace:** `"alice "` is not necessarily trimmed before lookup.
- **Tenant:** the same username may exist across two tenants; the test service needs the right tenant context or query key.
- **Soft delete / active flag:** repository filters may exclude deactivated records.
- **Not flushed/committed:** the insert ran, but another transaction cannot see it yet.
- **Different datasource/schema:** setup and lookup may point to two different H2/Testcontainers schemas.
- **Service cache:** a cache returns stale data or misses a newly inserted user without proper invalidation.

When debugging, call the service directly **in a separate check** to verify the lookup contract:

```java
@Test
void fixtureUserCanBeLoadedByTheConfiguredService() {
    UserDetails alice = userDetailsService
            .loadUserByUsername("alice");

    assertThat(alice.getUsername()).isEqualTo("alice");
    assertThat(alice.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("ROLE_READER");
}
```

This test only verifies the service finds the user **when the method body runs**. It does not prove the user existed **before `@BeforeEach`**, so do not use its result to conclude `setupBefore=TEST_METHOD` will definitely succeed.

## 9. Database and Transactions: Data Exists but Is Not Visible Yet

In database-backed tests, there are three layers to check:

1. **Was the data created?** Did `repository.save(...)` run before the lookup?
2. **Does the service query the same place?** Are datasource/schema/profile/test container identical?
3. **Is the data visible to the transaction?** Was the insert flushed/committed when the lookup runs in another transaction/thread?

### When Data Is Created in @BeforeEach

With a synchronous test-managed transaction on the same thread, `@BeforeEach` and `beforeTestExecution` can see the same transactional context. Use `TEST_EXECUTION` to move the lookup after setup. However, do not assume this applies to an HTTP server running on another thread:

```text
JUnit test thread:
  begin test transaction -> @BeforeEach insert alice
  -> listener @WithUserDetails lookup
  -> @Test body / HTTP request

Live HTTP server thread:
  request -> independent service transaction
```

If using `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP server runs separately and may not see uncommitted data from the test-managed transaction; even if **the listener on the test thread** finds alice, the server endpoint may still not see the record. Putting `@Transactional` on a test does **not automatically** enlist every server request into the test's transaction.

### When Using MockMvc

`MockMvc` typically simulates Servlet requests inside the test process and can operate within the test-managed transaction, depending on controller/service execution flow. If the backend uses `@Async`, message listeners, or separate threads, visibility differs again. Therefore, verify the actual data path rather than treating `MockMvc` and a live server as transactionally identical.

### When Using a Reactive Repository

With R2DBC, `save(...)` typically returns a publisher:

```java
Mono<UserRecord> saved = repository.save(testUser);
// Only creates the Mono; does not guarantee the insert completed.
```

If test setup does not subscribe/await the publisher, the data may not exist yet when the annotation lookup runs. Also distinguish `ReactiveUserDetailsService` (reactive) from `UserDetailsService` (imperative), which `@WithUserDetails` relies on. Do not call `block()` inside a WebFlux handler to force a reactive service to behave imperatively; if an integration test needs reactive data setup, complete the publisher in the **test harness** and use WebFlux-appropriate mock identity tools.

### Do Not Try to Fix Ordering with Sleep

`Thread.sleep(1000)` does not create the user earlier than `@WithUserDetails`. If the listener runs **before `@BeforeEach`**, waiting only slows down the test. If data commits asynchronously, use a deterministic completion signal rather than guessing timings.

## 10. Test Context and Mock Bean Lifecycle

When using a Mockito-backed `UserDetailsService` in Spring Test:

| Situation | Possible outcome | Solution |
|---|---|---|
| Mock stubbed in `@BeforeEach`; default annotation | Listener invokes mock before stubbing | `setupBefore=TEST_EXECUTION` |
| Mock stubbed inside `@Test` body | Always too late for annotation lookup | Set up before event or don't use annotation |
| Mock declared but wrong username stubbed | Returns null/user not found | Match exact argument and verify stubbing |
| Both real service and mock service exist | Wrong bean picked or ambiguous | Replace right bean, choose explicit name |
| Test slice lacks required service | Cannot look up user | `@Import` fixture service or `@WithMockUser` |
| Multiple tests mutate stubbing on singleton mock | Behavior changes under parallel runs | Do not reset/stub shared mock concurrently; isolate context/tests |

In particular, Spring TestContext can cache the application context across multiple test classes. A mock `UserDetailsService`, fake repository, or cache placed in the context may be reused across tests with that configuration. Do not let test A call `reset(mock)` or alter the same bean's behavior while test B's `@WithUserDetails` listener is looking up a user.

Example of "passes alone but fails in parallel":

```text
Test A (@BeforeEach): stub alice -> UserDetails Alice
Test B (@BeforeEach): reset shared UserDetailsService mock
Test A (beforeTestExecution): lookup alice -> null
Test A: SecurityContext creation error before @Test
```

This diagram illustrates a **race that can happen when mocks are shared improperly**. A better approach is per-test-class beans/mocks/fixtures, or an immutable test service holding fixed users. Do not fix it by sharing a static `SecurityContext` across two tests, as that risks leaking identities.

## 11. Reactive/WebFlux: UserDetailsService and ReactiveUserDetailsService Are Not the Same

In Reactive apps, username/password authentication is typically configured with `ReactiveUserDetailsService`, for example:

```java
@Bean
ReactiveUserDetailsService reactiveUsers() {
    UserDetails alice = User.withUsername("alice")
        .password("{noop}test-only")
        .authorities("ROLE_READER")
        .build();
    return username -> "alice".equals(username)
            ? Mono.just(alice)
            : Mono.empty();
}
```

This bean is **not an imperative `UserDetailsService`**. `@WithUserDetails("alice")` looks for a bean of the imperative API and may fail to find the user even though real reactive login works. You do not need to create a blocking adapter just to make the annotation pass.

To test WebFlux authorization with a mock user, use the Reactive helper:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient
    .mutateWith(mockUser("alice").roles("READER"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.name").isEqualTo("alice");
```

Or use a test `UserDetails` built by a factory:

```java
UserDetails alice = User.withUsername("alice")
    .password("{noop}test-only")
    .authorities("ROLE_READER")
    .build();

webTestClient
    .mutateWith(mockUser(alice))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

Both examples assume `WebTestClient` is wired with a matching `SecurityWebFilterChain` and route. They mock Authentication **directly on the HTTP test exchange**, without querying `ReactiveUserDetailsService` or verifying real login passwords.

### When You Want to Test the Real ReactiveUserDetailsService

Test the publisher and the missing-user case directly:

```java
StepVerifier.create(
        reactiveUserDetailsService.findByUsername("alice"))
    .assertNext(user -> {
        assertThat(user.getUsername()).isEqualTo("alice");
        assertThat(user.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("ROLE_READER");
    })
    .verifyComplete();

StepVerifier.create(
        reactiveUserDetailsService.findByUsername("unknown"))
    .verifyComplete();
```

Then, if the goal is HTTP authentication, enable `httpBasic()`/login in the security config and send credentials through `WebTestClient` instead of `mutateWith(mockUser(...))`. Ensure the test password encoder/provider and web filters actually run.

### Testing Mono Directly Requires the Right Reactor Context

If only testing a service that consumes an authenticated identity:

```java
Authentication alice = new UsernamePasswordAuthenticationToken(
    "alice", "not-real",
    List.of(new SimpleGrantedAuthority("ROLE_READER")));

Mono<String> principalName = ReactiveSecurityContextHolder
    .getContext()
    .map(context -> context.getAuthentication().getName());

StepVerifier.create(principalName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();
```

This tests **context propagation per subscription**. It does not prove the user exists in a database or that a password was verified. Furthermore, `@WithMockUser` in Reactive tests depends on test listeners and the corresponding Reactor Context mechanism; for direct publishers, `contextWrite(...)` makes the precondition explicit and readable.

## 12. Diagnostic Workflow from Stack Trace to Root Cause

An effective investigation **pinpoints the exact moment the exception occurs** before editing fixtures.

### Step 1 — Confirm Whether the Exception Occurs Before the HTTP Request

Set breakpoints on:

- `@BeforeEach` in the test;
- `UserDetailsService.loadUserByUsername(...)`;
- the `mockMvc.perform(...)` or `webTestClient.exchange()` line.

Observe the order. If the service lookup runs before both `@BeforeEach` and the test method, check `setupBefore` before changing controllers or security rules.

A stack trace may contain frames similar to:

```text
WithSecurityContextTestExecutionListener.beforeTestMethod(...)
WithUserDetailsSecurityContextFactory.createSecurityContext(...)
UserDetailsService.loadUserByUsername("alice")
UsernameNotFoundException: alice
```

This is an **illustration of component names**, not a verbatim stack trace for every version. The factory may wrap or translate exceptions; identifying the source of failure matters more than matching exact wording.

### Step 2 — Check Where the Annotation Is Placed

`@WithUserDetails` can be placed on a **method** or **class**:

```java
@WithUserDetails("alice")
class AccountTests {
    @Test
    void testOne() {}

    @Test
    void testTwo() {}
}
```

With a class-level annotation, **every affected method** in that scope causes the listener to look up Alice, even tests that do not directly need a principal. If an individual test checks anonymous access or missing-user failure, a class-level annotation can obscure the test's goal or trigger an early failure.

Prefer method-level annotations when cases need different identities. If using a custom meta-annotation with `@WithSecurityContext`, inspect both its `setupBefore` and the factory creating the context, not only places where `@WithUserDetails` appears explicitly.

### Step 3 — Check Which Bean Type Exists and How It Is Selected

In the application context:

```java
@Autowired ApplicationContext context;

@Test
void showsAvailableUserDetailsServiceBeans() {
    Map<String, UserDetailsService> beans =
            context.getBeansOfType(UserDetailsService.class);

    assertThat(beans).containsKey(
        "employeeUserDetailsService");
}
```

This snippet is for tests expecting a service with that bean name. If the service is absent or named differently, adjust the test config or `userDetailsServiceBeanName`. Do not print entire bean objects, datasource credentials, or sensitive data into CI logs.

In Reactive tests, also check `ReactiveUserDetailsService` instead of assuming it automatically substitutes for `UserDetailsService`.

### Step 4 — Check the Lookup Value and Data Location

Verify:

- Does the value passed to `@WithUserDetails(value = "...")` match the key the service expects?
- Does `UserDetailsService` look up by username, email, or a tenant composite key?
- Do the repository and service share the same datasource/schema/profile?
- If using a mock, was the stub configured **before** `beforeTestExecution`?
- If using transactions, is the data visible in the same transaction/thread?
- If using fake data, does the service actually return a non-null `UserDetails` object?

Do not "fix" `UsernameNotFoundException` by making tests create a fallback user with all authorities. That fixture may pass allowed cases while **losing the ability to test negative cases**.

### Step 5 — Distinguish Setup Errors from HTTP/Security Policy Errors

Only after the annotation lookup succeeds, check:

1. Was the Spring Security filter chain applied to `MockMvc`/`WebTestClient`?
2. Is the principal of the type expected by the controller?
3. Do authorities match `ROLE_READER` or `SCOPE_xxx` per policy?
4. Does a POST require CSRF?
5. Is the request failing with 401, 403, 404, or a redirect? Which layer caused it?

A 401 after the annotation successfully sets up the user is usually not "user does not exist." It may mean the test client omitted the Spring Security configurer, session/dispatch lost the context, or another endpoint/chain is configured. Conversely, a 403 may be a **correct test** when the user has an unauthorized role.

```mermaid
flowchart TD
    A["Test fails"] --> B{"Did @Test body / request run yet?"}
    B -->|"No"| C["Inspect @WithUserDetails listener"]
    C --> D{"Does @BeforeEach create user/stub?"}
    D -->|"Yes"| E["setupBefore=TEST_EXECUTION"]
    D -->|"No"| F["Check bean, username, DB visibility"]
    E --> F
    B -->|"Yes"| G{"Which status or exception?"}
    G -->|"401 / login redirect"| H["Authentication, session, filter chain"]
    G -->|"403"| I["Authority, CSRF, AccessDeniedHandler"]
    G -->|"404"| J["Routing or domain data"]
    G -->|"Runtime exception"| K["Controller/service/principal type"]
    F --> L["Build right fixture and re-run test"]
    H --> L
    I --> L
    J --> L
    K --> L
```

## 13. Control Test Pattern After Fixing UserDetails Lookup

A good regression suite does not stop at "Alice lookup succeeds." Prove the HTTP policy works for Alice, Bob, and anonymous requests. Using `FixedUsersTestConfig` and `MvcSecurityTestConfig` from previous sections:

```java
@WebMvcTest(controllers = MeController.class)
@Import({FixedUsersTestConfig.class, MvcSecurityTestConfig.class})
class UserDetailsAuthorizationRegressionTest {

    @Autowired MockMvc mvc;

    @Test
    @WithUserDetails("alice")
    void readerCanReadProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));
    }

    @Test
    @WithUserDetails("bob")
    void guestCannotReadReaderProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

With the given configuration:

- Alice has `ROLE_READER`, passes `hasRole("READER")`, and receives 200.
- Bob has `ROLE_GUEST`, is mock-authenticated yet lacks permission, and receives 403.
- Anonymous is rejected by the `httpBasic()` entry point, typically returning 401.

These expectations belong to this lesson's fixtures. If an application uses form/OIDC login, anonymous may get a 302 redirect; with a custom access-denied handler, the response may also differ. Always keep **under-privileged control cases** to test real protection, without relaxing rules to `permitAll()` to hide setup errors.

### When Users Are Created in @BeforeEach

With a database or mock service that must be prepared per test, repeat the cases while declaring:

```java
@BeforeEach
void prepareUsers() {
    users.save(UserFixtures.aliceReader());
    users.save(UserFixtures.bobGuest());
}

@Test
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void readerCanAccessAfterFixtureSetup() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk());
}

@Test
@WithUserDetails(
    value = "bob",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void guestIsForbiddenAfterFixtureSetup() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isForbidden());
}
```

This snippet is an example inside a class with the right repository and controller, not a standalone compilable file. Crucially, **both annotations use `TEST_EXECUTION`**, because data for both Alice and Bob is only created in `@BeforeEach`.

Another approach is to make the users fixtures that exist when the bean/context is created, and keep the default `TEST_METHOD`. Pick **one consistent fixture model** for the suite, avoiding global seeding plus repeated inserts that trigger unique constraint violations.

## 14. When Should You Not Use @WithUserDetails?

`@WithUserDetails` fits when a test needs a specific `UserDetails` **produced by the service**, including a custom principal or authorities derived from a user record. Not every test needs it.

| Testing goal | Preferred choice | Reason |
|---|---|---|
| Controller only needs username and role | `@WithMockUser` or `user(...)` | Independent of database/service |
| Controller needs the application's real `UserDetails` principal | `@WithUserDetails` | Looks up user from service and uses fixture's real authorities |
| Need to test exception when username does not exist | Unit/integration test `UserDetailsService.loadUserByUsername` | Exception is asserted directly in test body |
| Need to test wrong password or locked account | Test real `AuthenticationManager`/HTTP login | Annotation bypasses credential verification |
| JWT Resource Server | Servlet `jwt()` or Reactive `mockJwt()` for authorization | Properly typed `JwtAuthenticationToken` principal |
| OIDC Login | `oidcLogin()`/`mockOidcLogin()` for post-login | `OidcUser`, not `UserDetails` |
| WebFlux using `ReactiveUserDetailsService` | `mockUser()` or direct reactive service test | Do not force an imperative service into Reactive |
| Test real OAuth2/OIDC Authorization Code flow | Mock IdP, callback, token/JWKS integration | Mock principal does not issue HTTP token requests |

For example, if a controller declares:

```java
@GetMapping("/api/tenant")
String tenant(@AuthenticationPrincipal CustomUserDetails user) {
    return user.getTenantId();
}
```

`@WithMockUser` does not build `CustomUserDetails` by default, so the method may receive `null` or fail when used. In that case, `@WithUserDetails` or a request post-processor building the right principal may fit better. Still, if you only want to test tenant authorization logic, separate it from login/password mechanics so negative cases stay clear.

### Use a Request Post-Processor Instead of the Listener When Data Is Prepared Late

If the user is only constructed inside the test body and you prefer not to use the annotation listener:

```java
@Test
void principalCreatedInsideTestCanBeUsedOnRequest()
        throws Exception {
    UserDetails alice = User.withUsername("alice")
        .password("{noop}test-only")
        .authorities("ROLE_READER")
        .build();

    mvc.perform(get("/api/me").with(user(alice)))
        .andExpect(status().isOk());
}
```

`.with(user(alice))` takes the object created right inside the test, so it does not depend on `@WithUserDetails` setup timing. **However**, it also does not query the database or verify passwords. If the test is meant to verify `UserDetailsService`, you still need a dedicated test for the service.

## 15. "Quick Fixes" That Break Security Meaning

| Action | Why it is problematic | Better solution |
|---|---|---|
| Replacing `@WithUserDetails` with `@WithMockUser(roles="ADMIN")` everywhere | May grant excessive permissions, hiding real role bugs | Pick helper by goal, least-privilege role |
| Adding `permitAll()` so 401/403 disappears | Removes HTTP protection policy | Keep rules and fix fixture/context |
| `Thread.sleep()` before the test body | Does not fix a lookup happening before the test | Use `setupBefore=TEST_EXECUTION` or early seeding |
| Writing `SecurityContextHolder` to a static variable | Leaks principals across tests/threads | Per-request/test context, standard cleanup |
| Returning a default user when lookup fails | Can turn lookup failure into unauthorized authentication | Let service fail, fix test data |
| Using shared mock/DB and calling `reset()` in `@BeforeEach` in parallel runs | Races with other tests creating context | Isolate mocks/database fixtures |
| Disabling Spring Security Test listener | Annotations stop working; tests may fail with 401 | Configure proper listener and setup timing |
| Calling `block()` in a reactive handler to invoke user service | Blocks event loop, breaks reactive design | Mock Reactive identity or compose publishers properly |

**Specifically:** `UsernameNotFoundException` during annotation lookup is a **test data/fixture preparation bug** for `@WithUserDetails`. Do not alter a production `UserDetailsService` to return a fallback user just to fix a test. In real authentication, missing usernames must be handled safely by the designed authentication mechanism.

## 16. Interaction with Custom TestExecutionListeners

A test may declare:

```java
@TestExecutionListeners(
    listeners = CustomFixtureListener.class,
    mergeMode = TestExecutionListeners.MergeMode.REPLACE_DEFAULTS)
```

If all default listeners are replaced without retaining the required ones, the test may **lose** `WithSecurityContextTestExecutionListener` or other Spring TestContext components. In that case, the symptom may be that the annotation fails to set a principal rather than throwing a missing-`UserDetails` error.

Do not arbitrarily use `REPLACE_DEFAULTS` just to add one test listener. Consider `MERGE_WITH_DEFAULTS` and check ordering when a custom listener must create users **before** the security listener. If using `setupBefore=TEST_EXECUTION`, custom listeners and fixture setup must still finish before the corresponding `beforeTestExecution` event.

### @BeforeEach Ordering in Class Hierarchies

JUnit Jupiter has defined rules for invoking `@BeforeEach` across superclasses and subclasses. If the superclass seeds a user while the subclass resets the repository afterward, by `beforeTestExecution` the user may be gone. Conversely, if the subclass creates the user after proper cleanup, `TEST_EXECUTION` sees the final data.

When failures appear only in subclasses:

- Inspect `@BeforeEach` methods in both superclass and subclass.
- Check whether `@AfterEach` or reset hooks run in the wrong phase.
- Check whether a class-level `@WithUserDetails` applies to methods that do not need a principal.
- Check JUnit `PER_CLASS` lifecycle and shared fields in parallel runs.

Fix by **organizing fixtures clearly**; do not rely on identically named methods or annotation tricks to dodge a misplaced reset.

## 17. Root Cause and Fix Matrix

| Observation | Confirmation signal | Preferred fix | Control test |
|---|---|---|---|
| Data inserted in `@BeforeEach` yet lookup runs first | Lookup breakpoint hits before setup | `setupBefore=TEST_EXECUTION` | User found; authorized endpoint 200 |
| Mock service stubbed in `@BeforeEach` yet listener sees null | Mockito hasn't received `when(...).thenReturn(...)` | Change event; do not stub in `@Test` body | Service invoked with right username |
| Missing `UserDetailsService` bean | Spring context lacks bean or slice didn't import | Import fixture service or choose `@WithMockUser` | Lookup bean by type succeeds |
| Multiple `UserDetailsService` beans | Multiple beans implement same interface | Specify `userDetailsServiceBeanName` | Alice gets exact authorities from service |
| Username differs from repository key | Alice/email/case/tenant mismatch | Fix fixture key, do not add fallback | Service looks up exact username |
| User uncommitted or wrong DB | Test setup sees record, service lookup does not | Align transaction/DB, complete insert | Service sees data at right milestone |
| User filtered out by soft delete | Query adds active/tenant filter | Seed active record or write separate negative test | Active user loaded; inactive denied |
| WebFlux has only `ReactiveUserDetailsService` | No imperative service exists | Use `mockUser()`/reactive service test | WebTestClient sees right principal |
| Listener replaced | `@TestExecutionListeners(REPLACE_DEFAULTS)` | Keep required default listeners | Annotation builds context properly |
| Lookup succeeds yet HTTP returns 403 | Invalid authorities or CSRF | Fix fixture authorities/CSRF, do not loosen policy | Authorized user 200, under-privileged 403 |
| Fails only in parallel | Shared mock/DB cache reset | Isolate state and fixtures per test | Concurrent runs stable |

**Do not change multiple things at once.** For example, if you suspect `@BeforeEach` runs too late, change only `setupBefore` first. If it still reports user missing, check the bean and username. Switching to `@WithMockUser` and seeing tests turn green only proves another mock principal approach works—**it does not prove the user service issue was fixed**.

## 18. Pre-Close Diagnostic Checklist

A short checklist to help ensure the failure does not recur in CI:

- [ ] `spring-security-test` dependency and appropriate Spring TestContext/extension are present.
- [ ] The test clearly knows whether its principal comes from `@WithMockUser`, `@WithUserDetails`, or a request post-processor.
- [ ] If using `@WithUserDetails`, a `UserDetailsService` bean of the right name/type exists in the **test application context**, not just production.
- [ ] `value` matches the key queried by `loadUserByUsername(...)`; do not confuse email, display name, or tenant.
- [ ] Data/stubs exist **before the event** selected by `setupBefore`.
- [ ] Users created in `@BeforeEach` use `TEST_EXECUTION` or are seeded earlier than the default listener.
- [ ] Mocks are not reset after stubbing or mutated by another class during parallel execution.
- [ ] With databases, setup and lookup share the same datasource/schema; transaction visibility is verified.
- [ ] If using `@WebMvcTest`, required beans/factories are imported or an appropriate mock principal is used.
- [ ] If multiple `UserDetailsService` beans exist, the annotation specifies the exact bean.
- [ ] WebFlux tests do not attempt to use imperative `@WithUserDetails` against a `ReactiveUserDetailsService`-only setup.
- [ ] The suite covers authorized users allowed, under-privileged users denied, and anonymous requests rejected per entry point.
- [ ] Fixes do not introduce fallback admin principals or disable HTTP security.
- [ ] Annotation success is not treated as proof that real login/password/JWT/OIDC token validation works.
- [ ] Re-run the test class and neighboring tests in multiple orders to rule out shared fixtures/races.

## 19. Lab Exercise: From Annotation Error to Regression Tests

Suppose a Servlet profile-management app exists. `GET /api/me` requires `ROLE_READER` and returns the username. `UserDetailsService` queries the `app_user` table by username. Current test:

```java
@BeforeEach
void setup() {
    users.save(UserFixtures.aliceReader());
}

@Test
@WithUserDetails("alice")
void readMyProfile() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk());
}
```

When run, the test throws `UsernameNotFoundException` before `mvc.perform(...)` starts. Resolve it in sequence:

1. **Verify ordering.** Set breakpoints at `@BeforeEach`, `UserDetailsService.loadUserByUsername("alice")`, and the `@Test` body. Observe that lookup runs before setup.
2. **Fix the timing milestone.** Update the annotation to `setupBefore=TestExecutionEvent.TEST_EXECUTION`. Do not add sleep or remove HTTP security.
3. **Check the bean.** If the error persists, use `ApplicationContext.getBeansOfType(UserDetailsService.class)` to verify the service. If using `@WebMvcTest`, import an appropriate service fixture.
4. **Check the username.** If `UserDetailsService` queries by email, align `@WithUserDetails(value=...)` or the fixture with the contract.
5. **Check the database.** Verify repository setup and service use the same schema and the transaction sees the record.
6. **Check authorization.** Create Bob with `ROLE_GUEST`. Test Bob gets 403 on GET `/api/me`; Alice still gets 200.
7. **Check anonymous.** Send a request without a principal; expect 401 or login redirect per entry point.
8. **Check mocked service.** Write a version using `@MockitoBean UserDetailsService`; stub in `@BeforeEach` and prove `TEST_EXECUTION` prevents premature lookup.
9. **Test missing username intentionally.** Write a unit test calling `loadUserByUsername("unknown")` and assert `UsernameNotFoundException`. Do not use `@WithUserDetails("unknown")` expecting to catch it in the test body because the listener fails beforehand.
10. **Run in parallel.** Ensure no other class resets a shared mock or deletes user records while the listener is looking up users.

### Extended Lab Exercise for Reactive

Suppose a WebFlux application has only a `ReactiveUserDetailsService` bean. Do the following:

1. Explain why `@WithUserDetails`, which depends on imperative `UserDetailsService`, is unsuitable for testing reactive user lookup.
2. Use `StepVerifier` to check `findByUsername("alice")` emits a user with `ROLE_READER`, and `findByUsername("unknown")` completes empty or per contract.
3. Use `WebTestClient.mutateWith(mockUser("alice").roles("READER"))` to test the allowed endpoint and `mockUser("bob").roles("GUEST")` for the denied endpoint.
4. If real password login is the goal, configure `SecurityWebFilterChain`/password encoder and send HTTP credentials instead of `mockUser()`; compare the two kinds of tests.
5. Create two subscriptions with different authentications via `ReactiveSecurityContextHolder.withAuthentication(...)` and prove principals do not mix.

### Self-Check Questions

**Question 1.** Why does `@WithUserDetails("alice")` still report the user does not exist even though the user is saved in `@BeforeEach`?

**Answer:** Because by default Spring Security Test processes the annotation at `beforeTestMethod`, earlier than JUnit's `@BeforeEach`. Either the user must be ready beforehand or `setupBefore=TEST_EXECUTION` must be selected.

**Question 2.** If switching to `TEST_EXECUTION` still cannot find Alice, where should you look?

**Answer:** Check the `UserDetailsService` bean, username/tenant lookup key, datasource, transaction visibility, mock stubbing, and whether another test deletes/resets the fixture.

**Question 3.** Does `@WithMockUser("alice")` passing prove that `UserDetailsService` can load Alice?

**Answer:** No. `@WithMockUser` creates a mock principal directly without necessarily invoking the user service.

**Question 4.** Does a test using `@WithUserDetails` and returning 200 prove the password is right and the account is active?

**Answer:** No. The annotation primarily constructs `SecurityContext` from the returned `UserDetails`; real authentication mechanism tests are needed to verify passwords and account-status checks.

**Question 5.** Which helper should a WebFlux test with only `ReactiveUserDetailsService` prefer for testing authorization?

**Answer:** Use `SecurityMockServerConfigurers.mockUser()` on `WebTestClient`, or attach `ReactiveSecurityContextHolder` when testing publishers directly. Test `ReactiveUserDetailsService` separately with `StepVerifier`.

**Completion criteria:** Learners can identify whether **annotation lookup occurs before or after fixture setup**, pick the right `TestExecutionEvent`, verify the `UserDetailsService` bean and username exist at the right time, distinguish setup errors from 401/403 errors, and preserve **both allowed and denied cases** without weakening security configuration. A passing mock-principal test does not replace verifying real passwords, JWT/OIDC tokens, or login flows.
