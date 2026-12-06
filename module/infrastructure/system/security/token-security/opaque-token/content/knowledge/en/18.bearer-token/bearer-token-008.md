# Tokens in Logs

Within the **Bearer token** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, this lesson explains why **access tokens appearing in logs** are a security risk, common leak points from OAuth clients to the Authorization Server (AS), API Gateway, and Resource Server (RS), and how to design logging, tracing, monitoring, and incident response to **avoid leaking credentials**.

The module uses **opaque access tokens** in OAuth 2.0 as the primary context: the RS receives the token, verifies via **RFC 7662 introspection**, then checks **active, issuer, audience, scope, lifetime, revocation**, and resource permissions. Because opaque tokens contain no human-readable claims, some people mistakenly think logging opaque strings is safer than JWTs. The truth is the opposite: **an active opaque string is still a credential**; anyone obtaining it can attempt to use it at the API if the token is Bearer.

**Learning objectives:**

1. Identify how access/refresh tokens get written into logs, traces, metrics, APM, and support systems.
2. Explain **Bearer token leakage** per RFC 6750 and why opaque tokens must not be logged.
3. Design **allowlist logging**, redaction, and event correlation mechanisms without storing raw tokens.
4. Distinguish useful audit information from sensitive data in token endpoints and introspection responses.
5. Establish procedures for detection, containment, revocation, and investigation when tokens have entered logs.
6. Test systems to prevent regression, including at proxies, middleware, and third-party telemetry.

## 1. Why Are "Tokens in Logs" a Serious Incident?

A **bearer access token** is a credential with the property that **anyone possessing the token string can present it to request access**, within validity limits and API policy. With pure bearer tokens, no proof of possessing an additional cryptographic key bound to the token is required.

Example of an Inventory Worker application calling Reports API:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
```

**If a logger saves the raw `Authorization` header value**, anyone with log read access can possess the same access token as the client. Access logs are typically replicated to far more places than the primary authentication system: object storage, dashboards, APM, SIEM, analytics systems, support emails, or third parties.

### Opaqueness Does Not Reduce Credential Sensitivity

An opaque access token may be a random string like:

```text
<OPAQUE_ACCESS_TOKEN_REDACTED>
```

It does not directly expose `sub`, `scope`, or `aud` like a JWT, yet can still be verified by the AS as active. **Not being able to read a token does not mean the token cannot be used**.

Consequences when an attacker holds a valid token depend on:

- Whether the token has **expired or been revoked**.
- Which **issuer and audience** can accept the token.
- Which **scopes** were granted; whether that endpoint permits read, modify, or delete operations.
- Whether the token holder has permissions on the **specific tenant and object**.
- Whether the token has a **sender constraint** such as mTLS/DPoP or is a pure bearer.
- Whether the Resource Server performs **introspection and authorization** per policy.

Therefore, **token leakage in logs should be treated as potential credential exposure**, not merely a cosmetic observability bug.

## 2. Where Can Tokens Enter Logs?

An OAuth request passes through many layers. Logs at **any** layer can contain sensitive data if full request/response logging is enabled.

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer access token"| GW["CDN / Gateway / Proxy"]
    GW --> RS["Resource Server"]
    RS -->|"Introspection request"| AS["Authorization Server"]
    AS --> TS[("Token / Grant Store")]
    GW -.-> OBS[("Log / Trace / APM / SIEM")]
    RS -.-> OBS
    AS -.-> OBS
    C -.-> OBS
    OBS --> ADM["Người hoặc hệ thống đọc log"]
```

The diagram shows that observability systems are a **separate security plane**: data permitted to cross a business connection is not permitted to be copied into logs.

### Matrix of Common Leak Points

| Component | Data easily mislogged | Reason |
| --- | --- | --- |
| OAuth client HTTP library | `Authorization: Bearer T` | Wire logging or request debugging enabled |
| OAuth token endpoint | `access_token`, `refresh_token` in response | Logging entire response JSON |
| Authorization endpoint/callback | Authorization code, `state`, or sensitive parameters | Logging full URL and query string |
| Reverse proxy / ingress | Authorization, Cookie, URL, and request body | Overly broad access log config |
| API Gateway / WAF | Headers, body, blocked request records | Capturing requests for attack detection |
| Resource Server middleware | `req.headers`, `req.rawHeaders`, `request` | Logging "everything" during debugging |
| Application exceptions | HTTP client objects or request configs | Stacktraces including headers and body |
| AS introspection endpoint | Form parameter `token` | Logging raw request bodies |
| AS revocation endpoint | Form parameter `token` | Logging raw request bodies or error context |
| Distributed tracing | `http.request.header.authorization` or full URL | Auto-instrumentation depending on config |
| APM / error reporting SDK | Request snapshots, bodies, breadcrumbs | Automatically shipping data to external SaaS |
| Metrics | Raw token as label | Extreme cardinality and credential leakage |
| Message queue / dead-letter queue | Payloads containing tokens for downstream calls | Serializing entire events/errors |
| Health/debug endpoints | Configuration or HTTP request history | Diagnostic endpoints exposing secrets |
| CI/CD and integration tests | Tokens in command lines, fixture output | Pipeline debugging, shell echo |
| Support tickets / chat / screenshots | HAR, cURL commands, Developer Tools images | Copying for support requests |
| Browser console / frontend telemetry | Access tokens from memory/local state | Console, browser extensions, frontend loggers |
| Database / Redis monitoring | Raw tokens used as cache keys | Keys appearing in dashboards, slow logs, backups |

**Never assume a system redacts by default.** Every component, plugin, and version can have different defaults; verify through testing.

## 3. Which Channels Do Bearer Tokens Commonly Travel Through?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** describes how clients present bearer tokens, with the common and preferred method being the **Authorization header**.

### 3.1. Authorization Header

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Risk: loggers recording raw `Authorization`, or frameworks serializing the entire header map. Logging only over HTTPS **does not make tokens safe in logs**: TLS protects transit, not copies sitting in logging stores.

### 3.2. Query Parameters Containing Tokens

RFC 6750 describes URI query parameter `access_token` yet **discourages this method** due to numerous leak points. Bad example:

```http
GET /v1/reports?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: reports.example.test
```

Tokens in URLs easily appear in:

- Web server and CDN access logs.
- Browser history, bookmarks, or screenshots.
- URL analysis tools, reverse proxy logs, or support systems.
- Cases where URLs propagate via links or intermediaries.

**Do not put bearer tokens in URLs just because Base64url strings are "URL-safe."** Character compatibility is completely different from credential protection policy.

### 3.3. Form-Encoded Request Body

RFC 6750 also describes the `application/x-www-form-urlencoded` request body form under specific conditions. Yet bodies can be captured by HTTP debugging, WAFs, or error reporting, so **do not choose this method when the Authorization header is suitable**.

Outside OAuth resource requests, several OAuth endpoints **require or commonly use form bodies**:

- Token endpoint with `client_secret`, `code`, or `code_verifier` in corresponding flows.
- Introspection endpoint with parameter `token` per RFC 7662.
- Revocation endpoint with parameter `token` per RFC 7009.

Do not enable "log all form bodies" merely because bodies lack an Authorization header.

### 3.4. Cookies and Other Authentication Methods

An application may use session cookies alongside bearer tokens. Session cookies, `Set-Cookie`, CSRF tokens, or client assertions also require dedicated logging policies. **Redacting only `Bearer` strings is insufficient** if requests contain credentials in other fields.

## 4. Trust Boundaries of Logging Systems

An application may protect tokens in transit with HTTPS yet scatter tokens while debugging:

```mermaid
flowchart TD
    C["Client giữ access token"] -->|"HTTPS"| RS["Resource Server"]
    RS -->|"Chỉ metadata an toàn"| SAFE["Structured logger có allowlist"]
    RS -.-> BAD["Raw request / token / headers"]
    BAD -.-> COL["Telemetry collector"]
    COL -.-> SIEM[("Centralized logs / SIEM")]
    SIEM -.-> V["Operator / vendor / attacker có quyền đọc"]
    SAFE --> COL
```

**Log stores are a trust boundary.** People permitted to read logs do not necessarily have permission to use APIs or access token stores. If raw tokens exist there, log read access can inadvertently become credential theft access.

### Propagation Surface

A log event can be processed multiple times:

```text
Ứng dụng
  -> stdout / local file
  -> node log agent
  -> collector
  -> message queue
  -> indexing/search engine
  -> dashboards, alert, export, archive
  -> backup, disaster recovery
```

Removing a token from a dashboard **does not prove** the token vanished from queues, archives, backups, or third-party logs. The most effective defense is **never putting secrets into events at the source**.

## 5. Core Policy: Never Log Raw Tokens

A secure logging policy should establish the principle:

> **No raw bearer/opaque access tokens, refresh tokens, authorization codes, client secrets, or private keys in logs, traces, metrics, exceptions, support bundles, or audit payloads.**

### Which Fields May Be Logged?

Start with an **allowlist** containing information needed to monitor APIs without reconstructing credentials:

| Field | Example | Note |
| --- | --- | --- |
| `event` | `oauth.resource_access` | Predefined event type |
| `request_id` | `req-731` | Should be generated/verified by trusted infrastructure |
| `http.method` | `GET` | Contains no token |
| `http.route` | `/v1/orders/{id}` | Use route template, not raw URL |
| `http.status_code` | `403` | Useful for operations |
| `auth.decision` | `denied` | Strictly one of the permitted enums |
| `auth.reason` | `insufficient_scope` | Attach no token |
| `auth.source` | `introspection_cache` | Verified decision source |
| `duration_ms` | `28` | Contains no credential |
| `issuer_id` | `auth-primary` | Internal policy ID, not client-asserted URL |
| `client_id` | `inventory-worker-prod` | Log only when privacy contract allows |
| `required_scope` | `reports:read` | Endpoint policy, not raw token |
| `tenant_ref` | `tenant-A` | May be sensitive; consider encryption/minimization |

**Client IDs, user IDs, tenants, and IPs may still be data requiring protection.** "Not a token" does not automatically mean "log without limit." Purpose, viewing permissions, retention, and privacy rules are needed.

### Fields to Forbid by Default

```text
authorization
proxy-authorization
cookie
set-cookie
access_token
refresh_token
id_token
client_secret
client_assertion
code
code_verifier
token
dpop
private_key
request_body_raw
response_body_raw
full_url_with_query
entire_http_request
entire_http_response
```

This list is a **policy suggestion**, not an exhaustive list for every application. Generic names like `token` or `code` may appear in other contexts; redactors need to understand **JSON paths, HTTP fields, endpoints, and payload types** to avoid missing secrets or over-redacting data.

## 6. Redaction vs. Allowlist: Which Design Should Come First?

### 6.1. Allowlists Are Safer Than Log-All-Then-Redact

An unsafe pattern:

```typescript
// SAI: dễ làm lộ Authorization header, Cookie và URL/query.
logger.debug({ headers: req.headers, body: req.body, url: req.originalUrl });
```

A safer pattern:

```typescript
// Gợi ý: chỉ ghi các giá trị đã được định nghĩa trong schema log.
logger.info({
  event: "orders.read",
  request_id: trustedRequestId,
  method: "GET",
  route: "/v1/orders/{id}",
  status_code: 403,
  auth_decision: "denied",
  auth_reason: "object_policy_denied"
});
```

**Do not pass `req`, `res`, `error.config`, or `httpClientRequest` into loggers** hoping a redactor will find and strip every secret. Deep objects can hold headers in multiple places, parsed streams, retry requests, or copies of credentials.

### 6.2. Redaction at Source and at Collector

Apply defense-in-depth:

1. **Application** builds structured logs strictly from an allowlist, containing no secrets.
2. **API Gateway/Ingress** does not log authentication headers, bodies, or sensitive queries.
3. **Collector/APM** configures deny/redact for any remaining sensitive fields before exporting data.
4. **Storage/BI/Support** enforces access permissions, retention, and export controls.

Collector redaction is a **second safety net**, not a license for applications to emit raw tokens and "wait for stripping."

### 6.3. Why Regex Alone Is Not Enough

A regex searching for `Bearer [A-Za-z0-9_-]+` can miss:

- Tokens containing `+`, `/`, `=`, `.`, or `~` valid under Bearer syntax.
- Headers written `bearer` or normalized differently.
- JSON escaping, URL encoding, form encoding, or Base64/serialization.
- Tokens logged **without the Bearer prefix**, such as `access_token` in responses.
- Tokens in multiline/malformed headers causing parser failures.
- Tokens split across multiple fragments by log formatters.

Regex remains useful for **secondary leak detection**, yet **structured filtering by field and context** should take priority.

### 6.4. Redaction Must Not Alter Business Requests

Systems must **strip credentials from log records**, never delete the `Authorization` header on requests before authentication middleware consumes it. Accidentally mutating live requests can cause the RS to reject valid tokens or create hard-to-diagnose bugs.

## 7. Structured Logging Design Example at a Resource Server

Suppose Reports API uses Bearer auth middleware, calls introspection on cache misses, then enforces policy.

A safe log data model:

```typescript
type AccessAudit = {
  requestId: string;
  method: "GET" | "POST" | "PATCH" | "DELETE";
  routeTemplate: string; // Ví dụ "/v1/reports/{id}"
  statusCode: number;
  decision: "allowed" | "denied" | "unavailable";
  reason:
    | "ok"
    | "missing_credential"
    | "inactive_token"
    | "invalid_audience"
    | "insufficient_scope"
    | "object_policy_denied"
    | "introspection_unavailable";
  durationMs: number;
};

function logAccessAudit(
  logger: { info(value: Record<string, unknown>): void },
  e: AccessAudit
): void {
  logger.info({
    event: "oauth.resource_access",
    request_id: e.requestId,
    http_method: e.method,
    http_route: e.routeTemplate,
    status_code: e.statusCode,
    auth_decision: e.decision,
    auth_reason: e.reason,
    duration_ms: e.durationMs
  });
}
```

**Usage:** call `logAccessAudit` with normalized data from the router/auth middleware instead of passing the entire request object. When adding fields, review whether credentials or PII could sneak in.

### Route Templates Instead of Raw URLs

Example request:

```http
GET /v1/reports/123?access_token=<SENSITIVE_VALUE> HTTP/1.1
Host: reports.example.test
```

Do not log:

```text
request_url = /v1/reports/123?access_token=<SENSITIVE_VALUE>
```

Instead log:

```json
{
  "http_method": "GET",
  "http_route": "/v1/reports/{id}",
  "status_code": 401,
  "auth_reason": "missing_credential"
}
```

Here URL/query is request data that may carry tokens sent erroneously by clients. Even when the API **rejects query tokens**, writing raw queries to logs remains a risk.

**Note:** the route template must come from the configured router, not built from raw input URL strings. Some frameworks record `req.originalUrl` or `req.path`, which may hold sensitive data in path segments even without queries.

### Request IDs Also Need a Trust Policy

If a client sends header `X-Request-ID`, do not blindly trust arbitrary contents/lengths in logs. Systems should generate internal IDs or validate format, bound length, and sanitize safely to prevent log injection or disguised tokens.

## 8. Error Handling, Exceptions, and HTTP Client Debugging

In many projects, tokens leak not from the main access log, but from the **error logger**.

Unsafe example:

```typescript
try {
  await callReportsApi(accessToken);
} catch (err) {
  logger.error({ err, accessToken }, "call failed"); // KHÔNG NÊN
}
```

Problem: the HTTP library's `err` object may contain `config.headers.Authorization`, `request`, `response`, or body. Simply omitting the `accessToken` variable might not eliminate tokens nested inside the error tree.

Safer approach:

```typescript
try {
  await callReportsApi(accessToken);
} catch (err) {
  logger.error({
    event: "reports.upstream_call_failed",
    upstream: "reports-api",
    error_class: classifyErrorSafely(err),
    request_id: trustedRequestId,
    retryable: isRetryableError(err)
  });
  throw new Error("Upstream request failed");
}
```

Both classification helpers here are **application functions that must use allowlists**, never returning raw `err.message` or `err.stack` if they can contain sensitive URLs, headers, or bodies.

### Debug Mode Only in Development Environments?

Development environments can still:

- Use real developer or staging tokens with broad privileges.
- Sync logs to a cloud service.
- Be screenshotted or pasted into issue trackers.
- Persist longer than expected via terminal recordings or CI.

Thus, **there is no exception for "debug mode allows logging bearer tokens."** When inspecting request shapes, use synthetic token placeholders or non-valid test fixtures.

## 9. Authorization Server: Token Endpoint Responses Are Secrets

The AS issues access tokens via the OAuth token endpoint. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read",
  "refresh_token": "<REFRESH_TOKEN>"
}
```

`Cache-Control: no-store` on HTTP responses tells compliant caches not to store responses per standard, yet **does not stop loggers or APM from recording raw bodies**.

**Neither access tokens nor refresh tokens may be logged.** Refresh tokens can have longer lifetimes and mint new access tokens, so leakage consequences are often even more severe.

### What to Log Instead of Token Responses?

An audit event can record:

```json
{
  "event": "oauth.token_issued",
  "request_id": "req-842",
  "client_id": "inventory-worker-prod",
  "grant_type": "client_credentials",
  "audience_ref": "reports-api",
  "scope_profile": "reports-read-only",
  "lifetime_seconds": 900,
  "issued": true
}
```

These fields are **selective examples**, not a mandatory OAuth schema. Never log raw tokens, refresh tokens, client secrets, authorization codes, `code_verifier`, or client assertions.

If auditing issuance/revocation timestamps of **a specific token** is needed, use a protected internal token record ID or a non-credential token correlation ID. Never output internal lookup secrets or use the raw token as an ID.

## 10. Introspection and Revocation: Bodies Easily Carry Raw Tokens

With opaque tokens, the RS commonly calls `POST /oauth2/introspect` per **RFC 7662**.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

There are **two secrets to protect** in the same request:

- The opaque access token in parameter `token`.
- The RS credential used to authenticate to the AS, in the header or dedicated client auth mechanism.

If logging of raw form bodies and headers is turned on at the AS, both the **introspected token** and the **RS credential** can leak into logs.

### Token Introspection Responses Also Contain Sensitive Metadata

Example:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "sub": "user-123",
  "username": "user@example.test",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

The response **contains no raw bearer token** in this sample, yet `sub`, `username`, `client_id`, and scope can still be sensitive data. Avoid logging entire introspection responses; record only truly necessary and permitted fields.

If the AS returns:

```json
{"active": false}
```

log a **reason enum** such as `token_inactive` if appropriate, rather than logging the raw token to investigate "which token was inactive."

### The Revocation Endpoint Also Carries Credentials

RFC 7009 defines token revocation requests with a `token` parameter. Do not log form bodies when clients send tokens for revocation. A revocation event should reference a **safe ID** and processing status, never exposing the revoked credential value.

**Never use a token that leaked into logs as test data for another product**; copying it to "reproduce a bug" expands where the token is exposed.

## 11. Correlation Without Logging Raw Tokens: Safe Token Fingerprints

Sometimes operations teams need to know **whether multiple requests used the same token**, e.g., during a spike of `401`s or evaluating introspection caches. The first question remains: **is correlating by token truly necessary?** If request IDs, internal grant IDs, or controlled client IDs suffice, prefer those.

When a fingerprint is genuinely needed, use an **HMAC with a dedicated secret key**, never the raw bearer token itself or an unkeyed public SHA-256 as a default monitoring label.

### 11.1. Why Is HMAC Useful?

Given raw token `T` and a secret key `K` managed exclusively by the system:

```text
token_tag = truncate(hex(HMAC_SHA256(K, domain_separator || T)))
```

Repeated occurrences of a token produce the same `token_tag` (within the same context/key), enabling event correlation. Someone who only reads logs **lacks the raw token** and lacks the HMAC key to compute tags for arbitrary candidate values.

This is a **risk-reduction** technique, not an absolute anonymity guarantee. Fingerprints can become **linking identifiers** across requests; privacy and storage controls remain necessary.

### 11.2. TypeScript Example

```typescript
import { createHmac } from "node:crypto";

// secret được cấp từ secret manager hoặc hệ thống quản lý khóa.
// Không hardcode khóa trong source code, log hoặc container image.
function fingerprintAccessToken(
  rawToken: string,
  secret: Buffer
): string {
  if (secret.length < 32) {
    throw new Error("Diagnostic HMAC key must be at least 32 bytes");
  }

  const fullTag = createHmac("sha256", secret)
    .update("oauth-access-token-log-v1:", "utf8")
    .update(rawToken, "utf8")
    .digest("hex");

  // Minh họa 96 bit đầu của HMAC; cân nhắc va chạm theo tải thực tế.
  return fullTag.slice(0, 24);
}
```

**Design warnings:**

- The function accepts only tokens **already present in the auth pipeline**, rather than discovering/harvesting tokens from arbitrary requests.
- The HMAC secret must be separate from JWT signing keys, client secrets, and token lookup HMAC keys to limit usage domains.
- Truncated values have non-zero collision probability; choose fingerprint length based on scale and purpose.
- When rotating keys, the same token yields a different tag; if historical correlation is needed, plan rotation/epochs explicitly.
- **Never put fingerprints into high-cardinality metric labels** merely because they are not raw tokens.
- If token-level correlation is not strictly required, **do not generate or store fingerprints**.

### 11.3. Is a Plain Hash Enough?

For tokens generated by a high-entropy CSPRNG, SHA-256 of the token is hard to reverse by brute force. However, **HMAC is usually preferable** because it prevents creating a publicly verifiable identifier for tokens provided by other parties and helps scope correlation domains.

In particular, **do not equate** access tokens with all other credentials: some values have low entropy or predictability; unkeyed hashes can be brute-forced. If correlation is desired, build a dedicated HMAC-based mechanism with strict access control and clear purpose.

## 12. Tokens in Logs: Differences Between Opaque and JWT

| Characteristic | Opaque access token | JWT access token |
| --- | --- | --- |
| Can claims be read directly from the string? | No contract for RS to read | JWT payload can usually be decoded, though untrusted before verification |
| If logged, can it be reused? | **Yes**, if active and meets policy | **Yes**, if valid and a bearer token |
| If leaked, does it expose readable metadata? | Usually less since it is a reference token | Can expose subject, scope, tenant, or other claims |
| How RS verifies validity | Usually via AS introspection | Usually signature and claims verification, optionally with state checks |
| Early revocation | AS updates token state; RS sees via cache/replica lag | May need denylist, short TTL, or extra state checks |
| Should raw token be logged? | **No** | **No** |

Opaque tokens can reduce the amount of claims exposed compared to JWTs if someone accidentally copies the string. Yet **the credential value still enables replay attacks** if it is Bearer and still valid.

### Do Sender-Constrained Tokens Make Logging Tokens Safe?

**No.** If a token uses mTLS certificate binding or DPoP under an appropriate profile, someone holding only the token string normally cannot use it at the RS without the matching proof/certificate. This **reduces the impact of leaking the token string alone**, yet:

- Logs may inadvertently also contain DPoP proofs, session info, or other sensitive artifacts.
- Sender constraints must be enforced properly by the RS; misconfiguration can nullify benefits.
- Tokens and metadata remain data needing protection.
- Credentials can still leak elsewhere together with keys/proofs.

**Never use sender constraints as an excuse to log raw access tokens.**

## 13. The Resource Server Must Still Check Permissions If a Token Is Copied

Log protection is only one layer of defense. The RS must be designed so that if a token leaks, blast radius remains constrained by:

1. **Trusted issuer/AS:** never introspect tokens at client-supplied endpoints.
2. **`active=true`:** token is genuinely confirmed active by the AS via introspection or unexpired cache.
3. **Audience:** token is intended for the exact RS; never accept Billing tokens at Orders.
4. **Scope:** allow only operations granted by the AS.
5. **Expiry/revocation:** reject expired/revoked tokens per trusted evidence.
6. **Object-level/tenant authorization:** a token issued to read order A does not grant reading all orders.
7. **Sender binding if present:** check certificates or DPoP proofs appropriately.

Suppose a token with `aud=reports-api` and `scope=reports:read` leaks. If an attacker tries calling `DELETE /v1/orders/123`, Orders API must reject it because audience and scope do not match. This is **defense in depth**, not a justification for leaving tokens in logs.

## 14. Leaks Caused by Tracing, Metrics, and Third-Party Telemetry

Distributed tracing and APM provide visibility into distributed systems, yet can collect excessive data.

### 14.1. Trace Attributes

Record:

```json
{
  "http.request.method": "GET",
  "http.route": "/v1/reports/{id}",
  "http.response.status_code": 401,
  "auth.result": "invalid_token",
  "upstream.service": "authorization-server"
}
```

Avoid attributes like:

```text
http.request.header.authorization = "Bearer <ACCESS_TOKEN>"
url.full = "https://reports.example.test/?access_token=<ACCESS_TOKEN>"
http.request.body = "token=<OPAQUE_ACCESS_TOKEN>"
exception.message = "Request failed with Authorization: Bearer <ACCESS_TOKEN>"
```

These lines are **examples of errors with credentials masked**, not values that should appear in traces.

When using auto-instrumentation, inspect **attribute names and capture configuration** of the actual library. Do not assume "OpenTelemetry/APM always hides Authorization automatically" across all runtimes/plugins.

### 14.2. Metric Labels and Cardinality

Do not create:

```text
requests_total{access_token="<ACCESS_TOKEN>"} 1
```

Tokens typically differ across clients or sessions, causing label values to grow rapidly; the result is both **credential leakage** and **cardinality explosion**.

Use instead:

```text
api_auth_decisions_total{route="/v1/reports/{id}",decision="denied",reason="invalid_token"} 1
```

Labels must come from controlled value sets (route templates, reason enums), never directly from requests or unbounded token metadata.

### 14.3. Third-Party APM and Data Residency

When telemetry is shipped to external services:

- Verify whether the vendor collects headers, bodies, queries, or exception objects.
- Apply filtering before data leaves the trust boundary.
- Control dashboard viewing permissions, exports, retention, and storage regions.
- Test error capture, retries, screenshots/HAR, and troubleshooting modes too.

Sending tokens to third parties via APM does not turn tokens into "merely operational info." They can become exposed credentials outside the organization's control.

## 15. Incident Response Procedure When Tokens Enter Logs

Suppose an application is found to have logged `Authorization: Bearer <ACCESS_TOKEN>` into centralized logging. Systems must **respond as to credential exposure**, not merely patch the logger.

### 15.1. Step 1 — Confirm and Contain, Without Replicating the Secret

- Use authorized search/reporting tools to determine **timeframe**, services, and versions causing the leak.
- Avoid pasting raw tokens into tickets, chat, emails, screenshots, or new investigation files.
- Identify every system that received the data: stdout, agents, collectors, SIEM, archives, APM, vendors.
- Identify whether it is an access token, refresh token, client secret, code, DPoP proof, or other credential; each has different consequences.
- Immediately restrict read/export permissions on affected data per incident response procedures.

### 15.2. Step 2 — Stop the Source

Disable or fix logging of raw headers/bodies, configure gateway/APM redaction, remove unsafe debug statements, enforce source allowlists.

**Simply hiding a dashboard is not enough** if collectors are still harvesting raw tokens.

### 15.3. Step 3 — Revoke and Mitigate Impact

For exposed bearer access tokens:

- Determine whether the token may still be active via secure administrative mechanisms, without copying raw tokens widely.
- **Revoke the access token** per AS policy/RFC 7009 or authorized administrative mechanism.
- If refresh tokens, client credentials, or grants may also be exposed, **rotate/revoke** each affected credential according to real scope.
- Restrict access to affected endpoints/tenants; temporarily suspend high-risk features or clients if needed.
- Account for introspection cache invalidation and actual RS TTLs to shrink the continued-acceptance window.

**Revoking a refresh token does not guarantee already-issued access tokens are automatically revoked**, unless the AS has a corresponding cascade policy. Verify the AS's actual behavior and impact.

### 15.4. Step 4 — Handle Log Copies and Investigate

- Apply deletion/redaction or access restriction procedures for logs, archives, backups, exports, and support bundles where feasible.
- Contact observability system owners or third parties if data was exported externally.
- Retain **minimized/redacted** evidence per investigation and compliance requirements; avoid spreading secrets further.
- Look for anomalous access after the leak time by request ID, issuer/client ID, and permitted audit data.
- Record the exact revocation timestamp and lag until RSs stopped accepting the token.

**Deleting logs does not revoke tokens. Revoking tokens does not automatically delete log copies.** Both tasks must be handled separately.

### 15.5. Step 5 — Post-Mortem and Regression Testing

After remediation:

1. Add anti-secret-logging tests at the exact offending code path.
2. Audit proxy, collector, and APM configurations.
3. Check log-level settings that could be re-enabled during future incidents.
4. Update retention/access policies for sensitive logs.
5. Run revocation/rotation drills and verify stale cache windows.

## 16. End-to-End Scenario: Reports API Accidentally Logs Tokens

**Context:** Inventory Worker uses Client Credentials Grant to obtain an opaque access token from the AS. The token has audience `reports-api`, scope `reports:read`, TTL 15 minutes. Reports API uses introspection and caches `active:true` results for up to 20 seconds.

### 16.1. How Did the Bug Start?

A developer enabled debug logging in HTTP middleware:

```typescript
// SAI: request object có thể chứa Authorization.
logger.debug({ request: req }, "incoming request");
```

In production, the logger serializes headers and ships logs to centralized logging. A record might contain:

```json
{
  "message": "incoming request",
  "method": "GET",
  "path": "/v1/reports/inventory",
  "headers": {
    "authorization": "Bearer <OPAQUE_ACCESS_TOKEN>"
  }
}
```

The token in the example has been replaced with a placeholder; the flaw here is **designing to log entire requests**, not token length or encoding.

### 16.2. Why Is It Dangerous?

1. Worker sends token to RS over HTTPS — transit is protected.
2. RS accidentally copies token into logs.
3. More people or systems have log read access than permission to call Reports API.
4. Any party holding the token can attempt to present it to Reports API while it remains valid.
5. RS has introspection and audience/scope/object policies, so it might reject some requests, **yet the leaked token remains a problem**.

### 16.3. Fixing the Code

Replace raw request logging with an allowlist event:

```typescript
logger.info({
  event: "reports.request_completed",
  request_id: trustedRequestId,
  route: "/v1/reports/inventory",
  method: "GET",
  status_code: 200,
  auth_result: "allowed",
  duration_ms: 18
});
```

Simultaneously, operations:

- Disables raw request logging on all Reports API instances.
- Identifies all log sinks that received the token.
- Revokes the exposed credential per AS policy; evaluates related tokens.
- Verifies the RS stops accepting the token after revocation/invalidation/TTL.
- Audits clients and the AS to ensure token responses/introspection requests are not logged either.

### 16.4. Takeaway from This Case

**You cannot dismiss the risk by saying "the token is randomly encoded so nobody understands it."** The bearer token value itself is the capability to request access. Copies of tokens must be controlled anywhere data is collected.

## 17. Automated Testing to Detect Tokens in Logs

A testing strategy must cover **all telemetry sources**, not just the application's own logger.

### 17.1. Use Dummy Tokens with Dedicated Markers

In tests, create a **synthetic token not issued by a real AS**, e.g.:

```text
TEST_BEARER_SECRET_SHOULD_NOT_APPEAR_IN_LOGS
```

This is a test marker, never used as a real bearer credential. Send the marker through the relevant code paths, then search captured logs **strictly within the test environment**.

If tests need to exercise an **active** token flow, use a mock AS or tokens valid only in an isolated test system; never use production tokens.

### 17.2. Layers to Test

| Scenario | Expectation |
| --- | --- |
| `Authorization: Bearer <TEST_TOKEN>` traverses RS | Token does not appear in app logs |
| Request with multiple Authorization headers | RS rejects per policy; logger does not record raw headers |
| Token in `access_token` query even though API disallows it | Query is stripped/masked from logs and traces |
| Introspection request with `token` in form body | AS and RS HTTP client logs contain no raw token |
| Token endpoint response with `access_token` and `refresh_token` | Response body not written to app/APM logs |
| Revocation request with `token` parameter | Body not logged |
| Client secret in RS Basic header during introspection | Authorization header not logged |
| HTTP client throws exception with bearer header | Error logger does not serialize request config |
| API returns `401 invalid_token` | Log contains only reason enum, no credential |
| API returns `403 insufficient_scope` | Does not log token; may log required scope per policy |
| APM enables header capture | Authorization header excluded/redacted |
| Distributed trace collects `url.full` | Sensitive-query URLs not exported |
| Gateway/WAF blocks a malformed request | WAF event contains no raw token |
| Token logged during HTTP client retry | No copy in retry/exception loggers |
| Token exported from browser devtools as HAR | Support process requires redaction before sharing |
| Cache key uses raw token | No credential-shaped keys appear |
| Metrics have token or fingerprint labels | Validation/tests reject high-cardinality labels |
| Temporarily enabling DEBUG log level | Secrets still do not appear |
| Token revoked | API rejects after defined cache policy bound |
| AS timeout, introspection cache expired | RS does not grant access automatically |

### 17.3. Example Checking Log Output in Tests

```typescript
// Pseudocode. Capture mọi output của logger/collector TEST.
const marker = "TEST_BEARER_SECRET_SHOULD_NOT_APPEAR_IN_LOGS";

// Test HTTP request chứa marker; server sẽ từ chối token không hợp lệ.
await sendTestRequest({
  headers: { Authorization: "Bearer " + marker }
});

const logs = getCapturedTestLogs();

// Tìm toàn bộ log/trace payload test ở dạng được ghi thật.
if (logs.includes(marker)) {
  throw new Error("Credential leaked into telemetry");
}
```

**Limitation:** this test detects exact-string markers, not automatically tokens that were encoded, split, or logged only at an intermediary outside the capture scope. Combine **schema reviews**, staging tests of ingress/collectors, and collector export inspection to increase coverage.

### 17.4. Do Not Turn Secret Scanners into a New Leak Source

When running secret scanning on logs:

- Do not print detected raw token strings into reports or consoles.
- Output only secret type, source, restricted-access location, and safe correlation ID.
- Do not ship raw sensitive logs to unapproved third parties.
- Distinguish live active credentials from test placeholders, yet always handle safely when uncertain.

## 18. Logging Policy and Log Store Access Permissions

Preventing token logging requires coordinating technical controls with governance processes.

### 18.1. Least Privilege Principle for Logs

Not everyone permitted to debug backends needs to read all telemetry containing user identities or token metadata. Apply:

- Role-based access control for logs, traces, dashboards, and exports.
- Separation of development, staging, and production environments.
- Auditing of reads/exports of sensitive data.
- Purpose-bound retention, limiting how long data is kept.
- Encryption in transit/at rest and key management.
- Incident procedures, legal holds, and lawful data deletion.

**Encrypting logs does not replace avoiding logging tokens.** Anyone authorized to decrypt logs or the telemetry provider could still read credential copies.

### 18.2. Layer-by-Layer Configuration Policy

| Layer | Recommended design |
|---|---|
| Client HTTP | Never log credential-bearing request/response bodies; never enable wire logging with real tokens |
| Gateway | Use route templates, status, latency; never log Authorization/Cookie/secret queries |
| RS | Structured allowlist; never serialize entire HTTP request/error objects |
| AS token endpoint | Audit token issuance with safe IDs/metadata; never log access/refresh tokens |
| AS introspection | Log decision and latency; never log `token` or caller secrets |
| Telemetry collector | Redact by field before export; restrict destinations |
| APM/traces | Allowlist header/body capture; never store `url.full` containing tokens |
| SIEM/log store | RBAC, retention, audit/export controls, and incident workflow |
| Support process | HAR/cURL/screenshots must be redacted; never paste raw tokens into tickets |

### 18.3. A Compliant Log Event

```json
{
  "event": "oauth.resource_access",
  "request_id": "req-849",
  "service": "reports-api",
  "route": "GET /v1/reports/{id}",
  "status_code": 403,
  "auth_decision": "denied",
  "auth_reason": "object_policy_denied",
  "introspection_source": "cache",
  "duration_ms": 25
}
```

This event suffices to know **a request was denied at the data authorization layer**, without giving log readers a credential to try using.

## 19. Common Design Mistakes

| Mistake | Why dangerous | Remediation |
| --- | --- | --- |
| Logging every request when `DEBUG=true` | Authorization, Cookies, and query tokens get copied | Allowlist independent of log level |
| Redacting only strings starting with `Bearer` | Misses token endpoint/introspection bodies | Redact by field and schema |
| Logging `req.headers` to debug 401s | Records raw Authorization | Log only reason enum and request ID |
| Logging HTTP client error objects | May contain request config/headers | Classify errors and log safe fields |
| Logging full token responses | Leaks access/refresh tokens | Audit with internal metadata/IDs |
| Logging full introspection responses | Leaks user, client, and scope data | Minimize and mask PII |
| Putting tokens in URLs because "URL-safe" | Leaks via access logs/history | Use Bearer headers over TLS |
| Using raw tokens as visible Redis/cache keys | Leaks via monitoring/backups | Use HMAC key derivation |
| Using SHA-256 of tokens in metric labels | Broad linking and high cardinality | Use enum/route labels; fingerprint only when needed |
| Letting APM collect headers in production | Credentials leave trust boundary | Configure field filtering before export |
| Deleting only dashboards on leak discovery | Queues/archives/backups still hold tokens | Full incident response and revocation |
| Revoking refresh token assuming access tokens end | Access tokens may stay active | Check cascade policy, revoke affected tokens |
| Thinking opaque tokens have no data so logging is fine | Bearer is still a credential | Protect opaque tokens as secrets |
| Thinking mTLS/DPoP makes logging tokens safe | Metadata/proofs may leak and misconfig exists | Never log raw tokens even with sender constraints |
| Skipping introspection on AS timeout | Fail open | Unexpired cache or temporary service error |
| Logging `sub`/usernames without limits | Privacy and compliance risks | Minimize, RBAC, retention |

## 20. Implementation Checklist

### At the OAuth Client

- [ ] Access tokens and refresh tokens never appear in client HTTP debug logs.
- [ ] Never place bearer tokens in URLs, query parameters, crash reports, or support tickets.
- [ ] Never serialize full token responses to console/logs.
- [ ] Store credentials per client threat model; never copy tokens into CI artifacts.
- [ ] On HTTP errors, never print raw cURL commands containing Authorization headers.

### At the Authorization Server

- [ ] Token endpoint requests/responses are redacted before logging/export.
- [ ] Introspection requests do not log `token` parameters or caller credentials.
- [ ] Revocation endpoints do not log tokens being revoked.
- [ ] Introspection metadata containing PII is given only to authorized RSs and minimally logged.
- [ ] Mechanisms exist to revoke/rotate exposed tokens and verify cache propagation.
- [ ] Never store raw tokens outside places strictly required by architecture.

### At the Resource Server

- [ ] API Gateway/Ingress does not log Authorization headers, raw queries, or credential-bearing bodies.
- [ ] Loggers record only allowlisted fields; never serialize full HTTP requests/responses.
- [ ] Error handlers/APM/tracing are tested with credential markers.
- [ ] Metrics contain no tokens or token fingerprints in labels.
- [ ] RS still verifies `active`, issuer, audience, scope, and object/tenant permissions.
- [ ] Introspection cache does not expose tokens via key names/logs.
- [ ] Never turn introspection errors into `active=true`.
- [ ] Dashboards/alerts track verification errors and anomalies without putting secrets in telemetry.

### In Operations

- [ ] Log stores enforce RBAC, retention, encryption, and export controls.
- [ ] Incident response runbook exists for leaked tokens, including revocation, cache invalidation, and log copy checks.
- [ ] Regression tests cover ingress, AS, RS, tracing, and APM.
- [ ] Standards exist for creating redacted HAR/support bundles.
- [ ] Drills are conducted for unexpired tokens discovered in production logs.

## 21. Self-Check Questions

1. Why is an opaque access token containing no readable claims still forbidden from appearing in logs?
2. Does sending the Authorization header over HTTPS mean logging that header at the RS is safe?
3. Why do tokens placed in query parameters usually leak more easily than those placed in Authorization headers?
4. Why is using regex to mask `Bearer ...` insufficient to protect token and introspection endpoints?
5. Where inside an HTTP exception object can credentials reside?
6. Why should route templates be used instead of `req.originalUrl` in access logs?
7. Which metadata can systems use to analyze `401` and `403` without raw tokens?
8. When can an HMAC fingerprint be useful, and why should fingerprints not be used as metric labels?
9. If a token leaks into logs, is deleting the logs sufficient remediation?
10. Does revoking a refresh token always revoke every issued access token?
11. When the AS times out, may the RS accept a request using a token found in logs?
12. Do sender-constrained tokens like mTLS/DPoP make logging raw access tokens safe?

## 22. Summary

**Bearer tokens in logs are a form of credential leakage.** An opaque access token may not directly reveal scopes or identity, yet **anyone holding an active token string can still try using it at the Resource Server**. TLS protects tokens in transit, not copies already written into logs, traces, APM, metrics, or support artifacts.

**Prevention at the source is the top priority:** log only approved fields, use route templates and reason enums, never serialize HTTP requests/responses or error objects, and configure filtering at both gateways and telemetry collectors. When event correlation by token is needed, consider a controlled **HMAC fingerprint** instead of raw tokens.

When evidence shows a token entered logs, **cut off the leak source, contain copies, revoke/rotate credentials per policy, and add regression tests**. Meanwhile, the RS must continue checking **introspection, active, audience, scope, expiry, revocation, and resource permissions**, handling outages on the principle of **granting no access without sufficient verification evidence**.

### Standard Reference Documents

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer presentation methods, leakage risks, and token protection requirements.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access/refresh tokens, scopes, and credential protection.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): requests with `token` parameter, `active`, and authorized metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking exposed access/refresh tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping audience/resource when issuing access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): restricting copied token usage via certificate binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and proofs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): recommendations for protecting access tokens and preventing replay.
