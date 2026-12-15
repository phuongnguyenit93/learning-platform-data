# Request Body in MVC During HMAC Authentication

## 1. Lesson Context

In the **Spring MVC integration** chapter, the **Request body in MVC** topic explains how an HTTP request body flows through Servlet filters to Spring MVC and is converted into Java objects by `HttpMessageConverter`. The tricky part appears when a **custom authentication filter** needs to read the body before the controller to verify an HMAC signature: a Servlet request body is typically a single-use consumable stream, so the verifier can accidentally leave `@RequestBody` with an empty body.

This lesson sits in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, where clients use a **shared secret** to sign a canonical request containing HTTP method, URI, headers, and/or body per the signing contract. Beyond signature verification, the server must validate timestamp/nonce against replay, manage key rotation, account for proxy/gateway transformations, and separate **authentication** from **authorization**. Body handling directly underpins these requirements: the server must verify **the exact signed bytes** while still supplying a valid body for Spring MVC business processing.

After this lesson, learners will be able to:

- Describe the order: Servlet filter → Spring Security → `DispatcherServlet` → argument resolver → `HttpMessageConverter` → controller.
- Explain why exhausting the body in a filter causes `@RequestBody` to fail.
- Distinguish the raw body, canonical signing string, body digest, and deserialized Java object.
- Design a bounded body-reading/buffering solution that supports re-reading by the controller, and know when streaming is required instead.
- Test HMAC signatures, empty bodies, malformed JSON, tampered bodies, proxy modifications, and anti-replay within the same HTTP request flow.

## 2. How Does the Body Flow from HTTP to the `@RequestBody` Parameter?

Spring MVC runs on the Servlet API. For a request reaching a controller like:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            Authentication authentication) {

        String clientId = authentication.getName();
        // Validate business rules, create order per authenticated client's permissions.
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderResponse("order-123", clientId));
    }
}

record CreateOrderRequest(String sku, int quantity) {}
record OrderResponse(String id, String createdBy) {}
```

Conceptual flow on the **Servlet stack**:

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC Client
    participant P as Proxy/Gateway
    participant S as Servlet/Security filters
    participant H as HMAC authentication filter
    participant A as AuthorizationFilter
    participant D as DispatcherServlet
    participant M as HttpMessageConverter
    participant R as Controller

    C->>P: POST /api/orders + body bytes + signature
    P->>S: Forwarded HTTP request
    S->>H: HttpServletRequest
    H->>H: Read/bound body, hash, verify HMAC + nonce
    Note over H: Wrapper must re-supply body bytes
    H->>A: Authentication + wrapped request
    A->>D: Proceed when authorized
    D->>M: Resolve @RequestBody
    M->>M: Read ServletInputStream and deserialize JSON
    M->>R: CreateOrderRequest
    R-->>C: HTTP 201 or business error
```

The actual path also includes additional filters, handler mapping, validation, and exception handling. Notable points:

- `HttpServletRequest.getInputStream()` returns a `ServletInputStream` containing the body as provided by the Servlet container.
- `HttpServletRequest.getReader()` reads the body as characters using the corresponding encoding. The Servlet API is not designed to freely alternate between `getReader()` and `getInputStream()` on the same request.
- `@RequestBody` is handled by an argument resolver; for `application/json`, Spring MVC typically uses Jackson via `MappingJackson2HttpMessageConverter` to construct the Java object.
- `@Valid` validates data constraints after the converter reads and constructs the object. A valid HMAC does not mean the JSON payload is valid or business-authorized.
- `Authentication` supplied by Spring Security represents the **verified client identity**; the controller need not verify the HMAC a second time.

### Illustrating the double-read bug

```java
class BrokenHmacFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Wrong in many cases: consumes the body right inside the filter.
        byte[] body = request.getInputStream().readAllBytes();

        verifyHmac(body, request); // illustrative, unimplemented
        chain.doFilter(request, response);

        // Controller with @RequestBody will read an exhausted stream.
    }
}
```

Here, the signature may be valid, yet Spring MVC has no body bytes left to parse. Depending on the mapping and handling, the controller may encounter a missing-body error, a conversion error, or unexpected input. When JSON is required, the response is typically `400 Bad Request`. You cannot fix this by calling `request.getInputStream()` again on the original request and expecting the Servlet container to rewind the stream.

## 3. Identifying Exactly Which Bytes Are Covered by the Signature

HMAC does not sign an abstract "JSON object": HMAC is computed over a **byte sequence**. An example contract might sign the method, raw path/query, required headers, and **SHA-256 of the request body**:

```text
HMAC-V1
POST
/api/orders?channel=partner
x-client-id:service-a
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:9e0b4aa7-0c3d-4e8a-8dc2-9d88591ab66b
content-type:application/json
body-sha256:<hex SHA-256 of body bytes per contract>
```

Then:

```text
bodyHash   = SHA256(bodyBytes)
toSign     = UTF8(canonicalRequest)
signature  = Base64(HMAC_SHA256(sharedSecret, toSign))
```

This is a **system-defined example contract**, not a format automatically applied by Spring MVC or Spring Security. Even when using a body hash instead of placing the full body into the canonical string, the body remains bound to the signature as long as the canonical request contains the exact hash and the server verifies both the MAC and that digest.

A single-byte difference yields a different hash even when JSON semantics are unchanged:

```json
{"sku":"P100","quantity":2}
```

```json
{
  "quantity": 2,
  "sku": "P100"
}
```

These two JSON strings deserialize to equivalent business data, yet their bytes differ due to whitespace and property order. **Never parse JSON and re-serialize it to produce body bytes for HMAC**, unless both sides explicitly adopt and implement a dedicated canonical JSON standard.

### Network bytes vs. bytes exposed by the Servlet API

Specify the canonical byte source:

- When a request uses HTTP chunked transfer encoding, chunk framing is a transport mechanism; the Servlet input stream typically delivers the body bytes after container de-chunking. Do not sign chunk delimiters if your contract is based on the body bytes seen by the application.
- When `Content-Encoding: gzip` is present, proxies, servlet filters, or libraries may decompress or transform the payload. The contract must specify whether **compressed bytes** or **decompressed bytes** are signed and which layer may transform them. Neither side can guess.
- When a gateway rewrites path prefixes or sorts query parameters, client and server canonical URIs may diverge even if the body is unchanged. Choose the canonical URI at a trust boundary; trust `Forwarded`/`X-Forwarded-*` only from trusted proxies.
- `Content-Length` may be absent or altered during proxy forwarding. If signed, define stable rules; body-size limits must still enforce **actual bytes read**, not merely the header.
- If `Content-Type` is signed, standardize charset, spacing, and parameter order. Content type affects how MVC decodes the body; identical bytes with different headers can be interpreted differently.

An empty body also has a digest: SHA-256 of 0 bytes is hex `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. The contract must clearly distinguish "no body" from "empty body" if business logic treats them differently.

## 4. Why Is `ContentCachingRequestWrapper` Insufficient?

Spring Web includes `ContentCachingRequestWrapper`, commonly seen in request-logging code:

```java
ContentCachingRequestWrapper wrapper =
    new ContentCachingRequestWrapper(request, 1024 * 1024);
chain.doFilter(wrapper, response);
byte[] observedBytes = wrapper.getContentAsByteArray();
```

This wrapper **caches bytes as content is read through the wrapper**; cached data can be retrieved after downstream reads it. It is helpful for logging read content safely or observing requests, but two capabilities must be distinguished:

| Requirement | `ContentCachingRequestWrapper` |
| --- | --- |
| Records bytes that were read | Yes, up to the configured cache limit. |
| Loads the entire body into cache on construction | No. |
| Calling `getContentAsByteArray()` before anyone reads the body returns the full body | Not guaranteed; typically returns an empty array. |
| Exhausting the body in an HMAC filter and letting MVC re-read **all bytes** via `getInputStream()` | Not a replayable-body wrapper in this sense. |
| Automatically rejecting requests exceeding a business size limit | Cannot rely on the cache limit as complete body-size enforcement. |

In particular, the following pattern is error-prone:

```java
ContentCachingRequestWrapper wrapper =
    new ContentCachingRequestWrapper(request);

byte[] signedBody = wrapper.getInputStream().readAllBytes();
verifyHmac(signedBody, request);

// False assumption: converter can re-read signedBody from the wrapper's stream.
chain.doFilter(wrapper, response);
```

`ContentCachingRequestWrapper` may have populated its cache, yet the stream used by MVC remains consumed. When you must verify the body **before allowing the controller to run**, the application usually needs a **body-replayable** request wrapper or an appropriate gateway/stream-processing verification architecture.

## 5. Designing a Solution for Small, Synchronous JSON Bodies

For machine-to-machine APIs sending bounded small JSON payloads (e.g., max 1 MiB), a straightforward design is:

1. Filter creates a wrapper before anything else reads the body, buffering at most `MAX_BODY_BYTES + 1` to detect overflow.
2. Server uses the buffered byte array to compute the body digest and verify HMAC with the matching shared secret.
3. Verifier validates timestamp/nonce, key/rotation state, and records the nonce atomically in a shared anti-replay store.
4. Filter creates a `SecurityContext` holding the verified `Authentication`.
5. Filter calls `chain.doFilter(wrappedRequest, response)` so Spring MVC reads a **fresh** stream with the exact same body bytes.
6. Controller receives the deserialized `@RequestBody` and runs business logic after authorization passes.

Simple class flow:

```mermaid
flowchart LR
    S["Original ServletInputStream"] --> W["ReplayableBodyRequest: byte[] body"]
    W --> H["HMAC Verifier: SHA-256 + MAC + replay"]
    W --> I["Each getInputStream(): fresh stream"]
    I --> M["MVC HttpMessageConverter"]
    H --> A["Authentication in SecurityContext"]
    A --> Z["AuthorizationFilter"]
    Z --> M
    M --> C["Controller @RequestBody"]
```

This solution fits **bounded, synchronously read request bodies**. It is not natural for large uploads, multipart, unbounded streaming, or Servlet async non-blocking I/O.

### 5.1. Example body-replayable wrapper

The Java snippet below highlights the mechanism and size limits. It assumes Java 17+, Jakarta Servlet API, and modern Spring MVC. It targets **synchronous Servlet I/O** only; `setReadListener` intentionally rejects non-blocking dispatch rather than pretending async compatibility. In production, align encoding/error mapping/dispatch handling with your actual API.

```java
public final class ReplayableBodyRequest
        extends HttpServletRequestWrapper {

    private final byte[] body;

    public ReplayableBodyRequest(
            HttpServletRequest original,
            int maxBodyBytes) throws IOException {
        super(original);

        if (maxBodyBytes < 0) {
            throw new IllegalArgumentException("maxBodyBytes");
        }

        // Do not trust Content-Length alone: it may be -1 or wrong.
        // Read one extra byte to detect limit overflow.
        byte[] read = original.getInputStream()
            .readNBytes(maxBodyBytes + 1);

        if (read.length > maxBodyBytes) {
            throw new PayloadTooLargeException();
        }

        this.body = read;
    }

    public byte[] bodyBytes() {
        return body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream source =
            new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override
            public int read() {
                return source.read();
            }

            @Override
            public int read(byte[] target, int off, int len) {
                return source.read(target, off, len);
            }

            @Override
            public boolean isFinished() {
                return source.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Non-blocking Servlet IO is not supported");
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
}

final class PayloadTooLargeException extends IOException {
    PayloadTooLargeException() {
        super("Request body exceeds configured limit");
    }
}
```

Implementation notes:

- Every call to `getInputStream()` on the **wrapper** returns a fresh `ByteArrayInputStream` positioned at the start. The verifier uses `bodyBytes()` and downstream can re-read from fresh streams.
- `readNBytes(maxBodyBytes + 1)` bounds data by actual bytes read. Also configure limits at the reverse proxy/Servlet container to reduce costs from oversized requests and slow clients.
- Each request keeps an in-memory body copy; with many concurrent 1 MiB requests, total memory scales with concurrency. `bodyBytes()` returns a defensive copy so other components cannot mutate cached bytes.
- For large bodies or streaming, hash while reading into controlled temporary storage, or verify at a trusted gateway capable of handling the full stream. Never increase memory limits unboundedly.
- `getReader()` serves character consumers, while HMAC should still be computed over raw `byte[]`. The sample does not cover `getParameter*()` interactions on form data, async reads, or all Servlet wrapper methods.

### 5.2. Integrating into an HMAC filter

The snippet below uses an application-defined `HmacVerifier`. The verifier must **fully** check canonical request, signature, timestamp, nonce, and key state, returning an authenticated token only when every condition passes. The authenticator sits in Spring Security after `ExceptionTranslationFilter` and before `AuthorizationFilter` so authentication exceptions are handled properly.

```java
public final class HmacBodyAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final HmacVerifier verifier;

    public HmacBodyAuthenticationFilter(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        final ReplayableBodyRequest wrapped;

        try {
            wrapped = new ReplayableBodyRequest(
                request, MAX_BODY_BYTES);
        } catch (PayloadTooLargeException ex) {
            response.sendError(
                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }

        // Assumes authenticate() verifies MAC, timestamp,
        // nonce/replay, key rotation, and client/tenant.
        Authentication authentication =
            verifier.authenticate(wrapped, wrapped.bodyBytes());

        if (authentication == null
                || !authentication.isAuthenticated()) {
            throw new BadCredentialsException(
                "Invalid HMAC request");
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        // Must pass the wrapper to the entire downstream chain.
        chain.doFilter(wrapped, response);
    }
}
```

`HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE` is status `413` in Jakarta Servlet API. Handling `413` directly in the filter is illustrative; production may use a shared error response schema. Never convert `IOException`/infrastructure errors into `BadCredentialsException`, as that disguises operational outages as `401`.

Example chain configuration for an HMAC API:

```java
@Bean
@Order(1)
SecurityFilterChain hmacApi(
        HttpSecurity http,
        HmacVerifier verifier) throws Exception {

    http
        .securityMatcher("/api/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        // Suitable for machine-to-machine HMAC APIs not using
        // browser cookies as an authentication mechanism.
        .csrf(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .exceptionHandling(errors -> errors
            .authenticationEntryPoint((req, res, e) ->
                res.sendError(HttpServletResponse.SC_UNAUTHORIZED))
            .accessDeniedHandler((req, res, e) ->
                res.sendError(HttpServletResponse.SC_FORBIDDEN)))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("orders:write")
            .anyRequest().authenticated())
        .addFilterBefore(
            new HmacBodyAuthenticationFilter(verifier),
            AuthorizationFilter.class);

    return http.build();
}
```

In standard Spring Security configs, `ExceptionTranslationFilter` precedes `AuthorizationFilter`. Always verify **the actual filter order** when adding filters or using multiple chains. `new HmacBodyAuthenticationFilter(verifier)` registers the filter only in this chain; if the same filter is marked `@Component` as a Servlet `Filter` bean, Spring Boot may also register it outside the Security chain, causing out-of-order or duplicate runs. Avoid double registration or disable Servlet registration if keeping it as a bean.

### 5.3. Computing the body digest in the verifier

The verifier can use JDK primitives to compute the digest:

```java
static String sha256Hex(byte[] bytes)
        throws NoSuchAlgorithmException {

    byte[] digest = MessageDigest
        .getInstance("SHA-256")
        .digest(bytes);

    return HexFormat.of().formatHex(digest);
}
```

Hashing the body **is not enough** to authenticate the client. The verifier must also look up the secret by `keyId` and server-side identity/tenant, compute HMAC over the canonical request, compare properly decoded MAC bytes (e.g., `MessageDigest.isEqual`), validate the timestamp, atomically record the nonce in a shared store, and then construct `Authentication` with authorities from a trusted source.

With key rotation, `keyId` must resolve to an active/valid key within the client/tenant's scope, obeying validity windows and lifecycle states. Old keys may be accepted for verification during a transition period, while revoked keys must be rejected. Never pick keys arbitrarily by brute-forcing all tenant secrets.

## 6. Empty Bodies, Missing Bodies, and Other Content Types

MVC does not interpret every body identically. The following cases must be defined in both the signing contract and the HTTP API:

| Case | Impact on body/HMAC | MVC/API handling |
| --- | --- | --- |
| `GET` with no body | Hash of an empty byte array if contract always signs a digest. | Usually does not use `@RequestBody`. |
| `POST` with empty body | HMAC can still be valid over 0 bytes. | `@RequestBody` requires a body by default, often returning `400` if empty. |
| `@RequestBody(required = false)` | Allows missing body at binding layer; does not skip HMAC check. | Controller must handle `null`/`Optional` per design. |
| Syntactically invalid JSON | HMAC may be completely valid over the malformed JSON bytes. | `HttpMessageNotReadableException`, typically `400`. |
| Wrong `Content-Type` | If the header is signed, altering it invalidates HMAC. | Unsupported converter may return `415 Unsupported Media Type`. |
| Valid JSON violating Bean Validation | Does not affect MAC validity. | MVC validation, typically `400` per config. |
| `application/x-www-form-urlencoded` | Servlet parameter parsing can affect how the body is read. | Evaluate `getParameter*()`, converters, and form-filter order. |
| `multipart/form-data` | Body contains boundaries and parts; parsing changes how the app views data. | Design separately with `MultipartResolver` and file limits. |
| Binary / large files | Buffering everything in RAM consumes heavy memory. | Prefer stream/hash + bounded temp storage or gateway verification. |

If an endpoint requires JSON `@RequestBody` and does not support multipart or forms, restrict `consumes = application/json`, body-size limits, and canonicalization consistently. Never assume one pre-read wrapper fits every `Content-Type`.

### Distinguishing `@RequestBody` and `@RequestParam`

`@RequestBody` instructs MVC to read the **entity body** via a message converter. `@RequestParam` normally reads from query parameters or form parameters. Specifically for `application/x-www-form-urlencoded`, calling `request.getParameter(...)` can trigger form parsing and affect `ServletInputStream`, depending on the container/filters. If an endpoint must sign a raw form body, define filter ordering and conventions explicitly and test on a real Servlet container.

## 7. Spring MVC Validation and Error Handling After HMAC

HMAC protects the integrity of **the signed bytes**; it does not replace validation, business rules, or authorization.

For example, a validly signed request containing:

```json
{"sku":"","quantity":-5}
```

If the DTO has appropriate constraints, MVC rejects it before the controller executes business logic. Conversely, the JSON might be valid while the client lacks authority `orders:write`; `AuthorizationFilter` must deny it even though the signature is valid.

| Issue type | Layer to handle | Common HTTP status |
| --- | --- | --- |
| Missing/invalid HMAC signature, expired timestamp, duplicate nonce, invalid key | HMAC authentication filter / entry point | `401 Unauthorized` |
| Valid HMAC but insufficient permission | Spring Security authorization / access denied handler | `403 Forbidden` |
| Body exceeds limit | Gateway, Servlet, or HMAC body wrapper | `413 Content Too Large` |
| Malformed JSON, missing required body | MVC message conversion | `400 Bad Request` |
| Media type unsupported by API | MVC/content negotiation | `415 Unsupported Media Type` |
| Field values fail validation | MVC bean validation | Usually `400 Bad Request` |
| Replay store outage, cannot guarantee anti-replay | Authentication infrastructure / error handling | Fail closed, e.g., `503 Service Unavailable` |

When handling pre-controller errors, avoid leaking details such as expected HMAC, shared secrets, sensitive bodies, or detailed key state. Logging an internal reason code and request correlation ID suffices for most diagnostics.

## 8. How Do Timestamp/Nonce Relate to Body Parsing?

A client can replay **an entire** valid request without modifying the body, headers, or signature. The HMAC remains valid; relying solely on a body digest does not stop replays.

Therefore, the verifier must:

1. Require `X-Timestamp` and `X-Nonce` to be covered by the signed data.
2. Verify the timestamp falls within the acceptance window, bounding future clock skew.
3. After the MAC matches, record the nonce in a shared store via an **atomic insert-if-absent** operation. The replay key must scope to the appropriate client/tenant and key ID.
4. If the nonce already exists, reject before MVC/controller execution.
5. Set a TTL covering the allowed timestamp window including clock skew; if the anti-replay store goes down, fail closed for APIs requiring replay protection.

Recording the nonce after MAC verification also helps stop arbitrary forged requests from filling the replay store. Accepting a valid request that later returns `400` due to invalid JSON may still **consume the nonce**; this is usually desirable because the nonce protects the **transmitted request**, not "business success." To retry, the client uses a fresh timestamp/nonce/signature and obeys the business idempotency policy.

For payment or order-creation endpoints, **anti-replay nonces do not replace idempotency keys**. A customer can validly sign two requests with different nonces and identical payloads; preventing duplicate business creation requires an idempotency key and application-level policies.

## 9. Proxy/Gateway Contracts Determine the Body the Backend Sees

Suppose a client signs a JSON body and URI `/public/api/orders`, while the gateway rewrites it to `/api/orders` before forwarding. If the backend canonicalizes `request.getRequestURI()` directly, it sees a different URI. For bodies, a reverse proxy may compress/decompress or transform content; whenever signed bytes and verifier-read bytes differ, the signature fails.

Design options include:

- **Client and backend agree to sign the canonical target seen by the backend.** The gateway preserves signed components, or uses stable, documented rewrite rules.
- **Gateway verifies HMAC before rewriting** and forwards a verified identity to the backend over a trusted connection; the backend never trusts any "verified" header a client could forge. Trust boundaries and authorization must be designed explicitly.
- **Pass canonical inputs across a trusted channel** from the gateway, using an allowed-proxy list and anti-spoofing header controls; this is complex and requires a threat model and integration tests.

In all cases, test accented UTF-8 bytes, JSON with varied whitespace, percent-encoded paths, multi-parameter queries, duplicate headers, bodies with/without gzip, and altered `Content-Length`. Never reconstruct bytes from a deserialized DTO to "fix" signature mismatches, as that masks contract discrepancies.

## 10. Integration Tests You Should Have

A unit test computing SHA-256 or testing the wrapper in isolation is useful, yet does not prove the full path through Spring Security and Spring MVC. For HMAC APIs, integration tests should send HTTP requests through `MockMvc` or an embedded Servlet container with an independent test signer built from the same canonicalization contract.

| Case | Input request | What to verify |
| --- | --- | --- |
| Happy path | Valid JSON body, valid HMAC, fresh nonce, authorized | Controller receives full DTO, HTTP 2xx/201. |
| Tampered body | Keep old signature, alter one body byte | `401`, controller does not run. |
| Semantically equal JSON | Keep old signature, change whitespace/field order | `401` if contract signs raw bytes. |
| Invalid JSON, valid signature | Sign syntactically broken JSON | Passes HMAC auth, MVC rejects with `400`. |
| Missing body | Sign empty body when endpoint requires DTO | MVC returns `400` after HMAC passes. |
| Oversized body | Send more than `MAX_BODY_BYTES` | `413`, never enters controller. |
| Replay | Resend exact nonce/signature within window | First attempt may succeed; second is rejected. |
| Concurrent replay | Two identical-nonce requests to two nodes | At most one request passes the replay guard. |
| Missing permission | Valid HMAC, principal lacks authority | `403`, controller does not run. |
| Key rotation | Send requests with old, new, and revoked keys | Only keys in eligible state/validity are accepted. |
| Proxy rewrite | Through a production-like gateway config | Backend builds right canonical input and reads exact body bytes. |
| Servlet/MVC binding | Controller uses `@RequestBody` and `@Valid` | Data matches the signed raw body. |

### Example `MockMvc` test skeleton

Illustrative pattern; `TestHmacSigner`, `TestCredentialFixture`, and `testReplayStore` are test utilities you implement to sign per your application's contract.

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacBodyMvcIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired TestHmacSigner signer;

    @Test
    void acceptsSignedBodyAndPassesItToController() throws Exception {
        byte[] body =
            "{\"sku\":\"P100\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        var signed = signer.sign(
            "POST", "/api/orders", body);

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body)
                .headers(signed.headers()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.createdBy").value("service-a"));
    }

    @Test
    void rejectsChangedBodyBeforeController() throws Exception {
        byte[] signedBody =
            "{\"sku\":\"P100\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] tamperedBody =
            "{\"sku\":\"P100\",\"quantity\":3}"
                .getBytes(StandardCharsets.UTF_8);

        var signed = signer.sign(
            "POST", "/api/orders", signedBody);

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(tamperedBody)
                .headers(signed.headers()))
            .andExpect(status().isUnauthorized());
    }
}
```

When testing on a production-like stack, ensure the test signature covers all committed headers (such as `Content-Type` if signed) and never accidentally reuses the same nonce across tests. To prove the controller truly did not execute on an invalid signature, spy/mock the business service or verify no database rows were created.

### Testing the wrapper in isolation

Wrapper tests should confirm:

- The wrapper returns a byte array identical to the submitted body, including multibyte UTF-8 and binary bytes.
- Calling `getInputStream()` multiple times on the wrapper creates independent streams with the original content.
- `getReader()` decodes according to the request charset without replacing raw bytes for signing.
- Body size limits are enforced by **byte count**, even without `Content-Length`.
- Unsupported async/non-blocking modes are explicit; tests do not silently assume `ReadListener` compatibility.

## 11. Common Design Mistakes and How to Avoid Them

| Mistake | Fix |
| --- | --- |
| Filter consumes `getInputStream()` and forwards original request | Build a wrapper that genuinely replays the body and pass it to MVC. |
| Assuming `ContentCachingRequestWrapper` handles stream replay | Use it only for observational caching; use a replay wrapper or another design for pre-auth. |
| Computing HMAC from deserialized JSON | Sign body bytes per contract; if using canonical JSON, define the standard explicitly. |
| Trusting `Content-Length` to cap body size | Count actual bytes read and enforce limits at gateway/container. |
| Using the same buffering strategy for multi-GB uploads | Use streaming/hashing/bounded temp storage and a dedicated operational design. |
| Calling `getParameter(...)` before signing a form body | Review Servlet form parsing and filter ordering; test with the real content type. |
| Ignoring `Content-Encoding` and proxy rewrites | Specify which layer is signed and verify actual bytes/URI on both sides. |
| Placing the body verifier after the controller or authorization | Authenticate before authorizing; verify filter order. |
| Tracking nonces only in one server's RAM | Use a shared store, atomic operations, and proper TTLs. |
| Treating a valid signature as granting all permissions | Always enforce authorization and business checks after authentication. |
| Logging full bodies or shared secrets to debug signature errors | Log correlation IDs, body lengths, hashes, and necessary error codes per policy; redact sensitive data. |

## 12. Self-Check Questions

1. At which stage of the Spring MVC flow does `@RequestBody` read the body, and does that occur before or after Spring Security filters?
2. Why can two semantically identical JSON payloads yield different HMAC signatures?
3. When does `ContentCachingRequestWrapper`'s `getContentAsByteArray()` contain data, and why does that not guarantee the body can be re-read?
4. What properties must a wrapper satisfy so both the HMAC verifier and controller can read the body?
5. Why must the body size limit be enforced on actual bytes read rather than `Content-Length` alone?
6. Should a valid HMAC over syntactically invalid JSON fail at authentication or at MVC deserialization?
7. Where in the flow should a validly signed request replayed with the same nonce be blocked?
8. Why do timestamp/nonce checks not replace an idempotency policy for order-creation endpoints?
9. When a gateway rewrites URIs or decompresses bodies, how must canonicalization be specified?
10. For large file uploads or Servlet async requests, why is the lesson's sample wrapper insufficient for production?

**Conclusion:** When integrating HMAC with Spring MVC, you must verify **the body bytes specified by the signing contract** before entering the controller while preserving the data for `@RequestBody` and `HttpMessageConverter`. A bounded replay wrapper solves small synchronous JSON payloads; multipart, streaming, async, and proxy transformations require dedicated designs. HMAC, timestamp/nonce, key lifecycle, authorization, and validation are distinct control layers within the same HTTP request flow.
