# Checking for Malformed Tokens

**Malformed tokens** are one reason an API must reject a request, yet "malformed" does not mean "revoked token", "expired token", or "insufficient permissions". In OAuth 2.0, especially with **opaque access tokens**, a Resource Server (RS) needs to separate **parsing the Bearer credential syntax** from **verifying the token issued by the Authorization Server (AS)**. A string that looks valid can still be a fake token; conversely, an opaque token is not required to have a JWT structure.

This lesson belongs to the **Token validation** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is to design a safe malformed-token check along the client → gateway → RS → introspection path; classify errors accurately, avoid leaking tokens, and avoid falsely accepting tokens when the AS/caching encounters failures.

> **Important rule:** format checking is an **input precondition**, not proof of a valid token. The RS grants access only after verifying validity, audience, scope, and permissions on the resource.

## 1. Three validation layers that must not be confused

| Layer | Question | Example | Responsible component |
| --- | --- | --- | --- |
| **HTTP/authentication syntax** | Is there exactly one credential under the Bearer scheme with accepted syntax? | `Authorization: Bearer opq_abc123` | HTTP stack, gateway, RS middleware |
| **Token validity** | Is the token recognized by the AS, unexpired, unrevoked, and intended for this API? | Introspection returns `active: true`, `aud=orders-api` | AS confirms, RS verifies metadata |
| **Authorization** | Does the token have the required scope and is the subject allowed to act on this object? | `orders.read` and permission to view order `42` | RS and policy service |

Layer one only detects requests/credentials that violate convention. A bearer token like `abc123` may be **syntactically valid** yet not exist in the AS; the RS must continue verification to learn it is **invalid**. An `active: true` token may still be rejected for wrong audience or missing scope.

In this lesson, "format" has two meanings to keep separate:

1. **Wire format**: how the token is sent over HTTP under the Bearer scheme (defined in RFC 6750).
2. **Token value format**: string representation rules issued by a specific AS, e.g., random token encoded in base64url, with an internal prefix or another format. **OAuth 2.0 does not mandate how long an opaque token must be, what prefix it must have, or how many dots it must contain.**

## 2. Bearer credential syntax per RFC 6750

The recommended way to send a Bearer access token is the **HTTP Authorization header** over HTTPS:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_N9a7k2Q
Accept: application/json
```

RFC 6750 describes the form `Authorization: Bearer <b64token>`, where:

```abnf
credentials = "Bearer" 1*SP b64token
b64token    = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
```

- The scheme name `Bearer` is **case-insensitive** per HTTP authentication; the **token value** is a secret string and **must be preserved verbatim**, without converting to lowercase/uppercase.
- After the scheme there is **at least one ASCII space** per Bearer syntax in RFC 6750; spaces inside the token itself must not be mistaken as valid.
- Characters such as `-`, `_`, `.`, `~`, `+`, `/`, and trailing `=` signs **may** appear in Bearer representations; do not strip or reject them merely because the current AS usually generates unpadded base64url.
- Passing Bearer syntax does not prove the token was issued by the AS. An arbitrary string from the character set above can still receive `active: false` from introspection.

A system **may** impose additional constraints on tokens issued by its own AS, such as a 512-byte maximum or unpadded base64url only. Such rules are an **implementation contract** that must be synchronized among AS/gateway/RS, not a universal format standard for all opaque tokens.

### Tokens are opaque, not necessarily JWTs

| Illustrative token | Format assessment before verification |
| --- | --- |
| `opq_example_N9a7k2Q` | Can be a syntactically valid Bearer credential; must ask the AS whether it was actually issued. |
| `abc.def.ghi` | Has dots, yet **insufficient** to conclude it is a valid JWT. |
| `n7vP_GN3~Q` | Contains `~`, still belongs to the Bearer character set under RFC 6750. |
| `YWJjZA==` | Has trailing padding, still belongs to Bearer syntax; does not prove a real token. |
| `abc def` | Contains a space inside the token value; not a valid `b64token`. |
| `abc,def` | Contains a comma; not a valid `b64token`. |

Examples serve syntax checking only. **Do not use strings from documentation as real credentials.**

## 3. Flow for detecting malformed tokens and verifying opaque tokens

```mermaid
flowchart TD
    A["Request tới API bảo vệ"] --> B{"Có đúng một Authorization credential?"}
    B -- "Không có" --> C["401 + WWW-Authenticate: Bearer"]
    B -- "Trùng, mơ hồ hoặc sai cấu trúc" --> D["Từ chối request lỗi cú pháp"]
    B -- "Có" --> E{"Bearer scheme và ký tự token hợp lệ?"}
    E -- "Không" --> D
    E -- "Có" --> F{"Đúng giới hạn kích thước / hợp đồng token của hệ thống?"}
    F -- "Không" --> D
    F -- "Có" --> G["Introspection qua AS tin cậy hoặc cache còn TTL"]
    G --> H{"Có kết quả xác minh đáng tin cậy?"}
    H -- "Không, AS unavailable" --> I["Không cấp quyền; lỗi phụ thuộc như 503"]
    H -- "Có, active=false" --> J["401 invalid_token"]
    H -- "Có, active=true" --> K{"Audience, scope, thời hạn, quyền đối tượng đáp ứng?"}
    K -- "Không" --> L["401 / 403 theo loại lỗi"]
    K -- "Có" --> M["Cho phép thao tác"]
```

The flow must be enforced at **every protected entry point**. If a gateway filters out malformed requests yet the backend has a direct access path, the backend must also be protected by an equivalent trust boundary.

## 4. Classifying malformed cases

Common errors at the HTTP layer:

| Input | Issue | Appropriate behavior |
| --- | --- | --- |
| No `Authorization` | Missing authentication information | `401` and Bearer challenge; usually no detailed error code. |
| `Authorization: Bearer` | Missing token | Reject missing/malformed syntax request. |
| `Authorization: Bearer ` | No token after scheme | Reject; do not turn into an empty token to introspect. |
| `Authorization: Bearer abc def` | Extra token/data outside structure | Reject syntax error. |
| `Authorization: Bearer "abc"` | Quotes do not belong to Bearer credential syntax | Reject; do not silently strip quotes and proceed. |
| `Authorization: Bearer abc, Bearer xyz` | Multiple credentials in one header | Reject ambiguity, do not randomly pick first/last credential. |
| Two `Authorization` headers | Duplicate headers; proxy may handle differently from backend | Reject or handle under unified HTTP policy, disallow multiple credential sources. |
| `Authorization: Basic ...` | Not Bearer scheme on a Bearer-requiring endpoint | Require Bearer, do not attempt to interpret Basic as a token. |
| `Authorization: Bearer abc%2Fdef` | Header token contains `%`; percent-encoding is not automatically decoded in headers | Reject or handle per policy, do not `URL-decode` Bearer tokens. |
| Header contains CR/LF/control characters | Risk of request smuggling/header injection | HTTP stack must block; do not let application parser sanitize it into validity. |
| Token/header exceeds configured size | Can waste RAM/CPU or exceed proxy limits | Reject **before** introspection, per HTTP/server policy. |

**Note on HTTP status:** RFC 6750 defines `invalid_request` for requests missing required parameters, duplicate parameters, unsupported token-delivery mechanisms, or multiple token-delivery methods. This error class typically uses **HTTP 400**. For a syntactically valid bearer token rejected after verification, use **HTTP 401 `invalid_token`**. Missing-token situations usually return **401** with a Bearer challenge without detailed error info. HTTP servers may return **431 Request Header Fields Too Large** for oversized headers or another code per limit policy, before the application processes OAuth. Therefore, do not force every format error into the exact same code.

## 5. Valid format does not mean valid token

Separate three examples:

**Case A — invalid syntax:**

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer abc def
```

No need to call the AS. The request is invalid at the bearer syntax layer.

**Case B — valid syntax but not recognized by the AS:**

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_unknown_567
```

The RS may send introspection. If the AS returns `active: false`, the RS rejects the token: **valid format but invalid token**.

**Case C — valid token but not permitted to call the endpoint:**

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "sub": "user-123"
}
```

The token can call `GET /orders/42` if the subject has permission, but lacks `orders.write` for `POST /orders`. This is **insufficient permission**, not a malformed token. Conversely, a token with `aud=billing-api` is rejected at `orders-api` for **wrong audience**, even though the token is active.

## 6. Illustrative parser: checking Bearer header before introspection

The Python example below applies Bearer syntax per RFC 6750, checks header count, and enforces an application-chosen length limit. The function **does not verify the token**, does not parse JWTs, and does not call the AS.

```python
import re

# Bearer scheme case-insensitive; token có tập ký tự riêng.
BEARER = re.compile(
    r"Bearer +([A-Za-z0-9._~+/-]+={0,})",
    flags=re.IGNORECASE | re.ASCII,
)

MAX_AUTHORIZATION_VALUE_BYTES = 4096  # ví dụ chính sách, không phải RFC bắt buộc


class BearerInputError(Exception):
    def __init__(self, reason: str):
        self.reason = reason


def parse_bearer_header(authorization_values: list[str]) -> str:
    # HTTP adapter phải lấy tất cả giá trị header; không để proxy silently gộp.
    if not authorization_values:
        raise BearerInputError("missing_credentials")
    if len(authorization_values) != 1:
        raise BearerInputError("multiple_authorization_headers")

    value = authorization_values[0]
    if not isinstance(value, str):
        raise BearerInputError("malformed_header")

    # Chặn control characters trước mọi normalization.
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
        raise BearerInputError("malformed_header")
    try:
        raw_bytes = value.encode("ascii", errors="strict")
    except UnicodeEncodeError as exc:
        raise BearerInputError("malformed_header") from exc

    if len(raw_bytes) > MAX_AUTHORIZATION_VALUE_BYTES:
        raise BearerInputError("header_too_large")

    match = BEARER.fullmatch(value)
    if match is None:
        raise BearerInputError("malformed_or_unsupported_credentials")

    return match.group(1)  # giữ nguyên token, không lower/strip/decode
```

**Limitations of the example:** The HTTP framework/proxy may have normalized the header before passing it to the application. Applications must consistently configure **trust zones at ingress, gateway, and backend**, especially for duplicate headers, leading/trailing whitespace, line folding, and maximum size. This regex illustrates Bearer syntax; it **does not replace** a standard HTTP parser or internal framework validation.

The case `Bearer  token` (two spaces) still satisfies `1*SP`; spaces between scheme and token should not be turned into token data. Meanwhile, spaces **inside** the token must not pass. If a system chooses to allow only a single space, that is a **stricter policy** that must be documented and compatibility-tested.

When the parser returns a token, the next step must be **token verification**, not immediately returning `200 OK`.

## 7. Should prefix, length, base64url, and internal structure be checked?

An AS may intentionally generate tokens in the form `opq_<random-base64url>`. The RS can place internal format checks as a **pre-introspection filter** to save resources and discard requests clearly not belonging to the system.

However, distinguish:

| Local check | When useful | Must not infer |
| --- | --- | --- |
| Maximum size limit | Protects CPU, RAM, headers/proxies, AS introspection | That a short or long token is valid/invalid based only on an unagreed number |
| `opq_` prefix | Routing/identifying a token version if committed by the AS | That every opaque token must have a prefix |
| Accept base64url only | Appropriate when the AS **only** issues base64url and has no legacy tokens | That OAuth forbids `+`, `/`, `~`, or `=` |
| Fixed length | Can catch errors early in a fixed issuance version | That a matching-length value is a real token |
| Standard base64url decode check | Meaningful when internal format is clearly defined base64url | That being decodable means the token is active, right scope, or right audience |
| JWT with three dot-separated parts | Applies only when the API is configured to accept **JWT access tokens** | That opaque tokens must look like JWTs or can be decoded as JWTs |

For example, a token generated from 32 random bytes and encoded as unpadded base64url is typically **43 characters** long, yet that is an issuance choice, **not a mandatory OAuth 2.0 opaque token format**. When the AS changes format versions or issues tokens to multiple client/issuer types, RS filters must be updated accordingly before rollout to avoid rejecting valid tokens.

**Important:** prefix and length are not secrets either. Attackers can craft strings matching the prefix and length; thus the RS must still introspect or verify via a trusted mechanism.

## 8. Introspection: distinguishing malformed tokens from inactive tokens

After the valid syntax step, the RS can use **RFC 7662 Token Introspection** to query the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_N9a7k2Q&token_type_hint=access_token
```

The Basic credential is a placeholder, not a valid credential. The RS must be authenticated and authorized by the AS to access the endpoint. Introspection requests use form-encoding; **do not send bearer tokens in the URL**. If the token value contains `+`, `&`, or characters reserved in a form context, the HTTP library must **form-encode properly** so the AS receives the exact value; in particular, `+` must not accidentally turn into a space.

The AS may return:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "sub": "user-123",
  "exp": 1924992000
}
```

Or:

```json
{
  "active": false
}
```

Under RFC 7662, `active` is the core field; other fields are optional per specification. The AS–RS contract must ensure the RS has enough metadata to check audience, scope, subject, and expiration per API policy.

**Do not conflate two situations:**

- AS returns `active: false`: there is a **trusted protocol result** indicating the token is inactive/not declared active by the AS.
- AS times out, returns `5xx`, cannot authenticate the caller, or TLS connection fails: **there is no successful verification result**. The RS must handle the dependency error; it must not fabricate `active: true` or treat timeouts as `active: false` and distort incident metrics.

If the RS has an **unexpired introspection cache** per policy, it may use it within its TTL; if the cache TTL expires, it must re-verify. Do not turn AS failures into an excuse to use caches indefinitely.

## 9. Checks at the Authorization Server: prevent introspection from being used for token probing

To protect the AS and prevent turning introspection into a token-probing oracle:

1. **Authenticate the introspection caller** before returning information about a token. Do not trust self-declared `client_id` or `resource` in the request as proof of identity.
2. **Authorize the caller**: an RS is allowed to know token status/metadata relevant to its own resources, not every token of every client.
3. **Limit size/parameters** before looking up the token. For inputs missing `token`, malformed requests, or invalid parameters, return appropriate protocol errors; do not query the store with an empty string or broken parser object.
4. **Secure lookup checks**: opaque tokens can be stored as fingerprints/HMACs to avoid storing raw bearer secrets in the database. Do not write raw tokens to logs or traces.
5. **Rate and resource limiting** per trusted caller, with timeouts, connection pooling, and protections against request floods.
6. **Avoid over-disclosure**: for tokens not authorized to be disclosed, respond `active: false` per RFC 7662 rules; do not disclose "exists but belongs to another client" or private metadata.

The error classification policy **of the AS** differs from the error policy **of the RS**. For instance, an RS seeing a syntactically valid bearer token where the AS returns `active: false` may reply `401 invalid_token`; an AS receiving an introspection request without authenticated credentials must reject **the introspection caller** rather than returning internal token state.

## 10. HTTP status and WWW-Authenticate for each cause

RFC 6750 provides error codes such as `invalid_request`, `invalid_token`, and `insufficient_scope`. APIs should keep a consistent mapping:

| Situation | Typical HTTP status | Bearer challenge / error info |
| --- | --- | --- |
| Missing access token | `401 Unauthorized` | `WWW-Authenticate: Bearer realm="orders-api"` |
| Request sends multiple token methods or duplicate/ambiguous credentials | `400 Bad Request` | Can use `error="invalid_request"` per RFC 6750 |
| Malformed Bearer header at application layer | Usually `400` | `invalid_request` if applicable |
| Syntactically valid Bearer token rejected by AS, expired, or revoked | `401 Unauthorized` | `error="invalid_token"` |
| Valid token but missing scope | `403 Forbidden` | `error="insufficient_scope"`, may include required `scope` |
| Token with wrong audience | Usually `401` | Handle as invalid token for that API |
| Header exceeds HTTP stack limit | `431` or suitable code | May be handled before OAuth middleware |
| Introspection unavailable and no valid cache | Possibly `503 Service Unavailable` | Do not fake `invalid_token` or grant default access |

Example invalid request:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

Example invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Do not return raw tokens, lookup details, user IDs, or system keys in responses. The API can use short error messages and a correlation ID for investigation; internal details must be logged securely in an access-controlled monitoring system.

## 11. Parsing bugs that can lead to vulnerabilities

| Implementation bug | Risk | Mitigation |
| --- | --- | --- |
| Parser strips `"`, commas, or strange characters to "fix" the token | Proxy and RS may interpret the credential differently | Reject ambiguous formats; define one standard rule |
| Accepting multiple `Authorization` headers and arbitrarily picking one | Request smuggling or layered bypass | Block duplicate headers, align proxy/backend |
| Automatically `URL-decoding` tokens from headers | Alters secret value, may cause confusion | Preserve token value intact; form-encode only when making introspection POST |
| Forcing token to lowercase or stripping trailing `=` | Turns token into a different value | Token is an opaque secret; do not normalize content |
| Requiring tokens to have three JWT parts | Rejects valid opaque tokens | Separate transport validation from registered AS token type |
| Accepting `alg=none` or only decoding JWT | Trusts unsigned claims | If API accepts JWT, verify signature and all claims |
| Unbounded header/token size | Resource exhaustion, higher AS load, proxy errors | Enforce size limits at all layers |
| Introspecting malformed tokens at high rate | AS flooded by unnecessary requests | Cheap ingress checks, rate-limiting, and backoff |
| Logging `Authorization` header for debugging | Exposes bearer tokens that can be replayed | Redact at source, collector, traces, and error monitoring |
| Caching `active: true` under keys not bound to token/issuer | Cross-API or cross-issuer metadata confusion | Key cache securely by token fingerprint and context |
| Treating AS timeout as valid token | Fail-open, unverified access | Do not authorize when lacking valid result or cache |

**Replay protection:** a well-formatted, AS-verified token can still be replayed by someone else if leaked, because Bearer tokens authorize based on **possession of the token**. HTTPS, short lifetimes, least-privilege scope/audience, and storage protection are essential; DPoP or mTLS can bind tokens to the sender if the system supports it.

## 12. Negative tests: testing bad inputs before going to production

Testing should be done at **ingress, API gateway, and RS**, not just on a single regex function:

| Test case | Expectation |
| --- | --- |
| No header | `401` Bearer challenge, do not call AS |
| `Bearer` without token | Reject before introspection |
| `Bearer abc def` | Reject malformed request |
| `Bearer "abc"` | Reject; do not auto-fix token |
| `Bearer abc, Bearer def` | Reject ambiguous credential |
| Two `Authorization` headers | Do not let parser pick one header at random |
| Bearer scheme written `bEaReR` | Can accept scheme; **do not alter token casing** |
| Token has `+`, `/`, `~` or `=` padding | Not rejected merely because validator misreads RFC syntax |
| Very long token string exceeding policy | Blocked before introspection |
| CRLF/control/non-ASCII in header | Rejected by HTTP stack/parser |
| Syntactically valid opaque string not in AS | Introspection `active: false` → `401 invalid_token` |
| Token `active: true` but wrong audience | Reject, do not let scope override audience |
| Valid token missing scope | `403 insufficient_scope` |
| Valid token with scope but wrong tenant permission | Reject per object permission |
| Revoked/expired token | `401 invalid_token` once RS has sufficiently fresh status |
| AS timeout, no valid cache | Do not return resource; possibly `503` |
| Proxy uses different header rules than backend | No bypass path or divergent request parsing |
| Token placed in query/body outside allowed API mechanism | Do not automatically search for extra tokens elsewhere |
| Token appears in error requests | Never written raw to logs, traces, analytics, DLQ |

For values containing `+`, test **two distinct paths**: the `Authorization` header passing the raw token intact and the `application/x-www-form-urlencoded` introspection request encoding the token properly. The goal is to ensure the token received by the AS is **identical** to the token sent by the RS, without improper normalization.

## 13. Real-world scenario: a request rejected for "malformed token"

Suppose `sales-portal` is issued opaque token `opq_example_X7kR9` by the AS, audience `orders-api`, scope `orders.read`.

**Step 1:** Client sends correctly:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_X7kR9
```

The RS receives a syntactically valid Bearer credential, introspects, and receives AS confirmation `active: true`. The RS must still verify audience, scope, and permissions on the order.

**Step 2:** A custom HTTP library accidentally adds quotes:

```http
Authorization: Bearer "opq_example_X7kR9"
```

The RS rejects **before introspection** because quotes do not belong to Bearer token values under RFC 6750 syntax. **Do not silently strip quotes** to make the request "work".

**Step 3:** The client fixes the header but sends a fake token `opq_example_FAKE`. This string may pass the syntax step; the AS returns `active: false`; the RS returns `401 invalid_token`. This is an **invalid token** error, not a format error.

**Step 4:** The client reuses the real token but tries calling `POST /orders`. If the token only has `orders.read`, the RS returns `403 insufficient_scope`. Changing the token format does not grant extra permissions.

**Step 5:** When the AS times out, the RS must not interpret "unable to verify" as "token has valid format so let it through". It uses an approved unexpired cache if available, or rejects processing per infrastructure error policy.

This scenario shows that an integration bug can manifest as 400, 401, or 403 depending on the cause. **Diagnosing the right error layer** helps fix the appropriate client/AS/RS and avoids creating workarounds that break authentication.

## 14. Checklist for designing malformed-token checks

- Endpoint accepts only the **published token-delivery mechanism**, preferring `Authorization: Bearer` over HTTPS.
- HTTP stack/gateway and RS share consistent policies for **duplicate headers, ambiguous tokens, control characters, whitespace, and size limits**.
- Parser handles the scheme case-insensitively, yet **does not modify token content**.
- Validator checks only Bearer syntax and the agreed AS format contract, without assuming opaque tokens must resemble JWTs.
- Properly formatted strings are still **introspected/verified via a trusted source**, never assumed active.
- Tokens rejected by AS, missing scope, wrong audience, and AS timeouts have **separate error handling paths**, not mixed with malformed requests.
- RS verifies `audience`, `scope`, expiration, binding (if any), and **object/tenant permissions** before granting access.
- Raw tokens never appear in logs, traces, URLs, analytics, test snapshots, error responses, or easily observable cache keys.
- Introspection cache contains only trusted metadata, has bounded TTL, and does not obscure revocation state.
- Negative tests cover every API entry path, including proxy/header normalization errors, expiration, revocation, and AS failures.

### Self-check questions

1. Why does the syntactically valid Bearer string `opq_abc123` not mean it is a valid access token?
2. Can the rule "JWTs usually have three parts separated by two dots" be applied to validate all opaque tokens? Why?
3. When `Authorization: Bearer "abc"`, should the API reject or automatically strip the quotes? What is the risk?
4. Why should tokens extracted from the Authorization header not be `URL-decoded`?
5. Distinguish `invalid_request`, `invalid_token`, and `insufficient_scope` according to RFC 6750.
6. When introspection times out, can the RS consider the token well-formatted and allow access?
7. If a token contains `+` and `/`, what must differ between passing the token via header and encoding the token in the form body sent to the AS?

**Remember:** handling malformed tokens is a step of **syntax checking and protecting the system at the HTTP boundary**, not the whole access token verification. For opaque tokens, a well-formed string must still be recognized by the AS via introspection or a trusted verification mechanism; the RS continues checking audience, scope, expiration, and resource permissions. Malformed requests, inactive tokens, insufficient scopes, and unavailable AS cases must be clearly distinguished so the system **does not fail-open** and does not leak bearer secrets.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7519 (JSON Web Token); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
