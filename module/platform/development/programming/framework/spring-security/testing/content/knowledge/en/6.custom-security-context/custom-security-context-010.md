# Testing the Factory Itself to Prevent Invalid Mock Identities

## 1. Why Test the Factory Separately?

A custom `WithSecurityContextFactory` is where annotation parameters or fixtures become an `Authentication` and a `SecurityContext`. If the factory mis-maps `userId`, `tenantId`, the principal, authorities, or authentication state, every test using that annotation can produce misleading results. HTTP tests may return `403` even when the policy is right—or worse, return `200` because the fixture accidentally grants extra permissions.

When testing only endpoints, it is hard to tell whether a bug comes from the factory, method security, the filter chain, or domain policy. Therefore, test the factory as its own component: verify inputs turn into the right identity, permissions, authentication type, and an independent context. Then a small integration test confirms Spring Security Test actually invokes the factory and installs the context in the lifecycle.

Within the **SPRING_SECURITY_TESTING** module, this lesson helps you verify real authentication, authorization, and HTTP protections using `spring-security-test` on Servlet and Reactive stacks. We will write tests for the factory, valid/invalid fixtures, and allowed/denied HTTP cases to avoid relying on faulty mock identities.

After this lesson, you will be able to:

- Identify the factory contract to verify: principal, authentication type, authorities, and state.
- Write direct unit tests for `createSecurityContext(...)` with controlled fixtures.
- Test missing user/tenant cases and ensure the factory fails clearly.
- Prove every invocation creates a fresh `SecurityContext` and `Authentication`.
- Write an integration test confirming `WithSecurityContextTestExecutionListener` injects the factory and installs the context.
- Separate fixture errors from authorization denials, then test `200`, `401`, and `403` requests.

## 2. The Factory Contract to Verify

Suppose `@WithLocalIdentity` specifies a username and tenant. The factory must create a `TenantPrincipal`, preserve the exact authorities from the fixture, and return a new context.

```mermaid
flowchart TD
    A[Annotation: username + tenantId] --> B[LocalIdentityFactory]
    C[TestIdentityCatalog] --> B
    B --> D[Verify fixture exists]
    D --> E[Principal with right userId and tenantId]
    E --> F[Authentication with right state and authorities]
    F --> G[New SecurityContext]
    G --> H[Unit test factory]
    G --> I[Spring Test listener integration]
    I --> J[MockMvc / service authorization test]
```

Conditions to verify:

| Component | Required assertions | Why |
| --- | --- | --- |
| Context | Not `null`; distinct instance from contexts created on other calls | Prevent caching a shared context |
| Authentication | Exact subtype expected by the application; `isAuthenticated()` matches | Avoid fixtures that have a username but the wrong token type |
| Principal | Right class, `userId`, `username`, `tenantId` | Avoid mis-mapping identity/scope |
| Authorities | Exact permission set, neither missing nor extra | Prevent false positives or false negatives in authorization |
| Credentials | Do not retain passwords/tokens unless needed | Limit sensitive data stored in test contexts |
| Missing fixture | Clear setup error | Do not turn test configuration errors into `403` responses |
| Repeated calls | Independent context and authentication | Prevent previous test state from leaking into later tests |

A direct factory test does not replace an integration test. Unit tests verify the conversion logic; integration tests verify the annotation, Spring Test context, and listener wire up properly.

## 3. Preparing a Minimal Fixture Model

Example using a principal in `src/main/java/com/example/security/TenantPrincipal.java`:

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

Test fixtures include `TestIdentity.java`:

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

And `TestIdentityCatalog.java`:

```java
package com.example.security;

import java.util.Optional;

public interface TestIdentityCatalog {

    Optional<TestIdentity> find(String username, String tenantId);
}
```

The catalog only reads fixtures. In unit tests, we will mock the catalog to control returned data; in integration tests, we can supply an in-memory bean.

Annotation `WithLocalIdentity.java`:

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

## 4. A Factory Should Have Clear, Testable Behavior

Place `LocalIdentityFactory.java` in `src/test/java/com/example/security`:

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

The factory has a single dependency and performs no side effects. When the catalog cannot find the username/tenant pair, the factory throws `IllegalArgumentException` with enough information to fix the annotation. When found, it creates a new principal, a new authentication, and a new context.

Note: the factory is instantiated and autowired by Spring Security Test inside the test context when the listener processes the annotation. In a direct unit test, we can use Mockito `@InjectMocks` to inject the mock catalog into the field. Do not manually call `new LocalIdentityFactory()` and invoke its method without setting up its dependency.

## 5. Directly Unit Testing `createSecurityContext(...)`

The unit test below checks the factory contract without starting a server. Include `spring-boot-starter-test` (JUnit Jupiter, Mockito, AssertJ) and `spring-security-test` in test dependencies.

```java
package com.example.security;

import java.lang.reflect.Method;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class LocalIdentityFactoryTests {

    @Mock
    TestIdentityCatalog identityCatalog;

    @InjectMocks
    LocalIdentityFactory factory;

    @Test
    @WithLocalIdentity(username = "alice", tenantId = "tenant-a")
    void createsExpectedContext() throws Exception {
        TestIdentity identity = new TestIdentity(
                "u-42", "alice", "tenant-a",
                List.of(new SimpleGrantedAuthority("invoice:read"),
                        new SimpleGrantedAuthority("invoice:issue")));
        when(identityCatalog.find("alice", "tenant-a"))
                .thenReturn(Optional.of(identity));

        WithLocalIdentity marker = markerFor("createsExpectedContext");
        SecurityContext context = factory.createSecurityContext(marker);

        assertThat(context).isNotNull();
        Authentication authentication = context.getAuthentication();
        assertThat(authentication).isNotNull();
        assertThat(authentication.isAuthenticated()).isTrue();
        assertThat(authentication.getPrincipal()).isInstanceOf(TenantPrincipal.class);
        assertThat(authentication.getCredentials()).isNull();

        TenantPrincipal principal = (TenantPrincipal) authentication.getPrincipal();
        assertThat(principal.userId()).isEqualTo("u-42");
        assertThat(principal.username()).isEqualTo("alice");
        assertThat(principal.tenantId()).isEqualTo("tenant-a");
        assertThat(authentication.getName()).isEqualTo("alice");

        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("invoice:read", "invoice:issue");

        verify(identityCatalog).find("alice", "tenant-a");
    }

    private WithLocalIdentity markerFor(String methodName) throws Exception {
        Method method = getClass().getDeclaredMethod(methodName);
        return method.getAnnotation(WithLocalIdentity.class);
    }
}
```

The test method reads its own annotation via reflection and passes it to the factory. Since this class uses only `MockitoExtension`, `@WithLocalIdentity` is not automatically processed by Spring Security Test's listener; it serves as input data for the direct unit test. This tests the factory independently of the test lifecycle.

The `containsExactly` assertion is intentional: beyond confirming expected permissions, it catches excess permissions. If you only used `contains("invoice:read")`, a fixture could accidentally grant `invoice:delete` and the test would still pass.

### 5.1. Testing a Missing Fixture

```java
@Test
@WithLocalIdentity(username = "ghost", tenantId = "tenant-a")
void missingIdentityFailsDuringSetup() throws Exception {
    when(identityCatalog.find("ghost", "tenant-a"))
            .thenReturn(Optional.empty());

    WithLocalIdentity marker = markerFor("missingIdentityFailsDuringSetup");

    assertThatThrownBy(() -> factory.createSecurityContext(marker))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("ghost")
            .hasMessageContaining("tenant-a");

    verify(identityCatalog).find("ghost", "tenant-a");
}
```

This case confirms a missing fixture makes the factory fail during setup. Never turn this error into a controller `403`: there is no valid authentication yet for the request to reach policy. A `403` test needs an existing fixture and a successfully created authentication that lacks permission or has the wrong tenant.

### 5.2. Testing That Every Call Creates New Objects

```java
@Test
@WithLocalIdentity(username = "alice", tenantId = "tenant-a")
void everyInvocationCreatesIndependentObjects() throws Exception {
    TestIdentity identity = new TestIdentity(
            "u-42", "alice", "tenant-a",
            List.of(new SimpleGrantedAuthority("invoice:read")));
    when(identityCatalog.find("alice", "tenant-a"))
            .thenReturn(Optional.of(identity));

    WithLocalIdentity marker = markerFor("everyInvocationCreatesIndependentObjects");
    SecurityContext first = factory.createSecurityContext(marker);
    SecurityContext second = factory.createSecurityContext(marker);

    assertThat(first).isNotSameAs(second);
    assertThat(first.getAuthentication()).isNotSameAs(second.getAuthentication());
    assertThat(first.getAuthentication().getPrincipal())
            .isNotSameAs(second.getAuthentication().getPrincipal());
    verify(identityCatalog, times(2)).find("alice", "tenant-a");
}
```

A factory may reuse immutable fixtures, but it must never reuse `SecurityContext`, `Authentication`, or mutable principals across calls. This test guards that boundary.

## 6. Integration Test Verifying Spring Security Test Calls the Factory

A direct unit test does not verify that the listener instantiates the factory and injects beans properly. We need at least one small integration test running in the Spring Test context using `@WithLocalIdentity` on the method itself.

Example test configuration supplying an in-memory catalog:

```java
package com.example.security;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@TestConfiguration
public class IdentityFactoryTestConfiguration {

    private record Key(String username, String tenantId) {
    }

    @Bean
    TestIdentityCatalog testIdentityCatalog() {
        Map<Key, TestIdentity> identities = Map.of(
                new Key("alice", "tenant-a"),
                new TestIdentity("u-42", "alice", "tenant-a", List.of(
                        new SimpleGrantedAuthority("invoice:read"))),
                new Key("carol", "tenant-a"),
                new TestIdentity("u-91", "carol", "tenant-a", List.of()));

        return (username, tenantId) -> Optional.ofNullable(
                identities.get(new Key(username, tenantId)));
    }
}
```

Test verifying the listener and dependency injection:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(IdentityFactoryTestConfiguration.class)
class LocalIdentityFactoryIntegrationTests {

    @Test
    @WithLocalIdentity(username = "alice", tenantId = "tenant-a")
    void listenerInstallsFactoryResult() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication).isNotNull();
        assertThat(authentication.getPrincipal()).isInstanceOf(TenantPrincipal.class);
        TenantPrincipal principal = (TenantPrincipal) authentication.getPrincipal();
        assertThat(principal.userId()).isEqualTo("u-42");
        assertThat(principal.tenantId()).isEqualTo("tenant-a");
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("invoice:read");
    }

    @Test
    void contextIsNotCarriedIntoAnotherTestMethod() {
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
    }
}
```

This test uses `@SpringBootTest` to activate Spring Test integration and `WithSecurityContextTestExecutionListener`. The catalog bean is imported; the listener instantiates the factory, injects the bean, calls `createSecurityContext`, and installs the result before the test body. The second method verifies that the previous test's authentication does not leak into another test method; it is order-independent because each method is set up and cleaned up separately by the listener.

If the application has multiple `TestIdentityCatalog` beans, specify `@Primary` or an appropriate `@Qualifier` in the test context. When using `@WebMvcTest`, remember to import the test configuration because the slice may not load this bean.

## 7. Testing Allowed and Denied Requests

Once the factory contract is verified, use `MockMvc` to confirm the factory-created authentication works with real policy. Assume the endpoint requires `invoice:read` and a matching tenant on the principal, with method security and the security filter chain enabled.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(IdentityFactoryTestConfiguration.class)
class InvoiceFactoryAuthorizationTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithLocalIdentity(username = "alice", tenantId = "tenant-a")
    void validIdentityCanReadOwnTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }

    @Test
    @WithLocalIdentity(username = "alice", tenantId = "tenant-a")
    void validIdentityCannotReadAnotherTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-b/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithLocalIdentity(username = "carol", tenantId = "tenant-a")
    void existingIdentityWithoutPermissionIsDenied() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }
}
```

The first two requests use the same valid identity with different requested tenants. The first case proves the fixture passes policy; the second proves policy enforces scope. The third uses `carol`, an existing fixture with no authorities, so the request is authenticated yet denied by policy with `403`.

For anonymous requests, omit `@WithLocalIdentity`; the status is typically `401` with an HTTP Basic/Bearer entry point, though it can be a redirect with form login. Set expectations according to your application's real configuration.

## 8. Common Errors When Testing Factories

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `NullPointerException` on catalog | Factory was instantiated manually with `new`, or Mockito did not inject mock | Use `@InjectMocks` in unit tests or Spring listener integration |
| Unit test passes but annotation integration fails | Factory is not autowired by Spring or test context lacks bean | Check `@SpringBootTest`, `@Import`, `@WithSecurityContext`, and default listeners |
| Request returns `403` despite supposedly valid fixture | Wrong principal, tenant, authority, or method security | Assert factory output first; then inspect policy and filter chain |
| Request returns `200` when permission is missing | Fixture over-grants permissions or policy is not enabled | Use exact authority assertions and check `@EnableMethodSecurity` |
| Fixture does not exist yet test expects `403` | Factory fails before the request executes | Use an existing fixture lacking permissions to test `403` |
| Right principal yet controller fails to cast | Factory builds the wrong authentication/principal subtype | Assert the classes of `Authentication` and `getPrincipal()` |
| Next test sees previous test's authentication | Context was cached/shared or cleanup was bypassed | Create a fresh context and keep `WithSecurityContextTestExecutionListener` |
| Test fails only when running full suite | Static fixture was mutated or test depends on order | Use immutable fixtures, fresh contexts, and remove shared mutable state |

An effective debugging order is: (1) check what the factory returns, (2) check whether the listener installs it into the context, (3) check whether the request passes through the filter chain, and (4) check whether the policy evaluates the authority and tenant properly. This sequence isolates faults without adding ad-hoc logs or guessing at policy edits.

## 9. Factories for JWT/OAuth2/OIDC Also Need Dedicated Contract Tests

If a factory constructs `JwtAuthenticationToken`, `OAuth2AuthenticationToken`, or a custom subtype, unit tests must check that exact type and its data:

| Authentication type | Assertions to include |
| --- | --- |
| `JwtAuthenticationToken` | Token type, subject, claims such as `tenant_id`, mapped authorities |
| `OAuth2AuthenticationToken` | `OAuth2User` principal, registration ID, authorities |
| OIDC login | `OidcUser` principal, subject, ID token claims, and authorities |
| Custom domain token | Concrete subtype, domain principal, authorities, and authenticated flag |

A mock JWT created inside a factory does not check signatures, issuer, audience, or access token expiration. If the goal is testing JWT-to-authorities conversion, test the converter separately; if the goal is verifying real tokens, send a bearer token through the Resource Server decoder/validator in an integration test. Do not let a factory call an authorization server for tokens merely to set up a policy test context.

## 10. Reactive and `WebTestClient`

In WebFlux, `SecurityContext` travels via the Reactor Context. Unit tests for a factory can still invoke `createSecurityContext(...)` directly and inspect the returned object; reactive integration tests need to confirm the context appears in the pipeline via reactive mechanisms.

When testing endpoints, `WebTestClient` can accept authentication per request:

```java
Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("u-42", "alice", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("invoice:read")));

webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This example assumes a matching Reactive route and policy; statically import `SecurityMockServerConfigurers.mockAuthentication`. When testing reactive method security with `@WithSecurityContext`, integrate `ReactorContextTestExecutionListener`. Do not assert ThreadLocal `SecurityContextHolder` alone and assume authentication propagated into a reactive request.

## 11. Practice Exercise

Complete the test suite for `LocalIdentityFactory`:

1. Unit test the `alice` identity in `tenant-a`, asserting the exact principal and `invoice:read`.
2. Unit test a missing fixture; confirm the factory throws a setup error naming the username and tenant.
3. Unit test calling the factory twice; confirm the context, authentication, and principal are distinct instances.
4. Integration test with `@WithLocalIdentity` to verify the Spring listener injects the catalog and installs the context.
5. Verify the next test method does not inherit the old authentication.
6. Test the endpoint allowing the matching tenant and denying another tenant via `MockMvc`.
7. Add an existing fixture lacking permission to distinguish `403` from a fixture failure.
8. If the application uses JWT or OIDC, write matching assertions for subtype, claims, and authorities; keep real signature/token checks in a separate authentication integration test.

### Self-Assessment Questions

- Why should you test `WithSecurityContextFactory` directly before debugging an HTTP test returning `403`?
- What bug does `containsExactly` on authorities catch that `contains` might miss?
- Why should a missing-user fixture cause a setup failure instead of returning `403`?
- Does directly unit testing a factory prove Spring injected its beans and the listener installed the context?
- What additional test is needed to prove `WithSecurityContextTestExecutionListener` works?
- When a factory creates `JwtAuthenticationToken`, what parts still need separate testing to verify real JWT signatures?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)

Testing the factory itself ensures mocked identities faithfully represent the user, tenant, authentication type, and authority set expected by the application. Combining unit tests for the factory with integration tests for the listener and request tests for policies cleanly separates fixture bugs, context setup bugs, and authorization bugs—making both allowed and denied results meaningful.
