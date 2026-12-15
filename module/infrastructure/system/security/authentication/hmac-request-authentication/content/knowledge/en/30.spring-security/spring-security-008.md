# Request Matcher in Spring Security: Accurately Identifying HTTP Requests Requiring HMAC Authentication

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client signs a request using a shared secret and the server verifies the signature against an agreed **canonical request** (method, URI, signed headers, and/or body). Beyond computing the HMAC correctly, the server must answer a critical question: **which requests are required to pass through the HMAC mechanism?**

That is the role of **RequestMatcher** in Spring Security. It is a request-matching mechanism that decides which filter chain or security rule applies. A RequestMatcher **does not verify HMAC signatures itself** and **does not grant access permissions on its own**.

After this lesson, the learner will be able to:

- Distinguish between `securityMatcher(...)`, `requestMatchers(...)`, and `OncePerRequestFilter.shouldNotFilter(...)`.
- Design the HMAC endpoint scope by HTTP method, path, and, where needed, other request attributes.
- Configure `SecurityFilterChain` ordering so requests do not fall outside protected boundaries.
- Combine HMAC authentication with `Authentication`, `SecurityContext`, and authority checks.
- Write tests for valid requests, invalid signatures, wrong methods, wrong paths, and proxy/gateway scenarios.

> **Version scope:** The Java examples use Spring Security 6.x, Spring MVC, and Spring Boot 3.x configuration style. Specific matcher APIs may vary across Spring Security releases; verify against your project version when applying.

## 2. What Does RequestMatcher Actually Do?

`RequestMatcher` is an interface whose check follows this idea:

```java
boolean matches(HttpServletRequest request);
```

A `true` result only indicates that the request **belongs to the scope** of a matcher. Whether the request is blocked or allowed depends on the component using the matcher.

Consider an internal API:

| HTTP Request | Example Policy | Why |
| --- | --- | --- |
| `POST /internal/orders` | Requires HMAC and `ORDERS_CREATE` authority | Create order |
| `PUT /internal/orders/42` | Requires HMAC and `ORDERS_UPDATE` authority | Update order |
| `GET /internal/orders` | Not in the signed endpoint set; denied by default | Method not exposed |
| `POST /internal/orders/42` | Denied by default | Does not match routing contract |
| `GET /actuator/health` | Dedicated policy if exposed | Not an order-writing operation |

If you simply match `/internal/**` and assume all paths beneath it behave identically, the system might force signing on public endpoints or accidentally skip method/permission checks. Therefore, the route contract must be clearly defined before implementation.

### Three Places Where RequestMatcher Appears

| Location | Question Resolved | Effect |
| --- | --- | --- |
| `http.securityMatcher(matcher)` | Should this `SecurityFilterChain` handle the request? | Selects **one** first-matching filter chain |
| `authorizeHttpRequests(a -> a.requestMatchers(matcher)...)` | Which authorization rule applies inside the selected chain? | Selects authorization rules in declaration order |
| `OncePerRequestFilter.shouldNotFilter(...)` | Should this custom filter skip this request? | Skips or runs **only that filter**, without changing authorization rules |

For example, `permitAll()` in authorization configuration does not guarantee a custom HMAC filter will stop running: the filter may still verify the signature and return 401 before reaching the authorization step. Likewise, skipping a filter via `shouldNotFilter(...)` does not make a route automatically safe.

## 3. Processing Flow: Chain Selection, Authentication, Authorization

Spring Security uses `FilterChainProxy` to locate **the first `SecurityFilterChain`** whose matcher matches. Only the filters belonging to the selected chain execute; subsequent chains are not evaluated for the same request.

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Matches signedRoutes in priority-1 chain?"}
    B -- "Yes" --> C["Run HMAC security chain"]
    C --> D{"Valid signature, timestamp, and nonce?"}
    D -- "No" --> E["401 Unauthorized"]
    D -- "Yes" --> F["Place Authentication into SecurityContext"]
    F --> G{"Has corresponding authority?"}
    G -- "No" --> H["403 Forbidden"]
    G -- "Yes" --> I["Controller processes request"]
    B -- "No" --> J["Run fallback security chain"]
    J --> K["Deny undeclared routes or apply another policy"]
```

Two important principles:

1. **Chain ordering is part of the security policy.** More specific chains should come before general chains. A chain matching `/**` placed too early can swallow all requests before the HMAC chain is ever selected.
2. **Always define how requests matching no chain are handled.** If no `SecurityFilterChain` matches, Spring Security does not apply its filters to that request. A fallback chain with `anyRequest().denyAll()` prevents protection gaps in closed API examples.

Within each chain, `requestMatchers(...)` rules in `authorizeHttpRequests` are also evaluated in order. Specific rules must precede general rules, typically ending with `anyRequest().denyAll()` or another explicit policy.

## 4. Matcher Types and How to Choose

### 4.1. Matching Method Together with Path

For HMAC-signed HTTP APIs, the HTTP method is part of the contract. `POST /internal/orders` and `GET /internal/orders` are two different requests even with the same path. You can use the overload taking `HttpMethod` to express this clearly:

```java
requestMatchers(HttpMethod.POST, "/internal/orders")
requestMatchers(HttpMethod.PUT, "/internal/orders/{id}")
```

These are examples of calls in the authorization DSL; where the same matcher object needs to be reused, create concrete `MvcRequestMatcher` instances as shown later.

### 4.2. MVC Matcher, Path Patterns, and Servlet Path

With Spring MVC, `MvcRequestMatcher` aligns with how Spring MVC maps paths. This is helpful when endpoints use path variables like `/internal/orders/{id}`. A few notes:

- Paths used for matching are normally interpreted relative to the servlet/application scope, not arbitrary concatenation with absolute URLs; inspect the actual context path and servlet path configuration.
- If `DispatcherServlet` uses a custom servlet path, configure the builder/matcher with the matching servlet path; otherwise the matcher may diverge from the controller.
- `/orders/{id}`, `/orders/*`, and `/orders/**` express different breadths. Do not use broad wildcards if the contract permits only a single resource level.
- Handling of trailing slashes, encoded characters, semicolons, and normalized paths depends on the matching mechanism, servlet container, and firewall. Test against the exact deployment stack.

In newer Spring Security versions, some applications use `PathPatternRequestMatcher`. Avoid mixing multiple matcher types with different path rules without testing their behavior.

### 4.3. Combining Matchers

`OrRequestMatcher` fits when **one** HMAC chain protects multiple explicitly declared endpoints. `AndRequestMatcher` combines multiple conditions, and `NegatedRequestMatcher` inverts a result.

```java
RequestMatcher signedRoutes = new OrRequestMatcher(
    createOrderMatcher,
    updateOrderMatcher
);
```

While you can write header-based or custom predicate matchers, **you should not use the presence of `X-Signature` as the sole condition to route a request into the HMAC chain**. An attacker only has to omit the header to prevent the request from matching the chain if the route lacks fallback protection. HMAC routes must be determined primarily by **the protected endpoints**, while headers are inputs for *verification*.

## 5. Implementation Example: Dedicated HMAC Chain for Internal Endpoints

Suppose a Java service exposes two operations:

- `POST /internal/orders`: only clients granted `ORDERS_CREATE`.
- `PUT /internal/orders/{id}`: only clients granted `ORDERS_UPDATE`.

The HMAC verifier retrieves the key using the `keyId` provided in the request, verifies the canonical request, and checks the timestamp/nonce against replay. After authentication, the verifier returns an authenticated `Authentication`; authorities are looked up from **server-side authorization data** associated with the key/client, not from self-declared client headers.

### 5.1. Defining and Reusing Matchers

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
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

@Configuration
class HmacSecurityConfiguration {

    record HmacRoutes(
        RequestMatcher create,
        RequestMatcher update,
        RequestMatcher all
    ) {}

    @Bean
    HmacRoutes hmacRoutes(HandlerMappingIntrospector introspector) {
        var mvc = new MvcRequestMatcher.Builder(introspector);

        RequestMatcher create =
            mvc.pattern(HttpMethod.POST, "/internal/orders");
        RequestMatcher update =
            mvc.pattern(HttpMethod.PUT, "/internal/orders/{id}");

        return new HmacRoutes(
            create,
            update,
            new OrRequestMatcher(create, update)
        );
    }

    @Bean
    @Order(1)
    SecurityFilterChain signedEndpointChain(
        HttpSecurity http,
        HmacRoutes routes,
        HmacAuthenticationFilter hmacFilter
    ) throws Exception {
        http
            // Only signed routes belong to this chain.
            .securityMatcher(routes.all())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Stateless machine-to-machine API; does not use browser login cookies.
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(routes.create())
                    .hasAuthority("ORDERS_CREATE")
                .requestMatchers(routes.update())
                    .hasAuthority("ORDERS_UPDATE")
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
            // No securityMatcher call: this chain acts as catch-all.
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

The snippet illustrates how matchers work together. Key takeaways:

1. The same `routes.all()` object selects the chain, while `routes.create()` and `routes.update()` enforce authorization. This reduces the risk of declaring mismatched scopes in two places.
2. `@Order(1)` precedes `@Order(2)`; the fallback handles requests outside the signed endpoint contract.
3. HMAC is **authentication**; `hasAuthority(...)` is **authorization**. A client with a valid signature that is only permitted to create orders still cannot update orders.
4. CSRF is disabled **in the stateless chain dedicated to a machine-to-machine API**. Do not generalize this to browser/cookie login flows.
5. In a real application, if public APIs or operational endpoints also exist, add explicit chains/rules for them before the fallback and verify ordering. This example intentionally denies all other routes.

Note: if the application has multiple servlets or special mappings, configure matchers for the respective servlet and verify with `MockMvc`/integration environments. Do not copy patterns without accounting for prefixes introduced by gateways and servlets.

### 5.2. HMAC Filter: Establishing Identity Without Deciding Permissions

A verifier should have a clear contract: return an `Authentication` with `isAuthenticated() == true` only after **all** authentication checks succeed.

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacVerifier {
    Authentication authenticate(HttpServletRequest request)
        throws AuthenticationException;
}
```

The filter places the result into `SecurityContext` and returns 401 if authentication fails:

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

public final class HmacAuthenticationFilter extends OncePerRequestFilter {

    private final HmacVerifier verifier;

    public HmacAuthenticationFilter(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        Authentication authentication;
        try {
            authentication = verifier.authenticate(request);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            response.sendError(
                HttpServletResponse.SC_UNAUTHORIZED,
                "Invalid HMAC request"
            );
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
        chain.doFilter(request, response);
    }
}
```

This is an integration layer, **not** an HMAC algorithm implementation. In a real `HmacVerifier`, you must perform the full set of checks: resolve a currently valid key, normalize the canonical request per the shared contract, compute/verify HMAC with a timing-safe comparison, confirm the timestamp is within the allowed window, and atomically record the nonce to block replay. If any of these steps are missing, even a correct `RequestMatcher` will not yield secure authentication.

Authentication failures should be handled inside the filter or via an appropriate entry point: a custom filter placed before certain Spring Security exception-handling components may not have its exceptions caught automatically by them. Do not return details such as "which key exists," the expected signature, or the shared secret to the client.

If `HmacAuthenticationFilter` is registered as a Spring bean and also attached via `addFilterBefore(...)`, Spring Boot may auto-register it as a servlet filter running outside the Spring Security chain. In that case, disable **servlet auto-registration** for the filter bean to avoid double execution and running on unintended endpoints:

```java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;

@Bean
HmacAuthenticationFilter hmacAuthenticationFilter(HmacVerifier verifier) {
    return new HmacAuthenticationFilter(verifier);
}

@Bean
FilterRegistrationBean<HmacAuthenticationFilter> hmacFilterRegistration(
    HmacAuthenticationFilter filter
) {
    var registration = new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

The last two beans can be declared in the same configuration class from section 5.1; they are shown separately only to highlight the filter registration issue.

### 5.3. When to Use `shouldNotFilter`?

If a system has **a single chain** where the HMAC filter applies only to certain routes, the same `RequestMatcher` can be used inside the filter:

```java
private final RequestMatcher signedRoutes;

@Override
protected boolean shouldNotFilter(HttpServletRequest request) {
    return !signedRoutes.matches(request);
}
```

This is an illustrative snippet (requiring the corresponding field and constructor). It only determines whether the filter runs. You must still configure `authorizeHttpRequests` so endpoints requiring signatures **demand HMAC Authentication/authorities**, while ensuring no other authentication mechanism can accidentally satisfy that condition. With the dedicated HMAC chain in section 5.1, `shouldNotFilter` is unnecessary because `securityMatcher` already narrows the entire chain's scope.

## 6. Do Not Confuse Route Matchers with the Canonical Request

RequestMatcher selects **which protection policy applies**. The canonical request builds **the signed message**. The two concepts are related, yet governed by separate rules.

Suppose the client signs:

```text
POST
/internal/orders
include=items&tenant=acme
x-client-id:worker-17
x-request-timestamp:2026-11-28T03:00:00Z
x-request-nonce:6f0a1c...
sha256:<digest-of-raw-body>
```

This is only an illustration of fields; a real protocol must specify **exact bytes**, field order, line endings, URI escaping/encoding rules, query sorting rules, which headers are signed, and how the digest is computed. Both client and server must implement a versioned canonicalization contract.

A request `POST /internal/orders?tenant=acme&include=items` may still match the same endpoint matcher, yet the signature is valid only if the verifier parses and normalizes the query per the contract. Do not treat query parameters as "irrelevant to the router" and therefore "not needing to be signed." For multi-tenant APIs, the tenant identity in the path/query/body must also be **bound to the authorized key/client**.

### Divergence Points Across Proxies or Gateways

| Factor | Impact on Matcher | Impact on Signature |
| --- | --- | --- |
| Rewriting prefix `/gateway/internal` to `/internal` | Server may see only the post-rewrite path | Client and server must agree on which path is signed |
| Encoded `%2F`, `+`, `..` path segments | Firewall/container may reject or normalize | Signing different representations breaks signatures or creates ambiguity |
| Context path / servlet path | MVC matcher requires accurate scope | Canonical URI must follow contract, not pattern guessing |
| Gateway adding/modifying headers | Header matchers (if any) may change result | Signed headers in the canonical request must remain stable |
| Body parser or middleware reading body early | Path matchers are usually unaffected | Digest must use exact body bytes; downstream must still read the body |

Never blindly trust `X-Forwarded-*` headers sent by internet clients. If the application needs forwarded information, accept it only from trusted proxies, configure the authentication boundary clearly, and test the real request path.

When the verifier reads the request body to compute the digest, design an appropriate wrapper/buffering mechanism with size limits so the controller can still read the body after authentication. `ContentCachingRequestWrapper` does not by default turn an already-consumed input stream into a replayable stream; test with real payloads.

## 7. Mistakes That Can Cause Bypasses

### 7.1. Matching by "Signature Header Present"

```java
// Flawed idea: requests without the header bypass the HMAC chain.
RequestMatcher wrong = request ->
    request.getHeader("X-Signature") != null;
```

When the header is omitted, the business route can fall into another chain. The safe rule is to select HMAC-required routes by method/path, then let the verifier reject requests missing the header. A fallback must still deny routes without a published policy.

### 7.2. Using `permitAll` to "Skip the Filter"

`permitAll()` controls **authorization**. It does not stop a custom filter from running earlier. If an endpoint must be public, place it outside the HMAC chain, or define controlled, thoroughly tested filter-skip rules.

### 7.3. Granting All Permissions on a Valid Signature

A valid signature proves the sender knows the corresponding secret and the signed contents were not modified under the contract. It **does not** prove the client has permission to modify every order/tenant. `Authentication` must carry server-derived authorities; `requestMatchers(...)` and resource-specific permission checks remain mandatory.

### 7.4. Checking Only Path While Ignoring HTTP Method

If a matcher `/internal/orders/**` covers all methods, policy management becomes error-prone as new endpoints are added. If a matcher covers only `POST` while a controller adds `PATCH` and no fallback blocks it, `PATCH` can slip through without HMAC. Manage method/path together as a contract and add tests whenever routes change.

### 7.5. Relying on Patterns for Replay Protection

Matchers do not handle timestamps, nonces, key rotation, or signature comparison. Replay protection requires **atomic** nonce recording scoped to key/client over an appropriate window, including across multiple instances. For idempotency needs, nonces/replay and idempotency keys serve distinct goals; do not conflate them.

### 7.6. Ignoring Error Dispatches, Async, and Duplicate Filter Registration

`OncePerRequestFilter` has specific rules for async/error dispatches and the scope of "once" per execution. Do not assume every dispatch is re-signed like a new HTTP request. Clearly define where original requests are checked, filter registration, and behavior during forward/error dispatches.

## 8. Testing RequestMatcher and HMAC Policy

You must test both **which chain a route selects** and **the authentication/authorization outcome**. `MockMvc` with the Spring Security filter chain tests the HTTP layer; add integration tests behind a proxy if production performs rewrites.

| Scenario | Expected Matcher/Chain | Expected Outcome |
| --- | --- | --- |
| `POST /internal/orders`, valid signature, key has `ORDERS_CREATE` | HMAC chain | Controller succeeds |
| `POST /internal/orders`, missing or invalid signature | HMAC chain | 401 |
| `POST /internal/orders`, valid signature but lacks `ORDERS_CREATE` | HMAC chain | 403 |
| `PUT /internal/orders/42`, valid signature, has `ORDERS_UPDATE` | HMAC chain | Controller succeeds |
| `PUT /internal/orders/42`, expired timestamp | HMAC chain | 401 |
| Same key/nonce replayed within the check window | HMAC chain | 401 or contract-defined replay error code |
| `GET /internal/orders` or `PATCH /internal/orders/42` | Fallback chain | Rejected |
| `POST /internal/orders/42` | Fallback chain | Rejected |
| Path with unusual encoding/slashes | Per firewall and route contract | Rejected if unsupported; never bypassed |
| Request via gateway with prefix rewrite | Correct chain post-rewrite | Verifier and client still match canonical request |

Example test for a request missing a signature:

```java
@Test
void createOrderWithoutSignatureIsUnauthorized() throws Exception {
    mockMvc.perform(post("/internal/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A-001\",\"quantity\":1}"))
        .andExpect(status().isUnauthorized());
}
```

For this test to be meaningful, the test setup must load the **real filter chain** and use an HMAC verifier that rejects missing headers. Do not use `@WithMockUser` as a substitute for signature checks in HMAC integration tests; that annotation does not prove the verifier ran. You can use a fake key registry and a fixed clock to generate valid signatures, test replay, and simulate different permissions across clients.

When debugging, enable Spring Security logging at an appropriate level in test environments to observe which chain/rule was selected. Log fields such as HTTP method, normalized route, masked keyId, and coded rejection reason; **never log shared secrets, sensitive canonical bodies, or expected signatures**.

## 9. Design Workflow for Projects

1. **Create an endpoint table** specifying method, path, client type, whether HMAC is mandatory, required authority, and default policy.
2. **Create `RequestMatcher`s from the route contract**, preferring a single reused declaration source for chain selection and authorization.
3. **Order specific chains before general chains**; include an explicit fallback and test unsupported methods/routes.
4. **Implement the HMAC verifier independently of matchers**: validate canonical bytes, key status/rotation, clock skew, timestamp, nonce, body digest, and replay rules.
5. **Attach verified `Authentication` with server-side authorities**, then enforce authorization at request matchers and at the data layer for specific resources/tenants.
6. **Test the method/path matrix along with signature variations**, including through proxies, URI encoding, request bodies, and `401`/`403` cases.

**Key takeaway:** RequestMatcher answers "which protection policy does this request enter?", the HMAC verifier answers "who sent the request and is the signed content valid?", and authorization answers "is that identity allowed to perform this action?". All three must align so that routes neither escape authentication nor receive overly broad permissions.
