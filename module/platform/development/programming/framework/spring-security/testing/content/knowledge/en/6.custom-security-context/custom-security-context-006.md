# Injecting Required Beans into a Factory via Spring

## 1. When a Factory Needs Application Data and Services

A `WithSecurityContextFactory` can build a principal and authorities purely from annotation attributes. That works well for simple tests, yet many scenarios require data already managed by the application: the user must exist in `UserDetailsService`, the account must be active, the user must belong to a tenant, or permissions must be mapped through a shared service.

If a factory manually invokes `new` on dependencies, builds fake repositories, or duplicates permission-mapping logic, the fixture can drift from production behavior. Spring Security Test lets a factory receive beans from the `ApplicationContext` through Spring's dependency injection. Consequently, the factory can use the exact `UserDetailsService`, membership service, mapper, or configuration beans registered by the application.

Within the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on injecting the necessary beans into a factory to construct a `SecurityContext` faithful to the application's identity model, while keeping a clear boundary between **establishing an authenticated context for tests** and **testing the real authentication process**.

After this lesson, you will be able to:

- Explain why a factory needs beans from Spring and the prerequisites for injection to work.
- Inject `UserDetailsService` or domain services into a `WithSecurityContextFactory`.
- Use seeded user and membership data to construct the right principal and authorities.
- Choose the right `setupBefore` timing when data fixtures are created in `@BeforeEach`.
- Handle missing beans in test slices, duplicate bean types, and data errors when the factory runs.
- Know when `@WithUserDetails` is enough and when a custom factory is warranted.

## 2. How Does Spring Create the Factory and Inject Dependencies?

When a test uses an annotation meta-annotated with `@WithSecurityContext`, Spring Security Test's `WithSecurityContextTestExecutionListener` reads the annotation, instantiates the factory specified in the `factory` attribute, and uses the Spring Test context to satisfy any marked injection points. The factory executes `createSecurityContext(annotation)` and returns the context for the listener to install during the test lifecycle.

```mermaid
flowchart TD
    A[JUnit test runs with Spring Test] --> B[WithSecurityContextTestExecutionListener]
    B --> C[Reads @WithDirectoryUser]
    C --> D[Creates DirectoryUserSecurityContextFactory]
    D --> E[Spring autowires dependencies]
    E --> F[UserDetailsService]
    E --> G[TenantMembershipService]
    F --> H[Factory creates principal and authorities]
    G --> H
    H --> I[New SecurityContext]
    I --> J[Listener sets context for test]
    J --> K[Test calls service or MockMvc]
    K --> L[Listener clears context]
```

The factory does not need to call `new UserDetailsServiceImpl(...)` itself, nor does it need to be instantiated manually inside tests. It simply declares dependencies via Spring, and Spring Test supplies the beans. For this to work, the test must run within a Spring Test context, such as `@SpringBootTest`, `@ContextConfiguration`, or a test slice with `SpringExtension` and the required beans available.

A factory is typically a standalone class referenced by `@WithSecurityContext(factory = ...)`. You do not need to register the factory as a `@Component` singleton merely for the listener to locate it; the factory is instantiated from the class named on the annotation and autowired by Spring. Do not call `new DirectoryUserSecurityContextFactory()` in tests, because an object instantiated outside this lifecycle will not receive dependency injection.

## 3. Example: Loading a User and Tenant Membership via Beans

Suppose an invoicing API requires an active user with an active membership in a tenant and the `invoice:read` authority. We use two beans:

- `UserDetailsService` loads the account and its global authorities.
- `TenantMembershipService` verifies that the user belongs to the requested tenant and returns tenant-scoped authorities.

### 3.1. Principal and Membership Model

Application principal in `src/main/java/com/example/security/TenantPrincipal.java`:

```java
package com.example.security;

import java.security.Principal;

public record TenantPrincipal(
        String userId,
        String username,
        String tenantId) implements Principal {

    @Override
    public String getName() {
        return username;
    }
}
```

Membership returned by the service:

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

Service contract:

```java
package com.example.security;

public interface TenantMembershipService {

    /**
     * Returns the active membership of username in tenant.
     * Throws a domain exception if the user does not belong to the tenant or membership is locked.
     */
    TenantMembership requireActiveMembership(String username, String tenantId);
}
```

`TenantMembershipService` is an application bean. Its implementation might query a database, cache, or organization service; the factory does not need to know storage details. It simply requests a valid membership and uses the result returned by the service.

### 3.2. Annotation Describing Only the Lookup Inputs

Place `WithDirectoryUser.java` in `src/test/java/com/example/security`:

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
        factory = DirectoryUserSecurityContextFactory.class,
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
public @interface WithDirectoryUser {

    String username();

    String tenantId();
}
```

Here `TEST_EXECUTION` is chosen so `@BeforeEach` can prepare the user and membership before the factory queries them. If the data has already been seeded beforehand (for example via migrations, a fixed test dataset, or `@Sql`), you can keep the default `TEST_METHOD`. The timing choice must align with the order in which test data is created.

### 3.3. Injecting Beans into the Factory

Place `DirectoryUserSecurityContextFactory.java` in `src/test/java/com/example/security`:

```java
package com.example.security;

import java.util.stream.Stream;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class DirectoryUserSecurityContextFactory
        implements WithSecurityContextFactory<WithDirectoryUser> {

    @Autowired
    private UserDetailsService userDetailsService;

    @Autowired
    private TenantMembershipService tenantMembershipService;

    @Override
    public SecurityContext createSecurityContext(WithDirectoryUser marker) {
        UserDetails account =
                userDetailsService.loadUserByUsername(marker.username());

        if (!account.isEnabled()
                || !account.isAccountNonLocked()
                || !account.isAccountNonExpired()
                || !account.isCredentialsNonExpired()) {
            throw new IllegalStateException(
                    "Test fixture requires an active account: "
                            + marker.username());
        }

        TenantMembership membership = tenantMembershipService
                .requireActiveMembership(account.getUsername(), marker.tenantId());

        TenantPrincipal principal = new TenantPrincipal(
                membership.userId(), account.getUsername(), membership.tenantId());

        var authorities = Stream.concat(
                        account.getAuthorities().stream(),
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

Dependencies marked `@Autowired` are supplied by Spring when the factory is created inside the test context. `UserDetailsService` loads the account and supplies its status and global authorities; `TenantMembershipService` verifies the tenant relationship and supplies membership-scoped authorities. The factory merges both authority sources, deduplicates them, and builds an authenticated `Authentication` for the test.

The factory creates a new `SecurityContext` on every invocation. It does not retain the account, membership, authentication, or context in fields for reuse across tests. If the username does not exist or the membership is invalid, the service throws an exception and test setup fails immediately; that cleanly separates a fixture error from a valid request denied by policy.

**Scope note:** `UsernamePasswordAuthenticationToken.authenticated(...)` here simulates a logged-in user to test authorization. The factory does not check passwords and does not invoke `AuthenticationManager`. If you need to verify password encoders, authentication providers, or lockout flows, send credentials through the real authentication flow in a separate integration test.

## 4. Test Data Must Exist Before the Factory Runs

Because the factory calls `UserDetailsService` and `TenantMembershipService`, the queried data must already be ready when `createSecurityContext(...)` runs. There are two common situations:

| How data is prepared | Suitable `setupBefore` | Reason |
| --- | --- | --- |
| Data seeded before the test starts (`@Sql` in an earlier phase, migrations, or a fixed dataset) | Default `TEST_METHOD` | The listener can build the context right before `@BeforeEach` |
| `@BeforeEach` creates the user/membership for the current test | `TEST_EXECUTION` | The factory runs after `@BeforeEach`, so it can read the newly created fixture |
| `@BeforeEach` needs to read authentication to prepare a service | Typically `TEST_METHOD` | The context must be set before `@BeforeEach`; seed data in an earlier step |

Example test using a fixture service to seed data:

```java
@SpringBootTest
@AutoConfigureMockMvc
class DirectoryUserSecurityTests {

    @Autowired
    TestAccountFixture fixture;

    @Autowired
    MockMvc mvc;

    @BeforeEach
    void seedAccountAndMembership() {
        fixture.ensureActiveAccount("alice", "u-42");
        fixture.ensureMembership(
                "alice", "tenant-a", List.of("invoice:read"));
    }

    @Test
    @WithDirectoryUser(username = "alice", tenantId = "tenant-a")
    void activeMemberCanReadInvoices() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }
}
```

`TestAccountFixture` here is a test support bean defined by the project; `ensureActiveAccount` and `ensureMembership` illustrate data setup and are not built-in Spring APIs. Because the annotation specifies `setupBefore = TEST_EXECUTION`, the listener builds the authentication after `seedAccountAndMembership()` finishes. If using transactional tests, make sure the service runs within the same transaction or that data is visible under the environment's transaction isolation rules.

When tests use `@Sql`, check the actual listener and transaction ordering in your project. Do not change `setupBefore` merely to mask a data-seeding bug: first determine when data is written and when the factory queries it.

## 5. When a Test Slice Lacks Required Beans

`@SpringBootTest` typically loads a broad application context, so beans like `UserDetailsService` and `TenantMembershipService` may already exist. Test slices such as `@WebMvcTest` load only a subset of the application; if the factory requires a service outside the slice, injection will fail.

There are several ways to resolve this:

1. Import the test configuration containing the required bean via `@Import(...)`.
2. Provide a stub bean in `@TestConfiguration` when the goal is to test policy/controllers against fixed data.
3. Use `@MockitoBean` or the bean-mocking mechanism corresponding to your project's Spring Boot/Spring Framework version to replace the dependency in the context.
4. Switch the test to `@SpringBootTest` if the goal genuinely requires testing integration across multiple beans and repositories.

Example declaring a stub service for a test slice:

```java
@TestConfiguration
static class SecurityTestBeans {

    @Bean
    TenantMembershipService tenantMembershipService() {
        return (username, tenantId) -> {
            if (!username.equals("alice") || !tenantId.equals("tenant-a")) {
                throw new UsernameNotFoundException("Membership does not exist");
            }
            return new TenantMembership(
                    "u-42", "tenant-a",
                    List.of(new SimpleGrantedAuthority("invoice:read")));
        };
    }
}
```

This is an intentional stub returning a membership only for `alice` in `tenant-a`. To run it, import `@Bean`, `@TestConfiguration`, `UsernameNotFoundException`, `List`, and `SimpleGrantedAuthority`. A `UserDetailsService` bean must also be available in the slice or provided similarly. Do not register multiple beans of the same type without `@Primary` or `@Qualifier`, or Spring will not know which dependency to inject.

### 5.1. Diagnosing Injection Errors

| Error | Common cause | Resolution |
| --- | --- | --- |
| `UnsatisfiedDependencyException` during test setup | Context lacks a bean of the expected type | Import configuration or provide a test bean |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type exist | Use `@Qualifier`, `@Primary`, or inject the exact abstraction |
| Factory dependency is `null` | Factory was instantiated manually with `new`, or test is not running in Spring Test lifecycle | Use `@WithSecurityContext` and Spring Test extension; never instantiate the factory manually |
| `UsernameNotFoundException` | User data has not been seeded yet or username is wrong | Check fixture and `setupBefore` |
| Membership lookup fails | User does not belong to tenant, membership is locked, or wrong tenant ID | Seed valid membership for allowed cases; use separate tests for denied cases |
| Test slice lacks repository/service | Slice does not load all application beans | Import needed beans or pick the appropriate test context |
| Test passes alone but fails in full suite | Fixture data is shared or mutated by another test | Create per-test isolated data with clear transactions/cleanup |

## 6. When Should You Use `@WithUserDetails` Instead of a Custom Factory?

Spring Security Test already includes `@WithUserDetails` to load a user from `UserDetailsService`. If a test only needs an existing `UserDetails` from the service without combining additional domain data, the built-in annotation is usually simpler.

| Need | Option to consider | Why |
| --- | --- | --- |
| Simple username, role/authority, no bean calls | `@WithMockUser` | Compact fixture, no application lookup needed |
| `UserDetails` loaded from `UserDetailsService` | `@WithUserDetails` | Spring handles loading the user out of the box |
| Combining `UserDetails` with tenant membership, organization, policy, or a custom principal | `@WithSecurityContext` + factory with injection | Factory coordinates multiple beans and builds the exact authentication/principal |
| Mock JWT/OIDC token per HTTP request | `jwt()`, `oidcLogin()`, `mockJwt()`, `mockOidcLogin()` | Request post-processors/mutators produce the right authentication type |
| Verifying password/token is actually validated | Send request through the app's authentication flow | Mock contexts skip credential/token verification |

Do not write a custom factory merely to change the username of `@WithMockUser`. Use a factory when it models a domain requirement or authentication structure that the standard annotations cannot express.

## 7. What Kinds of Beans Can a Factory Inject?

A factory can receive any Spring-managed bean present in the test context, as long as the dependency fits the task of building a security context. Examples:

| Bean | Purpose in the factory | Things to watch out for |
| --- | --- | --- |
| `UserDetailsService` | Load account and authorities | User must exist before the factory runs |
| Tenant/organization membership service | Verify user belongs to data scope | Never take tenant solely from unverified client input |
| `GrantedAuthoritiesMapper` | Map roles/authorities using the same app rules | Tests should verify the mapping does not over-grant permissions |
| `Clock` | Create time-dependent claims or status | Use a fixed clock in tests to avoid wall-clock flakiness |
| Policy/configuration bean | Pick permissions based on account tier or feature | Do not turn the factory into a full business workflow |
| Repository | Query fixtures directly | Prefer service abstractions to avoid duplicating data-access logic |

The factory should strictly **assemble the identity chosen by the test**. Avoid calling external APIs, sending emails, creating business transactions, or performing hard-to-rollback side effects while Spring prepares the context. Those actions make tests slow and unpredictable; if needed, prepare data via a dedicated fixture service.

### 7.1. Injecting a Mapper to Preserve Authority Rules

If the application has a `GrantedAuthoritiesMapper`, the factory can use that same bean to map permissions rather than duplicating a separate role-to-permission table:

```java
@Autowired
private GrantedAuthoritiesMapper authoritiesMapper;

// After loading UserDetails account:
Collection<? extends GrantedAuthority> mapped =
        authoritiesMapper.mapAuthorities(account.getAuthorities());

Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
        principal, null, mapped);
```

This snippet replaces the authority-building step inside the factory; it requires importing `GrantedAuthoritiesMapper` and `Collection`. If the factory also merges tenant authorities, merge them according to production rules before constructing the token. Do not call the mapper and also manually re-add inferred permissions if doing so creates duplicate or over-privileged grants.

## 8. Servlet, Reactive, and Real Authentication Boundaries

### Servlet and `MockMvc`

A factory can be invoked before a test to set the context for method security or mock requests. `MockMvc` needs the security filter chain integrated. With Spring Boot, `@AutoConfigureMockMvc` usually handles this; with a manual builder, apply `springSecurity()`. The `authentication(...)` request post-processor can override authentication for an individual request.

If a test starts a real server with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the factory does not automatically send authentication over the socket to the server. Send HTTP Basic credentials, a bearer token, or an appropriate cookie/session so the server runs its own authentication pipeline.

### Reactive and `WebTestClient`

Reactive security uses the Reactor Context. For mock HTTP requests, `WebTestClient` provides `mockAuthentication`, `mockUser`, `mockJwt`, `mockOAuth2Login`, and `mockOidcLogin` depending on the authentication type under test. When using `@WithSecurityContext` for reactive method tests, integrate `ReactorContextTestExecutionListener` so the context is placed into the Reactor Context. Injecting beans into the factory still relies on the Spring Test context, while propagating the security context into a reactive pipeline must follow reactive conventions.

### A Factory Does Not Replace `AuthenticationManager`

A factory typically constructs an **already authenticated** token directly to test authorization. It does not prove:

- Whether passwords are checked properly by the encoder/decoder.
- Whether account lockout, expired credentials, or MFA flows work.
- Whether JWT signatures, issuer, audience, or expiration are verified by validators.
- Whether OAuth2 authorization codes or OIDC ID tokens are verified by providers.

If the goal is real authentication, send credentials/tokens through the filter/provider/decoder in an integration test. You can still inject Spring beans into a factory to prepare fixtures, but never mistake that fixture for testing the login flow itself.

## 9. Practice Exercise

Extend the example with `InvoiceMembershipService` and tenant test data:

1. Seed an active user `alice` with global authority `ROLE_FINANCE`.
2. Seed `alice`'s membership in `tenant-a` with authority `invoice:read`.
3. Use `@WithDirectoryUser(username = "alice", tenantId = "tenant-a")`; the factory must inject `UserDetailsService` and `TenantMembershipService`, then build `TenantPrincipal` with the combined authorities.
4. Verify `GET /api/tenants/tenant-a/invoices` is allowed.
5. Use a user whose membership is in `tenant-b` and request `tenant-a`; the request must be denied.
6. Remove the `invoice:read` authority from the membership while keeping the account active; the request must return `403`.
7. Move the seed data into `@BeforeEach` and verify that `setupBefore = TEST_EXECUTION` lets the factory read the newly seeded data.
8. Try running the same test with `@WebMvcTest`; import or provide the missing beans to understand test slice boundaries.

### Self-Assessment Questions

- At what point in the test lifecycle does Spring inject dependencies into `WithSecurityContextFactory`?
- Why does calling `new DirectoryUserSecurityContextFactory()` inside a test fail to populate `@Autowired` beans?
- When user data is seeded inside `@BeforeEach`, why can `TEST_EXECUTION` be more appropriate than `TEST_METHOD`?
- When is `@WithUserDetails` sufficient, and when is a custom factory needed?
- Why does a factory creating an authenticated token not prove that passwords or JWTs are validated properly?
- How should missing beans be supplied to a test slice that lacks `TenantMembershipService`?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — `@WithUserDetails`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

Injecting beans into a custom factory lets tests reuse the same data sources and mapping rules as the application. Let the annotation describe the identity, let the factory coordinate the required beans and build a fresh `SecurityContext`, and hand lifecycle management to Spring Security Test. That way, test cases accurately model users, tenants, and authorities to verify both granted and denied access.
