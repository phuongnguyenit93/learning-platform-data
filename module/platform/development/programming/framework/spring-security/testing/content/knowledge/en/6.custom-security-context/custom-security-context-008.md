# Choosing Context Setup Timing to Match Test Data

## 1. When `SecurityContext` Is Created Determines Whether Tests See Fixtures

A custom `WithSecurityContextFactory` may need to query `UserDetailsService`, a repository, or a membership service to build a principal. However, the data the factory needs can be created at several points: from migrations before tests run, from `@Sql`, inside `@BeforeEach`, or from fixtures prepared by the test itself. If the factory runs before the data exists, the test fails while loading the user or membership. If the factory runs too late, test setup may have no authentication to use.

Spring Security Test lets you pick the timing via `@WithSecurityContext`'s `setupBefore` attribute:

- `TestExecutionEvent.TEST_METHOD`: prepares the context in the `beforeTestMethod` callback, before JUnit Jupiter's `@BeforeEach`. This is the default.
- `TestExecutionEvent.TEST_EXECUTION`: prepares the context in the `beforeTestExecution` callback, after `@BeforeEach` and before the `@Test` method body.

In the **SPRING_SECURITY_TESTING** module, this choice helps verify real authentication and authorization using `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on coordinating the Spring Test lifecycle with fixture data so each case gets the right user, tenant, and authorities at the right moment.

After this lesson, you will be able to:

1. Describe the core callback order between Spring Test and JUnit Jupiter.
2. Choose `TEST_METHOD` or `TEST_EXECUTION` based on where data is created and where authentication must be read.
3. Use `@BeforeEach`, `@Sql`, and test transactions without introducing race conditions against the factory.
4. Recognize when setup both needs authentication and must create data that the factory will query.
5. Choose class/method-level annotations or request-scoped post-processors for dynamic data.
6. Apply the right mechanism in Servlet `MockMvc` and Reactive `WebTestClient`.

## 2. Lifecycle Order to Remember

With JUnit Jupiter integrated with Spring Test, key milestones occur in the following general order:

```mermaid
flowchart TD
    A[Spring Test beforeTestMethod callbacks] --> B[JUnit @BeforeEach]
    B --> C[Spring Test beforeTestExecution callbacks]
    C --> D[@Test method body]
    D --> E[Spring Test afterTestExecution callbacks]
    E --> F[JUnit @AfterEach]
    F --> G[Spring Test afterTestMethod callbacks]
```

`WithSecurityContextTestExecutionListener` hooks into two entry callbacks corresponding to `setupBefore`. With `TEST_METHOD`, the factory runs at step A; with `TEST_EXECUTION`, the factory runs at step C. Therefore:

- With `TEST_METHOD`, `@BeforeEach` can read the authentication created from the annotation.
- With `TEST_EXECUTION`, `@BeforeEach` runs before the annotation's context is installed; the factory can read data that `@BeforeEach` just prepared.

The listener also manages cleaning up the context along the Spring Test lifecycle. When registering `@TestExecutionListeners` manually, retain the default security listeners or merge with default listeners appropriately; accidentally dropping `WithSecurityContextTestExecutionListener` can stop annotations from creating contexts.

## 3. The Two `setupBefore` Phases and How to Choose

| Source of data the factory needs | When the factory should run | Reason |
| --- | --- | --- |
| Data already exists before the test starts, e.g., dataset initialized by migrations or committed shared fixtures | Usually default `TEST_METHOD` | Factory can load the principal before `@BeforeEach` |
| Data is created inside the test's own `@BeforeEach` | `TEST_EXECUTION` | Factory runs after `@BeforeEach`, so it sees the newly created user/membership |
| `@BeforeEach` needs to read the current user to prepare an action | `TEST_METHOD` | Authentication is available before `@BeforeEach` |
| Data is loaded by `@Sql` in `BEFORE_TEST_METHOD` | Can use `TEST_METHOD` if the SQL listener runs before the security listener; if unsure of order, use `TEST_EXECUTION` | `TEST_EXECUTION` runs after all `beforeTestMethod` callbacks |
| The same test both needs authentication in `@BeforeEach` and creates data that the factory must query | Restructure the setup | Both requirements demand the factory run at opposite times; a single `setupBefore` value cannot satisfy both |

Do not pick timing out of habit. Identify **what data the factory reads**, **which callback creates that data**, and **which setup code needs authentication**. Then pick the phase that keeps all those conditions satisfied.

## 4. When Data Is Created in `@BeforeEach`: Use `TEST_EXECUTION`

Suppose a test creates a user and membership in the database before each method. The factory calls `UserDetailsService` and `TenantMembershipService` to build the principal, so the factory must run after `@BeforeEach` finishes.

### 4.1. Annotation Selecting the Later Phase

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(
        factory = DirectoryUserFactory.class,
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
public @interface WithDirectoryUser {

    String username();

    String tenantId();
}
```

The `setupBefore` attribute is declared on the custom annotation's `@WithSecurityContext`. Test authors simply specify username and tenant; Spring Security Test invokes the factory at `beforeTestExecution`.

### 4.2. Factory Querying the Seeded Data

The factory example below assumes the application has `UserDetailsService` and `TenantMembershipService` beans.

Principal created by the factory:

```java
package com.example.security;

import java.security.Principal;

public record TenantPrincipal(String userId, String username, String tenantId)
        implements Principal {

    @Override
    public String getName() {
        return username;
    }
}
```

Membership in `TenantMembership.java`:

```java
package com.example.security;

import java.util.Collection;

import org.springframework.security.core.GrantedAuthority;

public record TenantMembership(
        String userId,
        String tenantId,
        Collection<? extends GrantedAuthority> authorities) {
}
```

Service contract in `TenantMembershipService.java`:

```java
package com.example.security;

public interface TenantMembershipService {

    TenantMembership requireActiveMembership(String username, String tenantId);
}
```

```java
package com.example.security;

import java.util.stream.Stream;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class DirectoryUserFactory
        implements WithSecurityContextFactory<WithDirectoryUser> {

    @Autowired
    private UserDetailsService userDetailsService;

    @Autowired
    private TenantMembershipService membershipService;

    @Override
    public SecurityContext createSecurityContext(WithDirectoryUser marker) {
        UserDetails user =
                userDetailsService.loadUserByUsername(marker.username());

        TenantMembership membership = membershipService
                .requireActiveMembership(user.getUsername(), marker.tenantId());

        TenantPrincipal principal = new TenantPrincipal(
                membership.userId(), user.getUsername(), membership.tenantId());

        var authorities = Stream.concat(
                        user.getAuthorities().stream(),
                        membership.authorities().stream())
                .distinct()
                .toList();

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory is autowired by Spring when the listener instantiates it. On every run, the factory loads the user and membership from existing data and builds a new `SecurityContext`. If the user has not been seeded or does not belong to the tenant, the factory fails during test preparation; that is a fixture failure, not an endpoint `403` response.

### 4.3. Preparing Fixtures in `@BeforeEach`

```java
@SpringBootTest
@AutoConfigureMockMvc
class DirectoryUserHttpTests {

    @Autowired
    TestAccountFixture fixture;

    @Autowired
    MockMvc mvc;

    @BeforeEach
    void createUserAndMembership() {
        fixture.ensureActiveUser("alice", "u-42");
        fixture.ensureMembership(
                "alice", "tenant-a", List.of("invoice:read"));
    }

    @Test
    @WithDirectoryUser(username = "alice", tenantId = "tenant-a")
    void activeTenantMemberCanRead() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }
}
```

`TestAccountFixture` is an application test helper bean; `ensureActiveUser` and `ensureMembership` are illustrative APIs, not built-in Spring classes. Because `@BeforeEach` runs before `beforeTestExecution`, the factory can read the newly created data. If fixture operations use transactions, ensure the data is visible within the transaction used by the factory.

## 5. When `@BeforeEach` Needs Authentication: Use `TEST_METHOD`

Some tests have a `@BeforeEach` that needs to call a service under the current identity, such as creating a document whose creator comes from the principal. In that case, the context must exist before `@BeforeEach`:

```java
@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(
        factory = TestUserFactory.class,
        setupBefore = TestExecutionEvent.TEST_METHOD)
public @interface WithTestUser {
    String userId() default "u-42";
    String tenantId() default "tenant-a";
}
```

Since `TEST_METHOD` is also the default, you can omit `setupBefore` if you do not need to emphasize the intent:

```java
@WithSecurityContext(factory = TestUserFactory.class)
```

The test can read the principal during setup:

```java
@BeforeEach
void createDraftForCurrentUser() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
    TenantPrincipal principal = (TenantPrincipal) authentication.getPrincipal();
    draftService.createDraft(principal.userId(), principal.tenantId());
}
```

With this choice, the factory must be able to find its required data **before `@BeforeEach` runs**. If `@BeforeEach` is also responsible for creating the very user/membership the factory queries, move that seeding to an earlier step, such as a pre-test SQL fixture or a setup mechanism that does not depend on authentication. Do not switch to `TEST_EXECUTION` and still expect `@BeforeEach` to read the annotation-provided context.

## 6. When Both Data Setup and Authentication Setup Must Run

This is a scenario prone to circular dependencies:

- The factory needs the user/membership from the database.
- `@BeforeEach` needs authentication to call a service that creates the user/membership.
- `TEST_METHOD` satisfies `@BeforeEach`'s need for authentication, but the factory runs before the data exists.
- `TEST_EXECUTION` satisfies the factory's need for data, but `@BeforeEach` lacks the annotation's authentication.

No single `setupBefore` value resolves both requirements if they depend on each other circularly. Split setup into two stages:

1. Seed identity and membership via `@Sql`, migrations, a fixture service that needs no security context, or a setup step running before the context-creation callback.
2. Let `TEST_METHOD` install the context before `@BeforeEach`; the rest of `@BeforeEach` can then use the principal to create drafts or domain data.

Example using a SQL fixture (the script path is illustrative):

```java
@SpringBootTest
@AutoConfigureMockMvc
@Sql(scripts = "/sql/active-alice-tenant-a.sql",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class InvoiceSetupWithAuthenticationTests {

    @Autowired
    DraftService draftService;

    @BeforeEach
    void createDraftForCurrentUser() {
        TenantPrincipal principal = (TenantPrincipal)
                SecurityContextHolder.getContext()
                        .getAuthentication().getPrincipal();
        draftService.createDraft(principal.userId(), principal.tenantId());
    }

    @Test
    @WithDirectoryUser(username = "alice", tenantId = "tenant-a")
    void draftIsOwnedByAuthenticatedUser() {
        // Assertions on the draft created in @BeforeEach.
    }
}
```

This snippet requires importing `org.springframework.test.context.jdbc.Sql`. For this class, use the `@WithDirectoryUser` variant configured with `setupBefore = TEST_METHOD` (or the default); this is an alternative to the `TEST_EXECUTION` annotation from section 4.1, not two definitions coexisting. `@Sql` runs during `beforeTestMethod`; verify in your project's listener configuration that the script executes before the listener that builds the security context. If custom listener ordering does not guarantee that, use a pre-test seeded dataset or adjust listeners/fixtures to avoid implicit ordering dependencies.

Another option is separating tests: one test prepares data while another uses an existing identity. However, never rely on the ordering of two tests to share data, as JUnit can reorder tests or run them in parallel. Every test needs an independent fixture or an explicitly managed dataset.

## 7. `@Sql`, Test Transactions, and Data Visibility

`@Sql` can run in different phases, such as `BEFORE_TEST_METHOD`, `BEFORE_TEST_EXECUTION`, or post-test phases. Choosing the phase must match `setupBefore` and test transactions:

| Seeding approach | When can the factory read the data? | What to verify |
| --- | --- | --- |
| Migration or pre-committed dataset before test | `TEST_METHOD` or `TEST_EXECUTION` | Data is present and matches the annotation marker |
| `@Sql(BEFORE_TEST_METHOD)` | After the SQL callback if listener order matches; guaranteed before `TEST_EXECUTION` | Check listener order when the factory uses `TEST_METHOD` |
| `@Sql(BEFORE_TEST_EXECUTION)` | Same callback phase as the security listener when using `TEST_EXECUTION` | Do not assume order among same-phase listeners; verify order or seed earlier |
| `@BeforeEach` | `TEST_EXECUTION` | Factory runs after JUnit setup |
| `@AfterEach` or `@Sql(AFTER_TEST_METHOD)` | Unsuitable for seeding data for the current test's factory | This is a post-test cleanup phase |

If a test is annotated with `@Transactional`, Spring Test typically opens a test-managed transaction before `@BeforeEach`. Data created in `@BeforeEach` can be read by the factory at `TEST_EXECUTION` within the same thread and transaction. If the data-creating service uses `REQUIRES_NEW`, another executor, or a separate connection/transaction, data visibility can change; check propagation and isolation instead of assuming data is committed.

Test-managed transactions are normally rolled back after the test. Therefore, when the factory and requests run in the same transaction, fixture data disappears once the test ends; this is usually desirable. If using `@Sql` with a different transaction mode or seeding via an independent connection, clarify who commits and who cleans up so data does not leak between tests.

## 8. Class-Level, Method-Level Annotations, and Parameterized Tests

### Class Level and Method Level

You can place a custom annotation at the class level as a default for tests sharing an identity:

```java
@SpringBootTest
@WithDirectoryUser(username = "alice", tenantId = "tenant-a")
class TenantAInvoiceTests {

    @Test
    void defaultUserCanRead() {
        // Uses the context declared on the class.
    }

    @Test
    @WithDirectoryUser(username = "bob", tenantId = "tenant-b")
    void methodUsesAnotherIdentity() {
        // Uses the context declared for this method.
    }
}
```

If the factory needs data created by `@BeforeEach`, the class-level annotation must also use `TEST_EXECUTION`; the `setupBefore` attribute lives on the custom annotation's meta-annotation and cannot be toggled ad hoc per usage. If tests have different data sources or lifecycles, define two custom annotations with different setup phases or split test classes to keep intent clear.

### Parameterized Tests and Dynamic Data

Java annotation attributes are compile-time constants; they cannot directly receive values from each `@MethodSource` row at runtime. If a parameterized test needs each invocation to use a different username or tenant, you can:

- Use `MockMvc`'s `authentication(...)` request post-processor to supply a fresh authentication per parameter.
- Use a helper that creates a context and sets/clears it inside `try/finally` when testing synchronous services.
- Use `WebTestClient.mutateWith(mockAuthentication(...))` for individual Reactive requests.
- Split scenarios into separate test methods if you want to keep using declarative annotations.

Do not update a mutable field before each invocation for the factory to read if tests may run in parallel; that reintroduces shared state and risks cross-test identity mixing.

## 9. Servlet `MockMvc` and Reactive `WebTestClient`

### Servlet

With `MockMvc`, `@WithSecurityContext` establishes the context along the test lifecycle. When building `MockMvc` manually from `WebApplicationContext`, apply `.apply(springSecurity())`; in Spring Boot, `@AutoConfigureMockMvc` usually integrates the filter chain. Request post-processors `user(...)` or `authentication(...)` are useful when you want to set identity per request rather than sharing one context across the whole method.

If a test runs a real server with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the annotation only prepares the context on the test thread. It does not transmit authentication over HTTP to the server; send credentials, a bearer token, or a session/cookie in the request.

### Reactive

Reactive security uses the Reactor Context rather than relying on ThreadLocal. For mock requests, use `WebTestClient.mutateWith(mockAuthentication(...))`, `mockUser()`, `mockJwt()`, or the matching OAuth2/OIDC mutators. When using `@WithSecurityContext` to test reactive method security, ensure `ReactorContextTestExecutionListener` is integrated so the test context is copied into the Reactor Context. `setupBefore` still governs when the factory runs in the Spring Test lifecycle; it does not alter how Reactor propagates the context.

## 10. Diagnosing Timing-Related Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Factory throws `UsernameNotFoundException` while `@BeforeEach` creates the user | Factory runs at `TEST_METHOD`, before `@BeforeEach` | Switch to `TEST_EXECUTION` or seed the user earlier |
| `@BeforeEach` does not see the annotation's authentication | Using `TEST_EXECUTION` | Switch to `TEST_METHOD` if setup needs the context; move seeding earlier |
| User exists but membership is missing | Factory runs before membership is created, or marker tenant is wrong | Check fixture, transaction, and `tenantId` |
| Data seeded via `@Sql` cannot be found by the factory | Script runs after the factory, or transaction/connection cannot see the data | Check `executionPhase`, listener order, transaction mode, and commit visibility |
| Factory works in `@SpringBootTest` but fails in `@WebMvcTest` | Slice does not load required beans | Import or mock the needed dependencies in the test slice |
| Test passes alone but fails in full suite | Shared mutable data, incomplete cleanup, or test order dependency | Build independent fixtures with explicit rollback/cleanup and no order assumptions |
| Reactive method test misses context | Missing reactive listener or relying on ThreadLocal | Integrate `ReactorContextTestExecutionListener` or use `WebTestClient` mutators |
| Real HTTP test lacks mock user | Test context does not cross the socket | Send credentials/tokens/sessions in the HTTP request |

When debugging, you can temporarily log the username, tenant, and invocation time inside the factory; avoid logging credentials, passwords, or raw tokens. A small test can record the order of `@BeforeEach` and the factory to confirm lifecycle assumptions. Once the cause is identified, keep meaningful assertions rather than leaving debug logs in the test suite.

## 11. Practice Exercise

Write tests for a multi-tenant invoice-reading endpoint where the factory requires `UserDetailsService` and `TenantMembershipService`:

1. Use `TEST_EXECUTION` and create the account/membership inside `@BeforeEach`; confirm the factory reads the data.
2. Switch to `TEST_METHOD`; observe the factory running before `@BeforeEach` and explain why the data does not exist yet.
3. Seed the account/membership with `@Sql(BEFORE_TEST_METHOD)` and verify the listener order works when using `TEST_METHOD`.
4. Add a `@BeforeEach` that calls `DraftService` under the current identity; choose `TEST_METHOD` and move user seeding to an earlier stage.
5. Enable `@Transactional`, confirm data created during setup is visible to the factory/request and rolled back after the test.
6. Write a parameterized test with two tenants using a request post-processor to build a separate authentication for each invocation.
7. Port one case to WebFlux using `WebTestClient` and verify the context propagates via Reactor Context.

### Self-Assessment Questions

- How do `TEST_METHOD` and `TEST_EXECUTION` differ in position relative to `@BeforeEach`?
- Why cannot the factory read data created inside `@BeforeEach` under the default `TEST_METHOD`?
- If `@BeforeEach` needs the principal to create data that the factory also needs to read, how should setup be reorganized?
- How do `@Sql(BEFORE_TEST_METHOD)` and `@Sql(BEFORE_TEST_EXECUTION)` affect the choice of `setupBefore`?
- Why cannot parameterized tests directly pass runtime parameter values as annotation attributes?
- Does `setupBefore` change how the security context is propagated in WebFlux?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Framework — TestContext Framework and TestExecutionListener](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework — Executing SQL Scripts with `@Sql`](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

Choosing the right time to establish `SecurityContext` means finding the intersection between test data availability and setup's authentication needs. Use `TEST_METHOD` when the context must exist before `@BeforeEach`; use `TEST_EXECUTION` when the factory needs data that `@BeforeEach` just created. If both needs coexist, decouple data seeding from authentication-dependent setup to avoid circular dependencies and keep every test case reproducible.
