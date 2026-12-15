# Reading the Request Body in an HMAC Custom Authentication Filter

## 1. Why Is Reading the Request Body Crucial to HMAC Authentication?

An HTTP API can use a **shared secret** to generate an HMAC signature that verifies the sender and the integrity of a request. When the signing contract includes the body, the server must compute the signature over the **exact data that the client signed**. Even a single byte difference—such as a space, newline, or JSON encoding detail—completely changes the resulting HMAC.

In Spring Security, a custom authentication filter normally runs **before the controller**. The filter must read the body to obtain its SHA-256 digest or bytes for the canonical request, yet the controller also needs to read that same body via `@RequestBody`. Standard Servlet request bodies are exposed as one-shot streams, so a single read inside the filter can leave downstream components seeing an already-exhausted stream.

Example client call:

~~~http
POST /api/hmac/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-v3
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 9d73f4de-8b9f-4e7a-99f4-8498ed6e57da
X-Signature: <illustrative-base64-signature>

{"orderId":"o-100","amount":120000}
~~~

Here `X-Signature` is a placeholder, not a computed signature. An illustrative HMAC contract might sign the method, canonical URI, key ID, timestamp, nonce, and **SHA-256 of the body bytes**. The filter must solve three problems simultaneously:

1. Obtain the body in the exact byte form provided by the Servlet container, without deserializing and re-serializing it.
2. Re-supply the **exact same body bytes** to the controller or downstream filters.
3. Preserve all other security checks: key status, canonical request, HMAC signature, timestamp/nonce anti-replay, and authorization.

This is the core focus of the **Reading the request body** lesson in the **Custom authentication filter** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module.

## 2. The Body in the Servlet API: A Read-Once Stream

In Spring MVC running on Servlet, `HttpServletRequest` typically exposes request content via:

- `getInputStream()`: returns a `ServletInputStream` containing the request body bytes.
- `getReader()`: reads content according to the declared/defined character encoding.
- `getParameter(...)`: for certain content types, especially URL-encoded forms, can trigger body parsing and affect stream reads.
- Spring MVC converters: `@RequestBody` typically reads the body via `HttpMessageConverter` after filters run.

Do not assume you can call `request.getInputStream().readAllBytes()` twice and get the same data. The Servlet container may expose only a single underlying stream; the second call often returns empty bytes or sees EOF immediately.

**Incorrect** example:

~~~java
@Override
protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain)
        throws ServletException, IOException {

    byte[] body = request.getInputStream().readAllBytes();
    String bodyHash = sha256Hex(body);
    verifyHmac(request, bodyHash); // Assumes application helper exists

    chain.doFilter(request, response);
    // Controller using @RequestBody may receive an empty body.
}
~~~

This is a stream lifecycle bug, not an HMAC error. Even when the signature verifies cleanly, downstream business logic can fail to receive the body.

### Body Bytes Differ from JSON Objects

These two bodies hold the same logical JSON data yet have **different bytes**:

~~~json
{"orderId":"o-100","amount":120000}
~~~

~~~json
{
  "orderId": "o-100",
  "amount": 120000
}
~~~

If the contract specifies `SHA-256(rawBodyBytes)`, the two bodies yield different digests. Likewise:

- `{"a":1,"b":2}` differs from `{"b":2,"a":1}`.
- `"\u00e9"` and `"é"` may represent equivalent JSON values yet have different bytes.
- `LF` and `CRLF` line endings differ.
- UTF-8, UTF-16, BOMs, or trailing whitespace alter the digest.
- An empty body `byte[0]` differs from JSON `{}` or the text string `null`.

Therefore, **never parse JSON and call `ObjectMapper.writeValueAsBytes(...)` to reconstruct the signed body** unless the protocol explicitly defines and tests a specific canonical JSON standard.

## 3. When in SecurityFilterChain Should the Body Be Read?

An HMAC architecture using Spring Security 6 (Java 17, Jakarta Servlet API) might look like:

~~~mermaid
flowchart TD
    A["HTTP client signs request"] --> B["Servlet container / reverse proxy"]
    B --> C["SecurityFilterChain"]
    C --> D["HmacAuthenticationFilter: bounded body read"]
    D --> E["Create replayable request + body digest"]
    E --> F["AuthenticationManager / HmacAuthenticationProvider"]
    F --> G{"Credential, HMAC, timestamp, nonce valid?"}
    G -->|No| X["Reject authentication"]
    G -->|Yes| H["Set SecurityContext"]
    H --> I["AuthorizationManager"]
    I -->|Permitted| J["Controller @RequestBody re-reads same body"]
    I -->|Denied| Y["403 per policy"]
~~~

The HMAC filter must run before any point needing an authenticated principal. At the same time, **no earlier filter or interceptor may consume the body** without re-providing the exact bytes. Audit the impact of request logging, multipart resolvers, form parsing, request wrappers, or payload validators running ahead of the HMAC filter.

Placing the filter before `UsernamePasswordAuthenticationFilter` is merely a common convention; exact ordering depends on installed chains and filters. `SecurityFilterChain` must match the right HMAC endpoints so no other chain intercepts the request first. If the custom filter is registered both as a global Servlet filter and inside the Spring Security chain, it can execute twice, read the body twice, or record the nonce twice.

**Trust boundary:** the body digest is one component of the canonical request, yet the filter must never assign an identity merely because it read the body. Identity arises only after `AuthenticationManager` verifies the credential, signature, and anti-replay conditions. Afterwards, authorization decides whether the principal is allowed to call the endpoint, tenant, and resource.

## 4. ContentCachingRequestWrapper: Useful, but Does Not Replay the Body Automatically

Spring Web provides `ContentCachingRequestWrapper`. This wrapper **caches bytes as they are read through its stream/reader**, assisting in scenarios like logging or inspecting content after the request has been handled.

Example:

~~~java
var wrapper = new ContentCachingRequestWrapper(request);
byte[] beforeRead = wrapper.getContentAsByteArray();
// May still be empty because nothing has read through the wrapper yet.

byte[] read = wrapper.getInputStream().readAllBytes();
byte[] cached = wrapper.getContentAsByteArray();
// Now the cache can contain the bytes that were read.
~~~

Three misconceptions to avoid:

1. **Wrapping the request does not read the body.** `getContentAsByteArray()` can remain empty until code reads the stream.
2. **Caching for later inspection is not a re-readable stream.** Once the filter exhausts `wrapper.getInputStream()`, downstream cannot automatically call it again and read from the start.
3. **A cache limit does not replace a request size limit.** A cache limit may simply stop storing bytes while the real body stream carries more data. If the digest is computed on a truncated cache, the server could verify a different payload than business logic receives.

When the goal is both reading the body **before calling AuthenticationManager** and letting the controller read it again, you need a true **replayable request wrapper** or a pipeline able to share the original data without losing the stream.

If you only want to observe the body **after the controller has read it**, `ContentCachingRequestWrapper` can fit well. For body-signing HMAC, verification must usually happen before the controller runs business logic, so bounded pre-reading and replay must be explicitly designed.

## 5. Canonical Request Contract and Body Digest

Suppose signing contract `HMAC-REQUEST-V1` uses UTF-8 strings, one field per line, with no automatic trailing blank line:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/orders?currency=VND
partner-a
partner-a-v3
2026-11-28T04:00:00Z
9d73f4de-8b9f-4e7a-99f4-8498ed6e57da
<sha256-lowercase-hex-of-raw-body-bytes>
~~~

The last line is a placeholder; a complete signing vector must use the actual SHA-256 hex of the body. Formula:

\[
\operatorname{bodyDigest} =
\operatorname{HexLower}(\operatorname{SHA256}(\operatorname{rawBodyBytes}))
\]

\[
\operatorname{signature} =
\operatorname{Base64}
\left(
\operatorname{HMAC\mbox{-}SHA256}
(\operatorname{sharedSecret}, \operatorname{UTF8}(\operatorname{canonicalRequest}))
\right)
\]

Here **body digest is not the HMAC signature**. A body digest is not secret and does not authenticate the sender on its own. The HMAC must include the body digest (along with the other contract fields) to bind the body bytes to the identity owning the secret.

Both parties must explicitly agree on:

| Component | What Must Be Fixed for Client/Server Interoperability |
| --- | --- |
| Method | Uppercase? Container-observed method or pre-proxy method? |
| URI | Normalized path/query? Are duplicate query keys and percent-encoding preserved? |
| Signed headers | Header names, order, casing, whitespace, duplicate values, and joining format |
| Body | Original wire bytes at application layer or decompressed content? |
| Body digest | SHA-256 lowercase hex, Base64, or another format? |
| Newline | `LF` delimiter, trailing newline present or absent? |
| Timestamp/nonce | Canonical string format, acceptance window, and anti-replay method |
| Key ID / tenant | Bound into canonical string and checked against owner/policy |

**Never pick different canonicalizations at the gateway and service.** If a proxy decompresses, alters queries, normalizes URLs, or changes encodings, the bytes signed by the client and the bytes verified by the server may no longer match.

### Computing SHA-256 Directly from Bytes

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class BodyDigest {
    static String sha256Hex(byte[] body) {
        try {
            byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(body);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

For an empty body (zero bytes), SHA-256 hex must be:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

**Do not omit the body hash line from the canonical request just because a request has no body.** If the signing contract includes a body digest field, use the empty byte array's digest unless the contract explicitly defines another value.

## 6. Building a Size-Bounded Replayable HttpServletRequest

A practical pattern for **small JSON APIs using synchronous Servlet processing** is buffering the body up to a configured threshold, then having each `getInputStream()` call return a new stream reading from that request-scoped immutable buffer. The example below uses Java 17 and the Jakarta Servlet API.

~~~java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ReplayableBodyRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    // Limit determined by endpoint/policy, e.g. 1 MiB.
    public static ReplayableBodyRequest capture(
            HttpServletRequest request, int maxBytes) throws IOException {

        if (maxBytes < 0 || maxBytes == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid body limit");
        }

        // Read at most maxBytes + 1; never call readAllBytes()
        // on a potentially unbounded payload.
        InputStream original = request.getInputStream();
        byte[] read = original.readNBytes(maxBytes + 1);
        if (read.length > maxBytes) {
            throw new BodyTooLargeException();
        }

        return new ReplayableBodyRequest(request, read);
    }

    private ReplayableBodyRequest(
            HttpServletRequest request, byte[] rawBody) {
        super(request);
        this.body = rawBody.clone();
    }

    public String sha256Hex() {
        try {
            byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(body);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    public byte[] bodySnapshot() {
        return body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream source = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override
            public int read() {
                return source.read();
            }

            @Override
            public int read(byte[] b, int off, int len) {
                return source.read(b, off, len);
            }

            @Override
            public boolean isFinished() {
                return source.available() == 0;
            }

            @Override
            public boolean isReady() {
                // This wrapper is for synchronous Servlet flows only.
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Non-blocking I/O requires a separate adapter");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String name = getCharacterEncoding();
        Charset charset = name == null
            ? StandardCharsets.UTF_8
            : Charset.forName(name);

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

    public static final class BodyTooLargeException extends IOException {
        public BodyTooLargeException() {
            super("Request body exceeds configured limit");
        }
    }
}
~~~

This is a **wrapper for synchronous processing and small bodies**; it has important limitations:

- `isReady()` and `setReadListener()` do not implement the full Servlet **non-blocking I/O** contract. Do not use this wrapper for `ReadListener` pipelines, async servlets, or reactive streaming; a dedicated async-compliant adapter is required.
- `readNBytes(maxBytes + 1)` bounds the bytes buffered per request, yet you must still configure total request limits, read timeouts, and concurrency caps at the reverse proxy/Servlet container. `maxBytes` must be a small server-chosen threshold, never taken from the client.
- In production you may also need to handle `getParameterMap()` for `application/x-www-form-urlencoded`, multipart, and preserving entity metadata. Never assume form parameters were read via `getParameter` before this filter ran.
- `getReader()` serves downstream text reading per encoding. **Always compute HMAC from raw bytes**, never via `Reader` and re-encoding.
- `bodySnapshot()` returns a defensive copy so external code cannot mutate the buffer used for digesting or replaying the body.

For large bodies or streaming, full buffering is unsuitable. A different design is required, such as hashing the stream on the fly while spooling up to a limit for service reads, or verifying at a point able to inspect the single byte stream ahead of business execution. Spooling mechanisms need proper permissions, capacity limits, safe cleanup, and failure testing.

### Why Are Memory Limits Critical?

If each request buffers up to 1 MiB and the system holds 2,000 concurrent requests, raw body buffers alone approach 2 GiB—before copies, Java objects, parsers, and GC overhead. An unbounded `readAllBytes()` call can create a denial-of-service vulnerability.

Determine limits per endpoint type, expected JSON size, concurrency, heap budget, and rejection policy; typically return **413 Content Too Large** (many stacks still name it Payload Too Large) when exceeded. Never continue reading unboundedly or truncate excess bytes and verify against the truncated body.

## 7. Integrating the Wrapper into the Custom Authentication Filter

The filter must prepare a buffered request before calling `AuthenticationManager`, then pass **that exact wrapper** down the filter chain. `AuthenticationManager` and its provider verify the HMAC over canonical request, credential state, and timestamp/nonce; the controller re-reads the body after the filter succeeds.

A clean division of responsibilities:

- `ReplayableBodyRequest`: reads the body within bounds, retains bytes, and supplies replayable streams.
- `HmacEvidenceExtractor`: parses signed headers, canonical URI, and constructs the signing string with the body digest.
- `AuthenticationManager`: invokes the matching HMAC provider, verifying secret and replay.
- `AuthenticationEntryPoint`: produces authentication failure responses.
- `AuthorizationManager`: verifies principal, tenant, and endpoint permissions.

Spring Security 6 structural example, omitting concrete extractor implementation:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

interface HmacEvidenceExtractor {
    // Returns an unauthenticated Authentication using values from
    // the actual HTTP request and bodyDigest produced by the wrapper.
    Authentication extract(
        HttpServletRequest request,
        String bodyDigestHex
    ) throws AuthenticationException;
}

public final class HmacBodyAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final AuthenticationManager manager;
    private final AuthenticationEntryPoint entryPoint;
    private final HmacEvidenceExtractor extractor;

    public HmacBodyAuthenticationFilter(
            AuthenticationManager manager,
            AuthenticationEntryPoint entryPoint,
            HmacEvidenceExtractor extractor) {
        this.manager = manager;
        this.entryPoint = entryPoint;
        this.extractor = extractor;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        ReplayableBodyRequest wrapped;
        Authentication authenticated;

        try {
            wrapped = ReplayableBodyRequest.capture(
                request, MAX_BODY_BYTES);

            Authentication candidate =
                extractor.extract(wrapped, wrapped.sha256Hex());

            authenticated = manager.authenticate(candidate);
            if (authenticated == null
                    || !authenticated.isAuthenticated()) {
                throw new BadCredentialsException(
                    "authentication_failed");
            }

        } catch (ReplayableBodyRequest.BodyTooLargeException ex) {
            SecurityContextHolder.clearContext();
            response.sendError(
                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;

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
            chain.doFilter(wrapped, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

**Scope limitations of this filter pattern:** this is an architectural illustration, not a standalone authentication system. `HmacEvidenceExtractor` must build the canonical request from method, URI, query, and signed headers per contract, **never using a client-supplied canonical string**. `AuthenticationManager` must be wired with an HMAC provider checking credential state, secret, timestamp, and nonce. Other endpoints may require separate chains.

If reading the body raises an `IOException` due to connection drop or a broken input stream, the filter must never skip HMAC and let the controller run; the example lets the error propagate to infrastructure error handling. Ensure error responses remain consistent and never leak secrets or stack traces.

If the filter runs ahead of `ExceptionTranslationFilter`, an `AuthenticationException` thrown inside the filter will not automatically be caught downstream. That is why the example catches authentication failures itself and invokes `AuthenticationEntryPoint`. When using `AbstractAuthenticationProcessingFilter`, corresponding success/failure handlers can be used, though the body must still be preserved for downstream.

**`SecurityContext` note:** create a fresh context upon authentication success carrying only server-derived principal/authorities. When a filter manages the context itself, clear it after the request so a prior client's identity never leaks across pooled threads. Async dispatches require an appropriate propagation/lifecycle strategy; this example targets synchronous requests.

## 8. Which Request Bodies Need Signing and Where Does Canonicalization Happen?

### JSON and Text

For JSON, explicitly define whether signing covers **raw bytes** or canonical JSON. Signing raw bytes is simpler deterministically; the client must sign the exact bytes transmitted rather than signing an object before an HTTP client library serializes it.

For text, align on charset and `Content-Type` if included in signed headers. Never use `request.getReader()` to compute the digest because character decoding can alter bytes.

### application/x-www-form-urlencoded

`getParameter()` or `getParameterMap()` can trigger body parsing. If earlier code already read form parameters, `getInputStream()` may no longer retain the raw bytes. Decide upfront: either the HMAC filter runs ahead of any form parser, or verification operates on an explicitly defined canonical representation. Test ordering and encoding with repeated fields.

### multipart/form-data

Multipart carries boundaries, part ordering, Content-Disposition, and file bytes. Signing the raw body means **boundaries and part metadata are part of the digest**. Do not reconstruct multipart payloads with another library before verification, as boundaries/bytes may differ. Buffering entire large files can exceed limits; streaming/temp-storage solutions require dedicated design. Never let a multipart resolver consume the body before the verifier observes the signed bytes.

### Empty Bodies and Bodyless Methods

`GET` and `HEAD` normally carry no body, yet HTTP protocols and frameworks have edge cases. The contract must state which endpoints permit entity bodies, use the empty-byte-array digest when no body is sent, and reject unsupported forms. Never skip body verification merely because the method is GET.

### Content-Encoding and Proxies

If the client sends a gzip body with `Content-Encoding: gzip`, specify whether signing covers the **compressed entity bytes** or decompressed bytes. The Servlet container or reverse proxy may handle transfer framing, compression, or request transformations before the filter sees the body.

- If signing decompressed bytes, client and server must follow identical decompression rules, decompressed size limits, and signed `Content-Encoding` handling.
- If signing compressed entity bytes, proxies must not alter them ahead of the verification point.
- Do not confuse `Transfer-Encoding: chunked` (framing) with the entity body content being signed. Network framing bytes are not necessarily the bytes returned by `ServletInputStream`.
- Use `Content-Length` only for early screening; **never trust it alone** to determine the actual byte count read.

Ensure the signed method/URI/headers/body match the data the service actually processes. Gateways altering query strings, rewriting paths, or normalizing signed headers without an aligned contract are a frequent cause of HMAC mismatches.

## 9. Security Limits When Reading the Body Before Authentication

Reading the body consumes CPU, memory, and network time **before knowing whether the client is valid**. This is a DoS surface that must be controlled.

| Risk | Mitigation |
| --- | --- |
| Oversized bodies | Enforce limits at proxy, container, and HMAC filter; read at most `limit + 1` |
| Slow-loris body transmission | Read timeouts, connection timeouts, rate limits, and pre-auth quotas |
| Compression bombs | Cap both compressed and decompressed sizes if decompressing |
| High request concurrency | Concurrency limits, queue/heap budgets, and backpressure |
| Payload read but signature wrong | Never deserialize or persist data before authentication |
| Truncated body on cache overflow | Reject with 413; never verify against a truncated slice |
| Large multipart/file uploads | Use streaming, secure temp storage, and cleanup |
| Leaks in logs/exceptions | Never log secrets, signatures, sensitive bodies, or full canonical requests |
| Duplicate or anomalous headers | Parser rejects early per signing contract |
| JSON parser runs before HMAC | Control filter order; do not run business logic unauthenticated |

You may validate the syntax and length of HMAC headers before buffering the body to reject obviously invalid requests early. However, **never trust client-declared key ID or timestamp** as authentication proof before checking the signature.

When memory or temporary storage is exhausted, fail closed and return an appropriate error. Never fall back to a path that "drops the body hash and still verifies headers," as that changes the signing contract under high-risk conditions.

### Do Not Treat Body Digests as Harmless Public Data in Every Case

A SHA-256 digest does not contain the plaintext body, yet digests of low-entropy or predictable payloads can still aid value-guessing attacks. Restrict logging digests of sensitive payloads; avoid using body digests as global cache keys without assessing data leakage.

## 10. Timestamp, Nonce, and Key Rotation When the Filter Reads the Body

The body digest protects integrity **only if it is included in the verified HMAC input**. All other protections remain mandatory.

### Anti-Replay

The server validates `X-Timestamp` against the server clock within an acceptance window. After a valid HMAC, it registers `(credentialId, nonce)` using a first-seen-only atomic operation in a store shared across all verifiers. The TTL must cover the entire window during which an old request could still be accepted.

Never record the nonce before the HMAC succeeds, because an attacker without the secret could send arbitrary nonces to lock out a legitimate client. If the replay store is unavailable, reject under a fail-closed policy; never skip nonce checking just because reading the body already incurred cost.

### Rotation and Revocation

A Key ID identifies **one specific secret**. If K3 and K4 are both ACTIVE during rotation, a request claiming K4 must be verified strictly with K4. Never fall back to K3 if K4's signature fails. `REVOKED`, `RETIRED`, or expired credentials must be rejected even if the body hash and HMAC still validate under the old secret.

Credential status caches need appropriate freshness: a node holding a stale ACTIVE snapshot after revocation at the source can continue accepting requests. That is independent of body buffering, yet mandatory for a complete HMAC authentication path.

### Multi-Client and Multi-Tenant

Client ID, key ID, and tenant ID declared in the request must be bound consistently against the canonical request and the key → principal → tenant mapping in the registry. A valid signature only proves possession of the secret; it does not prove the client may access another tenant. `AuthorizationManager` or business policy must verify the principal, effective tenant, action, and resource.

## 11. Unit Tests for the Replayable Request Wrapper

The tests below show how to verify the wrapper layer **using a real Spring Test request** without booting a server. Uses Java 17, JUnit Jupiter, and `MockHttpServletRequest` from `spring-test`.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

class ReplayableBodyRequestTest {

    @Test
    void readBodyTwiceReturnsSameBytes() throws Exception {
        byte[] expected = """
            {"orderId":"o-100","amount":120000}
            """.getBytes(StandardCharsets.UTF_8);

        MockHttpServletRequest original =
            new MockHttpServletRequest("POST", "/api/hmac/orders");
        original.setContentType("application/json");
        original.setContent(expected);

        ReplayableBodyRequest wrapped =
            ReplayableBodyRequest.capture(original, 1024);

        assertArrayEquals(
            expected, wrapped.getInputStream().readAllBytes());
        assertArrayEquals(
            expected, wrapped.getInputStream().readAllBytes());
    }

    @Test
    void digestMatchesTheExactBufferedBytes() throws Exception {
        byte[] expected = "{\"a\":1,\"b\":2}"
            .getBytes(StandardCharsets.UTF_8);

        MockHttpServletRequest original =
            new MockHttpServletRequest("POST", "/api/hmac/orders");
        original.setContent(expected);

        ReplayableBodyRequest wrapped =
            ReplayableBodyRequest.capture(original, 1024);

        assertEquals(BodyDigest.sha256Hex(expected),
            wrapped.sha256Hex());
    }

    @Test
    void emptyBodyUsesTheDefinedEmptySha256Digest() throws Exception {
        MockHttpServletRequest original =
            new MockHttpServletRequest("POST", "/api/hmac/orders");
        original.setContent(new byte[0]);

        ReplayableBodyRequest wrapped =
            ReplayableBodyRequest.capture(original, 1024);

        assertEquals(
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            wrapped.sha256Hex());
    }

    @Test
    void rejectsBodyExceedingLimit() {
        MockHttpServletRequest original =
            new MockHttpServletRequest("POST", "/api/hmac/orders");
        original.setContent(new byte[1025]);

        assertThrows(
            ReplayableBodyRequest.BodyTooLargeException.class,
            () -> ReplayableBodyRequest.capture(original, 1024));
    }

    @Test
    void bodySnapshotCannotMutateStoredBytes() throws Exception {
        byte[] content = {1, 2, 3};
        MockHttpServletRequest original =
            new MockHttpServletRequest("POST", "/api/hmac/orders");
        original.setContent(content);

        ReplayableBodyRequest wrapped =
            ReplayableBodyRequest.capture(original, 1024);

        byte[] copy = wrapped.bodySnapshot();
        copy[0] = 9;

        assertArrayEquals(
            new byte[]{1, 2, 3},
            wrapped.getInputStream().readAllBytes());
    }
}
~~~

These test the wrapper; they are not end-to-end HMAC authentication tests. Full HMAC tests require an independent signer, test secrets, `AuthenticationManager`, `ReplayStore`, and a controller actually reading the body.

## 12. Integration Tests: Valid HMAC and Controller Sees the Exact Signed Body

A `MockMvc` or real HTTP integration suite must test both ends: the filter reading bytes and the controller receiving identical bytes. Do not merely assert `200 OK` when the controller could have received an empty or re-serialized body.

| Test ID | Input | Expectation |
| --- | --- | --- |
| BODY-01 | JSON under limit, valid HMAC | Filter authenticates, controller receives exact bytes |
| BODY-02 | Valid JSON with 1 space added after signing | HMAC fails, controller does not run |
| BODY-03 | JSON with reordered fields after signing | HMAC fails if signing raw bytes |
| BODY-04 | Empty body, empty SHA-256 digest | Accepted or rejected per endpoint policy using exact digest |
| BODY-05 | `{}` body instead of empty body | Different digest; signature cannot be reused |
| BODY-06 | Body exactly at limit | Read completely if other checks pass |
| BODY-07 | Body 1 byte over limit | 413, manager/controller not called |
| BODY-08 | `Content-Length` claims smaller than actual bytes | Never trust header alone to accept over-limit payloads |
| BODY-09 | UTF-8/BOM/Unicode encoding | HMAC computed on consistent bytes without re-encoding |
| BODY-10 | `CRLF` instead of `LF` | HMAC fails if original signed bytes differed |
| BODY-11 | URL-encoded form already parsed earlier | Filter order bug detected, never verify on missing body |
| BODY-12 | Multipart with altered boundary | Sign exact raw multipart bytes or reject per policy |
| BODY-13 | Gateway rewrites path/query | Server uses canonical URI matching contract |
| BODY-14 | Client spoofs `X-Original-URI` | Canonical URI cannot be controlled via untrusted header |
| BODY-15 | REVOKED key, valid body/HMAC | Rejected by credential status |
| BODY-16 | Valid HMAC, duplicate nonce | Rejected as replay |
| BODY-17 | Valid HMAC, principal lacks permission | Authorization denies, no business execution |
| BODY-18 | Two consecutive requests on same thread | No `SecurityContext` or prior body leak |
| BODY-19 | Filter registered twice | Duplicate execution detected, no false nonce marking |
| BODY-20 | Backend reads body via `getReader()` | Content matches charset per contract without altering signed digest |

Add negative tests for mid-stream connection drops, slowloris bodies, chunked transfer, compressed `Content-Encoding`, timeouts, and total memory bounds under high load. For non-blocking Servlet I/O, use a dedicated adapter and corresponding async test suite; the synchronous wrapper above **must not be assumed async-compatible**.

### Independent Test Vector

Store fixed fields for each vector:

~~~yaml
id: HMAC-BODY-001
method: POST
canonicalTarget: /api/hmac/orders?currency=VND
contentType: application/json
bodyEncoding: UTF-8
bodyExactText: '{"orderId":"o-100","amount":120000}'
keyId: partner-a-v3
timestamp: '2026-11-28T04:00:00Z'
nonce: 9d73f4de-8b9f-4e7a-99f4-8498ed6e57da
expectedBodyDigest: computed_from_exact_body_bytes
expectedSignature: computed_by_independent_signer
expectedControllerBody: exactly_equal_to_signed_body
~~~

The YAML is only a test-data template, not a complete test vector with fixed hash/signature values. Implementers must replace the two `computed_...` values with independently calculated standard hash/HMAC values and assert exact bytes; never take output from the verifier under test as the expected result.

## 13. Typical Implementation Mistakes and How to Spot Them

### Mistake A: Caching the Body After Another Filter Already Read It

The HMAC filter reads the request, yet `getInputStream()` returns empty; the digest becomes SHA-256 of an empty body while the client signed real JSON. Inspect filter order, parameter parsers, and logging filters. Never "fix" this by disabling body signing; fix the byte-capture point.

### Mistake B: Caching the Body Properly, Then Calling `chain.doFilter(request, response)`

The wrapper was created, yet downstream still receives the original exhausted request. Pass the **wrapped request** into the chain. Wrapper-only unit tests miss this bug; controller integration tests are required.

### Mistake C: Using `ContentCachingRequestWrapper` and Assuming `getInputStream()` Rewound

The cache holds a copy of read bytes, yet the original stream sits at EOF. Use a wrapper that genuinely provides a new stream, or redesign the body-consumption point.

### Mistake D: Trusting Content-Length Blindly

The server enforces a 1 MiB limit, yet a client sends `Content-Length: 128` and streams an oversized payload via invalid framing or a buggy proxy. Do not check only the header; bound the **actual bytes read**. Proxies and servers must also reject invalid HTTP framing to mitigate request smuggling.

### Mistake E: Hashing the JSON Object Instead of Raw Bytes

Signer and verifier serialize JSON with different field ordering or whitespace, causing HMAC mismatch. Use raw bytes, or adopt an explicit canonical JSON standard if genuinely required.

### Mistake F: Logging Bodies to Debug Signatures

While troubleshooting mismatches, operations logs entire request bodies and shared secrets. That introduces a new leak. Log correlation ID, signing contract name, route, error code, body length (where appropriate), and non-sensitive metadata; use test fixtures to compare canonical bytes.

### Mistake G: Recording Nonce Before HMAC Passes

Someone without the secret sends requests with predictable nonces and locks out the legitimate client. Register the nonce only after a valid signature, atomically, with the right TTL.

### Mistake H: Unbounded Body Buffering Under Concurrent Load

Each request carries tens of megabytes and many connections buffer simultaneously. The system runs out of heap and suffers denial of service. Set limits per endpoint, heap budget, and concurrent requests; for large files, use streaming/temporary storage with cleanup and verify integrity at a safe point.

## 14. Hands-on Exercise

A service uses a custom filter before `UsernamePasswordAuthenticationFilter` to verify `POST /api/hmac/transfers`. The filter runs:

~~~java
byte[] body = request.getInputStream().readAllBytes();
String json = new String(body, StandardCharsets.UTF_8);
String digest = sha256Hex(
    objectMapper.writeValueAsBytes(objectMapper.readTree(json)));

authenticateUsingDigest(digest);
chain.doFilter(request, response);
~~~

Real clients sign **raw body bytes**. In deployment, requests intermittently receive 401 due to HMAC mismatch; requests whose HMAC succeeds cause the controller to receive an empty body. Another client can send a 50 MiB body and spike heap usage.

Identify:

1. What are the two distinct causes of HMAC mismatch and empty body?
2. Why is JSON deserialization–reserialization unsuitable when the contract signs raw bytes?
3. What bounded reading approach should replace `readAllBytes()`? Which HTTP status should be returned when exceeded?
4. After creating the wrapper, which object must be passed into `chain.doFilter(...)`?
5. If a `GET` has no body, which digest is used under a contract containing a body hash field?
6. If a gateway alters `Content-Encoding` or canonical URI, what must be tested?
7. If the signature is valid but the nonce is duplicated or the key is REVOKED, may the request reach the controller?
8. Once HMAC succeeds, is the client automatically allowed to access another tenant's accounts?

**Solution guidance:** read exact raw bytes within bounds; compute the digest before JSON parsing; use a replayable wrapper and pass the wrapper downstream; use SHA-256 of an empty byte array for empty bodies if the contract specifies it; reject with 413 when exceeding limits; align bytes/URI before and after proxies; continue enforcing credential status, timestamp/nonce, and tenant/resource authorization. Never drop body signing or bypass replay checks to resolve operational bugs.

## 15. Production Readiness Checklist

Before shipping an HMAC custom authentication filter, confirm:

- Canonical request contract explicitly defines method, URI, signed headers, body bytes/digest, key ID, timestamp, and nonce.
- Body is read at one trusted point, **before being parsed/consumed by other filters**, or exact bytes are shared cleanly.
- Size limits are enforced on **actual bytes**, not just `Content-Length`; timeouts, concurrency caps, and large-payload policies exist.
- Digest uses actual body bytes, never re-serialized JSON objects; empty bodies follow the contract.
- Controller receives the exact signed body; wrapper is passed downstream supporting reader/input stream as required.
- Sync/async mechanics are clearly separated; do not use synchronous wrappers on non-blocking Servlets without adding proper support.
- Multipart, form parsing, encoding, compression, and gateway rewrites are tested if supported by endpoints.
- HMAC verifies exact key ID and credential status; key rotation introduces no fallback to other keys.
- Timestamp and nonce protect against replay; nonce store is shared and recorded atomically after valid HMAC.
- `AuthenticationManager` builds a trusted principal; `SecurityContext` is cleared; authorization enforces tenant/resource permissions.
- Tests include wrapper unit tests, independent canonical vectors, `@RequestBody` integration tests, end-to-end proxy tests, and oversized-body cases.
- Logs and metrics do not expose shared secrets, HMAC signatures, canonical requests, or sensitive payloads.

**Reading the request body in a custom authentication filter is part of the data integrity boundary.** The filter must compute HMAC over the exact bytes per contract, preserve the data for business processing, cap resources pre-authentication, and never bypass credential status, anti-replay, or authorization. When body digest, canonical request, and downstream all consume one trusted byte source, HMAC authentication across Spring Security and proxies/gateways becomes verifiable.
