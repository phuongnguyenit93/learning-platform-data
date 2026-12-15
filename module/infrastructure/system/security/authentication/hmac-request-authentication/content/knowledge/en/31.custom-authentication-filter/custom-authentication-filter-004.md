# Creating an Authentication Token in a Custom Authentication Filter for HTTP HMAC

## 1. Learning Objectives

When an integration system sends an HTTP request signed with HMAC, the server must verify the shared secret indirectly via a signature over a **canonical request**. The signing contract may include the HTTP method, URI, query, certain headers, the body content, or a hash of the body. The server must also verify the timestamp and nonce to mitigate replay attacks and determine which keys are still valid during key rotation.

Spring Security needs an object describing the result of that process so that downstream components know **who is calling the API, whether they have been authenticated, and what permissions they have been granted**. That object implements the `Authentication` interface; in this lesson, it is called an **authentication token**. This is the topic **Creating an authentication token** in the **Custom authentication filter** chapter of the HMAC request authentication module.

After this lesson, learners will be able to:

- Distinguish an **unauthenticated** authentication token from an **authenticated** token and know when each type may be created.
- Create a custom token type based on `AbstractAuthenticationToken` that manages `principal`, `credentials`, `authorities`, and the `authenticated` flag.
- Wire `OncePerRequestFilter`, `AuthenticationManager`, `AuthenticationProvider`, and `SecurityContextHolder` together in an HMAC authentication flow.
- Ensure authorities come from server-side policy, bind the correct client/tenant, protect signed data, and block replay attacks.
- Test success cases, invalid signatures, insufficient permissions, gateway issues, and key rotation.

## 2. What Is an Authentication Token Really?

In Spring Security, `Authentication` serves both as the **authentication request** passed to `AuthenticationManager` and as the **authentication result** returned by the manager upon success.

Key methods:

| Component of `Authentication` | Role | Example value in HMAC |
| --- | --- | --- |
| `getPrincipal()` | Claimed or verified identity | Before: untrusted `keyId`; after: `HmacPrincipal(clientId, tenantId)` |
| `getCredentials()` | Data used to verify identity | Before: signature, timestamp, nonce, and canonical bytes; after: `null` |
| `getAuthorities()` | Set of granted permissions | Before: empty; after: `ORDER_READ`, `ORDER_CREATE` |
| `isAuthenticated()` | Authentication state of the token | Before: `false`; after: `true` |
| `getDetails()` | Additional context if needed | Non-sensitive request info or a controlled details object |

A token is **not** a JWT, is not necessarily an HTTP header string, and does not itself prove a valid HMAC signature. It is a **Java object** inside the server process used by Spring Security to represent an authentication request or result.

Suppose client `partner-a` signs the request `GET /integrations/orders/17`:

1. The filter extracts the HMAC information; the initial token carries `keyId` and the signing data, with `authenticated=false`.
2. `AuthenticationManager` delegates the token to the appropriate `AuthenticationProvider`.
3. The provider asks the verifier to check the signature, canonical request, timestamp, and nonce, and look up the key registry.
4. After verification, the provider looks up the client/tenant policy, creates a new token with `authenticated=true`, and attaches the `GrantedAuthority` instances issued by the server.
5. The filter places the resulting token into `SecurityContext`; authorization rules check `hasAuthority` and resource constraints.

```mermaid
flowchart TD
    A["HTTP request + HMAC headers"] --> B["Custom authentication filter"]
    B --> C["HmacAuthenticationToken\nauthenticated=false"]
    C --> D["AuthenticationManager"]
    D --> E["HmacAuthenticationProvider"]
    E --> F{"HMAC + timestamp + nonce\n+ key valid?"}
    F -- "No" --> X["AuthenticationException → 401"]
    F -- "Yes" --> G["Look up client policy from server"]
    G --> H["HmacAuthenticationToken\nauthenticated=true + authorities"]
    H --> I["SecurityContextHolder"]
    I --> J{"Rules and tenant allow?"}
    J -- "No" --> Y["403 or 404 per policy"]
    J -- "Yes" --> K["Controller / Service"]
```

> Only set `isAuthenticated=true` after the request has been fully verified. A `keyId`, `clientId`, or role sent by the client in a header is not yet a trusted identity or permission.

## 3. Choosing a Token Type: Built-in or Custom?

Spring Security provides `UsernamePasswordAuthenticationToken` with `unauthenticated(...)` and `authenticated(...)` factories. It can be used for minimal examples:

```java
// Illustrates the two states only; this token is named for username/password.
Authentication requestToken =
        UsernamePasswordAuthenticationToken.unauthenticated(
                "key-2026-01", "signature-base64");

Authentication resultToken =
        UsernamePasswordAuthenticationToken.authenticated(
                new HmacPrincipal("partner-a", "tenant-a"),
                null,
                List.of(new SimpleGrantedAuthority("ORDER_READ")));
```

For HMAC, using a dedicated class such as `HmacAuthenticationToken` makes it clear that credentials are **per-HTTP-request evidence** rather than a login password; it also makes it easier to constrain pre-/post-authentication states and avoid confusing client-claimed data with server-verified data.

**Required characteristics of a custom token:**

- Extend `AbstractAuthenticationToken` and implement `getPrincipal()` and `getCredentials()`.
- Unauthenticated stage: no trusted authorities, `isAuthenticated=false`.
- Authenticated stage: principal is the verified identity, credentials are erased, authorities come from the server registry/policy.
- Disallow arbitrarily calling `setAuthenticated(true)` to turn an unverified token into an authenticated one.
- Do not store the shared secret in the token or include the signature, canonical request, or nonce in `toString()`/logs.

## 4. Data Model for the HMAC Token

The example assumes the client sends the fields `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. Header names and how signed content is canonicalized must be explicitly specified in the contract between both parties; this is not a universal header standard for every HMAC API.

```java
// Information presented by the client and canonical bytes constructed by the server.
// The parser must determine method, URI, query, signed headers, and body per the signing contract.
public record SignedRequest(
        String keyId,
        String timestamp,
        String nonce,
        String signature,
        byte[] canonicalBytes
) {
    public SignedRequest {
        canonicalBytes = canonicalBytes.clone();
    }

    @Override
    public byte[] canonicalBytes() {
        return canonicalBytes.clone();
    }
}

// Identity verified and issued by a trusted authentication component.
public record HmacPrincipal(String clientId, String tenantId) {}
```

`SignedRequest` is only the data to be verified. `keyId` initially is the key name **self-declared** by the client. The server-side registry must look up the matching secret/key version, check the key status, verify the signature, and determine the client/tenant owning that key. Because `byte[]` is mutable, the example explicitly clones `canonicalBytes` in both the constructor and the accessor.

Constructing `canonicalBytes` must follow a consistent **byte-level** rule: character encoding, uppercase method, path/query, parameter ordering, which headers are signed, whitespace, body hash, and line endings. Never automatically use `request.toString()` as the signed string. The timestamp/nonce fields must also be within the scope of tamper protection under the signing contract.

## 5. Implementing a Two-State `HmacAuthenticationToken`

The class below separates creation of an **unauthenticated** token (`unauthenticated`) from an **authenticated** token (`authenticated`). Both factories return the same type but carry different data and responsibilities.

```java
import java.util.Collection;
import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;

public final class HmacAuthenticationToken
        extends AbstractAuthenticationToken {

    private final Object principal;
    private Object credentials;

    private HmacAuthenticationToken(SignedRequest signedRequest) {
        super(List.of());
        this.principal = signedRequest.keyId(); // Not yet verified!
        this.credentials = signedRequest;
        super.setAuthenticated(false);
    }

    private HmacAuthenticationToken(
            HmacPrincipal principal,
            Collection<? extends GrantedAuthority> authorities) {
        super(authorities);
        this.principal = principal;
        this.credentials = null;
        super.setAuthenticated(true);
    }

    public static HmacAuthenticationToken unauthenticated(
            SignedRequest signedRequest) {
        return new HmacAuthenticationToken(signedRequest);
    }

    // Only trusted server authentication code may call this factory.
    public static HmacAuthenticationToken authenticated(
            HmacPrincipal principal,
            Collection<? extends GrantedAuthority> authorities) {
        return new HmacAuthenticationToken(principal, authorities);
    }

    @Override
    public Object getPrincipal() {
        return principal;
    }

    @Override
    public Object getCredentials() {
        return credentials;
    }

    @Override
    public void eraseCredentials() {
        super.eraseCredentials();
        credentials = null;
    }

    @Override
    public void setAuthenticated(boolean authenticated) {
        if (authenticated) {
            throw new IllegalArgumentException(
                    "Cannot mark token as authenticated directly");
        }
        super.setAuthenticated(false);
    }
}
```

**Why does the constructor call `super.setAuthenticated(true)`?** That is the only branch intentionally used by the factory creating the authentication result, after the provider has called the verifier and looked up the policy. Overriding `setAuthenticated(...)` rejects any other caller trying to flip the flag on an existing token. Do not turn the `authenticated(...)` factory into a function that accepts unverified data directly from an HTTP request.

`AbstractAuthenticationToken` already stores authorities and provides much of the basic behavior. For stricter requirements, the application can restrict visibility of the authenticated factory so that only the internal provider can use it.

The pre-authentication token holds `SignedRequest` in credentials and therefore contains sensitive request data. Keep it only for the duration needed for verification, and do not include it in logs, exception messages, sessions, or HTTP responses. The result token has `credentials=null` and a safe principal for authorization checks.

## 6. Creating the Result Token in `AuthenticationProvider`

The provider is the right place to transition from an unauthenticated token to an authenticated token. For illustration, assume the application defines three components with the following contracts:

```java
// Verifier checks HMAC, timestamp, nonce, key rotation, and returns a trusted identity.
public record VerifiedClient(String clientId, String tenantId) {}

public interface HmacVerifier {
    VerifiedClient verify(SignedRequest request);
}

// Server-managed policy; method must reject inactive clients.
public record ClientPolicy(java.util.Set<String> permissions) {}

public interface ClientPolicyStore {
    ClientPolicy requireActive(String clientId, String tenantId);
}
```

For the HMAC verifier, the `verify(...)` contract must ensure: looking up the exact key by `keyId`, accepting valid key versions during rotation, computing HMAC from **canonical bytes** and the server-side secret, comparing the signature in a timing-safe manner, enforcing clock skew limits, and preventing nonce reuse with an atomic write-once operation with TTL. Any authentication error must be translated into an appropriate `AuthenticationException` without leaking secrets or signals that allow key enumeration.

```java
import java.util.List;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public final class HmacAuthenticationProvider
        implements AuthenticationProvider {

    private final HmacVerifier verifier;
    private final ClientPolicyStore policies;

    public HmacAuthenticationProvider(
            HmacVerifier verifier,
            ClientPolicyStore policies) {
        this.verifier = verifier;
        this.policies = policies;
    }

    @Override
    public Authentication authenticate(Authentication authentication) {
        if (!(authentication instanceof HmacAuthenticationToken token)
                || token.isAuthenticated()
                || !(token.getCredentials() instanceof SignedRequest request)) {
            throw new BadCredentialsException("Invalid HMAC request");
        }

        VerifiedClient verified = verifier.verify(request);
        ClientPolicy policy = policies.requireActive(
                verified.clientId(), verified.tenantId());

        List<GrantedAuthority> authorities = policy.permissions()
                .stream()
                .map(name -> (GrantedAuthority) new SimpleGrantedAuthority(name))
                .toList();

        return HmacAuthenticationToken.authenticated(
                new HmacPrincipal(verified.clientId(), verified.tenantId()),
                authorities);
    }

    @Override
    public boolean supports(Class<?> authenticationType) {
        return HmacAuthenticationToken.class
                .isAssignableFrom(authenticationType);
    }
}
```

The provider **does not blindly trust** the identity, tenant, or permissions sent in the request. It receives `VerifiedClient` from the verifier after verification, then retrieves `ClientPolicy` from the server. If the client/key/tenant is invalid, both the verifier and policy store must **fail closed**. In production implementations, the provider should normalize registry lookup errors, expired keys, and malformed data into authentication errors that do not reveal the specific reason to the client.

`AuthenticationManager` can be configured using `ProviderManager`:

```java
@Bean
AuthenticationManager hmacAuthenticationManager(
        HmacAuthenticationProvider hmacProvider) {
    return new ProviderManager(List.of(hmacProvider));
}
```

The illustrative code snippets use Java supporting `record` and modern Spring Security configuration style; imports are listed only where helpful. `HmacVerifier`, `ClientPolicyStore`, and the parser shown later are application abstractions that must be implemented according to the actual signing contract.

## 7. Placing the Token into `SecurityContext` in a Custom Filter

The filter runs before Spring Security evaluates authorization rules. For an HMAC-only API, the filter typically extends `OncePerRequestFilter`, constructs the input token, invokes `AuthenticationManager`, and places the returned token into a new `SecurityContext`.

```java
public final class HmacAuthenticationFilter extends OncePerRequestFilter {
    private final SignedRequestParser parser;
    private final AuthenticationManager authenticationManager;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            SignedRequestParser parser,
            AuthenticationManager authenticationManager,
            AuthenticationEntryPoint entryPoint) {
        this.parser = parser;
        this.authenticationManager = authenticationManager;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        Authentication authenticated;
        try {
            SignedRequest signed = parser.parse(request);
            Authentication candidate =
                    HmacAuthenticationToken.unauthenticated(signed);
            authenticated = authenticationManager.authenticate(candidate);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex); // Example: HTTP 401
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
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

`SignedRequestParser` is an application-defined interface, for example having `SignedRequest parse(HttpServletRequest request)`. The parser must throw `AuthenticationException` when signing headers are missing/invalid, or when timestamp format, signature, or body size violates the allowed bounds. I/O and request-wrapper errors must be handled separately by error type; do not assume every exception is an `AuthenticationException`.

Why does the filter **not** create the `authenticated` token itself? Because it is only responsible for reading the HTTP request and delegating verification to the manager/provider. If the filter immediately created an authenticated token solely from `X-Key-Id` or `X-Signature`, all HMAC verification would be bypassed.

The filter snippet above assumes it is attached **only to the SecurityFilterChain dedicated to the HMAC API**, such as `/integrations/**`. If the same filter applies across multiple chains, request selection conditions must be added so it does not interfere with login endpoints or non-HMAC APIs. The filter class should also not be registered a second time at the servlet container level.

**Body note:** if the parser reads the body to construct canonical bytes, the request reaching the controller must still be readable, typically via a size-bounded byte-caching wrapper. Avoid constructing the canonical request from a body already transformed by a serializer, gateway, or content decoding unless both sides agreed on it.

## 8. Configuring Authorization After Authentication

Example chain protecting only `/integrations/**`, maintaining no HTTP session, and requiring different authorities for GET and POST:

```java
@Bean
SecurityFilterChain hmacSecurityChain(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter) throws Exception {
    return http
            .securityMatcher("/integrations/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/integrations/orders/**")
                        .hasAuthority("ORDER_READ")
                    .requestMatchers(HttpMethod.POST, "/integrations/orders")
                        .hasAuthority("ORDER_CREATE")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    hmacFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

The `csrf.disable()` configuration here is only a conditional choice for a machine-to-machine API that does not use session cookies for authentication. Cookie-based web applications require separate CSRF evaluation. If there are other endpoints outside `/integrations/**`, they must have appropriate chains. For applications with multiple SecurityFilterChains, matcher ordering and coverage must be managed.

**Authorization examples:**

| HMAC Client | Server Policy | Request | Result |
| --- | --- | --- | --- |
| `report-reader` | `ORDER_READ` | GET order belonging to granted tenant | Passes authority check |
| `report-reader` | `ORDER_READ` | POST create order | `403 Forbidden` |
| `order-writer` | `ORDER_READ`, `ORDER_CREATE` | POST create order for correct tenant | Passes authority check |
| `order-writer` | `ORDER_READ`, `ORDER_CREATE` | DELETE order | Rejected by `denyAll` |
| Any client | Any | Invalid HMAC or reused nonce | `401 Unauthorized` |

The `ORDER_READ` authority does not mean reading every tenant. The service/repository must still scope resources by `tenantId` obtained from the **verified** `HmacPrincipal`, and may also need to check ownership or resource attributes. `Authentication` proves the authentication outcome; `GrantedAuthority` provides data for authorization decisions.

## 9. Design Pitfalls When Creating Tokens

### 9.1. Setting the Authenticated Flag Too Early

**Incorrect:**

```java
// DANGEROUS: client-declared keyId does not prove identity.
Authentication token = UsernamePasswordAuthenticationToken.authenticated(
        request.getHeader("X-Key-Id"), null,
        List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
SecurityContextHolder.getContext().setAuthentication(token);
```

In this approach, any client sending a `keyId` could be treated as authenticated and granted administrative privileges. Only the provider/verifier may create an authenticated result after complete verification.

### 9.2. Trusting Authorities in Headers

A header such as `X-Role: ADMIN`, `X-Tenant: tenant-b`, or body `"permissions": ["ORDER_CREATE"]` does not directly grant permissions in the token, even if that data is HMAC-signed. The signature proves possession of the key and integrity of the signed portion; the server must still verify whether the client holds the **required permission** and is accessing an **authorized tenant**.

### 9.3. Failing to Handle Replay and Clock Skew

The signature of an old request remains valid as long as the secret has not changed. The verifier must enforce a time window based on the signed timestamp and record single-use nonces atomically in a shared store when multiple instances exist. The replay-prevention key is typically scoped at minimum to the identity/key and contract scope, with a TTL covering the request acceptance window. Do not rely solely on per-machine local cache in a multi-node system.

### 9.4. Inconsistency Across Proxy/Gateway

If the client signs `/api/v1/orders?a=1&b=2` but the gateway alters the path, query order, Host, or a signed header before the backend verifies it, the two sides may build different canonical bytes. The contract must specify which request-target is signed, which headers the proxy is allowed to modify, and where the trust boundary lies for forwarded headers. Do not directly trust `X-Forwarded-*` from the Internet unless the gateway strips and re-establishes those headers.

### 9.5. Key Rotation and Revocation

`keyId` helps the verifier locate the right key version in the registry. During rotation, multiple keys may be valid concurrently, but each key must map to its authorized identity/policy. Key or client revocation must take effect across authentication components; policy and key caches must have appropriate TTLs or invalidation mechanisms. Do not automatically grant new permissions to a client simply because the client rotated to a new key.

### 9.6. Error Handling and HTTP Status Codes

For an HMAC-only API, requests with missing signatures, bad signatures, expired timestamps, or reused nonces typically return `401` via `AuthenticationEntryPoint`; authenticated requests lacking permissions typically return `403` via authorization handling. Keep client-facing messages generic enough to avoid revealing secrets, key existence, or policy details. If the policy hides cross-tenant resources, the service may return `404` when a resource is not found within the tenant scope.

### 9.7. Avoiding Credential Retention or Leakage

An unauthenticated token may contain the signature and canonical bytes; do not store it in a session, log the raw token, or embed that data in exceptions. Avoid storing the shared secret in `principal`, `credentials`, or `details`. For observability, log only the request correlation ID, verified `clientId`, normalized error reason, and access decision outcome.

## 10. Hands-on Exercise

Design `POST /integrations/orders` and `GET /integrations/orders/{id}` for two clients:

- `partner-reporting` belonging to `tenant-a`, granted `ORDER_READ`.
- `partner-fulfillment` belonging to `tenant-b`, granted `ORDER_READ` and `ORDER_CREATE`.

Implementation requirements:

1. Define `SignedRequest` containing HMAC evidence per the signing contract; the initial `keyId`, timestamp, nonce, and signature from the request are untrusted data.
2. Implement `HmacAuthenticationToken` with two factories: an `authenticated=false` request token and an `authenticated=true` result token carrying `HmacPrincipal`.
3. Create an `AuthenticationProvider` that calls the verifier and policy store. Ensure every failure path throws an authentication error rather than assigning default authorities.
4. Write a `OncePerRequestFilter` that parses the request, invokes `AuthenticationManager`, places the result token into `SecurityContext`, and clears the context after the request.
5. Configure `hasAuthority` and scope repository queries by the tenant from the principal. Add tests for the scenarios below.

| Test Case | Expected Token and Response |
| --- | --- |
| `partner-reporting` properly signs GET in `tenant-a` | Authenticated token with `ORDER_READ`; access succeeds if resource exists |
| `partner-reporting` properly signs POST | Token has `ORDER_READ` but gets `403` due to missing `ORDER_CREATE` |
| `partner-fulfillment` properly signs POST in right tenant | Token has `ORDER_CREATE`; reaches business logic |
| Header missing signature, wrong signature, or revoked key | No authenticated token created; `401` |
| Replaying previously used timestamp/nonce | `401`, no second side effect |
| `tenant-a` attempts to access `tenant-b` order | Not visible or forbidden, no data leaked |
| Adding `X-Role: ADMIN` to validly signed request | Authorities still follow server policy only |
| Key rotation while old key is still valid | Authenticated under client policy during overlap window |
| Old key revoked | Request using old key gets `401` |
| Gateway modifies path/header within signed scope | Verifier detects mismatch or canonicalization contract defines explicit handling |

When testing the filter, also verify: `AuthenticationManager` receives an **unauthenticated token**; the provider returns an **authenticated token**; failed requests **do not reach the controller**; `SecurityContext` is cleared after the request; there is no double filter registration; and the body remains readable in the controller.

## 11. Self-Check Questions

**1. Why are two token states needed?** Before verification, the token is merely a request carrying client-supplied data. After verification, the token carries a trusted principal and authorities for the system to make access decisions.

**2. Can the filter call `HmacAuthenticationToken.authenticated(...)` immediately after reading headers?** No. Reading headers does not prove the signature, payload integrity, timestamp, nonce, or key status. The provider/verifier must verify those conditions first.

**3. What should `getCredentials()` contain after authentication?** Typically `null` for an HMAC result token; signing data does not need to remain in the business layer's `SecurityContext`.

**4. Does `AuthenticationManager` compute the HMAC itself?** No. It dispatches to a suitable `AuthenticationProvider`; the provider uses the verifier implemented by the application for the HMAC contract.

**5. Why not assign `ROLE_ADMIN` to every valid HMAC client?** Authentication only proves identity and request integrity within the signed scope. Permissions must come from the policy granted to the verified client.

**6. Can `isAuthenticated()` replace `hasAuthority()`?** No. `isAuthenticated()` confirms authenticated status, whereas `hasAuthority()` checks permission to perform an operation.

**7. If multiple servers process HMAC requests, where are nonces stored?** In a store capable of atomic unique recording across instances (or an equivalent anti-replay mechanism), with an appropriate TTL and key scope.

## 12. Key Takeaways

Creating an authentication token for a custom HMAC filter is a design with **two objects at two trust stages**: an input token holding verification data that is unauthenticated, and a result token created only after the verifier checks signature/canonical request/timestamp/nonce/key and the server looks up the client/tenant policy. `AuthenticationProvider` performs this transition; the filter places the result into `SecurityContextHolder` so Spring Security and the business layer can use authorities for authorization checks. This design separates HMAC authentication from authorization, supports key rotation, prevents replay attacks, and enforces tenant isolation.
