# Authorization header and the Bearer scheme

Suppose a retail application has just obtained an OAuth 2.0 access token and calls the Orders API. The exact same token can be placed into the request properly:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Or misused: appending the token to the URL, sending an ID token instead of an access token, letting a reverse proxy log the header, or accepting a JWT with a valid signature but the wrong audience. All of these relate to **Bearer security**: how a token holder proves the right to use it by **presenting the token as a secret**, and how the resource protects that secret.

This lesson belongs to the **Bearer security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on the HTTP **`Authorization` header** syntax and **`Bearer` authentication scheme** in OAuth 2.0, along with trust boundaries in issuing and verifying JWT/opaque access tokens, claims, scopes, audiences, storage, revocation, and defense against token theft/replay. This is a lesson on **presenting and receiving tokens at HTTP APIs**, not a guide to designing custom cryptography.

After this lesson, you will be able to:

- Write, read, and parse `Authorization: Bearer <token>` headers accurately; distinguish header name, authentication scheme, and credential.
- Explain why **anyone holding a bearer token can exercise the permissions it represents**, even without a password or per-request signature.
- Apply OAuth 2.0 Bearer Token Usage (RFC 6750) for requests and `WWW-Authenticate` responses, including `invalid_request`, `invalid_token`, and `insufficient_scope` errors.
- Distinguish **Bearer vs. JWT/opaque**, **access tokens vs. ID/refresh tokens**, and **Bearer vs. DPoP/mTLS-bound tokens**.
- Design token handling across HTTPS, gateways, logs, browsers, mobile apps, and service-to-service calls using least privilege.
- Validate access tokens for the right issuer, audience, lifetime, scope, and policy, alongside revocation strategies, replay reduction, and negative testing.

## 1. What does Bearer mean?

A **Bearer token** is a token with the property that **any party possessing the token can present it to obtain access** without proving possession of an additional per-request cryptographic key. Consequently, an access token of the bearer type is fundamentally a **secret requiring protection**, closer to a temporary credential than ordinary display data.

Consider a report protected by an access token with `reports.read`:

- A legitimate client uses the token to call the API: succeeds when the token and policies are valid.
- An attacker **copies the same token**: can attempt to send the same Bearer header before the token expires or is revoked.
- An API that checks only the **JWT signature** or **opaque `active=true`**: cannot tell **who holds** the token; without sender binding, a stolen token can still pass token validation.

This does not mean the API skips authorization checks. A request is permitted only when the **credential is valid**, the **token was issued for this API**, the **scope permits the operation**, and the **subject is allowed to access the specific object**. A bearer token is a credential presentation method, **not omnipotent permission**.

### Terms that must not be conflated

| Term | Nature | Example |
| --- | --- | --- |
| `Authorization` | HTTP header field name carrying HTTP authentication credentials | `Authorization: Bearer eyJ...` |
| `Bearer` | HTTP authentication scheme and an OAuth 2.0 token usage type | `Bearer <access-token>` |
| **Access token** | Credential issued to a client to call a resource server | JWT access token or opaque token |
| **JWT** | Token format carrying claims; can be signed/encrypted per JOSE | `header.payload.signature` for JWS |
| **Opaque token** | String whose raw contents the recipient must not parse to infer claims | `rNd7...` |
| **ID token (OIDC)** | Authentication result token intended for an OIDC client | `aud=web-client-id` |
| **Refresh token** | Credential used at the authorization server to obtain new access tokens | Never sent to Orders API |
| **Sender-constrained token** | Token bound to a sender's key/certificate | DPoP or mTLS token binding |

**JWT does not mean Bearer**: JWTs can serve many purposes; bearer tokens can be JWT or opaque. **`Bearer` also does not mean `Basic`**: Basic sends a username/password under a different mechanism, not an OAuth access token.

## 2. Structure of the HTTP Authorization header

Illustrative HTTP request:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer mF_9.B5f-4.1JqM
Accept: application/json
```

How to read it:

1. **`Authorization`** is the **HTTP header field name**. This header carries credentials to authenticate the request to the server. HTTP header names are **case-insensitive**: `authorization` and `Authorization` are the same name.
2. The **`:`** after `Authorization` separates the **header name** from its **value**.
3. **`Bearer`** is the **authentication scheme**. Scheme matching is also **case-insensitive**, though outputting the canonical `Bearer` form improves readability and interoperability.
4. One or more **spaces** per RFC 6750 syntax separate the scheme from the credential; clients should emit exactly **one space**.
5. **`mF_9.B5f-4.1JqM`** is the **token sent verbatim**, which must be treated as a secret string and processed according to the issuer profile.

In HTTP/2 and HTTP/3, field names may appear in lowercase (`authorization`); protocol framing differences **do not change Bearer semantics**.

### 2.1. `b64token` syntax in RFC 6750

Section 2.1 of RFC 6750 describes the header syntax:

```abnf
credentials = "Bearer" 1*SP b64token
b64token    = 1*( ALPHA / DIGIT /
                   "-" / "." / "_" / "~" / "+" / "/" ) *"="
```

Here, `b64token` is an **ABNF production name**, **not a requirement that all access tokens be JWTs or that apps must Base64-decode credentials**. Compact JWTs contain dots, and opaque tokens can use various valid characters. The resource server must **pass the token intact** to the profile-appropriate verifier rather than inferring permissions from string appearance.

Token values are **case-sensitive**: lowercasing, internal trimming, URL-decoding, or mutating the token can corrupt the credential. The scheme name is case-insensitive; **never apply case-insensitive matching to the token itself**.

Examples:

| Header | Interpretation |
| --- | --- |
| `Authorization: Bearer abcDEF123` | Valid header syntax; still requires validating the actual token |
| `authorization: bearer abcDEF123` | Header/scheme names differ in case but carry the same meaning |
| `Authorization: Bearer eyJ...` | Might be a JWT; do not infer validity from appearance alone |
| `Authorization: Basic dXNlcjpwYXNz` | **Basic** scheme, not a Bearer access token |
| `Authorization: Bearer: abc123` | Invalid: colon is not a space after the scheme |
| `Authorization: Bearer` | Invalid: missing credential |
| `Authorization: Bearer "abc123"` | Does not match RFC 6750 `b64token` syntax due to quotes |
| `Authorization: Bearer abc, Bearer def` | Not a way to present two tokens; invalid input must be rejected |
| `Authorization: eyJ...` | Missing authentication scheme |

A syntactically valid header **does not prove** the token exists, has a valid signature, or retains permissions. Parsing is only the first step of credential verification.

### 2.2. One credential per request per policy

Do not concatenate multiple `Authorization` values, send multiple bearer tokens in one request and pick arbitrarily, or combine a Bearer header with another token in the body/query. RFC 6750 specifies that clients **must not use more than one method to transmit the access token in the same request**. Duplicate headers can be parsed differently by proxies vs. servers, leading to credential confusion.

Do not accidentally mix `Authorization` with `Proxy-Authorization`: the latter relates to authenticating to a proxy, **not** credentials for the target API.

## 3. Tokens are issued first; the header is only how they are used

`Bearer` is not an OAuth grant type. A client cannot simply add `Authorization: Bearer ...` and make an arbitrary token valid.

A normal flow:

1. The client requests authorization through the authorization server, e.g., **Authorization Code + PKCE** for web/mobile or **Client Credentials** for workloads.
2. The AS authenticates/evaluates the client, subject, grant, consent, and policies, then issues an access token with appropriate audience/resource and scope.
3. The token endpoint returns `access_token`, `token_type`, and profile metadata.
4. The client stores the token securely and sends it in the `Authorization` header when calling the right API.
5. The API verifies the credential and permissions; expired/invalid/insufficiently scoped tokens must be rejected.

**Illustrative** token endpoint response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`token_type=Bearer` tells the client **how to present the access token**. It does not indicate whether the token is JWT or opaque. The `scope` field is the **actually granted** permissions per OAuth rules; clients should never assume requested scopes were automatically approved.

**Never send** `refresh_token` or `id_token` in a resource API's Bearer header. Refresh tokens are for the authorization server; OIDC ID tokens are for the OIDC client to verify login results. Sharing the same issuer and user **does not make these token types interchangeable**.

## 4. HTTP flow: who checks the Bearer credential?

```mermaid
sequenceDiagram
    participant U as User
    participant C as Web / Mobile client
    participant AS as Authorization server
    participant API as Orders API
    participant DB as Data / policy
    U->>C: Choose to view order
    C->>AS: Configured OAuth flow
    AS-->>C: Access token + token_type=Bearer
    C->>API: GET /orders/42 + Authorization Bearer token
    API->>API: Parse header, verify token type and issuer
    API->>API: JWT signature or opaque introspection
    API->>API: Verify iss, aud, exp, scope, sender if present
    API->>DB: Verify user/service, owner, tenant, order state
    DB-->>API: Policy decision
    API-->>C: 200 OK or 401/403/404 per policy
```

**The client holding the token is not the authorization authority.** Hiding a create-order button in the frontend does not protect the API; the resource server itself must verify `scope=orders.create` and the subject's rights on the resource.

An API gateway can verify the token and pass a **trusted identity context** downstream, provided there is a trust mechanism and connection protection; never allow clients to inject internal headers like `X-Authenticated-User` to impersonate users. Any path bypassing the gateway must also be protected by equivalent policies.

## 5. Client examples sending Authorization: Bearer

### 5.1. curl command

Development example in a test environment:

```bash
# ACCESS_TOKEN is a legitimately obtained credential, never commit to repositories.
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.example.com/v1/orders/42"
```

**Operational note:** depending on the environment, tokens in command arguments can leak via shell history, process listings, debug/CI logs, or recorded commands. This example only illustrates **HTTP syntax**, not that shell variables constitute complete secret management. In production, use a secret manager or credential-managing HTTP client and avoid verbose traces containing headers.

Never write `curl https://api.example.com/v1/orders?access_token=...`. Tokens in URLs often leak into logs, history, monitoring, caches, referrers, or analytics systems.

### 5.2. Java HTTP client

Java 11+ code illustrating how to **send an existing access token**, without minting JWTs or defining how to fetch OAuth tokens:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public final class OrdersClient {
    private final HttpClient client = HttpClient.newHttpClient();

    public String getOrder(String accessToken) throws Exception {
        // accessToken comes from a trusted OAuth credential manager.
        // Do not log accessToken or put it in exception messages.
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/orders/42"))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        if (response.statusCode() == 401) {
            throw new IllegalStateException("Credential invalid or expired");
        }
        if (response.statusCode() == 403) {
            throw new IllegalStateException("Insufficient permission to access order");
        }
        if (response.statusCode() != 200) {
            throw new IllegalStateException("API request failed");
        }
        return response.body();
    }
}
```

This is **pedagogical code**, omitting timeouts, retry/backoff, OAuth token renewal, circuit breakers, response DTOs, and runtime secret protection. Never infinitely retry a 401 request with the same access token; the client should only acquire a new token through a **valid OAuth flow**, and must distinguish 403 insufficient permissions from 401 expired tokens.

### 5.3. Browser fetch and CORS

If the architecture allows an SPA to hold an access token and call APIs directly:

```javascript
// Illustrates sending a credential received from an OAuth SDK.
// Do not log, do not place access tokens in URLs.
const response = await fetch("https://api.example.com/v1/orders/42", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  }
});

if (!response.ok) {
  throw new Error("Unable to read order");
}
const order = await response.json();
```

**`Authorization` is not a CORS-safelisted simple header for cross-origin requests.** When a browser makes a cross-origin API call with this header, it normally triggers a **CORS preflight**. The API must configure appropriate origin/method/header allowances for the browser to permit the request; **CORS does not replace authentication or authorization**. Malicious scripts running on the **same origin** can still abuse sessions/tokens if XSS exists.

If using a BFF, the browser can hold only a **session cookie**; the BFF sends the Bearer access token to the API. These are two distinct credential mechanisms and should not be conflated simply because both represent the same user.

## 6. APIs must parse headers strictly

An incoming API request must be checked in layers:

1. **Receive the right header over a trusted channel:** HTTPS and a single `Authorization` header per policy, rejecting arbitrary query credentials if the API does not support them.
2. **Confirm the authentication scheme:** accept `Bearer` with case-insensitive scheme matching, or another explicitly configured scheme. Do not mix up `Basic`, `DPoP`, or cookies.
3. **Extract the token intact:** at least one space separator and a non-empty credential matching syntax/length limits. Do not Base64URL-decode to make authorization decisions before verification.
4. **Block anomalous input:** duplicate headers, control characters, oversized tokens, or multiple token sources in the same request should be rejected per policy.
5. **Select the access-token verifier matching the AS contract**: JWT/JWS or opaque/introspection, not solely by counting dots.
6. **Verify the token and business permissions** before returning data.

Pseudocode:

```text
function extractBearerToken(request):
    fields = request.getAllAuthorizationFieldValues()
    if fields.count != 1:
        return invalidRequest

    value = fields[0]
    credential = parseRfc6750BearerCredentials(value)
    if credential missing or invalidSyntax or tooLong:
        return invalidRequest

    if request.alsoSuppliesTokenInBodyOrQuery:
        return invalidRequest

    return credential.rawToken  # Do not mutate token contents

function getOrder(request):
    token = extractBearerToken(request)
    if token invalid:
        return appropriate401Or400Challenge()

    principal = accessTokenVerifier.verify(
        token = token,
        trustedIssuer = CONFIGURED_AS,
        expectedAudience = ORDERS_API_AUDIENCE
    )
    if principal invalid:
        return 401WithBearerInvalidTokenChallenge()

    if !principal.scopes.contains("orders.read"):
        return 403InsufficientScope()
    order = loadOrder(request.orderId)
    if !policy.canRead(principal, order):
        return 403Or404AccordingToPolicy()

    return 200WithAllowedFields(order)
```

This is **pseudocode**: use battle-tested HTTP/OAuth frameworks instead of hand-rolling parsers with `split(" ")` that miss corner cases. Parser discrepancies across proxies, gateways, and application servers can create **credential confusion** if they interpret the same request differently.

**Never** use `String.contains("Bearer")` to confirm the scheme, or substring search for `scope`. Match the scheme as a valid HTTP token; split scopes into **complete discrete values** per the issuer's contract.

## 7. After parsing: verifying JWT or opaque token status

A Bearer credential may be issued by the AS in two very different forms:

| Access token style | How the API verifies it | What must not be assumed |
| --- | --- | --- |
| **Signed JWT access token (JWS)** | Verify signature with trusted keys, profile/token type, `iss`, `aud`, `exp`, `nbf`, scope, and policy | Decoding the payload or checking `alg` from the header **is not** enough |
| **Opaque access token** | Call trusted introspection/state source, verify `active`, resource binding, scope, state, and policy | Random-looking strings or HTTP 200 from introspection **do not** prove permission |

### 7.1. JWT access token

Example payload (not a valid token without a verifiable signature):

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600,
  "jti": "example-access-token-001"
}
```

The resource server must verify:

- **Signature** using keys of the configured issuer; `alg` is on an allowlist, `kid` only selects keys from a trusted JWKS, never dynamically fetching `jku`/`x5u` from the token.
- **Token type** per profile, e.g., `typ=at+jwt` per RFC 9068 when applicable. The API must never accept an OIDC **ID token** with `aud=orders-web-client` as a bearer access token.
- **Issuer and audience**: trusted `iss`, `aud` contains the identifier of the Orders API itself. Tokens meant for the Billing API must be rejected.
- **Timestamps**: `exp`, `nbf` (NumericDate in seconds), small configurable clock skew; maximum `iat`/TTL per policy.
- **Scope and authorization**: `orders.read` only permits evaluating read operations, never automatically reading another tenant's orders.

A validly signed JWT **does not indicate whether it has been revoked**. For self-contained JWTs verified offline by the API, enforce reasonable TTLs, denylists/session state, or policy lookups when rapid blocking is needed.

### 7.2. Opaque access token

The API can present the token to **OAuth 2.0 Token Introspection** (RFC 7662), over HTTPS with resource server authentication per policy. Illustrative response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.example.com/orders",
  "exp": 1795000600
}
```

`active=true` must be a boolean from a **trusted AS**. RFC 7662 **does not guarantee every response includes `aud`**; if audience is absent, the API needs a **trusted resource-binding mechanism** such as introspection scoped to the RS's identity or AS-attested metadata. Never accept a token solely because `active=true`.

When `active=false`, the resource server rejects the token. An HTTP 200 from introspection only means **the lookup call succeeded**, not that the token is authorized.

**Introspection failure** (timeout, AS unavailable, malformed response schema) must **fail closed**: never grant access just because the AS did not respond. You may return 503/5xx for infrastructure failures per policy; there is no need to fake `401` for every network error.

## 8. WWW-Authenticate: how should the server issue challenges?

When the client lacks valid credentials or needs additional permissions, the resource server may return HTTP **`WWW-Authenticate`** describing the supported authentication scheme and error details. Section 3 of RFC 6750 defines the Bearer challenge and associated error codes.

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

`realm` merely indicates the protection space per contract; it is **not** a JWT audience, nor does it make tokens meant for another API valid.

### 8.1. Three errors in RFC 6750

| Bearer error | Situation | Typical HTTP status |
| --- | --- | --- |
| `invalid_request` | Request is missing a required parameter for the credential transport method, malformed syntax, duplicate credential sources, or multiple token methods | **400 Bad Request** |
| `invalid_token` | Token is expired, invalid, revoked, wrong format/profile, or unacceptable | **401 Unauthorized** |
| `insufficient_scope` | Token is valid but lacks sufficient scope for the operation | **403 Forbidden** |

These HTTP statuses are the **values recommended by RFC 6750** for the corresponding cases; how frameworks interpret and protect error details must comply with the protocol and system policy.

#### Missing token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

When the client sends no credential, the challenge normally **omits** `error` to avoid returning unhelpful details. RFC 6750 states no error code should be included when the request lacks authentication information.

#### Expired or invalid token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The client may attempt to acquire a new access token via a valid OAuth mechanism. Do not infinitely auto-retry with the same rejected token, and never ask the user or client to send a refresh token to the resource server.

#### Insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.create"
Cache-Control: no-store
```

The `scope` parameter in the challenge can indicate the scope needed for the resource, **not newly granted permission**. The client must request additional scope through an AS-permitted authorization flow; the API does not grant scopes simply because the client retries.

#### Malformed credential

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

In practice, API documentation must describe error handling for clients. **Never include raw tokens, signing keys, sensitive JWT payloads, or internal details** in `error_description` or the response body. Provide a correlation ID and safe internal auditing.

### 8.2. Is every 403 an insufficient_scope?

**No.** A request with read scope attempting to access another tenant's order is an **object-level authorization failure**, which may return 403 or 404 per policy without disclosing resource details. `insufficient_scope` is only accurate when **scope** is missing; do not report the wrong error merely because a business policy denied access.

**`401 Unauthorized`** is somewhat misleading in name: it is used in HTTP authentication when credentials are missing or invalid, not when an authenticated client lacks business permission.

## 9. Three ways to transmit Bearer access tokens in RFC 6750

RFC 6750 describes three ways a client may present a bearer token when applicable conditions are met:

| Method | Token placement | Assessment |
| --- | --- | --- |
| **`Authorization` request header (Section 2.1)** | `Authorization: Bearer <token>` | **Preferred** in standard APIs |
| **Form-encoded body parameter (Section 2.2)** | `access_token` in `application/x-www-form-urlencoded` body | Only under strict RFC conditions; **not recommended** unless specific compatibility requires it |
| **URI query parameter (Section 2.3)** | `?access_token=...` | **Not recommended** because it easily leaks via URLs, logs, history, caches, referrers |

RFC 6750 states that clients **must not use more than one** method to transmit the token in the same request.

### 9.1. Form-encoded body

Example only to understand the RFC syntax, **not a recommendation**:

```http
POST /legacy-action HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<bearer-token>&action=read
```

This method requires specific conditions: the HTTP request body must be `application/x-www-form-urlencoded`; the request must have a body, and per RFC 6750 restrictions, must not be used on GET requests; `access_token` is the form parameter. The risk is that bodies may be captured in tracing, audits, or confused with user data by frameworks. **Never use a JSON body parameter** as an implicit substitute for RFC OAuth Bearer transport.

### 9.2. URI query parameter

```http
GET /v1/orders?access_token=<bearer-token> HTTP/1.1
Host: api.example.com
```

**Do not use in new applications.** URLs can appear in browser history, server/access logs, reverse proxies, APM, analytics, referers, and caches. Even though HTTPS protects network transmission, many internal components still log **path + query**. Legacy systems forced to support query parameters must document the exception and risk explicitly, never making it the default.

## 10. HTTPS/TLS protects secrets in transit

A bearer token can be used by an eavesdropper if transmitted over an unprotected channel. **RFC 6750 requires protecting bearer tokens with TLS** and emphasizes preventing token disclosure. For production:

- Clients send Bearer credentials over **HTTPS** to the right API origin, validating the certificate chain/hostname; never disable TLS checks just to "make it work."
- Never send bearer tokens over plaintext HTTP requests, email, chat, consoles, or URLs.
- When a reverse proxy, gateway, or load balancer performs **TLS termination**, protect subsequent **internal hops** per the threat model: HTTPS/mTLS, controlled networks, or an equivalent trust channel; avoid sending tokens in plaintext across untrusted environments.
- Cross-origin redirects must be handled carefully: **never automatically forward credentials to unfamiliar hosts**. HTTP clients must have explicit redirect policies, especially when an Authorization header is present.
- Prevent protocol downgrades, configure cipher suites/certificates per current security standards, and apply HSTS for appropriate web origins.

```mermaid
flowchart LR
    CLIENT[Client] -->|HTTPS + Authorization Bearer| GATEWAY[Reverse proxy / API gateway]
    GATEWAY -->|Protect internal hop per policy| API[Resource server]
    API -->|Trusted JWKS or introspection| AS[Authorization server]
    GATEWAY -.->|Do not log token| LOG[Observability]
    API -.->|Minimal audit metadata| LOG
```

**TLS does not stop all leaks.** If the browser has XSS, the server logs raw headers, APM captures request payloads, or support staff copy tokens, credentials can still be stolen even over a completely valid HTTPS connection.

## 11. Proxies, gateways, service meshes, and header-stripping risks

A typical architecture spans multiple hops: browser → CDN/WAF → gateway → service mesh → backend. Each hop may:

- **Receive and forward** the `Authorization` header.
- **Strip or replace** headers to prevent exposing credentials to downstream services that do not need them.
- **Verify the token at the gateway** and propagate identity over a trusted internal channel.
- **Log** request headers, if configured carelessly.

Your design must answer: **who is the final verifier, who is allowed to see the token, and who can spoof trusted identity context?**

### 11.1. Do not trust client-supplied identity headers

For example, a gateway verifies the access token and forwards information:

```text
X-Authenticated-Subject: user-42
X-Trusted-Tenant: tenant-a
```

These are only **hypothetical headers** in an internal architecture. The backend should trust them only if the gateway **strips any prior client-supplied values**, only the gateway can set them, and the gateway→backend channel is authenticated/path-controlled. If clients can reach the backend directly and send `X-Authenticated-Subject: admin`, privilege escalation occurs.

### 11.2. Header stripped by a proxy

When an API returns 401 despite a valid token, inspect—**without logging the token**—whether requests traversing the gateway/CDN retain the `Authorization` header. Fix the header-forwarding configuration; **never switch to sending tokens in the query string** to work around proxy misconfigurations.

### 11.3. Logging and telemetry

Never record raw `Authorization`, `Cookie`, `Set-Cookie`, refresh tokens, OTPs, or access tokens in:

- HTTP access logs, reverse proxy logs, gateway tracing.
- APM spans, exception/crash reports, analytics.
- CI/CD logs, debug consoles, support clipboards.
- URLs/query strings and third-party logs.

Instead, record metadata **without exposing tokens**: trusted issuer, verified client ID, audience, request type, appropriate scope level, allow/deny result, error code, and correlation ID. If a token identifier is needed for investigation, apply protection policies to `jti`/HMAC token fingerprints, limiting identity correlation.

## 12. Browser: Authorization header, cookies, CORS, and CSRF

### 12.1. The Authorization header does not make an SPA a confidential client

An SPA running JavaScript in the browser is a **public OAuth client**. JS code cannot securely hold a long-term client secret. Authorization Code + PKCE protects the authorization code, but **does not directly stop malicious scripts via XSS from reading or using access tokens**.

Token storage risks:

| Storage location | Advantages | Limitations to understand |
| --- | --- | --- |
| **Memory in SPA** | Does not persist across reloads/restarts | Same-origin XSS can read it or call APIs within the session |
| **`localStorage`/`sessionStorage`** | Easy to implement and access | JavaScript can read it, so XSS can exfiltrate it |
| **Backend/BFF holds access token** | Browser does not directly possess OAuth tokens | Backend must protect sessions, prevent CSRF/XSS, narrow scope, and avoid over-privileged tokens |
| **App session cookie** | `HttpOnly` restricts direct JS reads | Browser automatically sends cookies per policy; requires `Secure`, `SameSite`, and appropriate CSRF protection |

**`HttpOnly` does not solve all XSS**: malicious scripts may not read the cookie, yet can still send requests within the session context and read same-origin responses unless other defenses are present.

### 12.2. CORS is a browser policy, not authorization

A cross-origin `fetch` with `Authorization` usually triggers a CORS preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

The API must return appropriate `Access-Control-Allow-Origin`, methods, and headers for trusted origins. However, **preflight does not prove a valid access token**: the actual request still requires Bearer validation and policy checks.

When using requests with browser credentials (such as cookies), you cannot combine `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true` and have the browser accept the response. CORS must explicitly configure origins per the trust model. Nor should you trust `Origin` as proof the caller holds OAuth authorization, since non-browser clients can set arbitrary Origin headers.

### 12.3. Does CSRF apply to Bearer headers?

When an API only accepts access tokens explicitly added by JavaScript/clients to the **`Authorization` header**, an external website does not automatically possess the token to attach the header, so the traditional CSRF model differs from **automatically attached cookies**. However:

- If the app uses **automatically sent cookies/sessions**, CSRF protection is required depending on architecture and actions.
- If a token leaks via XSS or misconfigured CORS, an attacker can send valid requests.
- If an API accepts both cookies and Bearer tokens across endpoints, analyze **each authentication method**; never claim "we use Bearer so we don't need CSRF protection" across the whole system.

## 13. Mobile and service-to-service: same syntax, different risks

### 13.1. Mobile/native apps

Android/iOS apps may send:

```http
GET /v1/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <mobile-access-token>
```

Native apps are public clients; use Authorization Code + PKCE via the system browser. Refresh tokens, if issued, must be protected with Keychain/Keystore and device policies. Never embed a static shared client secret in the app and treat it as secure. A token leaked from a compromised device can still be replayed within its TTL if it is an ordinary bearer token.

### 13.2. Service-to-service

A backend may use OAuth Client Credentials to obtain an access token for the Pricing API:

```http
GET /v1/prices?sku=ABC123 HTTP/1.1
Host: pricing.example.com
Authorization: Bearer <pricing-access-token>
```

Client Credentials requires the AS to authenticate the **workload**; merely adding an `Authorization` header does not prove service identity. Scope and audience must be issued **per service and per task**. For workloads, `sub` is not necessarily a user, and you must not assume user login attributes like MFA/`auth_time`.

### 13.3. Service A calling service B

If a user token has `aud=orders-api`, the Orders API **should not forward that same token** to the Billing API. Billing must reject it due to the wrong audience; Orders can obtain a new token via **token exchange/delegation** (RFC 8693) if supported by the AS, or use a dedicated service identity if the task is pure S2S and policy permits. Never create tokens with `"aud=*"` just to make forwarding easier.

## 14. Bearer, DPoP, and mTLS: is key possession proof required?

Plain bearer tokens do not require the client to sign each request or prove possession of a bound private key. That is why replaying a leaked token is dangerous.

**Sender-constrained access tokens** add binding so a token copy **is not enough** if the attacker lacks the key/certificate.

| Mechanism | Typical credential presentation | What the API must verify |
| --- | --- | --- |
| **Plain Bearer** | `Authorization: Bearer <token>` | Token validity, audience, scope, policy |
| **DPoP** (RFC 9449) | `Authorization: DPoP <token>` with `DPoP: <signed-proof-jwt>` header | Proof signed by matching key, method/URI, timestamp, token hash, nonce/replay per profile |
| **mTLS certificate-bound access token** (RFC 8705) | Typically still uses `Authorization: Bearer <token>` presented over an mTLS connection | Client TLS certificate matches binding in token/AS metadata |

**Do not confuse the `DPoP` authentication scheme with `Bearer`.** DPoP uses a **dedicated `DPoP` scheme** for DPoP-bound access tokens per RFC 9449; sending a DPoP-bound token as plain Bearer or omitting the proof must be rejected as invalid per profile.

### 14.1. Condensed DPoP request example

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
```

The Proof JWT must be generated per request/context; you cannot copy an old proof and expect it to work across endpoints. The resource server verifies `htm` (method), `htu` (URI), `iat`, `jti`, `ath` (token hash), and nonce/replay if required by the profile. **Merely inspecting the `cnf` claim inside the token is not enough** to verify possession.

### 14.2. mTLS does not replace issuer/audience/scope

mTLS authenticates the client at the TLS layer and can bind the access token to a certificate. Still, a token meant for the Orders API does not become valid for the Billing API merely because the same certificate is used. **Issuer, audience, scope, expiry, and object permissions still must be checked**, even when sender constraints pass.

## 15. Lifecycle and revocation: the Bearer header does not determine validity

`Authorization: Bearer ...` only transmits a token. **When a token expires or is revoked** is governed by the AS/profile and resource server policy.

| Scenario | Required designed behavior |
| --- | --- |
| **Access token expired** | JWT verifier checks `exp` or opaque introspection reflects `active=false`; client obtains a new token via a valid grant |
| **User logs out** | End session and revoke refresh/grant per policy; JWT access tokens may remain valid if the API validates offline |
| **Refresh token exposed** | Protect storage, apply rotation/reuse detection, and revoke session/token family when appropriate |
| **Role/tenant changed** | Check current permissions at the API when needed; TTL/token version/introspection to limit stale privileges |
| **Opaque token revoked** | AS can return `active=false`; caching at the API can delay enforcement |
| **JWT signing key compromised** | Rotate/revoke key, update JWKS/trust, and have a plan to block affected tokens |
| **Bearer token copied** | Limit scope/audience/TTL, monitor anomalies, and consider sender constraints |

An access token TTL of **5–15 minutes** is only an **example to consider**, not a mandatory value. Tokens for sensitive transactions or less-trusted services may need different policies. **Signed JWTs checked offline do not automatically become invalid upon logout at the AS**, unless the API performs additional state checks or verification keys are changed/revoked per policy.

**Do not use access tokens to infer a fresh login/MFA event.** `iat` is the JWT issuance time, not OIDC `auth_time`. Refreshing an access token does not re-authenticate the user or increase assurance.

## 16. Common Bearer security mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Sending `?access_token=...` in the URL | Leaks via logs/history/referrer/cache | Use Authorization header over HTTPS |
| Sending refresh tokens or ID tokens as Bearer to an API | Wrong token type/audience, credential misuse | Resource server accepts only the appropriate access token profile |
| API only checks the JWT signature | Tokens with wrong issuer/audience/scope or ID tokens can still be accepted | Verify token type, `iss`, `aud`, timestamps, scope, and policy |
| API only checks `active=true` from opaque introspection | Tokens meant for other APIs or lacking permissions can be accepted | Verify resource binding/audience and scope |
| Concatenating `Bearer` and token into logs | Leaks credentials to staff/observability systems | Redact headers and never log tokens |
| Client sends two Authorization headers | Proxy/backend parse differently, credential confusion | Reject duplicate/invalid headers |
| Proxy strips Authorization header | Valid requests get 401; devs take insecure workarounds | Fix header forwarding config, do not fall back to URL tokens |
| Misconfigured CORS or XSS | Browser tokens read/abused | Origin policy, CSP/XSS prevention, BFF when appropriate |
| Long TTL, broad scope, broad audience Bearer tokens | Attacker holds high-privilege token for long periods | Least privilege, expiry, rotation/revocation |
| Accepting DPoP-bound tokens as plain Bearer | Skips possession proof | Validate the right scheme and DPoP proof |
| `allow` on introspection timeout | Fail-open when AS is unavailable | Fail closed; return 503/5xx appropriately on infra errors |
| Client gets 403 and edits scope on the request | Illusion of authority, authorization flaw | Request scopes via valid AS flow; API still checks policy |

## 17. Case study: the same access token across three environments

Suppose `seller-web` needs to read orders belonging to `tenant-a`. The AS issues an opaque or JWT access token intended for the Orders API with `orders.read`.

### Case A: valid request

```http
GET /v1/orders/101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-read-access-token>
```

The API verifies the token and sees `aud=orders-api`, `scope=orders.read`; checks that `order 101` belongs to an authorized tenant/user. **Result: 200 if all conditions pass.**

### Case B: valid token but wrong API

The client sends that exact token to the Payroll API. A valid JWT signature or opaque introspection might consider the token active, but the token **is not meant for the Payroll API**. **Result: rejected based on audience/resource binding.**

### Case C: valid token, user tries to read another tenant's order

The client changes `/orders/101` to `/orders/9001` belonging to `tenant-b`. The Bearer header and scope are still valid. **Result: 403 or 404 per policy**, because a bearer token does not grant permission over all records.

### Case D: token leaked in reverse proxy logs

An APM agent logs raw headers. An attacker grabs the token and calls the Orders API over HTTPS from another machine. If it is a plain bearer token, the API cannot distinguish this request from the original client using the token alone. **Remediation:** clean/review logs and access permissions, revoke tokens/sessions where possible, assess impact, shorten TTL/narrow scope, and consider sender-constrained tokens.

### Case E: client sends a DPoP-bound token with the wrong scheme

The app uses a token bound to a DPoP key but sends `Authorization: Bearer ...` without a valid proof. **Correct result:** the resource server rejects it per profile; never downgrade the token to plain bearer.

## 18. Negative testing: do not test only 200 requests

An API can pass functional tests while remaining insecure without invalid-input cases:

| # | Test case | Expectation |
| --- | --- | --- |
| 1 | No `Authorization` sent | 401 and appropriate Bearer challenge |
| 2 | `Authorization: Bearer` with no token | Reject, do not process request |
| 3 | `Authorization: Basic ...` sent to a Bearer-only API | Do not treat as a bearer token |
| 4 | Lowercase `bearer` scheme and valid token | Scheme parsed case-insensitively |
| 5 | Token casing altered | Token value must not be normalized/mutated |
| 6 | Two `Authorization` headers or multiple access token sources | Reject per policy, do not pick arbitrarily |
| 7 | Token in query or JSON body unsupported by API | Do not accept as a valid credential |
| 8 | JWT with bad signature or `alg=none` | 401, do not trust payload |
| 9 | Expired JWT, wrong issuer, wrong audience, or wrong token type | 401 and/or challenge per profile |
| 10 | OIDC ID token sent as Bearer access token | Reject |
| 11 | Opaque introspection `active=false` | 401; do not treat HTTP 200 introspection as valid |
| 12 | Introspection timeout/AS failure | Fail closed, do not serve data |
| 13 | Valid token missing `orders.read` | 403, possibly `insufficient_scope` |
| 14 | Valid scope, order belongs to another tenant | 403/404, do not return data |
| 15 | Token revoked while API uses introspection cache | Behavior matches committed stale-cache bounds |
| 16 | Access token injected into URL or logs | Filters/redaction prevent leakage |
| 17 | Redirect to another host | Client does not leak Authorization credentials to unfamiliar origins |
| 18 | Browser cross-origin call with `Authorization` | Preflight and CORS succeed properly; API still validates Bearer |
| 19 | DPoP access token missing proof/wrong URI/method | Reject, do not downgrade to Bearer |
| 20 | mTLS-bound token without matching certificate | Reject per sender constraint profile |
| 21 | Client spoofs internal identity header at gateway | Backend rejects or trusts only authenticated gateway |
| 22 | Token sent in proper header, but API permission on object revoked | Current policy denies |

**Note on 401 and 403:** not every 403 denial is missing scope; object-level policy can be the cause. A `401` due to **missing token** differs from a `401` due to **`invalid_token`**, while `503` due to introspection unavailability is an infrastructure failure that should not be confused with user permissions.

## 19. Pre-production checklist

1. **Client sends valid syntax?** `Authorization: Bearer <access-token>` over HTTPS, no tokens in URLs, no multiple transmission methods?
2. **Right token?** Token from trusted AS, appropriate `token_type`, no mixing of ID tokens/refresh tokens/session cookies?
3. **Resource server parses strictly?** Case-insensitive header/scheme handling, untouched token value, input limits, rejecting duplicate headers and unknown schemes?
4. **JWT/opaque properly verified?** JWT signature/JWKS/issuer/audience/expiry/type; opaque `active` from trusted AS and resource binding?
5. **Complete scope/object policy?** API enforces scope, user/service, tenant, owner, field, and business state without relying on the frontend?
6. **Clear error responses?** `WWW-Authenticate: Bearer`, 401/403, and `invalid_token`/`insufficient_scope` in context, without leaking secrets?
7. **In-transit protection?** TLS, redirect policy, proxy forwarding, gateway trust, no logging of Authorization headers?
8. **Browser/mobile?** BFF/cookies when appropriate, XSS/CSRF defenses, secure CORS, Keychain/Keystore protecting refresh credentials?
9. **S2S?** Workload identity/client credentials, per-service scope/audience, no forwarding tokens to the wrong audience?
10. **Token theft/replay?** TTL, least privilege, revocation, monitoring, DPoP or mTLS when required by the threat model?
11. **AS unavailable?** No fail-open when introspection/JWKS cannot be checked; caching and revocation windows defined?
12. **Testing?** Tested malformed headers, wrong token types, expiry, missing scopes, wrong tenants, leaked/revoked tokens, DPoP/mTLS, and gateway failures?

**Conclusion:** The `Authorization` header with the `Bearer` scheme is a **way to deliver credentials to a resource server**, not proof that the token is automatically secure. Security exists only when the token is **issued with the right permissions, sent over a secure channel, kept out of leaks, verified for issuer/audience/lifetime/token type, and then gated by scope and object-level authorization**. Copied bearer tokens can be reused while valid; limit the blast radius with least privilege, short lifecycles/revocation, monitoring, and sender-constrained tokens where appropriate.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Section 2.1 on Authorization header, Section 2.2 on form body, Section 2.3 on query parameter, Section 3 on Bearer challenge, and Section 5 on security considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Semantics of `Authorization`, `WWW-Authenticate`, 401/403, and HTTP authentication schemes.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Issuing access tokens, `token_type`, scope, and OAuth roles.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, and JWT claims.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Validating issuer/audience/algorithm and preventing token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, claims, and `at+jwt`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Verifying opaque access tokens via state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Restricting tokens by API/resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): Issuing downstream tokens with the right audience.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `Authorization: DPoP`, DPoP proof, and sender constraints.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Mitigations for bearer token, refresh token, and replay risks.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Session cookies, protecting session secrets.
