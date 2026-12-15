# 403 Forbidden in HMAC Authentication: Valid Signature, Insufficient Permissions

## 1. Context and Objectives

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module teaches how to design HTTP request authentication using **HMAC with a shared secret**. Client and server agree on a **canonical request** consisting of the method, URI/query, signed headers, and/or body digest; the server verifies the signature, checks timestamp/nonce against replay, handles key rotation, and tests requests traversing a proxy/gateway. After authentication, the system must still decide whether the client is permitted to perform the requested operation.

That is why HTTP **403 Forbidden** matters. In an HMAC API, 403 typically indicates:

> The server has identified the client via a request with a valid signature, but the **authorization** policy does not allow the client to perform this action or access this resource.

For example: service `report-worker` properly signs a `POST /internal/payments` request, but its key/client is only granted read permission `PAYMENT_READ`. The server knows who the client is; it denies the request with **403 Forbidden** because it lacks `PAYMENT_CREATE`.

This lesson belongs to the **Error semantics** chapter and focuses on **403 Forbidden**. After completing this lesson, learners will be able to:

1. Confidently distinguish **authentication** failures (typically 401) from **authorization** failures (typically 403) in an HMAC protocol.
2. State the minimum conditions before returning 403: valid HMAC signature, valid timestamp/nonce, accepted key, authenticated principal, and a denying permission rule.
3. Use Spring Security's `GrantedAuthority`, `SecurityContext`, and `AccessDeniedHandler` to handle 403 intentionally.
4. Avoid leaking key, tenant, and resource details through 403 responses while still providing stable error codes for clients.
5. Test 403 across MVC/WebFlux, proxies/gateways, and service-layer authorization policies.

> **Scope:** Examples use Spring Security 6.x and Spring Boot 3.x; Java code is mostly Servlet/Spring MVC, accompanied by WebFlux integration. This is a lesson on **error semantics and authorization**, not a complete HMAC implementation specification.

## 2. Core Rule: A Valid HMAC Signature Does Not Equal Permission to Access

HMAC proves that the sender possesses the corresponding shared secret and that the **signed** parts of the request have not been altered per the contract. It does not by itself prove the client is allowed to:

- Create or delete a payment.
- Read all orders belonging to another tenant.
- Call system administration APIs.
- Use a key outside the service scope granted to that key.

To understand 403, three layers must be separated:

| Layer | Question to Answer | Example | Outcome |
| --- | --- | --- | --- |
| **Request integrity** | Are the canonical request, signature, timestamp, and nonce valid? | HMAC signature matches raw body and method/URI | Proceed; otherwise authentication fails |
| **Authentication** | Which client/service owns this valid key? | `keyId=report-key-2` belongs to `report-worker` | Build an authenticated `Authentication` |
| **Authorization** | Does the client have permission to perform this action on this resource/tenant? | `report-worker` only has `PAYMENT_READ` but calls POST | **403 Forbidden** |

Never construct authorities by trusting `X-Role: ADMIN` or any client-declared permission field simply because the HMAC is valid. Permissions must come from a **server-side** registry/policy bound to the verified principal; permissions on specific resources may require further checks at the service/domain layer.

### 2.1. Illustrative Scenario

Suppose client A is provisioned with:

```text
clientId = reconciliation-worker
tenantId = tenant-a
authorities = [PAYMENT_READ]
keyId = reconciliation-2026-b
keyStatus = ACTIVE
```

The client sends:

```http
POST /internal/payments HTTP/1.1
Content-Type: application/json
X-Hmac-Key-Id: reconciliation-2026-b
X-Hmac-Timestamp: 2026-11-28T03:00:00Z
X-Hmac-Nonce: 7a93f0e0-8a68-4ed1-a322-7eb08ae787a6
X-Content-SHA256: <digest>
X-Hmac-Signature: <signature>

{"tenantId":"tenant-a","amount":100000}
```

If the signature, timestamp, and nonce are valid, the server can create an `Authentication` for `reconciliation-worker` with authority `PAYMENT_READ`. `AuthorizationFilter` detects that the POST route requires `PAYMENT_CREATE` and denies it with **403**. Do not use 401 here because the client authenticated successfully.

If the same request had an invalid signature or a revoked key, that would be an **authentication failure**, typically returning 401. A valid client lacking write permission cannot “escalate” privileges merely by signing a write request properly.

## 3. Distinguishing 403 from Easily Confused HTTP Status Codes

| Scenario | Typically Used Code | Reason |
| --- | --- | --- |
| Missing/wrong HMAC signature, invalid key ID, revoked/expired key | **401 Unauthorized** | No accepted authenticated identity for the request |
| Timestamp outside window, used nonce, signature mismatches body | **401 Unauthorized** | Request failed HMAC/freshness/replay verification |
| Valid HMAC and principal, but missing `PAYMENT_CREATE` | **403 Forbidden** | Authentication succeeded; denied by permission policy |
| Authenticated principal does not belong to the payment's tenant | **403**, or **404** if intentionally hiding resources | Access to resource/tenant denied |
| Malformed JSON or missing required field after valid HMAC | **400 Bad Request** | Input formatting/validation error |
| Request body exceeds configured limit | **413 Content Too Large** | Payload limit, not access permission |
| Route/resource does not exist, when policy allows revealing | **404 Not Found** | Resource/route non-existent or hidden |
| Client exceeds rate limit | **429 Too Many Requests** | Traffic throttling mechanism |
| Replay store/key registry temporarily unavailable | **503 Service Unavailable** or 5xx per policy | Infrastructure error; must **fail closed**, never auto-accept |
| Unsupported HTTP method on a public endpoint | **405 Method Not Allowed** if routing policy permits | Wrong method; security policy may still reject before MVC |

The codes above represent a **typical design policy** for an HMAC API. In HTTP, 403 means the server understood the request but refuses to authorize it; the specification does not mandate it only appears after authentication. However, so HMAC clients can clearly distinguish causes and systems remain auditable, this lesson's convention is: **401 for failed authentication; 403 for an authenticated identity lacking permissions**.

### 3.1. Understanding HTTP 401 Properly

The name `401 Unauthorized` in HTTP is misleading: its primary meaning is the lack of valid **authentication credentials**. Under the HTTP authentication framework, a 401 response carries a `WWW-Authenticate` challenge matching the supported authentication scheme. If a design uses a custom HMAC scheme via `X-Hmac-*` headers, the challenge and client behavior must be explicitly specified; **do not mechanically return `WWW-Authenticate: Bearer` or `Basic`** if the API does not use those schemes.

A **403** response is not a prompt to re-sign with the same key. The client may need an administrator to grant permissions, use another authorized identity, or change the action. Automatically swapping nonce/timestamp and retrying a 403 request immediately will normally not resolve missing authority.

### 3.2. 403 and 404 When Resources Must Be Hidden

For sensitive resources, the backend may intentionally return **404** instead of **403** to avoid revealing the existence of a resource to an unauthorized principal. This must be a consistent policy per API group, not accidental behavior from an exception mapper.

For example, `GET /tenants/tenant-b/payments/P-1001` called by a client belonging only to `tenant-a` can be handled as “not found” under an anti-enumeration policy. Yet changing the status code does not replace authorization checks; response time, error detail, and query behavior must also be designed to prevent information leaks.

## 4. Sequence Producing 403 in Spring Security

```mermaid
flowchart TD
    A["HTTP request reaches HMAC security chain"] --> B{"Key, signature, timestamp, nonce valid?"}
    B -- "No" --> C["AuthenticationEntryPoint / 401"]
    B -- "Yes" --> D["Authenticated Authentication in SecurityContext"]
    D --> E{"Sufficient authority and resource/tenant permission?"}
    E -- "Permitted" --> F["Controller / service"]
    E -- "Insufficient permission" --> G["AccessDeniedException"]
    G --> H{"Principal considered anonymous/unauthenticated?"}
    H -- "Yes" --> C
    H -- "No" --> I["AccessDeniedHandler / 403"]
```

Key components:

| Component | Responsibility |
| --- | --- |
| `Authentication` | Holds principal, authenticated state, authorities |
| `SecurityContextHolder` | Holds SecurityContext during current Servlet processing |
| `AuthorizationFilter` | Applies `authorizeHttpRequests` rules to the request |
| `AuthorizationManager` | Decides whether to grant or deny access per policy |
| `AccessDeniedException` | Represents an authorization failure |
| `ExceptionTranslationFilter` | Translates downstream `AuthenticationException`/`AccessDeniedException` into corresponding HTTP responses |
| `AuthenticationEntryPoint` | Commences handling for unauthenticated requests, typically returning 401 |
| `AccessDeniedHandler` | Handles authenticated requests denied permission, typically returning 403 |

**Common pitfall:** `ExceptionTranslationFilter` is not guaranteed to catch an `AuthenticationException` thrown by a custom filter **placed before it**. The HMAC filter should invoke `AuthenticationEntryPoint` or handle 401 directly inside the filter when a signature is invalid. Conversely, permission failures from `AuthorizationFilter` are routed to `AccessDeniedHandler` when the principal is authenticated.

`@ControllerAdvice` generally does not handle 401/403 errors already responded to by the security filter chain **before** `DispatcherServlet`. For method-level authorization errors, the flow depends on the MVC exception resolver and how exceptions propagate back to filters; test both web and service layers rather than relying on a single handler.

## 5. Building Authentication and Permissions from a Trusted Source

Once the verifier has validated the key, signature, freshness, and nonce, the application can construct:

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

record HmacClientPrincipal(String clientId, String tenantId) {}

// The illustrative values below must be retrieved from a server-side
// registry/policy after successful HMAC verification; never take roles
// directly from an HTTP header.
HmacClientPrincipal principal =
    new HmacClientPrincipal("reconciliation-worker", "tenant-a");

Authentication authentication =
    UsernamePasswordAuthenticationToken.authenticated(
        principal,
        null,
        List.of(new SimpleGrantedAuthority("PAYMENT_READ"))
    );
```

If route `POST /internal/payments` requires `PAYMENT_CREATE`, the validly signed principal above still receives **403** because its authorities do not satisfy the condition. Notes:

- `hasAuthority("PAYMENT_CREATE")` matches the exact authority string without adding a prefix.
- `hasRole("ADMIN")` typically checks `ROLE_ADMIN` per Spring Security's default role prefix. Choose one convention and apply it consistently.
- `isAuthenticated() == true` indicates the authentication result, not sufficient permission for every route.
- In multi-tenant systems, both route authority and permissions on `tenantId`/resources must be checked. A valid signature from a tenant A client must never create transactions for tenant B merely by changing the body.

**Distinguishing key status and permissions:** A `REVOKED`/`EXPIRED` key is no longer an accepted credential, so the verifier fails (401 under this lesson's policy). An `ACTIVE` key with a valid HMAC where the principal lacks business permission yields 403. During key rotation, an old key still inside its acceptance window can authenticate; the client's permissions must still be checked independently.

## 6. Spring MVC Example: Configuring 403 with AccessDeniedHandler

Suppose the application exposes:

| Route | Requirement | When HMAC Is Valid but Authority Is Missing |
| --- | --- | --- |
| `POST /internal/payments` | `PAYMENT_CREATE` | 403 |
| `GET /internal/payments/{id}` | `PAYMENT_READ` | 403 |

Assume an `HmacVerifier` component exists that fully verifies the canonical request, body digest, key lifecycle, timestamp, and nonce, returning an authenticated `Authentication`. If the verifier reads the raw request body from the stream, a bounded wrapper/replay mechanism is needed so controllers can still read `@RequestBody`; that handling belongs to the verifier/filter layer and must be tested separately.

### 6.1. Defining the Interface and Custom Authentication Filter

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacVerifier {
    Authentication authenticate(HttpServletRequest request)
        throws AuthenticationException;
}
```

The filter places the authentication result into `SecurityContext` and lets authorization make the permission decision:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilter extends OncePerRequestFilter {

    private final HmacVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
        HmacVerifier verifier,
        AuthenticationEntryPoint entryPoint
    ) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        Authentication authenticated;

        try {
            authenticated = verifier.authenticate(request);
            if (authenticated == null ||
                !authenticated.isAuthenticated()) {
                throw new BadCredentialsException(
                    "HMAC authentication required"
                );
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

The filter **does not check `PAYMENT_CREATE`**; it only identifies the client. Do not map a missing authority to `BadCredentialsException`, as that would return 401 to a client with a valid signature. When the downstream `AuthorizationFilter` denies access, Spring Security invokes the access-denied mechanism.

If the authentication layer encounters an infrastructure error (e.g., nonce store unavailable), the verifier must **fail closed** without turning every `RuntimeException` into “invalid signature”. The HTTP status for outages and client-facing content require a dedicated policy; never let the request proceed simply because the nonce store is failing.

### 6.2. 403 Response Using Problem Details

JSON formatted per *Problem Details* can provide stable client error differentiation:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "The authenticated client is not allowed to perform this operation."
}
```

Do not return `"missingAuthority":"SUPER_ADMIN"`, lists of roles, key status, secrets, canonical strings, expected signatures, or sensitive transaction payloads. A `requestId` generated by trusted infrastructure may be added for operations log correlation.

Example helper sending static JSON without interpolating client data:

```java
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class SecurityProblemResponses {
    private SecurityProblemResponses() {}

    static void write(HttpServletResponse response, int code, String title)
        throws IOException {
        response.setStatus(code);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/problem+json");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
            "{\"type\":\"about:blank\",\"title\":\"" +
            title + "\",\"status\":" + code + "}"
        );
    }
}
```

The helper above must only be called with server-defined `title` constants such as `"Forbidden"` or `"Unauthorized"`; if dynamic details are needed, use a JSON serializer with a redaction policy. It only illustrates the format; production code can use `ProblemDetail`/a serializer for uniform responses.

### 6.3. AuthenticationEntryPoint and AccessDeniedHandler

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.access.AccessDeniedHandler;

@Configuration
class HmacErrorHandlers {

    @Bean
    AuthenticationEntryPoint hmacEntryPoint() {
        return (request, response, exception) -> {
            // Illustrative challenge for a custom API-specified HMAC scheme;
            // does not apply by default to every HMAC protocol.
            response.setHeader(
                "WWW-Authenticate",
                "HMAC realm=\"internal-api\""
            );
            SecurityProblemResponses.write(
                response, 401, "Unauthorized"
            );
        };
    }

    @Bean
    AccessDeniedHandler hmacDeniedHandler() {
        return (request, response, exception) ->
            SecurityProblemResponses.write(
                response, 403, "Forbidden"
            );
    }
}
```

`AuthenticationEntryPoint` handles unauthenticated failures, including invalid HMAC signatures. If the API does not use the `HMAC` scheme as defined in the example, design `WWW-Authenticate` and client documentation per the actual protocol; do not treat the `HMAC` name in the snippet as a universal interoperable scheme.

`AccessDeniedHandler` only runs for authorization denials routed to it by Spring Security; it does not catch every HTTP 403 emitted by proxies, Spring MVC, CORS, or business code.

### 6.4. Endpoint-Level Authorization in SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

@Configuration
class HmacPaymentSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacPaymentChain(
        HttpSecurity http,
        HandlerMappingIntrospector introspector,
        HmacVerifier verifier,
        AuthenticationEntryPoint hmacEntryPoint,
        AccessDeniedHandler hmacDeniedHandler
    ) throws Exception {
        var mvc = new MvcRequestMatcher.Builder(introspector);
        var create = mvc.pattern(
            HttpMethod.POST, "/internal/payments"
        );
        var read = mvc.pattern(
            HttpMethod.GET, "/internal/payments/{id}"
        );

        return http
            .securityMatcher(new OrRequestMatcher(create, read))
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(hmacEntryPoint)
                .accessDeniedHandler(hmacDeniedHandler))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(create).hasAuthority("PAYMENT_CREATE")
                .requestMatchers(read).hasAuthority("PAYMENT_READ")
                .anyRequest().denyAll())
            .addFilterBefore(
                new HmacAuthenticationFilter(verifier, hmacEntryPoint),
                UsernamePasswordAuthenticationFilter.class
            )
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

This example demonstrates the following points:

- The HMAC chain is selected by **method/path**, not by the presence of `X-Hmac-Signature`. Missing signatures still enter the HMAC chain and receive 401.
- The HMAC filter runs before authorization. When the verifier returns an authenticated `Authentication`, `AuthorizationFilter` checks authorities and uses `AccessDeniedHandler` to return 403 if insufficient.
- The fallback chain denies unpublished routes; the **final status code of the fallback** also depends on entry point configuration and whether the request is authenticated, so do not assume every `denyAll()` always returns 403.
- `STATELESS` ensures subsequent requests must be re-signed; it prevents turning one request's HMAC authentication into a session.
- `csrf.disable()` here applies only to stateless machine-to-machine APIs not relying on browser cookies. Do not disable CSRF on session/cookie-backed endpoints without dedicated design.
- Instantiating the filter directly inside `SecurityFilterChain` prevents Spring Boot from auto-registering a filter bean as a standalone servlet filter outside the security chain. If using a filter bean, control registration so it does not run twice.

## 7. 403 from Route Permissions vs. 403 from Resource Permissions

A real system often needs two authorization layers:

**HTTP route layer:** `hasAuthority("PAYMENT_READ")` decides whether the client may call the payment-reading endpoint category at all.

**Domain/resource layer:** Is the client allowed to read a specific payment belonging to that tenant? A key for `tenant-a` must not automatically read `tenant-b`'s payments, even if both clients hold general read authority.

Method-security policy example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class PaymentQueryService {

    @PreAuthorize(
        "hasAuthority('PAYMENT_READ') and " +
        "@paymentAccess.canRead(authentication, #paymentId)"
    )
    public PaymentDto getPayment(String paymentId) {
        // Look up and return business data.
        throw new UnsupportedOperationException("Example");
    }
}
```

This is an example policy expression; it requires enabling `@EnableMethodSecurity`, providing the `paymentAccess` bean, and implementing the actual `PaymentDto`/service. `paymentAccess` must use trusted tenant/resource data rather than comparing a caller-supplied header. In reactive systems, use the corresponding reactive method security mechanism.

If the method denies access, the request can receive 403 via method security and appropriate exception handling. Some applications choose 404 to conceal resource existence. That must be defined in the API contract so differences between “does not exist” and “exists without permission” do not leak data.

### 7.1. Permissions Can Change While a Key Remains Valid

An HMAC key may live for months, whereas a client's authorities can be revoked immediately. Do not bake permissions into the signature and treat them as valid indefinitely. Permissions must be queried from an up-to-date source or a cache with a clear invalidation policy.

A client signing properly after losing `PAYMENT_CREATE` receives **403** if its key remains active and its authenticated identity is valid; a revoked key yields **401** under the authentication policy. Operational logging should distinguish the two causes internally without disclosing key verification details to external clients.

## 8. WebFlux: 403 from Reactive AuthorizationWebFilter

In Spring WebFlux, identity propagates through the **Reactor Context** via `ReactiveSecurityContextHolder`—do not place it in a ThreadLocal `SecurityContextHolder` expecting reactive operators to see it.

An HMAC `WebFilter` or `AuthenticationWebFilter` verifies the request, constructs an authenticated `Authentication`, and attaches it to the pipeline:

```java
return chain.filter(exchange)
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authentication)
    );
```

This is a **snippet** that must only execute after the reactive verifier validates signature, key, timestamp, and nonce. `chain.filter(exchange)` must be composed in the same publisher; avoid manual `subscribe()` or `block()` calls on the Netty event loop.

If the controller/service subsequently lacks an authority, reactive authorization can return 403. Handlers can be configured as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.security.web.server.authentication.ServerAuthenticationEntryPoint;
import reactor.core.publisher.Mono;

@Bean
SecurityWebFilterChain reactiveHmacSecurity(
    ServerHttpSecurity http
) {
    ServerAccessDeniedHandler denied = (exchange, exception) -> {
        exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
        exchange.getResponse().getHeaders()
            .setCacheControl("no-store");
        return exchange.getResponse().setComplete();
    };

    ServerAuthenticationEntryPoint unauthorized =
        (exchange, exception) -> {
            exchange.getResponse().setStatusCode(HttpStatus.UNAUTHORIZED);
            return exchange.getResponse().setComplete();
        };

    return http
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.POST, "/internal/payments")
                .hasAuthority("PAYMENT_CREATE")
            .anyExchange().denyAll())
        .exceptionHandling(errors -> errors
            .authenticationEntryPoint(unauthorized)
            .accessDeniedHandler(denied))
        .build();
}
```

This example only shows **authorization and response handlers**: an HMAC authentication `WebFilter`/`AuthenticationWebFilter` must be added to the proper `SecurityWebFilterChain`, along with stateless `NoOpServerSecurityContextRepository`, specific matchers, and other chains before using it as a complete API. In WebFlux, requests do not traverse servlet filters or `HttpServletRequest`.

If returning a Problem Details body in a reactive response, serialize the DTO to JSON using `ServerHttpResponse.writeWith(...)` and `DataBufferFactory` properly; avoid calling blocking response writers. Never use a blanket `onErrorResume(...)` catching all controller exceptions and returning 401/403, as that masks business and infrastructure errors.

## 9. 403 Response Content: Consistent, Useful, and Non-Disclosing

Clients need to know the request was denied and may need an error code to guide handling. The server must preserve security boundaries.

### 9.1. Which Fields Should or Should Not Be Returned?

| Field | Recommendation | Reason |
| --- | --- | --- |
| HTTP status `403` | Mandatory for this case | Classifies permission failure |
| `Content-Type: application/problem+json` | Recommended if the API standardizes on Problem Details | Enables consistent client parsing |
| `type`, `title`, `status` | Static values per contract | Does not disclose permission details |
| `errorCode: ACCESS_DENIED` | Optional addition | Stable machine-readable code if agreed in API |
| `requestId` | Optional addition | Correlates with logs/traces; must sanitize value |
| `Cache-Control: no-store` | Worth considering for sensitive error responses | Avoids unnecessary caching of sensitive context |
| Secret/key material names and expected HMAC signature | **No** | Prevents leaking authentication data |
| Role lists, internal scopes, tenant existence/non-existence | **Avoid** | Limits resource/permission enumeration |
| Raw body or canonical request containing sensitive data | **No** | Prevents leaking business data |
| Stack traces, class/filter names, or database queries | **No** | Exposes implementation details |

When a client lacks permission, a generic message like `"Access denied"` or `"You do not have permission to perform this operation"` is usually sufficient. Detailed permission documentation can belong in admin docs or controlled support channels rather than responses to every caller.

### 9.2. 403 Does Not Mean “Retry in a Few Seconds”

With the same identity and unchanged permissions, retrying by only changing the timestamp/nonce will still result in 403. Clients should:

1. Check whether the action aligns with their granted functions and permissions.
2. Request permission provisioning through administrative workflows if needed.
3. Switch to another **validly authorized** identity/key if the application holds multiple identities and policy permits.
4. Never automatically spam retries or send multiple signature variants to “get past” a 403.

If the server temporarily rejects requests due to rate limits, use `429` with an appropriate retry policy; if the permission/nonce store dependency is in an outage, classify 5xx per policy and fail closed. That way clients follow the right retry behavior for each failure type.

## 10. Common Mistakes That Cause Incorrect 403 Responses

### 10.1. Catching Every AuthenticationException and Returning 403

`AuthenticationException` represents an authentication failure. If the HMAC signature is wrong, timestamp is expired, or key is revoked, the response is normally 401 per contract. Turning it into 403 prevents the client from realizing it needs to re-sign/change credentials and complicates troubleshooting.

**Fix:** Have the HMAC filter handle authentication via `AuthenticationEntryPoint`; reserve `AccessDeniedHandler` for authorization denials on authenticated principals.

### 10.2. Catching Every AccessDeniedException and Returning 401

If the signature is valid but the client lacks `PAYMENT_CREATE`, returning 401 misleads the client into thinking its key/timestamp/signature is wrong. The client may flood retries with fresh nonces and continue getting blocked.

**Fix:** Do not clear `Authentication` or mark the principal unauthenticated merely to alter the HTTP status; preserve the verifier's outcome and let authorization handle missing permissions.

### 10.3. Using permitAll to Avoid 403

`permitAll()` may allow an endpoint to bypass authorization checks, while the HMAC filter still runs depending on configuration. Using `permitAll()` just to “let the request reach the controller” easily creates a bypass if the controller lacks permission checks.

**Fix:** Configure matchers, the authentication filter, and `authorizeHttpRequests` per the endpoint contract; routes requiring HMAC must remain protected even when a client omits the signature header.

### 10.4. Assuming a 403 from CSRF Means Missing HMAC Permission

In an app with CSRF protection, a POST request may receive 403 due to a missing/invalid CSRF token **before** reaching business authorization. This does not prove the HMAC was valid and authority was missing.

**Fix:** For stateless machine-to-machine chains not using cookies, configure CSRF appropriately; for browser/cookie endpoints, keep CSRF enabled. Inspect internal cause codes rather than looking only at the status code.

### 10.5. Gateway Returning 403 Before Backend Verifies HMAC

A WAF, gateway ACL, IP allowlist, or CORS policy may return 403 before the request ever reaches the application. The backend will have no corresponding verifier logs; the client sees the same status code, but the root cause is different.

**Fix:** Correlate request IDs between gateway and backend, distinguish internal error codes, and verify policies at each hop. Never explain every 403 response as a missing `GrantedAuthority`.

### 10.6. Forgetting Tenant/Resource Checks

A valid signature and sufficient route authority can still permit operations on the wrong tenant if you only check `hasAuthority("PAYMENT_READ")`. That is a lack of **object-level authorization**, not a lack of HMAC.

**Fix:** Have services enforce resource ownership/tenant scope from trusted data and design 403/404 responses appropriately. Write dedicated tests for cross-tenant access.

### 10.7. Using Client-Sent Role or Permission Headers as Authorities

For example, `X-Role: PAYMENT_CREATE` might be signed, yet it is still **chosen by the caller**. If the server directly uses that value as a `GrantedAuthority`, any client holding a valid secret could self-escalate privileges.

**Fix:** Authorities must originate from a server-side registry/policy bound to the verified key/client; signing a field only prevents tampering in transit—it does not prove the legitimacy of an authorization grant.

### 10.8. Mishandling Permissions After Key Rotation

An old key within its acceptance window may authenticate successfully even though the client's permissions have changed. If the application caches authorities too long, 403 may arrive late or fail to trigger.

**Fix:** Decouple key lifecycle policy from permission lifecycle; retrieve key status and permissions from managed data sources with appropriate cache invalidation/TTLs.

## 11. Testing 403 Behavior from Verifier to Controller

### 11.1. Designing a Three-Layer Test Matrix

| Request / Client State | Authentication | Authorization | Expected HTTP |
| --- | --- | --- | --- |
| Valid HMAC, client has `PAYMENT_CREATE`, same tenant | PASS | PASS | 2xx/201 per business logic |
| Valid HMAC, client only has `PAYMENT_READ`, calls POST | PASS | FAIL | **403** |
| Valid HMAC, has `PAYMENT_CREATE`, but resource belongs to another tenant | PASS | FAIL | **403** or **404** per policy |
| Valid HMAC, client has `PAYMENT_READ`, allowed GET call | PASS | PASS | 2xx per business logic |
| HMAC wrong by one byte | FAIL | Does not reach permission check | **401** |
| Missing signature/key ID | FAIL | Permission not checked | **401** |
| Revoked key or outside rotation window | FAIL | Permission not checked | **401** |
| Expired timestamp / clock skew too far ahead | FAIL | Permission not checked | **401** |
| Replayed nonce already accepted | FAIL | Permission not checked | **401** per contract |
| Valid HMAC, but malformed JSON syntax | PASS | PASS if permitted | **400** when MVC fails to parse |
| Body exceeds limit | Does not need full verify | Permission not checked | **413** |
| Exceeds quota/rate limit | Depends on limiter position | Depends on pipeline | **429** |
| Gateway/WAF blocks before entering app | Backend verifier does not run | Backend authz does not run | Gateway-defined code, possibly 403 |
| Proxy alters path, signed headers, or body causing HMAC mismatch | FAIL | Permission not checked | **401** or gateway error per contract |
| Client permission just revoked, key still active | PASS | FAIL | **403** |

### 11.2. Unit Test: Authenticated but Lacking Authority

To specifically test the security chain's 403 logic, you can use a fake HMAC verifier returning an authenticated `Authentication`. This test does not test the HMAC algorithm; its job is to prove authorization is not bypassed.

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void validIdentityWithoutCreateAuthorityGets403() throws Exception {
    when(verifier.authenticate(any())).thenReturn(
        UsernamePasswordAuthenticationToken.authenticated(
            "reconciliation-worker",
            null,
            List.of(new SimpleGrantedAuthority("PAYMENT_READ"))
        )
    );

    mockMvc.perform(post("/internal/payments")
            .contentType("application/json")
            .content("{\"amount\":100000}"))
        .andExpect(status().isForbidden());
}
```

This is a snippet **inside a JUnit test class** already configured with `MockMvc`, a fake/mock `verifier`, and the real Spring Security filter chain. It verifies the meaning of 403, though it is insufficient to prove signatures are verified. Integration HMAC tests must use signatures generated from fixtures over the canonical request and safe test keys.

### 11.3. Integration Test: Preserving the 401/403 Distinction

With `MockMvc` or `WebTestClient` running alongside the real Security filter chain, include at least:

1. Send the **same method/path/body** with valid signatures from two clients having different authority sets. The authorized client gets 2xx; the unauthorized client gets 403.
2. Keep the authorized client/key, but intentionally modify the signature, body, or canonical query. The result must be 401 per HMAC policy, not 403.
3. Replay a nonce with the same key across multiple backend instances. The replay must be blocked by the shared nonce store; do not create an `Authentication` only to return 403.
4. Test key state during rotation: a valid old key authenticates while still subject to authorization checks; an expired key is rejected at the authentication layer.
5. Test requests traversing a gateway performing URI/header rewrites, CORS, and WAF: identify which layer actually emits the response. Dropped headers may yield 401 from the backend; proactive gateway denials may yield other status codes.
6. Verify responses never contain expected signatures, secrets, raw request bodies, sensitive resource state, or internal authority lists.
7. Verify logs/traces attach the right request ID and internal error code; ensure logs do not leak HMAC data or get overwritten by forged correlation headers.

Do not rely solely on `@WithMockUser` to claim HMAC works: that annotation builds an `Authentication` without executing the HMAC verifier. It may be used to test authorization in a clearly scoped unit/slice test, yet integration tests still need real signed HTTP requests.

## 12. Operating and Monitoring 403 Errors

### 12.1. Separating Internal Error Codes from Public Details

On the backend, structured cause codes can be recorded:

```text
AUTHN_SIGNATURE_INVALID
AUTHN_KEY_REVOKED
AUTHN_TIMESTAMP_EXPIRED
AUTHN_NONCE_REPLAY
AUTHZ_MISSING_AUTHORITY
AUTHZ_TENANT_DENIED
AUTHZ_RESOURCE_DENIED
EDGE_POLICY_DENIED
```

These codes help distinguish HMAC incidents from permission issues; they do not have to be exposed in full to clients. A 403 response may return only `ACCESS_DENIED`, while internal logs with redacted identifiers and the request ID record `AUTHZ_MISSING_AUTHORITY`.

### 12.2. Which Metrics Are Useful?

- 401/403 rates by route template and suitably anonymized/low-cardinality client group.
- Denials broken down by authority, tenant, resource, and key revocation (internal metrics).
- Correlation between new policy deployments, key rotations, and 403 spikes.
- Ratio of 403 responses from the gateway vs. the backend.
- Permission check latency, permission cache state, and permission policy updates.

Never put full key IDs or request bodies into metric labels, as doing so both poses a disclosure risk and creates high cardinality. Use only the data needed to detect misconfigurations, revoked permissions, or abnormal API calling patterns.

### 12.3. Retries and Client Experience

An HMAC SDK should branch behavior by status code:

| Status | Typically Appropriate Client Behavior |
| --- | --- |
| 401 | Re-check key/signature, timestamp, nonce, and canonical request contract; do not retry infinitely |
| **403** | Stop automatic retries; verify permissions and client scope or request permissions through administrative workflow |
| 404 | Handle per non-existent/hidden resource policy |
| 429 | Back off per contract and `Retry-After` if provided |
| 503 | Bounded/backoff retries if business logic allows; never bypass authentication |

For write requests, every retry must account for **idempotency**, server-side processing status, and a fresh nonce. Do not equate an idempotency key with an anti-replay nonce. A 403 due to missing permissions is not a scenario where retries can bypass access control.

## 13. Workflow for Designing 403 in an HMAC API

1. **Identify every endpoint requiring HMAC** and its required authority by method/path. Define a clear fallback for unpublished routes.
2. **Verify HMAC independently:** canonical request, body digest, key status/rotation, timestamp, and atomic nonce check. Failures here follow the authentication branch.
3. **Construct `Authentication` from a trusted registry:** principal, tenant, and authorities are server-determined; strip sensitive credentials from `SecurityContext`.
4. **Apply Spring Security authorization** such as `hasAuthority(...)`, method security, and service-layer tenant/resource checks.
5. **Standardize error mapping:** `AuthenticationEntryPoint` for 401, `AccessDeniedHandler` for 403; separately define 404 resource hiding, 429 rate limiting, and 5xx infrastructure failures.
6. **Standardize responses:** proper HTTP status, stable JSON error body, appropriate `Cache-Control`, and no leaked secrets or sensitive permission details.
7. **Test end-to-end:** valid signature lacking permissions must yield 403; invalid signature/replay must be rejected during authentication; test both gateway and backend.
8. **Observe and operate:** log redacted cause codes, use trusted request IDs, monitor permission changes/key rotation, and do not auto-retry 403 requests.

**Key takeaway:** **403 Forbidden** in an HMAC API is typically the result of **authorization denial after authentication has succeeded**. A valid signature only allows the server to verify the client and signed request components; it grants no permission to execute operations. Let the HMAC verifier determine *who is calling*, let Spring Security and domain policies determine *what the caller is allowed to do*, and return consistent, safe, and testable status codes.
