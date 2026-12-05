# `setupBefore` When User Data Is Created During Preparation

## 1. The Data-Preparation Ordering Problem

When testing Spring Security, certain annotations construct the `SecurityContext` before the `@Test` method body runs. With `@WithUserDetails`, the factory must call `UserDetailsService.loadUserByUsername(username)` to load the principal. If the account is only created inside `@BeforeEach`, the service may look up the user **before the fixture is saved** and throw `UsernameNotFoundException`.

The **`setupBefore`** attribute lets you choose when Spring Test establishes the security context. The default is `TestExecutionEvent.TEST_METHOD`, which occurs before `@BeforeEach`. When data is created inside `@BeforeEach`, you usually need `TestExecutionEvent.TEST_EXECUTION`, which occurs after `@BeforeEach` and right before the test method body.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module teaches how to verify authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications using `MockMvc`, `WebTestClient`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities.

After this lesson, you will be able to:

- Describe the exact order between Spring Test listeners, `@BeforeEach`, and the `@Test` body.
- Choose between `TEST_METHOD` and `TEST_EXECUTION` for `@WithUserDetails`, `@WithMockUser`, and custom security annotations.
- Seed accounts in `@BeforeEach`, `@BeforeAll`, or `@Sql` at the right time.
- Understand how transactions, flushing, commits, and rollbacks affect whether the service sees the fixture.
- Recognize when `@BeforeEach` itself needs authentication and why shifting timing can affect the fixture itself.
- Distinguish `SecurityContext` creation failures from HTTP `401`/`403` responses on requests.

## 2. What Is `setupBefore`?

Annotations based on `@WithSecurityContext` support the `setupBefore` attribute. With `@WithUserDetails`:

```java
@Test
@WithUserDetails(
    value = "mai",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void loadsUserAfterPreparation() {
    // SecurityContext is set up after @BeforeEach.
}
```

Imports:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;
```

Two commonly used values:

| Value | When `SecurityContext` Is Set Up | Suitable When |
| --- | --- | --- |
| `TEST_METHOD` | In the `beforeTestMethod` callback, before `@BeforeEach` | The user already exists before the test method starts |
| `TEST_EXECUTION` | In the `beforeTestExecution` callback, after `@BeforeEach`, before `@Test` body | User fixtures are created inside `@BeforeEach` |

`TEST_METHOD` is the default for `@WithUserDetails`, `@WithMockUser`, and `@WithAnonymousUser`. Specify `setupBefore` whenever you need to adjust the timing.

## 3. Lifecycle Order of Spring Test and JUnit 5

In a JUnit 5 test integrated with Spring Test, the relevant order can be visualized as follows:

```mermaid
sequenceDiagram
    participant ST as Spring Test listeners
    participant J as JUnit 5
    participant DB as Test database
    ST->>ST: beforeTestMethod
    Note over ST: TEST_METHOD sets up SecurityContext here
    ST->>J: Finish before-test-method callbacks
    J->>DB: @BeforeEach creates and saves fixture
    J->>ST: beforeTestExecution
    Note over ST: TEST_EXECUTION sets up SecurityContext here
    ST->>J: Allow @Test body to run
    J->>J: @Test method body
    J->>J: @AfterEach
    ST->>ST: afterTestMethod and clear context
```

Order to remember:

1. Spring Test invokes `beforeTestMethod`.
2. If the annotation uses `TEST_METHOD`, the factory builds the security context at this stage.
3. JUnit invokes `@BeforeEach` methods.
4. Spring Test invokes `beforeTestExecution`.
5. If the annotation uses `TEST_EXECUTION`, the factory builds the security context at this stage.
6. The `@Test` method body executes.
7. JUnit runs `@AfterEach`; Spring Test runs teardown callbacks and clears the context per the lifecycle.

The difference lies not in how the principal is built, but in **when the factory is invoked**. `setupBefore` does not seed data, does not wait for repositories on its own, and does not change how `UserDetailsService` looks up accounts.

## 4. Why Does `TEST_METHOD` Fail with Fixtures in `@BeforeEach`?

Suppose accounts are created only inside `@BeforeEach`:

```java
@SpringBootTest
@Transactional
class AccountSecurityTest {

    @Autowired
    AccountRepository accountRepository;

    @BeforeEach
    void setUp() {
        accountRepository.save(new Account(
                "mai",
                "{noop}test-password",
                true,
                Set.of("account:read")
        ));
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService"
    )
    void loadsMai() {
        // Factory may look up mai before setUp() runs.
    }
}
```

By default, `@WithUserDetails` is processed at `TEST_METHOD`. At that moment `@BeforeEach` has not run yet, so the `mai` record has not been created. `AccountDetailsService.loadUserByUsername("mai")` throws `UsernameNotFoundException`; the test body never executes.

Fix it with `TEST_EXECUTION`:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void loadsMaiAfterSetUp() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.getName()).isEqualTo("mai");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("account:read");
}
```

When the factory runs at `TEST_EXECUTION`, `@BeforeEach` has already created the account. The service can load the principal from the repository before Spring Test starts the test body.

## 5. Complete Example with `MockMvc`

The example below uses a real service to load the user from a repository, then tests an endpoint requiring the `account:read` authority.

### 5.1. `UserDetailsService`

```java
@Service("accountDetailsService")
class AccountDetailsService implements UserDetailsService {

    private final AccountRepository repository;

    AccountDetailsService(AccountRepository repository) {
        this.repository = repository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Account account = repository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Account not found"));

        return User.withUsername(account.getUsername())
                .password(account.getPasswordHash())
                .authorities(account.getAuthorities().toArray(String[]::new))
                .disabled(!account.isEnabled())
                .build();
    }
}
```

### 5.2. Controller and Policy

```java
@RestController
class AccountController {

    @GetMapping("/accounts/me")
    Map<String, String> me(
            @AuthenticationPrincipal UserDetails principal) {
        return Map.of("username", principal.getUsername());
    }
}
```

```java
@Configuration
class AccountSecurityConfig {

    @Bean
    SecurityFilterChain accountFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/accounts/me")
                    .hasAuthority("account:read")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

### 5.3. Test with Fixtures in `@BeforeEach`

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class AccountControllerSecurityTest {

    @Autowired
    AccountRepository accountRepository;

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void prepareAccount() {
        accountRepository.saveAndFlush(new Account(
                "mai",
                "{noop}test-only-password",
                true,
                Set.of("account:read")
        ));
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void preparedAccountCanReadOwnProfile() throws Exception {
        mockMvc.perform(get("/accounts/me"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("mai"));
    }
}
```

The fixture is saved before the factory loads the user. The `GET /accounts/me` request passes through the security filter chain and is permitted because the principal carries the `account:read` authority.

If the test is annotated with `@Transactional`, the fixture normally lives within the test's transaction and rolls back when finished. `saveAndFlush` pushes SQL to the database, yet does not commit the transaction. When the service reads in the same transaction, the saved data is usually visible; if the service reads through another transaction/connection, examine commit and isolation behavior.

## 6. When Should You Still Use `TEST_METHOD`?

Not all fixtures are created in `@BeforeEach`. If the user already exists before each test method runs, the default `TEST_METHOD` is usually appropriate:

- The account is seeded via migrations or test database initialization data.
- Fixtures are created during `ApplicationContext` startup.
- Data is prepared by a script in a phase prior to security context setup.
- The test needs the principal ready right inside `@BeforeEach`.

Example:

```java
@SpringBootTest
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService",
    setupBefore = TestExecutionEvent.TEST_METHOD
)
class ExistingAccountSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void beforeEachCanSeePreparedAuthentication() {
        // User mai has already been seeded beforehand.
    }
}
```

If `@BeforeEach` needs to read `SecurityContextHolder.getContext().getAuthentication()`, `TEST_METHOD` may be the right choice because the context is already populated before that callback. If switched to `TEST_EXECUTION`, the annotation-created context is not yet present during `@BeforeEach`; setup code needing authentication may see an empty context or another context created by the application.

Therefore, decide based on **what the preparation step depends on**:

| Need of `@BeforeEach` | Appropriate Choice |
| --- | --- |
| Creates the user without needing authentication; annotation must load that user afterward | `TEST_EXECUTION` |
| Needs to use the authentication created by the annotation inside `@BeforeEach` | `TEST_METHOD` |
| User already exists beforehand; no per-test seeding needed | Typically `TEST_METHOD` |
| Fixture is created at a stage earlier than `beforeTestMethod` | `TEST_METHOD` works |

## 7. Preparing Data with `@BeforeAll` or `@Sql`

### 7.1. `@BeforeAll`

If data is shared across multiple tests and can be created before any test method runs, `@BeforeAll` is an option. In JUnit 5, `@BeforeAll` methods must be static by default; you can use `PER_CLASS` lifecycle to write an instance method:

```java
@SpringBootTest
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedAccountTest {

    @Autowired
    AccountRepository repository;

    @BeforeAll
    void seedAccount() {
        if (!repository.existsByUsername("mai")) {
            repository.save(new Account(
                    "mai",
                    "{noop}test-password",
                    true,
                    Set.of("account:read")
            ));
        }
    }

    @Test
    @WithUserDetails("mai")
    void loadsSeededUser() {
        // mai already exists before TEST_METHOD.
    }
}
```

Shared fixtures require cleanup and care when running in parallel. If multiple test classes share a database, avoid relying on execution order or assuming data from another test still exists.

### 7.2. `@Sql`

For fixed fixtures, you can seed using a script:

```java
@SpringBootTest
@Sql(
    scripts = "/sql/insert-account-mai.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class SqlSeededAccountTest {

    @Test
    @WithUserDetails("mai")
    void loadsSqlSeededUser() {
        // Data has been prepared by the script before the test method.
    }
}
```

`@Sql` lets you specify the execution phase. In standard Spring Test setups, a `BEFORE_TEST_METHOD` script is a common way to prepare data before a test; if the project customizes `TestExecutionListener`, verify the actual listener order relative to the listener creating the `SecurityContext`.

You can clean up the fixture after the test:

```java
@Sql(
    scripts = "/sql/delete-account-mai.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
```

Do not reuse the same fixed username if tests may run concurrently against the same database without cleanup or data isolation.

## 8. When `@BeforeEach` Needs Authentication

A special case: `@BeforeEach` does not just seed the database, but calls a protected service or reads the principal to create fixtures tailored to the current user.

Example:

```java
@BeforeEach
void prepareUserSpecificFixture() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    String username = authentication.getName();
    fixtureService.createFor(username);
}
```

If the annotation uses `TEST_METHOD`, the context is set up before `@BeforeEach`, so the preparation method can read the authentication from the annotation. If switched to `TEST_EXECUTION`, the annotation's context is not set up when `@BeforeEach` runs; the snippet above is no longer guaranteed to read the intended user.

There are three ways to solve this:

1. Keep `TEST_METHOD` and prepare the data needed by the user-loading service at an earlier stage.
2. Keep authentication-free seeding in `@BeforeEach`, and move operations needing the user into the test body after the context is established.
3. Use a fixture builder that does not depend on the security context to create data, then let the protected request enforce permissions afterward.

Do not switch to `TEST_EXECUTION` mechanically. Check whether the preparation step itself depends on the authentication provided by the annotation.

## 9. Transactions, Flushing, Commit, and Rollback

Listener timing is only part of the puzzle. A service can be invoked after `@BeforeEach` and still fail to see data if the fixture and query do not share a transaction or data source.

| Scenario | What to Understand |
| --- | --- |
| `save` in the same test transaction | Entity is managed; queries in the transaction usually see the data |
| `saveAndFlush` | Pushes SQL to the database without committing |
| Service queries in a different transaction | May not see uncommitted data depending on isolation and connection |
| Test transaction rolls back | Fixture is undone when the test completes |
| Seeded by a script outside the test transaction | Requires cleanup or database reset |

`flush()` is not `commit()`. With JPA, `saveAndFlush` ensures SQL has been sent before the service queries, yet does not make records visible to another transaction if the enclosing transaction has not committed.

When a username is still not found, check:

- Does the service use the right datasource and schema?
- Is the username normalized the same way when saving and querying?
- Is a tenant filter or soft-delete condition hiding the record?
- Do the repository and service participate in the same transaction?
- Was the fixture rolled back or cleaned up before the service queried?

## 10. `setupBefore` with `@WithMockUser` and Custom Annotations

`setupBefore` is not exclusive to `@WithUserDetails`. `@WithMockUser`, `@WithAnonymousUser`, and custom annotations using `@WithSecurityContext` can also choose when the context is established.

`@WithMockUser` example:

```java
@Test
@WithMockUser(
    username = "mai",
    roles = "ADMIN",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void mockUserIsInstalledAfterBeforeEach() {
    // @BeforeEach runs before this context is set up.
}
```

With a custom annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(
    factory = WithAppUserSecurityContextFactory.class,
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
public @interface WithAppUser {
    long accountId();
    String username();
}
```

The factory still builds the principal and authentication according to its logic; `setupBefore` only controls when Spring Test invokes the factory.

## 11. Overriding Class-Level Annotations

If a class has a default annotation, a method-level annotation can replace the identity for that specific test:

```java
@SpringBootTest
@WithMockUser(username = "default-user", roles = "USER")
class AccountSecurityTest {

    @Test
    void usesClassDefault() {
        // default-user / ROLE_USER
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void loadsPreparedAccount() {
        // Uses the mai principal loaded by the service.
    }

    @Test
    @WithAnonymousUser
    void usesAnonymousContext() {
        // AnonymousAuthenticationToken replaces the default user.
    }
}
```

Method-level annotations replace class-level annotations rather than accumulating authorities or principals. If a method uses `@WithUserDetails`, the account must still exist at the exact time the factory runs.

## 12. Distinguishing Setup Errors from HTTP `401` and `403`

If `@WithUserDetails` cannot find the username, the failure occurs while Spring Test creates the context, before the test body and HTTP request execute:

```java
@Test
@WithUserDetails("missing-user")
void userDoesNotExist() {
    // Test body does not run if the factory throws UsernameNotFoundException.
}
```

Do not interpret this failure as HTTP `401`. These are two distinct groups of outcomes:

| Outcome | Stage | Meaning |
| --- | --- | --- |
| `UsernameNotFoundException` | `SecurityContext` preparation | Service could not load the username |
| `NoSuchBeanDefinitionException` | Bean resolution | Test context lacks the requested service |
| `401 Unauthorized` | Request hits authentication entry point | Request is unauthenticated per application config |
| `403 Forbidden` | Authorization or filter rejection | Identity exists yet lacks permission, or request blocked e.g. by CSRF |
| `200 OK` | Request processed successfully | Security chain permits and controller succeeds |

To test an unauthenticated guest, use `@WithAnonymousUser` or send a request without credentials through the filter chain. To test logging in with a wrong password, submit credentials to the endpoint or invoke the real `AuthenticationManager`.

## 13. Common Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `UsernameNotFoundException` before `@BeforeEach` | Factory runs at `TEST_METHOD`, fixture not yet created | Use `TEST_EXECUTION` or seed earlier |
| Switching to `TEST_EXECUTION` breaks `@BeforeEach` | Setup method needs authentication provided by the annotation | Keep `TEST_METHOD` or split fixture preparation |
| Service still cannot find user after `@BeforeEach` | Wrong datasource, tenant, username, or transaction | Check data source and fixture visibility |
| `saveAndFlush` used yet another transaction cannot see data | Flush is not commit | Check transaction boundaries/isolation |
| `@Sql` seeds data yet annotation still fails | Script did not run before context setup listener or schema mismatch | Verify listener order, SQL phase, and data |
| `@WebMvcTest` cannot find `UserDetailsService` | Slice does not load the bean | Import the service and dependencies or use `@SpringBootTest` |
| Test passes in isolation yet fails in suite | Shared data, duplicate usernames, or parallel tests | Isolate fixtures and cleanup |
| Test expects HTTP 401 yet gets setup exception | `SecurityContext` creation failure confused with request | Use anonymous identity or send credentials over HTTP |
| WebFlux does not see context | Missing reactive test integration or wrong context mechanism | Configure `WebTestClient` and Reactor Context |

## 14. Practice Exercise

An account management application has:

- `AccountDetailsService` loading `UserDetails` from `AccountRepository`.
- `GET /accounts/me` requiring `account:read`.
- A test creating account `mai` in `@BeforeEach`.
- Another `@BeforeEach` method reading the current username from `SecurityContextHolder` to build user-specific data.

Complete the following:

1. Use `@WithUserDetails("mai")` with defaults and explain why the service may run before the fixture exists.
2. Switch to `setupBefore = TestExecutionEvent.TEST_EXECUTION`; verify the service loads the user after the seeding step.
3. Examine the second `@BeforeEach` method: why can it no longer rely on the authentication established by the annotation at `TEST_EXECUTION`?
4. Propose how to separate authentication-free seeding from user-dependent preparation.
5. Move the fixture to `@Sql(BEFORE_TEST_METHOD)` or pre-initialized data and compare with `@BeforeEach`.
6. Try `save` vs. `saveAndFlush` inside a test transaction; explain why flushing is not equivalent to committing.
7. Use a nonexistent username; confirm the error occurs during setup rather than as HTTP 401.
8. Add HTTP tests with `@WithAnonymousUser` to verify the protected endpoint.

**Self-check question:** If `@BeforeEach` both creates the user and needs to read the `Authentication` supplied by the annotation, should you switch the entire test to `TEST_EXECUTION`? **No.** In that case, the annotation's context is not set up yet during `@BeforeEach`. Keep the early timing for tests needing authentication during setup, or separate fixtures into appropriate stages.

## 15. Takeaway

`setupBefore` controls when Spring Test creates the `SecurityContext`. The default `TEST_METHOD` runs before `@BeforeEach`; `TEST_EXECUTION` runs after `@BeforeEach` and before the `@Test` body. When `@WithUserDetails` must load an account created inside `@BeforeEach`, `TEST_EXECUTION` is usually the right choice. However, if `@BeforeEach` itself requires authentication from the annotation, keep `TEST_METHOD` or split the preparation steps. Always consider transactions, SQL fixtures, and test contexts; a user-loading error during setup is not HTTP `401` or `403`.
