# Leakage in Exceptions

In OAuth 2.0 systems, an **opaque access token** is usually a random secret string issued by an Authorization Server (AS) for a client to call a **Resource Server (RS)**. Metadata about scope, audience, lifetime, and revocation status is stored server-side by the AS; the RS can check tokens using **introspection** per RFC 7662. When the token is **Bearer**, anyone obtaining a still-valid token string can try reusing it at a matching API, absent additional sender constraints.

Many teams protect tokens in databases, TLS, and HTTP headers yet miss a major leak path: **exceptions and error-handling systems**. A failed request can cause HTTP clients, frameworks, middleware, proxies, or observability tools to build an **error object** containing URLs, headers, request bodies, response bodies, or nested `cause`s. If the application logs the full exception, returns the error message to users, attaches the request to a ticket, or sends crash reports to a monitoring service, **credentials can leave their original security boundary**.

The topic **"Leakage in Exceptions"** belongs to the **Token leakage** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The lesson explains **how tokens enter exceptions**, the difference between stack traces and attached request context, how to classify OAuth errors **without disclosing secrets**, designing error envelopes and allowlist structured logging, multi-layer leak prevention, incident handling with revocation/introspection, and testing failure branches in distributed systems.

> **Core principle:** Exceptions are **unclassified unsafe input**, not harmless log fields. Record only **explicitly permitted** fields; never serialize an entire error/request/response hoping a filter will scrub all secrets.

## 1. What is exception leakage?

**Exception leakage** occurs when an error-handling path inadvertently exposes credentials or sensitive metadata to unauthorized destinations: centralized logs, consoles, APMs, traces, error responses, crash dumps, support tickets, alert emails, or third-party systems.

For example, a backend calls introspection over HTTP:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

If the token endpoint or introspection times out, the HTTP client may throw an exception carrying request details. An unsafe error is:

```text
ERROR Request failed: {
  "url": "https://auth.example.test/oauth2/introspect",
  "headers": {
    "Authorization": "Basic <resource-server-credentials>"
  },
  "body": "token=<opaque-access-token>&token_type_hint=access_token"
}
```

That message contains **two different credentials**: the RS credential used to authenticate to the AS and the access token being introspected. Simply sending one exception to broadly readable logs creates a secret copy outside the original request path.

### 1.1. Leakage is not necessarily user-visible errors

An application may return a proper `503 Service Unavailable` to the client yet **still log raw tokens** to the console. Conversely, it might not log tokens yet return the raw exception message in the JSON response.

**Three boundaries must be controlled simultaneously:**

1. **Internal errors:** message, stack, cause, locals, HTTP request/response objects.
2. **Telemetry:** logger, traces, APM, crash reports, error alerts, audit exports.
3. **Public errors:** status code, `WWW-Authenticate`, JSON error body, support correlation ID.

Blocking leaks at one boundary **does not prove** the other two boundaries are safe.

### 1.2. Opaque tokens must not be treated as harmless for lacking claims

| Token / credential | If present in exception | Risk |
|---|---|---|
| **Opaque Bearer AT** | Exposes raw string used to call APIs | Can be replayed until expired or revoked |
| **JWT Bearer AT** | Exposes token with payload/claims | Can be replayed; also risks exposing readable claims |
| **Refresh token** | Exposes refresh grant credential | Can obtain new ATs if client/grant/sender conditions allow |
| **Client secret** | Exposes confidential client credential | Can authenticate client and request new tokens per grant/client rights |
| **Authorization code + PKCE verifier** | Exposes in-flight flow data | Can compromise code redemption within a short window if other conditions are met |
| **DPoP proof/private key** | Exposes proof or signing capability | Can mint/replay proofs depending on takeover depth and `jti`/nonce checks |
| **mTLS private key/certificate** | Exposes private key or certificate material | Can compromise client authentication/token binding |

**Logging an RT or client secret usually has a longer lifecycle impact than logging a short-lived AT.** Still, a short-lived AT can allow reading sensitive data within its few seconds of life.

## 2. Leakage flow: technical errors turning into credential sources

```mermaid
flowchart TD
    C[Client / BFF mang AT hoặc RT] --> H[HTTP library / SDK]
    H --> S[AS token endpoint hoặc introspection]
    H --> E{Timeout / 401 / 5xx / parse error?}
    E --> O[Exception object + request config / response context]
    O --> L[Logger error, serialize, stack, cause]
    O --> R[Error middleware / JSON response]
    O --> A[APM / trace / crash reporter]
    L --> T[(Log store / SIEM)]
    A --> T
    R --> U[Caller / support export]
    T --> V{Ai có quyền đọc?}
    V --> W[Credential bị sao chép / có nguy cơ replay]
```

These steps form a **possibility model**, not assuming every library automatically puts tokens into exceptions. Depending on version and configuration, an exception may contain only message/status, or attach `request`, `config`, `response`, `cause`. The danger lies in **applications not inventorying error object structure before serialization**.

### 2.1. Error sources that can pull in credentials

| Exception source | Data that may be attached | Situations worth checking |
|---|---|---|
| HTTP client timeout | Request URL, request config, headers, body | RS calling introspection with bearer AT in form body |
| HTTP 401/403 from upstream | Response body, request headers, client auth config | AS rejecting confidential client |
| Network/TLS error | Host, URL, connection options, certificate context | Token request transport failure |
| Validation/parsing error | Raw body/value deemed invalid | Middleware reporting "invalid token: `<raw>`" |
| Serialization exception | Serialized object and contents of certain fields | Error serializer receiving secret-bearing request/response |
| Retry/circuit-breaker wrapper | Nested `cause` or attempt history | Client retrying and logging every attempt |
| Framework global handler | Exception message/stack and request context | Returning debug error bodies to clients |
| Gateway/proxy error handler | Request line/header snapshot | 502/504 when AS/RS fails |
| APM/crash reporter | Local variables, breadcrumbs, headers/body when capture enabled | Crash exports via telemetry providers |
| Job queue/DLQ | Exception object or failed-job payload | RT/client secret saved in dead-letter message |

**There is no rule saying "only 500 errors are dangerous".** 400 validation errors, 401 at token endpoints, HTTP 429, timeouts, and parse errors can all cause code to place raw credentials into messages or context.

## 3. Five coding patterns that make exceptions leak tokens

### 3.1. Embedding raw tokens into thrown error messages

```typescript
// SAI: message tự mang credential.
throw new Error("Invalid access token: " + accessToken);
```

If the message reaches logs or responses, the token leaks **even when the logger omits request headers**.

Replace with a stable error code:

```typescript
// ĐÚNG HƯỚNG: không có bearer token trong message.
throw new Error("INVALID_ACCESS_TOKEN");
```

Token status should be recorded with a **classification code**, never accompanied by the raw credential.

### 3.2. Serializing the entire exception or HTTP client config

```typescript
// SAI: cấu trúc error tùy thư viện có thể chứa headers/body.
logger.error({ error });
logger.error(JSON.stringify(error));
logger.error({ request: error.config, response: error.response });
```

With some HTTP clients, `error.config` can carry `Authorization`, `data`, or URLs with tokens. Similarly, `error.response` can carry data returned by the AS or upstream. **Do not infer `error` structure from library name; verify the actual version and code path with tests.**

### 3.3. Logging the entire request when an error occurs

```typescript
// SAI: request object có thể chứa Authorization, cookie và body.
try {
  await handleRequest(req);
} catch (error) {
  logger.error({ req, error });
  throw error;
}
```

Even if `error.message` lacks a token, `req.headers.authorization` or `req.body.refresh_token` can cause credentials to be written unexpectedly.

### 3.4. Returning raw exceptions to callers

```json
{
  "status": 500,
  "message": "Introspection failed: Authorization=Basic <credential>; token=<opaque-AT>",
  "stack": "<internal-stack-trace>"
}
```

Public APIs should not return raw exception messages/stacks. Besides credentials, responses can expose internal endpoints, libraries, file paths, or configuration. Callers only need a **public error code, HTTP status, and correlation ID**.

### 3.5. Filtering only a fixed `Bearer` prefix string

For instance, replacing `"Bearer "` with `"[redacted] "` while leaving the token right after it, or regexing only one header while **the RT sits in the form body**.

Secret fields can appear as:

- `Authorization: Bearer <token>`.
- `Authorization: Basic <client-credentials>`.
- `token=<opaque-access-token>` at introspection/revocation.
- `refresh_token=<opaque-refresh-token>` at the token endpoint.
- `client_secret=<secret>` in the form body if the profile permits.
- Query parameter `access_token=...` from a misintegrated client.
- Nested `config.headers.authorization` or `request.body.token`.
- URL-encoded, JSON-escaped values, or varied casing.

**Use a field allowlist for logging**; multi-layer redaction is only a supplementary guardrail, not the sole strategy.

## 4. Stack traces are not synonymous with secret-safe

Many runtimes default to printing **error name, message, and stack frames**, without printing all local variables. However, **that does not guarantee stack traces are always safe**:

1. Developers embed tokens in exception messages themselves.
2. Frameworks/agents have options to capture locals or context.
3. Exception wrappers attach request/response/cause containing tokens.
4. Loggers serialize the whole error object rather than only the stack string.
5. Error monitoring attaches breadcrumbs, HTTP headers, queries, and form bodies.
6. Debuggers/crash dumps store heap/stack memory that may contain credentials.

Hence do not say "every stack trace contains tokens", nor "logging just stack traces is always safe". **Assess accurately what data the runtime/logger/agent captures in each environment and version.**

### 4.1. Nested cause and suppression

```text
TokenValidationException: Token introspection failed
  caused by HttpClientException: Request POST /introspect failed
    config.headers.Authorization=<client-credential>
    config.data=token=<opaque-token>
```

The illustrative message shows that **the top-level error can be safe**, while the underlying `cause` is not. If a handler calls `logger.error("failed", exception)`, formatters may print the entire cause chain depending on the library.

**Do not keep raw credential-bearing exceptions inside structured logs just because the wrapper message was fixed.** You can retain internal causes for retry/logic within trusted boundaries, but logs must be built from safely classified objects.

### 4.2. `DEBUG` log level is not exempt from controls

A DEBUG log enabled during an incident or in staging may be forwarded to the same production log collector. Debug mode, profiling, and HTTP wire logging need dedicated policies:

- **Do not capture headers/bodies** on OAuth routes by default.
- Require approval, narrow scope, finite duration, and auditing to toggle on/off.
- When diagnosing, use **test credentials** or non-sensitive statistics.
- Discourage "enable full wire logging and send HAR" without a redaction pipeline.

## 5. Danger points at the token endpoint

The token endpoint handles high-value credentials:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

When encountering `invalid_grant`, `invalid_client`, or timeouts, the system **does not need** to log raw RT/client credentials to explain the failure.

### 5.1. Table of what may and must not be logged

| Field | Safe to log? | Notes |
|---|---|---|
| `grant_type` | Yes, when appropriate | E.g., `refresh_token` or `client_credentials` |
| `client_id` | Conditionally per policy | Avoid leaking or creating high-cardinality labels unnecessarily |
| `error_code` | Yes | `invalid_grant`, `invalid_client`, `server_error`, etc. |
| `http_status` | Yes | Technical status information |
| `request_id` | Yes | System-generated correlation value; contains no secrets |
| `refresh_token` | **No** | Long-lived credential usable to obtain ATs |
| `access_token` | **No** | Bearer credential |
| `client_secret` | **No** | Client credential |
| `Authorization` header | **No** | May contain Basic, Bearer, or DPoP tokens |
| `code` and `code_verifier` | **No** | Sensitive authorization code flow data |
| `DPoP` proof | **Do not log raw** | May contain reusable key/proof info if system has flaws |
| `client_certificate_private_key` | **No** | Private material |
| Token fingerprint/HMAC | Controlled | Only when correlation is needed; protect HMAC key and read permissions |

### 5.2. Token refresh timeout has an uncertain outcome

If refresh token rotation is active, the AS may have consumed RT1 and issued RT2 **before the response was lost to a timeout**. If the client logs an exception containing RT1 and HTTP request config, **two parallel incidents** arise:

1. Unhandled RT replay/rotation recovery window.
2. RT1 or client secret leaked via exception logs.

Do not blindly retry RT1 infinitely on timeout; the AS may treat it as reuse and revoke the RT family per policy. An AS-compatible recovery strategy is needed, without extending RT lifetime through logs or retries.

## 6. Danger points at introspection

The RS sends the client's token to the AS for verification:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Exceptions from the HTTP client can contain **two secrets in two different places**: the RS credential in the header and the opaque AT in the body. If the logger masks only `Authorization`, it can still expose `token` in the form body. If it masks only `token`, it can still expose the RS credential.

### 6.1. Protocol-accurate classification of introspection errors

| AS result | Meaning | What RS should do | Safe log |
|---|---|---|---|
| HTTP 200, `{"active":true}` | Token active when AS evaluated it | Continue checking scope, aud, exp, binding, object permissions | `introspection_active=true`, latency, request ID |
| HTTP 200, `{"active":false}` | Token inactive/status not disclosed | Reject token, typically 401 | `reason_category=inactive`, do not log token |
| HTTP 401 from introspection | RS caller may not be authenticated by AS | RS credential/integration error; **do not** infer user token revoked | `reason_category=caller_auth_failed` |
| HTTP 429 | Introspection rate limit | Apply backoff, valid cache, or fail closed | `upstream_status=429`, retry hint if safe |
| HTTP 5xx/timeout | No fresh token result | Do not accept automatically; use valid cache or 503 | `reason_category=upstream_unavailable` |
| Malformed JSON/schema | Cannot trust response | Reject safely, flag integration error | `reason_category=invalid_introspection_response` |

**Do not turn every exception into `active:false`.** A timeout does not conclude that the token is truly inactive. Fail closed means **granting no access without verification**, while still distinguishing token errors from service errors.

### 6.2. Do not reflect raw AS responses

A malfunctioning AS or abnormal response may contain sensitive metadata (e.g., `sub`, `client_id`, `scope`) or even unexpected values due to misconfiguration. The RS should not put raw `response.data` into public errors or telemetry. **Return standardized error codes**, logging length/status/correlation when needed.

## 7. Danger points at Resource Servers and API gateways

An RS can throw exceptions at:

- `Authorization`/Bearer token parser.
- Authentication/authorization middleware.
- Introspection client or cache.
- Object-level authorization, tenant checks.
- API gateway routes, WAF, service mesh, or proxy.
- Business handlers unrelated to tokens, yet the logger attaches the entire request.

For example, a database error at `GET /orders/123` happens **after middleware verified the token**. The database exception is **unrelated to OAuth**, yet a global handler logging `req.headers` can leak the AT. Hence **token leakage controls must not be confined to authentication middleware code**.

### 7.1. Credential parsing errors need not repeat the invalid string

Unsafe:

```text
Invalid Authorization header: Bearer <opaque-token>
```

Safer:

```text
AUTH_HEADER_MALFORMED request_id=req-123 route=/orders/:id
```

The parser must enforce length limits, handle a single credential per the HTTP contract, and reject ambiguous headers. **Do not embed the raw header into exception messages** to "help QA see where it failed".

### 7.2. Do not log the entire request on every HTTP 500

A dangerous pattern is a global filter/middleware logging `req` and `res` on every 500 error. Tokens that traversed the gateway, API, and middleware can remain inside that object. Logger design should accept **route template, method, status, error code, duration, and request ID**, not the whole request object.

### 7.3. Gateways and TLS termination

TLS does not stop a gateway from reading tokens after decryption. An ingress failing with 502/504 can write request headers to diagnostic output if debug is enabled. Must:

- Redact `Authorization`, `Cookie`, and proof-bearing headers per policy.
- Avoid capturing token request/introspection bodies.
- Separate internal service identity context from headers supplied directly by Internet clients.
- Restrict access to access logs, error logs, APM, and support exports.
- Check for gateway bypass paths so backends do not blindly trust unauthenticated forwarded headers.

## 8. Publicly returned errors: minimal error envelope

Public error responses should provide only information callers can safely use:

```json
{
  "code": "AUTH_SERVICE_UNAVAILABLE",
  "message": "Unable to verify credentials at this time.",
  "request_id": "req-123"
}
```

Never return:

- Unclassified `exception.message`.
- `exception.stack`, `cause`, or nested HTTP request config.
- Raw Bearer headers, RT, client secret, DPoP proof.
- Redis key contents, internal hostnames/passwords, or unnecessary token fingerprints.
- Raw AS introspection responses containing subject/client metadata.

**Public error codes need not match internal error codes.** For instance, `AUTH_SERVICE_UNAVAILABLE` can group multiple AS timeout/TLS/connection-pool errors; internal debug info should flow through secure auditing keyed by request ID.

### 8.1. When to use 401, 403, and 503?

| Classification | Illustrative HTTP response | Condition |
|---|---|---|
| Missing/invalid access token | `401 Unauthorized` and `WWW-Authenticate` per RFC 6750 | RS determines token is missing or unacceptable |
| Active token lacking scope | `403 Forbidden` and `insufficient_scope` when appropriate | Insufficient authorization |
| Introspection AS unavailable, no valid cache | `503 Service Unavailable` | RS **has no fresh verification result** |
| Internal application error | `500 Internal Server Error` with generic public code | No raw exception sent |
| Token endpoint `invalid_grant` | OAuth error at AS token endpoint | RT/grant rejected, no RT disclosed |
| Revocation endpoint receives nonexistent token | HTTP 200 per RFC 7009 for valid requests | Does not leak token existence |

Do not use `401 invalid_token` as a generic message for all infrastructure failures, and do not use `503` to mask an already-determined `active:false` token.

### 8.2. `WWW-Authenticate` is also a leak surface

Right direction:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Unsafe:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="Rejected token <opaque-secret>"
```

`error_description` and developer-written messages **must not reflect raw credentials or internal security details**. Keep codes/descriptions stable, avoiding revealing distinctions between "token does not exist" and "token was just revoked" if unnecessary or state-leaking.

## 9. Designing an internal error object safe to log

Instead of using arbitrary exceptions as the unit of telemetry, the system can create an **error event record** with an allowlisted schema. It holds only **operational info needed**, without raw requests or tokens.

```json
{
  "event_type": "auth.introspection_failure",
  "request_id": "req-123",
  "route_template": "/orders/:id",
  "component": "orders-api",
  "reason_code": "UPSTREAM_TIMEOUT",
  "upstream_service": "authorization-server",
  "http_status": 503,
  "duration_ms": 1250,
  "trace_id": "trace-456"
}
```

These properties are an **internal sample**, not an RFC structure. `route_template` has no query string; `component` and `reason_code` should belong to controlled value sets. `request_id`/`trace_id` should only be used when certain they are not derived from tokens, secret headers, or attacker-injected data causing log injection.

### 9.1. Allowlist and denylist differ

**Denylist/redaction:** records the object and removes familiar keys like `authorization`, `password`, and `refresh_token`. Useful as a defense layer, yet can miss:

- Different variable names like `tokenValue`, `credentials`, `requestConfig`.
- Secret values that are encoded or embedded in messages.
- Nested objects, arrays, cause chains, differing key casing.
- Exceptions from new libraries containing unknown fields.

**Allowlist:** constructs the object from the start with only approved `request_id`, `error_code`, `route_template`, `duration_ms`, and technical metrics. **Never serialize credential-bearing sources to build logs**, drastically cutting secret leaks via unfamiliar fields.

Strong defense strategy:

```text
Sensitive source data
    -> classifier / approved error mapping
    -> allowlisted safe event
    -> secondary secret redaction at log/collector
    -> access controls / retention
```

**Collector redaction does not replace excluding secrets at the source**, because tokens may already traverse stdout, agents, or transport before deletion.

### 9.2. Do not take `error.message` verbatim

Even if the current message looks safe, the next library version or upstream might begin putting URLs/requests into messages. Map **known error types → fixed reason codes**; never use arbitrary messages as metric labels or public responses.

## 10. TypeScript/Node.js: safe HTTP client exceptions

Some HTTP clients provide error objects that can contain `config`, `request`, and `response`. The following example uses **Axios** to illustrate a common case. Exact structure depends on version; **never assume every library shares the same fields**.

### 10.1. Antipattern: logging raw Axios errors

```typescript
import axios from "axios";

async function introspectUnsafe(accessToken: string) {
  try {
    return await axios.post(
      "https://auth.example.test/oauth2/introspect",
      new URLSearchParams({ token: accessToken }),
      {
        headers: {
          Authorization: "Basic <rs-credentials>",
          "Content-Type": "application/x-www-form-urlencoded"
        },
        timeout: 2000
      }
    );
  } catch (error) {
    // KHÔNG ĐƯỢC:
    console.error(error);
    // KHÔNG ĐƯỢC:
    console.error(JSON.stringify(error));
    throw error;
  }
}
```

**Why is this wrong?** Depending on version and logger/serializer behavior, the exception can reference `config.headers.Authorization` and `config.data` containing the `token` form. Do not print `error.config`, `error.request`, or bodies for "quick diagnostics".

### 10.2. Wrapper pattern: mapping errors to fixed codes

```typescript
import axios from "axios";

type SafeFailureCode =
  | "AS_TIMEOUT"
  | "AS_CALLER_AUTH_FAILED"
  | "AS_RATE_LIMITED"
  | "AS_UNAVAILABLE"
  | "AS_BAD_RESPONSE";

class SafeUpstreamError extends Error {
  constructor(
    readonly code: SafeFailureCode,
    readonly httpStatus: number
  ) {
    super(code); // Message cố định, không chứa URL/token/config.
    this.name = "SafeUpstreamError";
  }
}

function mapIntrospectionError(error: unknown): SafeUpstreamError {
  if (!axios.isAxiosError(error)) {
    return new SafeUpstreamError("AS_BAD_RESPONSE", 503);
  }

  // Chỉ đọc các field hẹp đã lựa chọn, KHÔNG log toàn bộ error.
  if (error.code === "ECONNABORTED" || error.code === "ETIMEDOUT") {
    return new SafeUpstreamError("AS_TIMEOUT", 503);
  }

  const status = error.response?.status;
  if (status === 401) {
    return new SafeUpstreamError("AS_CALLER_AUTH_FAILED", 503);
  }
  if (status === 429) {
    return new SafeUpstreamError("AS_RATE_LIMITED", 503);
  }
  return new SafeUpstreamError("AS_UNAVAILABLE", 503);
}

async function introspectWithSafeFailure(
  accessToken: string,
  encodedRsBasicCredential: string
) {
  try {
    const body = new URLSearchParams({
      token: accessToken,
      token_type_hint: "access_token"
    });

    const response = await axios.post(
      "https://auth.example.test/oauth2/introspect",
      body,
      {
        headers: {
          Authorization: "Basic " + encodedRsBasicCredential,
          "Content-Type": "application/x-www-form-urlencoded",
          Accept: "application/json"
        },
        timeout: 2000
      }
    );
    return response.data; // Chưa phải authorization decision.
  } catch (error: unknown) {
    // Mọi thông tin HTTP config, body, headers nằm ngoài safe error.
    throw mapIntrospectionError(error);
  }
}
```

Important integration points:

- `encodedRsBasicCredential` comes from a secret manager; examples **must not** hard-code real credentials.
- `response.data` must be **schema-validated** before use (`active` boolean, policy-required fields). Do not just trust an HTTP 200 response.
- When **introspection caching** exists, handle tokens per TTL/`exp` and fail-closed policy; the wrapper above only normalizes technical errors.
- Do not turn `AS_CALLER_AUTH_FAILED` into proof the **user AT** is invalid; that is usually an RS credential issue with the AS.
- You can retain the **error classification code** for metrics; do not keep raw messages/stacks/configs in log records.
- If the AS/HTTP client itself is compromised, input controls and validation must be even stricter.

### 10.3. Handler for public APIs

```typescript
type PublicError = {
  code: string;
  message: string;
  request_id: string;
};

function publicErrorFor(
  error: unknown,
  requestId: string
): { status: number; body: PublicError } {
  if (error instanceof SafeUpstreamError) {
    return {
      status: error.httpStatus,
      body: {
        code: "AUTH_SERVICE_UNAVAILABLE",
        message: "Unable to verify credentials at this time.",
        request_id: requestId
      }
    };
  }
  return {
    status: 500,
    body: {
      code: "INTERNAL_ERROR",
      message: "Request could not be completed.",
      request_id: requestId
    }
  };
}

// Controller/global handler:
// 1. Map error sang publicErrorFor(error, verifiedRequestId).
// 2. Log CHỈ error category, status, route template và request ID.
// 3. Trả body đã map, không trả error/message/stack raw.
```

This is a **structural pattern**, not production Express/Fastify/NestJS middleware. In real frameworks, also inspect the **default error handler**, which may automatically log exceptions or return stacks in development mode.

## 11. Java/Spring: keep throwables and HTTP requests out of log payloads

In Java, a logger with a throwable placeholder can print the stack trace and cause chain:

```java
// Không an toàn nếu exception/cause đã nhúng Authorization hoặc RT.
log.error("Introspection failed", exception);
```

That **does not mean every Throwable contains tokens**. Risk depends on how exceptions are constructed, the HTTP client, and formatters. Still, if cause chain contents cannot be guaranteed, do not pass intact Throwables into shared logs.

### 11.1. Domain errors carrying no request objects

```java
public final class IntrospectionUnavailableException
        extends RuntimeException {

    public IntrospectionUnavailableException() {
        super("INTROSPECTION_UNAVAILABLE");
    }
}
```

At the HTTP call layer, classify timeouts/HTTP 401/HTTP 429/5xx and map them to a domain error with a **fixed code**. Never concatenate `accessToken`, `authorizationHeader`, or `responseBody` into the message.

### 11.2. Allowlist-based global exception handler

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiExceptionHandler {

    @ExceptionHandler(IntrospectionUnavailableException.class)
    public ResponseEntity<Map<String, String>> handleIntrospectionFailure(
            IntrospectionUnavailableException ex) {

        // Log allowlisted event ở tầng request context đã kiểm chứng:
        // code=INTROSPECTION_UNAVAILABLE, request_id, route template.
        // KHÔNG log ex / ex.getCause() / raw request headers.
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(Map.of(
                        "code", "AUTH_SERVICE_UNAVAILABLE",
                        "message", "Credential verification temporarily unavailable"));
    }
}
```

This pattern illustrates Spring on versions supporting `@RestControllerAdvice`. In real applications, add a trusted correlation ID, a unified error response policy, and controls for all other exceptions. **Do not handle just one exception type and assume remaining branches are safe.**

### 11.3. Watch out for HTTP client and validation exceptions

A `RestClientResponseException` or HTTP stack exception can expose response body, status, and message; it **does not necessarily contain the request token by default**. Risk emerges when developers invoke getters or formatters and log/echo body/config. Must:

- Log `status.value()`, dependency name, and error code, not raw responses.
- Avoid using uninspected exception `toString()` as an approved message.
- Avoid formatting `request`/`HttpHeaders` inside validation errors.
- Maintain safety checks against the actual Spring/HTTP client version in use.

## 12. Python: exception logging and request context

Python has convenient logging methods, yet what exception messages contain must be checked:

```python
try:
    ...
except Exception:
    logger.exception("Request failed")  # Cần audit trước khi dùng.
```

`logger.exception` normally logs the traceback with exception type/message; **it does not dump all local variables by default**. Even so, if the message contains a token URL or an agent captures locals, credentials can leak. Never assume any traceback is safe by default.

### 12.1. Typed introspection catch pattern without logging tokens

```python
import requests

class IntrospectionUnavailable(RuntimeError):
    def __init__(self):
        super().__init__("INTROSPECTION_UNAVAILABLE")

def introspect_safely(
    session: requests.Session,
    endpoint: str,
    access_token: str,
    rs_basic_credential: str,
    logger,
    request_id: str,
):
    try:
        response = session.post(
            endpoint,  # Địa chỉ AS allowlisted, không lấy từ request user.
            headers={
                "Authorization": "Basic " + rs_basic_credential,
                "Accept": "application/json",
            },
            data={
                "token": access_token,
                "token_type_hint": "access_token",
            },
            timeout=(1.0, 2.0),
            allow_redirects=False,
        )
    except requests.RequestException:
        # Không log exception/raw request, chỉ dùng trường allowlisted.
        logger.warning(
            "auth_dependency_failure",
            extra={
                "event_code": "INTROSPECTION_TRANSPORT_ERROR",
                "request_id": request_id,
                "dependency": "authorization-server",
            },
        )
        raise IntrospectionUnavailable() from None

    if response.status_code != 200:
        logger.warning(
            "auth_dependency_failure",
            extra={
                "event_code": "INTROSPECTION_NON_200",
                "request_id": request_id,
                "upstream_status": response.status_code,
            },
        )
        raise IntrospectionUnavailable()

    try:
        payload = response.json()
    except ValueError:
        raise IntrospectionUnavailable() from None

    if not isinstance(payload, dict) or type(payload.get("active")) is not bool:
        raise IntrospectionUnavailable()

    return payload  # RS vẫn cần xác minh aud/scope/exp/PoP/quyền.
```

This is a structural example with `requests`, **not a production client**: distinguish 401 caller auth errors, 429/rate limits, response size limits, TLS trust, circuit breakers, schema/metadata, and accurate caching. `request_id` is generated and controlled by infrastructure; do not use raw user headers/filenames as IDs.

### 12.2. `raise ... from None` has a limited role

In Python, `raise SafeException() from None` can **suppress displaying the previous exception context in default tracebacks**, helping avoid printing unvetted HTTP library messages if the new exception is logged. However:

- It **does not erase** secrets already in memory, earlier logs, other agents, or `__context__`.
- It **does not replace** logging/telemetry policies.
- Do not swallow all exceptions if it hides root-cause diagnostics for serious failures; clear reason codes and correlation are required.

**Do not make `from None` the sole way to "protect tokens".**

## 13. APM, tracing, and crash reporting: configure from the source

Observability tools may collect:

- HTTP request/response headers.
- URLs and query parameters.
- Body/form fields.
- Exception messages/stacks/causes.
- Developer-attached user/session/request context.
- Breadcrumbs from HTTP clients.
- Local variables or memory snapshots when debug is on.

**Specific capabilities depend on product, configuration, runtime, and version.** There is no basis to claim every APM stores `Authorization` by default; nor should you assume any APM already masks tokens without testing.

### 13.1. Order of defensive configuration

1. **Do not pass sensitive data to telemetry SDKs:** construct separate safe events.
2. **Disable request/response body capture** at token/introspection endpoints and API auth paths, unless tested redaction is designed.
3. **Mask headers** `Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, and internal credential headers.
4. **Sanitize URLs/queries** before recording in proxies, SDKs, and traces.
5. **Sanitize exception messages, custom context, and breadcrumbs** via allowlist; never call `captureException(error)` unconditionally on error objects that may carry tokens.
6. **Govern telemetry permissions**, encryption, retention, region/data residency, and export rights.
7. **Test real errors** and verify final records in the collector's UI/exports, not just source configuration.

### 13.2. Safe trace attributes

Usable:

```text
http.request.method    = POST
http.route             = /oauth2/introspect
http.response.status_code = 503
peer.service           = authorization-server
error.type             = AS_TIMEOUT
trace.id               = <nonsecret-correlation-id>
```

Do not attach:

```text
http.request.header.authorization = Bearer <opaque-token>
http.request.body = token=<opaque-token>
exception.message = Failed with token <opaque-token>
request.config.headers = <all-headers>
```

**A route template without query** is safer than a full raw URL. If trace baggage or custom span attributes are used, also control secret injection and read permissions.

## 14. Exception leaks via queues, jobs, and dead-letter queues

In async systems, a worker may use an OAuth token to call an API and fail. The queue framework might persist:

```json
{
  "job_type": "sync_orders",
  "payload": {
    "access_token": "<opaque-AT>",
    "orders_batch_id": "batch-123"
  },
  "last_error": "HTTP request failed"
}
```

Even if `last_error` is harmless, the **failed-job payload** carried the token into the queue, retry store, and DLQ. When handlers attach `error.requestConfig` to failed events, risk grows.

### 14.1. Safer design

- Jobs carry an authorized **work item ID** or server-side session reference, not raw AT/RTs.
- Workers obtain credentials from a **protected token manager** at execution time, with proper TTL and audience.
- DLQ stores only `job_type`, `work_item_id`, `attempt_count`, `error_code`, and timestamp/correlation.
- If an operation requires token delegation, define explicit grants/token exchange rather than forwarding raw tokens across queues.
- Restrict queue viewer permissions, retention, and exports.
- On job retry, do not send expired ATs; do not replay non-idempotent business transactions.

**Queues are also data stores**, not automatically safe merely because they sit on an internal network.

## 15. Client-side error reporting: SDK, console, and support tickets

Clients also experience exceptions:

- Browser DevTools console/warnings.
- Mobile crash reporters or debug logs.
- Desktop app diagnostic bundles.
- HTTP SDK error objects.
- Web error boundaries, toasts, or dialogs.
- "Copy error details" and "Send diagnostic report" for support.

An SPA receiving a refresh token error might display the entire response/config via `JSON.stringify(error)`. Not only does this show internal details to the user, it can put tokens into **clipboards, screenshots, support chats, or browser extensions**.

### 15.1. Public clients need only helpful messages

For example, when the AS is temporarily unavailable:

```text
Không thể xác minh phiên làm việc lúc này.
Vui lòng thử lại sau.
Mã yêu cầu: req-123
```

Never:

```text
Refresh failed with refresh_token=<RT> client_secret=<secret>
```

If the token/grant was truly revoked, re-login/re-authorization can be requested per policy. If it is just a timeout/503, **do not automatically conclude the session was stolen and wipe all credentials**.

### 15.2. HARs and error artifacts

A diagnostic HAR or cURL command can contain `Authorization`, cookies, and token endpoint bodies. Before exporting:

1. Identify sensitive requests, especially `/token`, `/introspect`, `/revoke`.
2. Mask credentials completely, not just a few middle characters.
3. Ensure URLs/queries and response bodies expose no tokens.
4. Never ask users to send raw OAuth credentials to "reproduce".
5. Restrict read permissions, retention, and sharing of support attachments.

If a HAR containing real tokens was sent over an untrusted channel, treat it as a **credential exposure**, rather than deleting the file and calling the incident over.

## 16. When an exception has already leaked a token: assessing blast radius

An error log containing a raw credential must be treated as **evidence that could lead to token theft**, though risk severity depends on which credential leaked, who has read access, whether it is still valid, and whether sender constraints exist.

| Credential leaked in exception | Primary risk | Containment measures |
|---|---|---|
| Opaque Bearer AT | Log readers can replay within TTL if token is active and permitted | Revoke AT, check scope/audience/RS cache, stop further log propagation |
| JWT Bearer AT | Can be replayed and exposes readable claims | Token denylist/epoch or architectural revocation; check audience/scope |
| RT | Can obtain new ATs while RT and grant/sender remain valid | Revoke RT family/grant per policy, check rotation/reuse |
| Client secret | Can authenticate confidential client, request new ATs | Disable/rotate secret, inspect issuance history and related AT/grants |
| DPoP-bound AT without key | Raw token alone may not suffice for replay | Revoke/investigate per policy, verify whether proof/key also leaked |
| AT and DPoP private key | Attacker can forge proofs if key is usable | Revoke token/RT/grant and rotate key |
| mTLS-bound AT and client private key | Sender constraint may be bypassed | Revoke token, replace certificate/key, and check trust |
| Introspection request body | Can expose client AT **and** RS credential to AS if error context retains headers | Revoke AT; rotate RS credential if exposed |
| Public error response with token | Credential may reach users, proxies, CDNs, support, and unintended readers | Patch response handler, revoke credential, inventory copies |

**There is no rule saying "a leaked opaque AT is harmless because it only lives 10 minutes".** With sensitive scopes, 10 minutes can be enough to cause damage. Likewise, **leaking a DPoP-bound AT alone** does not mean an attacker got the private key; investigate accurately instead of guessing.

### 16.1. Scope, audience, and object permissions limit fallout

Suppose AT1 is issued by the AS with:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

If the token leaks via exception logs:

- **Orders API** can be called with AT1 while active, because bearer does not prove the sender.
- **Payments API** must reject due to `aud` mismatch, unless the AS genuinely granted that audience.
- Order-writing endpoints must reject if `orders:write` is required.
- Reading another tenant's orders must be blocked by object/tenant authorization.
- After revocation, fresh introspection must return `active:false` or equivalent state mechanism.

**An RS with flawed audience/scope checks can worsen a token-log leak incident.** Leakage prevention and privilege restriction must be evaluated together.

## 17. RFC 7009: revoking after discovering an exception leak

When token exposure is confirmed, do not wait for natural expiration if incident policy calls for early containment.

A confidential client can request RT revocation at the AS:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Per RFC 7009:

- `token_type_hint` is only a **hint**.
- Requests require appropriate client authentication and authorization.
- For valid requests, the AS returns HTTP **200** even if the token does not exist or was already revoked.
- Revoking an RT can affect ATs from the same authorization grant per spec/policy; **do not assume all ATs are already inactive without verifying**.

### 17.1. Do not log the revocation request itself

This is an easy paradox to fall into: during token leak remediation, the system enables debug to call the revocation endpoint and **leaks the very token being revoked one more time**.

```text
Incident handler -> revoke(token)
  -> HTTP 503
  -> logger.error(error.request.body)  # Lại tạo bản sao raw token.
```

The revocation path must also enforce **safe logging, no-store policy, and controlled retries** just like token/introspection endpoints.

### 17.2. Revoking tokens does not replace fixing the leak source

If the application still logs raw `Authorization` on every 500 error, after revoking AT1, the client's new AT2 **will leak into logs again**. Incident sequencing must concurrently:

1. Block/isolate new secret-writing paths.
2. Revoke affected credentials within scope.
3. Verify RS denial.
4. Inventory and restrict permissions on old copies.
5. Patch logging/telemetry and run regression tests.

**Containment must stop both the "leak path" and the "usability of leaked credentials".**

## 18. Introspection caches keep revocation from being instant

An opaque token can be set `active:false` by the AS immediately upon updating the token store. Yet an RS/gateway may hold a **positive introspection cache**:

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên có raw bearer token từ exception log
    participant R as Resource Server
    participant C as Positive Introspection Cache
    participant A as Authorization Server
    X->>R: Bearer AT1 trước incident
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>C: Cache positive trong TTL hợp lệ
    Note over A: Security team revoke AT1
    X->>R: Dùng lại AT1
    R->>C: Cache hit active=true (có thể còn TTL)
    Note over R: Đường cache có thể trì hoãn chặn
    R->>A: Introspection mới sau TTL/invalidation
    A-->>R: active=false
    R-->>X: 401 invalid_token
```

Positive TTL must be bounded by the AT's own expiry:

```text
positive_cache_ttl =
    min(configured_cache_ttl, max(0, token_exp - now))
```

| AT remaining until `exp` | Cache policy | Illustrative max positive TTL |
|---|---|---|
| 300 seconds | 15 seconds | 15 seconds |
| 8 seconds | 15 seconds | 8 seconds |
| 0 seconds | 15 seconds | 0 seconds |

If the AS omits `exp` (an optional field in RFC 7662), the RS needs a controlled contract/TTL; never cache indefinitely. When push invalidation exists, protect events with authentication/revisioning while retaining TTL fallback.

### 18.1. Revocation-to-denial SLO

**Revocation-to-denial latency** measures the duration from the defined incident/policy trigger until APIs stop accepting old credentials. Components include:

- Time for the risk event to be confirmed and revocation approved.
- Token/grant store commit and durability.
- Replication lag across AS instances/regions.
- RS/gateway cache invalidation or TTL expiration time.
- Requests that already cleared authorization checkpoints before revocation.

Do not declare a "token leak resolved" merely because the revocation endpoint returned 200. **Evidence that the real API rejects the token within the published SLO is needed**, without leaking exceptions further during testing.

## 19. When the AS or logging system is unavailable

### 19.1. AS introspection outage

An RS may hold an unexpired positive cache per policy. If the AS times out:

- With an **unexpired** positive cache: the system may use it per policy, still checking `exp`/scope/audience/PoP.
- With no valid cache: **fail closed**, returning an appropriate service error such as 503.
- Do not turn timeouts into `active:true` or use expired cached metadata.
- Do not conclude a token was stolen just because the AS errored.

**The outage-causing exception itself must also not log raw tokens.**

### 19.2. Log collector outage

If the logger/collector fails, the application may fall back to stdout, local spool, or a dead-letter buffer. This is a potential leak path:

```text
Production logger -> remote collector unavailable
                 -> local fallback file
                 -> unreviewed debug output
```

Do not automatically switch to **logging the entire HTTP request** to "ensure forensic data". Safe event schemas must apply to **all sinks**, including fallbacks. Restrict permissions and retention on local spools just like centralized logs.

### 19.3. Fail closed without losing error classification

Without fresh evidence of an active token, the RS must not grant permissions arbitrarily. Still, the system must distinguish:

```text
HTTP 200 {"active":false} -> token inactive -> 401 khi phù hợp.
HTTP 5xx / timeout       -> không có trạng thái mới -> 503 nếu không có cache hợp lệ.
HTTP 401 tại introspect  -> RS caller auth lỗi -> integration/service error.
```

If all cases are lumped into `invalid_token`, clients may constantly refresh/relogin, overloading the AS further and masking outage causes. If all cases are lumped into `503`, the system may fail to block credentials already confirmed revoked.

## 20. Real-world scenario 1: Axios timeout exposes opaque AT

Orders API uses Axios to introspect tokens. The AS slows down temporarily and times out after 2 seconds. Code in catch logs `JSON.stringify(error)`, and the library/serializer version in use includes part of the request config.

### 20.1. Incident chain

```text
Client gửi Bearer AT1 tới Orders API
  -> Orders API gửi POST /introspect, token=AT1
  -> AS timeout
  -> HTTP client ném exception kèm config chứa form body
  -> logger serialize exception/config
  -> APM thu sự kiện lỗi
  -> Đội vận hành phát hiện AT1 xuất hiện trong log
```

Anyone with log read access **can** grab AT1 and try using it while active. There is no need to understand AT1's contents since it is a **Bearer opaque token**.

### 20.2. Multi-layer remediation

| Layer | Remediation |
|---|---|
| HTTP client | Catch error and map to `AS_TIMEOUT`; do not log config/request/body |
| Application logger | Log only `request_id`, `error_code`, `duration_ms`, route template |
| APM | Block request bodies/introspection `token` and raw exception context |
| AS / token store | Revoke AT1 after confirming exposure, if policy requires |
| RS cache | Invalidate or wait for bounded TTL per revocation SLO |
| Security operations | Restrict log copies, audit who accessed them, monitor for reuse signs |
| QA | Test timeouts and inspect **final records at the collector**, not just stdout |

**Do not fix only by trimming logs in the Axios catch**, because global exception handlers or APM agents can still capture the object when the error is rethrown.

## 21. Real-world scenario 2: business error leaks Authorization header

A `POST /orders` endpoint has already passed authentication. While writing to the database, the service hits a constraint violation:

```typescript
try {
  await orderRepository.save(order);
} catch (error) {
  // SAI: lỗi DB không liên quan token nhưng log cả req.
  logger.error({ error, req });
  throw error;
}
```

Key takeaway: **the original exception need not contain the token**. Attaching `req` to the logger introduced `Authorization` into the leak path.

Fix direction:

```typescript
try {
  await orderRepository.save(order);
} catch (_error) {
  logger.error({
    eventCode: "ORDER_PERSISTENCE_FAILED",
    requestId: verifiedRequestId,
    routeTemplate: "/orders",
    operation: "create_order"
  });
  throw new Error("ORDER_PERSISTENCE_FAILED");
}
```

The new pattern must integrate with the common error handler and handle DB errors appropriately for business logic. **Do not use raw bodies or SQL queries containing sensitive data** as another logging source.

## 22. Real-world scenario 3: refresh flow exception puts RT into mobile crash report

A mobile client holds its RT in secure storage. When the token endpoint returns 503, the code creates an exception:

```text
RefreshFailedException(
    "refresh_token=<RT>; url=https://auth.example.test/oauth2/token"
)
```

The crash reporter sends the exception message to the monitoring service. Secure storage protected the RT on the device, yet **the developer just copied the RT into the message**, bypassing the original protection.

Remediation:

1. Never embed RTs in exceptions/string interpolation.
2. Use error code `REFRESH_TEMPORARILY_UNAVAILABLE`.
3. Disable/exclude capture of request bodies and sensitive local variables.
4. Measure `duration_ms`, token endpoint status, and request ID.
5. Check retry/backoff and lost-response rotation recovery.
6. If a real RT leaked to a service outside the trust boundary, consider revoking the RT family and re-authorizing per policy.

**A secure keystore helps nothing when the application actively prints credentials into exception messages.**

## 23. Real-world scenario 4: debug response leak from introspection

Upon a JSON parse error, an RS returns:

```json
{
  "error": "Unexpected token in introspection response",
  "debug": {
    "request": {
      "token": "<opaque-AT>"
    },
    "response": "<raw-upstream-body>"
  }
}
```

This bug can send the AT and AS metadata to the public client. Responses often pass through reverse proxies/access logs and support tools, increasing replication scope.

Fix by:

- Never attaching raw introspection requests/responses to public errors.
- Returning 503 with a public error code and request ID when AS responses cannot be reliably verified.
- Logging reason `INTROSPECTION_RESPONSE_INVALID` and approved technical status.
- Enforcing response size/schema limits and testing malformed JSON.
- Investigating whether the AS itself sent unexpected secrets or the RS merely reflected the request.

**Public error responses are a data egress point; they must be governed like log sinks.**

## 24. Incident response when tokens enter exceptions or logs

An effective process must **stop new leaks, invalidate old credentials, and verify API blocking**, rather than simply deleting one log entry.

### 24.1. Step 1: validate evidence and avoid further exposure

- Identify the log/exception source, service version, and exposure start/end times.
- Correlate credentials using fingerprints or safe mechanisms; never copy/paste raw tokens into tickets.
- Inventory sinks that received data: stdout, log collectors, APM, traces, crash reporters, DLQ, support exports.
- Restrict access to sensitive events; do not spread copies under the guise of "investigation".
- Prioritize **disabling/protecting the capture source** so new credentials do not continue getting logged.

### 24.2. Step 2: choose revocation scope

| Evidence | Potentially appropriate revocation scope |
|---|---|
| Only one AT logged raw, RT/client secret unexposed | Revoke AT, inspect cache, scope/audience, and log source |
| RT written into crash/error report | Revoke RT family/grant per policy, monitor reuse |
| Client secret in stack/local capture | Disable/rotate client secret, review issued AT/grants |
| DPoP-bound AT leaked without private key | Evaluate sender constraint and revocation policy; do not assume key loss |
| Both AT/RT and private key show signs of exposure | Revoke related tokens/grants, rotate keys/certs, investigate client compromise |
| Exception logs contain tokens of many users | May require bulk revocation by grant/client/epoch, supporting reauthorization |

**Scope must be evidence-based**, avoiding both too narrow (attacker still mints new ATs) and too broad based only on an unverified signal.

### 24.3. Step 3: commit, propagate, and verify

```text
EXPOSURE_CONFIRMED
  -> LOG_SOURCE_CONTAINED
  -> REVOCATION_APPROVED
  -> REVOCATION_COMMITTED_IN_AS
  -> CACHE_INVALIDATION_DISPATCHED
  -> RS_DENIAL_VERIFIED
  -> ROOT_CAUSE_FIXED_AND_TESTED
```

Do not treat `CACHE_INVALIDATION_DISPATCHED` as meaning every consumer has processed the event. An RS/region with remaining positive cache may continue passing the token during TTL; verify with **canary/test credentials** and real API paths per SLO, without spreading raw production credentials during tests.

### 24.4. Step 4: handle already-created log copies

- Identify who had permissions and access history for logs, exports, or tickets.
- Restrict permissions/sharing, apply retention/deletion per policy and system capability.
- Update redaction at source and in collectors.
- Monitor whether old credentials are attempted after revocation.
- Record postmortem and regression tests across all sinks.

**Do not promise that deleting a log entry erases all copies**: logs may have been indexed, replicated, backed up, put into alerts, or downloaded. Therefore **revocation is essential** when real bearer tokens leak.

## 25. Handling revoked credentials and preventing resurrection after restore

An opaque token store may:

- Delete the token record.
- Change `status` to `REVOKED`.
- Store tombstones by fingerprint.
- Use a grant/client **security epoch** to invalidate pre-incident ATs en masse.

If the token store is restored from a backup taken **before revocation**, old tokens may reappear as `ACTIVE` without a durable revocation log/epoch. This is especially dangerous when the incident stemmed from **exception logs that once exposed tokens**.

```text
10:00  Backup: AT1 ACTIVE
10:05  AT1 bị ghi vào exception log
10:07  AS revoke AT1
10:15  Restore backup từ 10:00
10:16  Nếu không có tombstone/epoch, AT1 có nguy cơ ACTIVE trở lại
```

**Recovery must preserve invalidation state**, or lock affected tokens before re-enabling introspection. Never look only at token expiry while ignoring credentials revoked due to incidents.

## 26. Test matrix for preventing token leakage via exceptions

A good test suite does not only exercise happy paths. It must **force system layers to throw errors** and inspect the **final records** sent everywhere readable: API responses, stdout/stderr, application logs, gateway logs, distributed traces, APM, DLQs, crash reporters, and support exports.

| Test case | Input/condition | Expected |
|---|---|---|
| Access token in message | Validator receives invalid test AT | Exception/public error **does not** print raw token |
| Nested `cause` | HTTP client throws error with request config | Logger does not serialize `cause` containing credentials |
| Axios error `config.headers` | RS calls introspection then times out | Does not log RS Basic credential |
| Axios error `config.data` | Introspection body has `token=AT1` | Does not log AT1 via JSON serialization |
| HTTP 401 from introspection | RS caller not authenticated by AS | Classifies integration error, prints no credentials |
| HTTP 429/5xx | AS rate-limited or unavailable | Safe error code/status, no raw request/response logged |
| Malformed introspection JSON | AS returns broken payload | Does not echo raw body/metadata to client/logs |
| Token endpoint `invalid_grant` | RT no longer valid | Does not log RT, client secret, or full request |
| Token endpoint timeout after rotation | AS may have consumed RT1 | Does not infinitely retry RT1; exception carries no RT |
| Header validation failure | `Authorization` has long/malformed value | Logs error code instead of raw header |
| Duplicate Authorization header | Ambiguous HTTP request | RS rejects safely, error handler does not dump request |
| Database error after authentication | Business handler throws exception | Global handler does not log `req.headers.authorization` |
| Global error response | Unhandled internal exception | No raw message/stack/config in response |
| Debug error mode | Controlled development config enabled | Exposes no credentials even when printing stack |
| Logger fallback when collector fails | Switches to stdout/local spool | Safe schema still used |
| APM captureException | Exception with config containing AT/RT | Agent sends no raw credentials |
| Tracing custom attributes | Developer attaches request object to span | Policy test blocks raw headers/bodies |
| Middleware breadcrumb | HTTP call before error contained AT | Breadcrumb contains no token |
| Crash reporter capturing locals | Mobile error during refresh | Does not export RT/private key |
| Failed job / DLQ | OAuth call fails in worker | Job payload/error contains no raw AT/RT |
| Support HAR export | Request `/oauth2/token` | Tokens/secrets redacted before sharing |
| URL query token | Legacy client sends `access_token=...` | Does not record raw query in logs and migrates to header |
| Cross-origin redirect | HTTP client receives 302 | Does not forward credentials to untrusted origin |
| Encoded credential | Test token in URL-encoded form | Scanners and allowlists stop secrets via alternate encodings |
| Mixed-case header | `aUtHoRiZaTiOn` | Logger/redactor handles casing properly |
| Nested JSON secret | `request.config.headers.Authorization` | Does not serialize nested objects |
| Token in array/cause chain | `errors[0].request.body` | Does not log full object graph |
| Long string/line break error | Test credential with log-injection chars | Not logged raw; cannot forge log lines |
| DPoP-bound AT | Only AT leaks, no key | Does not auto-allow Bearer fallback; checks proof |
| DPoP proof in exception | HTTP library throws DPoP request error | Proof is not logged raw |
| mTLS certificate context | TLS error captured | No sensitive private key/certificate material |
| AS introspection active false | Revoked test token | RS rejects; does not expose internal reason |
| RS positive cache after revocation | Active cache still within TTL | Measures lag and invalidation per policy |
| Introspection timeout without cache | RS has no verification result | Fails closed, usually 503, prints no token |
| HMAC token fingerprint | Telemetry needs correlation | Never uses raw token as metric label |
| Store restore from pre-revocation | Old snapshot restored | Revoked token does not resurrect per policy |
| Client credentials secret rotation | Old secret retired | Cannot mint new ATs; exception logs no secret |
| CI pipeline testing | Unit/integration tests with fake tokens | Does not emit fake tokens in test reports/CI logs outside controlled test checks |
| Support ticket | Error report with request ID | Support needs no raw token to investigate |

### 26.1. Test end-to-end, not just asserting logger APIs

A logger may construct a safe event at the source while an **APM agent independently captures request headers** through separate instrumentation. Passing an application logger test does not prove the collector passes.

Suggested workflow:

1. Create **fake tokens with unique markers** and **zero production permissions**.
2. Deliberately trigger an exception at each tested layer.
3. Wait for/collect all test environment outputs: HTTP responses, gateway logs, app logs, traces, APM, crash reports, DLQs.
4. Search for markers verbatim, URL-encoded, and in any system-supported encodings.
5. Verify error codes, request IDs, latencies, and diagnostic trails **remain useful**.
6. If markers leak into any out-of-scope sink, the test fails.

### 26.2. Sentinel testing pseudocode

```typescript
// Dùng chuỗi giả, không dùng OAuth token thật.
const fakeAccessToken = "FAKE_AT_SENTINEL_NOT_A_REAL_SECRET_123";
const fakeRefreshToken = "FAKE_RT_SENTINEL_NOT_A_REAL_SECRET_456";

async function verifyNoTokenLeakage(): Promise<void> {
  await simulateIntrospectionTimeout(fakeAccessToken);
  await simulateRefreshFailure(fakeRefreshToken);

  const sinkPayloads = await readApprovedTestSinkOutputs([
    "public-http-response",
    "app-logs",
    "gateway-logs",
    "trace-collector",
    "apm-events",
    "dlq"
  ]);

  const forbidden = [
    fakeAccessToken,
    fakeRefreshToken,
    encodeURIComponent(fakeAccessToken),
    encodeURIComponent(fakeRefreshToken)
  ];

  for (const payload of sinkPayloads) {
    for (const marker of forbidden) {
      if (payload.includes(marker)) {
        throw new Error("TOKEN_LEAKAGE_TEST_FAILED");
      }
    }
  }
}

// simulateIntrospectionTimeout / readApprovedTestSinkOutputs
// là test harness giả định, cần triển khai trong môi trường thử nghiệm.
```

**Do not treat scanner algorithms or a sentinel test as absolute proof**: a secret can be split, hashed/encoded differently, buffered, attached in a new exception, or written to a log uncollected by tests. This test is **one verification layer** complementing code reviews, telemetry configuration reviews, and threat modeling.

### 26.3. Testing OAuth state distinctions

Besides not leaking tokens, verify behavior remains accurate:

```text
AS response 200 active=false   -> RS deny credential.
AS response 401 to RS          -> RS dependency/caller auth failure.
AS timeout + valid cache      -> follow bounded cache policy.
AS timeout + expired cache    -> RS fail closed, not allow.
AT active + wrong audience    -> deny, even if exception path is safe.
AT active + insufficient scope -> deny, normally 403 when appropriate.
AT revoked                    -> deny within revocation SLO.
```

**Do not "fix" leakage by dropping introspection, dropping scope/audience validation, or allowing tokens when the AS errors.** Logging fixes must preserve, or strengthen, security invariants.

## 27. Operational observability without creating secret copies

Operations teams still need to know which errors are failing users. Use an **error taxonomy** and **correlation** instead of raw tokens.

| Metric / event | Question | Safe data to use |
|---|---|---|
| `introspection_upstream_timeout_count` | How many times did the AS time out? | Service, status, reason code, environment |
| `invalid_access_token_count` | How many tokens did the AS mark inactive? | Route template, trusted issuer ID, error code |
| `auth_caller_unauthorized_count` | Are RS credentials to the AS failing? | RS service ID, deployment version |
| `token_endpoint_invalid_grant_count` | Are many RTs/grants being rejected? | Grant type, client ID per policy, error code |
| `http_client_exception_count` | Which library is causing errors? | Dependency, error family, status |
| `error_payload_redaction_failures` | Did any sink contain sentinels or secret markers? | Count and sink location, without raw secret |
| `apm_sensitive_capture_policy_violations` | Is APM capturing sensitive headers/bodies? | Policy violation ID |
| `exception_to_public_response_leak_count` | Did raw messages/stacks reach clients? | Safe code and affected environment |
| `revocation_to_denial_latency` | How quickly were leaked tokens blocked? | Incident ID, RS/region, latency |
| `refresh_token_reuse_detected` | Is RT replay happening post-incident? | Protected family ID, event code |
| `client_credential_rotation_success` | Was the exposed secret replaced? | Credential version and rollout state |
| `log_access_anomaly` | Was there unusual log querying/exporting after exposure? | Verified identity, audit event |

### 27.1. Never use raw tokens as metric labels

```text
# KHÔNG NÊN
oauth_auth_error{access_token="<opaque-token>",error="timeout"} 1

# ĐÚNG HƯỚNG
oauth_auth_error{component="orders-api",reason="AS_TIMEOUT"} 1
```

Metric labels can be indexed, retained long-term, replicated, and exposed to broader audiences than the main application. **Never use raw AT/RTs, personal emails, or client secrets as labels.**

### 27.2. Traces and logs sharing correlation IDs

A response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"code":"AUTH_SERVICE_UNAVAILABLE","request_id":"req-123"}
```

Corresponding log:

```json
{
  "request_id": "req-123",
  "service": "orders-api",
  "route_template": "/orders/:id",
  "error_code": "AS_TIMEOUT",
  "upstream_service": "authorization-server",
  "duration_ms": 1500
}
```

Support can look up `req-123` to find the dependency/latency/error code **without asking the user to send their token**. Correlation IDs must be validly generated/controlled, free of secrets, and prevent attackers from injecting logs through arbitrary IDs.

## 28. Methodology for reviewing exception paths in architecture

A threat-model review session can follow these questions:

### 28.1. Where does data enter exceptions from?

- Where does the token endpoint receive RTs/client secrets?
- Which objects hold ATs and RS credentials in the introspection client?
- Do any libraries attach request config/response objects to exceptions?
- Does request middleware add `req`, `res`, or user claims to error context?
- Are there debug flags enabling request capture on errors?

### 28.2. Which sinks do exceptions pass through?

- App loggers, global handlers, process uncaught exception handlers?
- Gateways/access logs and service meshes?
- APM/traces, crash reporters, profiling, memory dumps?
- Job queues, DLQs, retry histories?
- HTTP responses, browser toasts, diagnostic bundles, support exports?
- Alert webhooks, emails, chat bots, and tickets?

### 28.3. Who is allowed to read those sinks?

- Which developers/ops/support staff have log read access?
- Do telemetry vendors receive request payloads?
- Do logs have cross-region replication, backups, or overly long retention?
- Is there auditing of who exported data during an incident window?

### 28.4. If a token leaks, can the system block it fast?

- Does the AS revoke opaque ATs?
- Does the RS positive cache have suitable TTL/invalidation policies?
- Do multiple AS instances/regions read stale replicas?
- Could an RT family/secret still mint new tokens?
- Is there a path to issue new credentials after rotation/revocation?
- Are there tests proving the RS rejects tokens post-incident?

These questions tie **token leakage** to **scope, audience, expiration, revocation, caching, and fault tolerance**, rather than treating it solely as a log-formatting issue.

## 29. Common misconceptions

**"Only exception messages are dangerous; stack traces have no tokens."** Not always true. Developers can embed tokens in messages, and wrappers/causes/context/agents can carry requests or locals.

**"Every stack trace definitely contains local variables."** Also false. Many runtimes do not dump locals by default; specific capture mechanisms and library versions must be checked.

**"Opaque tokens have no claims, so logging them is fine."** False. Bearer opaque tokens remain replayable credentials.

**"Using HTTPS is enough; tokens in logs no longer matter."** False. Logs sit behind TLS termination and can have very different read permissions and retention.

**"Removing `Authorization` stops all token leaks."** False. Introspection and refresh often carry tokens in `application/x-www-form-urlencoded` bodies; client SDKs can attach tokens inside configs.

**"Redacting at the log collector is enough."** Insufficient. Raw tokens may have already traversed stdout, agents, transport, local spools, or error responses before reaching the collector.

**"The logger serializes exceptions so it probably masks secrets."** Never assume. Inspect serializers, error structures, and final records through tests.

**"A database 500 error has nothing to do with OAuth and cannot leak access tokens."** False. Handlers logging all of `req` can put Bearer headers into logs on any error.

**"HTTP 401 from introspection means the user's token was revoked."** False. It usually reflects RS caller authentication; inactive tokens are represented by HTTP 200 and `active:false` per RFC 7662.

**"When the AS times out, we can allow the token to avoid 503 errors."** False. Without valid verification results, you must fail closed.

**"Every auth error should return 401 so clients refresh."** False. 403 for missing scope and 503 for AS unavailable must be distinguished to avoid retry/relogin storms.

**"HTTP 200 from the revocation endpoint proves every RS blocked the token."** False. Caches, replicas, and in-flight requests can delay denial.

**"Deleting the log finishes the incident."** Insufficient. Tokens may have been exported/indexed/backed up; revoke credentials and fix leak sources.

**"Since one AT leaked, we must immediately revoke all sessions for all users."** Not by default. Choose blast radius based on evidence; expand if RT/client keys or account compromise are also confirmed.

**"Rotating the client secret automatically invalidates all issued ATs."** Not by default; confirm AS policy and revoke ATs/grants when necessary.

**"DPoP makes tokens in exceptions completely harmless."** Not unconditionally. If private keys/signing capabilities are also compromised, sender constraints may not suffice.

**"BFF/HttpOnly solves all XSS and credential theft."** Incorrect. It reduces direct AT/RT exposure in browsers, yet CSRF, XSS, session, and object authorization remain required.

**"Enabling debug logs for just a few minutes carries no risk."** Even one exception in a short window can carry active credentials; logs may persist longer than tokens and copy across sinks.

**"HMAC fingerprints are safe access tokens to put on any dashboard."** Fingerprints are not raw tokens, yet remain sensitive identifiers capable of linking behavior; restrict permissions and retention policies.

**"One test finding no markers means tokens cannot leak."** Not guaranteed. Encoding variants, untested branches, instrumentation agents, and new products remain.

## 30. Implementation checklist against leakage in exceptions

1. **Inventory credentials**: opaque AT/RTs, client secrets, authorization codes/PKCE verifiers, DPoP keys/proofs, and mTLS private keys.
2. **Map error paths end-to-end** from client → gateway → RS → AS/token store → telemetry.
3. **Forbid embedding credentials into exception messages** via string interpolation or concatenation.
4. **Never serialize error/request/response objects directly**; read only approved technical fields.
5. **Inspect nested `cause`/suppressed errors** before logging Throwables/errors.
6. **Allowlist structured logging**, using error codes/route templates/request IDs/statuses/durations.
7. **Multi-layer defense with redaction**, covering headers, form bodies, JSON, URLs/queries, and custom error context.
8. **Control global error handlers** so raw stacks/messages/configs are never returned to callers.
9. **Configure token endpoints** not to log RTs, client secrets, authorization codes, or verifiers.
10. **Configure introspection clients** not to log bearer ATs in bodies or RS credentials in Authorization headers.
11. **Configure gateways/proxies** not to capture raw Authorization/cookies or DPoP proofs.
12. **Check APM/trace/crash reporters** for capturing request bodies, locals, breadcrumbs, or nested exceptions.
13. **Check queues/DLQs/fallback logs** so AT/RTs are not stored in failed job payloads or errors.
14. **Restrict HAR/support exports**, never asking users to send raw OAuth credentials.
15. **Protect telemetry storage/retention/read permissions** and audit access/exports.
16. **Generate high-entropy opaque tokens with a CSPRNG**, never deriving secrets from IDs/timestamps.
17. **Bound scope/audience/TTL** to reduce impact if an AT is stolen.
18. **Keep RS validating `active`/`aud`/`scope`/`exp`**, token types/sender proofs, and tenant/object permissions.
19. **Do not treat 401 introspection as an inactive token** and do not treat timeouts as active tokens.
20. **Distinguish 401, 403, 503** and OAuth `invalid_grant`/`invalid_client` at appropriate endpoints.
21. **Bound positive caches by `exp`**, with TTL/epoch/invalidation meeting revocation SLOs.
22. **Protect RT rotation/sender constraints** and handle timeout recovery without blind replay.
23. **Maintain revocation workflows for exposed credentials**: AT, RT family, grant, client key, or session based on evidence.
24. **Prevent resurrecting revoked credentials** when restoring backups or re-enabling clients.
25. **Build sentinel tests in safe environments**, injecting exceptions across layers and verifying all sinks.
26. **Track leak metrics without raw tokens** and prove log sources have been fixed.
27. **Maintain an incident runbook** inventorying copies, blocking leak sources, revoking, verifying RS denial, and recovering.
28. **Never replace 500 errors with debug dumps** to troubleshoot production; use request IDs and safe events.

## 31. Conclusion

**Leakage in exceptions** is a dangerous variant of **token leakage** because data flowing along **error paths** is often copied far more broadly than usual: from HTTP client request configs into exceptions, from exceptions into loggers, from loggers into APMs/log collectors, from global error handlers into responses, or from crash reports into support tickets. With **opaque Bearer access tokens**, the absence of claims in the string **does not make it safe to write to logs**. Anyone obtaining a valid string can attempt to reuse the credential, and leaked RTs/client secrets can prolong an incident.

Secure design requires **keeping secrets out of exceptions right at the source**, using **stable error codes and allowlist structured logs**, blocking raw headers/bodies/causes/contexts across all sinks, keeping public error responses minimal, and actually testing timeouts/401s/5xx/malformed responses. When a token leaks, you must **stop the emission source, revoke within proper scope, check introspection/caching, and measure revocation-to-denial at the Resource Server**. Only when both **sensitive data paths** and **usability of old credentials** are controlled has the system truly addressed exception leakage risk.

**Standards References:** RFC 6749 (OAuth 2.0 Authorization Framework and token endpoint); **RFC 6750 (Bearer Token Usage, `Authorization` and `WWW-Authenticate`)**; **RFC 7009 (Token Revocation)**; **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 8693 (OAuth 2.0 Token Exchange); RFC 8705 (mTLS certificate-bound access tokens); RFC 8707 (Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**; RFC 9110 (HTTP Semantics). For specific frameworks and APMs, also consult the official documentation of the **deployed library version**, especially regarding request/response capture and exception serialization.
