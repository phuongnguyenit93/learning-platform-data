# Missing Authorization Header: Error Semantics in HMAC HTTP Request Authentication

## 1. Context: Request Lacks Authentication Information

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server share a secret or a versioned key set. The client computes an HMAC over a **canonical request** per the signing contract: HTTP method, URI, selected headers, and/or body hash. The service verifies the signature, checks timestamp/nonce against replay, selects the active key during key rotation, and builds a principal for authorization.

The **Error semantics** chapter focuses on the meaning of HTTP responses when a security step fails. This topic addresses a primary and very common case: **a request arrives at an HMAC-mandatory endpoint without the `Authorization` header required by the contract**.

Example request:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"A12","quantity":2}
```

If the contract requires the signature inside `Authorization`, the request above **has not supplied the credentials needed for the server to authenticate it**. The typically correct response is:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="signed-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

The `WWW-Authenticate: HMAC realm="signed-api"` header is merely an **example of a custom authentication scheme defined by the API**. There is no universal rule that all HMAC APIs use this exact syntax or scheme name; client and server must explicitly agree on the challenge and credential contract. Under HTTP authentication, a `401` response needs at least one appropriate `WWW-Authenticate` challenge.

**Core rule:** omitting `Authorization` on an endpoint that requires credentials in that header is **missing authentication**, not proof that the client authenticated but lacked permission (authorization). Therefore, do not default to returning `403 Forbidden`.

### Learning Outcomes

After this lesson, learners will be able to:

1. Choose appropriate HTTP status codes for requests missing `Authorization`, presenting invalid credentials, and authenticated clients lacking authority.
2. Design a stable `401` response with a contract-compliant challenge that avoids leaking sensitive information.
3. Properly handle public endpoints, CORS preflight requests, and multiple schemes.
4. Implement the pre-controller error path in Spring Security Servlet and WebFlux.
5. Distinguish a client failing to send the header from a gateway/proxy stripping the header in transit.
6. Write tests confirming no side effects, along with timestamp/nonce, key rotation, and authorization cases.

## 2. Defining “Missing Authorization Header” per the API Contract

`Authorization` is the standard HTTP request header name used to carry credentials for an authentication scheme. In HTTP, **header names are case-insensitive**: `Authorization`, `authorization`, and `AUTHORIZATION` share the exact same field-name semantics.

However, HMAC is not required to use this header. Some APIs place the signature in `X-Signature` and put `keyId`, timestamp, and nonce in separate headers; others use HTTP Message Signatures. This lesson assumes a contract requiring:

```http
Authorization: HMAC keyId="client-42",ts="1795834800",nonce="n-abc123",sig="BASE64_SIGNATURE"
```

This is an **illustrative service-defined format**. Its exact grammar, escaping/quoting, parameter ordering (if significant), length bounds, signature encoding, and duplicate-parameter rejection must be standardized. Do not parse it with naive string splitting like `split(",")` without handling quoted strings and escapes.

Under this contract, **missing `Authorization`** means the HTTP request does not contain that field where the service expects it. Distinguish closely related states:

| Request State | Example | Classification |
| --- | --- | --- |
| No `Authorization` field | Header line absent | Required credential is missing |
| Field present, empty or whitespace-only | `Authorization:` | Unusable credential |
| Different scheme | `Authorization: Bearer abc` | Scheme not accepted by the HMAC API, unless policy allows |
| HMAC scheme present but missing `sig` | `Authorization: HMAC keyId="a"` | HMAC credential missing a component |
| Signature present but wrong | `Authorization: HMAC ...sig="bad"` | Authentication failed |
| Multiple `Authorization` fields or ambiguous values | Two `Authorization` header lines | Reject ambiguity per contract |
| Complete credentials and valid signature, missing `orders:create` | Valid HMAC | Authorization failure |
| Public endpoint not requiring HMAC | `GET /api/health` | Not an error, if policy genuinely allows anonymous access |

Missing headers and syntactically invalid credentials do not strictly have to return identical codes; on endpoints enforcing HTTP authentication, `401` is commonly used for absent/invalid credentials, while some request-formatting errors may receive `400` per contract. Whichever approach is chosen, keep it consistent across client, gateway, and service.

**Special note:** the “missing `Authorization`” case only applies if the contract actually requires credentials in that header. If the API uses `X-Signature` and does not use `Authorization`, the absence of `Authorization` by itself is **not an error**. Always inspect the exact header set required by the scheme version.

## 3. Why Should the Response Be 401, Not 403?

HTTP `401 Unauthorized` has a misleading name: semantically, it states that the request **lacks valid authentication credentials for the protected resource**. HTTP `403 Forbidden` states that the server understood the request but refuses to authorize it; in the common Spring Security model, this represents an **authenticated principal lacking access permissions**.

| Security State | Example | Typical HTTP Code | What Should the Client Do? |
| --- | --- | --- | --- |
| No HMAC credential sent | Missing `Authorization` | `401` | Supply valid header/challenge scheme |
| Credential missing component or wrong signature | Invalid `sig` | `401` per contract | Check signing logic, key, time, and encoding |
| Expired timestamp or used nonce | Replay/freshness failed | Usually `401` per contract | Construct a new request per timestamp/nonce policy |
| Authenticated, lacking authority | Has `orders:read` but needs `orders:create` | `403` | Fix permissions, do not merely re-sign |
| Invalid body/URL at HTTP or business layer | Malformed JSON after authentication | `400` / `415` | Fix the request |
| Key store or nonce store unavailable | Cannot verify safely | Appropriate `5xx`, e.g., `503` | Retry per operational policy; server must fail closed |

In Spring Security, an `AccessDeniedException` while the request is still anonymous can be routed to `AuthenticationEntryPoint` to return `401`. For an authenticated principal, permission errors normally go to `AccessDeniedHandler` to return `403`.

This does not mean every `AccessDeniedException` defaults to `403` or every `AuthenticationException` is thrown from the same spot. **Filter placement and handler wiring determine how exceptions translate into HTTP responses**.

### Illustrating Authentication vs. Authorization by Example

```text
A. Missing Authorization:
    HMAC filter/entry point -> 401 -> controller DOES NOT RUN

B. Authorization present, HMAC mismatch:
    HMAC verifier/failure handler -> 401 -> controller DOES NOT RUN

C. Valid HMAC, client lacks orders:create:
    Authentication succeeds -> authorization -> 403

D. Valid HMAC, has orders:create:
    Authentication -> authorization succeeds -> controller handles
```

In case C, the request already has a principal; returning `401` could cause the client to repeat signing even though the real issue is a permission policy.

## 4. `WWW-Authenticate` and Response Content

### 4.1. Challenge Accompanying a 401 Response

Under HTTP authentication semantics, a server returning `401` includes `WWW-Authenticate` to indicate applicable challenges. In an API defining a custom HMAC scheme, it can advertise:

```http
WWW-Authenticate: HMAC realm="signed-api"
```

`realm` describes the protection space under the server's contract. If the API supports multiple schemes, the response can advertise multiple challenges per HTTP rules. Never emit `WWW-Authenticate: Bearer` if the API actually only accepts HMAC, as clients will misunderstand how to obtain credentials.

The API documentation must specify the `Authorization` grammar, canonical fields, key ID, HMAC algorithm, encoding, timestamp/nonce rules, and key lifecycle. A short challenge alone cannot describe the entire signing contract.

Do not place values directly into the challenge that expose key state, sensitive client IDs, or expected nonces. If returning clock-sync hints, evaluate safety and conventions carefully; avoid ad-hoc challenge extensions that break older client parsers.

### 4.2. Short and Consistent JSON Body

A sample following the Problem Details format:

```json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401
}
```

With `type: "about:blank"`, `title` should reflect the standard status phrase; `detail`, if present, should state generically that authentication credentials are invalid. Public responses should avoid exposing:

- The shared secret or any portion of the secret.
- The server's expected HMAC signature.
- Intact canonical request content containing sensitive body/headers.
- Reasons distinguishing whether a `keyId` exists or has been revoked.
- Tenant policy details, granular authorities, or other clients' request nonces.

`Cache-Control: no-store` can be set to reduce the chance of caching authentication responses. For stateless APIs, never redirect to an HTML login form, never create unnecessary sessions, and never return `200` with `{"error":"unauthorized"}`.

### 4.3. Sample API Contract

| Attribute | Example Choice |
| --- | --- |
| Endpoint | `POST /api/orders` |
| Required header | `Authorization` using custom HMAC scheme |
| Missing header | `401 Unauthorized` |
| Challenge | `WWW-Authenticate: HMAC realm="signed-api"` |
| Error media type | `application/problem+json` |
| Public body | `type`, `title`, `status`; generic message |
| Traceability | Safe request ID, sent via separate header if provided |
| Retry | Client builds fresh header and signature per canonical contract |
| Logging | Internal code `missing_authorization`, route, request ID; never log secret |

## 5. Where in the Request Flow Should Missing Headers Be Detected?

Where the check lives depends on the authentication architecture, but it should be a layer **before the business handler**, such as a custom filter in Spring Security Servlet or `AuthenticationWebFilter` in Spring Security WebFlux.

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Endpoint requires HMAC?"}
    B -->|No, public| C["Continue chain per public policy"]
    B -->|Yes| D{"Syntactically valid Authorization present?"}
    D -->|No| E["AuthenticationEntryPoint\n401 + WWW-Authenticate\nStop request"]
    D -->|Yes| F["Parse credential / keyId"]
    F --> G["Canonical request + HMAC\nTimestamp + nonce + key version"]
    G -->|Failed| H["401 per contract\nController does not run"]
    G -->|Succeeded| I["Authenticated principal"]
    I --> J{"Valid authority/tenant?"}
    J -->|No| K["403 Forbidden"]
    J -->|Yes| L["Controller/service"]
```

Checking for header absence can typically happen very early, **before reading a large body to compute HMAC**, since if the contract requires `Authorization`, its absence is already enough to reject the request. Still, gateways or frameworks may run generic checks for size, framing, CORS, and routing beforehand; `413`, `400`, or transport errors can occur before the filter depending on architecture. Do not promise that every headerless request is guaranteed `401` when the request itself cannot even be processed at the HTTP layer.

When the header is present, the verifier must still perform full verification: presence of the header **does not mean the HMAC is valid**.

## 6. Spring Security Servlet / Spring MVC Example

The following snippet illustrates a custom `OncePerRequestFilter` for `/api/**`. It handles only **missing `Authorization` and credential verification**; HMAC calculation, timestamp/nonce checks, and key rotation are isolated inside `HmacRequestAuthenticator`.

### 6.1. Verifier Interface

```java
@FunctionalInterface
interface HmacRequestAuthenticator {
    Authentication authenticate(
            HttpServletRequest request, String authorization)
            throws AuthenticationException, IOException;
}
```

Implementations of `authenticate` must parse the scheme, key ID, and signature; verify canonical method/URI/headers/body if the contract signs the body; check freshness/nonce; and return a server-trusted principal and authorities. Never return an authenticated `Authentication` merely upon seeing an `Authorization` string.

### 6.2. Filter with Clear Branching

```java
public final class HmacHeaderAuthenticationFilter
        extends OncePerRequestFilter {

    private final HmacRequestAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    HmacHeaderAuthenticationFilter(
            HmacRequestAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        // An explicitly defined public endpoint.
        return "/api/health".equals(request.getServletPath());
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        List<String> values = Collections.list(
                request.getHeaders(HttpHeaders.AUTHORIZATION));

        if (values.size() != 1 || values.get(0).isBlank()) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(
                    request, response,
                    new InsufficientAuthenticationException(
                            "Authorization header is missing or ambiguous"));
            return;
        }

        final Authentication authenticated;
        try {
            authenticated =
                    authenticator.authenticate(request, values.get(0));

            if (authenticated == null
                    || !authenticated.isAuthenticated()) {
                throw new AuthenticationServiceException(
                        "HMAC authenticator returned invalid result");
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);

        // Outside catch: let downstream authorization/exception translation handle it.
        chain.doFilter(request, response);
    }
}
```

Imports are omitted (`java.util.Collections`, `java.util.List`, `jakarta.servlet.*`, `jakarta.servlet.http.*`, `org.springframework.http.HttpHeaders`, and corresponding Spring Security classes). This code assumes the filter runs solely inside the API-protecting security chain and the verifier enforces credential size limits/parsing. If the verifier reads the request body, a **body-replaying request wrapper** must be passed down the chain; reading from `request.getInputStream()` and forwarding the raw request can cause `@RequestBody` in controllers to hit EOF.

**Key details in this example:**

- `getHeaders(...)` detects multiple values instead of arbitrarily taking the first via `getHeader(...)` on duplicate fields. If a proxy folds headers into one string, the parser must also reject ambiguous grammar per contract.
- `values.get(0).isBlank()` is only safe when the list has exactly one element and the value is non-null per the Servlet API contract. This check confirms presence only; the verifier still validates scheme and parameters.
- In the failure branch, invoke the entry point and **`return`**; never continue to `chain.doFilter`.
- Do not wrap `chain.doFilter` inside the verifier's `catch (AuthenticationException)` block: errors from downstream filters/controllers must be handled by the components that own them.
- `SecurityContextHolder.createEmptyContext()` creates an isolated context for the verified identity; `SecurityContextHolderFilter` in standard setups cleans up the context per request lifecycle.
- `InsufficientAuthenticationException` is an `AuthenticationException` well suited for representing a request lacking complete credentials. This internal message must not be echoed automatically into the response.

### 6.3. SecurityFilterChain and 401 Entry Point

```java
@Bean
SecurityFilterChain signedApi(
        HttpSecurity http,
        HmacRequestAuthenticator authenticator) throws Exception {

    AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"signed-api\"");
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(
                MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Unauthorized\",\"status\":401}");
    };

    AccessDeniedHandler deniedHandler = (request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(
                MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Forbidden\",\"status\":403}");
    };

    return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(cache -> cache
                    .requestCache(new NullRequestCache()))
            .csrf(csrf -> csrf.disable())
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(errors -> errors
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler(deniedHandler))
            .authorizeHttpRequests(authz -> authz
                    .requestMatchers("/api/health").permitAll()
                    .requestMatchers(
                            HttpMethod.POST, "/api/orders")
                        .hasAuthority("orders:create")
                    .anyRequest().authenticated())
            .addFilterBefore(
                    new HmacHeaderAuthenticationFilter(
                            authenticator, entryPoint),
                    UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

This is illustrative Spring Security 6 wiring with the Jakarta namespace. Configuration imports are omitted. `HmacRequestAuthenticator` must be provided by the application.

- `securityMatcher` scopes the chain to `/api/**`. With multiple security chains, ensure no earlier chain swallows requests intended for the HMAC API.
- `requestMatchers("/api/health").permitAll()` does not automatically disable custom filters: `shouldNotFilter` in the example aligns with the public policy.
- Even though the filter runs before `ExceptionTranslationFilter`, it directly calls the entry point when `Authorization` is missing/invalid; do not passively expect `ExceptionTranslationFilter` to catch exceptions thrown **before it**.
- When the HMAC is valid, `AuthorizationFilter` proceeds to check `orders:create` and uses the denied handler to return `403` if missing.
- Disabling CSRF is appropriate only for stateless APIs using header-based credentials rather than browser session cookies. If there is web login, separate the chains and configure CSRF properly.
- Never simultaneously register a custom HMAC filter as a global servlet filter and as a Spring Security filter; doing so can cause out-of-order or duplicate execution.

### 6.4. Letting AuthorizationFilter Catch Anonymous Requests

Another architecture lets a “no credentials” converter return no authentication attempt and lets authorization require `authenticated()`. When `AuthorizationFilter` rejects the anonymous user, `ExceptionTranslationFilter` normally invokes `AuthenticationEntryPoint` to return `401`.

This pattern is safe only if **every route requiring HMAC** is protected by policy and no other authentication mechanism unexpectedly populates a principal. For HMAC-only APIs, checking for missing headers directly in the filter makes semantics clearer; both approaches need integration tests preventing anonymous requests from reaching controllers.

## 7. Spring WebFlux: Reactive Authentication and Missing Headers

Spring WebFlux uses `SecurityWebFilterChain`, `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager`. Error classification mirrors HTTP Servlet, except without `HttpServletRequest` and without calling `block()`.

Example converter for an API requiring HMAC:

```java
public final class HmacHeaderConverter
        implements ServerAuthenticationConverter {

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        String path = exchange.getRequest()
                .getPath().pathWithinApplication().value();

        if ("/api/health".equals(path)) {
            return Mono.empty();
        }

        List<String> values = exchange.getRequest()
                .getHeaders()
                .getOrEmpty(HttpHeaders.AUTHORIZATION);

        if (values.size() != 1 || values.get(0).isBlank()) {
            return Mono.error(new InsufficientAuthenticationException(
                    "HMAC Authorization header is required"));
        }

        // This token is NOT YET authenticated; the manager will verify HMAC.
        Authentication candidate =
                UsernamePasswordAuthenticationToken.unauthenticated(
                        values.get(0), null);

        return Mono.just(candidate);
    }
}
```

`AuthenticationWebFilter` is configured with this converter and a `ReactiveAuthenticationManager`. The manager parses the scheme and calls the reactive verifier to look up the key, build the canonical request, verify the signature, and guard against replay, returning an authenticated `Authentication`. Avoid carrying the raw shared secret in tokens, Reactor Context, or logs.

The converter/manager error path uses `ServerAuthenticationEntryPointFailureHandler` wired to `ServerAuthenticationEntryPoint` to return `401` with `WWW-Authenticate`. Example handler:

```java
ServerAuthenticationEntryPoint entryPoint = (exchange, ex) -> {
    ServerHttpResponse response = exchange.getResponse();
    response.setStatusCode(HttpStatus.UNAUTHORIZED);
    response.getHeaders().set(
            HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"signed-api\"");
    response.getHeaders().setCacheControl("no-store");
    response.getHeaders().setContentType(
            MediaType.APPLICATION_PROBLEM_JSON);

    byte[] payload = """
            {"type":"about:blank","title":"Unauthorized","status":401}
            """.getBytes(StandardCharsets.UTF_8);

    return response.writeWith(Mono.just(
            response.bufferFactory().wrap(payload)));
};
```

In security configuration, wire the entry point into both `exceptionHandling` and the `AuthenticationWebFilter`'s failure handler; use `NoOpServerSecurityContextRepository` when the API does not store sessions. WebFlux principals flow via the **Reactor Context** and should not be read through Servlet-style `SecurityContextHolder`.

If the HMAC signs the body, the converter/verifier needs to read the reactive body via bounded `Flux<DataBuffer>`, release buffers properly, and replay the exact verified bytes to the handler. **Missing Authorization** can be rejected before buffering the body if the architecture chooses; avoid letting credential-less requests wastefully buffer entire payloads. If a body-buffering filter already sits ahead of authentication, set limits and test the missing-header path.

## 8. Public Routes, CORS Preflight, and Multiple Authentication Mechanisms

### 8.1. Public Endpoints

`GET /api/health` can be configured with `permitAll` and skipped by the HMAC filter via a matcher. If the filter still enforces `Authorization` on that route, clients will receive `401` even though the final policy allows anonymous access.

Public route selection should be explicit, minimal, and tested; never skip all of `/api/**` when the header is missing. In multi-tenant APIs, a public request must not obtain a privileged principal merely by supplying an `X-Client-Id` header.

### 8.2. CORS Preflight

Browsers typically send a preflight request before a request carrying an `Authorization` header:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://console.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflight requests normally **do not carry an `Authorization` header with a real HMAC**. If the API truly serves browsers, configure CORS to handle preflight **before** custom HMAC authentication, with proper origin/method/header allowlists. After preflight, the actual business request must still send a signature and undergo full verification.

Do not handle this by allowing **all** `OPTIONS` requests unauthenticated if real `OPTIONS` endpoints perform business or routing operations. If a machine-to-machine system has no browser clients, CORS may not be needed at all.

**Protecting the shared secret:** JavaScript running in a browser normally cannot keep long-lived secrets confidential from end users and third-party scripts. Never ship a server-to-server HMAC shared secret into a public frontend; if browser access is required, consider backend signing or an authentication mechanism suited to the trust model.

### 8.3. APIs Supporting Multiple Schemes

If an API intentionally accepts both Bearer and HMAC, do not let an HMAC-only filter reject every `Authorization: Bearer ...` request before Bearer authentication gets a chance to run. Explicitly configure matchers, security filter chains, or an authentication manager resolver by scheme. Each endpoint must define a policy for which schemes are accepted and which authorities are recognized.

Do not infer “missing Authorization” means “unauthenticated” if another independent, contractually trusted authentication mechanism is present (such as mTLS). Conversely, do not waive required HMAC credentials merely because a client supplies a self-declared header.

## 9. Gateway/Proxy Stripping the Authorization Header

A very common deployment cause of `401` is **the client sent `Authorization`, but the service behind the proxy never received it**. Observing HTTP at the service, the header is missing, yet the root cause lies along the forwarding path.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as HMAC Service
    C->>G: Authorization: HMAC ...
    Note over G: Policy/transform may strip the header
    G->>S: Request without Authorization
    S-->>G: 401 + WWW-Authenticate
    G-->>C: 401
```

Checklist when debugging:

- Does the gateway have rules stripping or rewriting `Authorization` to handle a different scheme?
- Does the reverse proxy forward the header cleanly across every hop?
- Does the service hit a different security chain, route, or bypass filter after a path rewrite?
- Is there an HTTP/1.1-to-HTTP/2 conversion, header-name normalization, or duplicate authorization field causing rejection?
- Did an upstream authentication module already authenticate at the edge and intentionally strip credentials? If so, a dedicated **identity contract between gateway and service** is required.

Never fix this by trusting any Internet-supplied `X-Authenticated-User` or `X-Client-Id`. If the edge authenticates on the service's behalf, it must strip client-asserted identity headers, transmit assertions over a trusted channel (such as mTLS with network policy, or verified signed tokens/assertions), and the service must still enforce appropriate authorization. If the service is responsible for **verifying HMAC itself**, it must receive the full credentials and canonical data.

A safe diagnostic technique is logging a boolean such as `authorization_present=true/false`, request ID, route, and trusted gateway identifier. Never log the `Authorization` value, signature, shared secret, or full canonical body. Correlate edge and service logs by request ID to locate the hop dropping the header.

### Forwarded Headers Do Not Replace Authorization

`Forwarded` and `X-Forwarded-*` may describe scheme, host, client IP, or prefix from a proxy, but they are **not credentials**. They cannot substitute for a missing `Authorization` header.

If the HMAC contract signs the public URI/host, the service needs to reconstruct the canonical target after path rewrites using **trusted** proxy metadata. Never use client-added `Forwarded` headers to “fix” a 401, and never brute-force multiple URI candidates until the HMAC matches.

## 10. HMAC Verification Once the Header Is Present

Having the `Authorization` header only permits proceeding to **verification**, not straight to the controller. The verifier must enforce a deterministic signing contract.

Example canonical form (illustrative, not a universal standard):

```text
HMAC-v1
POST
/api/orders
content-type:application/json
BASE64(SHA256(EXACT_BODY_BYTES))
1795834800
n-abc123
```

The server must agree with the client on method formatting, raw path/query, signed headers, body bytes, timestamp format, nonce, and key ID. If a body contains semantically equivalent JSON with different bytes, SHA-256 will differ when the contract signs raw bytes.

Verification steps after parsing the header:

1. Select the credential by `keyId`, checking that the key version is active or within rotation overlap; the secret stays server-side only.
2. Build the canonical request from data actually received at the proper trust boundary; reject ambiguity from gateway rewrites, duplicate signed headers, or non-conforming encodings.
3. Compute HMAC with the proper algorithm (e.g., HMAC-SHA256); decode and compare signature bytes using an operation appropriate for reducing timing leaks.
4. Validate timestamp within the permitted window and clock skew policy.
5. Guard against replay using an atomic nonce check scoped to the client/credential namespace matching the time window; two concurrent requests with the same nonce must never both succeed.
6. Attach principal and authorities from trusted server-side mappings; check resource/tenant access permissions separately after authentication.

A request missing `Authorization` can normally be rejected at step 0 **without touching the key store or nonce store**. Do not treat a missing header as a replay: never reserve a nonce or create a lock record when there are not even credentials to parse.

If the nonce store errors out, the server must **fail closed**; operational failures typically require an appropriate `5xx`, never letting the request pass just because the signature “looks valid”. Similarly, key rotation does not mean arbitrarily trying every secret or letting the client select keys outside policy.

## 11. Error Semantics and Information Disclosure Risk

### 11.1. Stable Responses, Reason-Tagged Internal Logs

Internal events can be classified as follows:

| Internal Log Code | Cause | Public Response |
| --- | --- | --- |
| `missing_authorization` | Required field absent | Generic `401` |
| `blank_authorization` | Header present but blank | Generic `401` |
| `ambiguous_authorization` | Duplicate or indeterminate value | `401` or `400` per contract |
| `unsupported_auth_scheme` | Disallowed scheme | Generic `401` |
| `invalid_hmac_signature` | HMAC mismatch | Generic `401` |
| `hmac_replay_detected` | Nonce already used | Generic `401` per contract |
| `insufficient_authority` | Valid principal lacks permission | `403` |
| `nonce_store_unavailable` | Cannot guarantee anti-replay | Appropriate `5xx` |

Log distinct reasons to aid operations, but restrict public output to avoid oracles disclosing key IDs, revocation state, or signature details. A sudden spike in missing-header metrics after a gateway deployment often hints at header stripping; metrics alone cannot prove root cause—trace hop-by-hop.

### 11.2. Do Not Turn Infrastructure Errors into “Missing Header”

If the key store fails after credentials have been read, mapping every exception to `401 missing_authorization` is wrong and misleads operations. Route infrastructure failures through an appropriate error handler returning `503` or another contracted code, keeping the system fail-closed.

Conversely, never return `500` because code intentionally threw an unchecked exception upon seeing a missing header without a failure handler catching it. That is a filter design bug.

### 11.3. Relationship to Retries

Clients receiving `401 missing Authorization` should **fix how they send credentials**, not infinitely retry the same headerless request. For HMAC with timestamp/nonce, reconstructing the request requires corresponding fresh metadata and signature; retrying the same nonce may be rejected by the replay checker.

For write operations like order creation, a dedicated idempotency key is required. Anti-replay nonces do not automatically ensure idempotency if the client re-signs the same business operation with a fresh nonce.

## 12. Testing with Spring Security Test and MockMvc

Test goals go beyond the status code. You must prove a headerless request **never enters the controller/service** and that the response includes the proper challenge, content type, and no leaked details.

Spring MVC example with `MockMvc`:

```java
mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"A12\",\"quantity\":2}"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"signed-api\""))
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON));

// Service spy or test-double:
verify(orderService, never()).create(any(), any());
```

`orderService`, `mockMvc`, and fixtures must be configured in a test class with Spring Security filters enabled. Never use `@AutoConfigureMockMvc(addFilters = false)` for security tests, as it bypasses the exact mechanism under test.

Authority tests after authentication must use valid signatures, for example:

```java
// Helper signedRequest(...) generates real HMAC with test key and fresh nonce.
mockMvc.perform(signedRequest(
                post("/api/orders"), "client-read-only"))
        .andExpect(status().isForbidden());
```

`signedRequest(...)` is a project-built test helper; `client-read-only` must map to a verified client lacking `orders:create`. Placing a dummy string in the header will make the test hit `401` instead of testing `403`.

### Recommended Test Matrix

| Test Case | Outcome |
| --- | --- |
| Protected endpoint without `Authorization` | `401` + challenge; service not called |
| Header with different field-name casing | Still recognized as the same header |
| Empty or whitespace-only header | Rejected per contract without invoking HMAC verifier |
| Two `Authorization` fields | Rejected as ambiguous; never picks a value arbitrarily |
| `Authorization: Bearer ...` on HMAC-only route | Scheme rejected; no HMAC principal created |
| Invalid HMAC signature or revoked key | Generic `401`; key status not disclosed |
| Valid HMAC, insufficient permissions | `403` |
| Valid HMAC, sufficient permissions | `2xx` per endpoint |
| Body modified after signing | Signature mismatch; controller does not run |
| Expired timestamp, used nonce | Rejected before controller |
| Key store/nonce store outage | Fail closed, appropriate `5xx` |
| Public `/api/health` without credentials | Succeeds if policy allows |
| Valid CORS preflight without Authorization | Handled per CORS policy |
| Multi-scheme API | Only matching scheme handled by corresponding filter |
| Gateway strips Authorization | `401` at service; trace pinpoints hop losing header |
| Gateway rewrites path/host | HMAC uses canonical representation per contract |
| Two concurrent requests with identical nonce | Do not both pass replay guard |
| Multiple `SecurityFilterChain`s | Protected requests always traverse HMAC policy |

For WebFlux, apply `WebTestClient` and matching assertions:

```java
webTestClient.post()
        .uri("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A12\",\"quantity\":2}")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
                HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"signed-api\"");
```

Supplement with tests directly through a staging gateway or production-like proxy, because `MockMvc` and `WebTestClient` alone do not prove whether a reverse proxy preserves `Authorization`.

## 13. Operational Checklist When Clients Report “401 Missing Authorization”

1. **Verify endpoint and contract**: does that request actually require `Authorization` under the active HMAC version?
2. **Check client side**: is the HTTP library sending the header; is it overwritten by an interceptor, stripped on a cross-host redirect, or replaced by another authentication scheme?
3. **Check edge/gateway**: is the credential forwarded across every hop; are there strip/rewrite policies or route redirects?
4. **Check service side**: right security chain, proper filter order, parser rejecting duplicates/blanks per contract, and public matchers accurately configured.
5. **Correlate request IDs at each hop**: log only presence flags and error codes—never dump `Authorization` or the shared secret.
6. **Classify once the header is present**: signature mismatch, canonical path/query/body drift, clock skew, duplicate nonce, or key rotation.
7. **Check authorization**: an authenticated principal lacking authority must receive `403` per policy, with separate ownership/tenant checks.
8. **Prevent retry side effects**: `401` requests never reach the controller; authenticated write requests should have explicit idempotency/retry contracts.

## 14. Practice Exercise: Designing Semantics for a Signed Order API

Build `POST /api/orders` requiring `Authorization: HMAC ...` under a custom credential contract. The canonical request must include method, path/query, signed headers, SHA-256 of the raw JSON body, timestamp, and nonce. Credential `keyId` selects an allowed version of the shared secret. `GET /api/health` is public; `POST /api/orders` requires `orders:create`.

Complete step by step:

1. Write a parser rejecting missing, blank, duplicate, wrong-scheme, and malformed auth-params per convention.
2. Configure the authentication entry point to return `401` with the API's custom challenge and generic problem JSON body; halt the request before the controller.
3. Implement the verifier computing HMAC over the exact canonical bytes; enforce timestamp and atomic nonce checks, key rotation, and server-side principal/authorities.
4. Configure authorization to return `403` when HMAC is valid but `orders:create` is missing; enforce tenant-scoped resource protection.
5. Place a gateway in front and test requests with and without `Authorization`; verify whether the header reaches the service and whether the canonical URI is rewritten.
6. Write unit/integration tests for every branch, ensuring `401`/`403` produce no business side effects; evaluate retries after timeout with nonces and idempotency keys.
7. Inspect logs/metrics: confirm `missing_authorization` or the appropriate internal reason appears without logging raw credentials.

**Completion criteria:** Endpoints requiring HMAC return a clear `401` response when `Authorization` is missing, include a contract-compliant challenge, do not execute the controller, and leak no secrets; public/preflight routes work properly; present credentials still undergo full HMAC verification and replay protection; authenticated principals lacking permissions are distinguished with `403`. When deployed behind a gateway/proxy, the system distinguishes clients omitting the header from infrastructure dropping it while maintaining the same public security policy.
