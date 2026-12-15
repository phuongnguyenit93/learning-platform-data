# Consistent Error Responses in HMAC Authentication

## 1. Objectives and Scope

This lesson is part of the **Error semantics** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module builds HTTP request authentication using **HMAC with a shared secret**: both sides agree on a canonical request that may include method, URI, headers, or body bytes; the receiver verifies the signature, checks timestamp/nonce against replay, manages key rotation, and accounts for transformations across gateways/proxies. After authentication, the system must still **authorize** the client for each operation and resource.

A system may verify HMAC cryptographically right yet still trigger integration bugs or leak information if components emit inconsistent errors. For instance, the same invalid signature might sometimes return `401` JSON, sometimes `403` HTML, sometimes `500` because a Redis timeout fell into a generic catch, while a gateway overwrites bodies with plain text. Clients cannot tell whether to re-sign; operators struggle to separate attacks from infrastructure outages; attackers gain extra signals to probe keys.

This lesson aims to build a **consistent public error contract** across the gateway, Spring MVC, Spring WebFlux, and backend: mapping **internal causes → HTTP status → public response body/headers**, preserving security, and enabling diagnostics via request IDs, logs, and metrics.

After this lesson, learners will be able to:

- Identify properties that must stay uniform: status, Content-Type, JSON structure, public error code, challenge, cache policy, request ID, and versioning.
- Design responses based on **Problem Details for HTTP APIs** with standard fields and controlled extensions.
- Clearly distinguish authentication, authorization, malformed requests, payload size limits, rate limits, replays, and infrastructure dependency errors.
- Map exceptions at the proper Spring Security/HTTP layers and enforce one unified error contract across gateways/proxies.
- Avoid leaking shared secrets, expected signatures, key/tenant states, and internal bugs; prevent responses from acting as credential-guessing “oracles”.
- Write contract tests proving every branch returns the expected status, headers, and body, and prevents handlers from running on authentication failure.

## 2. What Does “Consistent” Encompass?

**Consistent does not mean every error returns status 401 or identical text.** It means **errors sharing the same public meaning share the same representation**, while distinct error categories preserve proper HTTP semantics.

A clear contract answers the following questions:

| Component | Consistency Rule to Apply | Rationale |
|---|---|---|
| HTTP status | Classify by nature: 401, 403, 400, 413, 429, 5xx, etc. | Clients decide proper handling and retry behavior |
| `Content-Type` | `application/problem+json` whenever a JSON error body can be produced | Clients parse one uniform response format |
| Body structure | Fixed set of standard fields with controlled extensions | Eliminates per-service custom parsers |
| Public error code | Stable `code` such as `AUTHENTICATION_FAILED`, `ACCESS_DENIED` | Enables machine handling without parsing `detail` |
| Message | Generic, safe description; never reveals secrets | Avoids exposing keys/nonces/tenants |
| Request ID | Generated/validated at ingress and propagated across hops | Links responses to logs/traces |
| `WWW-Authenticate` | Applicable challenge included on 401 | Complies with 401 semantics and guides scheme selection |
| Cache policy | `Cache-Control: no-store` for security-sensitive responses | Reduces risk of caching auth-context failures |
| Retry metadata | `Retry-After` on 429/503 when a reasonable delay applies | Helps clients avoid infinite retry loops |
| Gateway mapping | Explicit rules for errors originating at ingress/backend/internal hops | Prevents turning upstream outages into client credential faults |

**Scope of consistency:** one API/version can share a uniform JSON schema across `4xx/5xx` responses. However, already-streaming responses, network failures prior to HTTP replies, or HTTP parser rejections at a reverse proxy may not emit schema-compliant JSON. The contract must state these limits rather than promising every failure produces an identical body.

## 3. Adopting a Problem Details Contract

HTTP Problem Details (RFC 9457) provides a standard error representation using media type `application/problem+json`. Core fields:

| Field | Type | Meaning |
|---|---|---|
| `type` | URI reference | Identifies the problem type; `about:blank` carries default semantics |
| `title` | String | Short, stable summary of the problem type |
| `status` | Number | HTTP status code; if present, must match the status line |
| `detail` | String | Occurrence-specific explanation, intentionally generic when security requires |
| `instance` | URI reference | Identifies the specific occurrence; optional if unsuitable |

Applications may add extension fields. In this lesson, we choose two:

- `code`: stable API-defined code, such as `AUTHENTICATION_FAILED`. **Clients should branch on HTTP status and `code`**, not human-readable text that might be localized.
- `requestId`: opaque identifier for support log/trace lookup, issued at the gateway or trusted ingress layer. Never use raw emails, user IDs, key IDs, or secrets as a request ID.

Example when an HMAC-signed request fails:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="partner-api"
X-Request-Id: req-9f0b62

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-9f0b62"
}
```

This is an **illustrative contract**. `HMAC` in `WWW-Authenticate` is an application-defined authentication scheme, not supported out of the box by all HTTP clients. Document the scheme, headers, algorithm, canonical request, signing rules, and retry handling for partners. Per HTTP, 401 requires at least one `WWW-Authenticate` challenge applicable to the resource; never emit `Basic`/`Bearer` if the route only supports HMAC.

When using `type: "about:blank"`, `title` should match the standard HTTP status phrase, such as `Unauthorized`, `Forbidden`, or `Service Unavailable`. `code` distinguishes the error groups you deliberately publish. If custom `type` URIs are added later, keep URLs stable and pointing to safe documentation without dynamic IDs or secrets.

### 3.1. One Error Category, One Public Message

Failures **within the authentication category** should share a uniform public body:

```json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-9f0b62"
}
```

Per API policy, that group covers:

- Missing mandatory HMAC headers, malformed signatures, invalid Base64 encoding.
- Unknown `keyId`, revoked key, expired key, or key not authorized for this hop.
- Body SHA-256 mismatch, canonical method/raw path/raw query/header mismatch.
- Timestamp too old or too far ahead of the acceptance window.
- Reused nonce; replayed request.

Outputs may vary in `requestId` since each request gets its own ID; **they must not vary in message or challenge to disclose verification details**. Internal handlers can record specific reasons without returning them to clients. To mitigate side channels, also examine key-lookup latency, rate limits, request bounds, and safe MAC comparisons; identical JSON alone does not prevent all timing attacks.

### 3.2. Fields and Data Excluded from the Body

Never include any of the following in error responses:

- `sharedSecret`, expected MAC, raw key material, secret key versions, or tokens used to call KMS/Vault.
- Full signatures, full canonical strings, or request bodies carrying personal or payment data.
- Public distinctions such as “key exists but signature failed”, “key is locked”, or “this nonce was already used” when that creates an oracle.
- Config file paths, Redis cluster names, SQL/stack traces, internal upstream details, or lists of audiences/tenants.
- Raw internal validator data that might echo client-sent bytes, especially secret-bearing fields or signed headers.

For business data validation errors, you may include an **allowlisted set of field names** and constraint codes (e.g., `INVALID_QUANTITY`), without copying sensitive input values. Whenever adding a new field, confirm it has a stable contract and appears consistently across all relevant branches.

## 4. Classifying Errors Before Writing the Response

The HMAC verifier must map **internal failures** to **public error categories**. Below is a sample contract for an HMAC-protected REST API; final behavior is governed by security requirements and API docs.

| Error Category | HMAC-Related Examples | HTTP | Public `code` | Should Client Retry Immediately? |
|---|---|---:|---|---|
| Authentication failed | Missing/wrong signature, inactive key, timestamp out of window, nonce replay | **401** | `AUTHENTICATION_FAILED` | Only after fixing credentials/timestamp/nonce and re-signing |
| Authorization failed | Valid signature, client lacks scope or tenant does not own resource | **403** | `ACCESS_DENIED` | No, until permissions are granted |
| Malformed request | Unparseable JSON, broken HTTP request-target, missing required business fields | **400** | `INVALID_REQUEST` | Fix payload/syntax |
| Unsupported media type | API accepts JSON only, received unsupported media type | **415** | `UNSUPPORTED_MEDIA_TYPE` | Fix Content-Type/body |
| Syntactically valid data failing business constraints | Negative quantity, invalid date range per contract (if API uses 422) | **422** | `INVALID_INPUT` | Fix data |
| Request body too large | Body exceeds server/gateway threshold | **413** | `PAYLOAD_TOO_LARGE` | Shrink body or use contracted upload/stream API |
| Rate limit | Client/route/IP quota exceeded | **429** | `RATE_LIMITED` | Wait per quota/`Retry-After` |
| Programming bug or unexpected server error | NPE, internal misconfiguration | **500** | `INTERNAL_ERROR` | Do not retry blindly |
| Key store, nonce store, or verification service temporarily down | Redis/KMS/Vault timeout, credential cluster disconnected | **503** | `SERVICE_UNAVAILABLE` | Backoff retry once infrastructure recovers |
| Gateway received invalid upstream response | Upstream sent malformed response | **502** at gateway | `UPSTREAM_ERROR` | Per policy; cautious on side-effecting calls |
| Gateway timed out waiting for upstream | Timeout on gateway → backend hop | **504** at gateway | `UPSTREAM_TIMEOUT` | Per policy + idempotency |

Ambiguous cases with multiple valid options must be **explicitly decided in the contract**:

- Malformed authentication headers may classify as `401` if treated as invalid HMAC proof; HTTP requests failing at parser/transport layers may be rejected with `400` before the verifier.
- Valid signatures lacking resource access typically yield `403`; systems may return `404` to hide resource existence under a uniform policy.
- Domain validation may use `400` or `422` depending on API conventions; never vary arbitrarily across services.
- No guarantee holds once the socket closes or the response commits; in those cases, a standard error body may not be writable.

**Avoid three common mapping mistakes:**

1. `catch (Exception) → 401`, which labels Redis failures or bugs as “client sent wrong secret”.
2. `valid MAC → 200`, skipping authorization and business validation.
3. `retry all 4xx/5xx`, generating heavy load and duplicate business operations.

## 5. Error Behavior Inside the HMAC Verification Pipeline

A request is considered authenticated only once all agreed HMAC evidence is verified:

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Route requires HMAC?"}
    B -- "No" --> C["Route-specific security policy"]
    B -- "Yes" --> D["Parse/validate headers with bounds"]
    D -- "Missing/invalid credential" --> E["401 AUTHENTICATION_FAILED"]
    D --> F["Look up active key"]
    F -- "Invalid key" --> E
    F -- "Storage failure" --> G["503 SERVICE_UNAVAILABLE"]
    F --> H["Check timestamp, body digest, canonical & MAC"]
    H -- "Invalid" --> E
    H --> I["Atomic nonce claim"]
    I -- "Nonce reused" --> E
    I -- "Nonce store error" --> G
    I --> J["Authenticated principal"]
    J --> K{"Authorization"}
    K -- "Denied" --> L["403 ACCESS_DENIED"]
    K -- "Allowed" --> M["Business handler"]
```

This simplified diagram omits independent checks like `413`/`429`. In real deployments, body-size and rate-limit checks may execute early to save CPU and memory; **ensure zero business side effects occur while HMAC remains unverified**.

### 5.1. Nonce Handling: Replay vs. Infrastructure Unavailability

A centralized nonce store typically executes an atomic operation like Redis:

```text
SET hmac:v1:<keyId>:<nonce> 1 NX EX 660
```

With a ±300s timestamp window, a ~660s TTL provides a buffer preventing the same request from being accepted across nodes. Exact values depend on threat model and clock synchronization. Claim the nonce **only after the MAC passes** so garbage requests cannot “burn” valid client nonces.

Result mapping:

```text
claim == true  → fresh request; continue authentication
claim == false → nonce already exists; 401 AUTHENTICATION_FAILED
claim times out / network error → 503 SERVICE_UNAVAILABLE; fail-closed
```

Do not retry nonce claims infinitely after timeouts: the first attempt might have succeeded while the Redis response dropped. Retry designs must account for uncertain states rather than assuming “unused”.

### 5.2. Key Rotation: Public Responses Stay Stable

When a client uses a newly revoked key, the system returns the **same 401** as for a non-existent key or wrong MAC. Internal logs can classify `credential_revoked` so support can trace the issue, without returning “key A was revoked at 10:05” publicly.

Every key must have an explicit ID mapped to its secret, owner, tenant/scope, status, and validity bounds; never loop through all keys guessing secrets by signature. During transition windows, old and new keys may both stay active per policy. Secrets should live in a vault/key manager, never logged or echoed in error JSON.

### 5.3. Authentication and Authorization Produce Distinct Responses

Suppose `partner-a` owns tenant A and sends a valid HMAC signature for `GET /orders/987`, where order 987 belongs to tenant B:

- **Authentication:** passes; principal resolved as `partner-a`/tenant A.
- **Authorization:** fails on resource/tenant; returns `403 ACCESS_DENIED` (or `404` under a resource-hiding policy).
- **Error body:** same Problem Details schema, with `status/code/title/detail` reflecting authorization.

Never collapse every rejection into 401 merely because the HMAC filter runs ahead of controllers. This separation lets clients and operators act on the right layer.

## 6. Building a Public Error Code Catalog

Instead of each exception assembling JSON independently, build **one public error catalog**. Below is an example using stable codes and messages that avoid revealing sensitive details:

| `code` | `status` | `title` | Suggested `detail` |
|---|---:|---|---|
| `AUTHENTICATION_FAILED` | 401 | Unauthorized | Authentication is required or invalid. |
| `ACCESS_DENIED` | 403 | Forbidden | Access denied. |
| `INVALID_REQUEST` | 400 | Bad Request | Request is invalid. |
| `UNSUPPORTED_MEDIA_TYPE` | 415 | Unsupported Media Type | Content type is not supported. |
| `PAYLOAD_TOO_LARGE` | 413 | Payload Too Large | Request content exceeds the allowed limit. |
| `INVALID_INPUT` | 422 | Unprocessable Content | Request content violates the API constraints. |
| `RATE_LIMITED` | 429 | Too Many Requests | Request rate limit exceeded. |
| `INTERNAL_ERROR` | 500 | Internal Server Error | An unexpected server error occurred. |
| `SERVICE_UNAVAILABLE` | 503 | Service Unavailable | Service is temporarily unavailable. |
| `UPSTREAM_ERROR` | 502 | Bad Gateway | Upstream service returned an invalid response. |
| `UPSTREAM_TIMEOUT` | 504 | Gateway Timeout | Upstream service did not respond in time. |

These messages form an **illustrative contract**. For security reasons, `AUTHENTICATION_FAILED` should remain collapsed at a generic level; other messages may offer additional guidance as long as internals stay hidden. If the API supports multiple languages, `code` remains constant while `detail` can be localized per contract, and clients must never parse natural-language strings.

**Designing for evolution:** new extension fields can be added compatibly, but never change `status` from a number to a string, alter the meaning of published `code`s, or inconsistently drop `requestId` in one service. When breaking changes are unavoidable, define an API/schema versioning and migration strategy.

## 7. Java Example: Shared Catalog Generating Problem Details

This Java 17+ example targets Spring Framework 6 / Spring Boot 3. The goal is **one single source of truth** for status/code/message instead of repeating literals across controllers, filters, and gateways. The DTO is a plain record serializable by Jackson; subsequent snippets simply **invoke** this shared catalog.

```java
import org.springframework.http.HttpStatus;

enum PublicErrorKind {
    AUTH_FAILURE(
            HttpStatus.UNAUTHORIZED,
            "AUTHENTICATION_FAILED",
            "Authentication is required or invalid."),
    ACCESS_DENIED(
            HttpStatus.FORBIDDEN,
            "ACCESS_DENIED",
            "Access denied."),
    INVALID_REQUEST(
            HttpStatus.BAD_REQUEST,
            "INVALID_REQUEST",
            "Request is invalid."),
    PAYLOAD_TOO_LARGE(
            HttpStatus.PAYLOAD_TOO_LARGE,
            "PAYLOAD_TOO_LARGE",
            "Request content exceeds the allowed limit."),
    RATE_LIMITED(
            HttpStatus.TOO_MANY_REQUESTS,
            "RATE_LIMITED",
            "Request rate limit exceeded."),
    INTERNAL_ERROR(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "An unexpected server error occurred."),
    DEPENDENCY_UNAVAILABLE(
            HttpStatus.SERVICE_UNAVAILABLE,
            "SERVICE_UNAVAILABLE",
            "Service is temporarily unavailable.");

    private final HttpStatus status;
    private final String code;
    private final String publicDetail;

    PublicErrorKind(HttpStatus status, String code, String publicDetail) {
        this.status = status;
        this.code = code;
        this.publicDetail = publicDetail;
    }

    HttpStatus status() { return status; }
    String code() { return code; }
    String publicDetail() { return publicDetail; }
}

record PublicProblem(
        String type,
        String title,
        int status,
        String detail,
        String code,
        String requestId) {}

final class ProblemFactory {
    private ProblemFactory() {}

    static PublicProblem create(PublicErrorKind kind, String requestId) {
        return new PublicProblem(
                "about:blank",
                kind.status().getReasonPhrase(),
                kind.status().value(),
                kind.publicDetail(),
                kind.code(),
                requestId);
    }
}
```

Properties to preserve:

1. `status` in the DTO comes from the exact `HttpStatus` enum used to set the HTTP response status; never specify phrase and number independently to avoid writing 401 in the body while sending 500 on the status line.
2. `title` uses the consistent HTTP reason phrase. `detail` and `code` are API-provider-controlled constants, never concatenated from exception messages.
3. `requestId` must come from a **trusted ID generator**. If accepting a request ID from a proxy, trust only authenticated proxies with strict length/character bounds; never echo an unvalidated Internet header.
4. Only the enum entries needed for illustration are shown; production code must map all contracted errors (`400`/`415`/`422`/`502`/`504`...) without defaulting every exception to `AUTH_FAILURE`.

### 7.1. Spring MVC: Authentication Entry Point and Access Denied

In the Servlet stack, `AuthenticationEntryPoint` returns authentication failures; `AccessDeniedHandler` returns authorization failures. Both can share a single writer taking `PublicErrorKind`.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

import org.springframework.security.core.AuthenticationException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.access.AccessDeniedHandler;

final class ServletProblemWriter {
    private final ObjectMapper mapper;

    ServletProblemWriter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    void write(
            HttpServletRequest request,
            HttpServletResponse response,
            PublicErrorKind kind) throws IOException {

        if (response.isCommitted()) {
            // Log/correlate only; cannot alter body of committed response.
            return;
        }

        String requestId = request.getAttribute("requestId") instanceof String id
                && id.matches("[A-Za-z0-9._-]{1,80}")
                ? id : UUID.randomUUID().toString();

        response.resetBuffer();
        response.setStatus(kind.status().value());
        response.setContentType("application/problem+json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Request-Id", requestId);

        if (kind == PublicErrorKind.AUTH_FAILURE) {
            response.setHeader(
                    "WWW-Authenticate", "HMAC realm=\"partner-api\"");
        }

        mapper.writeValue(
                response.getOutputStream(),
                ProblemFactory.create(kind, requestId));
    }
}

final class HmacAuthEntryPoint implements AuthenticationEntryPoint {
    private final ServletProblemWriter writer;

    HmacAuthEntryPoint(ServletProblemWriter writer) {
        this.writer = writer;
    }

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException error) throws IOException {

        writer.write(request, response, PublicErrorKind.AUTH_FAILURE);
    }
}

final class HmacAccessDeniedHandler implements AccessDeniedHandler {
    private final ServletProblemWriter writer;

    HmacAccessDeniedHandler(ServletProblemWriter writer) {
        this.writer = writer;
    }

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException error) throws IOException {

        writer.write(request, response, PublicErrorKind.ACCESS_DENIED);
    }
}
```

Wire these handlers into the **appropriately scoped `SecurityFilterChain`**:

```java
http.exceptionHandling(ex -> ex
        .authenticationEntryPoint(hmacAuthEntryPoint)
        .accessDeniedHandler(hmacAccessDeniedHandler));
```

Instantiate/inject `hmacAuthEntryPoint` and `hmacAccessDeniedHandler` in your security configuration. Routes using other schemes should use separate security chains or entry points; never emit `WWW-Authenticate: HMAC` on endpoints accepting only Bearer or sessions.

**Important note on filter ordering:** `ExceptionTranslationFilter` only catches exceptions thrown **after** it in the Servlet filter chain. If a custom HMAC filter sits ahead of it, connect `AuthenticationFailureHandler` or invoke the entry point explicitly; never assume any `AuthenticationException` automatically becomes 401. Likewise, `@RestControllerAdvice` does not replace error handling inside security filters.

**Important note on infrastructure errors:** a filter may encounter `CredentialStoreUnavailableException` or `ReplayStoreUnavailableException`. Never wrap all of them in `BadCredentialsException`; dependency outages must flow to a dedicated handler returning 503/5xx per policy and must never let an unverified request continue.

### 7.2. Spring MVC: Validation and Controller Errors

For errors arising **after security filters**, `@RestControllerAdvice` can reuse the same catalog:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.UUID;

@RestControllerAdvice
class ApiValidationAdvice {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<PublicProblem> invalidRequest(
            MethodArgumentNotValidException error,
            HttpServletRequest request) {

        String id = request.getAttribute("requestId") instanceof String s
                && s.matches("[A-Za-z0-9._-]{1,80}")
                ? s : UUID.randomUUID().toString();

        PublicErrorKind kind = PublicErrorKind.INVALID_REQUEST;

        return ResponseEntity
                .status(kind.status())
                .contentType(MediaType.parseMediaType("application/problem+json"))
                .header("Cache-Control", "no-store")
                .header("X-Request-Id", id)
                .body(ProblemFactory.create(kind, id));
    }
}
```

This shows how `ProblemFactory` is reused; in real projects, extract request-ID resolution and header construction into a shared helper so MVC security handlers, controller advice, and gateways do not duplicate it. Never map all controller exceptions into `INVALID_REQUEST`: programming bugs are 500 and must be logged internally.

### 7.3. Spring WebFlux: Reactive Error Handling

In Spring Security WebFlux, use `ServerAuthenticationEntryPoint` for 401 and `ServerAccessDeniedHandler` for 403. `PublicErrorKind`, `PublicProblem`, and `ProblemFactory` can be reused untouched since they have no Servlet dependency.

Reactive response writer example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

final class ReactiveProblemWriter {
    private final ObjectMapper mapper;

    ReactiveProblemWriter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    Mono<Void> write(
            ServerWebExchange exchange,
            PublicErrorKind kind) {

        return Mono.fromCallable(() -> {
            Object candidate = exchange.getAttribute("requestId");
            String id = candidate instanceof String value
                    && value.matches("[A-Za-z0-9._-]{1,80}")
                    ? value : UUID.randomUUID().toString();
            return new ResponseBytes(
                    id,
                    mapper.writeValueAsBytes(
                            ProblemFactory.create(kind, id)));
        }).flatMap(body -> {
            ServerHttpResponse response = exchange.getResponse();
            if (response.isCommitted()) {
                return Mono.error(new IllegalStateException(
                        "Response already committed"));
            }

            response.setStatusCode(kind.status());
            response.getHeaders().setContentType(
                    MediaType.parseMediaType("application/problem+json"));
            response.getHeaders().set(
                    HttpHeaders.CACHE_CONTROL, "no-store");
            response.getHeaders().set("X-Request-Id", body.requestId());

            if (kind == PublicErrorKind.AUTH_FAILURE) {
                response.getHeaders().set(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "HMAC realm=\"partner-api\"");
            }

            return response.writeWith(
                    Mono.fromSupplier(() ->
                            response.bufferFactory().wrap(body.bytes())));
        });
    }

    private record ResponseBytes(String requestId, byte[] bytes) {}
}
```

Wiring into Spring Security:

```java
var entryPoint = (org.springframework.security.web.server
        .ServerAuthenticationEntryPoint) (exchange, error) ->
        reactiveProblemWriter.write(
                exchange, PublicErrorKind.AUTH_FAILURE);

var deniedHandler = (org.springframework.security.web.server.authorization
        .ServerAccessDeniedHandler) (exchange, error) ->
        reactiveProblemWriter.write(
                exchange, PublicErrorKind.ACCESS_DENIED);

http.exceptionHandling(ex -> ex
        .authenticationEntryPoint(entryPoint)
        .accessDeniedHandler(deniedHandler));
```

This is an **illustrative wiring snippet**: `reactiveProblemWriter` and `http` must be instantiated/injected where `SecurityWebFilterChain` is configured. When adding `AuthenticationWebFilter`, use `ServerAuthenticationEntryPointFailureHandler` to route auth failures to the same entry point, and make sure infrastructure failures are not erroneously wrapped as `AuthenticationException`.

In WebFlux, **never call `block()` or `subscribe()` manually** inside filters/error renderers; let Reactor manage lifecycle. Do not re-read the request body just to write error JSON; the response body is built from static fields without client payloads. If a response already committed while streaming, you cannot inject `application/problem+json` mid-stream; log it and let transport propagate the error as capable.

**Limits of the Java examples:** These snippets focus on generating a uniform error contract; they do not implement the full HMAC verifier, credential store, Redis replay guard, or route security config. Real applications must integrate and test those components separately.

## 8. Maintaining Consistency Across Gateways and Proxies

Errors in a distributed system can originate at three distinct locations:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Backend
    C->>G: Request + client HMAC
    alt Client signature invalid
        G-->>C: 401 + public problem + HMAC challenge
    else Ingress auth succeeded
        G->>G: Rewrite, policy, and re-sign if needed
        G->>B: Authenticated internal request
        alt Backend denies permission
            B-->>G: 403 + public problem
            G-->>C: 403 + unified contract
        else Backend infra failure
            B-->>G: 503 or upstream error
            G-->>C: Mapped 5xx per policy
        end
    end
```

Explicitly document **who emits the error** and **which contract applies**:

1. **Ingress gateway verifies client HMAC:** missing/invalid signature, expired timestamp, or nonce replay maps to partner API's `401 AUTHENTICATION_FAILED`; the backend never receives the request.
2. **Gateway re-signs internal hop:** if the gateway cannot obtain its internal secret or hasn't finished verifying the client, never forward to the backend with a “default” signature. Return an appropriate infrastructure error and log an integration incident.
3. **Backend verifies gateway signature:** MAC/audience/nonce errors on this hop are **internal authentication failures**, not necessarily a wrong client secret. The gateway must preserve internal trace/cause and map public responses per explicit policy; avoid forwarding internal hop `WWW-Authenticate` challenges to the Internet.
4. **Backend authorization/business validation:** the gateway may pass through `403`/`400`/`422` per contract, provided no hidden identities or resources are leaked.
5. **Gateway timeout/upstream failure:** `502`/`504`/`503` may originate at the gateway. Produce the same Problem Details schema **when an HTTP response can still be written**.

If a gateway/proxy alters raw path/query/body/headers covered by the signing contract, HMAC verification fails with `401` **even though the client signed its outgoing request properly**. Thus, a `401` spike after a proxy deploy signals checking canonicalization, path rewrites, `Content-Encoding`, query ordering, and body bytes at the verification point. Never tell partners to rotate secrets when operational evidence points to proxy configuration.

### 8.1. Minimum Headers Across Hops

| Header | Public Ingress | Backend/Internal | Outbound to Internet |
|---|---|---|---|
| `Content-Type` | API dictates error format | May share Problem Details | Preserve `application/problem+json` on JSON errors |
| `WWW-Authenticate` | Challenge for **client** on 401 | Challenge for **gateway** on internal 401 | Never forward internal challenge with wrong audience/scheme |
| `X-Request-Id` | Generated or validated at ingress | Propagated across trusted hops | Same ID correlates with traces/logs |
| `Cache-Control` | `no-store` for security errors | Applied per policy | Prevent unintended caching of auth errors |
| `Retry-After` | When clear rate-limit/unavailable policy exists | May differ per upstream | Expose only values meaningful to client |
| `X-Gw-*`, `X-Verified-*` | Untrusted if sent by client | May hold gateway-signed metadata | Strip internal details from responses |

Never let clients choose internal gateway IDs, verified tenants, or audiences via unsigned headers. Gateways must strip or overwrite internal-namespace headers before signing outbound requests; backends only act on claims after verifying the gateway signature and checking permissions.

### 8.2. When May the Gateway Rewrite an Error Body?

A gateway may normalize an older backend's HTML or legacy error body into Problem Details, yet it must preserve **status semantics** and never turn internal hop secrets into public content. Transformation policies must verify:

- Matching `status` in both the HTTP status line and JSON body.
- Correct `WWW-Authenticate` for the party actually receiving the challenge.
- No double-writing once a layer has committed the response.
- If upstream returns `401` due to an invalid gateway key, classify it publicly as an internal error rather than telling clients to change their personal secrets.
- Never mask `500`/`503`/`504` as `401`, which misleads client retry behavior.

If a client sends an `Accept` header rejecting JSON, handle content negotiation consistently per HTTP semantics and gateway capabilities; avoid emitting JSON with a mismatched `Content-Type`.

## 9. Separating Internal Diagnostics from the Public Contract

Operations need specific failure reasons that clients must not see. Separate **public error codes** from **internal reasons**:

| Internal Reason | Public Status/Code | Telemetry |
|---|---|---|
| `missing_hmac_headers` | 401 / `AUTHENTICATION_FAILED` | Count + route |
| `unknown_key`, `revoked_key` | 401 / `AUTHENTICATION_FAILED` | Count + safe key reference |
| `invalid_mac`, `body_digest_mismatch` | 401 / `AUTHENTICATION_FAILED` | Count + request ID; never log MAC/body |
| `timestamp_outside_window` | 401 / `AUTHENTICATION_FAILED` | Count + clock-skew bucket |
| `nonce_replayed` | 401 / `AUTHENTICATION_FAILED` | Replay counter; never log raw nonce |
| `nonce_store_timeout` | 503 / `SERVICE_UNAVAILABLE` | Dependency latency/error |
| `authorization_denied` | 403 / `ACCESS_DENIED` | Policy/route scope; avoid leaking resources |
| `gateway_upstream_timeout` | 504 / `UPSTREAM_TIMEOUT` | Service/hop, retry count |

Internal log example:

```json
{
  "event": "api_request_rejected",
  "requestId": "req-9f0b62",
  "route": "/partner/orders",
  "hop": "gateway-ingress",
  "internalReason": "invalid_mac",
  "publicCode": "AUTHENTICATION_FAILED",
  "httpStatus": 401,
  "durationMs": 12
}
```

Never log shared secrets, expected MACs, full signatures, full canonical requests, or sensitive bodies. When `keyId` is needed for investigation, redact/hash it with restricted access; never use raw key IDs, nonces, or `requestId` as **metric labels** with unbounded cardinality. Group metrics by `httpStatus`, `publicCode`, `internalReason`, route pattern, and service/hop.

**Safe Request IDs:** if `X-Request-Id` originates from the Internet, generate a fresh ID or accept only values validated against injection rules. From trusted proxies, propagate trace IDs per configured tracing standards without letting senders exploit IDs to guess secrets or forge logs.

## 10. Client Handling by Error Group

The public contract should document expected client reactions:

| Response Group | What Client Should Do | What Client Should Not Do |
|---|---|---|
| 401 | Check key/clock/signing contract; generate fresh nonce and re-sign once root cause fixed | Infinitely retry with same nonce/signature; paste secrets into tickets/logs |
| 403 | Verify permissions/scopes/tenant; request grants via proper workflow | Try random keys to bypass authorization |
| 400/415/422 | Fix body, headers, format, or payload per docs | Re-sign unchanged invalid data and spam requests |
| 413 | Reduce payload size or switch to contracted upload API | Repeatedly resend the same oversized payload |
| 429 | Back off per quota and `Retry-After` if present | Flood parallel retries |
| 503/502/504 | Bounded backoff; check operation status/idempotency | Assume the request definitely did not execute |
| 500 | Record request ID and report to support; bounded retry if safe | Rotate keys assuming every 5xx is an HMAC error |

For side-effecting APIs like order creation or payments, retries require a **business idempotency key** bound to the right principal/resource. HMAC nonces only block replaying identical authentication proof; **two requests with distinct nonces for the same action** can both authenticate validly and execute the handler. If body/method/path or signed headers change when retrying after a timeout, recompute the digest/canonical request and signature per contract.

## 11. End-to-End Error Contract Testing

Tests must verify not just status codes, but also body fields, headers, and side effects. Use `MockMvc` for Spring MVC and `WebTestClient` for WebFlux. Supplement with integration tests running through a real gateway or proxy setup simulating actual rewrites and retries.

### 11.1. Error Matrix

| Test Case | Status + Code | Headers to Assert | Business Handler |
|---|---|---|---|
| No HMAC sent on protected route | 401 / `AUTHENTICATION_FAILED` | `WWW-Authenticate` + no-store + request ID | Does not run |
| Non-existent or revoked Key ID | 401 / `AUTHENTICATION_FAILED` | Identical to invalid MAC | Does not run |
| Signature off by one byte | 401 / `AUTHENTICATION_FAILED` | Same challenge as invalid key | Does not run |
| Wrong body digest; query/path altered by proxy | 401 / `AUTHENTICATION_FAILED` | Uniform public response | Does not run |
| Expired/future timestamp, nonce replay | 401 / `AUTHENTICATION_FAILED` | Identical body shape | Does not run |
| Valid HMAC, lacking tenant permission | 403 / `ACCESS_DENIED` | Problem JSON + request ID | Operation not executed |
| Invalid JSON independent of HMAC | 400 / `INVALID_REQUEST` | Problem JSON | Does not run |
| Body exceeds ingress limit | 413 / `PAYLOAD_TOO_LARGE` | Problem JSON if gateway can still write | Does not run |
| Rate limit | 429 / `RATE_LIMITED` | `Retry-After` if policy defines | Does not run |
| Redis nonce store failure | 503 / `SERVICE_UNAVAILABLE` | Problem JSON, no misleading HMAC challenge | Does not run |
| Gateway times out waiting for backend | 504 / `UPSTREAM_TIMEOUT` | Problem JSON if possible | Do not assume upstream did not run |
| Successful request | 2xx/3xx per business logic | No Problem Details injected | Per route |
| Two concurrent requests with same key+nonce | At most one passes replay guard; other gets 401 | Uniform error body | Does not execute twice |
| Key rotation old/new active then old revoked | Active valid; revoked 401 | Rotation state concealed | Only valid requests execute |
| Error occurs after response committed while streaming | No requirement to generate new JSON | No second response written | Observed per transport |

### 11.2. Contract Assertions

A sample suite should assert both body and headers:

```java
// Conceptual MockMvc test: handler/signer/fixtures configured in project.
mockMvc.perform(post("/partner/orders")
        .contentType("application/json")
        .content("{\"sku\":\"A7\"}"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
            "WWW-Authenticate", "HMAC realm=\"partner-api\""))
    .andExpect(header().string("Cache-Control", "no-store"))
    .andExpect(content().contentTypeCompatibleWith(
            "application/problem+json"))
    .andExpect(jsonPath("$.type").value("about:blank"))
    .andExpect(jsonPath("$.title").value("Unauthorized"))
    .andExpect(jsonPath("$.status").value(401))
    .andExpect(jsonPath("$.code").value("AUTHENTICATION_FAILED"))
    .andExpect(jsonPath("$.detail")
            .value("Authentication is required or invalid."))
    .andExpect(jsonPath("$.requestId").isNotEmpty());
```

Extend tests to:

1. Verify public responses for `unknown_key`, `revoked_key`, `invalid_mac`, `expired_timestamp`, and `nonce_replayed` share identical status/code/detail/headers except for the dynamic ID.
2. Verify body `status` equals the HTTP status; header `X-Request-Id` equals JSON `requestId`; ID contains no CR/LF characters or unvalidated user input.
3. Verify dependency outages (Redis/KMS down) never turn into `401` and never execute business logic.
4. Verify `WWW-Authenticate` appears only on appropriate endpoints/schemes and is never overwritten by the gateway with an internal hop challenge.
5. Test Unicode, empty bodies, JSON whitespace, raw paths with `%2F`, and reordered raw query parameters; on MAC mismatch, responses still follow contract without logging sensitive content.
6. Test already-committed responses, timeouts, client disconnects, and oversized bodies; acknowledge cases where full JSON cannot be emitted, while ensuring no second response is written.
7. Multi-instance tests: two requests with the same nonce hitting different nodes succeed at most once; Redis exceptions log the proper internal category.
8. Run snapshot/JSON-schema tests across Servlet, WebFlux, and gateway to catch drift between services and preserve exact field names and data types.

### 11.3. Completion Criteria

A system achieves a consistent error contract when:

- There is a **central mapping table** for auth, authorization, validation, rate limits, dependencies, and upstream failures.
- Every application-controlled HTTP error response follows the contracted schema and headers without leaking sensitive details.
- `401` consistently denotes authentication failure with an applicable challenge; `403` denotes authorization denial; Redis/KMS outages have distinct `5xx` classifications.
- Gateways preserve request IDs, never mix public/internal challenges, and never turn hop failures into misleading client advice.
- Automated tests catch body/status mismatches, filter double-writes, key-ID-dependent response differences, and nonce handling bugs.

## 12. Practice Exercise

Design a `POST /partner/payments` API traversing a gateway and a WebFlux backend:

**Input requirements:** clients supply `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Content-SHA256`, and `X-Signature`; the canonical request includes method, raw URI, and body hash per published contract; the backend verifies credentials/nonces and enforces tenant-based authorization.

Complete these tasks:

1. Define a uniform Problem Details JSON with `type`, `title`, `status`, `detail`, `code`, and `requestId`; specify `Content-Type`, `WWW-Authenticate`, and cache policy.
2. Build a mapping table covering at least: missing signature, bad MAC, expired timestamp, nonce replay, revoked key, client lacking tenant permission, invalid JSON, rate limit, Redis timeout, and gateway timeout.
3. Create `PublicErrorKind` and a shared renderer invoked by the auth entry point, denied handler, and validation advice. Never put `exception.getMessage()` directly into `detail`.
4. Configure the gateway to deliver the right challenge at ingress while never forwarding internal gateway–backend credential info. Verify HMAC re-signing after rewrites whenever the backend does not verify original request bytes.
5. Write tests for all branches: uniform public responses across auth errors, distinct 403 when HMAC is valid but permissions lack, 503 when the nonce store fails, body `status` always matching HTTP status, and handler never running on authentication failure.
6. Simulate retrying a payment creation request after a timeout. Explain why **a fresh nonce and fresh signature** are needed alongside a **business idempotency key** to prevent double charging.

### Self-Assessment Questions

- What makes error responses “consistent” when HTTP statuses and causes differ?
- Why should `AUTHENTICATION_FAILED` collapse multiple detailed causes into one public code?
- When is `WWW-Authenticate` required, and why must internal challenges not be forwarded verbatim to Internet clients?
- Why can a Redis replay-store outage never be “passed through” or represented as `invalid_mac`?
- Why does `@RestControllerAdvice` not replace error handling inside Spring Security filters?
- Why must request IDs be generated/validated from a trusted source and never become arbitrary metric labels?
- Why does a gateway timeout not prove the backend failed to process a payment request?

**Expected outcome:** learners build a unified error response contract spanning gateway, HMAC verifier, Spring Security, and controllers; clients receive stable HTTP statuses, headers, and JSON to act accurately, while internal logs and metrics retain diagnostic detail without exposing shared secrets or authentication mechanics.
