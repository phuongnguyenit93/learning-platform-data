# ContentCachingRequestWrapper in Spring MVC and HMAC Authentication

## 1. Why Understand `ContentCachingRequestWrapper`?

In Spring MVC, controllers typically receive data via `@RequestBody`. Spring uses `HttpMessageConverter` to read `HttpServletRequest.getInputStream()` and convert JSON, text, or binary bodies into Java objects.

For module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, requests also pass through HTTP authentication using HMAC with a shared secret. Client and server must agree on a **canonical request** that may include method, URI, query string, headers, and body hash. The server uses the corresponding key to verify the signature, check timestamp/nonce against replay, handle key rotation, and establish an identity so Spring Security can evaluate authorization.

A problem arises when the HMAC verifier needs to read **the entire body before the controller** to check the signature: the Servlet request body is a data stream where reading typically advances the cursor to the end. If the verifier reads it all and forwards the original request, the controller may have no body left to parse.

`ContentCachingRequestWrapper` is a useful tool for *observing content that has passed through the stream*, yet it is frequently mistaken for a body-replay solution. This lesson explains exactly what it does, where its limits lie, and how to integrate with Spring MVC while preserving request integrity.

**Key point to remember:** `ContentCachingRequestWrapper` caches bytes read **through the wrapper**, but **does not automatically rewind the stream** for downstream layers to re-read. If HMAC authentication requires reading the body before the controller runs, a purpose-built body buffering and replay mechanism is usually required.

## 2. How Does `ContentCachingRequestWrapper` Work?

`ContentCachingRequestWrapper` belongs to `org.springframework.web.util` in Spring Web. It extends `HttpServletRequestWrapper` and stores content read from the wrapper's `getInputStream()` or `getReader()`.

Common APIs:

| API | Role | Points to note |
| --- | --- | --- |
| `new ContentCachingRequestWrapper(request)` | Wraps the request to observe the body as components read it | Instantiating the wrapper does not mean the body is already cached |
| `new ContentCachingRequestWrapper(request, contentCacheLimit)` | Limits how many bytes are stored in the cache | This is a **cache** limit, not inherently a policy rejecting oversized requests |
| `getInputStream()` | Lets downstream read the stream while saving read bytes into the cache | Reading to EOF still drains the underlying stream |
| `getReader()` | Lets downstream read character content, caching when read via wrapper | Watch character encoding and alternating Reader/InputStream calls |
| `getContentAsByteArray()` | Returns a copy of bytes the wrapper has observed so far | Can be empty, incomplete, or truncated at the cache limit |
| `handleContentOverflow(int)` | Hook to customize behavior when exceeding the cache limit | Default behavior does not automatically return HTTP 413 |

Two examples show the difference between **having a wrapper** and **having cached data**.

### 2.1. Before the body is read

```java
ContentCachingRequestWrapper wrapper =
        new ContentCachingRequestWrapper(request, 1024 * 1024);

// No component has read the body from the wrapper yet.
byte[] beforeRead = wrapper.getContentAsByteArray();
// Usually byte[0], even if the client sent a JSON body.
```

The wrapper does not read the entire body in its constructor. Therefore, HMAC verification code relying on `getContentAsByteArray()` right after instantiation often signs the hash of **an empty body**.

### 2.2. After downstream reads the body

```java
ContentCachingRequestWrapper wrapper =
        new ContentCachingRequestWrapper(request, 1024 * 1024);

chain.doFilter(wrapper, response);

// Re-read the observed content, e.g., after
// @RequestBody/HttpMessageConverter has consumed the request body.
byte[] observed = wrapper.getContentAsByteArray();
```

This is a valid pattern for controlled logging/observability. However, checking the HMAC signature only after `chain.doFilter` means the controller may already have run and produced side effects. **Never use this pattern to decide whether a request is allowed to execute business logic.**

In the example, if the controller does not read the body, `observed` may remain empty; if the controller reads only part of it, the cache may contain only that part; if it exceeds `contentCacheLimit`, the cache will not contain all bytes. Even when not fully cached, downstream can still read content beyond the cache limit.

## 3. Data Model: Caching to Observe vs. Buffering to Replay

Two distinct requirements must be separated:

1. **Observational caching:** you only want to inspect the request body that the controller read. You can use `ContentCachingRequestWrapper` and read `getContentAsByteArray()` after `chain.doFilter`.
2. **Pre-authentication body verification:** you must verify the signature over the actual body **before** letting the controller run. You need to read bytes, verify, and forward a request from which downstream can still re-read those exact bytes.

```mermaid
flowchart TD
    A["HTTP POST body"] --> B{"Purpose?"}
    B -->|"Post-processing observation"| C["ContentCachingRequestWrapper"]
    C --> D["chain.doFilter(wrapper, response)"]
    D --> E["MVC reads body"]
    E --> F["getContentAsByteArray()\nobserved bytes only"]
    B -->|"Mandatory HMAC before controller"| G["Bounded body read"]
    G --> H["Hash body + canonical request"]
    H --> I{"Signature, timestamp,\nnonce, key valid?"}
    I -->|Invalid| J["401 or appropriate error\nDo not call downstream"]
    I -->|Valid| K["Create replayable request\nwith exact verified bytes"]
    K --> L["SecurityContext + chain.doFilter"]
    L --> M["MVC re-reads signed body"]
```

There is no API guarantee that `ContentCachingRequestWrapper.getInputStream()` will rewind/reset after a consumer reads it. Even if `getContentAsByteArray()` returns all bytes, the downstream request stream may still be at EOF.

### Mistake example to recognize

```java
// WRONG: verifier drains the body and forwards the same wrapper.
ContentCachingRequestWrapper cached =
        new ContentCachingRequestWrapper(request);

byte[] body = cached.getInputStream().readAllBytes();
verifyHmac(request, body);

chain.doFilter(cached, response); // @RequestBody may see EOF.
```

`readAllBytes()` here is only to illustrate the bug; it also lacks a size bound. Authentication might succeed while Spring MVC fails to parse the body. This is an integration error, not a cryptographic error.

## 4. Why Must the Body Be Verified Before the Controller?

Suppose a client signs a request:

```http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-42
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: nonce-001
X-Signature: <base64-hmac>

{"invoiceId":"INV-7","amount":50000}
```

If the signing contract includes the SHA-256 of the body, any modification to `invoiceId` or `amount` must invalidate the signature. Therefore, the verifier must compute the body hash over **the bytes actually received by the server per the canonicalization contract**.

Common anti-patterns:

- Taking `X-Body-SHA256` sent by the client and trusting it without recomputing the hash over the body.
- Parsing JSON into an object, re-serializing it, and signing the new JSON string while the client signed raw bytes. Whitespace, field ordering, or escaping can make the two sides differ.
- Verifying the signature in `HandlerInterceptor`'s `afterCompletion`, after the controller has already written to the database.
- Calling `getContentAsByteArray()` before anyone reads the body and treating the empty result as a valid body.
- Verifying the original body while forwarding a middleware-transformed body to the controller; business logic then processes data different from what the signature protected.

**Principle:** information that affects business decisions must be bound into the signature per the contract; a request failing authentication must never cause side effects before being rejected.

## 5. Two Integration Approaches Suitable for Spring MVC

### 5.1. Using `ContentCachingRequestWrapper` for post-processing auditing

If the goal is solely to monitor processed requests, a filter like this works:

```java
public final class RequestAuditFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        ContentCachingRequestWrapper wrapper =
                new ContentCachingRequestWrapper(request, 64 * 1024);

        try {
            chain.doFilter(wrapper, response);
        } finally {
            byte[] observed = wrapper.getContentAsByteArray();
            // Log only safe information, e.g., length, request ID.
            recordObservedBodyLength(observed.length);
        }
    }

    private void recordObservedBodyLength(int observedLength) {
        // Replace with application-owned metric/logger.
    }
}
```

This approach **is not for HMAC authentication**. The cache may contain only part of the body; never log the body, secrets, signatures, or verbatim personal data. If the API uses content encoding, clarify which layer's bytes the metric measures.

When other filters also wrap the request, test the ordering to ensure the audit component observes the bytes read through the wrapper, and do not assume MVC fully reads every request.

### 5.2. Using a buffered/replayable request when HMAC signs the body

For mandatory HMAC before business logic, build a separate wrapper that actually stores **the entire bounded body** and serves fresh streams downstream. A pipeline can be structured as:

```text
HTTP request
  -> HmacBodyAuthenticationFilter
     -> bound request body
     -> read raw body bytes
     -> hash bytes and reconstruct canonical request
     -> fetch secret/key version, verify HMAC
     -> validate timestamp + atomic nonce
     -> set verified Authentication
     -> new ReplayableBodyRequest(request, verifiedBytes)
     -> chain.doFilter(replayableRequest, response)
  -> AuthorizationFilter / Spring MVC
     -> @RequestBody re-reads verifiedBytes
  -> controller
```

`ContentCachingRequestWrapper` can still be used at another layer for observability, but it **does not replace the replay wrapper** in this pipeline.

## 6. Java Example: Replayable Body for Synchronous Servlet API

The following example illustrates a request wrapper for **blocking** APIs with small bodies, without nonblocking async/streaming support. It is not a general-purpose library for multipart or large data streams.

```java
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

public final class ReplayableBodyRequest extends HttpServletRequestWrapper {

    private final byte[] body;
    private final Charset charset;

    public ReplayableBodyRequest(
            HttpServletRequest delegate, byte[] verifiedBody) {
        super(delegate);
        this.body = verifiedBody.clone();

        String encoding = delegate.getCharacterEncoding();
        // Default to UTF-8 as the JSON API policy in this example.
        this.charset = encoding == null
                ? StandardCharsets.UTF_8
                : Charset.forName(encoding);
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener readListener) {
                throw new UnsupportedOperationException(
                        "Nonblocking reads are not supported by this wrapper");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        return new BufferedReader(
                new InputStreamReader(getInputStream(), charset));
    }

    @Override
    public int getContentLength() {
        return body.length;
    }

    @Override
    public long getContentLengthLong() {
        return body.length;
    }
}
```

Notable points:

- The constructor clones the body; downstream receives an independent byte copy from the source array.
- Every call to `getInputStream()` creates a new stream from the same bytes. Thus `@RequestBody` can read the content used to compute the signature.
- `getReader()` decodes using the resolved charset. If the API contract permits only UTF-8, validate `Content-Type`/charset instead of accepting arbitrary charsets.
- `getContentLength()` returns the buffered body length. Since the body is unchanged, this matches the bytes provided to MVC.
- `setReadListener` here **intentionally does not support** nonblocking I/O; applications using async/streaming must implement the full `ServletInputStream` contract or adopt a different strategy.
- Do not buffer large uploaded files into the heap. For multipart or streaming endpoints, design streaming HMAC/digest verification, resource bounds, and dedicated lifecycles.

This pattern also intentionally allows reading the body multiple times; that can be convenient for MVC in small APIs, but should not be assumed as universal behavior across all wrappers or `ContentCachingRequestWrapper`.

### 6.1. Reading the body with a size bound

Never call `readAllBytes()` directly on unbounded Internet input. An example helper:

```java
public static byte[] readBodyLimited(
        HttpServletRequest request, int maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be >= 0");
    }
    long declaredLength = request.getContentLengthLong();
    if (declaredLength > maxBytes) {
        throw new BodyTooLargeException();
    }

    try (var result = new ByteArrayOutputStream()) {
        byte[] chunk = new byte[8192];
        int total = 0;
        int read;
        var input = request.getInputStream();

        while ((read = input.read(chunk)) != -1) {
            if (read > maxBytes - total) {
                throw new BodyTooLargeException();
            }
            result.write(chunk, 0, read);
            total += read;
        }
        return result.toByteArray();
    }
}

public static final class BodyTooLargeException extends IOException {
}
```

Imports for `java.io.ByteArrayOutputStream` and `java.io.IOException` are needed. The example bounds total bytes held in RAM, though production needs gateway/server input limits, read timeouts, and slow-streaming request protection. `Content-Length` can be absent or untrustworthy; the loop must still enforce the limit on actual bytes read. Limit violations should return `413 Content Too Large` per contract rather than turning into signature errors.

For chunked bodies, the servlet container strips transfer-encoding framing before the application reads the stream; define clearly which byte representation is signed. If a proxy compresses/decompresses, agree on whether signing occurs before or after that transformation.

## 7. Integrating with the Authentication Filter and Spring Security

The sample filter below assumes a separately implemented `HmacRequestAuthenticator` that takes the request and body bytes to return a verified `Authentication`. It is responsible for reconstructing the canonical request (method, URI, headers, body hash) and validating timestamp/nonce and key rotation.

```java
@FunctionalInterface
public interface HmacRequestAuthenticator {
    Authentication authenticate(
            HttpServletRequest request, byte[] body)
            throws AuthenticationException;
}
```

Filter flow:

```java
public final class HmacBodyAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final HmacRequestAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    public HmacBodyAuthenticationFilter(
            HmacRequestAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        byte[] body;
        try {
            body = readBodyLimited(request, MAX_BODY_BYTES);
        } catch (BodyTooLargeException ex) {
            response.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }

        final Authentication authentication;
        try {
            authentication = authenticator.authenticate(request, body);
            if (authentication == null
                    || !authentication.isAuthenticated()) {
                throw new BadCredentialsException("Invalid HMAC credential");
            }
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return; // Do not run MVC/controller when signature is invalid.
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        HttpServletRequest replayable =
                new ReplayableBodyRequest(request, body);

        // Placed outside catch(AuthenticationException) so downstream
        // errors are handled normally by Spring Security.
        chain.doFilter(replayable, response);
    }
}
```

Spring Security and Servlet imports are omitted for clarity. `readBodyLimited` and `BodyTooLargeException` are the helpers from the previous section. The example assumes authenticated requests do not hit charset errors when building the wrapper; in production, validate charset and body constraints **before** forwarding and enforce consistent error status codes. Never attach a principal if the verifier has not checked HMAC, freshness, nonce, and key state.

For APIs that do not require HMAC on certain endpoints (such as `/api/health`), use `shouldNotFilter` or an appropriate matcher/filter chain. A `permitAll` authorization rule **does not automatically stop a custom filter from requiring a signature**.

### 7.1. Security chain configuration

```java
@Bean
SecurityFilterChain signedApiSecurity(
        HttpSecurity http,
        HmacRequestAuthenticator authenticator) throws Exception {

    AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        // The HMAC scheme is part of this custom API contract.
        response.setHeader(
                HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"signed-api\"");
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Unauthorized\",\"status\":401}");
    };

    AccessDeniedHandler deniedHandler = (request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Forbidden\",\"status\":403}");
    };

    return http
            .securityMatcher("/api/**")
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .requestCache(cache -> cache.requestCache(
                    new NullRequestCache()))
            .exceptionHandling(errors -> errors
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler(deniedHandler))
            .authorizeHttpRequests(authz -> authz
                    .requestMatchers(
                            HttpMethod.POST, "/api/payments/**")
                        .hasAuthority("payments:create")
                    .anyRequest().authenticated())
            .addFilterBefore(
                    new HmacBodyAuthenticationFilter(
                            authenticator, entryPoint),
                    UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

This snippet targets Spring Security 6 and the Jakarta servlet namespace. Configuration imports are omitted; `HmacRequestAuthenticator` must be provided by the application. Disabling CSRF is appropriate only for stateless APIs using header credentials rather than browser-attached cookies; session-based web apps need their own CSRF configuration.

The HMAC filter is placed before authorization checks. When authentication fails inside the filter itself, it uses `AuthenticationEntryPoint` directly to return `401`. When a client is authenticated but lacks `payments:create`, the downstream `AuthorizationFilter` returns `403` via `AccessDeniedHandler`. HMAC only verifies identity based on the secret and signed fields; permissions must still come from policies/trustworthy server mappings.

**Do not register the same filter once as a global servlet filter and once in the Spring Security chain.** Configuration must ensure requests are not authenticated twice or processed out of order.

## 8. What Data Must the Canonical Request Be Built From?

With HMAC, body handling order is only part of the problem; client and server must also sign the exact same request representation.

Illustrative contract example (not a mandatory standard):

```text
METHOD + "\n" +
CANONICAL_PATH_AND_QUERY + "\n" +
LOWERCASE_SELECTED_HEADERS + "\n" +
BASE64(SHA256(EXACT_BODY_BYTES)) + "\n" +
TIMESTAMP + "\n" +
NONCE
```

Rules that must be explicitly documented with test vectors:

| Component | Questions to decide |
| --- | --- |
| Method | ASCII uppercase or preserve received method? |
| Path | Use client-sent URI or gateway-rewritten path? How is percent-encoding handled? |
| Query | Sort keys/values? Allow duplicate keys? How to keep `+` distinct from `%20`? |
| Header | Which headers are signed? How to trim whitespace, join multiple values, lowercase names? |
| Body | SHA-256 of which raw bytes? Sign content encoding or a normalized form? |
| Timestamp | ISO-8601 or epoch seconds? How much clock skew is allowed? |
| Nonce | Scoped uniquely by which client/key? What TTL, and how is it stored atomically? |
| Key rotation | Which key version does `keyId` point to? When are old keys invalidated and removed? |

If the HMAC signs a body hash, the replay wrapper must return **the exact bytes that were hashed**. Avoid parsing JSON and re-serializing it, because semantically equivalent JSON objects do not necessarily share identical byte sequences.

### Example of byte differences

```json
{"amount":50000,"currency":"VND"}
```

and:

```json
{ "currency": "VND", "amount": 50000 }
```

represent the same application data, yet their raw-byte SHA-256 hashes differ. If the contract does not canonicalize JSON, the signature must bind to the exact byte representation received; Spring MVC may parse them into the same object, but the verifier cannot treat two different bodies as identical.

## 9. How Do Timestamp, Nonce, and Key Rotation Relate to Body Caching?

`ContentCachingRequestWrapper` provides no cryptographic features, replay protection, secret selection, or authorization. Verifier/authorization code alone is responsible for:

1. Extracting the credential identifier (e.g., `X-Key-Id`) from the header per contract.
2. Looking up the valid secret/key version from a protected store; never expose secrets in logs or responses.
3. Constructing the canonical request from the properly determined method, URI, headers, and body hash.
4. Verifying the HMAC using a comparison mechanism resistant to timing differences; reject mismatches.
5. Validating the timestamp within the allowed window and ensuring the nonce is unused; atomically marking the nonce within the appropriate key/client scope.
6. Returning the principal along with trusted authorities; only then does Spring Security check permissions.

If the backend nonce store fails, never let a request proceed merely because the signature is valid. You must *fail closed*, record the operational error, and return an appropriate `5xx` (such as `503 Service Unavailable`). Turning every error into `BadCredentialsException` masks outages and skews metrics.

A validly signed request retried with the same nonce may be blocked before the controller, even if the first request already finished. Replay protection does not replace idempotency. For operations such as payments, design separate idempotency keys and retry semantics per the business contract.

## 10. Behavior Behind a Reverse Proxy and Gateway

Components in front of Spring MVC can alter requests: rewrite paths, modify `Host`, add forwarding headers, decompress, limit bodies, or normalize queries. If the client signs one byte sequence while the app verifies a different representation, `401` responses occur even when both sides share the correct secret.

Example:

```text
Client signs:     POST /v1/payments?currency=VND
Gateway rewrites: POST /internal/payments?currency=VND
MVC sees:         /internal/payments
```

If the canonical request requires the public path `/v1/payments`, the server must obtain trustworthy path information to verify. Never trust `X-Forwarded-Prefix` or `X-Original-URI` sent by arbitrary clients. Only use headers from tightly controlled, configured proxies; better yet, establish a clear contract among client, gateway, and service on **where signature verification happens**.

Bodies face similar issues: `Content-Encoding`, chunked transfer encoding, gateway decompression/normalization, and charsets can alter the bytes Spring MVC receives. Test empty bodies, Unicode JSON, encoded queries, duplicate headers, multipart (if supported), and traffic flowing through actual production gateway infrastructure.

## 11. Interaction with Spring MVC: Controller, Advice, Interceptor

### 11.1. `@RequestBody` and `HttpMessageConverter`

When receiving the request wrapper from the servlet filter chain, Spring MVC reads `getInputStream()` or `getReader()` of the request it is given. Thus, a properly replayed body enables:

```java
@RestController
@RequestMapping("/api/payments")
class PaymentController {

    @PostMapping
    ResponseEntity<String> create(
            @RequestBody CreatePaymentRequest payment) {
        // Example: check ownership/tenant in the business layer.
        return ResponseEntity.ok("accepted");
    }
}

record CreatePaymentRequest(String invoiceId, long amount) {}
```

This code illustrates the message converter receiving the JSON body after the filter has verified it. A real application requires validation, authorization policies, idempotency, transaction handling, and proper responses.

### 11.2. `HandlerInterceptor`

`HandlerInterceptor.preHandle` runs before the controller but after many Servlet/Spring MVC steps. It is not the appropriate default place to put full body-based HMAC authentication into the security context; you would have to deal with how the body is read, interceptor error handling, and whether the body remains intact. `postHandle` and `afterCompletion` run too late to prevent side effects that have already occurred.

### 11.3. `RequestBodyAdvice` and `ControllerAdvice`

`RequestBodyAdvice` lets you hook before/after the converter reads the body, but it is a Spring MVC extension point and does not automatically replace Spring Security filter authentication across all endpoints. For requests that bypass body converters or have empty bodies, advice may not run as expected. Even if advice is used to coordinate hashing, you must still ensure requests are rejected **before the controller** and identity is established at the proper place in the security pipeline.

`@ControllerAdvice` is typically used for exceptions during MVC processing. Errors originating inside an HMAC servlet/security filter can occur before MVC participates, so do not rely by default on `@ControllerAdvice` to return `401`. Using `AuthenticationEntryPoint` or a failure handler in the filter is a clearer choice.

## 12. Testing to Catch Empty Caches, Incomplete Caches, and Consumed Bodies

To catch real bugs, test both controller invocation counts and **the exact body bytes MVC receives**, not just HTTP status codes.

| Case | Expected outcome |
| --- | --- |
| Newly created `ContentCachingRequestWrapper`, body not yet read | `getContentAsByteArray()` is empty |
| Controller reads full body via wrapper | Cache holds observed body, up to limit |
| Controller does not read body | Cache may remain empty |
| Cache limit smaller than body | Cache does not contain full body; do not treat as complete hash |
| Verifier reads stream then reuses `ContentCachingRequestWrapper` | Catches bug where MVC reads EOF |
| Verifier reads bytes and uses `ReplayableBodyRequest` | Controller receives exact signed bytes |
| Invalid signature | `401`, controller does not run |
| Reused nonce or invalid timestamp | Blocked before controller |
| Valid HMAC but wrong authority | `403`, authorization still enforces rules |
| Request body exceeds limit | `413`, no principal issued / controller not called |
| Key/nonce dependency failure | Fail closed, controller not entered |
| Gateway rewrites URI/body/headers | Mismatch detected or handled per canonical contract |
| Two parallel requests with same nonce | At most one request passes replay check |
| Streaming or multipart endpoint | Requires dedicated strategy; do not blindly apply heap wrapper |

### 12.1. Integration testing Spring MVC and the security filter chain

Assuming the test fixture creates `MockMvc` with Spring Security filters, a valid client signer, a test key store, and a test nonce store:

```java
byte[] payload =
        "{\"invoiceId\":\"INV-7\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);

// signedHeaders(...) generates fresh timestamp/nonce and valid
// signature per the test fixture's canonical request contract.
mockMvc.perform(post("/api/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload)
                .headers(signedHeaders("POST", "/api/payments", payload)))
        .andExpect(status().isOk());
```

Observing `200` alone is not enough: capture the `CreatePaymentRequest` received by the controller and compare `invoiceId` and `amount` against the signed payload. Next, test changing `amount` after signing; expect `401` and confirm the service call count does not increase.

Example test for cache observation with a controller reading `@RequestBody`: after `chain.doFilter` finishes, compare `getContentAsByteArray()` with the payload **if the body is smaller than the cache limit and was actually read in full**. Do not apply that assertion to endpoints that do not read the body.

### 12.2. Dedicated unit test for the replay wrapper

```java
MockHttpServletRequest base = new MockHttpServletRequest();
base.setCharacterEncoding(StandardCharsets.UTF_8.name());

byte[] expected =
        "{\"message\":\"xin chào\"}".getBytes(StandardCharsets.UTF_8);

ReplayableBodyRequest replayable =
        new ReplayableBodyRequest(base, expected);

byte[] first = replayable.getInputStream().readAllBytes();
byte[] second = replayable.getInputStream().readAllBytes();

assertArrayEquals(expected, first);
assertArrayEquals(expected, second);
```

Calling `readAllBytes()` in a unit test is safe because `expected` is test-constructed and fixed-size; never repeat that pattern to read unbounded bodies directly from Internet requests.

Add integration tests for encoding, content-type, empty bodies, requests missing content-length, already-committed responses, filter order, and cases where the framework calls `getReader()`. In particular, test against a real container/transport if async or multipart is used.

## 13. Checklist for Production Design

1. **Clarify the wrapper's purpose.** If only logging/tracing after the controller reads, `ContentCachingRequestWrapper` fits; if the verifier must read before the controller, design dedicated body replay.
2. **Bound resources.** Set max body sizes, timeouts, and gateway limits, separating small JSON from streaming/multipart.
3. **Sign the exact representation.** Define canonical method, URI, headers, and body hash; preserve the exact verified bytes when passing down to MVC.
4. **Verify credentials thoroughly.** HMAC signature, timestamp, atomic nonce, key rotation, and principal/tenant mapping from trusted sources.
5. **Separate authentication from authorization.** Authentication filter returns `401` for bad credentials; Spring Security authorization returns `403` when permissions are lacking.
6. **Execute in the right order.** Call `chain.doFilter(replayableRequest, response)` only after verification succeeds; never invoke downstream on failure.
7. **Never log sensitive data.** Caches can hold payment bodies, tokens, or PII; prefer safe metrics, request IDs, and internal error codes.
8. **Test end-to-end.** Test HMAC mismatch, replay, proxy rewrites, body bytes seen by the controller, limits/overflows, and dependency failures.

**Conclusion:** `ContentCachingRequestWrapper` helps observe bytes already read in Spring MVC, but by itself it does not provide request body replay so an HMAC filter can read first and the controller can read afterward. For HMAC authentication covering the body, the safe approach is a bounded body read, verifying the signature and anti-replay before business logic, wrapping the request to replay the exact verified bytes, and only then calling `chain.doFilter` so Spring Security proceeds with authorization checks.
