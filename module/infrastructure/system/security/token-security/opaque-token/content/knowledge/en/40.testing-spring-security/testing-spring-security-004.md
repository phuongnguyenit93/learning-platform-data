# TestSecurityContext

When writing Spring Security tests, developers need to control **who is being authenticated**, **what type the Authentication has**, **what information the principal contains**, **what the GrantedAuthorities look like**, and **when the SecurityContext is created/cleared**. These questions are especially important when an API uses **opaque access tokens**: after successful introspection, Spring Security Resource Server typically creates `BearerTokenAuthentication` with principal `OAuth2AuthenticatedPrincipal` and authorities such as `SCOPE_orders:read`. A test using fake user/password does not necessarily simulate this principal type.

The **“TestSecurityContext”** lesson belongs to the **“Testing Spring Security”** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module scope covers OAuth 2.0 opaque access tokens, distinguishing them from JWT, how a Resource Server verifies tokens via introspection, checking scope, audience, expiration, revocation, caching, and fault tolerance. This lesson explains how to **safely create reusable SecurityContexts in tests**, while distinguishing **unit/method authorization tests** from **HTTP authentication/integration tests** with real introspection.

> **Naming distinction:** “TestSecurityContext” is a **topic about SecurityContext used in testing**, not a single standard class literally named `TestSecurityContext` in Spring Security 6.5. The actual APIs to grasp are `SecurityContext`, `SecurityContextHolder`, `TestSecurityContextHolder`, `@WithSecurityContext`, `WithSecurityContextFactory`, and `WithSecurityContextTestExecutionListener`. Specifically, creating a fake context **does not prove** an opaque access token was verified by the AS.

**Illustrative versions:** Java 17, JUnit Jupiter 5, Spring Boot 3.x, and Spring Security 6.5 Servlet stack. When using Spring Security 7/Boot 4 or WebFlux, consult the corresponding docs/BOM; `ReactiveSecurityContextHolder` and reactive test APIs have their own context mechanisms. All tokens, user IDs, audiences, and tenants in the lesson are **test fixtures**, using no real credentials.

## 1. What information does `SecurityContext` store?

`SecurityContext` is a small interface with `getAuthentication()` and `setAuthentication(Authentication)`. `Authentication` expresses the principal, credentials, authorities, and authenticated state.

```mermaid
flowchart LR
    A[SecurityContextHolder] --> B[SecurityContext]
    B --> C[Authentication]
    C --> D[Principal]
    C --> E[GrantedAuthorities]
    C --> F[Credentials / Details]
    D --> G[OAuth2AuthenticatedPrincipal]
    E --> H[SCOPE_orders:read]
    C --> I[BearerTokenAuthentication]
```

In an RS using opaque tokens, the typical production flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant H as SecurityContextHolder
    participant S as Protected Service
    C->>F: Authorization: Bearer AT1
    F->>P: Authentication request
    P->>A: Introspection via OpaqueTokenIntrospector
    A-->>P: active=true, scope, aud, exp
    P-->>F: BearerTokenAuthentication
    F->>H: Set authenticated SecurityContext
    F->>S: Execute authorized request
    S->>H: Read current Authentication
```

In tests, we can **replace the front of the flow with a controlled fake SecurityContext** to test authorization logic. Yet when verifying Bearer headers, HTTP introspection, revocation, expiry, or AS errors, **you cannot replace everything with a fake context and declare authentication safe**.

### 1.1. Four components to distinguish

| Concept | Interface/class | Role |
|---|---|---|
| `SecurityContext` | `org.springframework.security.core.context.SecurityContext` | Holds the current `Authentication` |
| `SecurityContextHolder` | `org.springframework.security.core.context.SecurityContextHolder` | Accesses context in servlet execution flow; defaults to ThreadLocal |
| `TestSecurityContextHolder` | `org.springframework.security.test.context.TestSecurityContextHolder` | Manages test context and coordinates with MockMvc post-processors |
| `WithSecurityContextTestExecutionListener` | `org.springframework.security.test.context.support.WithSecurityContextTestExecutionListener` | Creates/clears context from test annotations |

`TestSecurityContextHolder` is **test-only**, belonging to `spring-security-test`. Do not import it into production runtime or treat a test helper as an authentication provider.

### 1.2. Authentication does not equal authorization

`Authentication.isAuthenticated() == true` only indicates the Authentication object is marked authenticated in the current model. An endpoint must still check **scope, audience, tenant, owner, and business permissions**. In tests, `authenticated=true` may have been **created by us**; it is not evidence the AS saw the token and returned `active:true`.

## 2. Diagram of test categories and where TestSecurityContext fits

| Goal | Convenient tool | Calls AS? |
|---|---|---|
| Unit test domain authorization | `SecurityContextHolder` with manually created context | No |
| Method security `@PreAuthorize` | `@WithMockUser` / custom `@WithSecurityContext` | No |
| Controller reading opaque principal | `MockMvc.with(opaqueToken())` | Usually not |
| Inspecting context of a MockMvc request | `with(testSecurityContext())` / `with(securityContext(...))` | Does not call AS on its own |
| Testing bearer extraction + provider/filter | Real HTTP `Authorization: Bearer` + HTTP AS stub | Sends introspection request to stub |
| Testing AS token lifetime/revocation | AS/token-store contract/integration tests | Tests real/test AS |
| Testing network requests to a running server | HTTP client + test Bearer | Yes if server configures introspection |

**Rule:** “Mock context” means **the test starts in an already-authenticated state**. “Introspection integration” means **the test forces the system to verify a bearer token itself**. Both are necessary, yet do not replace each other.

## 3. Installing the `spring-security-test` dependency

Gradle Groovy DSL example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

With Maven:

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

In a Spring Boot project, let the **BOM manage the version** of `spring-security-test` matching runtime Spring Security. Do not mix different Spring Security major/minor versions merely for a new test helper.

### 3.1. A test does not need to mint a real access token

When testing `@PreAuthorize("hasAuthority('SCOPE_orders:read')")`, creating an OAuth grant, token store, or test AS server is unnecessary. A **fake verified principal** with the right type/authorities suffices to prove the service's authorization expression. Conversely, tests for expired/revoked tokens must go through the **AS/real introspection path** or an independently tested validator.

## 4. `SecurityContext` lifecycle in tests

`WithSecurityContextTestExecutionListener` reads `@WithMockUser`/`@WithUserDetails`/custom `@WithSecurityContext` on the test method or class:

```mermaid
sequenceDiagram
    autonumber
    participant J as JUnit Test Lifecycle
    participant L as WithSecurityContextTestExecutionListener
    participant T as TestSecurityContextHolder
    participant H as SecurityContextHolder
    J->>L: beforeTestMethod
    L->>T: Set context from annotation factory
    T->>H: Set same context
    J->>J: @BeforeEach and test method
    J->>L: afterTestMethod
    L->>T: clearContext
    T->>H: clearContext
```

By default, the listener creates the context at `beforeTestMethod`, i.e., **before JUnit `@BeforeEach`**. It can be changed to `TEST_EXECUTION` to create it **after `@BeforeEach` yet before the test method**. After the test, the listener cleans up both the test holder and regular holder.

### 4.1. Why does cleanup matter?

`SecurityContextHolder` is bound to threads by default. JUnit worker threads, executor threads, and web filters may reuse threads; an uncleared context can **leak principals between tests**:

```text
Test A: SecurityContext = user with SCOPE_payments:refund
Test B: expected anonymous
Bug: Test A forgot clearContext()
Test B sees an old privileged Authentication
```

Test B may PASS falsely (false positive) or only FAIL when CI runs in a different order. **Test isolation** is an invariant, not “tidying up for aesthetics”.

### 4.2. ThreadLocal does not automatically propagate to all threads

If a service runs `@Async`, `CompletableFuture`, an executor, or a Reactor publisher, the test thread's context is not present by default on other execution threads. **Do not use synchronous-only tests to conclude async production paths have a principal**. When testing concurrency, define explicit propagation and cleanup policies.

## 5. `@WithMockUser`: the shortest way to test basic permissions

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

class SimpleAuthorizationExample {

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void anAuthenticatedUserCanInvokeProtectedMethod() {
        // Test body runs with a mock UsernamePasswordAuthenticationToken.
    }
}
```

This is an annotation syntax example; **for it to take effect it requires Spring TestContext integration** (`@SpringBootTest`, `@ExtendWith(SpringExtension.class)` with `@ContextConfiguration`, or a properly configured test slice) and the Spring Security test listener. A plain JUnit POJO class without Spring TestContext **does not automatically run the listener**.

### 5.1. `roles` and `authorities` are not identical

```java
@WithMockUser(username = "alice", roles = "ADMIN")
// => authority "ROLE_ADMIN"

@WithMockUser(username = "alice", authorities = "SCOPE_orders:read")
// => authority "SCOPE_orders:read" (không tự thêm ROLE_)
```

For an OAuth 2.0 Resource Server, scopes are typically mapped to `SCOPE_...`. To test `hasAuthority("SCOPE_orders:read")`, use `authorities` instead of `roles`. `roles="orders:read"` creates `ROLE_orders:read` and **will not satisfy** the scope policy.

### 5.2. `@WithMockUser` does not simulate an opaque principal

Per Spring Security, `@WithMockUser` creates a `UsernamePasswordAuthenticationToken` with Spring `UserDetails`; it does not automatically create `BearerTokenAuthentication`, `OAuth2AuthenticatedPrincipal`, or `aud`/`exp`/`tenant_id` token attributes. If a controller/service casts to `BearerTokenAuthentication` or reads OAuth-specific attributes, a test with the wrong type can falsely PASS or throw ClassCastException. Use custom `@WithSecurityContext` or `opaqueToken()` as appropriate.

## 6. `@WithAnonymousUser` and tests without Authentication

Two distinct cases:

1. `@WithAnonymousUser` creates an **anonymous Authentication** for the test method.
2. No authentication context (`getAuthentication() == null`) is the case where no Authentication has been set on the test thread.

In the servlet HTTP filter chain, `AnonymousAuthenticationFilter` may create an anonymous token for the request. Therefore **do not expect `getAuthentication() == null` inside a controller for an anonymous request**, unless the filter chain is configured differently.

```java
@Test
@WithAnonymousUser
void anonymousCannotAccessProtectedMethod() {
    // Assert AccessDeniedException or the configured method-security
    // exception contract. Do not assert an OAuth introspection call.
}
```

### 6.1. 401 and 403 outcomes require the right layer

In HTTP:

- **401** usually corresponds to unauthenticated/invalid bearer credentials.
- **403** usually corresponds to an authenticated principal missing scope/permission.

In a **method-security unit test**, the framework may throw exceptions (`AuthenticationCredentialsNotFoundException`, `AccessDeniedException`) instead of returning HTTP statuses. HTTP statuses only appear when MVC/filter/error translation is present. Test both without mixing expected results.

## 7. `@WithUserDetails`: when the principal is a real UserDetails

`@WithUserDetails` loads a user via a registered `UserDetailsService`:

```java
@Test
@WithUserDetails(value = "alice", userDetailsServiceBeanName = "users")
void methodSecuredWithUserDetailsPrincipal() {
    // Principal được load từ bean "users" theo test context.
}
```

Unlike `@WithMockUser`, user `alice` **must exist in the test UserDetailsService**. This tool is useful for traditional login/custom `UserDetails` apps, yet **should not be used in place of opaque-token introspection** when the real app receives `BearerTokenAuthentication`. An opaque RS might have **no UserDetailsService at all**; forcing a fake bean just to test makes the model unrealistic.

## 8. `TestSecurityContextHolder`: why is there a dedicated holder for tests?

`org.springframework.security.test.context.TestSecurityContextHolder` provides static methods:

| Method | Effect |
|---|---|
| `getContext()` | Retrieves context from the test holder |
| `setContext(SecurityContext)` | Sets context on both the test holder and standard holder |
| `setAuthentication(Authentication)` | Creates a context holding authentication and sets it on both |
| `clearContext()` | Clears context in **both** the test holder and standard holder |

In MockMvc, security filters may **re-read context from SecurityContextRepository/request** and clear `SecurityContextHolder` at the end of the request. Hence **merely** calling `SecurityContextHolder.setContext(...)` on the test thread does not guarantee the request uses that context. `TestSecurityContextHolder` together with the `testSecurityContext()` request post-processor is the bridge supported by Spring Security test.

### 8.1. Manual testing with `setAuthentication`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.TestSecurityContextHolder;

class TestSecurityContextHolderExample {

    @AfterEach
    void cleanup() {
        TestSecurityContextHolder.clearContext();
    }

    @Test
    void createsAndClearsTestAuthentication() {
        var authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "alice",
                "TEST_ONLY_NO_REAL_PASSWORD",
                java.util.List.of());

        TestSecurityContextHolder.setAuthentication(authentication);

        assertEquals("alice",
            TestSecurityContextHolder.getContext()
                .getAuthentication().getName());
        assertEquals("alice",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());

        TestSecurityContextHolder.clearContext();
        assertNull(SecurityContextHolder.getContext().getAuthentication());
    }
}
```

**Purpose:** Tests the test holder lifecycle; it **does not** test that user `alice` was verified by a real authentication provider. Do not store production passwords/tokens in the test context.

### 8.2. Why create a new context?

Do not reuse a shared mutable `SecurityContext` across multiple tests. Safer approach:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(testAuthentication);
TestSecurityContextHolder.setContext(context);
```

Doing so gives tests independent contexts, preventing modifications to `Authentication` in a shared context from exposing new state to other threads/tests.

## 9. `@WithSecurityContext`: creating a custom annotation to simulate an opaque principal

In Spring Security Test, `@WithSecurityContext` is a **meta-annotation** used to define new testing annotations. It points to `WithSecurityContextFactory<A>`, a factory creating a properly typed `SecurityContext` for tests.

### 9.1. Context creation flow using a custom annotation

```mermaid
sequenceDiagram
    autonumber
    participant J as JUnit / Spring Test
    participant L as WithSecurityContextTestExecutionListener
    participant F as WithMockOpaqueTokenFactory
    participant H as TestSecurityContextHolder
    participant S as Secured Service
    J->>L: Find @WithMockOpaqueToken
    L->>F: createSecurityContext(annotation)
    F-->>L: SecurityContext with BearerTokenAuthentication
    L->>H: Set test context
    J->>S: Invoke proxied @PreAuthorize method
    S-->>J: Authorized or AccessDeniedException
    J->>L: afterTestMethod
    L->>H: clear
```

### 9.2. Writing the `@WithMockOpaqueToken` annotation

Place in the **test source set** (`src/test/java`), not in production code:

```java
package com.example.orders.testsecurity;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithMockOpaqueTokenFactory.class)
public @interface WithMockOpaqueToken {
    String subject() default "customer-123";
    String tenant() default "tenant-blue";
    String audience() default "https://api.example.test/orders";
    String[] scopes() default {"orders:read"};
}
```

**These fields are test-owned fixture inputs.** They do not prove the AS issued the token or that membership/grants were verified. Keep this annotation separate from security/production configuration so test identities never enter runtime.

### 9.3. Factory returning the properly typed `BearerTokenAuthentication`

```java
package com.example.orders.testsecurity;

import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithMockOpaqueTokenFactory
        implements WithSecurityContextFactory<WithMockOpaqueToken> {

    @Override
    public SecurityContext createSecurityContext(
            WithMockOpaqueToken annotation) {

        Set<String> scopes = Set.copyOf(Arrays.asList(annotation.scopes()));
        List<GrantedAuthority> authorities = scopes.stream()
            .map(scope -> (GrantedAuthority)
                new SimpleGrantedAuthority("SCOPE_" + scope))
            .toList();

        var attributes = Map.<String, Object>of(
            "sub", annotation.subject(),
            "tenant_id", annotation.tenant(),
            "aud", List.of(annotation.audience()),
            "scope", String.join(" ", scopes)
        );

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            annotation.subject(), attributes, authorities);

        var token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "DUMMY_TEST_ONLY_NOT_AS_ISSUED",
            Instant.parse("2030-01-01T00:00:00Z"),
            Instant.parse("2030-01-01T00:05:00Z"),
            scopes);

        Authentication authentication =
            new BearerTokenAuthentication(principal, token, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

With JDK 17, `Stream.toList()` is available. `Set.copyOf` eliminates duplicate scopes; **if a test needs to detect duplicate/invalid scopes, write a separate validation test for the production mapper**. Token `DUMMY_TEST_ONLY_NOT_AS_ISSUED` is not issued by an AS and timestamps merely construct the object. **Do not use the factory to test expiration/`active:false`** since manually creating Authentication bypasses the AS.

### 9.4. Key differences from `@WithMockUser`

| Property | `@WithMockUser` | Custom `@WithMockOpaqueToken` |
|---|---|---|
| `Authentication` class | `UsernamePasswordAuthenticationToken` | `BearerTokenAuthentication` |
| Principal | Spring `User` | `OAuth2AuthenticatedPrincipal` |
| Scopes | Authorities can be set manually | Mapped to `SCOPE_...` |
| `aud` / `tenant_id` attributes | Absent by default | Present per fixture |
| AS introspection | No | No |
| Purpose | General role-based/method auth | Method/domain policies expecting opaque principal |

**Creating the right principal type brings tests closer to runtime yet does not make them end-to-end.**

## 10. Testing method security with `@WithMockOpaqueToken`

Example service:

```java
package com.example.orders.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrdersAccessService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String readSummary() {
        return "orders-visible";
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public String submitOrder() {
        return "order-created";
    }
}
```

Test using Spring TestContext and the **proxied service bean**:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.example.orders.service.OrdersAccessService;
import com.example.orders.testsecurity.WithMockOpaqueToken;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;

@SpringBootTest
class OrdersMethodSecurityTest {

    @Autowired OrdersAccessService orders;

    @Test
    @WithMockOpaqueToken(scopes = {"orders:read"})
    void readerCanRead() {
        assertEquals("orders-visible", orders.readSummary());
    }

    @Test
    @WithMockOpaqueToken(scopes = {"orders:read"})
    void readerCannotWrite() {
        assertThrows(AccessDeniedException.class, orders::submitOrder);
    }

    @Test
    @WithMockOpaqueToken(scopes = {"orders:write"})
    void writerCanSubmit() {
        assertEquals("order-created", orders.submitOrder());
    }
}
```

**Condition for the example to run:** The application enables `@EnableMethodSecurity` (or equivalent configuration), scans `OrdersAccessService`, and Spring TestContext has Spring Security test listeners active. Calling `new OrdersAccessService().submitOrder()` directly instead of the injected proxied bean may mean `@PreAuthorize` **is not applied**; such a PASS test is a **dangerous false positive**.

### 10.1. Do not test “right scope” while omitting wrong audience

The service above only checks `SCOPE_orders:read/write`. If production has audience/tenant guards in introspection and controllers, they **do not run automatically** in the method security test above. Separate tests are required:

- `aud=payments`, `scope=orders:read` → RS rejects via audience guard.
- `tenant=red` while requested tenant=blue → domain authorization rejects.
- Right `sub` yet does not own order → object access denied.

`@WithMockOpaqueToken` is a tool for **the policy layers invoked in the test**, not guaranteeing other layers appear automatically.

## 11. `setupBefore` lifecycle: before `@BeforeEach` or before the test method?

`@WithMockUser` and `@WithSecurityContext` annotations support `setupBefore`:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void userContextAppearsAfterBeforeEach() {
    // Context được setup sau @BeforeEach, trước test method.
}
```

| Mode | When context is created | Useful when |
|---|---|---|
| `TEST_METHOD` (default) | Listener `beforeTestMethod`, before `@BeforeEach` | Setup method also needs the test principal |
| `TEST_EXECUTION` | Listener `beforeTestExecution`, after `@BeforeEach` | Want setup to run anonymous/without annotation context |

### 11.1. Custom annotation forwarding `setupBefore`

If you need to choose timing on `@WithMockOpaqueToken`, an attribute can be added using Spring's alias mapping:

```java
import org.springframework.core.annotation.AliasFor;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithSecurityContext;

// Inside @WithMockOpaqueToken annotation:
@AliasFor(annotation = WithSecurityContext.class,
          attribute = "setupBefore")
TestExecutionEvent setupBefore() default TestExecutionEvent.TEST_METHOD;
```

The snippet above is an **addition inside the annotation in section 9**, not a standalone method declaration at top-level Java class scope. For tests needing only the default lifecycle, **no alias is needed**.

### 11.2. Test context setup does not mean AS setup

`TEST_EXECUTION` only changes when the test listener places the principal into `SecurityContextHolder`. It **does not alter** AS token lifetime, does not call introspection, and does not make Spring Security filters check `exp` automatically.

## 12. JUnit 5 and clearing context between tests

When using Spring Security Test annotations properly, `WithSecurityContextTestExecutionListener` clears after each method. For code manually calling `TestSecurityContextHolder.setContext(...)` or `SecurityContextHolder.setContext(...)`, explicit cleanup is recommended:

```java
@AfterEach
void clearTestSecurityState() {
    TestSecurityContextHolder.clearContext();
    // Nếu test code dùng custom thread-local tenant context,
    // phải clear context riêng đó nữa.
}
```

**Do not use `SecurityContextHolder.setStrategyName(MODE_INHERITABLETHREADLOCAL)` to “fix” test concurrency without review**: this strategy can affect other tests and is not a general solution for thread pools/reactive flows.

### 12.1. Avoid shared global/static context fixtures

Wrong:

```java
static final SecurityContext SHARED_CONTEXT =
    SecurityContextHolder.createEmptyContext();

// Mỗi test mutate SHARED_CONTEXT.setAuthentication(...).
```

Right: each test/factory creates a **new empty SecurityContext** and a new Authentication. Do not reuse a mutable SecurityContext across class-level fixtures whose tests run in parallel.

### 12.2. `@BeforeEach` reading context may not behave as expected

If a method has `@WithMockUser(setupBefore=TEST_EXECUTION)`, `@BeforeEach` runs **before the annotation context is attached**. Tests should assert the exact lifecycle in use, rather than relying on accidental ordering or class-level annotations overridden at method level.

## 13. `TestSecurityContextHolder` and a MockMvc request

When testing controllers with `MockMvc`, context on the **test thread** does not always equal context during **request processing**. `SecurityMockMvcRequestPostProcessors.testSecurityContext()` uses `TestSecurityContextHolder` to pass the test context into the request.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.testSecurityContext;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong test đã có @WithMockOpaqueToken và @Autowired MockMvc:
mvc.perform(get("/api/orders/me").with(testSecurityContext()))
   .andExpect(status().isOk());
```

Spring Security test integration with MockMvc is **mandatory**. With manual setup:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

MockMvc mvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

With Spring Boot `@SpringBootTest @AutoConfigureMockMvc`, MockMvc is normally configured with the filter chain already; verify the actual setup. With `MockMvcBuilders.standaloneSetup(...)`, filter/security integration **does not appear automatically**.

### 13.1. Why isn't `SecurityContextHolder.setContext(...)` alone enough?

In the web filter chain, context may be reinitialized from `SecurityContextRepository`; after the request, filters may clear the holder. `TestSecurityContextHolder` preserves the test context across multiple MockMvc requests when used with the proper post-processor, whereas `SecurityContextHolder` may already have been cleared by the request filter.

### 13.2. Two requests sharing one annotation

```java
@Test
@WithMockOpaqueToken(scopes = {"orders:read"})
void twoRequestsCanUseTheConfiguredTestIdentity() throws Exception {
    mvc.perform(get("/api/orders/me").with(testSecurityContext()))
       .andExpect(status().isOk());

    mvc.perform(get("/api/orders/me").with(testSecurityContext()))
       .andExpect(status().isOk());
}
```

**Assumption:** Controller `/api/orders/me` exists and returns 200 for the principal fixture. The test uses a **fake preauthenticated context** for two requests; it does not prove bearer extraction, introspection caching, refresh tokens, or stateless session behavior.

## 14. `with(securityContext(...))` for per-request isolated contexts

If two requests need to run with different identities in the same test, an explicit context can be passed:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.securityContext;

SecurityContext alice = SecurityContextHolder.createEmptyContext();
alice.setAuthentication(aliceAuthentication);

SecurityContext bob = SecurityContextHolder.createEmptyContext();
bob.setAuthentication(bobAuthentication);

mvc.perform(get("/api/orders/me").with(securityContext(alice)))
   .andExpect(status().isOk());

mvc.perform(get("/api/orders/me").with(securityContext(bob)))
   .andExpect(status().isOk());
```

**`aliceAuthentication` and `bobAuthentication` must be built from test-only fixtures** and have types/authorities matching the controller. Setting context per request is better than mutating a global ThreadLocal repeatedly and guessing which user the filter will see.

### 14.1. `authentication(authentication)` is simpler when only Authentication is needed

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;

mvc.perform(get("/api/orders/me")
    .with(authentication(testBearerAuthentication)));
```

`authentication(...)` lets tests use an explicit Authentication object without manually creating a SecurityContext. Yet it also **bypasses real authentication**, so use it only for authorization tests.

### 14.2. Do not mix `with(user(...))` and opaque token

`with(user("alice"))` simulates a `UsernamePasswordAuthenticationToken`, whereas `with(opaqueToken())` simulates `BearerTokenAuthentication`. If the controller takes `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` or `BearerTokenAuthentication`, use the latter or custom `securityContext(...)` matching runtime types.

## 15. `with(opaqueToken())`: concise choice for controller tests

Spring Security provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mvc.perform(get("/api/orders/123").with(
        opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))
            .attributes(attrs -> {
                attrs.put("sub", "customer-123");
                attrs.put("aud",
                    java.util.List.of("https://api.example.test/orders"));
                attrs.put("tenant_id", "tenant-blue");
            })))
   .andExpect(status().isOk());
```

For controllers reading `BearerTokenAuthentication` or `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, this request processor matches the **Authentication shape** better than `@WithMockUser`. The controller must exist and the tenant/object policy test fixture must allow it.

### 15.1. What is tested?

- Controller/method security reads the OAuth principal correctly.
- `SCOPE_orders:read` is accepted by route policy.
- `aud`/`tenant_id`/`sub` are used properly by business code **if that logic is actually invoked in the request**.
- DTO does not accidentally expose all of `principal.getAttributes()`.

### 15.2. What is **not** tested?

- Whether the fake token exists in the AS token store.
- Whether the AS returns `active:true` or `active:false`.
- HTTP introspection, TLS, Basic/client credentials.
- Expired/revoked tokens, audience filtering **residing in a custom introspector**.
- Positive cache TTL, invalidation, AS outages.

This is why **paired tests** are needed: one group using `opaqueToken()` for authorization, and one group using **real Bearer headers + AS stub** for authentication.

## 16. `opaqueToken().principal(...)` when principal has a custom shape

If the app uses `user_name` as the principal name instead of `sub`:

```java
import java.util.Map;
import java.util.List;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

var authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_orders:read"));

var principal = new DefaultOAuth2AuthenticatedPrincipal(
    "orders-operator",
    Map.<String, Object>of(
        "user_name", "orders-operator",
        "aud", List.of("https://api.example.test/orders")),
    authorities);

mvc.perform(get("/api/orders/me")
    .with(opaqueToken().principal(principal)))
    .andExpect(status().isOk());
```

Remember that `principal(...)` and `authorities(...)` can affect each other depending on post-processor configuration order; to be sure custom principals and expected authorities are tested, **assert on Authentication in the request** and check the source API version. Do not use fake principals with broader permissions than real AS data.

## 17. Testing tenant-aware method security with a verified-claim fixture

Suppose the API receives an opaque token carrying extension claim `tenant_id=tenant-blue` after introspection. Method policy must ensure the caller has `SCOPE_orders:read` **and** the request targets the matching tenant:

```java
package com.example.orders.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.stereotype.Component;

@Component("tenantOrderPolicy")
public class TenantOrderPolicy {

    public boolean canRead(Authentication authentication,
                           String requestedTenantId) {
        if (!(authentication instanceof BearerTokenAuthentication bearer)
                || !authentication.isAuthenticated()) {
            return false;
        }

        boolean hasReadScope = authentication.getAuthorities().stream()
            .anyMatch(authority ->
                authority.getAuthority().equals("SCOPE_orders:read"));

        Object verifiedTenant = bearer.getTokenAttributes().get("tenant_id");
        return hasReadScope
            && requestedTenantId != null
            && requestedTenantId.equals(verifiedTenant);
    }
}
```

A protected service:

```java
@Service
public class TenantOrdersService {

    @PreAuthorize("@tenantOrderPolicy.canRead(authentication, #tenantId)")
    public String listOrders(String tenantId) {
        return "only-" + tenantId;
    }
}
```

And test:

```java
@SpringBootTest
class TenantOrdersMethodSecurityTest {

    @Autowired TenantOrdersService service;

    @Test
    @WithMockOpaqueToken(
        tenant = "tenant-blue",
        scopes = {"orders:read"})
    void blueTokenCanSelectBlue() {
        assertEquals("only-tenant-blue",
            service.listOrders("tenant-blue"));
    }

    @Test
    @WithMockOpaqueToken(
        tenant = "tenant-blue",
        scopes = {"orders:read"})
    void blueTokenCannotSelectRed() {
        assertThrows(AccessDeniedException.class,
            () -> service.listOrders("tenant-red"));
    }
}
```

In the example, corresponding imports include JUnit assertions/Test, Spring `@Autowired`, `@Service`, `@PreAuthorize`, and `@SpringBootTest` plus the custom annotation. **Condition:** Method security must be enabled in the test ApplicationContext, and services must be called through the Spring AOP proxy.

### 17.1. Reality still requires object-level authorization control

Tenant matching is only the first layer. Order `123` may belong to tenant Blue yet subject `customer-123` is not the owner. Production also needs queries/policies verifying `orderId + tenantId + owner/ACL`. In tests, mocking a principal with `tenant_id=blue` **does not automatically ensure** the database query filters by tenant.

### 17.2. Tests must not treat factory-created claims as verified

`WithMockOpaqueTokenFactory` puts `tenant_id` into the principal **without going through the AS**. Domain policy tests assume upstream verification succeeded; HTTP integration tests must prove the production introspector **only grants principals from AS `active:true` with the right audience/tenant/expiry**.

## 18. Testing Authentication type and principal attributes

A test may satisfy `hasAuthority(...)` yet still have the wrong runtime type, e.g., using `@WithMockUser(authorities="SCOPE_orders:read")`. If the production service expects `BearerTokenAuthentication`, assert its class:

```java
@Test
@WithMockOpaqueToken
void testContextHasBearerTokenAuthentication() {
    var authentication = SecurityContextHolder.getContext()
        .getAuthentication();

    assertInstanceOf(BearerTokenAuthentication.class, authentication);
    var bearer = (BearerTokenAuthentication) authentication;

    assertEquals("customer-123",
        bearer.getTokenAttributes().get("sub"));
    assertEquals("tenant-blue",
        bearer.getTokenAttributes().get("tenant_id"));
    assertTrue(bearer.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("SCOPE_orders:read")));
}
```

This snippet goes inside a test class using the Spring TestContext listener; import JUnit, `SecurityContextHolder`, `BearerTokenAuthentication`, and the annotation fixture accordingly.

### 18.1. `Authentication.getName()` does not replace claim mapping

Some ASs return `sub`, some profiles return `user_name`, and Spring principal names can be customized. If a service needs issuer-qualified identity/tenant, test the **attribute contract and principal name**; do not assume `authentication.getName()` always equals raw `sub`.

### 18.2. Do not stuff raw production bearer tokens into fixtures

`BearerTokenAuthentication` can hold an `OAuth2AccessToken` in `getCredentials()`. If tests contain a real bearer AT, assertion failure logs, `toString()`, or reporters may accidentally expose credentials. Use fake strings like `DUMMY_TEST_ONLY_NOT_AS_ISSUED` and do not snapshot the whole Authentication.

## 19. Negative permission tests: “missing scope” must be denied

Testing only the happy path easily creates false confidence. For Orders:

| Test context | Operation | Expectation |
|---|---|---|
| `SCOPE_orders:read` | GET Orders | Permitted if object policy passes |
| `SCOPE_orders:read` | POST Orders | Denied |
| `SCOPE_orders:write` | POST Orders | May be permitted if policy allows |
| `SCOPE_payments:read` | GET Orders | Denied |
| No authorities | GET Orders | Denied |
| `ROLE_ADMIN` without `SCOPE_orders:read` | GET Orders | Denied if scope is required |
| `SCOPE_orders:read`, tenant Red for Blue object | GET Blue Orders | Denied |
| `SCOPE_orders:read`, Payments audience | Orders API | Denied **when audience guard is actually invoked** |
| `active:false` | Any protected route | Denied in **real introspector/filter test**, not factory |

### 19.1. Test that `roles` does not replace `authorities`

`@WithMockUser(roles="ADMIN")` has `ROLE_ADMIN`. If method policy uses `hasAuthority("SCOPE_orders:write")`, this test **must be denied**. If it passes, check whether method security is disabled, the bean is unproxied, or the route has another `permitAll` rule.

### 19.2. Avoid adding `anyRequest().permitAll()` to make tests pass

A common mistake is failing to load SecurityFilterChain in a test and changing it to `anyRequest().permitAll()` so the controller returns 200. The tests then verify nothing about security. Import the real security configuration or a test configuration **equivalent in rules**, and include assertions for negative cases.

## 20. TestSecurityContext and Spring MVC authorization

A `MockMvc` test suite should have **at least two groups**:

1. **Requests with fake context:** use `opaqueToken()`/`testSecurityContext()` to test route scopes, controller attributes, and domain policies.
2. **Requests without injected context:** use `Authorization: Bearer AT_TEST_*` header and an AS HTTP stub to test the Bearer filter, provider, introspection, and error mapping.

```mermaid
flowchart LR
    T[Test Client]
    T -->|with opaqueToken test post-processor| M[Preauthenticated MockMvc Request]
    M --> A[Authorization and Controller]
    T -->|Authorization Bearer header| F[Real Bearer Filter]
    F --> I[Real Introspector HTTP client]
    I --> AS[Mock AS /introspect]
    AS --> V[Verified or rejected principal]
    V --> A
```

### 20.1. Do not combine fake context and bearer header simultaneously to test the AS

Wrong for the test goal:

```java
mvc.perform(get("/api/orders/123")
    .header("Authorization", "Bearer AT_TEST_EXPIRED")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Such a test can PASS via the **fake context** rather than an expired token being accepted by the AS. To test an expired token, **remove `with(opaqueToken())`**, ensure the request carries a real Bearer header, and verify the AS stub receives `POST /introspect`.

### 20.2. Detecting when the filter chain did not run

Signs:

- Requests without Bearer still reach a protected route controller.
- `@WithMockUser` test PASSes even though SecurityFilterChain is not attached.
- 403/401 lacks `WWW-Authenticate` per contract.
- AS stub receives no requests even though the test sends Bearer AT.

Check `@AutoConfigureMockMvc(addFilters = true)`/Spring Security MockMvc configuration, matcher paths, and that the app loads the right `SecurityFilterChain`. Never rely on a single 200 status to infer the filter worked.

## 21. HTTP introspection integration: Requests carrying a real Bearer

A layered approach is to **fake the AS at the HTTP boundary** using WireMock/MockWebServer while keeping the real **Spring Security provider/filter**:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP/MockMvc Test
    participant F as BearerTokenAuthenticationFilter
    participant I as SpringOpaqueTokenIntrospector
    participant A as Stub Authorization Server
    participant C as Controller
    T->>F: GET /orders + Bearer AT_TEST_VALID
    F->>I: introspect(AT_TEST_VALID)
    I->>A: POST /introspect + RS client credential
    A-->>I: HTTP 200 active=true, aud=orders, scope=orders:read
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>C: BearerTokenAuthentication in SecurityContext
    C-->>T: Authorized response
```

Conversely, with an expired/revoked AT:

```mermaid
sequenceDiagram
    participant T as Test HTTP Client
    participant F as Real Security Filter
    participant I as Introspection Client
    participant A as Stub Authorization Server
    participant C as Protected Controller
    T->>F: Bearer AT_TEST_INACTIVE
    F->>I: introspect
    I->>A: POST /introspect
    A-->>I: HTTP 200 {"active":false}
    I--xF: Authentication failure
    F-->>T: 401 invalid_token
    Note over C: Not invoked
```

**Important:** `TestSecurityContextHolder` does not appear in this authentication path; the test is exercising the **production authentication path**.

### 21.1. Outcomes to assert

- Request carrying Bearer is extracted properly by the filter, without parsing raw opaque AT as JWT.
- Stub AS sees `POST /introspect` with `token=AT_TEST_VALID`.
- RS caller authentication uses the **service's own test credentials**, never using the user token as client credential.
- `active:true` creates the right `BearerTokenAuthentication`/authorities.
- `active:false` creates no principal and does not enter the controller.
- Scope/audience/tenant/expiry guards run if production places them in the introspector/authorization layer.
- No token or introspection client secret in responses/logs.

## 22. Java integration test with mocked `OpaqueTokenIntrospector`: middle layer

When HTTP transport testing is not yet needed, keep the **real filter/provider** while mocking the **`OpaqueTokenIntrospector` bean**. In Spring Framework 6.2+/matching Spring Boot, use `@MockitoBean`; older versions have Spring Boot's `@MockBean` (deprecated in newer versions):

```java
package com.example.orders.security;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersBearerFilterTest {

    @Autowired MockMvc mvc;

    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void headerBearerReachesTheIntrospector() throws Exception {
        var attrs = Map.<String, Object>of(
            "sub", "customer-123",
            "scope", "orders:read",
            "aud", List.of("https://api.example.test/orders"));
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "customer-123",
            attrs,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

        when(introspector.introspect("AT_TEST_VALID"))
            .thenReturn(principal);

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer AT_TEST_VALID"))
            .andExpect(status().isOk());

        verify(introspector).introspect("AT_TEST_VALID");
    }
}
```

**Condition:** Route `GET /api/orders/123` exists and the domain test fixture returns 200. This test proves the **Bearer filter passed the token to the introspector bean and used the principal**; it **does not** prove HTTP AS, TLS, Basic credentials, JSON parser, revocation, expiry, or token store. If the application has a custom introspector decorator, `@MockitoBean` replacing that bean can **bypass the decorator**; use HTTP integration or another wiring test to verify production guards.

### 22.1. Choosing the right test level

| Level | Replaced with fake | Still tested for real |
|---|---|---|
| `@WithMockOpaqueToken` | Entire authentication | Method authorization |
| `with(opaqueToken())` | MockMvc request Authentication | Route/controller/domain policy |
| `@MockitoBean OpaqueTokenIntrospector` | Introspection result | Bearer filter/provider wiring |
| HTTP stub AS | AS server/token store | Outbound introspection HTTP client, parser, filter, AS error handling |
| Test AS deployment | None or token store fixture | AS expiration/revocation and RS E2E interaction |

No single test level is both as cheap as a unit test and proves the entire OAuth authentication system. Keep both **isolated tests** and **mandatory integration paths**.

## 23. `@WithSecurityContext` and AS errors: never equate them

AS errors must be tested through the **real HTTP/introspection path** or the actual introspector:

| AS returns | Meaning | Expectation |
|---|---|---|
| `200 {"active":true}` | Token verified active | Create principal then check aud/scope |
| `200 {"active":false}` | Inactive token / RS caller not permitted to know | Create no Authentication |
| HTTP `401` | RS caller credential error | Fail closed, integration alert |
| HTTP `403` | Caller not allowed to introspect | Fail closed |
| HTTP `429` | AS/caller rate limit | Do not assume token valid/expired |
| HTTP `503`/timeout | Dependency failure | Fail closed; do not serve stale |
| TLS/JSON error | No trusted response | Fail closed |

`@WithMockUser`, custom `@WithSecurityContext`, or `opaqueToken()` **pre-populate Authentication** so they do not reproduce these errors. Using `@WithMockOpaqueToken` expecting HTTP 401 for AS `active:false` is **the wrong layer**.

### 23.1. Outward API status does not automatically match AS status

AS HTTP 401 (wrong RS caller credentials) **does not necessarily** turn into API HTTP 401 invalid token; AS 429 does not force the RS to return API 429 automatically. Spring Security error translation depends on filter/provider/entry point by version/custom code. If the API contract requires a specific status (e.g., 503 when AS is unavailable), test the **actual HTTP response**, not just the decorator's exception.

## 24. Creating SecurityContext manually for plain Java unit tests

In unit tests that do not boot Spring TestContext, context can be created directly:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

class PlainJavaSecurityContextTest {

    @AfterEach
    void clearThreadContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void aUnitUnderTestCanReadContext() {
        var authentication = UsernamePasswordAuthenticationToken
            .authenticated("alice", "TEST_ONLY", List.of());
        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        assertEquals("alice",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());
    }
}
```

**This is a unit test of ThreadLocal-reading logic**, not testing `@PreAuthorize` if the service is not invoked via a Spring proxy. In tests without `WithSecurityContextTestExecutionListener` active, `SecurityContextHolder` must be cleaned up manually; if `TestSecurityContextHolder` is also used, call `TestSecurityContextHolder.clearContext()` to clear both.

### 24.1. Why distinguish the authenticated flag?

A `UsernamePasswordAuthenticationToken` created with the two-argument constructor `(principal, credentials)` is normally in the **unauthenticated** state; factory `UsernamePasswordAuthenticationToken.authenticated(...)` with authorities sets the authenticated state. In tests, choose the exact state to simulate.

```java
var preAuthentication =
    UsernamePasswordAuthenticationToken.unauthenticated(
        "alice", "TEST_ONLY");

var postAuthentication =
    UsernamePasswordAuthenticationToken.authenticated(
        "alice", "TEST_ONLY", List.of());
```

**Do not turn an unauthenticated token into a verified principal by assertion alone.** With production opaque tokens, Authentication must come from the provider after valid introspection.

## 25. SecurityContext is not proof of a token's cryptographic/security validity

With opaque ATs, a fake principal might contain:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1
}
```

In `@WithMockOpaqueToken` tests, `SecurityContext` can still be created as authenticated even if `exp=1` or the token alias does not exist, because the **factory does not call the AS**. Therefore:

- Test classes use fake contexts to verify **authorization logic receiving an already-verified principal**.
- Test custom introspectors separately to verify **AS active/expiry/audience/scope mapping**.
- Test filter chains with **real Bearer header + stub AS** to prove principals are not created from expired/revoked ATs.
- Test the AS token store/evaluator if you own the AS.

**Do not put `@WithMockOpaqueToken` on a test named “expiredTokenIsRejected” and conclude expiration enforcement was tested.**

### 25.1. Distinguish Bearer, DPoP, and mTLS-bound tokens

Creating a fake test `BearerTokenAuthentication` **does not verify DPoP proofs** (`htm`, `htu`, `jti`, `iat`, `ath`, `cnf.jkt`) or mTLS certificate binding `cnf["x5t#S256"]`. Sender-constrained ATs must have **dedicated HTTP integration/security filter tests**; do not treat `getAuthorities()` on a fake principal as proof of possession.

## 26. Testing object-level authorization after authentication

Suppose `@WithMockOpaqueToken(tenant="tenant-blue")` allows entry into the service yet user `customer-123` does not own order `order-red-987`. Controller/method policy can be fooled if it checks only the tenant string without querying the object.

```text
Principal:
  sub = customer-123
  tenant = tenant-blue
  authority = SCOPE_orders:read

Data:
  order-blue-123: tenant-blue, owner=customer-123
  order-blue-456: tenant-blue, owner=customer-999
  order-red-987:  tenant-red, owner=customer-123
```

| Request object | Expectation |
|---|---|
| `order-blue-123` | Can be read if business state permits |
| `order-blue-456` | Deny if owner policy requires |
| `order-red-987` | Deny despite same `sub` |
| Nonexistent object | 404 per policy, do not leak ID |
| Batch containing Blue + Red objects | Do not return Red object or execute batch per contract |

Data tests **must assert database/result/side effects**, not just HTTP 200/403. An endpoint might read the wrong row and throw an exception afterward; a 403 response **does not prove there was no internal data leak**.

### 26.1. Do not use a fake principal as a source of real membership

If production has an external membership/permissions service, business policy tests can mock membership responses per fixture. Yet **testing real membership issuance/revocation** requires testing the AS/authorization system separately. A created SecurityContext represents only **input state** for policy, not authoritative runtime data.

## 27. Test annotations on classes and method-level overrides

`@WithMockUser` or custom annotations can be placed at class level to share across multiple tests:

```java
@SpringBootTest
@WithMockUser(username = "reader",
    authorities = "SCOPE_orders:read")
class OrdersServiceAuthorizationTests {

    @Test
    void readsAsDefaultReader() { /* ... */ }

    @Test
    @WithAnonymousUser
    void anonymousIsDenied() { /* ... */ }
}
```

The test listener searches for annotations on the **method first**, falling back to the class only if not found. Thus method-level `@WithAnonymousUser` can override a class-level identity. Tests should include unauthenticated and wrong-scope cases to prevent **overly broad class-level roles** from making every test PASS.

### 27.1. Avoid test classes with overly broad `@WithMockUser(roles="ADMIN")`

If the whole class uses ADMIN, developers can accidentally miss cases where ordinary users lack `SCOPE_orders:write`. Use **least-privilege** defaults or per-method test identities, especially for payment/revocation/permission-management APIs.

### 27.2. Meta-annotations are not runtime policies

`@WithMockOpaqueToken` only works inside the test listener. Never put this annotation on a production endpoint as a way of declaring “authentication required”; runtime security belongs to `SecurityFilterChain`, provider, introspector, and method/domain policies.

## 28. Parallel execution: avoiding SecurityContext leaks across test methods

`TestSecurityContextHolder` and `SecurityContextHolder` primarily relate to the **current thread's context**. With JUnit parallel execution, tests may run on different threads and frameworks may reuse threads.

### 28.1. Mistake: shared `static` variable holding context

```java
static SecurityContext SHARED = SecurityContextHolder.createEmptyContext();

// Test A:
SHARED.setAuthentication(adminAuthentication);

// Test B:
SHARED.setAuthentication(readerAuthentication);
```

Two tests can mutate the same object even with different thread holders. Solutions:

- Each test creates a **new SecurityContext** and **new Authentication**.
- Do not keep system-wide mutable principal/attributes Maps if tests can mutate them.
- Clean up after tests and after async tasks.
- Avoid global `SecurityContextHolder.setStrategyName(...)` in parallel tests.
- If a dedicated test changes SecurityContextHolder strategy, restore the right strategy and **do not** let it affect the parallel suite.

### 28.2. Tests must not depend on ordering

An “anonymous denied” test must pass whether the “admin allowed” test runs before or after it. To catch leaks, run the suite in **reversed/randomized order** with matching parallel settings, while **maintaining test isolation** instead of merely patching tests with `@DirtiesContext`.

### 28.3. `@DirtiesContext` does not clear custom executor ThreadLocals automatically

`@DirtiesContext` asks Spring TestContext to replace the cached ApplicationContext; it is **not** a guarantee that ThreadLocals/tenant contexts from arbitrary thread pools were cleared. With custom executors/queues, tests need to inspect cleanup on the executing threads themselves.

## 29. Async: SecurityContext does not automatically cross to executor threads

Suppose a test method:

```text
test thread: Authentication = customer-123
background executor thread: SecurityContext may be empty
```

With the default `SecurityContextHolder` strategy `MODE_THREADLOCAL`, context **does not propagate automatically** to new threads in a thread pool. Spring Security provides wrappers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, and `DelegatingSecurityContextAsyncTaskExecutor` to propagate/clear context per configuration; yet async boundaries must actually be tested.

### 29.1. Unit test for default ThreadLocal behavior

```java
@Test
void defaultThreadLocalDoesNotAutomaticallyPropagate() throws Exception {
    var executor = java.util.concurrent.Executors.newSingleThreadExecutor();
    try {
        TestSecurityContextHolder.setAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(
                "alice", "TEST_ONLY", java.util.List.of()));

        var actual = executor.submit(() ->
            SecurityContextHolder.getContext().getAuthentication()).get();

        assertNull(actual);
    } finally {
        executor.shutdownNow();
        TestSecurityContextHolder.clearContext();
    }
}
```

**Condition:** SecurityContextHolder strategy is **MODE_THREADLOCAL** (default) and the new executor thread has no context yet. If the project changed strategy or task decorators, expectations may differ. The snippet is a test example placeable in a class with JUnit imports/test annotations.

### 29.2. With propagation wrappers, test cleanup too

```text
Given:
    Test thread has verified fake principal A.
When:
    Executor task is submitted with explicit security context propagation.
Then:
    Inside task, principal A is visible.
And:
    After task completes, worker thread has no leftover principal A
    (or previous context restored according to wrapper contract).
```

**Do not test visibility only while skipping cleanup**: a thread pool reusing the same worker for tenants A/B can cause permission leakage if context is retained.

### 29.3. Async requests after token expiry

If a request is valid at ingress before `exp` and enqueues a background job that runs after `exp`, a serialized user AT must not be used by default in the worker. The domain contract may require a service identity/delegated token, an audited authorization snapshot, or reauthorization at execution. Test the business action boundary separately; a fake TestSecurityContext does not prove the AT is still valid in the worker.

## 30. Reactor/WebFlux: do not use Servlet TestSecurityContextHolder instead of reactive context

Reactive execution uses **Reactor Context**, distinct from Servlet ThreadLocal. For reactive method security, Spring Security docs mention `ReactorContextTestExecutionListener` to populate `ReactiveSecurityContextHolder`.

```text
Servlet/JUnit thread:
    SecurityContextHolder
    TestSecurityContextHolder
    MockMvc

Reactive chain:
    ReactiveSecurityContextHolder
    WebTestClient / Reactor Context
    StepVerifier
```

### 30.1. Conceptual reactive test

```java
var authentication =
    UsernamePasswordAuthenticationToken.authenticated(
        "test-user", "TEST_ONLY", java.util.List.of());

StepVerifier.create(
    ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                authentication)))
    .expectNext("test-user")
    .verifyComplete();
```

The snippet simulates **an explicit Reactor context chain**; import Reactor Test and Spring Security reactive accordingly. **Do not treat `TestSecurityContextHolder` on a Servlet test thread as automatically passing principals into reactive publishers.** For WebFlux Resource Server opaque tokens, use `ReactiveOpaqueTokenIntrospector`/`WebTestClient` and dedicated integration tests.

### 30.2. Reactive tests also need negative cases

Test missing context, caller missing scope, scheduler switches, cancellation, and cleanup. If a producer subscribes outside the `contextWrite(...)` chain, context may not be where you expect. Do not fix with a global mutable singleton just “to make the test pass”.

## 31. Inspecting `SecurityContext` after a MockMvc request

A common question: “Why is `SecurityContextHolder.getContext().getAuthentication()` null after `mvc.perform()` returned 200?”

Spring Security web filters may **clear the context at the end of the request**. Some tests need to continue querying a Spring Security-aware SpEL repository after the request; Spring Security provides `SecurityMockMvcResultHandlers.exportTestSecurityContext()`:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultHandlers.exportTestSecurityContext;

mvc.perform(get("/api/orders/me")
    .with(testSecurityContext()))
    .andDo(exportTestSecurityContext())
    .andExpect(status().isOk());

// Test code after request can inspect a restored context if configured.
```

**Do not use export just to “keep a user logged in longer” in tests**. It serves situations where a test needs the context restored after an HTTP request; clean up after the test. If repositories do not need context, prefer explicit IDs and avoid ThreadLocal side effects.

### 31.1. Do not use post-request context as proof the token was introspected

`exportTestSecurityContext()` does not verify the AS/token store. If the request used `with(opaqueToken())`, the exported context is still a **fake context**. Tests with Bearer headers and an AS stub are needed to prove real verification.

## 32. Using Spring Security MockMvc ResultMatchers to assert authentication

Do not check HTTP status alone. `SecurityMockMvcResultMatchers` provides:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;

mvc.perform(get("/api/orders/me")
        .with(opaqueToken().principal(testPrincipal)))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("customer-123"));
```

In the example, `testPrincipal` is an `OAuth2AuthenticatedPrincipal` with `getName() == "customer-123"`, created in test sources. The `authenticated()` assertion checks request state; it **does not** prove AS introspection if you explicitly set a fake principal.

### 32.1. Testing unauthenticated on real token failure

```java
// Stub AS responds HTTP 200 {"active":false} to AT_TEST_INACTIVE.
mvc.perform(get("/api/orders/me")
        .header("Authorization", "Bearer AT_TEST_INACTIVE"))
    .andExpect(status().isUnauthorized())
    .andExpect(unauthenticated());
```

**Condition:** A real HTTP AS stub is configured on the Resource Server, security filters are active, and the request **does not have `with(opaqueToken())`**. The test must also verify the stub received `POST /introspect` and the controller did not run.

### 32.2. Do not use `authenticated().withRoles(...)` to prove scopes

`withRoles("ADMIN")` works with `ROLE_ADMIN`. To check OAuth scopes, assert `SCOPE_...` authorities using matching matchers/inspection or test `hasAuthority` routes. Roles from `@WithMockUser` do not automatically turn into `SCOPE_...`.

## 33. Difference between HTTP authorization errors and method-security exceptions

`@PreAuthorize` running on a method proxy may throw `AccessDeniedException` or a subclass. When a request traverses the Spring MVC SecurityFilterChain, exception translation can turn it into HTTP 403 or 401 depending on authentication state.

| Layer | Test input | Assert |
|---|---|---|
| Method-security unit | `@WithMockOpaqueToken(scopes={"orders:read"})` calling write method | `assertThrows(AccessDeniedException...)` |
| MockMvc preauthenticated | `.with(opaqueToken())` missing scope | HTTP 403 (and no mutation) |
| MockMvc real bearer | AS `active:false` | HTTP 401/`invalid_token` per entry point |
| MockMvc real bearer | AS `active:true` missing scope | HTTP 403/insufficient scope per policy |
| AS transport error | AS HTTP 503/timeout | Fail closed and outward status decided by filter-level handler |

If a method unit test expects an HTTP status, the test is **confusing abstraction layers**. Conversely, HTTP 403 does not automatically prove the controller had no side effects prior to the exception; assert operation/repository invocations.

## 34. Request carrying a Bearer header when the test class has `@WithMockUser`

This is a source of false positives:

```java
@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(roles = "ADMIN")
class AuthenticationIntegrationTest {

    @Test
    void wronglyNamedExpiredTokenTest() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer AT_TEST_EXPIRED"))
            .andExpect(status().isOk());
    }
}
```

**Anti-pattern:** The test class receives an **authenticated ADMIN context** before the request. Depending on filter/chain and test principal precedence, the request may be let through without exercising the expired token as intended. Concluding “expired token accepted” or “expired token rejected” from such a mixed configuration lacks basis.

**Better practice:** Separate classes:

- `OrdersAuthorizationWithFakePrincipalTest`: uses `@WithMockOpaqueToken` / `opaqueToken()`.
- `OrdersBearerAuthenticationIntegrationTest`: **no** class-level mock user, sends real Bearer headers, stubs AS, asserts outbound calls and zero side effects.

Specifically, if testing anonymous inside a `@WithMockUser` class, use `@WithAnonymousUser` per listener or create a test class with no default user.

## 35. Testing that the right security filter chain is loaded

Bugs unrelated to the AS directly yet rendering tests meaningless:

1. `@AutoConfigureMockMvc(addFilters=false)` drops all servlet filters, including Spring Security.
2. `standaloneSetup(controller)` without attaching `springSecurity()` or `FilterChainProxy`.
3. `@WebMvcTest` fails to import the exact SecurityFilterChain under test.
4. `@TestConfiguration` accidentally creates a `permitAll` chain replacing the production chain.
5. Two `SecurityFilterChain`s with wrong `@Order`/`securityMatcher` cause routes to fall into a permissive default chain.
6. `@WithMockUser` accidentally compensates for missing filters and masks anonymous exposure.
7. Tests invoke methods via `new Service()` instead of a Spring-managed proxy, bypassing `@PreAuthorize`.

### 35.1. Smoke test ensuring private routes are truly private

```java
@Test
void anonymousCannotReadOrders() throws Exception {
    mvc.perform(get("/api/orders/123"))
        .andExpect(status().isUnauthorized());
}
```

**Note:** HTTP 401 is expected for a configured Bearer-only protected API; if the app uses form login or redirect policies, the status differs and the contract must be tested explicitly. The test must **have no class-level `@WithMockUser`/default authenticated request**.

### 35.2. Smoke test for valid and invalid scopes

```java
@Test
void readScopeAllowsReadButNotWrite() throws Exception {
    var reader = opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"));

    mvc.perform(get("/api/orders/123").with(reader))
        .andExpect(status().isOk());

    mvc.perform(post("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isForbidden());
}
```

The snippet assumes the POST endpoint exists and the CSRF policy for a Bearer-only API is configured/tested properly. With cookie/session auth, POST may return 403 due to CSRF before scope is evaluated. **Do not disable CSRF arbitrarily just to see the expected status**; use the `csrf()` post-processor or configure the API per its real threat model.

## 36. SecurityContext and CSRF are not the same problem

`SecurityContext` describes who is authenticated; CSRF prevents browsers from sending requests on a user's behalf via cookies/sessions. A test:

```java
mvc.perform(post("/api/orders")
    .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

May be denied **because a CSRF token is missing**, not because scope is missing. Tests wishing to distinguish need:

- With cookie/session UI, use `with(csrf())` then assert authorization.
- With stateless Bearer-only APIs, configure CSRF per the real architecture (not relying on cookies), then test appropriate negative CSRF/Authorization paths.
- Explicitly note the reason category from test fixtures; do not infer every 403 means missing scope.

`@WithMockOpaqueToken` or `opaqueToken()` does not automatically generate a CSRF token for mutating requests.

## 37. Why cache/revocation tests must not use TestSecurityContextHolder

Opaque tokens benefit from AS-managed token state via introspection. If RS uses positive caching:

```text
t0: AT1 is active, AS introspection => true
t1: AS revokes AT1
t2: RS cache still has positive metadata within approved TTL
t3: Cache expired, RS re-introspects => active=false
```

**A factory creating fake SecurityContext will always succeed regardless of when the AS revokes.** Therefore:

- Test cache keys by token fingerprint+issuer+RS caller/resource context.
- Test cache TTL does not exceed `exp` when present (RFC 7662).
- Test `active:false` after revocation via AS HTTP stub/real AS.
- Test fail closed if AS times out when positive cache expires.
- Test tokens do not resurrect via client refresh grants.
- Measure revocation-to-denial SLO per RS replica.

### 37.1. Expiration boundary test

```text
AT exp = T0

AS test clock at T0-1ms => active=true if otherwise valid
AS test clock at T0     => active=false
AS test clock at T0+1ms => active=false

RS must not use cached active=true beyond T0.
```

`TestSecurityContextHolder` cannot control the AS clock, cache TTL, or token store. Use `Clock.fixed` in code you own and test the HTTP AS contract when needed.

## 38. Multi-tenant and multi-audience tests with fake contexts

Suppose a principal from the AS has:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read"
}
```

Test contexts:

| Fake principal | Request | Expected method/domain policy |
|---|---|---|
| Blue, Orders, read | Blue Orders GET | May be allowed |
| Blue, Orders, read | Red Orders GET | Deny tenant |
| Blue, Orders, read | Blue Orders POST | Deny scope |
| Blue, Payments, read | Orders GET | Tests audience guard **if the guard sits in the invoked layer** |
| Red, Orders, write | Blue Orders POST | Deny tenant |
| Blue, Orders, read | Order ID belonging to Red | Deny BOLA |

**If the audience guard only lives in `OpaqueTokenIntrospector`**, mock principals **do not invoke the guard**. The table above only verifies audience at the domain/method layer if the app added that logic there. HTTP AS stub tests prove the guard in production introspection.

### 38.1. An API with multiple issuers

User `sub=123` at AS-A is not automatically the same user `sub=123` at AS-B. Custom test fixtures should allow specifying issuer alias/namespace when domain logic requires it, while real introspection must use **allowlisted AS endpoints**. Never use client header `X-Issuer` to send raw bearers to arbitrary URLs in production.

## 39. Fixture and log security

Test code can appear in CI artifacts, stack traces, coverage reports, and developer machines. Things not to do:

- Embed raw production AT/RT, mTLS client private keys, or introspection secrets in test annotations.
- Print full `SecurityContextHolder.getContext().getAuthentication()` to logs.
- Serialize `OAuth2AuthenticatedPrincipal.getAttributes()` to uncontrolled test snapshots.
- Use real `access_token` in Postman exports, commits, or issue tickets.
- Use `sub`, email, or token fingerprints as Prometheus metric labels.
- Use mock principals with `ROLE_ADMIN` by default for every test out of convenience.

**Safe data:** token aliases `AT_TEST_ONLY`, fake UUIDs/subjects, domain `example.test`, fixed timestamps, and CI-only local AS stub credentials.

### 39.1. Sentinel test against credential logging

```text
Authorization: Bearer AT_TEST_SENTINEL_DO_NOT_LOG_F24
```

With HTTP integration tests, send the sentinel via Bearer header, then scan authorized test logs/trace captures to ensure the raw string **does not appear**. Do not use a real token as a sentinel.

## 40. `TestSecurityContext` and opaque token test matrix

Each test must explicitly state its **level** and **security invariant** to avoid mistaking a mock-context PASS for a production-authentication PASS.

| Scenario | Test level | Expectation |
|---|---|---|
| `@WithMockUser` creates principal | Spring TestContext | `UsernamePasswordAuthenticationToken`, not opaque bearer |
| `roles="ADMIN"` | Method test | Has `ROLE_ADMIN`, does not auto-gain `SCOPE_orders:read` |
| `authorities="SCOPE_orders:read"` | Method test | Exact scope authority string |
| `@WithAnonymousUser` | Method test | Anonymous does not pass protected policy |
| No annotation/test auth | Method test | No authenticated user in test thread |
| `@WithUserDetails("alice")` | Spring TestContext | UserDetailsService finds test user |
| Nonexistent UserDetails | Spring TestContext | Setup fails, does not fabricate principal |
| Custom `@WithSecurityContext` | Test listener | Factory invoked and properly typed context created |
| Factory creates `BearerTokenAuthentication` | Unit/method | Principal OAuth attributes match fixture |
| Custom annotation empty scopes | Method policy | Protected read/write denied |
| Fake principal right scope | Method policy | Permitted per matching role/scope |
| Fake principal wrong scope | Method policy | `AccessDeniedException` |
| Fake principal has `ROLE_ADMIN` yet lacks scope | Method policy | Does not bypass scope policy |
| Token fixture missing `tenant_id` | Domain authorization | Deny if policy requires tenant |
| Blue tenant token, Red tenant request | Domain policy | Deny |
| Valid token subject, other-owner object | Domain policy | Deny BOLA/IDOR |
| Payments audience token at Orders | Real introspector or explicit audience layer | Reject |
| Fake Bearer authentication with past `exp` | Mock context | **Do not use as expiry enforcement test** |
| Method `@WithMockUser` overrides class annotation | Listener | Method identity beats class identity |
| `TEST_METHOD` lifecycle | Listener | Context exists before `@BeforeEach` |
| `TEST_EXECUTION` lifecycle | Listener | Context set after `@BeforeEach` |
| Test listener cleanup | TestContext lifecycle | Holder does not retain user when test ends |
| Manual `TestSecurityContextHolder.setAuthentication` | Unit test | Sets both holder and standard holder |
| Manual `TestSecurityContextHolder.clearContext` | Unit test | Clears both holders |
| Shared static SecurityContext | Concurrent test | Test must catch mutable state bleed risk |
| Plain ThreadLocal executor | Async test | Does not auto-transfer context to thread pool |
| DelegatingSecurityContextExecutor | Async test | Context propagated per policy and cleaned up/restored |
| Reactive context | WebFlux test | Uses `ReactiveSecurityContextHolder`, not Servlet holder |
| MockMvc without Spring Security integration | Configuration test | Test detects missing FilterChainProxy |
| MockMvc with `springSecurity()` | MVC test | Filter chain and test post-processors work |
| `@AutoConfigureMockMvc(addFilters=false)` | Configuration test | Do not use to claim route is protected |
| `with(testSecurityContext())` | MVC test | Uses principal set in TestSecurityContextHolder |
| `with(securityContext(context))` | MVC test | Only that request uses passed context |
| `with(authentication(auth))` | MVC test | Request uses Authentication fixture |
| `with(opaqueToken())` | MVC test | Has mock `BearerTokenAuthentication` |
| `with(opaqueToken())` + reader scope | MVC test | GET allowed per route policy |
| `with(opaqueToken())` + missing scope | MVC test | POST denied per route policy |
| `with(opaqueToken())` + user attributes | MVC test | Controller receives exact `sub`, `tenant_id` |
| `with(opaqueToken())` yet fake expired exp | MVC test | Do not infer AS expiration was checked |
| `with(opaqueToken())` + invalid Bearer header | Mixed test | Tests must separate, not use as AS validity |
| `@MockitoBean OpaqueTokenIntrospector` | Filter/provider test | Bearer header calls mocked introspector |
| Mocked introspector returns principal | Filter/provider test | Authentication created per mocked verdict |
| Mocked introspector throws BadOpaqueTokenException | Filter/provider test | No authenticated principal |
| Real HTTP introspection stub returns active:true | Integration | Filter/provider creates principal then applies aud/scope |
| Stub returns `active:false` | Integration | HTTP 401 per contract, controller does not run |
| Stub returns `active:"true"` | HTTP contract | Wrong type, grants no permission |
| Stub returns expired `exp` yet `active:true` | Strict profile integration | Guard rejects |
| Stub returns wrong audience | Integration | Audience guard rejects |
| Stub returns wrong tenant | Integration/domain | Tenant policy rejects |
| Stub returns HTTP 401 | Integration | Do not conclude user token expired |
| Stub returns HTTP 429 | Integration | Dependency busy, fail closed |
| Stub returns HTTP 503/timeout | Integration | No fail-open/stale principal |
| Stub returns malformed JSON | Integration | Does not create verified context |
| Wrong introspection client secret | Integration | AS rejects caller; alert config |
| Positive cache past `exp` | Cache integration | Do not serve stale principal |
| Token revoked before `exp` | AS + RS integration | `active:false` when freshness requirement arrives |
| Many unique fake bearers | Load/fault | AS attempts rate-limited |
| DPoP token has fake context yet no proof | PoP integration | Not considered proof-validated |
| Wrong mTLS cert yet valid fake context | mTLS integration | Rejected on real transport/path |
| HTTP method POST missing CSRF | MVC | Identify whether CSRF or scope failure |
| Spring method service invoked via `new` | Method test | Test detects proxy bypass |
| Service call via Spring bean proxy | Method test | `@PreAuthorize` applied |
| HTTP controller returns 403 after side effect | Integration | Test must fail because side effect occurred |
| Multiple JUnit tests running in parallel | Concurrency | No cross-test principal leak |
| Multiple MockMvc requests | TestSecurityContextHolder | Context applied properly per request |
| `exportTestSecurityContext()` | Result handler | Restores test context when contract requires |
| Credential sentinel appears in logs | Security test | Fails, log redaction incomplete |
| Token scope string vs collection mismatch | Mapping test | Does not grant wrong authorities |
| Duplicate user subject across two issuers | Domain auth | Does not merge principal identities |

### 40.1. Dividing the matrix into “proofs”

**Group A — Context construction:** Factory creates context with exact Authentication type, authorities, and attributes, set/cleared by listener.

**Group B — Method/domain authorization:** Scope/tenant/object permissions allow only under exact conditions.

**Group C — MockMvc request wiring:** `testSecurityContext()`, `opaqueToken()`, security filters, and controllers work as expected.

**Group D — Real Bearer authentication:** AS `active`, audience/expiry/revocation, errors, and client credentials tested against HTTP stub/AS environment.

**Group E — Isolation/resilience:** No context leaks across threads/tests, no stale cache, no fail-open on AS errors.

A pipeline testing all five groups provides far stronger evidence than dozens of tests using `@WithMockUser` alone.

## 41. Two classic scenarios that easily produce false positives

### 41.1. Scenario A: testing token expiration yet `opaqueToken()` lets it through

**Context:** A developer wants to verify an expired token is blocked:

```java
@Test
void expiredTokenMustBeRejected() throws Exception {
    mvc.perform(get("/api/orders/123")
        .with(opaqueToken().attributes(attrs ->
            attrs.put("exp", java.time.Instant.EPOCH))))
        .andExpect(status().isUnauthorized());
}
```

The test usually **cannot prove this goal**, because `opaqueToken()` puts the request in an authenticated state; the test helper does not run AS introspection/exp guards by default. If the route has the right scope, the request may return 200.

**Fix:** Send real `Authorization: Bearer AT_TEST_EXPIRED` through the filter, stub AS `active:false`; also test AS `active:true` with past `exp` if an RS strict guard is configured. Assert the AS stub received the request and the controller did not run.

### 41.2. Scenario B: `@WithMockUser` has scope authority yet wrong principal

```java
@WithMockUser(authorities = {"SCOPE_orders:read"})
@Test
void controllerMustReadTenant() {
    // Controller expects OAuth2AuthenticatedPrincipal with tenant_id.
}
```

Scope authorization may PASS, yet the controller expects `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` so a Spring `User` principal does not fit. **Do not modify the production controller to cast arbitrarily** just for tests; use properly typed `@WithMockOpaqueToken`/`opaqueToken().attributes(...)`.

## 42. Scenario C: test class with default admin principal

```text
class-level @WithMockUser(roles="ADMIN")
  Test 1: checks admin endpoint => PASS
  Test 2: intends check anonymous endpoint => PASS accidentally
  Test 3: intends expired bearer => test context already authenticated
```

Without overriding identity or separating tests, the test suite may **miss unauthorized access**. Use separate test classes or per-method `@WithAnonymousUser`/request-specific contexts per contract; real token tests must not use mock principals.

## 43. Scenario D: AS returns 429 yet fake-principal test still allows

Suppose the AS is rate-limited and the RS has retry/circuit breaker logic. A developer writes a `@WithMockOpaqueToken` test, sees Orders still working, and concludes resilience is good. This conclusion is wrong: the test **skipped all network dependencies**.

Right:

1. Stub AS returns `429 Retry-After`.
2. Real RS introspector/HTTP client receives the error and executes bounded retry/fail-fast per policy.
3. Create no principal if no unexpired verified result exists.
4. Do not use an expired `active:true` cache entry to “save” the request.
5. Assert protected controller did not run and metrics/error classification are correct.

**Authorization tests with fake contexts** can still run to verify service behavior in an authenticated state; yet they **do not measure AS availability**.

## 44. Scenario E: SecurityContext leaked when an executor reuses a thread

```text
Request A (tenant-blue) scheduled task on worker #1
Task A sets SecurityContext manually
Task A finishes but forgets clearContext()

Request B (tenant-red) scheduled on worker #1
Task B reads stale tenant-blue Authentication
```

**Consequence:** A job can run under the previous request's principal/tenant, especially if logic grants permissions by default context. Use propagation wrappers with cleanup/restore, never keep static contexts; test against a real executor with opposing identities and assert the worker retains no context after each task.

## 45. Runbook: a Spring Security test unexpectedly PASSES when lacking permission

When a test expects 401/403 yet returns 200, investigate in order:

1. **Confirm whether the test checks authentication or authorization.** Is `@WithMockUser`/`opaqueToken()` being used?
2. Confirm URL/method match the protected route; encoded slashes/trailing slashes may match a different matcher.
3. Confirm `MockMvc` has `FilterChainProxy`/`springSecurity()`, not `addFilters=false`.
4. Confirm the real `SecurityFilterChain` was imported and not overridden by a `permitAll` test config.
5. Confirm the actual `Authentication` type and authorities present.
6. For scope checks, distinguish `ROLE_ADMIN` and `SCOPE_orders:read`.
7. If `@PreAuthorize` does not block, verify `@EnableMethodSecurity` and that the service is called through a Spring-managed proxy.
8. Check whether class-level annotations/default MockMvc requests inject a user.
9. Check whether `SecurityContextHolder`/`TestSecurityContextHolder` or custom tenant ThreadLocals leaked from an earlier test.
10. To test opaque AT validity, send a **real Bearer header** and assert the actual introspector/AS stub call.
11. If the test uses `@MockitoBean`, check whether the mock replaced custom validator/exp/audience guards and removed security behavior.
12. If outward HTTP status is wrong, inspect `AuthenticationEntryPoint`, `AccessDeniedHandler`, CSRF, and filter-layer exception translation.
13. Verify controller/service/database have no side effects prior to rejection.
14. After fixing, rerun both positive and negative tests, not just the failing case.

### 45.1. When a test unexpectedly FAILS

Check against:

- When are user/role/authorities created (`TEST_METHOD` or `TEST_EXECUTION`)?
- Is the principal `UserDetails` or `OAuth2AuthenticatedPrincipal`?
- Does a method annotation override a class annotation?
- Is the AS stub returning a response for another request due to a concurrent queue?
- Is test clock/exp using a past timestamp relative to actual runtime?
- Is the CSRF filter rejecting POST before route scope?
- Does a connection/pool/executor have stale context?

**Do not rush to “fix” by adding ADMIN or `permitAll`**. Find which component actually made the decision.

## 46. Misconceptions to avoid about TestSecurityContext

**“Spring Security 6.5 has a class named `TestSecurityContext`.”** Do not call it that; the APIs to distinguish are `SecurityContext`, `TestSecurityContextHolder`, `@WithSecurityContext`, and the test listener.

**“`SecurityContext` validates OAuth tokens itself.”** False. It holds Authentication; verification is performed by filters/providers/introspectors and policies.

**“`Authentication.isAuthenticated()` in a unit test proves the AS accepted the AT.”** False. A test can create an Authentication marked authenticated by itself.

**“`@WithMockUser` is the right way to simulate an opaque token.”** Not by default. It creates `UsernamePasswordAuthenticationToken`, not `BearerTokenAuthentication`.

**“`roles={"ADMIN"}` creates `SCOPE_orders:read`.”** False. Roles are prefixed `ROLE_`, whereas scopes typically use `SCOPE_`.

**“`@WithUserDetails` automatically introspects opaque ATs.”** False. It calls `UserDetailsService` from the test ApplicationContext.

**“`@WithSecurityContext` can be placed on any plain JUnit POJO test and work automatically.”** No. Requires the Spring TestContext listener.

**“A custom `WithSecurityContextFactory` should call the production AS to build fixtures.”** Unnecessary for authorization unit tests and unsafe. Use fake fixtures; keep AS HTTP integration tests separate.

**“`TestSecurityContextHolder.setAuthentication` sets only one holder.”** No. It sets both the test holder and standard `SecurityContextHolder` per API.

**“`SecurityContextHolder.setContext` is always used verbatim by MockMvc requests.”** Not guaranteed. Filters/security context repositories may replace or clear it; use Spring Security MockMvc integration/post-processors properly.

**“`with(testSecurityContext())` proves the request carries a valid Bearer.”** No. It uses a pre-prepared test context.

**“`with(securityContext(...))` and `with(authentication(...))` call the AS.”** No. They supply context/authentication directly to the request.

**“`opaqueToken()` calls the introspection endpoint to obtain a principal.”** No. It is a test request post-processor creating a fake principal.

**“A test attaching both `with(opaqueToken())` and an expired Bearer header still measures expiry properly.”** Unreliable; preauthenticated context can bypass real validation.

**“`@WithMockUser(authorities="SCOPE_orders:read")` gives a controller the right `OAuth2AuthenticatedPrincipal` type.”** No. Authorities may match, yet the principal type is still wrong.

**“A fake OAuth principal with a past `exp` is rejected automatically by Spring.”** Not by default; fake contexts do not run introspection/expiration guards.

**“A fake principal with `aud=orders` means AS audience validation passed.”** No. That is unverified test input.

**“`@WithMockOpaqueToken` is a built-in Spring Security annotation.”** No. It is a **custom annotation defined in this lesson**.

**“Just checking that a test method returns the right result proves `@PreAuthorize` ran.”** No. Calling a service via `new` can bypass the AOP proxy.

**“Having `@PreAuthorize` means every call within the same bean is guarded.”** Not certain with self-invocation/call paths bypassing the proxy. Test the appropriate method-call topology.

**“`@WithAnonymousUser` and `getAuthentication()==null` are always identical.”** No. An AnonymousAuthenticationToken may be created in tests/filter chains.

**“A 403 test proves missing scope.”** No. It could be CSRF, tenant/object policy, or another access denied handler.

**“AS HTTP 401 means the user logged out.”** Not necessarily; usually RS caller introspection auth failed.

**“If the AS returns 429, a fake SecurityContext may be used for production requests to keep availability.”** No. That is fail-open.

**“`@MockitoBean OpaqueTokenIntrospector` proves AS client credentials/TLS work.”** No. It replaces the introspection dependency with a mock.

**“Context after `mvc.perform()` must still remain in `SecurityContextHolder`.”** No. Web filters may clear it at request end.

**“`exportTestSecurityContext()` checks that the token was verified.”** No. It exports the context from the request back to the test, without verifying the AS.

**“`@DirtiesContext` automatically cleans all SecurityContexts on executor threads.”** No. It manages the Spring TestContext cache, without automatically cleaning custom ThreadLocals.

**“Test context propagates by default to all async threads.”** No. Servlet ThreadLocal does not propagate automatically across executor thread pools.

**“Servlet `TestSecurityContextHolder` can be used for WebFlux.”** Does not replace reactive context. WebFlux requires `ReactiveSecurityContextHolder` and reactive test support.

**“A tenant admin permission in tests grants access to all other tenants.”** No. Method/domain policies must enforce permissions per tenant.

**“A JUnit test passing alone is enough, no need to run with the suite.”** No. Context leakage/parallel races only surface in a suite environment or when threads are reused.

**“It's not a security test so production bearer tokens can be used as fixtures.”** No. Test logs and CI artifacts can leak credentials.

## 47. Checklist for designing SecurityContext tests for opaque Resource Servers

1. Clearly identify **whether you are testing context, authorization, filter, or AS introspection**.
2. Distinguish `SecurityContext`, `SecurityContextHolder`, `TestSecurityContextHolder`, and `@WithSecurityContext`.
3. Install `spring-security-test` in test scope, matching runtime Spring Security version.
4. Use JUnit Jupiter with Spring TestContext integration when test annotations need to work.
5. Enable `@EnableMethodSecurity` in appropriate method-security tests.
6. Test services through **Spring-managed proxies**, not `new Service()`, to verify `@PreAuthorize`.
7. Use `@WithMockUser` for username/password-style principals when appropriate.
8. Use `authorities="SCOPE_..."` instead of `roles` when testing OAuth scopes.
9. Use `@WithUserDetails` when there genuinely is a UserDetailsService/test user to load.
10. Test `@WithAnonymousUser` and unauthenticated cases per exact lifecycle.
11. For opaque tokens, use `opaqueToken()` or custom `@WithSecurityContext` with `BearerTokenAuthentication`.
12. Create custom `@WithMockOpaqueToken` annotation in the **test source set**, never production.
13. Factories create a **new SecurityContext** and new Authentication per test.
14. Never use raw production AT/RT in factories, fixtures, or test snapshots.
15. Check `Authentication` type, `principal.getName()`, attributes, and authorities.
16. Never infer `active`/`exp`/revocation solely from fake OAuth principals.
17. Set `setupBefore` explicitly if `@BeforeEach` does/does not need the test identity.
18. Clear context after manual setup with `TestSecurityContextHolder.clearContext()`.
19. Ensure the Spring TestContext listener is active; do not expect plain JUnit POJOs to read `@WithMockUser`.
20. Use `MockMvc` with `springSecurity()`/`FilterChainProxy` or proper `@AutoConfigureMockMvc`.
21. Do not use `addFilters=false` to claim protected routes are safe.
22. When using `with(testSecurityContext())`, verify context was set by annotation/listener.
23. When using `with(securityContext(context))`, do not reuse mutable contexts across requests/threads.
24. When using `with(authentication(auth))`, choose the right principal type/authorities.
25. Use `opaqueToken().attributes(...)` to test controllers reading `sub`, `aud`, `tenant_id`.
26. Use `opaqueToken().authorities(...)` to test positive/negative scope policies.
27. Test that `ROLE_ADMIN` does not automatically pass `SCOPE_orders:read` per API policy.
28. Test that a Blue tenant token cannot read/write Red objects, even with known order IDs.
29. Test object owner/ACL independently of tenant match and audience.
30. Test that anonymous/no Bearer is rejected on private routes.
31. Test that controller/service produces **zero side effects** after authentication/authorization failure.
32. If using `@MockitoBean OpaqueTokenIntrospector`, clearly state it only tests filter/provider wiring.
33. Verify the mock does not accidentally replace custom exp/aud/tenant decorators.
34. Include HTTP tests sending real **Authorization: Bearer** through SecurityFilterChain.
35. Use an AS stub returning `active:true` and `active:false`, verifying outbound `POST /introspect`.
36. Test wrong AS caller secret, 401/429/5xx/timeout, and TLS/JSON errors separately.
37. Create no principal without a trusted active result; never fail-open.
38. Test strict `exp` boundaries/revocation/cache TTL on real AS/introspector or appropriate unit components.
39. Test multiple RS audiences, tenant claims, and sender-constrained DPoP/mTLS separately.
40. Test CSRF for POST/PUT/DELETE per cookie/session threat model; never confuse CSRF 403 with scope 403.
41. Ensure class-level default auth does not mask anonymous/expired bearer tests.
42. Use `authenticated()`/`unauthenticated()` request matchers when helpful.
43. Test that MockMvc holder is cleared/restored across multiple requests.
44. Test that parallel JUnit suites share no mutable SecurityContext/Authentication/tenant state.
45. For `@Async`/executors, test propagation and cleanup on worker threads.
46. For WebFlux, use reactive test APIs and Reactor Context, never applying Servlet holders.
47. Test that logs/APM/metrics contain no Bearer tokens or full principal claims.
48. Test with UserDetails/client/issuer/tenant fixtures carrying synthetic identities, using no real PII.
49. Ensure test configuration has a fallback deny policy for routes not matching matchers.
50. Rerun the test matrix when upgrading Spring Boot/Security or changing custom introspectors/caching.

## 48. Conclusion

**TestSecurityContext** in Spring Security is the discipline of **setting up, using, and clearing SecurityContext in a controlled way during testing**, rather than a single class that creates security. Tools such as **`TestSecurityContextHolder`**, **`@WithSecurityContext`**, **`WithSecurityContextTestExecutionListener`**, and **MockMvc RequestPostProcessors** let developers build mock principals suited to each test goal. With opaque access tokens, **`BearerTokenAuthentication` and `OAuth2AuthenticatedPrincipal`** typically mirror runtime more accurately than `@WithMockUser` when controllers/services read OAuth scopes or attributes.

However, **a fake SecurityContext is a starting point after authentication, not proof that authentication occurred**. `@PreAuthorize`, tenant/object authorization, and controller mapping tests need fake contexts to be fast and deterministic. In parallel, **HTTP Bearer integration tests through the real filter chain and AS stub** are required to prove introspection `active`, audience/scope, expiration, revocation, and proper AS error handling without failing open.

A reliable test suite must also guarantee **isolation across test methods and threads**, proper context lifecycle before/after JUnit callbacks, service calls through AOP proxies, MockMvc actually having security filters, and separate CSRF classification. Success means **validly authorized tests PASS, unauthorized tests DENY, inactive tokens never enter controllers, contexts do not leak across tests, and no real credentials are needed**. Those invariants reflect the true security of an OAuth 2.0 Resource Server using opaque tokens.

## 49. References

- [Spring Security 6.5 — Testing Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, custom `@WithSecurityContext`, and listener lifecycle.
- [Spring Security 6.5 — Setting Up MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html): `springSecurity()`, FilterChainProxy, and TestSecurityContextHolder integration.
- [Spring Security 6.5 — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html): `user()`, `authentication()`, `securityContext()`, and annotations.
- [Spring Security 6.5 — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, authorities, attributes, and principal overrides.
- [Spring Security 6.5 — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/result-matchers.html): `authenticated()` and `unauthenticated()`.
- [Spring Security 6.5 — MockMvc Result Handlers](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/result-handlers.html): `exportTestSecurityContext()`.
- [Spring Security 6.5 — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection flow and `BearerTokenAuthentication`.
- [Spring Security — TestSecurityContextHolder Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html): `getContext`, `setContext`, `setAuthentication`, and `clearContext`.
- [Spring Security — WithSecurityContext Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/support/WithSecurityContext.html): custom annotation, factory, and `setupBefore`.
- [Spring Security — WithSecurityContextTestExecutionListener Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html): lifecycle hooks and cleanup.
- [Spring Security — SecurityMockMvcRequestPostProcessors Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html): `opaqueToken()`, `testSecurityContext()`, `securityContext()`.
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/index.html): reactive testing and Reactor context integration.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional token metadata, caching/security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP, `invalid_token`, and `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound tokens.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained proofs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): token handling and OAuth attack mitigations.
