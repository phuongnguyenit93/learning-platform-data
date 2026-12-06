# Clients Using Bearer Tokens

In OAuth 2.0, a **client** is an application that calls an API on behalf of a user or in its own name. After being issued an **access token** by the Authorization Server, the client typically sends that token in each request to the **Resource Server**. If `token_type` is `Bearer`, merely *possessing* the token allows the sender to present it to request access; therefore, the token must be protected like a secret throughout its entire lifecycle.

For **opaque access tokens**, the client still uses the bearer mechanism just as when using JWTs. The difference lies in how the Resource Server verifies it: an opaque token is a string without a public structure for the client or API to self-decode and trust claims. The Resource Server typically queries the Authorization Server via **token introspection** or uses an equivalent verification mechanism implemented by the system.

## 1. Role of the Client in the OAuth 2.0 Flow

Three components to distinguish:

| Component | Main responsibility |
| --- | --- |
| **Client** (web app, mobile app, backend service) | Requests authorization via an appropriate OAuth flow, receives and holds tokens, attaches the access token when calling APIs, handles expiration and access errors. |
| **Authorization Server** | Authenticates/authorizes per the corresponding flow, issues tokens, manages lifetime, scope, audience, and revocation status; may provide introspection and revocation. |
| **Resource Server** (API) | Receives bearer tokens, verifies validity and usage conditions, checks scope/audience/resource permissions, then allows or rejects requests. |

A common flow is **Authorization Code + PKCE** for applications with user login. The client receives an *opaque* access token and uses it to call the API:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: Luồng OAuth 2.0 (Authorization Code + PKCE)
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: GET /v1/orders/42 + Authorization: Bearer token
    opt Chưa có kết quả xác minh còn hiệu lực trong cache
        RS->>AS: Token introspection (RS tự xác thực)
        AS-->>RS: active, scope, aud, exp... (nếu có)
    end
    RS->>RS: Kiểm tra hiệu lực, audience, scope, quyền truy cập
    RS-->>C: 200 dữ liệu hoặc lỗi 401/403
```

The diagram focuses on **using** the access token; browser redirect steps and authorization code exchange have been simplified. Clients running without a user, such as backend-to-backend calls, can use **Client Credentials** when appropriate; how the bearer token is attached to API requests remains the same.

### Bearer and Opaque Answer Two Different Questions

- **Bearer** is the *token usage method*: presenting the token in the request suffices to prove the caller holds the token, without separately signing each request with the holder's key.
- **Opaque** is a *token representation property*: the token string does not self-describe permissions and verification info in a public format. The client should not `decode`, split by dots, or infer permissions from the string's content.
- An access token can be **both opaque and a bearer token**. Conversely, a JWT can also be used as a bearer token. *Format* and *token presentation method* are two independent aspects.

Example response from the token endpoint (token value is illustrative only):

```json
{
  "access_token": "opq_example_random_value_7Kp4n9",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`expires_in` is the validity duration in seconds announced at token issuance; the client uses it to schedule token replacement, **not** to replace verification at the Resource Server. The `opq_` prefix in the example is solely for readability; OAuth does not specify that opaque tokens must have a particular prefix or structure. A token can lose validity **before** `expires_in` due to revocation or server-side policy changes.

## 2. Attaching a Bearer Token to an HTTP Request

Per the standard approach of OAuth 2.0 Bearer Token Usage (RFC 6750), the client places the token in the HTTP `Authorization` header and always transmits over HTTPS:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_example_random_value_7Kp4n9
Accept: application/json
```

The Resource Server reads the value after `Bearer`, verifies the token, and only returns data if the request satisfies all conditions. `Bearer` is the header's scheme name; the following token is sent **intact**, without adding quotes, converting to JWT, or arbitrarily re-encoding.

**Do not put access tokens in URLs** like `?access_token=...`: URLs easily enter browser history, proxy logs, analytics tools, and `Referer` headers. RFC 6750 describes some other transmission methods for historical compatibility, but `Authorization: Bearer` is the preferred choice for modern APIs. Avoid putting tokens in cookies or request bodies by custom convention when the API already supports this header.

TypeScript example using `fetch` to call an API with a bearer token:

```ts
const API_ORIGIN = "https://api.example.test";

export async function getOrder(orderId: string, accessToken: string) {
  const url = `${API_ORIGIN}/v1/orders/${encodeURIComponent(orderId)}`;

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
    },
    redirect: "error",
    cache: "no-store",
  });

  if (response.status === 401) {
    throw new Error("Yêu cầu chưa được xác thực; cần kiểm tra/đổi access token.");
  }
  if (response.status === 403) {
    throw new Error("Token hoặc chủ thể chưa có quyền với tài nguyên này.");
  }
  if (!response.ok) {
    throw new Error(`Gọi API thất bại (HTTP ${response.status}).`);
  }

  return response.json();
}
```

The function above assumes `accessToken` was obtained from a valid OAuth flow and passed in by the token management component. `redirect: "error"` helps avoid automatically following an unintended redirect URL; `cache: "no-store"` instructs Fetch not to use HTTP caching for the call. This is an example of **how to send a token**, not covering the full login flow, token refresh, or UI handling. Do not log `accessToken`, the entire `Authorization` header, or sensitive responses to console/logs.

When calling another API, the client must identify the **exact target server receiving the token**. Do not reuse a token intended for `orders-api` to call `billing-api` or a third-party service simply because both accept the bearer scheme.

## 3. How Does a Client Manage the Access Token Lifecycle?

### Obtaining Tokens via the Appropriate Grant

- **Applications with users**: prioritize Authorization Code combined with PKCE. Public clients like SPA/native apps cannot hold a `client_secret` as a reliable secret.
- **Backend services authorized to act on their own behalf**: can use Client Credentials, with appropriate client authentication before the Authorization Server.
- **Refresh tokens** (if issued) must only be sent to the token endpoint per the token refresh mechanism. **Never** use a refresh token in place of an access token when calling a Resource Server.

The client should keep accompanying metadata such as `expires_in`, `scope`, and the time the token was received. The token may not carry this information in a readable form; in an opaque token system, **the client does not self-infer `exp`, `aud`, or `sub` from the token string**.

### Sending, Refreshing, and Stopping Token Usage

A simple policy for managing access tokens:

1. Before calling an API, retrieve the managed access token for the **correct resource/audience**.
2. If nearing expiration per `expires_in`, exchange the token using the permitted mechanism (e.g., refresh token) before sending the request; a small buffer can be left to compensate for clock skew and network latency.
3. Send the token using `Authorization: Bearer ...` over HTTPS. Do not check permissions by reading the opaque token string.
4. If the API responds that the token is invalid or expired, retry exchanging the token and calling again **at most once for that operation** if the client is authorized to refresh. If it still fails, prompt for re-login/re-authorization or return a clear error.
5. When the user logs out or the app no longer needs the token, delete the held copy; call the **token revocation endpoint** when the Authorization Server supports it and the client is permitted. Local deletion only prevents the client from continuing to use the token, whereas server-side revocation can invalidate copies that were duplicated.

`expires_in` should not be treated as a guarantee that the token remains active until the very last second: tokens can be revoked, login sessions can be terminated, permissions can change, and the Resource Server can enforce new policies.

If multiple requests encounter an expired token simultaneously, **coalesce concurrent refreshes into a single operation**. This is especially useful when the Authorization Server rotates refresh tokens: multiple parallel uses of the same old refresh token may be rejected or trigger reuse detection.

## 4. Correctly Understanding 401, 403, and Other Error Responses

The Resource Server may return `WWW-Authenticate` to explain the reason for rejection. Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Or the case where the token is still valid but lacks sufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

| Signal | Common interpretation | What the client should do |
| --- | --- | --- |
| `401` and `invalid_token` | Token expired, revoked, unacceptable, or other authentication issue. | Exchange the token if a valid refresh flow exists; retry only once, then require re-authentication. |
| `401` and `WWW-Authenticate: Bearer` without an error code | Missing credentials or API is requesting a bearer token. | Check whether the client sent an access token and is calling the right API. |
| `403` and `insufficient_scope` | Token lacks the required scope. | Do not retry with the old token; if business logic permits, initiate a flow to request additional permissions. |
| `403` without `insufficient_scope` | May lack permissions by user, organization, resource, or other policy. | Display insufficient permissions; do not assume a refresh will solve it. |
| `400`, `429`, `5xx`, or network error | Malformed request, rate-limited, service error, or connectivity failure. | Handle by error type; retry only when appropriate, using backoff/`Retry-After` if present; do not treat as token expiration. |

The HTTP codes and error parameters above are **common** cases; there is no guarantee every API returns identical details. For browser apps, to read `WWW-Authenticate` via JavaScript on cross-origin requests, the API must also expose this header through appropriate CORS configuration. Do not infer that every `401` is due to token expiration or every `403` is due to missing scope.

## 5. Scope and Audience: Clients Must Send the Right Token to the Right API

Two easily confused concepts:

- **Scope** describes the granted permission boundaries, e.g., `orders.read` or `orders.write`. The API must check the permission needed for the specific operation; the client can use returned scopes to decide which features to display, though the UI is not an authorization layer.
- **Audience** (`aud`, or resource information attached to the token) identifies the service for which the token is intended. Just because a token is valid for API A does not mean API B is allowed to accept it.

Example of an admin app with two functions:

| Call | Intended resource | Typical minimum permission |
| --- | --- | --- |
| `GET /v1/orders/42` | `orders-api` | `orders.read` |
| `POST /v1/invoices` | `billing-api` | `invoices.write` |

The client needs to request and use a token suitable for each resource in the manner supported by the Authorization Server. If the system uses OAuth 2.0 Resource Indicators (RFC 8707), the client can specify the `resource` parameter in the authorization request or token request, depending on configuration. Do not assume every Authorization Server supports this feature.

**The Resource Server is the real enforcement point**: checking that the token is `active`, audience matches itself, required scopes exist, and business access rules are met (for instance, whether the user owns order `42`). Scope `orders.read` does not automatically allow reading every order of every user.

## 6. Why Don't Clients Self-Introspect Opaque Tokens?

OAuth 2.0 Token Introspection (RFC 7662) is a mechanism for a **Resource Server** or authorized component to query the Authorization Server about token status. The introspection endpoint typically requires the caller to authenticate or be authorized; it is not a public API for any browser client to query.

Example introspection data that a *Resource Server* might receive (fields beyond `active` depend on the Authorization Server):

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-portal",
  "token_type": "Bearer",
  "exp": 1796500000,
  "aud": "orders-api"
}
```

The client only needs to send the access token properly. How the API decides whether the token is still valid may involve introspection, result caching, and policy checks. If introspection returns `active: false`, the Resource Server must reject the token; the client cannot work around this by relying on `expires_in` or decoding the token.

To reduce latency, the Resource Server may **cache introspection results for a short time**, though caching increases the delay in recognizing revoked tokens. Cache duration and behavior when the Authorization Server is unreachable are security decisions of the Resource Server, based on risk level; the client must not decide on its own that a token is still valid because the previous call succeeded.

## 7. Protecting Bearer Tokens by Client Type

Bearer tokens carry the risk of **replay**: someone obtaining the token can replay it while it remains valid, provided conditions enforced by the Resource Server are met. Therefore, protecting transit, storage, and token scope is mandatory.

| Environment | Appropriate management approach | Risks to watch out for |
| --- | --- | --- |
| **Backend/daemon** | Keep tokens in memory or an access-controlled secret store, restrict process privileges and retention time; TLS when calling APIs. | Logs, traces, exceptions, configs, or backups leaking tokens. |
| **Mobile/native app** | Use the platform's secure storage when persisting across sessions, such as Keychain or Android Keystore with proper storage design. | Compromised devices, debug logs, backups, insecure deep links. |
| **Browser SPA calling APIs directly** | Prefer short-lived tokens, keep in memory when suitable, mitigate XSS with CSP, control third-party scripts, and explicitly define API origins. | Malicious JavaScript can read tokens at runtime; `localStorage` does not inherently protect against XSS. |
| **Browser using Backend-for-Frontend (BFF)** | BFF holds OAuth tokens server-side; browser only holds a session via `HttpOnly`, `Secure`, `SameSite` cookies as designed. | Session cookies still require CSRF controls, XSS protection, and proper cookie/authorization configuration. |

General principles:

1. **HTTPS on every hop** from client to API; never allow tokens over plain HTTP. Control redirects and only attach bearer tokens to permitted origins.
2. **Do not place tokens into** URLs, logs, analytics, crash reports, error messages, source code, committed config files, or telemetry. When diagnostics are needed, use request IDs or correlation IDs containing no token.
3. **Minimize exposure time and scope**: least privilege, specific audience, reasonably short lifetime, revoke when appropriate, delete unused tokens.
4. **Distinguish client authentication from user permissions**: `client_id` is not proof that a user is logged in, and an access token does not automatically permit all user operations.
5. **Do not confuse bearer with proof-of-possession**: DPoP or mutual TLS sender-constrained tokens have sender-proof requirements different from ordinary bearer tokens. If the system implements those mechanisms, the client must follow the specific binding method.

With browsers calling cross-origin APIs, the Resource Server's CORS configuration must allow the required origin and `Authorization` header. CORS is only a browser access policy, **not a substitute for bearer token validation, introspection, or authorization** at the API.

## 8. End-to-End Example: Viewing an Order with an Opaque Bearer Token

Suppose the `web-portal` application wants to display order `42`:

1. The user logs in/authorizes via the Authorization Server. The client receives `access_token = opq_example_...`, `token_type = Bearer`, `expires_in = 900`, `scope = orders.read` for `orders-api`.
2. The client sends `GET https://api.example.test/v1/orders/42`, accompanied by `Authorization: Bearer opq_example_...`; the token does not appear in the URL or logs.
3. `orders-api` uses introspection if needed; the Authorization Server confirms the token is `active` and provides metadata per policy. The API checks audience `orders-api`, scope `orders.read`, and the subject's permission to read order `42`.
4. If all conditions are met, the API returns `200 OK` and the order data. If the token was revoked, it may return `401 invalid_token`; if missing scope or operation rights, it may return `403`.
5. The client only refreshes the token when an appropriate mechanism exists and the response indicates doing so is helpful. If access cannot be restored, the app prompts re-login or reports insufficient permissions.

Important point: **opaque tokens do not change the client's API calling syntax**. The primary difference is the verification logic on the Resource Server and Authorization Server sides; the client side focuses on using the token for the right target, keeping it secret, and handling its lifecycle safely.

## 9. Pre-Integration Self-Check

- Has the client received `token_type=Bearer` from the Authorization Server and attached the access token to the `Authorization` header over HTTPS?
- Does the token have the right resource/audience, required scope, and appropriate lifetime? Does the API actually check those conditions?
- Does the client avoid decoding opaque tokens or placing tokens in URLs, easily accessible storage, logs, and monitoring systems?
- Does the expiration/revocation flow handle `401` and `403` differently, bound refreshes, and avoid concurrent refreshes?
- Does the Resource Server verify tokens using introspection/trusted mechanisms and have clear policies for caching, Authorization Server outages, and permission changes?

**Standard reference documents:** OAuth 2.0 Bearer Token Usage — RFC 6750; OAuth 2.0 Token Introspection — RFC 7662; OAuth 2.0 Token Revocation — RFC 7009; OAuth 2.0 Resource Indicators — RFC 8707; OAuth 2.0 Security Best Current Practice — RFC 9700.
