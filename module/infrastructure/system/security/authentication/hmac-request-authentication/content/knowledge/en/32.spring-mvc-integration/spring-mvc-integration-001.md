# HMAC with Spring MVC: Integrating Request Authentication Before the Controller

## 1. Problem and Objectives

**Spring MVC** provides a Servlet-based HTTP processing model: requests pass through filters, are routed to a handler/controller, have input data converted, and then execute business logic. For a machine-to-machine API, clients can use **HMAC request authentication** instead of username/password: both sides share a secret; the client signs a **canonical request** and sends the signature in an HTTP header. The server reconstructs the canonical request, looks up the right secret, and verifies it.

The challenge does not lie solely in calling `Mac.getInstance("HmacSHA256")`. A proper Spring MVC integration must answer:

- Should authentication run in a **Servlet filter**, a Spring Security filter, or an MVC `HandlerInterceptor`?
- How do we hash the exact **body bytes** while still allowing the controller to read `@RequestBody`?
- How are the URI, query, headers, and body that passed through a gateway/proxy canonicalized so both sides sign **the exact same byte sequence**?
- How does a Key ID select the right shared secret when there are multiple clients and multiple key versions?
- How are timestamps/nonces validated and recorded to prevent replay across multiple instances?
- After HMAC succeeds, who decides which endpoints, resources, or tenants the client is authorized to access?
- How are 401, 403, 413, and infrastructure errors returned without leaking secret information?

For example: partner `partner-a` calls `POST /api/hmac/orders` to create an order. If the HMAC is valid but the body is consumed by the filter, `@RequestBody` will fail. If the HMAC is valid but the controller trusts a self-declared `X-Tenant-Id`, a partner can access another tenant. If nonces are only stored in the memory of a single instance, a valid request can be replayed to another instance.

**Lesson objective:** integrate HMAC into the Spring MVC lifecycle consistently: *verify before business logic, preserve request data, build a trusted identity, and enforce authorization independently*. The examples use **Java 17, Spring MVC on Jakarta Servlet, and Spring Security 6**; the code illustrates key boundaries rather than replacing a complete production configuration.

## 2. HTTP Request Flow in a Spring MVC Application

A Spring Boot 3 application using Spring MVC and Spring Security has a typical flow:

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant P as Proxy / Gateway
    participant F as Servlet & Security Filters
    participant A as HMAC Authentication
    participant M as DispatcherServlet
    participant H as MVC Controller
    participant S as Business Service
    C->>P: HTTP request + keyId + timestamp + nonce + HMAC
    P->>F: Forward request per contract
    F->>F: Bound and preserve raw body bytes
    F->>A: Credential lookup + canonical request
    A->>A: HMAC, key status, timestamp, nonce
    alt Authentication failed
        A-->>C: 401 / appropriate error
    else Authentication succeeded
        A->>F: Authenticated principal
        F->>M: Continue filter chain
        M->>H: HandlerMapping + @RequestBody
        H->>S: Authorization and business logic
        S-->>C: HTTP response
    end
~~~

The order matters:

1. **Filter/FilterChain** runs before `DispatcherServlet`. Spring Security typically uses `FilterChainProxy` and `SecurityFilterChain` instances to handle authentication and authorization.
2. **`DispatcherServlet`** selects a handler via `HandlerMapping`; `HandlerInterceptor` instances run inside the MVC mechanism around the handler.
3. **`HttpMessageConverter`** reads the body for `@RequestBody` parameters, usually after handler selection and before invoking the controller method.
4. **Controller/service** handles business logic. At this point, `Authentication` in `SecurityContext` must reflect the authenticated identity, not headers self-declared by the sender.

Therefore, the most appropriate place to enforce **a mandatory precondition before all business logic** is typically a filter in the Spring Security chain. An MVC controller can read the authenticated principal and invoke the business authorization layer, but it should not be the first place deciding whether the HMAC is valid.

## 3. Choosing the Integration Point: Filter, Interceptor, Advice, or Controller?

| Mechanism | Where it runs | Suitable for HMAC? | Caveat |
| --- | --- | --- | --- |
| Servlet `Filter` | Before `DispatcherServlet` | Yes, when building a custom authentication mechanism | Must manually integrate security context and error handling |
| `OncePerRequestFilter` in Spring Security | Inside `SecurityFilterChain` | **Recommended for servlet API HMAC** | Needs proper ordering for body and exception handling |
| `AuthenticationManager` + `AuthenticationProvider` | Invoked by filter | Yes, helps decouple verification logic from the HTTP adapter | Does not automatically read requests or set context if called by a custom filter |
| MVC `HandlerInterceptor` | After MVC selects a handler | Useful for observability/logging/handler metadata | Should not be the sole HMAC boundary |
| `RequestBodyAdvice` | Around `HttpMessageConverter` | Helps control payloads at the conversion layer | Does not replace an authentication filter before the handler |
| `@ControllerAdvice` | Maps exceptions to responses | Used for MVC business errors | Not guaranteed to catch exceptions from filters running before MVC |
| Controller `@PostMapping` | Once inside the handler | Reads principal, executes business logic | Must not trust HMAC headers as identity |
| Spring WebFlux `WebFilter` | In the reactive stack | Suitable for **WebFlux**, not Spring MVC Servlet | Do not mix Servlet API with `ServerWebExchange` |

### Why not use HandlerInterceptor alone?

`HandlerInterceptor.preHandle` runs inside the Spring MVC lifecycle. It can see the selected handler, but it still sits **after Servlet filters**, and is generally not the right place to read the request body before `@RequestBody`. If you only protect a subset of controllers with an interceptor, paths not matching those mappings or endpoints handled by another framework may be missed.

A `HandlerInterceptor` also does not automatically become part of the `AuthenticationManager`/Spring Security authorization mechanism. Manual integration is possible but increases the risk of errors. You should place the HMAC authentication step in `SecurityFilterChain`, and use interceptors for tasks that need to know the specific handler **after authentication**, rather than treating interceptors as the sole layer of protection.

## 4. The HMAC Contract: Canonical Request Must Be Fixed

Example request for a JSON API:

~~~http
POST /api/hmac/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: c5c1db08-a6be-48f0-9ef7-9d8726a1ef40
X-Signature: <base64-hmac-sha256>

{"orderId":"o-101","amount":125000}
~~~

The signature value above is only a **placeholder**. In the example contract `HMAC-REQUEST-V1`, both parties agree on:

- Method: uppercase matching the actual HTTP request.
- Target: **path + raw query** following the published canonical URI rules.
- `Content-Type`: strictly `application/json` for this endpoint.
- Client ID, key ID, target tenant, timestamp, nonce: canonical strings, with duplicate headers disallowed.
- Body digest: lowercase hex SHA-256 of the **body bytes received by the endpoint under the contract**, including an empty body.
- Each field is a UTF-8 line, separated by `LF` (`0x0A`), **with no trailing `LF`** in the example.

Sample canonical string:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/orders?currency=VND
application/json
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
c5c1db08-a6be-48f0-9ef7-9d8726a1ef40
<sha256-hex-cua-raw-body>
~~~

The last line must be replaced with the actual digest when generating test vectors. Formula:

\[
\text{bodyHash} = \operatorname{HexLower}\!\left(\operatorname{SHA256}(\text{bodyBytes})\right)
\]

\[
\text{signature} =
\operatorname{Base64}\!\left(\operatorname{HMAC\mbox{-}SHA256}
(K_{\text{partner-a-k4}},\operatorname{UTF8}(\text{canonicalRequest}))\right)
\]

This is **an illustrative signing contract**, not a default rule provided by Spring MVC or Spring Security. When implementing, you must explicitly specify the URI/query handling (parameter ordering, percent-encoding, Unicode characters, slashes, `?` sign, duplicate parameters), headers (duplicate names/values, whitespace, casing), and framing/body.

### Do not sign Java objects instead of HTTP bytes

The two JSON payloads below represent the same data but have different bytes:

~~~json
{"orderId":"o-101","amount":125000}
~~~

~~~json
{
  "orderId": "o-101",
  "amount": 125000
}
~~~

If the contract signs **raw body bytes**, the two JSON payloads must produce different body hashes. Do not deserialize with Jackson and re-serialize to compute the HMAC, unless both sides explicitly agree on a dedicated canonical JSON standard. `HttpMessageConverter` should only convert the body into a DTO **after** the request is authenticated; the data to sign must come from the original body strictly according to the contract.

### Do not conflate integrity with authorization

Including `X-Tenant-Id: tenant-a` in the HMAC ensures that **tampering with the tenant in transit** is detected. However, a client that already possesses a secret can still **self-sign** a request for `tenant-b`. The server must consult the registry and check whether the principal is authorized for tenant B. A valid signature is only an authentication condition.

## 5. Data Boundaries at the Proxy/Gateway

On the client side, the URL might be `https://api.example.test/api/hmac/orders`, while a reverse proxy rewrites the route to `/orders` before forwarding to Spring MVC. If the client signs `/api/hmac/orders` and the verifier reads `request.getRequestURI()` as `/orders`, the HMAC will fail.

Clear options:

1. **Verify at the gateway** before rewriting, then pass an authenticated identity/context to the service over a trusted channel (mTLS or a signed internal assertion/token).
2. **Verify inside the Spring MVC application** with the URI preserved strictly per the signing contract, or obtain the original target produced by a **trusted gateway** over an authenticated channel with anti-header-spoofing policies.
3. **Change the signing contract** so both client and server use the same stable canonical target regardless of internal routing; changing the contract requires versioning, rollout, and compatibility tests.

Never directly trust `X-Original-URI`, `X-Forwarded-Host`, or `X-Authenticated-Tenant` sent by external clients. The gateway must **strip untrusted values and re-set them** if passing internal metadata.

### Mandatory proxy tests

| Change across proxy | What must be verified |
| --- | --- |
| Path rewrite | Verifier uses the exact target defined by the signing contract |
| Query parameter reordering | Consistent canonicalization rules or rejection of ambiguous forms |
| Decoding `%2F`, normalizing dot segments | Never silently transform the target into another resource |
| HTTP/1.1 ↔ HTTP/2 translation | Signed headers must not change meaning or introduce inconsistent duplicates |
| Modifying `Host` / `Forwarded` | Only use values attested across a trust boundary |
| Body compression/decompression | Both sides agree whether compressed or decompressed bytes are signed |
| Adding `Content-Type` or changing charset | Signed headers must not be silently altered after signing |
| Altering JSON body/line endings | Body hash must reflect the exact bytes the endpoint actually receives |

Errors caused by canonical request differences across a gateway are **`SIGNATURE_MISMATCH`**, not yet proof of a leaked secret. Do not fix this by removing security-relevant fields from the signature without re-evaluating trust boundaries.

## 6. Preserving the Request Body for `@RequestBody`

A Servlet body is a stream. If the HMAC filter calls `request.getInputStream().readAllBytes()`, the original stream may reach EOF; when Spring MVC's `HttpMessageConverter` reads the body for `@RequestBody`, the controller may receive an empty body or a conversion error.

**`ContentCachingRequestWrapper` does not solve this on its own**. It caches bytes *that have already been read*, but wrapping does not automatically read them, and the cache does not guarantee the wrapper's `getInputStream()` is rewound for a second read.

For **small JSON payloads with synchronous Servlet processing**, you can capture the body once with a size limit and create an `HttpServletRequestWrapper` that provides a fresh stream from the byte buffer for every read. Simplified example:

~~~java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

final class ReplayableRequest extends HttpServletRequestWrapper {

    private final byte[] bytes;

    private ReplayableRequest(HttpServletRequest request, byte[] bytes) {
        super(request);
        this.bytes = bytes.clone();
    }

    static ReplayableRequest capture(
            HttpServletRequest source,
            int maxBodyBytes
    ) throws IOException {
        if (maxBodyBytes < 0 || maxBodyBytes >= Integer.MAX_VALUE - 1) {
            throw new IllegalArgumentException("Invalid maxBodyBytes");
        }

        // Read at most limit + 1 bytes; do not call readAllBytes()
        // on a stream of untrusted size.
        byte[] buffered =
            source.getInputStream().readNBytes(maxBodyBytes + 1);

        if (buffered.length > maxBodyBytes) {
            throw new BodyTooLargeException();
        }
        return new ReplayableRequest(source, buffered);
    }

    byte[] bodySnapshot() {
        return bytes.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        var delegate = new ByteArrayInputStream(bytes);

        return new ServletInputStream() {
            @Override
            public int read() {
                return delegate.read();
            }

            @Override
            public int read(byte[] target, int offset, int length) {
                return delegate.read(target, offset, length);
            }

            @Override
            public boolean isFinished() {
                return delegate.available() == 0;
            }

            @Override
            public boolean isReady() {
                // Suitable only for synchronous Servlet requests.
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Implement a separate non-blocking adapter");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String encoding = getCharacterEncoding();
        Charset charset = encoding == null
            ? StandardCharsets.UTF_8
            : Charset.forName(encoding);

        return new BufferedReader(
            new InputStreamReader(getInputStream(), charset));
    }

    @Override
    public int getContentLength() {
        return bytes.length;
    }

    @Override
    public long getContentLengthLong() {
        return bytes.length;
    }

    static final class BodyTooLargeException extends IOException {}
}
~~~

**Pattern limitations:** this is a synchronous wrapper intended for small JSON endpoints; `setReadListener` does not support non-blocking Servlet I/O, and it should not be used directly for streaming/async, large multipart uploads, or WebFlux. For URL-encoded forms, `getParameterMap()` can trigger a parser that consumes the body before the filter; you must control ordering or build a dedicated strategy. For multipart requests, boundaries/part metadata and file bytes are part of the raw body; do not reconstruct multipart payloads before signing.

Even with `maxBodyBytes` bounded, you still need ingress/container limits, timeouts, rate limits, and concurrency limits. If each request buffers 1 MiB and thousands arrive concurrently, heap/GC pressure remains high. Do not fully trust the client-declared `Content-Length`; enforce the limit on the **actual bytes read**. When the threshold is exceeded, reject with **413 Content Too Large** instead of computing HMAC over a truncated body.

## 7. Building the Canonical Request from Trusted Data

A good structure is an **HTTP adapter** that constructs immutable signed evidence and passes it to the verifier. For example:

~~~java
record SignedRequestEvidence(
    String method,
    String canonicalTarget,
    String contentType,
    String clientId,
    String keyId,
    String requestedTenantId,
    String timestamp,
    String nonce,
    String signatureBase64,
    byte[] bodyBytes
) {}
~~~

The adapter layer must validate **bounds and syntax** before building the record. Never allow callers to submit a raw `canonicalRequest` string and have the server trust it.

For the example contract in section 4, a builder might look like this:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class CanonicalHmacV1 {

    static byte[] encode(SignedRequestEvidence r) {
        String digest;
        try {
            digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(r.bodyBytes()));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        String value = String.join("\n",
            "HMAC-REQUEST-V1",
            r.method(),
            r.canonicalTarget(),
            r.contentType(),
            r.clientId(),
            r.keyId(),
            r.requestedTenantId(),
            r.timestamp(),
            r.nonce(),
            digest
        );
        return value.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

### The adapter must detect ambiguous headers

`request.getHeader("X-Key-Id")` typically returns only the first value and can mask duplicate headers. A helper that enforces exactly one value:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;
import java.util.List;
import org.springframework.security.authentication.BadCredentialsException;

final class SignedHeaderReader {

    static String exactlyOne(
            HttpServletRequest request, String headerName) {
        List<String> values =
            Collections.list(request.getHeaders(headerName));

        if (values.size() != 1
                || values.get(0) == null
                || values.get(0).isBlank()
                || values.get(0).contains(",")
                || values.get(0).contains("\r")
                || values.get(0).contains("\n")) {
            throw new BadCredentialsException(
                "authentication_failed");
        }
        return values.get(0);
    }
}
~~~

This helper is intentionally designed for **single-valued headers** under the signing contract; if a contract permits commas as valid characters, you need a parser matching that header's semantics rather than mechanically applying the rule above. The contract should also specify length and format limits for client ID, key ID, tenant, timestamp, nonce, and signature. When a gateway folds duplicate headers into a comma-separated string, the adapter must reject non-conforming values.

### About the canonical target

In a simple example, you can extract:

~~~java
String path = request.getRequestURI();
String query = request.getQueryString();
String target = query == null ? path : path + "?" + query;
~~~

This is merely **extraction**, not automatic canonicalization. The application must specify requirements for URL encoding, context path, proxy rewrites, duplicate query keys, `//`, dot segments, and `%2f`/`%2F` variants. For contracts that only allow targets on a canonical endpoint set, **reject** ambiguous input. Do not use a client-supplied `X-Original-URI` header to replace the target.

## 8. Verifying HMAC, Credentials, and Replay

An authentication service needs to select the exact credential, without trying multiple secrets for the same request. Suppose the registry stores:

| key ID | client | owner tenant | status | secret_ref |
| --- | --- | --- | --- | --- |
| `partner-a-k3` | partner-a | tenant-a | REVOKED | vault/a/k3 |
| `partner-a-k4` | partner-a | tenant-a | ACTIVE | vault/a/k4 |
| `partner-b-k1` | partner-b | tenant-b | ACTIVE | vault/b/k1 |

When a request declares `X-Key-Id: partner-a-k4`, the server **uses only secret K4**, even if K3 is still in the registry. If K4 fails signature verification, do not fall back to K3 or the "latest" key.

A minimal HMAC comparison:

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacSha256Verifier {

    static boolean matches(
            byte[] secret,
            byte[] canonicalBytes,
            String signatureBase64) {
        if (secret == null || secret.length == 0
                || canonicalBytes == null || signatureBase64 == null
                || signatureBase64.length() > 128) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException e) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(canonicalBytes);

            return received.length == expected.length
                && MessageDigest.isEqual(received, expected);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Cryptographic provider failure", e);
        }
    }
}
~~~

Secrets should be generated with a CSPRNG and stored in a secret manager; read only when needed, enforce access controls, and never log them. If the secret manager returns a `byte[]` copy owned exclusively by the caller, you may zero out the array after use; do not zero out an array that is cached or shared outside your ownership. The HMAC key **must never be derived from the client ID or key version**.

### Conditions for a request to be authenticated

1. HTTP headers and structure match the contract with no ambiguity.
2. Credential exists, belongs to the declared client/tenant per the model, has status ACTIVE, and `validFrom <= serverNow < expiresAt`; client/tenant is not DISABLED.
3. Revocation status is sufficiently fresh: if the registry/vault cannot prove the credential is still valid, **fail closed**.
4. HMAC matches on **canonical bytes** built from the actual request.
5. Timestamp has a valid format and falls within the acceptance window, e.g., ±5 minutes on the server clock.
6. Nonce is recorded **atomically if absent** in a store shared across verifiers; recording the nonce happens **after the HMAC signature is verified**.
7. On success, return the authenticated principal and **server-determined** authorities, never taking roles from headers.

The replay key can be `(credentialId, nonce)`, and the TTL must cover the entire period the request can still fall within the timestamp window. If a request with a future-skewed timestamp remains valid for several more minutes, a short TTL counted only from receipt time could allow replay after the nonce expires. Use an appropriate atomic insert-if-absent mechanism in Redis/DB, not a per-instance `HashSet`.

**Replay protection does not replace business idempotency**: two requests with different nonces but the same order-creation intent may still require an `Idempotency-Key` and appropriate business constraints.

## 9. HMAC Authentication Filter in SecurityFilterChain

A `OncePerRequestFilter` interfaces with the Servlet request, captures the body, and invokes `AuthenticationManager`/the authentication service. Below is a structural outline focusing on integration; `HmacHttpExtractor` and `HmacRequestAuthenticator` are **application contracts**, implemented using the rules already described.

~~~java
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

interface HmacHttpExtractor {
    SignedRequestEvidence extract(ReplayableRequest request)
        throws AuthenticationException;
}

interface HmacRequestAuthenticator {
    // Can be implemented via AuthenticationManager and
    // AuthenticationProvider; returns an authenticated Authentication.
    Authentication authenticate(SignedRequestEvidence evidence)
        throws AuthenticationException;
}

final class HmacMvcFilter extends OncePerRequestFilter {
    private final HmacHttpExtractor extractor;
    private final HmacRequestAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    HmacMvcFilter(
            HmacHttpExtractor extractor,
            HmacRequestAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.extractor = extractor;
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        ReplayableRequest wrapped;
        Authentication authentication;

        try {
            wrapped = ReplayableRequest.capture(request, 1024 * 1024);
            SignedRequestEvidence evidence =
                extractor.extract(wrapped);
            authentication = authenticator.authenticate(evidence);

            if (authentication == null
                    || !authentication.isAuthenticated()) {
                throw new BadCredentialsException(
                    "authentication_failed");
            }

        } catch (ReplayableRequest.BodyTooLargeException ex) {
            SecurityContextHolder.clearContext();
            response.sendError(413);
            return;

        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        SecurityContext securityContext =
            SecurityContextHolder.createEmptyContext();
        securityContext.setAuthentication(authentication);
        SecurityContextHolder.setContext(securityContext);

        try {
            // Controller re-reads the exact bytes that were signed.
            chain.doFilter(wrapped, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

**Scope of the example:** `HmacMvcFilter` assumes a synchronous Servlet application, JSON endpoints with small bodies, and an `extractor` that builds the full canonical target/headers/body per the signing contract. `authenticator` must build the principal/authorities from the registry after verifying the signature and replay; it must never return an authenticated token merely because a key ID header is present. For async dispatch, you must design `SecurityContext` lifecycle and wrapper handling appropriately; the example above does not cover non-blocking I/O.

Because the filter runs **before** some Spring Security exception-handling filters, an `AuthenticationException` thrown directly here is not guaranteed to be caught by a downstream `ExceptionTranslationFilter`. The example explicitly invokes `AuthenticationEntryPoint`. Infrastructure errors when reading the secret/replay store must be translated into an appropriate response **without letting the request proceed**. When using `AbstractAuthenticationProcessingFilter` instead of `OncePerRequestFilter`, you can leverage the framework's success/failure handlers.

## 10. Configuring Spring Security 6 for the HMAC API Path

Example of a dedicated `SecurityFilterChain` for `/api/hmac/**`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
class HmacMvcSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain hmacApiChain(
            HttpSecurity http,
            HmacHttpExtractor extractor,
            HmacRequestAuthenticator authenticator)
            throws Exception {

        AuthenticationEntryPoint entryPoint =
            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);

        var hmacFilter = new HmacMvcFilter(
            extractor, authenticator, entryPoint);

        return http
            .securityMatcher("/api/hmac/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .exceptionHandling(exceptions -> exceptions
                .authenticationEntryPoint(entryPoint))
            .authorizeHttpRequests(authz -> authz
                .anyRequest().authenticated())
            .addFilterBefore(
                hmacFilter,
                UsernamePasswordAuthenticationFilter.class)
            .build();
    }
}
~~~

Application-specific interfaces require beans/implementations; this code is illustrative configuration, and another chain will be needed if the application also serves non-HMAC endpoints.

**CSRF:** only disable CSRF in a stateless machine-to-machine API chain authenticated per request with HMAC and **not using browser cookies/sessions** on the same authentication path. Do not blindly disable CSRF for web applications with cookie-based login.

**Filter registration:** avoid registering the same `HmacMvcFilter` twice: once as a global Servlet filter and once inside `SecurityFilterChain`. If the filter runs twice, the first execution may record the nonce and the second will report a replay. If Spring Boot auto-registers a `Filter` bean, inspect/adjust registration so the filter runs only in its intended position.

`.anyRequest().authenticated()` only requires an authenticated principal; **it does not grant all permissions**. Endpoints must enforce specific permissions afterward.

## 11. Spring MVC Controller Retrieving the Trusted Identity

A controller can receive the principal set by Spring Security via `@AuthenticationPrincipal`, and the payload via `@RequestBody`:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

record OrderInput(
    @NotBlank String orderId,
    @Positive long amount
) {}

record OrderResult(
    String orderId,
    String status
) {}

record HmacPrincipal(
    String clientId,
    String ownerTenantId,
    String credentialId
) {}

interface OrderPolicy {
    void requireCreatePermission(
        HmacPrincipal principal,
        String targetTenantId,
        String orderId
    );
}

interface OrderService {
    OrderResult create(
        String effectiveTenantId,
        OrderInput body
    );
}

@RestController
@RequestMapping("/api/hmac/orders")
final class OrderController {
    private final OrderPolicy policy;
    private final OrderService orders;

    OrderController(OrderPolicy policy, OrderService orders) {
        this.policy = policy;
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderResult> create(
            @AuthenticationPrincipal HmacPrincipal principal,
            @RequestHeader("X-Tenant-Id") String requestedTenant,
            @Valid @RequestBody OrderInput body) {

        // Principal comes from SecurityContext, not from
        // caller-declared X-Client-Id or roles.
        policy.requireCreatePermission(
            principal, requestedTenant, body.orderId());

        OrderResult result = orders.create(requestedTenant, body);
        return ResponseEntity.ok(result);
    }
}
~~~

This example **explicitly requires** `OrderPolicy.requireCreatePermission(...)` to verify that `requestedTenant` matches the tenant in the verified canonical request, is permitted for the principal/action/resource, and returns/confirms a trusted effective tenant before `orders.create` is called. In real production systems, it is safer to pass `effectiveTenantId` from an **authenticated/authorized tenant context** rather than re-reading the header directly in the controller. If that cross-check cannot be proven, the controller snippet must be modified so `requestedTenant` is not used as the query tenant.

A tighter multi-tenant version has the policy return the confirmed tenant:

~~~java
String effectiveTenant =
    tenantAuthorization.requireAuthorizedTenant(
        principal, requestedTenant, "CREATE_ORDER", body.orderId());

OrderResult result = orders.create(effectiveTenant, body);
~~~

Here `tenantAuthorization` must cross-check the tenant **signed in the request** against the tenant header/path, while checking grants and tenant status. Relying solely on a valid HMAC is insufficient to authorize tenant B using tenant A's secret.

### Warnings about MVC data binding

- `@RequestBody` and validation run after the filter; if the HMAC is invalid, neither the controller nor data writes may be invoked.
- If the body contains a `tenantId` field, compare it against the effective tenant decided by policy; never use that field to pick a database.
- If the resource ID is in the path (`/orders/{id}`), verify resource ownership before writing and check the corresponding tenant to prevent cross-tenant IDOR.
- DTOs only validate syntax and field constraints; they do not replace authentication or authorization.
- Data from `@RequestHeader`, `@PathVariable`, or `@RequestParam` remains client input; use it for security decisions only per the signing contract and policy.

## 12. Handling Errors at the Right Spring Security and Spring MVC Layer

| Situation | Detection layer | Response approach |
| --- | --- | --- |
| Missing/duplicate/malformed HMAC header | Filter/extractor | 401 or syntax error per contract, without leaking details |
| Unknown Key ID, invalid signature | Authenticator/provider | Generic 401 |
| Key REVOKED/EXPIRED, client DISABLED | Authenticator/provider | Generic 401 |
| Timestamp too old/future, duplicate nonce | Authenticator/replay guard | Generic 401 |
| Body exceeds limit before authentication | Filter/ingress | **413** |
| Secret manager/registry/nonce store failure | Auth infrastructure | Fail closed; 503/401 per policy and alert |
| Valid HMAC but missing endpoint/tenant permission | Authorization | Usually **403**, may mask resource existence per policy |
| `@Valid` fails on authenticated body | MVC validation | 400 per contract |
| Unreadable/unparseable JSON after authentication | `HttpMessageConverter` | 400 per contract |
| Controller throws business error | Service/MVC handler | Domain-specific error code, not treated as an HMAC error |

`@ControllerAdvice` is useful for controller, validation, and MVC errors. However, exceptions thrown in a security filter before `DispatcherServlet` are **not guaranteed** to be handled by `@ControllerAdvice`. Similarly, `ExceptionTranslationFilter` does not automatically catch exceptions thrown **before** it is invoked in the chain; a custom filter needs its own failure handling mechanism.

Do not return specific messages such as "Key K4 exists but is revoked" to untrusted callers, as that creates a credential-probing oracle. Internal logs/audits may record a bounded reason code and correlation ID, without logging secrets, signatures, sensitive bodies, or full canonical requests.

## 13. Testing via MockMvc and Real HTTP

A test suite that only calls `HmacSha256Verifier.matches(...)` is insufficient. With Spring MVC, you must verify that **the filter actually runs**, the controller receives the original body, and `SecurityContext` holds the right principal.

### Integration test matrix

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| MVC-01 | Valid HMAC, valid JSON body | Controller reads exact body, processes per permissions |
| MVC-02 | Invalid HMAC | 401, controller is not invoked |
| MVC-03 | One byte of body altered after signing | Invalid HMAC, no side effects |
| MVC-04 | JSON with different whitespace/field order | Different digest if signing raw bytes |
| MVC-05 | Empty body / `{}` | Distinct hash per case, per endpoint policy |
| MVC-06 | Body 1 byte over limit | 413, no unbounded read |
| MVC-07 | Duplicate key ID or tenant header | Reject ambiguous input |
| MVC-08 | Valid Key ID but signed with another key's secret | 401, no fallback |
| MVC-09 | Credential REVOKED, HMAC still valid | Rejected before business logic |
| MVC-10 | Client/tenant DISABLED | Rejected even when credential is ACTIVE |
| MVC-11 | Timestamp outside window | Rejected |
| MVC-12 | Reused nonce on same instance | Replay rejected |
| MVC-13 | Duplicate nonce across two gateways/instances | At most one request accepted |
| MVC-14 | Valid HMAC but missing resource permission | 403/response per policy, no data modified |
| MVC-15 | Client A signs request for tenant B without grant | Authorization denied, no tenant B data leaked |
| MVC-16 | Proxy rewrites path, query, or content encoding | Result matches canonical contract |
| MVC-17 | Spoofed `X-Original-URI` header | Never used as a trusted signing source |
| MVC-18 | Two consecutive requests on same thread | No principal/`SecurityContext` leakage |
| MVC-19 | Filter registered twice | Test detects and fixes; nonce not recorded twice |
| MVC-20 | Controller uses `@Valid @RequestBody` | HMAC runs before validation, body still readable |
| MVC-21 | Registry/replay store disconnected | Fail closed, alert emitted, business logic not invoked |
| MVC-22 | Grant/credential recently revoked but cache stale | Meets defined freshness requirements |

### Sample MockMvc test

You can use `@SpringBootTest` and `@AutoConfigureMockMvc` to test through the real security chain. The test fixture must have test secrets, a fixed clock, an independent signer, and a properly reset nonce store:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacMvcIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    IndependentTestSigner signer; // Project-defined fixture.

    @Test
    void validHmacPreservesBodyForMvcController() throws Exception {
        byte[] body = "{\"orderId\":\"o-101\",\"amount\":125000}"
            .getBytes(StandardCharsets.UTF_8);

        // Fixture signs the EXACT bytes sent using the HMAC-REQUEST-V1 contract.
        String signature = signer.sign(
            "POST", "/api/hmac/orders?currency=VND",
            "application/json",
            "partner-a", "partner-a-k4", "tenant-a",
            "2026-11-28T04:00:00Z",
            "nonce-mvc-001", body);

        mvc.perform(post("/api/hmac/orders")
                .queryParam("currency", "VND")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Client-Id", "partner-a")
                .header("X-Key-Id", "partner-a-k4")
                .header("X-Tenant-Id", "tenant-a")
                .header("X-Timestamp", "2026-11-28T04:00:00Z")
                .header("X-Nonce", "nonce-mvc-001")
                .header("X-Signature", signature)
                .content(body))
            .andExpect(status().isOk());

        // Beyond HTTP 200, assert OrderService received the exact DTO/bytes,
        // principal/tenant, and DB has only permitted changes.
    }
}
~~~

`IndependentTestSigner` is a **fixture you implement yourself**, not a built-in Spring class. The test must also pin the server clock to match the illustrative timestamp or generate a timestamp within the acceptance window; if run directly against the real clock, the test will fail because the timestamp is stale. `queryParam` and how `MockMvc` constructs `getQueryString()` must be verified against the contract bytes; the independent signer must use the exact target of the actual request.

**Do not merely mock the authenticator to return success and conclude that HMAC is properly integrated.** At least one test suite must run the real `AuthenticationManager`, HMAC verifier, credential registry, and replay guard with test data. Another suite must send calls through a real ingress/gateway to catch rewrite and forwarded-header differences that `MockMvc` does not fully reproduce.

## 14. Operations: Key Rotation, Caching, and Multiple Instances

In practice, clients may maintain multiple ACTIVE key versions during key rotation. The registry must identify each secret by an immutable key ID/version and track its status and validity window. **Each request must be verified using only the specified secret**, with no fallback on signature mismatch.

When a secret is suspected of compromise, mark the credential **REVOKED** and propagate the status to all verifiers. Updating the database alone does not guarantee that nodes caching `ACTIVE` have stopped accepting requests. You need revision/event invalidation, bounded staleness, and a fail-closed policy when freshness cannot be proven. If the SLA guarantees that "every request started after a revoke commit is blocked," you must use a sufficiently fresh state mechanism/authoritative lookup at the verification point or deny when verification is impossible; asynchronous pub/sub + TTL alone does not prove that guarantee.

For multi-client/multi-tenant systems, beyond key state, you must check **disabled clients, disabled tenants, and target grants**. A principal with a valid HMAC must not use tenant A's key to access tenant B if lacking permission. Downstream services must trust only the authenticated tenant context, never reading self-declared headers as the source for database selection.

### Appropriate monitoring metrics

| Signal | Purpose |
| --- | --- |
| Authentication success/failure by route and gateway | Monitor integration health |
| `SIGNATURE_MISMATCH` by contract/route | Detect canonicalization or secret/config errors |
| Replay detected and nonce store errors | Detect replays and infrastructure incidents |
| Requests by ACTIVE key version | Track key rotation progress |
| Propagation lag of REVOKED/DISABLED updates to each verifier | Measure old-key acceptance window |
| 413 rate and body-size distribution | Guard against memory/DoS issues |
| Authorization denied after successful authentication | Distinguish missing permissions from invalid signatures |
| Proxy rewrite/forwarded metadata errors | Control consistency across the gateway |

Detailed logs must have proper access controls and retention; never log secrets, sensitive bodies, signatures, or canonical requests containing personal data. Avoid putting high-cardinality key IDs/tenant IDs into aggregated metric labels.

## 15. Practice Exercise and Completion Criteria

### Scenario

A Spring MVC application places HMAC logic inside a `HandlerInterceptor`. `preHandle` reads the entire request body to compute SHA-256, and then a `@PostMapping` controller uses `@RequestBody`. The ingress rewrites `/api/hmac/orders` to `/orders`; the interceptor builds the canonical target from the post-rewrite URI. Nonces are stored in a per-JVM `HashSet`. The controller reads `X-Tenant-Id` and uses it directly as a query condition. When K3 is REVOKED, a gateway still keeps a `K3=ACTIVE` snapshot in its cache for 60 seconds.

Explain:

1. Why is `HandlerInterceptor` not the best place to implement the sole HMAC mechanism?
2. Why might the controller receive an empty body even though the HMAC signature succeeded?
3. How do you ensure the canonical target matches when the ingress rewrites the path?
4. Why does a `HashSet` nonce store fail to prevent replay across instances?
5. Is a valid HMAC with tenant A's secret sufficient to authorize access to tenant B?
6. With K3 REVOKED while a cache is stale, what mechanism is needed to meet committed revocation SLAs?
7. When the registry/vault/replay store fails, may the system bypass HMAC to continue business processing?

**Solution hints:** use a Spring Security filter at the authentication boundary before MVC; capture the raw body with a size bound and pass a replayable wrapper downstream; define the canonical target at the gateway trust boundary; nonces must be recorded atomically in a shared store; authorization checks principal–tenant–action–resource; revocation requires freshness and fail-closed behavior; failures in authentication dependencies must never lead to fail-open behavior.

### Implementation checklist

Before considering the Spring MVC integration complete, verify:

- The HMAC filter is applied to the exact endpoints and runs exactly once in the configured chain.
- The canonical contract defines method/URI/header/body bytes and consistent proxy rules, backed by independent test vectors.
- The filter does not lose `@RequestBody`; body bytes are bounded and properly replayed.
- Credential lookup resolves to the right secret/version with sufficiently fresh state, including disabled clients/tenants.
- HMAC comparison is timing-safe; timestamp/nonce replay protection works cluster-wide.
- The filter creates a `SecurityContext` and trusted server-side principal, and cleans up after the request.
- Controllers and services use the **authorized effective tenant**, never trusting self-declared headers or body fields as authority.
- 401, 403, 413, and infrastructure errors return consistent responses without leaking secrets.
- Unit, contract, MockMvc, and gateway E2E tests include negative tests for body tampering, canonical URI, replay, revocation, IDOR, and filter ordering.
- Metrics/audits support investigation without storing shared secrets or sensitive data.

**HMAC with Spring MVC is not merely a cryptographic check inside a controller.** It is an authentication boundary that must sit ahead of the MVC flow, preserve raw request bytes and the canonical contract across the gateway, derive the principal from verified credentials, prevent replay, and leave access-control decisions to authorization. When these responsibilities are cleanly separated and tested across layers, a Spring MVC application can authenticate multiple clients with HMAC while maintaining control over key rotation, tenant isolation, and operational failures.
