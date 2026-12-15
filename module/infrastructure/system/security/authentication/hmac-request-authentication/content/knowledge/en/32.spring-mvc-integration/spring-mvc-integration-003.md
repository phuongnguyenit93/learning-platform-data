# HttpServletRequest in Spring MVC: Reading HTTP Requests Accurately for HMAC Authentication

## 1. Context and Objectives

Module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` guides the design of HTTP request authentication using HMAC with a shared secret. The client signs a **canonical request** containing agreed-upon components such as HTTP method, URI, headers, and/or body; the server must reconstruct that exact content to verify the signature. The mechanism must also prevent replay via timestamp/nonce, support key rotation, operate properly behind proxies/gateways, and separate authentication from authorization.

In Java applications using **Spring MVC**, `HttpServletRequest` is the entry point for an HMAC filter to read the HTTP data passed into the application by the servlet container. Misunderstanding this object causes two classes of bugs: **valid signatures being rejected** because client and server canonicalize differently, or **dangerous requests being accepted** because request components processed by the application are not verified consistently.

This lesson belongs to the **Spring MVC integration** chapter and dives deep into one topic: **`HttpServletRequest`**. After this lesson, learners will be able to:

- Identify when a custom authentication filter accesses `HttpServletRequest` in the Spring Security → Spring MVC pipeline.
- Read method, request URI, query string, headers, and body accurately according to the signing contract.
- Recognize Servlet API limitations: observed values may have been transformed by proxies, the container, or earlier filters.
- Avoid consuming the body before `@RequestBody` or the controller uses it; choose a bounded buffering approach.
- Turn HMAC verification results into an `Authentication` without conflating authentication with authorization.
- Design tests for encoding, duplicate headers, replay, body handling, gateway rewrites, and security boundaries.

> Examples apply to the Servlet stack with Jakarta Servlet (`jakarta.servlet.*`), Spring Boot 3.x, and Spring Security 6.x. On Spring WebFlux, requests use a different API and body/stream model; do not copy Servlet code verbatim.

## 2. Where Does HttpServletRequest Sit in the Spring MVC Flow?

`HttpServletRequest` is a Jakarta Servlet interface representing the current request after it enters the web container. Spring MVC does not create a brand-new HTTP request for the controller; `DispatcherServlet` receives the request passed through the servlet filter chain, maps the endpoint, and resolves controller parameters.

```mermaid
flowchart TD
    A["Client: HTTP request + HMAC headers"] --> B["Reverse proxy / gateway if present"]
    B --> C["Servlet container creates HttpServletRequest"]
    C --> D["Servlet filters; Spring Security FilterChainProxy"]
    D --> E["Custom HMAC filter reads method / URI / headers / body"]
    E --> F{"Verify signature, timestamp, nonce, key?"}
    F -- "Failed" --> G["401 Unauthorized"]
    F -- "Succeeded" --> H["Store Authentication in SecurityContext"]
    H --> I{"Authorization for route/resource?"}
    I -- "Missing permission" --> J["403 Forbidden"]
    I -- "Authorized" --> K["DispatcherServlet"]
    K --> L["HandlerMapping → argument resolvers → Controller"]
```

Practical implications:

1. Custom filters normally run **before the controller and before `@RequestBody`**. If a filter reads the body from `getInputStream()`, the controller may have zero bytes left to read.
2. `HttpServletRequest` is the same logical request and may be **wrapped via `HttpServletRequestWrapper`** by filters; the object passed to the controller may be a wrapper.
3. Spring Security uses the request to select a `SecurityFilterChain`, evaluate `RequestMatcher`, and set `SecurityContext`. `HttpServletRequest` itself does not verify HMAC.
4. Upstream filters/stacks may process the URI, headers, request encoding, and request body. The verifier must know clearly **which representation** it is signing and verifying.

## 3. Key Methods of HttpServletRequest

| API | Data obtained | Notes for HMAC |
| --- | --- | --- |
| `getMethod()` | HTTP method such as `GET`, `POST` | Must be in the signing contract; a different method is a different message |
| `getRequestURI()` | Path portion of the request URI without query string | Not the full URL; may contain encoded path segments depending on container |
| `getQueryString()` | Query string as seen by the servlet request, or `null` | Do not auto-sort or decode unless specified by the contract |
| `getContextPath()` | Application context prefix, may be empty string | Must stay consistent when signing external paths vs. internal routes |
| `getServletPath()` | Path portion used for servlet mapping | Easily confused with `getRequestURI()` when servlet mappings exist |
| `getPathInfo()` | Extra path after servlet path, may be `null` | Not automatically equal to the controller endpoint path |
| `getHeader(name)` | A single header value or `null` | Insufficient when multiple headers share the same name |
| `getHeaders(name)` | All values provided by the servlet API for the header name | Requires clear rules when headers are repeated/coalesced |
| `getHeaderNames()` | Enumeration of accessible header names | Normalize names per contract; do not rely on initial ordering |
| `getInputStream()` | Request body byte stream | Usually single-read unless an appropriate wrapper is used |
| `getReader()` | Character reader for the body | Byte-to-character conversion depends on encoding; unsuitable for hashing raw body |
| `getContentType()` | Media type, possibly with charset | If signed, needs clear normalization rules |
| `getContentLengthLong()` | Content length or negative if unknown | Does not prove the body actually contains that many bytes |
| `getParameter*()` | Parsed query or form parameters | Loses wire representation details; avoid as source for canonical raw URI/body |
| `getAttribute()/setAttribute()` | Internal data attached to the request | Suitable for intermediate metadata, not client-signed headers |
| `getRemoteAddr()` | Address of peer connected to container | Behind a proxy this is usually the proxy IP; does not replace client authentication |
| `getRequestURL()` | URL reconstructed by the container from the request | Affected by proxy/forwarded handling; not the original wire URL bytes |

### 3.1. Example observing method, path, and query

Client sends:

```http
POST /shop/internal/orders?currency=VND&mode=fast HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: accounting-worker
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: 6eb1fdc2-46b0-41e7-8d4c-6b60d450e423
X-Signature: <base64-hmac>

{"orderId":"O-1001","amount":125000}
```

Assuming the application has context path `/shop` and `DispatcherServlet` is mapped at `/`, typical observed values are:

```java
request.getMethod();       // "POST"
request.getRequestURI();   // "/shop/internal/orders"
request.getContextPath();  // "/shop"
request.getServletPath();  // Depends on how the servlet is mapped
request.getQueryString();  // "currency=VND&mode=fast"
```

Do not assume `getServletPath() + getPathInfo()` equals `getRequestURI()` across all deployments. Across different context paths, servlet mappings, and forwardings, values can diverge. Define the **canonical path** by contract: sign the public path seen by the client, the internal path forwarded by the gateway, or a canonical URI defined and protected at a trust boundary.

### 3.2. Why can `getParameter()` break signature verification?

The two query strings below decode to similar key/value pairs yet differ at the byte level:

```text
name=red%20fox&flag=1
flag=1&name=red+fox
```

`getParameter("name")` may return the same value for both requests, while the raw query, parameter order, and encoding differ. For HMAC, explicitly define:

- Are keys and values sorted? How are duplicate keys handled?
- How are percent-encoding, `+` signs, Unicode characters, empty parameters, and whitespace normalized?
- Which byte separator joins method, path, query, headers, and body?
- If a component is excluded from signing, is it guaranteed not to affect actions or permissions?

An easily testable contract canonicalizes using rules independent of query-parsing libraries, and publishes **test vectors** with inputs and expected canonical strings/bytes. Never use `Map<String,String[]>` from `getParameterMap()` as sufficient evidence to reconstruct the original request.

## 4. Headers: Case-Insensitive Names, Well-Defined Values

In HTTP, **header names are case-insensitive**. In the Servlet API:

```java
String clientId = request.getHeader("X-Client-Id");
String timestamp = request.getHeader("X-Request-Timestamp");
String nonce = request.getHeader("X-Request-Nonce");
String signature = request.getHeader("X-Signature");
```

Reading a header does not mean the header is trustworthy. An attacker can also send `X-Client-Id: admin`. The client ID is only used to **look up a key candidate** and related metadata; identity is confirmed only after the HMAC matches and the key is authorized for that client.

### 4.1. Duplicate headers and coalesced headers

`getHeader("X-Client-Id")` retrieves only one value. A request containing two values for an identity header may be interpreted differently by different proxies/containers.

```java
import java.util.Collections;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;

static String singleRequiredHeader(
    HttpServletRequest request,
    String name
) {
    List<String> values =
        Collections.list(request.getHeaders(name));
    if (values.size() != 1) {
        throw new IllegalArgumentException(
            "Missing or ambiguous security header"
        );
    }
    String value = values.get(0);
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
            "Invalid security header"
        );
    }
    return value;
}
```

This checks uniqueness at **the value level seen by the Servlet API**. If a proxy has already coalesced multiple headers into a single string, the servlet may no longer know the original values were duplicated. Therefore, the gateway and application must share a **consistent policy**: how headers are rejected/coalesced, which HMAC headers must be single-valued, and whether list syntax is allowed.

Do not blindly call `trim()` on every header and assume safe normalization. Perform only transformations defined by the canonicalization contract. In particular, spaces inside a value can be significant, and altering headers after signing causes the verifier to compute different bytes.

### 4.2. Signed headers and required fields

A contract might require the signature to cover:

```text
x-client-id
x-request-timestamp
x-request-nonce
content-type
x-content-sha256
```

This list is **only an example**: in practice, define the exact fields included in the canonical request and their ordering. Timestamp and nonce should be included in the signed message so attackers cannot modify anti-replay metadata while preserving the signature.

If responses or functionality depend on `Host`, a tenant header, or a target resource, the design must bind those components via the signature, server-side authorization checks, or trusted network policies. Conversely, signing headers likely to be altered by gateways (such as hop-by-hop headers) without a clear contract causes operational failures.

## 5. Reading the Body: The Most Error-Prone Integration Point

### 5.1. `InputStream` typically does not rewind

`HttpServletRequest.getInputStream()` reads the body bytes supplied by the container. Once a filter reads the stream to the end, a controller calling `@RequestBody` may receive an empty body:

```java
// Insufficient if downstream needs to read the body again.
byte[] raw = request.getInputStream().readAllBytes();
verifyHmac(raw);
filterChain.doFilter(request, response);
// The controller may have no body left for JSON parsing.
```

`getReader()` does not solve this either. A Reader converts raw bytes into characters according to an encoding, potentially altering the payload representation. When signing a **raw body digest**, SHA-256 must be computed over bytes matching the contract—not by re-serializing a JSON object:

```text
{"x":1,"y":2}
{"y":2, "x":1}
```

Two JSON objects can represent equivalent business data while having different bytes. They will yield different digests when signing the raw body. Use canonical JSON only if client and server share an agreed canonical JSON specification; otherwise, signing raw body bytes is easier to reason about.

### 5.2. What are the limitations of `ContentCachingRequestWrapper`?

Spring provides `ContentCachingRequestWrapper` to **cache bytes as the body is read** and retrieve them with `getContentAsByteArray()`. However:

- The wrapper **does not eagerly read the body**; if nothing has read it yet, the cache may be empty.
- It **does not automatically turn an exhausted request body into a re-readable stream** for the controller.
- The cache limit only caps the number of bytes *cached*; it does not inherently bound total network bytes transferred or guarantee the entire payload is retained.

Therefore, do not implement an HMAC filter by draining `ContentCachingRequestWrapper.getInputStream()` and expecting `@RequestBody` to re-read the body simply because caching is enabled. For both the verifier and Spring MVC to read the same bytes, build a **repeatable request wrapper** or a bounded, tested body buffering/replay mechanism.

### 5.3. Simple wrapper example for synchronous JSON

The snippet below illustrates already having a `byte[]` body and needing to expose it again to Spring MVC. It is meant for **synchronous requests with small JSON payloads**; applications using multipart, form binding, Servlet async, or streaming must use specialized solutions.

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

public final class RepeatableJsonBodyRequest
    extends HttpServletRequestWrapper {

    private final byte[] body;

    public RepeatableJsonBodyRequest(
        HttpServletRequest request,
        byte[] body
    ) {
        super(request);
        this.body = body.clone();
    }

    public byte[] bodyBytes() {
        return body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        var input = new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Async I/O is not supported by this demo wrapper"
                );
            }

            @Override
            public int read() {
                return input.read();
            }

            @Override
            public int read(byte[] bytes, int off, int len) {
                return input.read(bytes, off, len);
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
            new InputStreamReader(getInputStream(), charset)
        );
    }
}
```

Because each call to `getInputStream()` creates a fresh `ByteArrayInputStream`, the verifier can inspect `bodyBytes()` while the JSON controller reads the content from the wrapper. Cloning the body prevents other components from mutating the array used for signature verification.

**Explicit limitations of the example:** `setReadListener(...)` does not support nonblocking I/O; `getParameter*()` for `application/x-www-form-urlencoded` may depend on original request parsing; multipart/streaming payloads should not be loaded entirely into RAM. Test those cases separately rather than reusing this sample wrapper.

### 5.4. Bounding size before buffering

Do not call `readAllBytes()` unconditionally on network requests. Bound the bytes read and reject requests exceeding the budget before allocating large arrays:

```java
final int maxBodyBytes = 1024 * 1024; // Example: 1 MiB for JSON
byte[] rawBody =
    request.getInputStream().readNBytes(maxBodyBytes + 1);

if (rawBody.length > maxBodyBytes) {
    response.sendError(
        HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE,
        "Request body too large"
    );
    return;
}

HttpServletRequest repeatable =
    new RepeatableJsonBodyRequest(request, rawBody);
filterChain.doFilter(repeatable, response);
```

This snippet illustrates **buffering and replay**; in a complete HMAC filter you must **verify the HMAC before calling `filterChain.doFilter(...)`**. Do not rely solely on `Content-Length`, as it may be missing, incorrect, or sent with chunked encoding. Body limits, timeouts, header limits, and reverse-proxy rules should work together to mitigate resource exhaustion risks.

## 6. Example Integrating `HttpServletRequest` with a Custom HMAC Filter

Design by responsibility boundaries:

- `HmacRequestAuthenticator` validates the signed message and returns `Authentication` when all conditions are satisfied.
- `HttpServletRequest` and the raw body byte array are inputs to the verifier.
- `OncePerRequestFilter` bounds the body, passes the wrapped request down to Spring MVC, and sets `SecurityContext` for valid requests.
- `SecurityFilterChain` and authorization determine which endpoints require HMAC and which permissions are allowed.

Verifier contract definition:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacRequestAuthenticator {
    Authentication authenticate(
        HttpServletRequest request,
        byte[] rawBody
    ) throws AuthenticationException;
}
```

Illustrative filter for synchronous JSON endpoints:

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
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacJsonAuthenticationFilter
    extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;
    private final HmacRequestAuthenticator authenticator;

    public HmacJsonAuthenticationFilter(
        HmacRequestAuthenticator authenticator
    ) {
        this.authenticator = authenticator;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        byte[] rawBody =
            request.getInputStream().readNBytes(MAX_BODY_BYTES + 1);

        if (rawBody.length > MAX_BODY_BYTES) {
            response.sendError(
                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE
            );
            return;
        }

        var repeatable =
            new RepeatableJsonBodyRequest(request, rawBody);

        Authentication result;
        try {
            result = authenticator.authenticate(repeatable, rawBody);
            if (result == null || !result.isAuthenticated()) {
                throw new BadCredentialsException(
                    "HMAC authentication failed"
                );
            }
        } catch (AuthenticationException failure) {
            SecurityContextHolder.clearContext();
            response.sendError(
                HttpServletResponse.SC_UNAUTHORIZED,
                "Invalid HMAC request"
            );
            return;
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(result);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(repeatable, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

In application configuration, the filter must be attached to **the right Spring Security chain** protecting the signed API. For example:

```java
http
    .securityMatcher("/internal/**")
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .csrf(AbstractHttpConfigurer::disable)
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.POST, "/internal/orders")
            .hasAuthority("ORDER_CREATE")
        .anyRequest().denyAll()
    )
    .addFilterBefore(
        new HmacJsonAuthenticationFilter(authenticator),
        UsernamePasswordAuthenticationFilter.class
    );
```

This snippet is taken from where `HttpSecurity` is configured with the appropriate Spring Security dependencies. There must be a fallback chain or overarching policy protecting routes outside `/internal/**`. In mixed applications, disable CSRF only for stateless machine-to-machine APIs; do not apply it indiscriminately to session/cookie-based endpoints.

**Note:** Scoping `/internal/**` at the chain level still causes the HMAC filter to run for every request matching that prefix. If `/internal/**` routes receive other methods/paths, the filter may return 401 before authorization gets a chance to return 403. For clear policy outcomes, align the chain and filter matchers with the supported HMAC endpoints and test unadvertised methods. Never use the presence of `X-Signature` as the sole criterion for selecting a chain.

### 6.1. What exactly must the verifier do with the request?

A real-world verifier should process in a controlled sequence:

1. Read the required security headers (`keyId`, timestamp, nonce, signature, protocol version) with strict duplicate/format rules.
2. Select an active key by `keyId` and declared tenant/client; check key lifecycle, status, and scope permissions before/after verification as designed.
3. Build canonical bytes per the protocol: method, canonical path/query, signed headers, and `rawBody` digest. Distinguish between the client-visible URI and the URI actually received by the server.
4. Compute HMAC (e.g., `HmacSHA256`), decode the received signature per the defined format, and compare signature bytes using an operation resistant to timing leaks.
5. Check the timestamp within the clock-skew window while performing an **atomic check-and-record nonce** operation scoped to the key/client with an appropriate retention period. Mark a nonce as used under a clear policy only upon valid authentication, or use a safe prior reservation strategy.
6. Build an authenticated `Authentication` with the client identity and `GrantedAuthority` values loaded from the **server-side registry**; never trust header-declared authorities.

Example core HMAC computation primitive for canonical bytes:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

static boolean verifyHmacSha256(
    byte[] secret,
    byte[] canonicalBytes,
    byte[] providedSignature
) throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secret, "HmacSHA256"));
    byte[] expected = mac.doFinal(canonicalBytes);
    return MessageDigest.isEqual(expected, providedSignature);
}
```

This is only the signature verification primitive. Callers must enforce key management, input validation and signature length/encoding checks, canonicalization, freshness, and full replay protection. Never log shared secrets or full bodies containing sensitive data.

### 6.2. Distinguishing 401 and 403

After authentication succeeds, the filter populates `SecurityContext` so authorization can inspect the principal and authorities. If the signature is wrong, the nonce is already used, or the key is invalid, the response is typically **401 Unauthorized**. If the HMAC is valid but the client lacks `ORDER_CREATE`, authorization denies with **403 Forbidden**. In multi-tenant systems, the service/controller must also verify permissions for the specific order.

## 7. `HttpServletRequest` Behind a Proxy/Gateway

A reverse proxy can alter or reconstruct parts of an HTTP request before Spring MVC receives it. Consequently, the Servlet API cannot by itself guarantee a **byte-for-byte original request from an external internet client**.

| Infrastructure change | Values potentially affected | Risk |
| --- | --- | --- |
| Rewrite `/public/v1/orders` → `/internal/orders` | `getRequestURI()`, servlet mapping | Client signs external URI, server verifies internal URI |
| Decode/normalize `%2F`, `+` signs, `..` segments, or double slashes | Path/query after proxy/container | Different URI interpretations across matcher, verifier, and controller |
| Gateway adds/drops/coalesces headers | `getHeader(...)`, `getHeaders(...)` | Signed header value differs from what was sent |
| Changing `Host`, scheme, port | `getRequestURL()`, forwarding metadata | Inconsistent canonical authority |
| Body transformation, decompression, JSON parsing or re-serialization | `getInputStream()` | Raw byte digest mismatch or misinterpretation |
| Load balancer distributes requests across instances | Does not change `HttpServletRequest` API | Local nonce store is insufficient to stop distributed replay |

A sound operational contract must clarify:

- Is the signature verified at the **gateway before rewriting**, or in the application **after rewriting**?
- If the application verifier needs the public URI, how is that metadata passed and how are **only trusted proxy sources** permitted to set those values?
- Do the container, firewall, and route matcher agree on special paths, percent-encoding, and semicolons?
- Which headers may the gateway modify, are they signed, and how does the canonicalization version handle them?

Never unconditionally trust `X-Forwarded-Host`, `X-Forwarded-Prefix`, or `Forwarded` sent by arbitrary clients. If using `ForwardedHeaderFilter` or container-level forwarded-header handling, lock down inputs from untrusted sources and verify exact request values after proxy hops. `getRequestURL()` is a reconstructed URL and does not automatically substitute for a specified canonical URI.

## 8. Relationship Between Request Body, Spring MVC Binding, and `SecurityContext`

A controller might look like this:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

record CreateOrderRequest(String orderId, long amount) {}

@RestController
@RequestMapping("/internal/orders")
class InternalOrderController {

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    void createOrder(
        @RequestBody CreateOrderRequest body,
        Authentication authentication
    ) {
        String clientId = authentication.getName();
        // Service must still verify scope/tenant and business data.
        // Example: orderService.create(clientId, body);
    }
}
```

Before MVC deserialization occurs, the custom HMAC filter must have read **the exact body bytes**, verified the signature, and passed a **re-readable request wrapper**. `@RequestBody` handles decoding JSON into Java objects, while `Authentication` reflects the authentication result placed in the context by Spring Security.

If a request has invalid JSON but a valid signature, the usual processing order is:

1. Filter verifies the signature over the sent JSON bytes, timestamp/nonce, and basic client eligibility.
2. MVC attempts to parse JSON and may return **400 Bad Request** due to invalid content.

There is no contradiction here: HMAC protects the authenticity/integrity of **the signed bytes**; JSON validation and business rules belong to separate layers. Never re-serialize parsed objects to verify signatures unless the protocol defines a unified canonical serialization.

In Spring MVC, request attributes are suitable for low-sensitivity verified metadata, for example:

```java
request.setAttribute("verified.hmac.keyId", verifiedKeyId);
request.setAttribute("verified.hmac.requestId", verifiedRequestId);
```

However, request attributes are only an internal data channel; do not replace `SecurityContext` with attributes and expect `hasAuthority(...)` to understand them. Avoid storing secrets, sensitive raw signed bodies, or unnecessary data in request attributes, MDC, or logs.

## 9. Test Matrix from `HttpServletRequest` to Controller

With `MockMvc` integrated with the Spring Security filter chain and an HMAC signing fixture, test at least:

| Case | Expected outcome |
| --- | --- |
| `POST /internal/orders`, valid body and signature, client has `ORDER_CREATE` | Controller receives intact body and right principal; returns expected business status |
| Missing `X-Signature` or key ID | 401; controller not invoked |
| Invalid HMAC caused by altering a single byte in JSON | 401 |
| JSON property order changed while keeping old signature | 401 if protocol signs raw body |
| Expired timestamp or outside accepted window | 401 |
| Replaying the same nonce with the same key/client | Second attempt blocked |
| Key revoked, expired, or past rotation grace period | 401 per policy |
| Valid HMAC but missing `ORDER_CREATE` | 403 |
| Query order/encoding differs from designed canonicalization | Consistent with contract; no bypass |
| Duplicate HMAC headers or coalesced by gateway | Ambiguous cases rejected per chosen policy |
| Body at exact limit and 1 byte over limit | At limit succeeds; over limit returns 413 |
| Body read in filter, controller also uses `@RequestBody` | Controller reads full bytes, not empty |
| Proxy rewrites path and alters headers | Client and verifier produce consistent canonical bytes or request is explicitly rejected |
| Two requests from different clients on a reused thread | No `SecurityContext` leakage across requests |
| Servlet async/error dispatch if used by the app | No authentication bypass or unintended context loss |

Example checking missing headers with `MockMvc`:

```java
@Test
void unsignedOrderRequestIsRejected() throws Exception {
    mockMvc.perform(
            post("/internal/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"orderId\":\"O-1001\",\"amount\":125000}")
        )
        .andExpect(status().isUnauthorized());
}
```

This example assumes the test context loads the **real HMAC filter**, the endpoint matches the protected chain, and no signature headers are present. Do not use `@WithMockUser` as proof that the HMAC verifier works; that annotation creates a synthetic test context that can bypass request verification entirely. Build HMAC test vectors (test secrets, fixed canonical bytes, fixed clock, test nonce store) and send real HTTP requests in tests.

To observe the exact request Spring MVC receives, set breakpoints at the start of the filter and just before the controller, comparing `getMethod()`, `getRequestURI()`, `getQueryString()`, the list of signed headers, and the body SHA-256 digest. In production logs, log only redacted metadata such as request ID, error code, canonicalization version, and masked key ID; avoid printing secrets, expected signatures, and raw request bodies.

## 10. Practical Implementation Workflow

1. **Define the HTTP contract to sign.** Specify method, canonical URI/query, header list and body representation, charset, byte separator, and protocol version.
2. **Identify the request observation point.** Measure actual `HttpServletRequest` values after proxies, containers, and earlier filters; verify context path, servlet mapping, and forwarded metadata.
3. **Select HMAC endpoints by method/path.** Use explicit matchers and `SecurityFilterChain` configurations with a fallback for undeclared routes; never select based on the `X-Signature` header.
4. **Design body handling ahead of MVC.** For small JSON, use a bounded repeatable wrapper; for streaming/multipart, choose a dedicated mechanism preserving bytes and bounding resources.
5. **Verify HMAC and prevent replay.** Verify key lifecycle/rotation, canonical bytes, signature, timestamp, and atomic nonce before marking `Authentication` as authenticated.
6. **Set `SecurityContext` and enforce permissions.** Build the principal only from trusted sources; authorization checks authorities along with resource/tenant conditions at the appropriate layer.
7. **Test at real boundaries.** Include duplicate headers, URI encoding, double-read bodies, clock skew, distributed nonces, gateway rewrites, error dispatches, and oversized payloads.

**Key takeaway:** `HttpServletRequest` is the interface through which Spring Security and Spring MVC observe an HTTP request inside the servlet container. With HMAC, authentication quality depends on identifying **the exact signed request representation**, reading the body without breaking Spring MVC binding, and maintaining a clear boundary between **identity authentication** and **permission to perform an action**.
