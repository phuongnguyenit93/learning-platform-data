# Masking Tokens

**Token masking** is the technique of **obscuring, truncating, or replacing sensitive token values** wherever tokens risk appearing in logs, traces, error messages, metrics, support UIs, screenshots, or exported reports. With **opaque access tokens in OAuth 2.0**, the token string normally contains no readable claims, yet **the string itself remains an authorization-granting credential**. Therefore, "not being able to read the token" **does not mean it is safe to log verbatim**.

The lesson **"Masking Tokens"** belongs to the **Token leakage** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. It distinguishes **masking, redaction, fingerprinting, hashing, encryption, and revocation**; identifies where tokens leak; protects `Authorization` headers, OAuth token endpoints, introspection, caches, metrics, and APMs; establishes safe logging rules, automated tests, and incident response for genuinely exposed tokens. Examples center on a **Resource Server (RS)** verifying opaque tokens via an **Authorization Server (AS)** per **RFC 7662**, while safeguarding scope, audience, expiration, revocation, and fault tolerance.

> **Default rule:** **Never record raw access tokens, refresh tokens, or OAuth credentials into any observability channel.** Prefer **not collecting** them; when a sensitive field cannot be avoided in an intermediate structure, **redact completely before emitting logs**. Show part of a token only for an approved business need when no safer alternative exists. **Masking does not revoke leaked tokens and does not protect tokens still sitting raw in memory, networks, or databases.**

## 1. Why must opaque tokens still be masked?

An opaque token may look like:

```text
opq_7N4xQ...                 # ký hiệu minh họa, không phải credential thật
```

The AS manages the mapping from token to state/metadata: subject, client, scope, audience, expiration, revocation, and sometimes sender binding. When the client calls an API:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

The RS can pass the token to a trusted introspection endpoint for verification:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

**Tokens in both requests are security-sensitive data**, whether in an HTTP header or a form body. If a logger captures the entire request, tokens can be copied to APMs, centralized log stores, alerting systems, or support tickets.

An attacker holding a valid **bearer** access token string with matching audience/scope can try using it at the RS without decoding its contents. When tokens are **sender-constrained** per mTLS/DPoP, the attacker must also satisfy proof; yet **the token value remains sensitive** and requires protection, since keys/proofs can also be compromised.

### Four principles to remember

1. **Opaque does not mean insensitive.**
2. **Masked in the UI does not mean raw tokens are unexposed in APIs/logs.**
3. **Masking only limits display/recording; it does not replace access control or token verification.**
4. **Exposed tokens must be evaluated for revocation**, not just fixing log lines.

## 2. Masking, redaction, fingerprinting, hashing, encryption: how do they differ?

| Technique | Typical output | Primary goal | Recovers original token? |
|---|---|---|---|
| **Full redaction** | `[REDACTED]` | Disclose no value to logs/responses | No from redacted data |
| **Partial masking** | `****…AB7q` | Support limited identification/reconciliation | Not directly, yet leaks part of the value |
| **Truncation** | Keeps only prefix/suffix | Reduce display length | Not directly; still leaks a portion |
| **HMAC token fingerprint** | Key-derived identifier string | Correlation/lookup with lower risk than raw tokens | Not from fingerprint if HMAC is used right |
| **Unkeyed SHA-256 hash** | Token digest | Detect duplicate values | Not directly; vulnerable to guessing if token entropy is low |
| **AEAD encryption** | Ciphertext + nonce/tag/key version | Storage allowing controlled decryption | **Yes**, if holding key/permission |
| **Tokenization** | Alias or handle replacing original data | Separate secrets from consuming systems | Possibly via authorized vault/mapping |
| **Revocation** | Token status set to inactive | Cut off credential validity | Not a value-hiding operation |

**Do not use "already encrypted so safe to log" as a blanket rule.** Ciphertexts can leak sensitive metadata, be decrypted if keys leak, or logs may accidentally record the key/nonce/secret too. For operational logs, **redaction/allowlists are usually better**.

### Redact first or partially mask?

In server logs, tracing, crash dumps, and error telemetry: **redact completely by default**.

In admin UIs that must identify a specific credential: prefer **internal credential IDs/fingerprints**. Only when partial token matching is genuinely required by an approved support workflow, consider showing a short slice with RBAC, auditing, rate limits, and retention. **Keeping the last 4–8 characters is not absolute anonymization**, especially for short tokens, structured formats, or informative prefixes.

## 3. Goals and non-goals of Token Masking

### Goals

- Keep OAuth credentials out of logs, metrics, traces, error reports, and support tools.
- Prevent **capturing entire HTTP requests/responses** from spreading Bearer/Basic headers and token response bodies.
- Support operational correlation **without using original tokens**.
- Reduce leak surface during exceptions, retries, timeouts, or dependency failures.
- Preserve visibility into introspection failures, expired/revoked tokens, scope mismatches, and cache issues.
- Distinguish data accessible to users from data viewable only by operators/security.

### Non-goals

- Masking **does not encrypt transport**: HTTPS/TLS is still required.
- Masking **does not authenticate** callers or prevent use of stolen tokens.
- Masking **does not revoke tokens** at the AS.
- Masking **does not narrow scope/audience** permissions of issued tokens.
- Masking **does not replace** token lifetimes, sender constraints, RBAC, or secret managers.
- Masking **does not automatically delete past token leaks** already written to logs.
- Masking **does not guard against memory dumps, browser extensions, compromised devices, or network captures**.

**Proper design controls the full credential lifecycle**, whereas masking is a layer **reducing exposure risk during observability and operations**.

## 4. Credential types that must be included in policy

| Field name/source | Example context | Protection level |
|---|---|---|
| `access_token` | OAuth token response | Full redaction |
| `refresh_token` | Token endpoint/BFF secure store | Full redaction; prefer no collection |
| `id_token` | OpenID Connect response | Do not log raw JWTs/unnecessary claims |
| `Authorization: Bearer` | Client → RS | Redact value |
| `Authorization: Basic` | RS → introspection; client → AS | Redact entire header or credential |
| `client_secret` | Client credentials/token endpoint | Full redaction |
| `client_assertion` | Private-key JWT client authentication | Full redaction |
| `registration_access_token` | Dynamic client registration management | Full redaction |
| `token` | RFC 7662 introspection, RFC 7009 revocation | Full redaction when a token form value |
| `code` | Authorization code callback | Do not log raw code; short-lived credential |
| `state` | OAuth redirect callback | Do not log raw if used for security CSRF/correlation |
| `code_verifier` | PKCE token request | Full redaction |
| `DPoP` | DPoP proof header | Do not log raw proof; holds cryptographic evidence/context |
| `Cookie` / `Set-Cookie` | Browser/BFF session | Full redaction |
| `X-API-Key` and variants | Auxiliary APIs | Redact |
| `x-client-cert` if holding context | TLS gateway/ingress | Do not log arbitrary certificates/context |

**Not every field named "token" is a credential**, yet **never exclude a sensitive field from policy just because its name differs from `access_token`**. Systems may use aliases like `auth`, `bearer`, `rt`, `credential`, `secret`, or SDK-generated fields.

### Access tokens and refresh tokens differ in impact

**Access tokens** typically have short lifetimes and limited audience/scope. If leaked while active, holders can try using them within granted rights.

**Refresh tokens** are used at the AS to obtain new access tokens, usually live longer, and carry high risk. If a refresh token leaks, the **refresh token family/grant** may need revocation along with reviewing issued access tokens, depending on rotation/sender-constraint policies. Therefore, **never redact only Bearer headers while forgetting `refresh_token` in token responses**.

## 5. Tracing token paths to find leak surfaces

```mermaid
flowchart LR
    C["OAuth client / BFF"] -->|"POST /token"| AS["Authorization Server"]
    AS -->|"AT / RT response"| C
    C -->|"Authorization: Bearer AT"| G["API Gateway"]
    G -->|"Bearer AT"| RS["Resource Server"]
    RS -->|"POST /introspect token=AT"| AS
    AS -->|"active + scope + aud + exp"| RS
    C -.-> L[("Logs / APM / Trace")]
    G -.-> L
    RS -.-> L
    AS -.-> L
    RS -.-> K[("Cache / Retry / Dumps")]
    AS -.-> K
    L --> O["Support / SIEM / Alert"]
```

**The live processing path** (solid lines) must receive raw tokens at authorized components or authentication fails. **The observability path** (dashed lines) should receive only **safe metadata or redacted data**.

### Frequently overlooked spots

1. Reverse proxy access logs containing `$request` or full URLs.
2. HTTP client SDKs with debug enabled: request headers + form bodies.
3. HTTP 401 handlers printing the entire `req` to loggers.
4. Exceptions logging `JSON.stringify(response)` of the token endpoint.
5. Introspection requests `token=...` sent into tracing span attributes.
6. Gateways passing raw authorization headers to monitoring agents.
7. Redis/DB error dumps containing raw cache keys or serialized sessions.
8. Browser consoles, React DevTools, frontend Sentry sending token-bearing state.
9. CI test failures displaying full token responses.
10. Support copying/pasting tokens into tickets, chats, or screenshots.
11. Retry queues/dead-letter queues persisting raw HTTP bodies.
12. Crash reports/process memory snapshots retaining secrets.

**Token masking must apply across multiple layers**, because a logging pipeline can **bypass** the application layer.

## 6. Do not confuse "masking in logs" with "masking on real HTTP requests"

An API still needs the real Bearer token for the RS to verify:

```http
Authorization: Bearer <access-token-that-client-actually-holds>
```

If middleware replaces this value with `[REDACTED]` **before performing authentication**, the RS cannot verify the original token.

**Right pattern:**

```text
incoming_request
  -> read Authorization header trong auth middleware
  -> validate token qua AS/cache tin cậy
  -> build safe audit object riêng
  -> logger receives [REDACTED] hoặc không nhận header
  -> business handler chỉ chạy khi auth/authorization đạt
```

**Wrong pattern:**

```text
request.headers.authorization = "[REDACTED]"
then introspect(request.headers.authorization)
```

Masking must happen at the **recording/display point**, without corrupting credential contents needed along the authentication path. Mutating the original request can also cause race bugs when middleware shares objects.

## 7. Optimal principle: allowlist logging first, scrubbers second

Many teams start with "log the whole request then use regex to strip tokens". That is risky because tokens can appear in new fields, stack traces, or nested strings.

**Preferred architecture:**

1. **Do not log HTTP bodies and headers by default.**
2. Build **structured audit events** containing only approved fields: request ID, route template, status code, outcome category, verified caller/service identity.
3. Use **fallback sanitizers** only for objects that must traverse diagnostics.
4. Place secondary controls at collectors/APMs/SIEMs; **never treat the collector as the sole layer**.
5. Test all log emission points across happy paths and failure paths.

### Why are allowlists better than denylists?

| Strategy | Benefit | Limitation |
|---|---|---|
| **Allowlist**: pick only safe fields | No guessing every new secret name | Requires event design, avoiding under-logging |
| Field-name denylist | Easy on existing structured objects | Misses new names/nested values/unkeyed strings |
| Bearer-pattern regex | Catches some accidentally stringified tokens | Misses varied encodings/formats/line splits |
| Post-processing in SIEM | Protects when sources aren't fixed yet | Secrets already traversed intermediate agents/networks/storage |
| Manual review | Can spot rare cases | Insufficient guarantee at high traffic |

**Never claim regexes guarantee 100% credential masking** across all formats. Pattern-based masking is **defense in depth**, not the sole defense.

## 8. HTTP request headers: redact all sensitive fields

An **unsafe** log:

```text
request_id=req-101 GET /orders/42
Authorization: Bearer <sensitive-opaque-token>
Cookie: __Host-session=<sensitive-session-id>
X-API-Key: <sensitive-api-key>
```

A **better** log:

```json
{
  "request_id": "req-101",
  "method": "GET",
  "route": "/orders/{id}",
  "status_code": 200,
  "auth_result": "validated",
  "duration_ms": 24
}
```

If header names must be logged for diagnostics, **log only header names or boolean presence**:

```json
{
  "request_id": "req-101",
  "bearer_present": true,
  "authorization_header": "[REDACTED]",
  "cookie_header": "[REDACTED]"
}
```

**Do not keep the `Bearer ` prefix plus the first 32 token characters** to "debug". For most logs, knowing header presence and parser outcome suffices—not a single token byte is needed.

### Header names are case-insensitive

HTTP systems must handle names like `Authorization`, `authorization`, `AUTHORIZATION` per HTTP header rules. Sanitizers matching exact uppercase can miss tokens coming from other proxies/frameworks.

Likewise, credentials can sit in `Proxy-Authorization`, `DPoP`, `X-Api-Key`, or custom headers confirmed by security teams. Conduct an actual inventory instead of assuming one fixed name.

## 9. OAuth token endpoint: responses are a major leak source

An AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<refresh-token>",
  "scope": "orders:read"
}
```

**RFC 6749 requires token responses to carry cache-control preventing inappropriate storage.** However, HTTP `Cache-Control: no-store` does not stop SDKs/application loggers from capturing the full body.

**Dangerous log example:**

```typescript
const response = await tokenHttpClient.post("/oauth2/token", form);
logger.debug({ response: response.data }, "token response"); // KHÔNG AN TOÀN
```

**Replace with a safe event:**

```typescript
logger.info({
  event: "oauth_token_issued",
  client_id: authenticatedClientId,
  grant_type: validatedGrantType,
  scopes: approvedScopeNames,
  expires_in_seconds: validatedExpiresIn,
  has_refresh_token: typeof response.data.refresh_token === "string",
  request_id: serverRequestId
});
```

This is an illustrative structure. Even metadata like `client_id`, scopes, and `expires_in` need access controls per data policy and should not be logged unnecessarily.

**Do not log raw `code_verifier`, `authorization_code`, or `client_assertion` of code-exchange requests** to debug `invalid_grant`/`invalid_client` errors.

## 10. Introspection requests: a generic field named `token` is still a credential

In RFC 7662, the token sits in a form-urlencoded body:

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <rs-client-auth-secret>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

There are **two distinct credential types** here:

- `token=...` is the **access token being verified**.
- `Authorization: Basic ...` is the **RS's credential to the AS**.

If introspection logs expose both, an attacker can both try using the token at APIs and abuse the RS's introspection authority.

### Good introspection audit

```json
{
  "event": "oauth.introspection.completed",
  "request_id": "req-c94e",
  "caller_rs": "orders-rs",
  "token_type_hint": "access_token",
  "outcome": "inactive",
  "duration_ms": 8
}
```

When the AS returns `{"active":false}`, do not arbitrarily log `reason:"expired"` if the system lacks evidence of the cause. More granular **internal** classification is fine when authoritative state exists, yet raw tokens are never needed in logs.

### Introspection responses also need minimization

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Though the response has no raw token, it can hold **PII and authorization metadata**. Do not log raw introspection JSON by default. Emit safe events with `active`, caller, latency, and classified errors; avoid storing `sub` and `aud` without operational need.

## 11. Revocation endpoints and logout: do not let security actions create leaks

When a client calls **RFC 7009 Token Revocation**:

```http
POST /oauth2/revoke HTTP/1.1
Authorization: Basic <client-auth-credential>
Content-Type: application/x-www-form-urlencoded

token=<sensitive-refresh-token>&token_type_hint=refresh_token
```

If a logger emits the full request body, **the very act of revoking a suspected leaked credential** creates another token copy in logs.

### Rules

- Before calling revoke: do not log `token`, `refresh_token`, or `Authorization`.
- After calling revoke: log only **outcome**, timing, and authorized client/operation IDs.
- HTTP 200 from the revocation endpoint **does not prove** every RS evicted `active:true` caches.
- If the revocation request times out, do not assume whether the token was revoked; follow safe verification procedures.
- BFF logout must delete/invalidate sessions per policy; **never emit refresh tokens** in logout responses.
- Incident tickets should not hold raw tokens to "prove revocation"; use safe references and audit IDs.

## 12. URLs and query strings: easy leak points into many systems

Tokens in URLs can be copied to **access logs, browser history, reverse proxies, Referer, analytics, monitoring, link previews, and bookmarks**.

**Avoid sending access tokens like:**

```http
GET /orders?access_token=<sensitive-access-token> HTTP/1.1
Host: api.example.com
```

**Prefer:**

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <sensitive-access-token>
```

RFC 6750 describes several Bearer token transport methods, yet the **query parameter method is not recommended** due to disclosure risks and should be avoided when the Authorization header works. That **does not make headers safe to log**.

### Authorization code callbacks

```http
GET /callback?code=<authorization-code>&state=<oauth-state> HTTP/1.1
Host: bff.example.com
```

Though not an access token yet, `code` is a short-lived credential and `state` is data supporting anti-CSRF/correlation. **Do not log raw query strings** of OAuth callbacks.

### Safe route logging

Instead of:

```text
GET /callback?code=<secret>&state=<state> -> 302
```

log:

```json
{
  "method": "GET",
  "route": "/callback",
  "status_code": 302,
  "oauth_flow_result": "authorization_code_received"
}
```

**Do not strip only `access_token=` while missing `token=`, `code=`, `id_token=`, or custom parameters.** For routes with sensitive callbacks, **not logging queries by default** is safer than blacklisting individual parameter names.

## 13. Reducing leaks at reverse proxies, gateways, and WAFs

An application that sanitizes its own logs can still leak at an **upstream layer**.

### Dangerous sources

- Access logs recording the full `request line`, usually containing queries.
- Header logging in debug mode.
- WAFs logging HTTP bodies when rules trigger.
- Gateways logging outbound introspection requests/responses.
- Error pages or audit plugins embedding raw headers in reports.
- TLS termination + sidecar captures creating credential copies.

### Configuration policies to enforce

1. **Do not log Authorization/Cookie/DPoP/client assertions** at ingress/egress.
2. Do not log full URL queries on OAuth routes or sensitive APIs.
3. Log only **method + route template** or a safe normalized endpoint.
4. Configure **body capture off** or redact **before export** at token/introspection/revocation endpoints.
5. Restrict who can enable debug mode in production, with approval TTLs and auditing.
6. Test **success, 4xx, 5xx, timeouts, and WAF-rejected requests**, as failure paths often print more data.
7. Check your actual gateway's config variables; never copy a snippet from another framework and assume masking works.

### Gateway policy pseudocode

```yaml
# Pseudocode cấu hình, KHÔNG phải cú pháp chạy trực tiếp cho một gateway.
logging_policy:
  request:
    include_route_template: true
    include_query_string: false
    include_request_body: false
    header_allowlist: ["x-request-id", "traceparent"]
  response:
    include_body: false
    header_denylist:
      - "set-cookie"
      - "authorization"
  sensitive_routes:
    - "/oauth2/token"
    - "/oauth2/introspect"
    - "/oauth2/revoke"
    - "/callback"
  emergency_debug:
    requires_approval: true
    expires_automatically: true
```

**Header allowlists must be defined by the service/gateway, never recording remaining headers automatically.** `traceparent` and request IDs can also be client-sent inputs; normalize/bound them before logging.

## 14. Application logging: log authentication outcomes, not credentials

An RS needs to know **why a request was rejected**, without needing the raw token.

### Safe 401 example

```json
{
  "event": "api.authentication.failed",
  "request_id": "req-82f6",
  "method": "GET",
  "route": "/orders/{id}",
  "http_status": 401,
  "reason": "verified_inactive",
  "introspection_source": "trusted-as",
  "duration_ms": 17
}
```

### Safe 503 example

```json
{
  "event": "api.authentication.unavailable",
  "request_id": "req-82f7",
  "route": "/orders/{id}",
  "http_status": 503,
  "reason": "introspection_timeout",
  "duration_ms": 1000
}
```

**Distinguish `active:false` from AS timeouts.** When a token cannot be verified, the RS fails closed; logging `expired` or `revoked` without conclusive evidence corrupts operational data.

### Controlled reason taxonomy

```text
missing_bearer
malformed_bearer
verified_inactive
expired_by_trusted_metadata
invalid_audience
insufficient_scope
sender_binding_mismatch
authorization_denied
introspection_timeout
introspection_protocol_error
introspection_caller_auth_error
```

The reason list is **outcome metadata**, not copies of raw exceptions/error bodies. Standardizing result codes lets dashboards investigate without storing tokens.

## 15. JavaScript/TypeScript: allowlist logger example at a Resource Server

The example below uses only **values the server decided are safe to log**. Never pass `req`, `res`, raw introspection responses, or token responses into the logger.

```typescript
type AuthOutcome =
  | "validated"
  | "missing_bearer"
  | "malformed_bearer"
  | "verified_inactive"
  | "invalid_audience"
  | "insufficient_scope"
  | "introspection_timeout"
  | "introspection_protocol_error";

type AuditEvent = {
  requestId: string;
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  routeId: string;           // Server-side route template, không phải raw URL.
  httpStatus: number;
  authOutcome: AuthOutcome;
  durationMs: number;
};

function writeAuthAudit(
  logger: { info: (data: Record<string, unknown>) => void },
  event: AuditEvent,
): void {
  logger.info({
    event: "api.auth.decision",
    request_id: event.requestId.slice(0, 128),
    http_method: event.method,
    route_id: event.routeId,
    http_status: event.httpStatus,
    auth_outcome: event.authOutcome,
    duration_ms: Math.max(0, event.durationMs),
  });
}

// Từ middleware auth thực tế:
// writeAuthAudit(logger, {
//   requestId: generatedServerRequestId,
//   method: "GET",
//   routeId: "/orders/{id}",
//   httpStatus: 401,
//   authOutcome: "verified_inactive",
//   durationMs: 17,
// });
```

**Notable design points:**

- `AuditEvent` **has no token field**.
- `routeId` comes from server-side route definitions, not `req.originalUrl`.
- `authOutcome` is an **enum**, not an arbitrary error.message that could hold a Bearer token.
- `requestId` should be server-generated/validated; a client-controlled request ID can contain arbitrary data.
- Despite TypeScript typing, runtime validation of untrusted data is still required; type checks do not replace input validation.

### Middleware anti-patterns

```typescript
// KHÔNG AN TOÀN:
logger.error({ request: req, response: res, error }, "Auth failed");
logger.info({ headers: req.headers }, "Request");
logger.debug({ token }, "Introspect");    // token là raw bearer.
```

When catching exceptions from OAuth SDKs, some SDKs retain `config.headers.Authorization`, bodies, or token endpoint responses inside the error object. **Do not stringify the whole exception**; emit allowlisted error categories and correlation IDs.

## 16. Structural scrubber when diagnostic objects must be kept

**Allowlisting is the default.** If a framework requires supplying a diagnostic object, a **defense-in-depth scrubber** can be added. It does not replace the "do not log raw requests" policy.

Simple TypeScript example:

```typescript
const SECRET_FIELD_NAMES = new Set([
  "authorization", "proxy-authorization", "cookie", "set-cookie",
  "access_token", "refresh_token", "id_token", "client_secret",
  "client_assertion", "registration_access_token",
  "code_verifier", "code", "state", "token",
  "dpop", "x-api-key", "api_key", "password"
]);

const ALLOWED_DIAGNOSTIC_FIELDS = new Set([
  "request_id", "route_id", "method", "status_code",
  "outcome", "duration_ms", "service"
]);

function scrubDiagnosticObject(
  value: unknown,
  depth = 0,
  visited = new WeakSet<object>(),
): unknown {
  if (depth > 8) return "[OMITTED_DEPTH]";

  if (value === null || typeof value !== "object") {
    // Không giữ chuỗi tự do vì có thể chứa credential không có field name.
    if (typeof value === "string") return "[STRING_OMITTED]";
    return value;
  }

  if (visited.has(value)) return "[CIRCULAR]";
  visited.add(value);

  if (Array.isArray(value)) {
    return value.map((entry) =>
      scrubDiagnosticObject(entry, depth + 1, visited)
    );
  }

  const result: Record<string, unknown> = {};
  for (const [originalKey, item] of Object.entries(value)) {
    const key = originalKey.toLowerCase();
    if (SECRET_FIELD_NAMES.has(key)) {
      result[originalKey] = "[REDACTED]";
    } else if (ALLOWED_DIAGNOSTIC_FIELDS.has(key)) {
      // Giữ kiểu số/boolean, nhưng không ghi giá trị string chưa validate.
      result[originalKey] = scrubDiagnosticObject(
        item, depth + 1, visited
      );
    } else {
      result[originalKey] = "[OMITTED]";
    }
  }
  return result;
}
```

**Intentional strictness:** The example **does not retain free-form strings**, even in allowlisted string fields, because an unvalidated string can still contain tokens. To log method/route/outcome, use the **safe event builder in Section 15**, rather than "loosening" the scrubber to log whole objects.

### Do not confuse field names with field contents

A `message` field can contain the string:

```text
"POST failed; Authorization: Bearer <sensitive-token>"
```

A scrubber checking only key names will **miss tokens inside**. The safe approach is **never logging arbitrary `message`s** or using controlled error codes; regex can be an added layer but does not replace allowlists.

## 17. Regex masking: uses and limitations

A regex rule can mask certain patterns like `Bearer <value>` in already-captured **log text**, yet has many bypasses:

- `authorization` and casing variations.
- Unusual whitespace/tabs/newlines or header folding in legacy systems.
- URL encoding (`%20`, `%3D`), Base64/JSON escaping.
- Tokens inside `token=...` without the word Bearer.
- JWTs differ structurally from opaque tokens; tokens may be random strings with no prefix.
- Secrets split across multiple fields/log lines.
- Tokens containing valid bearer syntax characters outside simple patterns.
- Tokens printed via exception repr/SDK error objects.

**Do not provide a "silver-bullet regex" claiming leaks are eliminated.** In production, prioritize allowlisted structured logs and block raw capture at ingress.

### Defense-in-depth regex example, not fully guaranteed

```typescript
function redactKnownBearerPattern(line: string): string {
  return line.replace(
    /(\bAuthorization\s*:\s*Bearer\s+)[A-Za-z0-9\-._~+/=]+/gi,
    "$1[REDACTED]"
  );
}

redactKnownBearerPattern(
  "Authorization: Bearer example-token"
);
// "Authorization: Bearer [REDACTED]"
```

**Warning:** The function above handles only **one string shape**. It does not replace masking `refresh_token` in JSON, URL encodings, Basic headers, or secrets in other contexts. Never let a logger rely on this function as its sole condition before writing raw requests/responses.

## 18. Support UIs: hide by default, prevent copying credentials

An internal page may need to support: "Which token was just revoked?" Instead of displaying the raw token, use a **token record ID**, fingerprint, or correlation reference.

### Recommended UI

```text
Token record: tok_rec_42f8
Token type: access_token
Issuer: auth.example.com
Client: orders-bff
Status: REVOKED
Expires at: 2026-12-05T11:00:00Z
Access token: [HIDDEN]
Fingerprint reference: fp_34c2...   # định danh vận hành không phải token
```

**Do not confuse record identifiers with raw tokens**; a publicly issued `token_id` that can be used as a bearer token in a separate system still needs masking.

### When is partial masking ever used?

If an approved support workflow must match a token sitting on a customer's device, you can:

- Compare a **fingerprint computed in an authorized system**, without asking customers to paste raw tokens into chat.
- If displaying partially, display only the **minimum character count**, with no "Reveal full token" button on shared pages.
- Enforce RBAC, auditing, and admin session timeouts.
- Avoid allowing unlimited prefix/suffix token searches, which can turn the UI into an oracle.
- Never put token snippets into URLs, notification emails, or analytics.

**Partial masking is a UX/business decision carrying residual risk**, not a default way to make logs safe.

## 19. Correlation with HMAC fingerprints

To answer "which two requests used the same token?" without storing raw tokens, systems can compute an **HMAC fingerprint** at a trusted boundary:

```text
fingerprint = HMAC_SHA256(correlation_key, opaque_token)
```

Then use a **short system-managed reference** instead of the original token. Avoid confusing **truncated fingerprints** with collision-free guarantees.

### Node.js example

```typescript
import { createHmac } from "node:crypto";

function internalTokenFingerprint(
  opaqueToken: string,
  correlationKey: Buffer
): string {
  if (opaqueToken.length === 0 || opaqueToken.length > 8192) {
    throw new Error("Invalid token length");
  }

  if (correlationKey.length < 32) {
    throw new Error("Correlation key policy not satisfied");
  }

  return createHmac("sha256", correlationKey)
    .update(opaqueToken, "utf8")
    .digest("hex");
}
```

This is an internal processing example; **do not generate/log the correlation key**, and 8192 is only an illustrative limit that must match actual token formats. **Never use the fingerprint itself to grant permissions** at the RS unless specified by contract; it is correlation/lookup data.

### Why is HMAC better than printing a few token characters?

- Does not directly disclose token prefix/suffix.
- With a protected key, makes it hard to use public fingerprints to test candidate tokens.
- Enables correlation across events sharing the same key/purpose.

### Yet fingerprints are not completely harmless

- They can allow **linking activities** of the same credential over time.
- Require **domain separation** per purpose/issuer/tenant when designed.
- Require key rotation, usage permissions, and retention.
- Exporting full digests as high-cardinality metric labels can overload monitoring systems.
- If keys leak or token entropy is low, guessing risks must be evaluated.
- Do not unify the AS **lookup HMAC key** and the RS **correlation HMAC key** without assessing authorization and blast radius.

**HMAC fingerprinting is not encryption**; it cannot be decrypted back into the token via a "decryption key".

## 20. Token recoverability: masking must not break the token store

A BFF holds refresh tokens to request new access tokens. Refresh tokens **must be available in usable form** when calling the token endpoint; storing only `[REDACTED]` in the database breaks BFF refreshing.

### Distinguishing data needs

| Need | What to store? | Caution |
|---|---|---|
| AS lookup of opaque reference tokens | HMAC fingerprint or safe index | No raw token needed if design permits |
| BFF needing to send refresh token to AS | Ciphertext decryptable with managed key | Keep plaintext out of uncontrolled logs/backups |
| Ops wanting correlation | Token record ID/HMAC fingerprint | Never use raw tokens as public search keys |
| UI showing created credentials | `[HIDDEN]` or partial policy | Avoid loading raw tokens into frontend unnecessarily |
| Auditing revoked tokens | Token record ID, timestamps, status | Record no raw credentials |
| OAuth client needing to call RS | Raw access token inside authorized component | Transmit over TLS and never log |

**Do not apply scrubbers to operational storage that applications need.** Distinguish **persistent secret storage with encryption and access control** from **diagnostic output that should hold only masked data**.

### Token caches

If an RS caches introspection by raw token, Redis keys can become credential copies in memory dumps/monitors. Consider keyed HMAC fingerprint keys and encryption/ACLs, separating issuer, RS identity, tenant, audience, and policy context. Caches **must not extend token validity**, even with masked keys.

## 21. OpenTelemetry, APM, and distributed tracing

A system might log `Authorization` safely in app loggers yet still leak via **auto-instrumentation** or tracing exporters.

### Risky attributes

- HTTP request/response header capture.
- `url.full`, `http.url`, or similar attributes holding **query strings**.
- Request/response body capture on HTTP spans.
- `exception.message` containing error objects from OAuth SDKs.
- Custom span attributes `access_token`, `token`, `refresh_token`.
- Caller-sent span links/baggage containing arbitrary data.
- Debug exporters writing full payloads on error.

Attribute names **change across semantic conventions and instrumentation versions**, so inspect **actual emitted output** instead of protecting only one static key.

### Rules

1. Do not collect credential fields at the SDK/instrumentation layer.
2. Disable HTTP header/body capture or explicitly allowlist safe fields.
3. Do not emit full request URLs on OAuth callbacks; use routes/templates.
4. Do not place tokens inside trace/span/baggage IDs.
5. Use collector attribute processors as a **final supplemental layer**, never the sole layer.
6. Protect trace viewing permissions, sampling, data retention, and external exporters.
7. Test traces across **HTTP 200, 401, 403, 500, timeouts, retries, and uncaught exceptions**.

### Illustrative collector configuration

```yaml
# Ví dụ mang tính nguyên tắc; key thực tế tùy SDK/phiên bản.
processors:
  attributes/drop_credentials:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: access_token
        action: delete
      - key: refresh_token
        action: delete
      - key: client_secret
        action: delete
```

Do not deploy this snippet and declare "all tokens removed": URLs, error messages, custom attributes, and pre-collector records can still carry credentials. **Emitting no secrets at the source** is the primary boundary.

## 22. Metrics and label cardinality

**Metric labels are not places to store tokens.** A distinct token per request explodes series count with token volume and can expose data via dashboards/exports.

**Wrong:**

```text
oauth_token_validations_total{token="opq_actual_token"} 1
```

**Better:**

```text
oauth_token_validations_total{service="orders-api",result="active"} 1284
oauth_token_validations_total{service="orders-api",result="inactive"} 47
oauth_introspection_errors_total{service="orders-api",reason="timeout"} 6
```

### Keep label cardinality bounded

You may use `service`, internal `issuer_id`, `result`, `http_status`, `grant_type`, and `error_category` if policy permits. Never use raw `sub`, emails, tokens, request IDs, or full HMAC fingerprints as unbounded-cardinality labels.

### Metric definitions must be accurate

- `active:false` **does not mean expired**.
- AS timeout/503 is **unknown**, not an inactive token.
- `403 insufficient_scope` differs from `401 invalid_token`.
- Token revocation SLO must not be inferred from a single HTTP 200 event at the revoke endpoint.

**A safe logging system can still provide full observability** when audits/metrics are defined by verification outcomes rather than raw secrets.

## 23. Exceptions and retries: do not serialize HTTP client objects

When an OAuth SDK encounters an error, an exception can hold:

```text
error.config.headers.Authorization
error.config.data                 # có refresh_token
error.response.data               # có access_token/id_token
error.request.path                # có query
error.stack                       # đôi khi chứa request string
```

**Never log an entire exception object** just because the variable is named `error`.

### Safe error-handling example

```typescript
type DependencyKind =
  | "as_timeout"
  | "as_auth_error"
  | "as_5xx"
  | "as_protocol_error";

function reportAuthDependencyFailure(
  logger: { error: (e: Record<string, unknown>) => void },
  requestId: string,
  kind: DependencyKind,
  elapsedMs: number,
): void {
  logger.error({
    event: "oauth.introspection.unavailable",
    request_id: requestId,
    dependency: "authorization_server",
    failure_kind: kind,
    elapsed_ms: Math.max(0, elapsedMs)
  });
  // Không đưa error, request, headers, URL hoặc response.body vào log.
}
```

### Retry queues

A retry queue storing raw HTTP requests may have to hold Bearer tokens for resending; that is **credential storage**, not a log. If queuing is necessary, apply encryption/TTL/access controls and never export raw payloads to DLQs/dashboards. With refresh token rotation, **retrying after the AS committed can constitute replay**; never retry infinitely with old refresh tokens.

## 24. Frontends, browsers, and mobile applications

**Masking tokens in the UI does not stop JavaScript, extensions, debuggers, or device malware from reading tokens** if tokens sit in runtime memory.

### Leak-prone surfaces

- Browser console: `console.log(session)`.
- Error monitoring: automatically attaching Redux/React state holding `access_token`.
- LocalStorage/SessionStorage holding tokens accessed by XSS.
- Deep links, query fragments, and OAuth callback debugging.
- Screenshots or screen recordings of developer tools.
- Mobile crash reports containing HTTP request headers.
- Push notifications and analytics SDKs capturing URLs/PII.

### BFF architecture

For web apps, a **Backend-for-Frontend (BFF)** can hold access/refresh tokens server-side and issue the browser only an **`HttpOnly` session cookie**, keeping raw OAuth tokens out of JavaScript when the model fits. However:

- Session cookies **remain credentials** requiring redaction.
- The BFF must protect server-side storage, CSRF, XSS, and session lifecycles.
- BFF logs must contain no raw tokens, especially during refresh/logout.
- HTTP responses must not unnecessarily return access/refresh tokens to browsers.
- Never use BFF as an excuse to skip scope/audience/expiry checks at RSs.

**Do not claim BFF eliminates all token leaks.** It relocates storage and risk surfaces; server and dependency controls remain required.

## 25. CI/CD, test snapshots, and environment variables

Secrets can leak **before production runs** via pipelines:

| Source | Common mistake | Mitigation |
|---|---|---|
| CI command tracing | `set -x` printing curl/headers/tokens | Disable command echo when using secrets |
| Integration tests | Snapshotting entire `token response` | Assert field structure, never snapshot raw values |
| Build logs | `printenv` or config dumps | Safe secret injection, redaction |
| Unit test failures | Printing expected/actual tokens | Secret-safe matchers/reporting |
| HTTP mock cassettes | Recording raw `Authorization` and `refresh_token` | Sanitize before saving; use dummy fixtures only |
| Container diagnostics | Dumping process env or requests | Restrict/avoid dumping secrets |
| Support runbooks | Copying raw tokens into issues | Use token references, audit IDs |
| Error artifacts | Saving raw HTTP captures | Encryption, permissions, retention, and reviews |
| Git history | Test fixtures accidentally containing real credentials | Secret scanning, revocation, and cleanup per process |

**Never use production tokens for lessons/demos/tests.** Use placeholders or randomly generated test credentials with short lifespans and ultra-narrow scopes.

### Secret scanner findings do not remove risk

When a scanner flags a committed token, **revoke/rotate affected credentials** first; deleting the token from the current commit does not erase it from Git history, CI artifacts, forks, or caches.

## 26. Mask before sending data to third parties

Organizations may forward logs/traces to SIEMs, APMs, support chatbots, or vendor analytics. When payloads carry credentials, that constitutes **leakage beyond the trust boundary**.

Required workflow:

1. Establish **data classification** for tokens/metadata.
2. Minimize collection at the **emission source**.
3. Apply redaction/allowlists before data enters pipelines.
4. Ensure exporters/collectors do not keep raw copies in **debug buffers/queues**.
5. Configure access rights, retention, encryption, and auditing for vendors.
6. Test practically with **synthetic secret canaries** to verify tokens never appear at destinations.
7. Maintain incident response agreements for log/trace leaks.

**Never show raw tokens to an AI/support tool to diagnose** `invalid_token`/`insufficient_scope` errors. Use sanitized HTTP statuses, trace IDs, callers/issuers, and verified categories.

## 27. A risk-based classification policy

| Data | Default protection level | Example actions |
|---|---|---|
| Raw access token | Secret | Never log; transmit via TLS, revoke if leaked |
| Raw refresh token | Strict secret | Never log; store encrypted/access-controlled, revoke family if needed |
| Raw client secret/private key | Strict secret | Secret manager/HSM; emit no logs |
| Authorization code/PKCE verifier | Short-lived secret | Do not log callbacks/forms |
| Session cookie | Secret | Redact headers and errors |
| `cnf` thumbprint | Security metadata | Disclose strictly as needed, govern correlation |
| `sub`/email | PII/policy-dependent | Minimize and restrict view rights |
| Scope/audience/client_id | Authorization metadata | Selectively loggable internally |
| HMAC fingerprint | Correlation metadata | RBAC/retention; avoid high-cardinality metric labels |
| Request ID/route template/status | Diagnostic metadata | Generally the safer choice |
| `active`/error category | Auth outcome | Log via enums; do not guess causes without evidence |

**Exact classifications depend on organizational policy**; this table offers conservative defaults. Even if a token is mTLS/DPoP-bound, never downgrade raw tokens to "public".

## 28. When partial masking is needed: minimal technical rules

A specialized UI may display **a trailing slice** to aid matching, never on default security logs.

Example function **strictly for authorized UIs**:

```typescript
function tokenSuffixForAuthorizedUi(
  rawToken: string,
  visibleSuffixLength = 4
): string {
  if (!Number.isInteger(visibleSuffixLength) ||
      visibleSuffixLength < 1 || visibleSuffixLength > 4) {
    throw new Error("Invalid suffix length");
  }

  // Token ngắn không được để lộ gần hết giá trị.
  if (rawToken.length < 32) return "[HIDDEN]";

  return "[HIDDEN]..." + rawToken.slice(-visibleSuffixLength);
}
```

**Limitations of the example:** It **does not** prove UI/user authorization to view tokens, protect runtime tokens, ensure suffixes carry no meaning, or replace RBAC/audits. Invoke only after verifying permissions. For high-risk credentials, prefer **not showing even the suffix**.

### Do not allow routine full reveal

A "show token" button on general operations pages increases risks from screen recordings, copy/paste, browser extensions, and insider misuse. If a process truly requires revealing a new secret **once**, use a dedicated secret-issuance flow with strong auth and zero logging.

## 29. Automated testing: ensuring logs contain no raw tokens

**Testing with synthetic canaries** detects unmasked log emission paths:

```text
ACCESS_TEST_CANARY = "test_access_token_canary_0123456789"
REFRESH_TEST_CANARY = "test_refresh_token_canary_9876543210"
CLIENT_SECRET_CANARY = "test_client_secret_canary_5555555555"
```

Use these strings strictly in **test environments**, never real credentials. Send them through simulated requests/responses across logged layers, then search collected logs/traces to prove **none appear**.

### TypeScript test example

```typescript
test("audit event never includes bearer token", () => {
  const captured: unknown[] = [];
  const fakeLogger = {
    info: (obj: Record<string, unknown>) => captured.push(obj),
  };

  const secret = "test_access_token_canary_0123456789";
  const event = {
    requestId: "req-test",
    method: "GET" as const,
    routeId: "/orders/{id}",
    httpStatus: 401,
    authOutcome: "verified_inactive" as const,
    durationMs: 12,
  };

  // Middleware test dùng secret ở đường xác minh,
  // không đưa secret vào hàm audit allowlist.
  writeAuthAudit(fakeLogger, event);
  const serialized = JSON.stringify(captured);

  expect(serialized).not.toContain(secret);
  expect(serialized).not.toContain("Authorization");
  expect(serialized).not.toContain("refresh_token");
});
```

**Testing the logging helper alone is insufficient:** run end-to-end tests inspecting gateways, SDKs, collectors, error middleware, tracing, and CI artifacts. Another logger might still receive raw requests.

### Properties to verify

- All published logs/traces **contain zero canary strings** in any common representation.
- No `Authorization`, `Cookie`, `access_token`, or `refresh_token` fields hold plaintext.
- Audit data retains necessary request IDs, statuses, and outcome categories.
- When sanitizers fail, the system **does not fall back to logging raw objects**.
- Unit tests cover circular objects, nested arrays, mixed-case field names, unicode/escaped values, and parse errors.

## 30. Token Masking Test Matrix — 64 cases

| # | Scenario | Expected |
|---:|---|---|
| 1 | RS request contains `Authorization: Bearer T` | Logs contain no T |
| 2 | Lowercase `authorization` header | Logs contain no T |
| 3 | Uppercase `AUTHORIZATION` header | Logs contain no T |
| 4 | Request contains `Authorization: Basic credential` | Logs contain no credential |
| 5 | HTTP request has `Cookie` | Logs contain no session ID |
| 6 | HTTP response has `Set-Cookie` | Logs contain no session ID |
| 7 | Token endpoint returns `access_token` | Response logger fully masks |
| 8 | Token endpoint returns `refresh_token` | Response logger fully masks |
| 9 | Token endpoint returns `id_token` | Logs no raw JWT |
| 10 | Client sends `client_secret` | Does not write secret-bearing body |
| 11 | Client sends `code_verifier` | Does not write raw verifier |
| 12 | OAuth callback has `code` in query | Logs route only, never query |
| 13 | Callback has `state` | Does not log state if sensitive |
| 14 | Introspection request has `token=AT` | Does not log AT |
| 15 | Introspection uses RS Basic auth | Does not log RS credential |
| 16 | Introspection response has `sub`/PII | Logs only allowed metadata |
| 17 | Revocation request has `token=RT` | Does not log RT |
| 18 | Revocation timeout exception | Does not log raw request body |
| 19 | AS returns `invalid_grant` | Audit enum, no token logged |
| 20 | AS returns `invalid_client` | Does not log client secret |
| 21 | RS returns 401 `invalid_token` | Logs request ID and category, no raw token |
| 22 | RS returns 403 `insufficient_scope` | Logs no token, distinguishes permission |
| 23 | RS returns 503 due to AS timeout | Does not stringify HTTP client error object |
| 24 | HTTP client auto-debug enabled | Token capture disabled/masked |
| 25 | Reverse proxy logs raw `$request` containing query | Config audited to avoid leaks |
| 26 | WAF logs form body when blocking request | Credentials masked before export |
| 27 | Gateway logs headers on 5xx | Authorization/Cookie have no plaintext |
| 28 | Token in URL query `access_token` | Does not log query and rejects that transport |
| 29 | Token in query `token` | Does not log query |
| 30 | Bearer token in error.message | Does not write arbitrary messages |
| 31 | Token inside nested `response.config` | Does not stringify raw objects |
| 32 | Token inside array in diagnostic payload | Scrubber/allowlist prevents leak |
| 33 | Secret field with varied letter casing | Policy handles correctly |
| 34 | Secret field with internal alias `rt` | Documented/tested alias |
| 35 | URL-encoded token string | Logs contain no encoded secret |
| 36 | JSON-escaped token | Logs contain no escaped copy |
| 37 | Bearer string split across log fields | Does not log unverified inputs |
| 38 | Token entering OpenTelemetry span attributes | Emits no raw tokens |
| 39 | Token inside `url.full`/`http.url` | Route/span logs no query |
| 40 | Token inside tracing baggage | Neither propagated nor logged |
| 41 | Collector deletes header yet body stays raw | Test catches insufficient policy |
| 42 | Debug exporter prints full spans | Contains zero raw tokens |
| 43 | Token attached as metric label | Test fails |
| 44 | HMAC fingerprint on high-cardinality metric label | Policy test detects |
| 45 | Positive cache key uses raw token and gets dumped | Test detects secret storage |
| 46 | Cache uses keyed, contextual fingerprint | No raw token exposure, no cross-issuer |
| 47 | BFF refresh token encrypted in store | Does not confuse ciphertext with plaintext logs |
| 48 | BFF refresh token logged during decrypt | Test fails |
| 49 | Browser `console.log` of session with token | Lint/security test detects |
| 50 | Frontend error monitoring sends app state | Excludes tokens |
| 51 | Mobile crash report contains Authorization | Safe capture/filtering |
| 52 | CI enables command trace when using client secret | Prints no secret |
| 53 | Test snapshot contains token endpoint response | Snapshot masks secrets |
| 54 | HTTP cassette records request headers | Sanitized before saving |
| 55 | Exception stack contains callback URL with `code` | Emits no raw callback URL |
| 56 | Support ticket has token pasted by staff | Workflow blocks/deletes, revokes if needed |
| 57 | UI displays masked suffix on short token | Returns `[HIDDEN]` completely |
| 58 | Staff UI without RBAC requests token reveal | Denied |
| 59 | Token logged before collector redacts | Test catches agent/upstream leak |
| 60 | AS token revoked while RS cache `active:true` | Measures revocation SLO separately; masking does not handle |
| 61 | Sender-constrained token copied without proof | RS rejects; still mask token in logs |
| 62 | AS timeout, RS has no unexpired cache | Fails closed, never treats masking as auth |
| 63 | HMAC correlation key rotated | Fingerprints/key versions handled per policy |
| 64 | Raw token found in long-retained logs | Incident playbook triggers revocation and cleanup |

### Minimum negative cases before release

**Must be executed practically** with test tokens:

- Token endpoint issues **access + refresh tokens** and hits 500/timeout.
- RS introspection hits 401 (wrong caller credential), 503, and malformed JSON.
- OAuth callback carries `code` and `state`.
- Gateway/WAF blocks requests carrying Bearer tokens.
- APM has exception capture enabled.
- API hits a business error after authenticating the token.
- BFF refreshes token and writes session.
- CI job captures requests/responses into test artifacts.

**Nowhere may canary tokens remain in logs/traces/artifacts.** Do not just run unit tests on one regex.

## 31. Incident response: real token discovered exposed in logs

Suppose operations finds the log aggregator contains real access tokens from Orders API request headers.

### Step 1 — Stop further dissemination

1. Turn off the **raw header/body capture** path causing the leak, within scope of control.
2. Restrict access to affected logs, APM, exports, and dashboards.
3. Never copy the token into tickets/chats/incident channels to explain the bug.
4. Identify whether pipelines still hold copies at gateways, log agents, SIEMs, archives, backups, or vendors.
5. If leaked in CI, stop pipelines from printing secrets and inspect artifacts/caches.

### Step 2 — Assess impact

1. Identify credential type: access token, refresh token, client secret, session, assertion, or authorization code.
2. Identify potential exposure window and users/apps with log read permissions.
3. For access tokens, assess `exp`, scope, audience, issuer, sender constraint, and replay signs.
4. For refresh tokens, assess grant, family rotation/reuse detection, and subsequently issued tokens.
5. For RS introspection credentials, assess whether attackers could use the endpoint as a token oracle.
6. Check whether PII/introspection metadata was logged alongside.

### Step 3 — Revoke the right targets

- **Access tokens:** invoke revocation/policy at AS per RFC 7009 or appropriate measures; verify introspection `active:false` if authorized.
- **Refresh tokens:** revoke refresh tokens or families/grants per policy; note issued access tokens may remain active without cascading.
- **Client secrets/private keys:** rotate/invalidate credentials and investigate issued tokens/grants.
- **Session cookies:** invalidate sessions at the BFF, not just clearing browser cookies.
- **Sender-constrained tokens:** if only the token leaked while the private key stays safe, replay risk is lower; still assess per security policy.

**Masking is not a revocation method.** A token logged earlier remains usable until it expires or is invalidated.

### Step 4 — Delete or restrict copies

Log data may sit in **immutable storage, backups, replicas, legal holds, or vendor exports**. Proper retention/deletion policies are needed, documenting wherever immediate deletion is impossible. **Never claim "the token was completely deleted" without verifying full scope.**

### Step 5 — Verify vulnerability closure

- Re-test with fresh canaries across ingress→AS/RS→APM→SIEM.
- Confirm logs/traces contain zero raw tokens across all failure paths.
- Verify revocation propagation/cache TTL and AS/RS audits.
- Review log viewing limits, retention, and on-call/support access.
- Add test rules/alerts into CI and incident runbooks.

## 32. Leaked tokens: risk varies by context

| Exposed credential | What can an attacker do? | Common response |
|---|---|---|
| **Bearer access token** | Call RS within scope/aud/exp limits if still active | Revoke/expire, verify RS cache, investigate replay |
| **mTLS-bound access token** | Usable only with proof from matching cert/key | Assess private key status; revoke if needed |
| **DPoP-bound access token** | Needs proof key, method/URI/replay checks | Assess key, revoke/reauth per risk |
| **Refresh token** | Mint new access tokens while grant/client binding holds | Revoke family/grant and inspect related tokens |
| **Client secret** | Impersonate confidential client at AS if knowing client identity and available grants | Rotate/disable, audit token issuance |
| **RS introspection credential** | Query token metadata within RS permissions, potential DoS | Rotate/disable, verify token-level ACLs and audits |
| **Session cookie** | Session hijacking while valid | Revoke session, assess CSRF/XSS |
| **Authorization code/PKCE verifier** | Can participate in code exchange within grant window if other conditions hold | Stop callback leak, review grant and session |

**Never assume an expired access token means all log leak risks vanished:** logs may still hold refresh tokens, client secrets, PII, or other credentials and sensitive operational data.

## 33. STRIDE threat model for token masking

| STRIDE | Risk | Mitigation |
|---|---|---|
| **Spoofing** | Attackers use log-leaked tokens to impersonate callers | Source redaction + revocation + sender binding |
| **Tampering** | Attackers alter diagnostic events to hide leaks | Audit integrity, RBAC, SIEM controls |
| **Repudiation** | Cannot prove who enabled debug logging | Change approval and operator auditing |
| **Information disclosure** | HTTP body logs contain tokens/PII | Allowlists, fallback scrubbers, no-body capture |
| **Denial of service** | HMAC fingerprinting every invalid token overloads CPU | Token length bounds, rate limits, bounded work |
| **Elevation of privilege** | RS introspection credential leaks, attacker queries unauthorized metadata | Caller authentication + token-level authorization |
| **Information disclosure** | Support dashboard has a reveal-credential button | Hidden by default, use token record IDs/RBAC |
| **Tampering/EoP** | Buggy logger mutates raw Authorization header before auth middleware reads it | Separate audit copies from original requests, integration tests |

### Trust boundaries

**Access path:** Client → RS → AS: uses real credentials over TLS channels and verification mechanisms.

**Operations path:** App/Gateway/AS → Log Agent → Collector → SIEM/APM/Support: uses **minimized data**, never raw tokens.

**Storage path:** Token store/BFF session store: uses **appropriate access controls and encryption**, rather than writing `[REDACTED]` to source data hoping the app keeps running.

## 34. Token Masking implementation checklist

### Design and policy

- [ ] Inventoried access tokens, refresh tokens, ID tokens, client secrets, assertions, authorization codes, PKCE verifiers, cookies, and RS introspection credentials.
- [ ] Policy **forbids writing raw credentials** across all services, gateways, AS, RS, and vendors.
- [ ] Prefer allowlist structured logging; scrubbers/regex are fallback layers only.
- [ ] Distinguished masking/redaction/fingerprinting/encryption/revocation and each operation's purpose.
- [ ] Do not equate opaque tokens with harmless data.
- [ ] Do not use UI partial masking as proof tokens are protected.
- [ ] Classified PII and metadata such as `sub`, scope, audience, `cnf`.

### OAuth and HTTP

- [ ] Never log `Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, or client assertions.
- [ ] Never log raw token request/response bodies from token, introspection, or revocation endpoints.
- [ ] Never log `code`/`state`/`code_verifier` in callbacks/token requests.
- [ ] Avoid Bearer tokens in URL queries whenever possible; never log raw queries on OAuth routes.
- [ ] Token endpoint responses include `Cache-Control: no-store` and appropriate caching policies.
- [ ] Sanitizers do not mutate original HTTP requests before auth/introspection.
- [ ] RS still verifies `active`, issuer, audience, scope, exp, sender binding, and ACLs.
- [ ] AS timeouts do not fail open; masking never replaces auth.

### Observability and storage

- [ ] Gateway/WAF access/error/debug logs tested with canaries.
- [ ] HTTP SDKs, APM, OpenTelemetry instrumentation/collectors/exporters hold zero raw tokens.
- [ ] Never log raw exception/request/response/config objects.
- [ ] Metrics use bounded-cardinality labels, never full tokens/fingerprints as labels.
- [ ] Correlation uses request IDs/token record IDs/HMAC fingerprints when genuinely needed.
- [ ] Cache keys contain no dumpable raw bearer tokens; token stores are protected per purpose.
- [ ] KMS/secret managers protect keys; never log keys, plaintext tokens, or decryption results.
- [ ] Support tickets, screenshots, dashboards, and CI artifacts receive no raw tokens.
- [ ] Retention/backups/exports audited across secondary pipelines too.

### Testing and operations

- [ ] Positive/negative tests across 401, 403, 5xx, timeouts, retries, and callbacks.
- [ ] Tests cover field-name case variants, nested objects, aliases, encoded values, and error stacks.
- [ ] Synthetic non-production canaries test for leaks in logs/APM/SIEM.
- [ ] Zero canaries in pipeline output; if found, release is blocked per policy.
- [ ] Token-like secret detection/credential leak alerts exist with controlled false positives.
- [ ] On leaks, playbooks distinguish access/refresh/RS credentials and execute proper revoke/rotate.
- [ ] Known copies in immutable logs/backups/vendors tracked; never claim deletion unverified.
- [ ] Each pipeline has owners, review responsibilities, and audited emergency debug procedures.

## 35. Self-check questions

**1. An opaque token has no readable payload. Can the raw string be logged?**

No. It can still be a bearer credential used to call APIs. Not being self-descriptive does not lower security requirements for raw tokens.

**2. How does full redaction differ from partial masking?**

Redaction strips the entire credential value from logs/responses. Partial masking still exposes some characters; it should be an authorized UI exception, not a server log default.

**3. Why shouldn't HTTP middleware masking modify the `Authorization` header of the original request?**

Because the RS still needs the real value to introspect/verify. Mask only in **copies meant for auditing**, without altering credentials on the authentication path.

**4. The token endpoint returns `Cache-Control: no-store`. Is that enough to protect tokens from loggers?**

No. Cache directives do not forbid application loggers/HTTP debug SDKs from capturing bodies. Avoid logging raw responses and test gateway/APM layers too.

**5. Why can introspection expose two credentials simultaneously?**

Because the form body holds the access token under inspection, while the `Authorization` header may carry the RS's own credential calling the AS.

**6. Can one Bearer regex protect every token?**

No. Tokens also appear in JSON bodies, URL queries, Basic headers, cookies, escaped text, traces, and custom fields. Allowlist structured logging is the better default.

**7. Is a SHA-256 hash of an access token the same as encrypting the token?**

No. Hashing/HMAC is a one-way derivation; encryption can be decrypted with a key. HMAC fingerprints aid correlation and cut raw token exposure, yet do not replace token revocation.

**8. Why do HMAC fingerprints also need RBAC/retention?**

Fingerprints can link multiple events for the same token, creating sensitive correlation data. Key rotation/usage permissions also need governance.

**9. Does a UI showing `****AB7q` guarantee attackers cannot learn the token?**

No. That is only partial UI hiding. If browsers/APIs still receive raw tokens in responses, or logs recorded raw tokens, UI masking does not stop leaks.

**10. A token leaked in logs and was later deleted from the dashboard. Is the incident resolved?**

No. Check whether the token is still valid, revoke/rotate appropriately, inventory log/APM/backup/vendor copies, and block continued leakage paths.

**11. The AS returns `active:false`, yet the RS logs reason `expired`. Is that accurate?**

Not based solely on that response. `active:false` could mean revoked, nonexistent token, or insufficient permission to introspect. Audits must reflect verified facts.

**12. Can mTLS-bound tokens skip masking because attackers need the private key?**

No. They remain sensitive secrets; private keys can be compromised. Sender constraints reduce replay risk when only the token leaks, without authorizing raw token logging.

**13. Why shouldn't tokens or long fingerprints be put into metric labels?**

Because tokens are sensitive credentials and every unique value raises cardinality, potentially overloading metric systems and creating correlation/leak channels.

**14. A BFF needs to use refresh tokens to call the AS. Can it store only `[REDACTED]` in the BFF database?**

No. The BFF must recover the real refresh token from protected secret storage to use it. Redaction applies to logs/UIs; persistent secret storage needs encryption and proper permissions.

**15. If the RS cannot reach the AS, does masking tokens allow permitting the request?**

No. Masking proves nothing about token activity. The RS must fail closed absent valid verification data and classify dependency errors.

## Takeaway

**Token masking is a leak-prevention control during OAuth 2.0 observability and operations, not an authentication or revocation mechanism.** With opaque access tokens, the token string can become actual access rights if copied. Therefore, **never write raw `Authorization` headers, `access_token`, `refresh_token`, introspection `token`, client secrets, cookies, or OAuth callback codes** into logs/traces/metrics/support artifacts. Follow **no collection → allowlisted structured events → full redaction → fallback scrubbers**, using partial masking only with clear business justification.

**HMAC fingerprints** help correlation/lookup without injecting raw tokens into observability systems, though keys and retention still need protection. **Encryption** serves recoverable data; **redaction** serves outputs needing no secrets; **revocation** cuts validity when credentials leak. In all cases, RSs still check **introspection `active`, issuer, audience, scope, expiration, sender constraints, and ACLs**. When the AS fails, never use masking as an excuse to fail open. **Going from leak detection to blocking tokens and governing all secondary copies is a distinct incident response process requiring verification.**

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
