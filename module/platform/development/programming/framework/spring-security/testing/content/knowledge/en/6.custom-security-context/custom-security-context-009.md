# Keeping Factories Simple and Avoiding Unintended External System Calls

## 1. A Factory Should Only Assemble an Identity for the Test

A `WithSecurityContextFactory` is typically invoked while Spring Test prepares the context, before the `@Test` method body runs. If a factory calls an identity provider API, fetches a real access token, provisions accounts on a shared system, sends emails, or writes business data to an external service, every test run can introduce hard-to-control side effects. Tests also become coupled to the network, environment credentials, external system state, or execution order.

A factory should have one small job: read annotation parameters and/or local fixtures, construct a principal and authorities, and return a fresh `SecurityContext`. It should not become the place that executes real login flows or initializes entire business datasets.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to simulate identities and verify authorization on Servlet or Reactive stacks. This lesson shows how to keep custom factories small, deterministic, and test-safe; when verifying an external authentication system is required, move that responsibility to a dedicated integration test.

After this lesson, you will be able to:

- Distinguish simulating a security context from running a real authentication process.
- Identify side effects and environment dependencies that do not belong inside a factory.
- Choose between self-describing annotations, in-memory fixtures, test beans, or local services.
- Design small factories that do not write data, make network calls, and always create a new context per call.
- Surface fixture errors clearly and keep allowed/denied tests reproducible.
- Separate authorization tests from integration tests verifying passwords, JWTs, OAuth2/OIDC, or identity providers.

## 2. Responsibility Boundaries of a Factory

A factory typically performs these steps:

1. Read the values declared on the annotation.
2. Fetch a fixture from a local source, determining the principal and authority set.
3. Construct an `Authentication` matching the application's contract.
4. Create a new `SecurityContext`, attach the authentication, and return it.

```mermaid
flowchart TD
    A[Test annotation] --> B[WithSecurityContextFactory]
    C[Local immutable fixture / test bean] --> B
    B --> D[Principal + authorities]
    D --> E[Authentication]
    E --> F[New SecurityContext]
    F --> G[Spring Security Test installs context]
    G --> H[Service / MockMvc / WebTestClient test]
    B -. does not call .-> X[Remote IdP / API / email / production database]
```

| What belongs in the factory | What belongs elsewhere |
| --- | --- |
| Turn `userId` and `tenantId` from the annotation into a principal | Create real accounts on an identity provider |
| Map roles/permissions into `GrantedAuthority` | Submit passwords through `AuthenticationManager` to test real login |
| Read immutable in-memory fixtures | Call external APIs to fetch access tokens |
| Use pure mapper/policy beans to build authorities | Send emails, create invoices, make payments, or write domain data |
| Build mock JWT/OIDC objects in tests when testing authorization | Verify real JWT signatures, issuer, audience, or OIDC flows |
| Throw a clear error when an annotation references a missing fixture | Create or mutate data in shared systems |

Spring can inject beans into a factory from the test context, yet injectability does not mean every service should be called there. Only inject a dependency when it helps build the right identity and behaves locally and predictably.

## 3. Example: Annotation and Factory Using Only Local Fixtures

Suppose an invoicing API requires a principal with `userId`, `tenantId`, and the `invoice:read` permission. We define the principal in application code:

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

Annotation in `src/test/java` specifying the identity to use:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = LocalIdentityFactory.class)
public @interface WithLocalIdentity {

    String username();

    String tenantId();
}
```

### 3.1. Defining an In-Memory Fixture

Create a small abstraction solely for looking up fixtures:

```java
package com.example.security;

import java.util.Collection;
import org.springframework.security.core.GrantedAuthority;

public record TestIdentity(
        String userId,
        String username,
        String tenantId,
        Collection<? extends GrantedAuthority> authorities) {
}
```

```java
package com.example.security;

import java.util.Optional;

public interface TestIdentityCatalog {

    Optional<TestIdentity> find(String username, String tenantId);
}
```

In the test context, supply an in-memory bean with fixed data:

```java
package com.example.security;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@TestConfiguration
public class LocalIdentityTestConfiguration {

    private record IdentityKey(String username, String tenantId) {
    }

    @Bean
    TestIdentityCatalog testIdentityCatalog() {
        Map<IdentityKey, TestIdentity> identities = Map.of(
                new IdentityKey("alice", "tenant-a"),
                new TestIdentity("u-42", "alice", "tenant-a", List.of(
                        new SimpleGrantedAuthority("invoice:read"))),
                new IdentityKey("bob", "tenant-b"),
                new TestIdentity("u-77", "bob", "tenant-b", List.of(
                        new SimpleGrantedAuthority("invoice:read"))));

        return (username, tenantId) -> Optional.ofNullable(
                identities.get(new IdentityKey(username, tenantId)));
    }
}
```

The fixture map is built once in the test context and never mutated. `find` only reads the map, accessing no database, network, or external service. If the requested username/tenant pair is missing from the fixture, the catalog returns `Optional.empty()` so the factory reports a clear error.

### 3.2. A Small Factory Without Side Effects

```java
package com.example.security;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class LocalIdentityFactory
        implements WithSecurityContextFactory<WithLocalIdentity> {

    @Autowired
    private TestIdentityCatalog identityCatalog;

    @Override
    public SecurityContext createSecurityContext(WithLocalIdentity marker) {
        TestIdentity identity = identityCatalog
                .find(marker.username(), marker.tenantId())
                .orElseThrow(() -> new IllegalArgumentException(
                        "No test identity found: " + marker.username()
                                + " in " + marker.tenantId()));

        TenantPrincipal principal = new TenantPrincipal(
                identity.userId(), identity.username(), identity.tenantId());

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, identity.authorities());

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory only looks up the fixture, assembles the principal and authentication, and returns a fresh context. It holds no mutable state, instantiates no beans manually, writes no data, and calls no APIs. If the fixture is wrong, the test fails immediately during security context setup with a message naming the username and tenant so the author can fix it.

### 3.3. Using the Fixture in `MockMvc`

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(LocalIdentityTestConfiguration.class)
class InvoiceAuthorizationTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithLocalIdentity(username = "alice", tenantId = "tenant-a")
    void aliceCanReadOwnTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }

    @Test
    @WithLocalIdentity(username = "bob", tenantId = "tenant-b")
    void bobCannotReadAnotherTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }
}
```

This example assumes the endpoint checks `invoice:read` and compares the tenant on `TenantPrincipal`. Import `@Import`, `@Autowired`, `@SpringBootTest`, `@AutoConfigureMockMvc`, `MockMvc`, the request builders/matchers, and `@Test`. `@Import` registers the test configuration in the application context; Spring Security Test creates the context for each test method.

If you do not need lookup by username/tenant, you can make the factory even simpler by reading `userId`, `tenantId`, and `permissions` directly from the annotation to build the principal. Use a catalog only when centralized fixtures make data easier to manage or when many tests share a defined set of identities.

## 4. Side Effects to Avoid

### 4.1. Do Not Call an Identity Provider for Tokens Inside a Factory

Anti-pattern:

```java
@Override
public SecurityContext createSecurityContext(WithExternalUser marker) {
    String accessToken = identityProviderClient.login(
            marker.username(), marker.password());
    // Parse token and create Authentication...
}
```

That factory depends on the network, credentials, identity provider availability, and response latency. When the provider experiences downtime, authorization tests fail even though application policies did not change. It can also leave behind real sessions or tokens that are never revoked.

If the goal is solely to verify that a controller reads claims and enforces permissions properly, construct a mock `Jwt`/`JwtAuthenticationToken` via `jwt()` or a local factory. If the goal is to verify real login or token exchange, write a dedicated integration test sending requests through the filter/provider/decoder; that test should explicitly manage credentials, environment setup, and cleanup.

### 4.2. Do Not Write Business Data While Building Context

Avoid letting a factory create users, create tenants, issue invoices, send emails, or update account status. Such operations give authentication setup side effects beyond its scope. If a test needs business data, seed it via `@Sql`, a repository fixture, a data factory, or a dedicated test service before the test runs.

If a factory must read data from a local database to determine membership, keep it read-only, use an isolated test database, and choose a `setupBefore` timing aligned with seeding. Never call a production database or a shared environment merely to build a test principal.

### 4.3. Do Not Use Uncontrolled Wall-Clock Time or Randomness

A factory generating `exp` claims, nonces, or random user IDs from current time can make tests hard to reproduce. If a claim needs time, inject a fixed `Clock` in test configuration or use fixed timestamps. If fake IDs are needed, use deterministic values in the annotation/fixture. Do not call random services or generate arbitrary new data on every test run.

Fixed clock example:

```java
@TestConfiguration
class FixedClockConfiguration {

    @Bean
    Clock testClock() {
        return Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"), ZoneOffset.UTC);
    }
}
```

The factory can use `testClock.instant()` when constructing time-bounded claims. Import `Clock`, `Instant`, `ZoneOffset`, and `@Bean`. Tests remain deterministic across runs because they do not depend on the machine's clock.

## 5. When Is Using a Bean or Database Acceptable?

Not every dependency is forbidden. What matters is whether the factory introduces side effects or unnecessary coupling.

| Dependency | Acceptable? | Conditions |
| --- | --- | --- |
| Immutable in-memory fixture | Highly suitable | Small, deterministic, read-only data |
| Pure role/permission mapper | Suitable | No network calls or state mutation |
| Fixed `Clock` in tests | Suitable | Same test yields deterministic results |
| Mockito stub or local test bean | Suitable | Behavior is explicitly declared and side-effect-free |
| Repository against a test database | Acceptable | Read-only inside factory; data seeded and isolated per lifecycle |
| Local service with transactions/side effects | Think twice | Prefer moving setup to a fixture before the factory runs |
| Remote REST/gRPC client | Avoid in factory | Reserve for dedicated integration tests when needed |
| Real identity provider/token endpoint | Do not use to build mock contexts | Test in dedicated end-to-end authentication tests |
| Production email, payment, or message broker | No | Use stubs/containers/test doubles when integration testing is required |

If a test needs to prove a membership service actually rejects non-members, write a dedicated unit test for that service or an integration test against a test database. Do not turn every controller test into a database or remote directory call just because the factory supports bean injection.

## 6. Keep Fixture Errors Distinct from Authorization Denials

Two situations must remain distinct:

- **Invalid fixture:** the annotation requests a user absent from the catalog, so the factory cannot build a context. The test should fail immediately with an informative setup error.
- **Valid fixture with insufficient permissions:** the factory creates the authentication successfully, the request runs, and the policy returns `403`.

Example matrix:

| Scenario | Catalog | Authorities | Expected outcome |
| --- | --- | --- | --- |
| `alice` in `tenant-a` | Present | `invoice:read` | Request for matching tenant is allowed |
| `bob` in `tenant-b` | Present | `invoice:read` | Request to `tenant-a` returns `403` |
| `carol` in `tenant-a` | Present | Empty | Request returns `403` due to missing permission |
| `ghost` in `tenant-a` | Missing | Cannot create | Factory fails during test preparation |

Never use `403` to hide that the factory could not find a fixture. Conversely, never make the factory throw an exception just because a valid user lacks an authority; that case must reach the policy so denial behavior is tested.

### 6.1. Unit Testing the Factory or Catalog When Needed

You can test the catalog and mapper as pure unit tests without booting a server:

```java
@Test
void catalogReturnsOnlyMatchingTenant() {
    Optional<TestIdentity> alice = catalog.find("alice", "tenant-a");
    Optional<TestIdentity> wrongTenant = catalog.find("alice", "tenant-b");

    assertThat(alice).isPresent();
    assertThat(wrongTenant).isEmpty();
}
```

This tests fixture lookup; import `Optional` and AssertJ. If you want to test a factory with `@Autowired` fields directly, run it inside a Spring test context or extract the mapping logic into a pure helper function that can be tested independently. Do not manually `new` the factory and expect Spring to inject its fields.

## 7. Separating Authorization Tests from Authentication Integration Tests

The two test categories answer two different questions:

| Goal | Technique | What is verified |
| --- | --- | --- |
| Endpoint allows users with the right permissions and tenant | `@WithSecurityContext`, `MockMvc` | Authorization and request handling once authenticated |
| Controller reads JWT claims properly | `jwt()`/`mockJwt()` or mock `JwtAuthenticationToken` | Principal/claim handling and policy logic |
| Controller receives the right `OidcUser` | `oidcLogin()`/`mockOidcLogin()` | OIDC principal mapping and authorization |
| Password is verified properly | Send credentials through authentication filter/provider | Password encoder, provider, and entry point |
| JWT signature, issuer, audience, expiration are verified | Send bearer token through Resource Server decoder/validator | Access token verification flow |
| OAuth2 authorization code/OIDC login works | Integration test against a test authorization server or dedicated env | Redirects, code exchange, token validation, and user info |

A test using `@WithSecurityContext` can thoroughly test authorization without proving real login. A full authentication integration test can be slower and environment-dependent; you do not need it for every `hasAuthority` check. Separating the two layers keeps tests fast and reliable while maintaining coverage of real authentication where it belongs.

## 8. Servlet, Reactive, and Request-Scoped Authentication

### Servlet `MockMvc`

`@WithSecurityContext` works well when an entire test method uses one identity. If one test needs multiple identities, use `.with(authentication(...))` per request. `@AutoConfigureMockMvc` normally integrates the security filter chain; when building `MockMvc` manually, apply `.apply(springSecurity())`.

Request-scoped auth example:

```java
Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("u-42", "alice", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("invoice:read")));

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(authentication)))
    .andExpect(status().isOk());
```

This snippet builds a mock token for the current request; it invokes no factory, writes no data, and skips password authentication. Statically import `SecurityMockMvcRequestPostProcessors.authentication` along with request builders and matchers.

### Reactive `WebTestClient`

WebFlux uses the Reactor Context. Use `mockAuthentication(...)` to supply authentication for the request pipeline:

```java
webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This snippet assumes a matching Reactive route and policy; statically import `SecurityMockServerConfigurers.mockAuthentication`. When creating the client from an application context, integrate `springSecurity()` while building `WebTestClient`. Do not use ThreadLocal to propagate security context across a reactive pipeline.

## 9. Factory Design Checklist

Before adding a dependency to a factory, ask yourself:

- [ ] Does the factory genuinely need this bean to build the principal or authorities?
- [ ] Is the dependency deterministic, local, and read-only?
- [ ] Does the factory avoid network calls, identity providers, email, or payments?
- [ ] Is fixture data explicitly declared and isolated between tests?
- [ ] Does the factory create a fresh `SecurityContext` on every invocation?
- [ ] Does a missing user/tenant fixture error produce a clear message?
- [ ] Do authorization tests keep fixture errors distinct from valid requests returning `403`?
- [ ] Do real password/JWT/OIDC flows have separate integration tests if that behavior needs verification?

## 10. Practice Exercise

Complete the fixture setup for the multi-tenant invoicing API:

1. Define a read-only `TestIdentityCatalog` with `alice` in `tenant-a` holding `invoice:read` and `bob` in `tenant-b` holding `invoice:read`.
2. Write `@WithLocalIdentity` and a factory that only reads the catalog and creates a fresh principal/authentication/context.
3. Verify `alice` can read `tenant-a`, while `bob` is denied when requesting `tenant-a`.
4. Add a `carol` fixture with empty authorities; requests must return `403`.
5. Reference a user absent from the catalog; confirm the failure happens during setup with a message naming the username and tenant.
6. Ensure the factory makes no API calls, creates no accounts, sends no emails, and writes no data.
7. If real JWT verification needs testing, write a separate integration test through the Resource Server decoder; keep authorization tests using mock JWTs.
8. Port one request case to WebFlux using `WebTestClient.mutateWith(mockAuthentication(...))`.

### Self-Assessment Questions

- Why should a factory that builds a security context not log into a real identity provider?
- Should a fixture missing a user fail in the factory or return `403` from the endpoint? Why?
- When is it acceptable for a factory to read a test database, and what conditions keep tests stable?
- Why does the ability to inject a bean not mean the factory should call it?
- What assertions are verified by `jwt()` versus what requires a real Resource Server decoder?
- How do you supply two different identities to two requests in the same test without mutating a shared context?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — OAuth 2.0 Resource Server JWT Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)

A good custom factory builds a deterministic security context from annotations and local fixtures without running login flows or business side effects. Keeping factories small and predictable makes authorization tests fast, independent, and reproducible, reserving external system calls for integration tests with explicit authentication goals.
