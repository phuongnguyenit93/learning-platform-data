# Seeding Data Before `@WithUserDetails` Is Processed

## 1. Scenario: Creating the User in `@BeforeEach`, Yet the Test Still Reports Not Found

In Spring Security Test, `@WithUserDetails` lets you run a test with a **user loaded from `UserDetailsService`**, instead of fabricating a principal with a username and permissions via `@WithMockUser`.

A common case looks like this:

~~~java
@BeforeEach
void setUp() {
    users.createUser(
        User.withUsername("alice")
            .password("{noop}test-password")
            .roles("AUDITOR")
            .build());
}

@Test
@WithUserDetails("alice")
void canReadAuditLog() {
    // ...
}
~~~

Even though `@BeforeEach` contains the logic to create `alice`, the test can fail **before `setUp()` even runs**. The reason: the default timing for `@WithUserDetails` is `TestExecutionEvent.TEST_METHOD`, meaning `WithSecurityContextTestExecutionListener` builds the `SecurityContext` **before JUnit Jupiter's `@BeforeEach` callback**.

This is a core topic of the **Data and Isolation** chapter in the `SPRING_SECURITY_TESTING` module: testing real authentication, authorization, and HTTP protection with Spring Security Test on Servlet and Reactive applications. For reliable tests, you need to know **who creates the data, when it is created, who reads it, and when it is cleaned up**.

After this lesson, you will be able to:

1. Describe the exact lifecycle of `@WithUserDetails`, `@BeforeEach`, and Spring Test callbacks.
2. Use `setupBefore = TestExecutionEvent.TEST_EXECUTION` to allow fixtures to be created in `@BeforeEach` before Spring Security loads the user.
3. Write tests with `InMemoryUserDetailsManager` and `StepVerifier`/`MockMvc` tailored to the test objective.
4. Choose between creating data in `@BeforeEach`, `@BeforeAll`, `@Sql`, or pre-existing fixtures.
5. Prevent data leakage across tests, transaction side effects, and parallel execution failures.
6. Distinguish **loading `UserDetails`** from **verifying passwords, JWT/OAuth2/OIDC, or a real HTTP request**.

## 2. How Does `@WithMockUser` Differ from `@WithUserDetails`?

| Mechanism | Where Is the Principal Created From? | Calls `UserDetailsService`? | Checks Real Password? |
| --- | --- | --- | --- |
| `@WithMockUser(username = "alice", roles = "AUDITOR")` | Spring Security Test builds a mock authentication from the annotation | No | No |
| `@WithUserDetails("alice")` | Spring Security Test calls `UserDetailsService.loadUserByUsername("alice")` then builds authentication | **Yes** | No |
| `MockMvc` submitting a real form login | Configured authentication filters, manager, and provider | Possibly, depending on mechanism | Yes, if actually using password authentication |
| `WebTestClient` sending real HTTP Basic/Bearer | Security filter chain and authentication manager/decoder | Depends on mechanism; may use reactive service | Yes for Basic; JWT verifies via decoder/validator |

`@WithUserDetails` is useful when you need to:

- Verify the authorities the application **actually grants from `UserDetailsService`**.
- Use a custom `UserDetails` containing an ID, tenant, account status, or internal attributes.
- Avoid manually repeating `roles`/`authorities` in every test.

However, `@WithUserDetails` **does not submit a password through the authentication mechanism**. It calls `loadUserByUsername` to fetch the user and sets the authentication for the test. Therefore, do not use a passing `@WithUserDetails` test to conclude that passwords are hashed properly, locked accounts are rejected at login, JWTs are unexpired, or OAuth2/OIDC verified the IdP.

## 3. Actual Lifecycle: The Difference Between `TEST_METHOD` and `TEST_EXECUTION`

Spring TestContext has its own callbacks. With JUnit Jupiter and the default Spring Security Test listener, the key sequence is:

~~~mermaid
flowchart TD
    A["Spring TestContext prepares test instance"] --> B["TestExecutionListener beforeTestMethod"]
    B --> C["JUnit @BeforeEach"]
    C --> D["TestExecutionListener beforeTestExecution"]
    D --> E["JUnit @Test: invoke method / HTTP assertions"]
    E --> F["afterTestExecution"]
    F --> G["JUnit @AfterEach"]
    G --> H["afterTestMethod; Spring Security clears context"]
~~~

`WithSecurityContextTestExecutionListener` can create the `SecurityContext` at two points:

| `@WithUserDetails.setupBefore` | When Spring Security Loads the User | Which Fixtures Can Already Exist? |
| --- | --- | --- |
| **`TestExecutionEvent.TEST_METHOD`** (default) | During `beforeTestMethod` | Data initialized before the test, `@BeforeAll`, or a fixture prepared earlier than the listener |
| **`TestExecutionEvent.TEST_EXECUTION`** | During `beforeTestExecution`, after `@BeforeEach` | Includes data just created by the current test's `@BeforeEach` |

For fixtures created in `@BeforeEach`, the clear solution is:

~~~java
import org.springframework.security.test.context.support.WithUserDetails;
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void canReadAuditLog() {
    // @BeforeEach already created alice before the listener loads UserDetails.
}
~~~

**Why not just move `@BeforeEach` above the annotation in the file?** The order of **lines in source code** does not determine callback order. Spring Test and JUnit trigger callbacks based on lifecycle, not method declaration position.

### 3.1. What Happens When the Test Runs?

Suppose `UserDetailsService.loadUserByUsername("alice")` only returns a user if the data has been created. With the default configuration:

1. Spring Security Test listener attempts to load `alice` at `beforeTestMethod`.
2. Because `@BeforeEach` has not run yet, the repository does not contain `alice`.
3. `loadUserByUsername` throws `UsernameNotFoundException` or the service returns the corresponding error.
4. The test fails before executing business assertions.

When switched to `TEST_EXECUTION`:

1. Spring invokes `beforeTestMethod`, but the listener does not load the user yet.
2. JUnit runs `@BeforeEach`: creates `alice` in the store.
3. Spring invokes `beforeTestExecution`: the listener reads `alice` from `UserDetailsService`.
4. The test executes with a `SecurityContext` holding `alice`'s authentication.
5. At the end of the test, Spring Security Test clears the context; removing **fixture data** remains the test's own responsibility.

**Subtle point:** `@WithUserDetails` loads a `UserDetails` snapshot at setup time. If you modify authorities or delete the user **after** the authentication is built, the `SecurityContext` in the test is not automatically reloaded from the repository.

## 4. Self-Contained Example: `InMemoryUserDetailsManager` and Method Security

This is an ideal example to understand setup timing without needing a database or HTTP server.

### 4.1. Configuring `UserDetailsService` and the Secured Service

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class FixtureSecurityConfig {

    @Bean("userDetailsService")
    InMemoryUserDetailsManager userDetailsService() {
        // Intentionally empty: tests will create users in @BeforeEach.
        return new InMemoryUserDetailsManager();
    }

    @Bean
    AuditService auditService() {
        return new AuditService();
    }
}
~~~

The service requires the `AUDIT_READ` authority and reads the current principal:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context.SecurityContextHolder;

class AuditService {

    @PreAuthorize("hasAuthority('AUDIT_READ')")
    public String readAuditLog() {
        String username = SecurityContextHolder.getContext()
                .getAuthentication()
                .getName();
        return "audit-for-" + username;
    }
}
~~~

`@EnableMethodSecurity` instructs Spring to register the advisors/proxies that enforce `@PreAuthorize`. Tests must **inject the `AuditService` bean from Spring**, rather than calling `new AuditService()` and expecting method security to run.

### 4.2. Test with Fixtures Created at the Right Time

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.*;

@SpringJUnitConfig(classes = FixtureSecurityConfig.class)
class WithUserDetailsTimingTests {

    @Autowired
    InMemoryUserDetailsManager users;

    @Autowired
    AuditService audits;

    @BeforeEach
    void createFixtureUsers() {
        // Proactively clean up in case the test context reuses the store.
        deleteIfPresent("alice");
        deleteIfPresent("bob");

        users.createUser(User.withUsername("alice")
                .password("{noop}unused-test-password")
                .authorities("AUDIT_READ")
                .build());
        users.createUser(User.withUsername("bob")
                .password("{noop}unused-test-password")
                .authorities("PROFILE_READ")
                .build());
    }

    @AfterEach
    void removeFixtureUsers() {
        deleteIfPresent("alice");
        deleteIfPresent("bob");
    }

    private void deleteIfPresent(String username) {
        if (users.userExists(username)) {
            users.deleteUser(username);
        }
    }

    @Test
    @WithUserDetails(
        value = "alice",
        userDetailsServiceBeanName = "userDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
    void userLoadedAfterBeforeEachCanReadAudit() {
        assertEquals("audit-for-alice", audits.readAuditLog());
    }

    @Test
    @WithUserDetails(
        value = "bob",
        userDetailsServiceBeanName = "userDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
    void userLoadedAfterBeforeEachStillNeedsAuthority() {
        assertThrows(AccessDeniedException.class, audits::readAuditLog);
    }
}
~~~

The two tests verify distinct behaviors:

- `alice` exists when the listener loads the user and has `AUDIT_READ`, so she is allowed to call the service.
- `bob` also exists and is loaded successfully, but only holds `PROFILE_READ`, so he is **denied by method security**, not because of missing data.

Having a **case where loading succeeds but permission is lacking** helps separate fixture setup bugs from authorization bugs. If you only test a non-existent user, you cannot tell whether the policy actually ran.

### 4.3. Why Specify `userDetailsServiceBeanName`?

`@WithUserDetails` can look up `UserDetailsService` by default configuration. When an application defines multiple `UserDetailsService` beans, specifying the bean name removes ambiguity:

~~~java
@WithUserDetails(
    value = "alice",
    userDetailsServiceBeanName = "userDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
~~~

If tests involve multiple data sources, tenants, or user-detail services, do not let a test accidentally read from the wrong store. Make sure it queries the exact bean used by the relevant authorization flow.

## 5. Failing Example to Recognize Timing Bugs

In the same test class with fixtures created in `@BeforeEach`, the following snippet is an **anti-pattern**:

~~~java
@Test
@WithUserDetails(
    value = "alice",
    userDetailsServiceBeanName = "userDetailsService")
void flakyOrFailingSetup() {
    assertEquals("audit-for-alice", audits.readAuditLog());
}
~~~

Because `setupBefore` is omitted, Spring Security Test defaults to `TEST_METHOD`. If the store is empty when `beforeTestMethod` runs, the user does not exist yet and the test fails; if an earlier test happened to leave `alice` behind, the test might pass, creating an **order-dependent failure**.

Do not work around this by catching `UsernameNotFoundException` and skipping the assertion. That is not an error to ignore; the test must ensure the data exists **before the listener loads it**.

### 5.1. Not All Data Should Be Created in `@BeforeEach`

Keeping `setupBefore = TEST_METHOD` is still right if the user already exists before `beforeTestMethod`, such as:

- Fixtures populated when creating the Spring test context, prior to each test.
- Users already present from an independent, stable test dataset.
- Data created by a callback earlier than `beforeTestMethod` with no dependency on other tests.

You do not have to switch every test to `TEST_EXECUTION`. The choice depends on the fixture lifecycle and the kind of data under test.

## 6. When Using a Database Instead of an In-Memory Store

In real applications, `UserDetailsService` typically queries a database, LDAP, or a dedicated identity store. With the standard Spring Security JDBC user store, you might have `users` and `authorities` tables; a `JdbcUserDetailsManager` or `JdbcDaoImpl` reads those rows.

In a test environment with the standard schema and a configured `JdbcUserDetailsManager`, fixtures can be created via `JdbcTemplate` in `@BeforeEach`:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

class JdbcUserFixture {

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void seedUser() {
        clearUser();
        jdbc.update(
            "INSERT INTO users(username, password, enabled) "
                + "VALUES (?, ?, ?)",
            "case-alice", "{noop}not-used", true);
        jdbc.update(
            "INSERT INTO authorities(username, authority) VALUES (?, ?)",
            "case-alice", "AUDIT_READ");
    }

    @AfterEach
    void cleanupUser() {
        clearUser();
    }

    private void clearUser() {
        jdbc.update("DELETE FROM authorities WHERE username = ?",
                "case-alice");
        jdbc.update("DELETE FROM users WHERE username = ?",
                "case-alice");
    }
}
~~~

This snippet **assumes the corresponding Spring Security JDBC schema already exists** and the application registered a `UserDetailsService` reading from those tables. It is a fixture option, not a requirement to create additional schemas/files for this lesson.

Tests using the same database should explicitly reference the service:

~~~java
@Test
@WithUserDetails(
    value = "case-alice",
    userDetailsServiceBeanName = "databaseUserDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void loadsDatabaseUserCreatedInBeforeEach() {
    // Call a bean or HTTP endpoint protected by AUDIT_READ.
}
~~~

The name `databaseUserDetailsService` must match a **real bean** in the project; do not copy the illustrative name assuming Spring Boot creates that bean automatically.

If the repository uses JPA, MongoDB, or a custom user-details adapter, the idea is identical: create and flush the data at the right time, confirm the service sees it, and only then let the listener load `UserDetails`.

### 6.1. Creating Data but Forgetting to Flush

With ORM/JPA, calling `repository.save(...)` does not always guarantee that queries in another transaction/connection will see the change. In tests sharing the same transaction, the ORM may flush before querying; in cross-transaction tests or over a real HTTP server, you must consider both flush **and commit**.

Do not try to fix every bug with `flush()`: **flush is not the same as commit**. If the request runs in a different transaction, uncommitted data remains invisible regardless of flushing in the test.

## 7. `@Sql` and Spring Test Listener Ordering

Spring Test provides `@Sql` to prepare/clean up SQL data by phase. Example when a project **already has** a fixture script:

~~~java
@Sql(
    scripts = "/sql/seed-security-users.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@Test
@WithUserDetails(
    value = "seeded-alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void usesSqlSeededUser() {
    // ...
}
~~~

This snippet is illustrative: it requires a real script on the classpath, the matching schema, and a `UserDetailsService` pointing to that database. This lesson **does not create or read an extra SQL fixture**.

`SqlScriptsTestExecutionListener` normally processes `@Sql` in the `BEFORE_TEST_METHOD` phase. With `@WithUserDetails(setupBefore = TEST_EXECUTION)`, the user-loading time clearly falls **after `@BeforeEach`** and after `BEFORE_TEST_METHOD` operations have completed.

In several common configurations, `@Sql(BEFORE_TEST_METHOD)` also runs before the default `@WithUserDetails` thanks to listener ordering. However, do not rely unconditionally on that outcome if tests use:

- Custom `@TestExecutionListeners` or replacing the default listeners.
- A dedicated `@SqlConfig` with a different transaction manager.
- SQL scripts tied to the application or context lifecycle.
- Multiple data sources with different transactions and schemas.

**Clear and reliable rule:** if data must be created in `@BeforeEach`, choose `TEST_EXECUTION`. If you want to use `@Sql`, verify the exact script execution phase, schema, transaction, and active listeners in the project.

### 7.1. Do Not Accidentally Disable Spring Security's Listener

When declaring `@TestExecutionListeners` yourself, the mode that replaces the default list can drop `WithSecurityContextTestExecutionListener`. Then `@WithUserDetails` will not be processed as expected, or the context will not be set up/cleared properly.

If you need to add a custom listener, prefer merging with defaults:

~~~java
@TestExecutionListeners(
    listeners = CustomFixtureListener.class,
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
~~~

In the example above, `CustomFixtureListener` is a **project-defined** listener; only use this annotation when genuinely needed. Do not add a listener merely to work around an issue solvable with `setupBefore = TEST_EXECUTION`.

## 8. Test Transactions, Rollback, and Data Visibility Limits

`@Transactional` in Spring Test normally opens a **test-managed transaction** for each test method. Operations in `@BeforeEach` can join that transaction, and after the test the data can be rolled back.

However, distinguish the following:

| Context | Is Data Newly Created in `@BeforeEach` Visible? | Isolation Approach |
| --- | --- | --- |
| `@WithUserDetails(TEST_EXECUTION)` loading user on the same test thread/transaction | Usually yes, if using the same datasource and matching transaction | Rollback or cleanup |
| Calling a Spring bean directly in the test | Usually yes, with matching transaction | Rollback, dedicated fixtures |
| `MockMvc` via mock Servlet request on the same test execution thread | Can share the test's transaction in standard setups | Verify transaction boundaries |
| `@SpringBootTest(RANDOM_PORT)` sending real HTTP | Server runs on a different thread/transaction; **cannot see uncommitted data** under standard isolation | Commit fixture before request; independent cleanup |
| Reactive WebFlux asynchronous processing | Transaction context and threads depend on Reactive transaction manager/pipeline | Control transactions, committed fixtures |
| User store in an external service | Depends on service connection and state | Namespaced fixtures and reliable cleanup |

A common pitfall:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class RealHttpUserTests {
    @BeforeEach
    void createUser() {
        // Writes user in test thread's transaction, not yet committed.
    }

    @Test
    void loginOverHttp() {
        // HTTP server has a different transaction and may not see the user.
    }
}
~~~

**Principle:** test rollback does not automatically apply to transactions executed by a real HTTP server on another thread. When a test crosses a network boundary, prepare **committed** fixtures (using a separate setup transaction as appropriate), then clean up using the corresponding command/fixture account. Do not sprinkle `@Commit` everywhere to patch flaky tests without a cleanup plan.

### 8.1. Watch Out for Data Outside Transactions

Creating users in `InMemoryUserDetailsManager`, Redis, caches, a mock identity service, or a test LDAP server **is not rolled back by JDBC/JPA transactions**. You must clean up data manually, replace the instance, or use fixtures with an explicitly managed lifecycle.

Conversely, deleting a user from the database after a test does not mean the principal has been removed from active sessions; session/authentication tests must be handled separately.

## 9. Isolating Data So Tests Have No Order Dependencies

Spring TestContext normally **caches the application context** to cut startup time. In-memory beans, caches, and datasources loaded in that context may be reused across multiple test methods or test classes.

If test A creates `alice` without cleaning up, test B using default `@WithUserDetails("alice")` might pass despite never creating its own fixture. When test B runs in isolation, it fails. This is a classic test-data **order-dependence** bug.

Applicable principles:

1. Each test prepares its own required data, or explicitly declares shared immutable fixtures.
2. Use dedicated fixture usernames/IDs (`alice-security-case-01`) to avoid collisions with other data.
3. Clean up data in a safe order (authorities/dependent relations before users if the schema requires it).
4. Never rely on a prior test to create users or authorities.
5. Separate data tests from authorization tests: include a case where the user exists but lacks the authority.
6. Grant least privilege in fixtures; do not assign `ROLE_ADMIN` to every test just to "make it pass easily".
7. Control test sessions, caches, and authentication; cleaning the database does not automatically clear an already-populated `SecurityContext`.

### 9.1. Parallel Tests Need an Explicit Strategy

`@BeforeEach`/`@AfterEach` is not a synchronization mechanism if two tests run concurrently and both modify `users["alice"]`:

~~~text
Test A: creates alice with AUDIT_READ
Test B: deletes alice, creates alice with PROFILE_READ
Test A: listener loads alice → gets B's authorities or user is gone
~~~

Because `@WithUserDetails` takes a static username in the annotation, generating a completely random dynamic username **per run** is inconvenient. Practical options include:

- Use a known **unique username per test method**.
- Use a dedicated test database/schema or in-memory service instance for test classes needing strict isolation.
- Disable parallel execution **for the test group sharing mutable fixtures**, or lock shared test resources using JUnit's resource locks.
- Use `@DirtiesContext` when rebuilding the context is genuinely required, accepting the heavy startup cost; this should not be the first resort for uncleaned data.

Merely deleting and recreating the same user in `@BeforeEach` does not guarantee safety under **parallel execution**. Tests that are stable sequentially can still race when run in parallel.

## 10. What Does `@WithUserDetails` Mean with `MockMvc`?

For Servlet applications, `MockMvc` can verify HTTP security alongside `@WithUserDetails`. Suppose we have a controller:

~~~java
@RestController
class AuditController {

    private final AuditService auditService;

    AuditController(AuditService auditService) {
        this.auditService = auditService;
    }

    @GetMapping("/api/audit")
    String audit() {
        return auditService.readAuditLog();
    }
}
~~~

A Spring Boot test with MockMvc loading the controller, security filters, and `UserDetailsService`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class AuditHttpSecurityTests {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    InMemoryUserDetailsManager users;

    @BeforeEach
    void seedUser() {
        if (users.userExists("alice")) {
            users.deleteUser("alice");
        }
        users.createUser(User.withUsername("alice")
            .password("{noop}unused-test-password")
            .authorities("AUDIT_READ")
            .build());
    }

    @AfterEach
    void cleanup() {
        if (users.userExists("alice")) {
            users.deleteUser("alice");
        }
    }

    @Test
    @WithUserDetails(
        value = "alice",
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
    void auditEndpointAllowsLoadedUser() throws Exception {
        mockMvc.perform(get("/api/audit"))
                .andExpect(status().isOk())
                .andExpect(content().string("audit-for-alice"));
    }
}
~~~

This example uses `@AutoConfigureMockMvc` to integrate the application's filter chain. With manual `MockMvcBuilders.webAppContextSetup(...)`, you must apply `springSecurity()` and enable the appropriate test security context support. Add the corresponding imports for JUnit, Spring Boot Test, `MockMvcRequestBuilders.get`, and `MockMvcResultMatchers`.

In this case, authentication is **pre-populated by the listener** for the MockMvc request; the test does not prove that form login or HTTP Basic checked the password. It proves that Spring MVC/security filters and application permissions accept a principal loaded from `UserDetailsService`.

If the application uses form login and you want to test **real passwords or session login**, write a separate test submitting form credentials and a CSRF token via `MockMvc`, rather than treating `@WithUserDetails` as a real login.

## 11. What Changes with WebFlux and `WebTestClient`?

In Reactive applications, Spring Security propagates authentication through the **Reactor Context**. Spring Security Test supports `@WithMockUser` and test mutators like `mockUser()`, `mockJwt()`, and `mockOidcLogin()` for `WebTestClient` to attach a mock WebFlux context.

`@WithUserDetails` is designed to call a **synchronous `UserDetailsService`**. Do not assume it automatically calls a WebFlux application's `ReactiveUserDetailsService.findByUsername(...)`: that is a different interface. If the application only provides a `ReactiveUserDetailsService`, pick a testing strategy suited to the Reactive mechanism in use.

Example verifying a Reactive **policy** with a mock identity:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("AUDIT_READ")))
    .get()
    .uri("/api/audit")
    .exchange()
    .expectStatus().isOk();
~~~

This example only holds when the test has the matching WebFlux route and `SecurityWebFilterChain`, and `WebTestClient` is integrated with Spring Security Test (for example via `bindToApplicationContext(...).apply(springSecurity())`). It does **not** prove the user was found in `ReactiveUserDetailsService`.

To test real Reactive authentication, configure a real `ReactiveUserDetailsService`/`ReactiveAuthenticationManager` and send HTTP Basic credentials to the endpoint:

~~~java
webTestClient.get()
    .uri("/api/audit")
    .headers(headers -> headers.setBasicAuth(
        "alice", "correct-test-password"))
    .exchange()
    .expectStatus().isOk();
~~~

Add a wrong-password case expecting `401` per the HTTP Basic entry point. Only that test exercises the Reactive authentication flow using `ReactiveUserDetailsService`, rather than using an annotation to pre-build authentication.

When testing `WebTestClient.bindToServer()` over `RANDOM_PORT`, `@WithUserDetails` on the JUnit thread also cannot **transmit authentication across the network**. You must send real headers, cookies, or bearer tokens matching the server's mechanism.

## 12. Failure Scenarios and Triage

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `UsernameNotFoundException` even though `@BeforeEach` has `createUser` | `@WithUserDetails` runs at `TEST_METHOD`, before `@BeforeEach` | Set `setupBefore = TEST_EXECUTION` |
| Test passes only when running the full class, fails alone | Relies on a user created by a previous test | Independent fixtures and cleanup |
| Parallel tests flake between pass and fail | Two tests share a mutable username/store | Unique usernames, isolated context/database, or manage parallelism |
| `@WithUserDetails` picks the wrong `UserDetailsService` | Multiple beans exist or bean name is inaccurate | Set `userDetailsServiceBeanName` explicitly |
| User loads yet still receives `403` | Insufficient authorities, denied by `@PreAuthorize` | Inspect actual authorities returned by the service |
| Test loads user fine, yet real login fails | Annotation skips password authentication | Add real login tests with valid/invalid passwords |
| `@Transactional` saved user, real HTTP still cannot see it | Test transaction uncommitted, server uses another transaction | Seed and commit fixture before HTTP request |
| JPA `save()` does not make user visible to other tests | Improper flush/commit | Verify transaction boundaries; do not confuse flush with commit |
| `@Sql` ran yet listener still does not see data | Wrong data source, phase, listener order, or transaction | Check `@Sql` setup and set explicit setup timing |
| Test context ignores `@WithUserDetails` | Spring Security listener dropped when customizing `@TestExecutionListeners` | Merge with default listeners |
| User deleted in `@AfterEach` yet still visible in another test | Remaining cache, session, or other fixture | Clean the right store/cache and isolate tests |
| `@WithUserDetails` in Reactive fails to load user | App only provides `ReactiveUserDetailsService` | Use `mockUser()` for policy or real HTTP Basic for reactive lookup |
| `MockMvc` controller does not see test principal | Spring Security test context not properly integrated | Use `@AutoConfigureMockMvc` or `springSecurity()` properly |
| Missing-authority test returns `200` | Method security not enabled, service bypasses proxy | Enable `@EnableMethodSecurity` and write negative tests |

## 13. Minimum Test Matrix

| Case | Data Before Listener Runs | Setup Event | Expected |
| --- | --- | --- | --- |
| A | `alice` created only in `@BeforeEach` | `TEST_METHOD` | Likely fails because user does not exist yet |
| B | `alice` created in `@BeforeEach` | `TEST_EXECUTION` | Loads right user with sufficient authorities |
| C | `bob` created in `@BeforeEach`, missing `AUDIT_READ` | `TEST_EXECUTION` | Loads user successfully, denies permission |
| D | User already exists from early fixture | `TEST_METHOD` | Loads successfully |
| E | Uncommitted JPA data, real HTTP server on another thread | Any | May not see the user |
| F | Committed fixture, server handles real HTTP credentials | Do not use `@WithUserDetails` | Tests real authentication |
| G | `@WithMockUser` with authority | Does not load user from store | Tests policy, not lookup |
| H | Parallel tests both mutating `alice` | Any | Race hazard, requires isolation |

This matrix highlights two distinct axes: **when data exists** and **which authentication component is actually executed**. A test that fixes `@WithUserDetails` timing is still not an end-to-end login test.

## 14. Practice Exercises

### Exercise 1: Fix the "User Not Found" Error

Given a test class using `InMemoryUserDetailsManager` that creates `alice` in `@BeforeEach`, while the test uses `@WithUserDetails("alice")`. Analyze the callback order, then fix the test with `setupBefore = TestExecutionEvent.TEST_EXECUTION`. Write an assertion confirming `alice` is loaded properly.

### Exercise 2: Distinguish Missing Data from Missing Authority

Create `alice` with `AUDIT_READ` and `bob` with only `PROFILE_READ`. Use `@WithUserDetails` to load each user in turn, verifying `alice` reads the audit log successfully while `bob` hits `AccessDeniedException`. Explain why `bob`'s error is **not** `UsernameNotFoundException`.

### Exercise 3: Spot Order-Dependent Bugs

Write two tests using the same username and the same `InMemoryUserDetailsManager` without cleanup. Run each test individually and the whole class together, observing the risk of differing outcomes. Add cleanup and distinct usernames to eliminate order dependency; do not leave dirty fixtures in the final code.

### Exercise 4: Transactions and Real HTTP

Using `@SpringBootTest(RANDOM_PORT)`, seed a user inside a test-managed transaction, then send Basic credentials via `WebTestClient`. Identify why the server may not see uncommitted data. Propose how to seed in a committed transaction and clean up after the test according to the environment.

### Exercise 5: Servlet and Reactive Use Different Strategies

For Servlet, write a `MockMvc` case using `@WithUserDetails` to verify authorities are loaded from `UserDetailsService`. For WebFlux, write a `mockUser()` case checking policy and an HTTP Basic case using a real `ReactiveUserDetailsService`. Explain which component each case actually verifies.

### Exercise 6: When Is `@Sql` Enough?

Suppose a test has an `@Sql(BEFORE_TEST_METHOD)` script creating a user. Inspect Spring Test listeners/transactions and analyze when `TEST_METHOD` can load the user versus when `TEST_EXECUTION` should be chosen for clearer timing. Do not infer solely from the annotation name.

## 15. Checklist Before Concluding Tests Are Stable

- [ ] `@WithUserDetails` targets the right `UserDetailsService` and fixture username.
- [ ] Fixtures exist **before the chosen `setupBefore` event**.
- [ ] If created in `@BeforeEach`, `TEST_EXECUTION` is used.
- [ ] Both authorized-user cases and real-user-lacking-authority cases are covered.
- [ ] No reliance on data from prior tests; proper cleanup or rollback is in place.
- [ ] No uncontrolled sharing of mutable usernames/stores during parallel tests.
- [ ] If using a database, flush/commit/transaction boundaries have been verified.
- [ ] With `RANDOM_PORT`, fixtures are visible to server threads and tests do not rely on JUnit-local authentication.
- [ ] `@WithUserDetails` is understood as **loading a principal**, not verifying passwords.
- [ ] For JWT/OAuth2/OIDC or Reactive, real authentication mechanisms requiring proof are tested separately.

## 16. Conclusion

`@WithUserDetails` constructs the security context by **loading the user from `UserDetailsService`**. With the default `setupBefore = TEST_METHOD`, the listener loads the user before `@BeforeEach`, so data created in `@BeforeEach` is not ready yet. Using **`setupBefore = TestExecutionEvent.TEST_EXECUTION`** defers loading the user until after `@BeforeEach` — which is the right solution when fixtures are created in that callback.

Alongside fixing timing, manage **isolation**: clean up data, limit shared state, understand transactions/commits, and separate mock principals from real authentication. A test is only reliable when it supplies its own data, runs independently of test order, and draws accurate conclusions about what the request or listener actually verified.

## 17. References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, and `setupBefore`.
- [Spring Security — WithUserDetails API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithUserDetails.html): user details service bean, username, and `TestExecutionEvent`.
- [Spring Security — Spring Test integration](https://docs.spring.io/spring-security/reference/servlet/test/index.html): security test listeners and TestContext integration.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): Spring Test and JUnit callback lifecycle.
- [Spring Framework — Transaction Management for Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test-managed transactions and rollback.
- [Spring Framework — Executing SQL Scripts](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html): `@Sql`, phases, and transaction configuration.
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): test mutators and reactive security context with WebTestClient.
