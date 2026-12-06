# Authentication and authorization

An API receiving a `GET /v1/orders/812` request needs to answer two **distinct** questions:

1. **Who is sending this request?** This is the **authentication** problem (often abbreviated *AuthN*).
2. **Is that subject allowed to view order 812?** This is the **authorization** problem (often abbreviated *AuthZ*).

Knowing the caller is the account `alice` **does not mean** Alice is allowed to view every order. Likewise, a token with the `orders:read` scope does not automatically grant permission to read orders belonging to another user or tenant.

In HTTP, these two steps involve **URL, method, headers, status code, body, TLS, caching, and intermediaries**. If confused, a system might return `200 OK` for a request that should have been denied, or return `401` when the caller is actually authenticated but lacks permission.

This lesson belongs to the **Authentication and Authorization** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The content follows the HTTP request–response journey: the client sends authentication credentials, the server identifies the principal, enforces the access policy, and returns semantically accurate status/headers/body; while also considering caching, redirects, content negotiation, HTTP versions, and transport errors.

> **Principle:** Authentication answers **“Who are you, and how do you prove it?”**; authorization answers **“With this identity, are you allowed to perform this action on this resource, in the current context?”**

The `example.test` hostnames, account IDs, and tokens in this lesson are for illustration only and do not represent live services. Do not copy placeholder values as real credentials.

## 1. Accurately distinguishing authentication and authorization

### 1.1. Authentication: establishing a trusted identity

**Authentication** is the process of verifying a **principal**: a user, application, service account, or another system. For example:

- A user logs in with a password and an additional authentication factor.
- An application sends a **session cookie** issued by the server after login.
- A client sends a **Bearer access token** in the `Authorization` header.
- A service is authenticated using a client certificate in **mutual TLS (mTLS)**.
- An API uses request signatures or API keys according to a specific contract.

After successful authentication, the server can construct a **security principal/context** containing the subject ID, tenant, client type, authentication assurance level, session lifetime, or corresponding metadata.

**An identifier is not proof:** a request with `userId=alice`, header `X-User-ID: alice`, or body `{"email":"alice@example.test"}` only self-declares an identity; it **does not prove** the sender is actually Alice. A trusted identity must be derived from a verified authentication mechanism.

### 1.2. Authorization: evaluating a request on a specific resource

**Authorization** decides whether to allow a **subject** to perform an **action** on a **resource** within a **context**:

```text
allow = policy(subject, action, resource, context)

subject:  user=alice, tenant=shop-a
action:   orders:read
resource: order=812, owner=bob, tenant=shop-b
context:  timestamp, order state, authentication level, system rules

Result: deny
```

Alice may have authenticated successfully, yet the order belongs to Bob in another tenant. **Denial is still the correct behavior**.

An authorization check can be based on:

- **Role**: `ADMIN`, `SUPPORT`, `CUSTOMER`.
- **Permission/scope**: `orders:read`, `orders:write`.
- **Ownership**: whether the resource belongs to the caller or someone else.
- **Tenant/organization**: whether the caller and the resource share the same organizational scope.
- **State**: only edit orders in `DRAFT`, do not edit orders that are already `SHIPPED`.
- **Context**: sensitive actions require recent MFA or additional access policies.

Each mechanism is only one part of the **final policy**. A `SUPPORT` role, for instance, should not implicitly read all customer data across every organization.

### 1.3. Brief comparison

| Criterion | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Question | Who is the principal? | What is the principal allowed to do? |
| Primary input | Credential, session, token, certificate, authentication proof | Trusted principal, action, resource, context, policy |
| Result | Authenticated principal, or unable to authenticate | Allow/deny per policy |
| Typical HTTP error | `401 Unauthorized` if the resource requires appropriate authentication | `403 Forbidden` or `404` to avoid disclosing the resource's existence |
| Example | Validating a Bearer token | Checking whether the token/principal can read order 812 |
| Timing | Usually before the authorization evaluation step | Before returning protected data or executing a protected operation |

**`401 Unauthorized` has a historically misleading name:** in HTTP, this code primarily means **the request lacks or does not yet have valid authentication credentials for the target resource**, not a generic expression for every “permission denied” error.

## 2. Processing flow of a protected HTTP request

Suppose a client wants to read its order:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Order API
    participant DB as Data Store
    C->>G: GET /v1/orders/812 + credential
    G->>A: Forward request across trust boundary
    Note over A: Authenticate and establish trusted principal
    A->>DB: Fetch order 812 within appropriate tenant scope
    DB-->>A: order 812 + owner/tenant/state
    Note over A: Check read permission for specific order
    A-->>G: 200 / 401 / 403 / 404
    G-->>C: Response status + headers + body
```

Logical sequence:

1. **Receive request**: determine the `GET` method, target URI, and headers.
2. **Determine authentication requirement**: is the endpoint public or protected?
3. **Read credential per supported mechanism**: `Authorization`, session cookie, mTLS, or another mechanism.
4. **Verify credential**: check validity, issuer, expiration, signature/session, intended purpose, and required constraints.
5. **Create trusted principal**: do not take identity from fields self-declared by the caller.
6. **Fetch or identify target resource**: within the corresponding tenant/organization scope.
7. **Check authorization on the specific action and resource**: is reading, modifying, deleting, or approving permitted?
8. **Execute processing and return HTTP response**: maintain accurate status, headers, and body; do not leak data when denied.

An application can implement these steps via middleware, security filters, a policy engine, and business services. The diagram represents **logical responsibilities**, not a requirement that every system must have a separate gateway.

### 2.1. Decision flow at a protected endpoint

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B{"Does endpoint require authentication?"}
    B -- "No" --> C["Apply public policy and process"]
    B -- "Yes" --> D{"Valid credential present?"}
    D -- "No" --> E["401 + appropriate WWW-Authenticate"]
    D -- "Yes" --> F["Create trusted principal"]
    F --> G{"Allowed for action + resource + context?"}
    G -- "No" --> H["403 or 404 per disclosure policy"]
    G -- "Yes" --> I["Perform action"]
    I --> J["Return response per HTTP outcome"]
    C --> J
```

In practice, there are additional branches such as `400` for malformed requests, `404` for nonexistent resources, `409` for state conflicts, `429` for rate limits, and `5xx` for server errors. **Authentication and authorization do not replace** choosing the right status code for other errors.

## 3. Credentials in HTTP: what to send and where?

A **credential** is proof used to authenticate or demonstrate access rights under an agreed mechanism. Some common methods:

| Method | Typical request | Key considerations |
|---|---|---|
| HTTP Basic | `Authorization: Basic ...` | Base64 is **not secret encryption**; use only over TLS with appropriate policy |
| Bearer access token | `Authorization: Bearer ...` | Whoever possesses the token can typically use it; protect the token, restrict lifetime/scope |
| Session cookie | `Cookie: session=...` | Browsers may send cookies automatically; review CSRF, SameSite, and session policy |
| mTLS | Client certificate in TLS handshake | Verifies peer identity; still requires resource authorization checks |
| API key | API-defined header | Useful for identifying client/quota, but does not implicitly replace user authorization |
| Signed request | Signature header + request details | Requires canonicalization rules, keys, timestamps, replay protection, and trust boundaries |

Do not embed credentials in URL query parameters like `?access_token=...` merely for convenience: URLs can leak into logs, browser history, analytics, and elsewhere. Do not send credentials over an unprotected HTTP connection when the mechanism requires TLS.

### 3.1. Authorization and WWW-Authenticate

For HTTP authentication challenge–response mechanisms:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`WWW-Authenticate` is a **response header** containing at least one challenge so the client knows which authentication scheme can be used for the target resource. The client can send a new request with the appropriate credential:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_DUOC_CAP>

```

In the example, the segment in angle brackets is a **placeholder**, not a real token. An HTTP resource is not required to support every authentication scheme; the client must follow the challenge and API contract.

**Security:** do not write `Authorization` values into public logs, do not forward tokens to unfamiliar URIs during redirect chains, and do not include tokens in JSON errors or support messages.

### 3.2. Basic differs from Bearer

`Authorization: Basic ...` carries credentials under the Basic scheme, in which username/password are Base64-encoded for representation, **not encrypted for secrecy**. Anyone who decodes the Base64 can read the original values; HTTPS/TLS and credential policies are essential.

`Authorization: Bearer ...` carries a token whose **possession** may suffice to use it within the token's scope; it does not require the recipient to Base64-decode it to extract a user password. Therefore, a leaked token is still a severe incident: mechanisms for restricting scope, lifetime, revocation, and secure storage are necessary.

Do not take a token string from a request and immediately trust its claims. The server must perform verification appropriate to the **format and issuer** used by the system.

### 3.3. Session cookie differs from Authorization Bearer

After a user logs in, a server can issue a session cookie:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: session=<OPAQUE_SESSION_ID>; HttpOnly; Secure; SameSite=Lax; Path=/

{"authenticated":true}
```

The attributes have specific meanings:

- `Secure`: the cookie is only sent over an appropriately secure connection (typically HTTPS).
- `HttpOnly`: restricts page-side JavaScript from reading the cookie.
- `SameSite`: partially governs cookie-sending behavior in same-site/cross-site contexts; helps mitigate some CSRF risks but is **not the sole defense mechanism**.
- `Path` and `Domain` (if present): define cookie transmission scope; **should not be used in place of authorization**.

The server must manage the session lifecycle: generate unpredictable IDs, rotate sessions when needed (e.g., after login), check expiration/revocation, handle logout, and prevent session fixation. A valid cookie proves a session under the application's mechanism; it **does not automatically allow** that session to act on every resource.

## 4. HTTP status: 401, 403, 404, and 407

One of the common design mistakes is conflating `401` and `403`. Status codes must be understood in their HTTP context:

| Status | Core meaning | Correct example |
|---|---|---|
| **`401 Unauthorized`** | The request lacks valid authentication credentials for the resource; authentication can usually be attempted | Missing Bearer token, invalid/expired token |
| **`403 Forbidden`** | The server understands the request but refuses to authorize it | Authenticated principal lacks permission to modify the order |
| **`404 Not Found`** | Resource not found or server chooses not to disclose its existence | Resource does not exist or API hides resources outside the tenant |
| **`407 Proxy Authentication Required`** | Authentication is required with a **forward proxy** | Corporate proxy requires credentials for outbound network access |

`401` has an important protocol rule: the response **must** include `WWW-Authenticate` with an appropriate challenge for the requested resource. `403` does not require a challenge, although some schemes may use this header to describe the required permission scope.

**There is no absolute rule that 403 can only appear after successful authentication.** A server can also reject a request due to an access policy independent of identity. However, for an endpoint requiring authentication, the practical distinction is: **missing/invalid credential → 401; valid credential but insufficient permission → 403** (or 404 if hiding existence).

### 4.1. No token sent: 401 and challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "The request must be authenticated before viewing the order."
}
```

Here `realm="orders"` is a challenge parameter identifying the **protection space** per scheme; it is not an `orders` role and does not mean the caller is granted access to orders.

The client should not interpret `401` as “the password is definitely wrong” when the request did not even **contain a credential**.

### 4.2. Expired or invalid Bearer token

For Bearer tokens under OAuth 2.0 (RFC 6750), a response might be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

`error="invalid_token"` is an error code of the **Bearer challenge**, not a mandatory JSON extension. A token may be invalid due to expiration, revocation, wrong audience, invalid signature, or rejection under the server's contract. **Do not expose excessive token verification details** if it could assist an attacker.

With Bearer, when a request **contains no authentication information at all**, the challenge may provide only the scheme/realm **without publishing detailed error codes**.

### 4.3. Authenticated but insufficient permission: 403

Suppose a token is valid for subject `alice`, but only has `orders:read`; the request asks to edit:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DUOC_CAP>
Content-Type: application/json

{"note":"Deliver in the afternoon"}
```

Response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

With Bearer, `error="insufficient_scope"` is a protocol error code defined for when the token's scope is insufficient. The `scope` parameter can indicate the required scope per API rules; not every `403` needs or should disclose detailed permission lists.

**Do not automatically retry the same request with the same token** repeatedly once the server has determined permissions are insufficient. The client needs to switch to a valid context, execute a supported permission-granting flow, or report the denial.

### 4.4. Why sometimes return 404 instead of 403?

Suppose Alice is authenticated, but order 812 belongs to another tenant. If a `403` response explicitly says “Order 812 exists but belongs to Bob”, the system might leak the existence of a private resource. HTTP allows the server to choose `404` when it wants to **conceal a forbidden resource**.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

The masking 404 rule must be consistent across body, status, and observable signals to limit data leakage. **Do not use 404 to skip authorization**: the server must still check permissions and not return another tenant's data.

### 4.5. 407 is proxy authentication, not origin authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

`Proxy-Authenticate` and `Proxy-Authorization` relate to a **proxy**. They differ from `WWW-Authenticate` and `Authorization` for the target HTTP resource. Do not blindly forward proxy credentials to the origin or rewrite `407` as `401` in logs during investigation.

## 5. Permissions do not stop at roles or scopes

A user with role `CUSTOMER` and an `orders:read` token should still only read orders within their policy scope.

### 5.1. RBAC, ABAC, and resource-level checks

| Mechanism | Question asked | Strengths | Common limitations |
|---|---|---|---|
| **RBAC** (*Role-Based Access Control*) | Which role may perform which action? | Easy to organize general permissions by role | Broad roles are insufficient to decide access on a specific object |
| **ABAC** (*Attribute-Based Access Control*) | Do subject/resource/context attributes satisfy policy? | Expresses tenant, state, time, authentication level | Requires well-tested and well-governed policies |
| **Ownership check** | Does the resource belong to or is it shared with the principal? | Protects personal/organizational data | Ownership alone may be insufficient for admins, delegates, or other policies |
| **Scope/permission** | Does the token/principal have permission for the requested action? | Restricts permissions granted to client/service | Scope usually does not prove ownership of individual records |

An illustrative rule:

```text
canReadOrder(principal, order) =
    principal.isAuthenticated
    AND principal.permissions.contains("orders:read")
    AND principal.tenantId == order.tenantId
    AND (
         principal.id == order.customerId
         OR principal.roles.contains("TENANT_SUPPORT")
    )
```

This is **pseudocode** and does not describe an entire production policy. The `TENANT_SUPPORT` role is still constrained by tenant; another policy might also require account status or MFA.

### 5.2. Avoiding BOLA/IDOR: do not trust IDs in the URL

A classic flaw is **Broken Object Level Authorization (BOLA)**, often referred to in certain contexts as **IDOR**:

1. Alice logs in legitimately.
2. Alice calls `GET /v1/orders/812` and receives her own order.
3. Alice changes the URL to `GET /v1/orders/813`, where 813 is Bob's order.
4. The server only checks that the token is valid, **fails to check owner/tenant**, and returns `200` containing Bob's data.

Here, **authentication worked properly, while authorization failed**.

How to protect:

- Check permissions **on the server** for every operation and every object.
- Scope data queries by tenant/owner where appropriate, avoiding fetching arbitrary objects and forgetting the check.
- Do not trust `userId`/`tenantId`/role sent in unprotected query parameters, bodies, or headers.
- Apply the same policy to **GET, PATCH, DELETE, export, file download, bulk APIs**, and other indirect endpoints.
- Also check **field/property-level permissions** when sensitive data cannot be returned in full.

Hiding a “Delete order” button in the client is only **UI experience**, not an access control. An API caller can send requests directly using cURL or a script.

### 5.3. Permissions must be re-evaluated when state changes

For example, a user is allowed to edit an order when `state=DRAFT`, but not after `state=SHIPPED`. Authorization can depend on the **current state of the resource**, not just the token at login time.

If two requests update concurrently, policy checks must be combined with data consistency controls such as transactions/conditional requests (e.g., `If-Match` when supported by the API) to avoid **time-of-check vs. time-of-use** bugs. A valid token does not guarantee the data has not changed since the previous check.

## 6. Access token, JWT, OAuth 2.0, and OpenID Connect

These terms are related but **not synonymous**:

| Concept | Role | What not to infer |
|---|---|---|
| **Access token** | Credential used by a client to access a protected resource | Does not guarantee a user is present or that the token is always a JWT |
| **Bearer token** | Token usable by possession under the Bearer scheme | Does not establish identity or scope until verified |
| **JWT** | Token format containing claims represented per the JWT standard | Successfully parsing the payload does not mean the token is trustworthy |
| **OAuth 2.0** | Framework for authorization and delegated limited access | Not a complete user identity authentication protocol on its own |
| **OpenID Connect (OIDC)** | Identity layer on top of OAuth 2.0 for authentication | An ID token is not by default used as an access token to call APIs |
| **Session ID** | Reference to a server-managed session | Not proof of unlimited permission across all resources |

OAuth 2.0 can issue an access token to an **application/service** with **no interactive user**, such as the client credentials flow. Therefore, a valid access token does not necessarily map to an end user.

### 6.1. JWT is a format; it does not automatically turn claims into truth

When a JWT is used as an access token, the receiving server must verify it according to the security contract, typically checking:

1. **Signature/token protection** and keys from a trusted issuer source.
2. Allowed **issuer** (`iss`).
3. Correct **audience** matching the target API (`aud`) when specified.
4. **Timestamps**: expiration `exp`, not-before `nbf` if present, with controlled clock skew tolerance.
5. Appropriate and allowed **algorithm/token type**, never trusting an algorithm self-declared by the token to bypass verification.
6. **Additional policy**: scope, permissions, tenant, revocation status, or related conditions.

For opaque tokens, the server can validate via lookup/introspection or another system-defined mechanism. **Do not assume every access token is a JWT** and split on dots to trust its claims.

### 6.2. Scope is not the final decision

A token with scope `orders:read` may allow the **client to request** reading orders, but the resource server must still verify **which orders** the caller is allowed to read. Scope limits the token; resource policy determines actual permissions.

Do not use an **ID token** from OIDC as a credential to call a resource API merely because it is also a JWT. An ID token is issued to prove an authentication event to a client under the OIDC contract; a resource API normally expects an **access token** targeted to that API's audience.

### 6.3. MFA and step-up

A principal authenticated with a password might be allowed to view a profile but **lack sufficient authentication assurance** to change a bank account number. The system may require MFA or re-authentication (*step-up*) per policy.

This is an example of authorization depending on **authentication assurance**; it is not “log in once and every action is allowed forever.” Authentication level, session, authentication timestamp, and additional factors must be evaluated per the specific protocol/application, not inferred from an arbitrary client-sent header.

## 7. Cookies, CSRF, and CORS: easily confused boundaries

### 7.1. Automatically attached cookies can create CSRF risk

In web applications using session cookies, browsers can automatically attach cookies to matching requests per cookie policy. If a state-changing endpoint only checks the session **without proper CSRF protection**, an untrusted page can cause the user's browser to send an unintended request.

Commonly combined mitigations:

- Use `SameSite` aligned with login flows and cross-site requirements.
- Include a **CSRF token** or validate `Origin`/`Referer` per application design for state-changing requests.
- Do not use `GET` for operations with side effects like deleting or transferring funds.
- Do not loosen CORS and cookie settings just to make requests from any origin “work.”

**SameSite does not replace all CSRF controls**, and `HttpOnly` prevents direct JavaScript cookie reading but does not by itself prevent a request from carrying the cookie.

### 7.2. CORS is not authorization

**CORS** is a browser mechanism restricting JavaScript at one origin from accessing cross-origin resources according to response header policies. It is **not** an API authentication or authorization system.

Example headers:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

They may be part of a configuration allowing a specific frontend to read responses with credentials under browser rules, but they do not assert that the user is authorized to read `/v1/orders/812`. The API must perform AuthN/AuthZ **independently on the server**.

Do not use `Access-Control-Allow-Origin: *` with credentialed browser requests; that combination is rejected by browsers for reading responses under credentials mode. Restricting CORS alone also does not stop non-browser clients from sending requests to the API.

### 7.3. OPTIONS preflight is not “user login failed”

Browsers may send a **CORS preflight** using `OPTIONS`, such as before a `PATCH` request with `Authorization`. Preflight queries the server for cross-origin policy and **normally does not carry the main request's credentials**. If a gateway requires a token for every OPTIONS request without accounting for preflight, the frontend may see a CORS error before the actual request is even sent.

Proper preflight configuration does not mean “disable authentication for every internal OPTIONS endpoint”; request types and application policies must be distinguished.

## 8. Trust boundaries: proxies, gateways, and multi-hop authentication

Production systems commonly look like:

```text
Browser / SDK
    |
    | HTTPS + cookie or Bearer token
    v
CDN / API Gateway  -----> verify token, rate limit, WAF
    |
    | protected internal request with trusted principal info
    v
Application Origin -----> check action/resource/tenant permissions
    |
    v
Database / downstream service
```

A gateway **can** validate an access token and pass identity context to downstream services. However:

- The origin must only trust identity headers **generated by a trusted gateway**, over a protected transport path.
- The gateway must strip or overwrite client-supplied identity headers, such as `X-User-ID`, if the system uses them internally.
- The origin must still enforce **resource-level authorization**, because the gateway usually does not know the owner/tenant/state of every order.
- Service-to-service calls may need separate authentication (mTLS, workload identity, or appropriate tokens) rather than assuming internal networks are always safe.
- If the gateway itself generates `401`/`403`, the response may use HTML or Problem Details different from the origin; clients must inspect the actual received status and `Content-Type`.

**Do not confuse `Authorization` with `Proxy-Authorization`.** The first carries credentials for the target resource under the appropriate scheme; the second is for authenticating with a proxy. Do not arbitrarily forward credentials to upstreams or other origins.

### 8.1. Redirects can leak credentials

Suppose a client calls `https://api.example.test/v1/orders/812` with a Bearer token. A `302 Found` response returns:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The client must not **blindly reuse credentials** toward a new origin. Scheme, host, port, redirect policy, and HTTP library behavior must be checked. For sensitive APIs, auto-follow redirects can be disabled so the application decides whether to send a new request.

### 8.2. Do not assume the status code identifies which layer generated the response

A `401` could be generated by the origin, API gateway, or a front-end authentication layer. A `403` could come from the origin's authorization policy or a WAF. A `404` could come from routing/proxy rules or resource masking.

To investigate, use request IDs, traces, and access-controlled logs at each hop; **a status code alone does not prove which component checked permissions**.

## 9. Caching, content negotiation, and authenticated responses

### 9.1. Avoid shared caching of personal data

An authenticated response may contain user-specific data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"id":812,"customerId":"alice","state":"PAID"}
```

This illustrates a policy **preventing storage** with `no-store` (and marking data for private caches only with `private`); in practice, choose directives suited to the data type and security requirements. Do not set `public, max-age=3600` on sensitive data just to reduce server load.

Responses to requests containing `Authorization` follow specific rules for shared caches; do not rely on a simplistic assumption that “having a token guarantees every cache is safe.” Design cache keys, `Cache-Control`, `Vary`, and reuse conditions in accordance with HTTP caching semantics.

### 9.2. 304 does not replace authorization checks

`304 Not Modified` applies only to conditional requests and cached representations. It is **not an authentication-succeeded status** and does not allow a cache to serve Alice's private representation to Bob.

If a client sends a conditional GET with credentials:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DUOC_CAP>
If-None-Match: "order-812-v3"

```

The server/cache must still satisfy access-control and caching rules before returning/applying `304`. If credentials are invalid or the caller lacks permission, do not use validators to bypass AuthN/AuthZ.

### 9.3. Content negotiation does not alter security decisions

A client may send `Accept: application/json` or `Accept-Language: vi`, but these headers relate only to representation/format/language. They **do not grant additional permissions**.

Error responses can use `Content-Type: application/problem+json` (RFC 9457); if a proxy returns HTML when blocking a request, the client needs a safe fallback branch. Error codes and types used for machine logic should remain stable even when `title`/`detail` are localized.

## 10. Java 11+ example: safely reading 200/401/403 on the client

The snippet below uses `java.net.http.HttpClient` to call an API with a token read from a hypothetical `ACCESS_TOKEN` environment variable. This illustrates syntax and response classification; it is not a login or token issuance system.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CallProtectedOrderApi {
    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("ACCESS_TOKEN is not configured for the test environment.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");

            System.out.println("HTTP status: " + status);
            if (status == 200) {
                System.out.println("Representation returned; validate "
                        + "Content-Type and schema before use.");
                // Example only: do not print JSON that may contain sensitive data.
            } else if (status == 401) {
                System.out.println("Missing or invalid credential.");
                System.out.println("WWW-Authenticate: "
                        + response.headers().allValues("WWW-Authenticate"));
                // Follow supported authentication mechanism; do not retry infinitely.
            } else if (status == 403) {
                System.out.println("Request denied by authorization policy.");
                // Do not assume simply refreshing the token will suffice.
            } else if (status == 404) {
                System.out.println("Resource not found or masked.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Redirect/cache status; do not forward token "
                        + "to an unverified Location.");
            } else {
                System.out.println("Handle per HTTP status and API contract.");
            }

            if (status >= 400) {
                System.out.println("Error media type: " + contentType);
                // Parse Problem Details when Content-Type matches; do not
                // assume gateway bodies are always JSON.
            }
        } catch (IOException e) {
            System.err.println("Network/response reading error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Operation interrupted.");
        }
    }
}
```

Key takeaways:

1. `HttpClient.send()` does not automatically throw an exception merely because the HTTP status is `401`/`403`/`404`; the application **must inspect the status**.
2. `WWW-Authenticate` can contain multiple challenges/values; do not parse by naively splitting on commas if real processing is needed.
3. Do not print tokens, cookies, or full sensitive response bodies to the console.
4. On `401`, handling may involve requesting/refreshing credentials via an authorized flow; **do not** infinitely retry with the same invalid token.
5. On `403`, **swapping in a higher-privileged token** is not an automatic fix; the authorized permission-granting flow and policy must be respected.
6. If DNS/TLS/connection timeout occurs, no HTTP response may have been received at all. Do not map network exceptions to `401` or `500`.

`BodyHandlers.ofString()` buffers the body into memory; the example suits small API responses. For large bodies or streaming, use appropriate body handlers/read limits and release resources properly.

### 10.1. Server-side pseudocode: authenticate first, authorize per object

```text
handle GET /v1/orders/{orderId}:
    credential = extractCredential(request)
    if credential is missing:
        return 401 + WWW-Authenticate challenge

    principal = authenticateAndValidate(credential)
    if principal is invalid:
        return 401 + WWW-Authenticate challenge

    order = repository.findInTenant(orderId, principal.tenantId)
    if order is absent:
        return 404                    # avoid leaking cross-tenant existence

    if not policy.canReadOrder(principal, order):
        return 403 or masked 404      # per disclosure policy

    representation = serializeAllowedFields(order, principal)
    return 200 + representation
```

This is **pseudocode** illustrating boundaries. A production API must handle data errors, race conditions, field-level permissions, support/admin policies, auditing, tenant validation, and all other access paths. If a request needs no authentication because it is a public resource, the authentication branch differs, but the access policy must still be explicitly decided.

## 11. Practicing with cURL

The URLs are illustrative only; substitute test endpoints and credentials you control. The syntax below is for Unix shells; do not store real tokens directly in lesson files.

```bash
# Without sending credentials: observe status and WWW-Authenticate.
curl --http1.1 -i https://api.example.test/v1/orders/812

# Send token from environment; be careful to protect the variable value.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# Same credential, requesting an order outside permission scope.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/999

# Try a write action on a test endpoint.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Deliver in the afternoon"}' \
  https://api.example.test/v1/orders/812

# Observe redirect without auto-following to an unfamiliar host.
curl --http1.1 -i https://api.example.test/old-path
```

When testing:

- Use `-i` to view the actual status, `WWW-Authenticate`, `Content-Type`, and error body.
- Compare **the same principal across multiple objects** to see that authorization depends on the resource.
- Compare **the same object across multiple actions/methods** to see that read/write permissions differ.
- Do not share logs containing `Authorization`, cookies, tokens, or user data.
- Avoid enabling `-L` when sensitive credentials are present unless you understand cURL's redirect/header-forwarding rules.
- Environment variables are only an illustration for supplying secrets; in production systems, use proper secrets management and check exposure risks via shell history/processes/logs.

## 12. Real-world mistakes to avoid

| Mistake | Why it is dangerous/wrong | Corrective principle |
|---|---|---|
| “Logged in means able to view every object.” | AuthN does not automatically grant AuthZ | Check action + object + tenant |
| “Having `orders:read` reads every order.” | Scope does not include ownership/context | Constrain permissions at the resource level |
| Trusting request-sent `userId`/role | Callers can self-declare any identity | Use the authenticated principal |
| Using `401` for all permission-denied errors | 401 means an authentication challenge | Distinguish 401/403/404 |
| Returning `403` with cross-tenant owner details | Leaks resource existence and private data | Use an appropriate masking policy |
| Omitting `WWW-Authenticate` on `401` | Violates HTTP authentication semantics | Send an appropriate challenge |
| Assuming Basic Base64 is secure encryption | Easily reversible | Use TLS, secrets management, appropriate schemes |
| Parsing JWT and trusting `role=admin` | Claims are unverified | Verify signature, issuer, audience, expiry, policy |
| Using OIDC ID token instead of access token for APIs | Wrong token purpose | Use an access token targeted to the resource server |
| Using CORS as a control to block all clients | CORS is primarily enforced by browsers | Enforce AuthN/AuthZ on the server |
| Cookie has `HttpOnly` so CSRF is impossible | Cookies can still be sent automatically | Apply appropriate CSRF/SameSite/Origin policies |
| Trusting client-sent `X-User-ID` through a gateway | Bypasses trusted authentication source | Strip/overwrite headers at the trust boundary |
| Caching private responses as public | Can leak data across users | Use proper `Cache-Control` and cache keys |
| Auto-following redirects with tokens to other hosts | Credentials can leak | Check Location/origin/redirect policy |
| Returning `200` login HTML for APIs missing tokens | Clients may treat the API request as successful | Clearly separate browser navigation vs. API errors |

## 13. Exercises in analyzing HTTP status and permissions

**Scenario A — No authentication credentials**

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Question: What is the server asking to be supplied? Can you infer the user lacks permission to edit the order?

**Scenario B — Valid token, insufficient permission**

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_HOP_LE_NHUNG_THIEU_QUYEN>

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Question: Is this an authentication or authorization failure? Should the client continuously retry with the same token?

**Scenario C — Changing the ID in the URL**

```text
Alice has a valid token with scope orders:read.
GET /v1/orders/812: order belongs to Alice, 200 OK.
GET /v1/orders/813: order belongs to Bob, server also returns 200 and Bob's info.
```

Question: Which step has the vulnerability? Does hiding the link to order 813 on the client solve it?

**Scenario D — Web API and cookies**

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: session=<SESSION_ID>
Content-Type: application/json

{"newEmail":"new@example.test"}
```

Question: Is a valid session enough to skip CSRF protection? Does CORS replace profile-editing authorization?

**Scenario E — Caching and another user**

```text
Alice GET /v1/orders/812 -> 200 OK containing private data.
A shared cache serves that body to Bob at the same URI.
```

Question: What problem is this, and which controls need to be reviewed?

**Scenario F — Gateway returns 401**

```text
Client receives 401 + WWW-Authenticate.
Application origin has no record of the request.
Gateway has an access token verification module.
```

Question: Where might the error have originated? How should you investigate?

**Answers and explanations:**

1. **A:** This is an **authentication challenge**: a Bearer-scheme credential is required. Nothing can be concluded about order-editing permissions yet because the request is a `GET` without a valid principal.
2. **B:** Assuming the token is valid, this is an **authorization failure**. `403`/`insufficient_scope` indicates insufficient permission scope; do not infinitely retry with the same token.
3. **C:** **BOLA/IDOR**, caused by missing object/ownership/tenant-level authorization. Hiding links on the client does not protect the API.
4. **D:** No. A session cookie can still be attached to unintended requests in browser contexts; appropriate CSRF controls and server-side authorization are required. CORS does not replace those steps.
5. **E:** This is likely a data leak caused by **misconfigured shared caching**. Check `Cache-Control`, cache key, `Vary`, session/Authorization handling, and resource policies.
6. **F:** The gateway can generate `401` before the origin. Check the challenge, gateway authentication logs/traces/request ID, token conditions, and routing; do not assume the origin denied it.

## 14. Checklist from request to response

1. **Identify resource type:** public or protected; requires user or service identity?
2. **Use an appropriate credential channel:** Bearer/Basic/session/mTLS/API key per contract and secure transport.
3. **Do not trust self-declared identifiers:** name, email, userId, tenantId, or role in the request do not prove identity.
4. **Validate credentials properly:** issuer, audience, validity, signature/session, revocation, and intended purpose where applicable.
5. **Establish a trusted principal:** distinguish end users, applications, and service accounts.
6. **Check permissions per action + resource + context:** role/scope is only one part; tenant/owner/state still matter.
7. **Choose the right status:** `401` with `WWW-Authenticate` when authentication is needed; `403` when denied; `404` when missing/masked; `407` for proxy authentication.
8. **Do not leak data in denial responses:** do not disclose owner, secrets, tokens, stack traces, or details of masked resources.
9. **Protect cookies/browsers:** SameSite, Secure, HttpOnly, CSRF, and CORS per their proper roles and policies.
10. **Respect gateway–origin trust boundaries:** only trust context coming from protected components; enforce permissions at the origin/service.
11. **Control redirects and caching:** do not send credentials to unfamiliar origins; do not use shared caches for personal data.
12. **Read status/headers/body fully and handle network errors:** `Content-Type` may differ from expectations; timeouts are not `401` or `403`.
13. **Verify denial paths too:** `401`/`403`/`404` statuses can be generated by the gateway, WAF, or origin; use access-controlled telemetry.
14. **Write authorization tests:** same principal across multiple objects, same object across multiple methods, different tenants, missing/invalid/expired tokens, and nonexistent resources.

**Conclusion:** **Authentication establishes a trusted principal; authorization restricts what that principal is allowed to do.** A valid token does not guarantee permission on every individual record. HTTP expresses outcomes via `401`/`403`/`404`/`407` along with appropriate headers, but real security comes from **proper credential verification**, **action- and resource-level policies**, **tenant/owner controls**, and **trust boundaries** from client through proxy to origin.
