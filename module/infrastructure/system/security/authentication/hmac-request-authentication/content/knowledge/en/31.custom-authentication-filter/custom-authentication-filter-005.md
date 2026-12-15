# Setting SecurityContext in a Custom Authentication Filter for HTTP HMAC

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the server authenticates HTTP requests using **HMAC with a shared secret**. Client and server must agree on how to construct the **canonical request** from the method, URI, headers, and/or body; the server verifies the signature, timestamp, nonce, key status, and key rotation policy. Once all of these conditions pass, the application must translate the verification result into an identity that Spring Security can use to make authorization decisions.

That handoff point is the operation of **setting `Authentication` into `SecurityContext`**. If a custom filter verifies the signature and calls `filterChain.doFilter(...)` without populating the context, downstream components may still see the request as anonymous. Conversely, setting an `"authenticated"` `Authentication` before actually verifying the signature can introduce a severe vulnerability.

This lesson belongs to the **Custom authentication filter** chapter and focuses directly on how to create, set, use, and terminate the `SecurityContext` lifecycle in Servlet applications using Spring Security 6.x.

After this lesson, learners will be able to:

- Explain the relationship between `Authentication`, `SecurityContext`, and `SecurityContextHolder`.
- Populate the context at the right moment after HMAC authentication, before the request reaches authorization/controller steps.
- Grant `GrantedAuthority` based on trusted server-side data and distinguish **authentication** from **authorization**.
- Choose storage, cleanup, and context propagation behaviors suitable for stateless machine-to-machine APIs.
- Test authenticated requests, 401/403 errors, context leakage risks, and async/error dispatches.

> **Technical scope:** Examples use a Spring MVC/Servlet application, Spring Boot 3.x, and Spring Security 6.x style. This lesson covers `SecurityContext` integration, not a complete specification of an HMAC protocol; actual algorithms and canonicalization must follow the contract agreed upon between the parties.

## 2. Three Components to Understand

### 2.1. Authentication: Verified Identity and Permissions

`Authentication` represents the authentication result and typically includes:

| Property | Meaning in the HMAC example |
| --- | --- |
| `getPrincipal()` | Client/service identity verified by the key registry, e.g. `payments-bot` |
| `getCredentials()` | Usually set to `null` once authenticated; do not expose the shared secret |
| `getAuthorities()` | Server-granted permissions for the client, e.g. `PAYMENT_CREATE` |
| `isAuthenticated()` | `true` after successful authentication, `false` during the unauthenticated stage |
| `getDetails()` | Permitted metadata such as request ID or verified source info; avoid secret data |

Do not take authorities directly from a self-declared client header. Having a valid HMAC signature only proves the request was sent by a party possessing the corresponding key and that the signed data is protected per the contract; **it does not automatically grant access to every endpoint or every tenant**.

### 2.2. SecurityContext: Container for Authentication

`SecurityContext` holds the `Authentication` for the current execution flow:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
```

A new context should be created whenever a new authentication mechanism succeeds. This avoids mutating an existing context that might be shared through a storage mechanism or wrapper. When combining multiple authentication mechanisms, explicitly design which mechanism has the right to overwrite an already authenticated identity.

### 2.3. SecurityContextHolder: Accessing the Current Context

`SecurityContextHolder` retains the context via a storage strategy; on typical Servlet applications, the default strategy is **ThreadLocal**. Components running downstream on the same request thread can read:

```java
Authentication current =
    SecurityContextHolder.getContext().getAuthentication();
```

Spring Security and controllers can use that identity to evaluate `authenticated()`, `hasAuthority(...)`, `@PreAuthorize`, `@AuthenticationPrincipal`, or an `Authentication` parameter. Being able to read the identity **does not replace** authorization rules.

`SecurityContextHolder` is not a global variable holding a single shared identity for all HTTP requests. The context lifecycle must be bound to the corresponding request and thread/dispatch.

## 3. Where in the Filter Chain Should the Context Be Set?

A typical processing flow:

```mermaid
flowchart TD
    A["HTTP request enters SecurityFilterChain"] --> B["SecurityContextHolderFilter sets up context loading mechanism"]
    B --> C["Custom HMAC authentication filter"]
    C --> D{"Key, canonical signature, timestamp, nonce valid?"}
    D -- "No" --> E["Clear related context; return 401"]
    D -- "Yes" --> F["Create Authentication from trusted data"]
    F --> G["Create new SecurityContext; setAuthentication; setContext"]
    G --> H["AuthorizationFilter checks authorities and resource"]
    H -- "Insufficient permissions" --> I["403 Forbidden"]
    H -- "Sufficient permissions" --> J["Controller handles request"]
    I --> K["Finish processing; clear context"]
    J --> K
```

The principle is to set the context **after all HMAC verification succeeds** and **before the authorization component**. If the custom filter runs too early, the context may be overwritten by the context loading mechanism; if it runs too late, authorization will have already treated the request as anonymous or insufficiently privileged.

Common example:

```java
http.addFilterBefore(
    hmacAuthenticationFilter,
    UsernamePasswordAuthenticationFilter.class
);
```

This is a relative placement in Spring Security's filter ordering, even when the application does not enable form login. When the system has multiple chains or custom filters, inspect the actual order: the HMAC filter must run **after context setup** and **before authorization**. Do not register the same filter both in the servlet container and inside the Spring Security chain, as that causes it to execute outside its intended scope.

## 4. Implementing a Filter That Sets SecurityContext

### 4.1. Responsibility Boundary of the Verifier

The filter should only orchestrate HTTP handling; all signature verification rules belong in an `HmacRequestAuthenticator` component:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacRequestAuthenticator {
    Authentication authenticate(HttpServletRequest request)
        throws AuthenticationException;
}
```

Contract of `authenticate(...)`:

1. Identify the client/key by `keyId`; only use secrets belonging to active keys within the right scope.
2. Construct the **same canonical request** signed by the client: method, URI, query, signed headers, and body digest according to the protocol version.
3. Verify the HMAC signature using a timing-safe comparison for signature bytes.
4. Verify the timestamp is within allowed clock skew; check that the nonce has not been used and record the nonce **atomically**, sharing state across instances to prevent replay.
5. Only after all of the above steps succeed, create an authenticated `Authentication` using principal and authorities **from trusted server-side sources**.

The verifier must reject missing/malformed headers, revoked keys, replays, bad signatures, and requests with mismatched body/canonicalization; it must never return an authenticated `Authentication` in those cases. Rotating keys require clear rules for old/new key acceptance windows and revocation timing.

### 4.2. Complete Filter for a Dedicated HMAC Chain

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacRequestAuthenticationFilter
    extends OncePerRequestFilter {

    private final HmacRequestAuthenticator authenticator;

    public HmacRequestAuthenticationFilter(
        HmacRequestAuthenticator authenticator
    ) {
        this.authenticator = authenticator;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        Authentication authentication;

        try {
            authentication = authenticator.authenticate(request);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED,
                               "HMAC authentication failed");
            return;
        }

        // Do not allow null or unauthenticated results into the controller.
        if (authentication == null || !authentication.isAuthenticated()) {
            SecurityContextHolder.clearContext();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED,
                               "HMAC authentication required");
            return;
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(request, response);
        } finally {
            // Stateless HMAC model: never carry identity over to the next request.
            SecurityContextHolder.clearContext();
        }
    }
}
```

The crux is the three lines **`createEmptyContext()` → `setAuthentication()` → `setContext()`**. They execute only after the verifier has returned a valid identity. `chain.doFilter(...)` allows the remaining filters, especially `AuthorizationFilter`, to see the `Authentication` just established.

In the example, the filter directly returns 401 on authentication errors and terminates the request. This is intentional: `ExceptionTranslationFilter` may sit downstream of the custom filter in the chain, so it will not necessarily catch an `AuthenticationException` thrown ahead of it. In a real project, a properly configured `AuthenticationEntryPoint` can be used to standardize responses and logging. Never return the expected signature, shared secret, or key existence status to the client.

The `finally` block clears the context whether downstream processing succeeds or throws an exception. Spring Security also clears the context at the filter chain boundary; doing it here makes the behavior of a **dedicated stateless HMAC filter** explicit. If the design includes other login mechanisms or intends to persist context across requests, do not copy this context-clearing pattern without reviewing the lifecycle of the entire chain.

### 4.3. Converting HMAC Results into Authentication

After authentication, a service client can be represented as follows:

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

record ServiceClientPrincipal(String clientId, String tenantId) {}

// Execute this ONLY AFTER HMAC, timestamp, nonce, and key are all valid.
ServiceClientPrincipal principal =
    new ServiceClientPrincipal("payments-bot", "tenant-a");

Authentication authentication =
    UsernamePasswordAuthenticationToken.authenticated(
        principal,
        null,
        List.of(new SimpleGrantedAuthority("PAYMENT_CREATE"))
    );
```

This is an object-construction example, not code allowed to trust `"payments-bot"`, `"tenant-a"`, or `"PAYMENT_CREATE"` from HTTP headers. In a real implementation, the principal and permissions must be looked up from the verified key/client along with granted tenant constraints. If a request is signed for a different tenant, resource authorization checks must block cross-tenant access.

`UsernamePasswordAuthenticationToken.authenticated(...)` is used to build an authenticated token with authorities; the word "Password" in the class name does not mean the system authenticates via passwords. A dedicated `Authentication` type can be defined for HMAC when you need to clearly represent the credential type, a log-safe `keyId`, or client metadata.

## 5. Configuring SecurityFilterChain So the Context Takes Effect

Suppose only `POST /internal/payments` requires the `PAYMENT_CREATE` authority. A dedicated chain for the internal API can be written as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
class HmacFilterSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacChain(
        HttpSecurity http,
        HmacRequestAuthenticator authenticator
    ) throws Exception {
        var hmacFilter = new HmacRequestAuthenticationFilter(authenticator);

        http
            .securityMatcher("/internal/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/internal/payments")
                    .hasAuthority("PAYMENT_CREATE")
                .anyRequest().denyAll()
            )
            .addFilterBefore(
                hmacFilter,
                UsernamePasswordAuthenticationFilter.class
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

Analysis:

1. `securityMatcher("/internal/**")` selects the HMAC chain by route; the presence or absence of `X-Signature` does not decide whether a request is protected.
2. `addFilterBefore(...)` inserts the custom filter into the chain. The filter populates the context before authorization evaluates `hasAuthority("PAYMENT_CREATE")`.
3. `SessionCreationPolicy.STATELESS` fits independently signed HTTP requests: every request must re-authenticate. Setting the context for the current request **does not mean** authentication is persisted to the next request.
4. `anyRequest().denyAll()` in the HMAC chain rejects other methods/paths under `/internal/**`, even if the client holds a valid key. The fallback chain denies routes not exposed in the example.
5. `csrf.disable()` applies only to a machine-to-machine API chain that does not rely on login cookies. If the application has browser/web session pages, those chains need appropriate CSRF policies.

Because `hmacFilter` is instantiated directly inside the chain configuration rather than registered as a servlet filter bean, the example avoids the risk of Spring Boot auto-registering the filter in the container outside Spring Security. If the filter needs to be injected as a bean, configure a `FilterRegistrationBean` with `setEnabled(false)` to disable automatic servlet registration, then add the filter to the Spring Security chain exactly once.

**401/403 note:** Missing or invalid HMAC authentication must return **401 Unauthorized**. When HMAC is valid but the client lacks `PAYMENT_CREATE`, authorization denies with **403 Forbidden** (with an appropriate access denied handler). Do not turn every error into 401, as doing so obscures the distinction between authentication and authorization.

## 6. SecurityContext Lifecycle: Request, Persistence, and Cleanup

### 6.1. Setting the Context Does Not Mean Saving a Login Session

In Spring Security, distinguish between:

| Operation | Meaning |
| --- | --- |
| `SecurityContextHolder.setContext(context)` | Context is active for the current processing thread |
| `SecurityContextRepository.loadDeferredContext(...)` and related mechanisms | Reads the context per application policy at the start of the request |
| `SecurityContextRepository.saveContext(...)` | Saves the context into the chosen repository for later reuse at the appropriate time |
| `SecurityContextHolder.clearContext()` | Clears the context from the current thread's holder |

In Spring Security 6 configurations using `SecurityContextHolderFilter` with an **explicit save** policy, calling `setContext(...)` by itself does not cause `SecurityContextRepository` to persist the value to subsequent requests. Legacy or custom configurations using `SecurityContextPersistenceFilter` may have different saving behavior.

For machine-to-machine HTTP HMAC, the standard choice is **stateless**: the server does not use a session as proof of authentication for the next request. The next request must send a fresh timestamp/nonce/signature and be re-verified. Do not call `saveContext(...)` and accidentally turn a single-request signature into a long-lived login session.

When a product genuinely needs to persist context (e.g., an interactive login flow), choose an appropriate `SecurityContextRepository` and persistence policy and call `saveContext(...)` at the proper point if explicit save is required. That design is outside the scope of a stateless HMAC API.

### 6.2. Why Must the Context Be Cleared?

Application servers may reuse threads across multiple requests. If you manage `ThreadLocal` manually or forget to clear the context in a custom filter, the previous request's identity risks appearing in an unrelated task. Spring Security's default filter chain includes context-clearing mechanisms, yet a custom filter should still manage its full lifecycle and avoid storing identities in static variables or singletons.

Do not store `Authentication` in a filter field: a filter instance is shared across many requests. Authentication information must reside in the per-execution context and request-scoped components.

### 6.3. Async, Background Tasks, and Error Dispatch

By default, `SecurityContextHolder` is typically thread-bound, so `@Async`, `CompletableFuture`, or a custom executor does not automatically inherit the context from the original request. If propagating identity to another task is truly necessary, Spring Security wrappers such as `DelegatingSecurityContextRunnable` or `DelegatingSecurityContextExecutor` can be used while bounding the context's scope and lifetime.

Do not pass shared secrets, signatures, or raw HTTP requests to background workers just to "stay logged in." If a task needs an identity, pass minimal already-verified data and consider independent authorization at execution time.

`OncePerRequestFilter` has default behavior regarding async/error dispatches. Do not assume `doFilterInternal(...)` is invoked on every dispatch, nor assume the original request's context is automatically present in other dispatches. If the application uses Servlet async or a custom error controller, test the security context for each dispatch type and deliberately configure `shouldNotFilterAsyncDispatch()`/`shouldNotFilterErrorDispatch()`.

## 7. Common Mistakes When Setting SecurityContext

### 7.1. Setting the Context Before Authentication Completes

```java
// Unsafe: marking authenticated before verifying HMAC.
Authentication auth = UsernamePasswordAuthenticationToken.authenticated(
    request.getHeader("X-Client-Id"),
    null,
    List.of(new SimpleGrantedAuthority("PAYMENT_CREATE"))
);
SecurityContextHolder.getContext().setAuthentication(auth);
// ... verifying signature only afterwards
```

If validation throws an exception or branches unexpectedly, the request may already carry a forged identity. Solution: **verify first, construct Authentication afterwards**.

### 7.2. Verifying the Signature but Forgetting setContext

```java
authenticator.authenticate(request);
chain.doFilter(request, response);
```

The verifier call may succeed, but without placing the result into `SecurityContextHolder`, `AuthorizationFilter` may treat the request as anonymous. Capture the returned `Authentication` and set the context before `chain.doFilter(...)`.

### 7.3. Setting the Context Without Continuing the Filter Chain

`setContext(...)` does not run the controller by itself. You must call `chain.doFilter(request, response)` if and only if the request passes authentication; otherwise, terminate with an appropriate error response.

### 7.4. Confusing Authenticated with Authorized

`Authentication.isAuthenticated() == true` is not enough to create a payment. Endpoint authorities must be checked; for multi-tenant data, object-level permissions must also be verified. A client with a valid secret is not automatically allowed to access another tenant's resources.

### 7.5. Using "Presence of Signature Header" to Select the HMAC-Required Route

If a chain only runs when the request includes `X-Signature`, an attacker can omit the header to fall into another chain. Select the chain by the **method/path** contract so the filter rejects requests missing the header, and include a fallback protecting remaining routes.

### 7.6. Forgetting to Clear the Context After Exceptions

If you set the context without cleanup when downstream throws an exception, the application can retain the context on an unintended thread. Use `try/finally` for stateless filter lifecycles and rely on Spring Security's cleanup at the chain boundary.

### 7.7. Filter Running Twice or in the Wrong Chain

A filter bean auto-registered by the servlet container **and** added to `SecurityFilterChain` may run twice, or even run on public routes. Verify filter registration, chain ordering, and dispatch cases in integration tests. Attach the HMAC filter only to the chain responsible for protecting signed endpoints.

## 8. Testing That SecurityContext Is Set Properly

### 8.1. Unit Test: Observing the Context Inside the Filter Chain

A small test can prove both that `Authentication` reaches downstream components and that the context is cleared when the filter finishes. Example using JUnit 5 and Spring Mock Servlet:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.junit.jupiter.api.Assertions.*;

class HmacRequestAuthenticationFilterTest {

    @Test
    void successMakesAuthenticationVisibleThenClearsContext()
        throws Exception {
        HmacRequestAuthenticator verifier = request ->
            UsernamePasswordAuthenticationToken.authenticated(
                "payments-bot",
                null,
                List.of(new SimpleGrantedAuthority("PAYMENT_CREATE"))
            );

        var filter = new HmacRequestAuthenticationFilter(verifier);
        var request =
            new MockHttpServletRequest("POST", "/internal/payments");
        var response = new MockHttpServletResponse();
        var observed = new AtomicReference<Authentication>();

        filter.doFilter(request, response, (req, res) ->
            observed.set(
                SecurityContextHolder.getContext().getAuthentication()
            )
        );

        assertNotNull(observed.get());
        assertEquals("payments-bot", observed.get().getPrincipal());
        assertTrue(observed.get().isAuthenticated());
        assertNull(SecurityContextHolder.getContext().getAuthentication());
    }
}
```

In this test, the fake verifier only checks **how the filter sets the context**; it does not prove the HMAC algorithm is correct. Real HMAC tests must sign requests per the protocol and verify authentication through the real filter chain.

### 8.2. Integration Test Matrix

| Scenario | Expectation |
| --- | --- |
| Valid HMAC, valid timestamp/nonce, client has `PAYMENT_CREATE` | Context holds expected principal and authority; endpoint succeeds |
| Missing signature or keyId | 401, does not reach controller |
| Invalid signature or tampered body | 401 |
| Expired timestamp or replayed nonce | 401 per authentication error contract |
| Expired or revoked key | 401 |
| Valid signature, client lacks `PAYMENT_CREATE` | 403; no payment created |
| Valid signature, client belongs to different tenant than target data | Rejected by tenant/resource permission check |
| Method/path outside protected contract | Rejected by fallback/matching rule, no HMAC bypass |
| Two consecutive requests from two different clients | Each request's context holds the right principal; no identity leak |
| Downstream throws exception | Context is cleared; HTTP status determined by exception handling |
| Gateway rewrites URI or alters signed header | Verifier uses canonical representation per contract; does not silently accept mismatched signature |
| Spring MVC async/error dispatch | No wrong identity appears due to lost context or leakage to another dispatch |

In `MockMvc`, load the real Spring Security configuration (e.g., `@SpringBootTest` combined with `@AutoConfigureMockMvc`), build signed requests using fixtures with test secrets, and assert the principal/authorities in the controller or service. Do not rely solely on `@WithMockUser` to conclude HMAC works: that annotation builds an `Authentication` without ever going through the HMAC verifier.

To test authorization enforcement, verify the endpoint returns 403 when a client has a valid signature but lacks the authority. To test cleanup, send independent requests with multiple identities, including failing requests, and confirm no permissions from a previous request remain in the next. When testing behind a proxy, compare the URI/headers signed by the client against what the server actually sees.

## 9. Checklist for Applying to a Real Service

1. **Select HMAC-required endpoints** by method/path, configure `SecurityFilterChain` and explicit authorization rules.
2. **Decouple the verifier from the filter** so signing, canonicalization, timestamp, nonce, key rotation, and client lookup can be tested independently.
3. **Create `Authentication` from a trusted verification result**: principal is the verified client, credentials are erased, and authorities come from a server-side source.
4. **Create a new `SecurityContext` and set `Authentication`** right before passing the request to authorization/controller.
5. **Keep the context lifecycle properly scoped**: stateless HMAC does not need session persistence; clear the context on completion and review async/error if the application uses them.
6. **Verify with both unit tests and integration tests**: confirm identity downstream, distinguish 401 and 403, test replay, tampered bodies, proxy paths, and absence of context leaks.

Most importantly, `SecurityContext` only represents the **already-authenticated result**, never replacing authentication itself. In a secure HMAC API, the matcher selects which requests must be verified, the verifier checks signatures and prevents replay, the custom filter transfers the identity into `SecurityContext`, and authorization decides which actions the client may perform.
