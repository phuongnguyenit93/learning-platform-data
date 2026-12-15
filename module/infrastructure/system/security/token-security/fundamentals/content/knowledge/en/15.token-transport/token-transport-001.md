# Authorization header

## 1. The Authorization header in the token lifecycle

In the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson answers the question: **after a client receives a valid access token, how must the client present the token to an API to limit credential exposure and allow the resource server to verify permissions accurately?**

For an OAuth 2.0 bearer access token, the client typically sends the credential in the HTTP **Authorization header** over HTTPS:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

In contrast, the following approach **should not be used**:

~~~http
GET /api/orders/order-721?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: orders.example.com
~~~

URLs readily appear in access logs, reverse proxies, browser history, bookmarks, shared links, and analytics systems. HTTPS protects content in transit between TLS endpoints, but it **does not prevent a proxy or server from logging the URL after TLS termination**.

**Principle:** For OAuth bearer access tokens, prefer `Authorization: Bearer <token>` over HTTPS; do not place tokens in query parameters, paths, fragments, or links. However, **the header still contains a secret**, so token storage, logging, redirects, and forwarding must be protected.

### Learning Objectives

Learners should be able to:

1. Understand the structure of the Authorization header, auth-scheme, and credentials.
2. Distinguish between Bearer, Basic, DPoP, Proxy-Authorization, and session cookies.
3. Understand verification of JWT/opaque tokens, issuer, audience, scope, timestamps, and resource-level authorization.
4. Send the Authorization header properly across browsers, backends, Spring Security, proxies, and CORS.
5. Handle HTTP 401, 403, and WWW-Authenticate with accurate semantics.
6. Identify token leakage, header injection, faulty parsers, duplicate headers, and replay attacks.

## 2. HTTP Authorization Syntax

HTTP Semantics (RFC 9110) specifies that the Authorization field carries authentication credentials sent to the **origin server**:

~~~http
Authorization: <auth-scheme> <credentials>
~~~

The following examples are **independent**, not three headers sent in the same request:

~~~http
Authorization: Bearer <OAUTH_ACCESS_TOKEN>
Authorization: Basic <BASE64_ENCODED_CLIENT_CREDENTIALS>
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
~~~

The **auth-scheme** indicates how the credential should be verified. The credential part does not share the same semantics across every scheme. You cannot treat the string after the colon as a generic JWT and attempt to decode it.

### 2.1. The OAuth 2.0 Bearer scheme

Under RFC 6750, Bearer is presented in the following format:

~~~http
Authorization: Bearer <ACCESS_TOKEN>
~~~

A bearer token has the property that **any party in possession of the token string can present it** within its valid scope, lifetime, and remaining conditions, unless additional constraints are bound to it. An access token may be:

- **JWT access token:** can be verified locally using its signature and validated claims.
- **Opaque access token:** does not require a client-readable structure; the resource server typically uses token introspection or an agreed trust mechanism.

The `b64token` syntax name in RFC 6750 **does not require every bearer token to be a Base64 string with a payload to decode**. A JWT typically contains dots, yet **a three-part string does not by itself prove that it is a valid JWT token**.

### 2.2. Case sensitivity and whitespace

| Component | Rule |
|---|---|
| Field name `Authorization` | Case-insensitive per HTTP |
| Auth-scheme `Bearer` | Case-insensitive |
| **Access token value** | Must be preserved verbatim; do not arbitrarily change casing |
| Whitespace | Client emits canonical form with a space between scheme and credential; server uses a grammar-compliant parser |
| Multiple credentials or duplicate headers | Do not automatically merge or arbitrarily pick one credential |

Incorrect example:

~~~javascript
// WRONG: corrupts the token value even though the scheme name is case-insensitive.
const normalized = authorizationHeader.toLowerCase();
~~~

Do not strip dots from the token, URL-decode multiple times, or use a parser that only splits the string at the first space.

### 2.3. Authorization vs. Proxy-Authorization

~~~http
Authorization: Bearer <API_ACCESS_TOKEN>
Proxy-Authorization: Basic <PROXY_CREDENTIALS>
~~~

`Authorization` targets the **origin/resource server**. `Proxy-Authorization` is used to authenticate to an HTTP proxy when required by the protocol. Do not send a token intended for the Orders API in Proxy-Authorization, or use proxy credentials in place of an access token.

## 3. Flow from Authorization Server to Resource Server

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Wants to view order
    C->>AS: OAuth authorization/token flow
    AS->>AS: Validate grant, client, and issuance policy
    AS-->>C: Access token for Orders API
    C->>RS: Authorization: Bearer token
    RS->>RS: Verify token, issuer, audience, scope
    RS->>RS: Check Alice's permission on order-721
    alt Authorized
        RS-->>C: 200, authorized data
    else Token missing or invalid
        RS-->>C: 401 and Bearer challenge
    else Insufficient permissions
        RS-->>C: 403 or 404 per policy
    end
~~~

The **Authorization Server** issues the token, the **client** holds and presents it, and the **resource server** validates the credential before making an authorization decision on a specific resource/action. The Authorization header is a **transport channel**; it does not by itself define which objects the principal may read.

### 3.1. Example JWT access token claims

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893492000,
  "nbf": 1893492000,
  "exp": 1893492900,
  "jti": "example-at-73"
}
~~~

This is only an **illustrative payload**, not a signed JWT. The resource server must:

1. Verify the JWT signature using a trusted key and algorithm, or validate an opaque token via introspection.
2. Match `iss`, `aud`, and token type/profile against the current system.
3. Validate `exp`, `nbf`, `iat` conditions, and TTL according to the profile.
4. Verify that scope/permissions match the requested action.
5. Check principal, tenant, ownership, or relationship with the specific resource.
6. Check status/revocation if required by the architecture.

**Do not trust claims merely because the JWT payload can be decoded.** A token for the Inventory API is not automatically valid at the Orders API, even if both share the same issuer.

### 3.2. Scope alone does not prove object-level authorization

~~~text
Access token:
    sub = alice-123
    aud = https://orders.example.com
    scope = orders:read

GET /api/orders/order-999

order-999 belongs to Bob and is not shared with Alice.
=> DENY per resource authorization, even though the bearer token is completely valid.
~~~

Omitting object-level checks can lead to **BOLA/IDOR**. Transporting a credential properly cannot fix a broken authorization policy.

## 4. Basic at the token endpoint differs from Bearer at the resource server

### 4.1. Confidential client using Basic to request an access token

A confidential client can authenticate to the Authorization Server via HTTP Basic under OAuth 2.0:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <ENCODED_CLIENT_ID_AND_CLIENT_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
~~~

The Basic value is only a placeholder. **Base64 is encoding, not encryption**, so the client secret must be kept in a backend secret store and transmitted over TLS. The Authorization Server must authenticate the client and check the grant type, scope, and resource/audience before issuing a token.

After receiving an access token for the Inventory API, the client calls the API:

~~~http
GET /api/inventory/items HTTP/1.1
Host: inventory.example.com
Authorization: Bearer <ACCESS_TOKEN_FOR_INVENTORY>
~~~

The **client secret** authenticates the client at the token endpoint; the **access token** is used to call the resource server. The fact that both can appear in the HTTP Authorization header does not give them the same purpose.

### 4.2. Refresh tokens belong at the token endpoint

A refresh token is normally sent to the **token endpoint** in the OAuth 2.0 POST body:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=shop-web
~~~

This is an **illustrative public client request**. A confidential client must authenticate using its registered method. The Authorization Server must verify that the refresh token belongs to the right client/grant, is unexpired, is not revoked, does not exceed the granted scope, and enforces rotation or sender constraints where appropriate.

Do not use a refresh token as a credential for the Orders API:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <REFRESH_TOKEN>
~~~

The Orders API must reject tokens of the wrong type or purpose. A leaked refresh token can allow obtaining new access tokens throughout the grant lifetime, so it generally requires stricter protection.

### 4.3. An ID token does not replace an access token either

An OIDC **ID token** is intended for the client to verify the login result and typically has the client as its audience. A validly signed ID token is **not** a bearer access token issued for the Orders API. The resource server must check token type/profile and audience, not just the signature.

## 5. Why is the Authorization header preferred over URLs or request bodies?

RFC 6750 describes presenting bearer tokens via the Authorization header, a form-encoded body under restricted conditions, and a URI query parameter for compatibility reasons. **The header is the preferred method**; passing a bearer access token in a query string is not recommended and should be avoided in modern designs.

| Location | Example | Assessment |
|---|---|---|
| **Authorization header** | Bearer access token | **Preferred** over HTTPS |
| **Query string** | Query parameter named access_token | **Do not use** because it leaks easily through URLs |
| **Path** | Path containing the token value | **Do not use**; paths are routinely logged |
| **Fragment** | `#` followed by access token | Not sent to server over HTTP, but visible to browser/JS |
| **Form body** | `access_token` as a form parameter | RFC 6750 describes limited compatibility; discouraged instead of header |
| **Cookie/session** | Session cookie | Different session mechanism from Bearer header; requires CSRF protection |

### 5.1. Where are URLs recorded?

~~~text
https://orders.example.com/api/orders/721?access_token=<SECRET>
https://orders.example.com/api/token/<SECRET>/orders
~~~

These strings can appear in:

- Reverse proxy, CDN, WAF, API gateway, and web server access logs.
- Browser history, bookmarks, screenshots, and copied URLs.
- APM, error reporting, analytics, and distributed tracing tools.
- Support tickets, chat messages, link preview software, and shell history.
- Certain `Referer` cases depending on origin, policy, and browser behavior.

**HTTPS does not stop a TLS-terminating system from reading the URL and logging it.** Every observability layer must be protected, but the first step is never sending access tokens in URLs.

### 5.2. Fragment and Referer: technical distinction

~~~text
https://app.example.com/callback#access_token=<SECRET>
~~~

Browsers normally **do not send the fragment in an HTTP request**, and the fragment is also excluded from the `Referer` header under HTTP rules. However, JavaScript, history, bookmarks, screenshots, and URL-collecting SDKs can still access the fragment.

Some legacy OAuth flows placed access tokens in the fragment. Modern applications should prefer **Authorization Code + PKCE** instead of new designs based on the implicit flow.

Regarding `Referer`, many modern browsers use a default policy similar to **strict-origin-when-cross-origin**, so cross-origin requests usually include only the origin. One should not claim that every click forwards the entire query string. **Even so, a referrer policy does not eliminate risks from logs, history, bookmarks, and link-sharing.**

### 5.3. Do not present multiple tokens via multiple methods simultaneously

~~~http
GET /api/orders/order-721?access_token=<TOKEN_B> HTTP/1.1
Host: orders.example.com
Authorization: Bearer <TOKEN_A>
~~~

RFC 6750 requires clients not to use multiple methods to present a bearer token in the same request. If the server arbitrarily chooses token A or B, credential confusion can occur. An API should declare a single explicit credential channel and not fall back to query parameters when the header is missing.

## 6. The Authorization header parser must be strict

### 6.1. Recommended behavior table

| Request | Handling |
|---|---|
| Missing Authorization | 401/challenge when the endpoint requires bearer |
| Syntactically valid Bearer token | Proceed to token validation |
| Header contains only Bearer, missing token | Reject |
| Basic on an endpoint that only accepts Bearer | Do not treat Basic as a bearer token |
| Malformed credential | Reject; do not auto-correct |
| Two Authorization headers with different values | Reject as ambiguous; do not merge and pick one |
| Multiple schemes or comma-separated tokens | Do not accept as a single bearer credential |
| Oversized header | Enforce limits at gateway/server |
| Well-formed JWT with invalid signature | Reject during validation |

Header names may be encoded in lowercase in HTTP/2 and HTTP/3. That does not change the meaning of Bearer, but **the token value must still be preserved verbatim**.

### 6.2. Avoid manual string splitting

~~~java
// WRONG: prone to null errors, missing tokens, wrong schemes, or ambiguous headers.
String token = request.getHeader("Authorization").split(" ")[1];
~~~

A naive hand-rolled parser may also overlook duplicate headers, whitespace, overly long tokens, and grammar-invalid values. **Use a battle-tested framework resolver** instead of manual parsing.

### 6.3. Systems with multiple proxies

~~~text
Client
  |
  | Authorization: Bearer <TOKEN>
  v
CDN / WAF / API Gateway
  |
  | Policy-controlled header forwarding
  v
Ingress / Reverse Proxy
  |
  | Protected headers and identity context
  v
Orders API
~~~

Do not blindly trust **X-User-Id**, **X-Tenant-Id**, **X-Role**, or **X-Forwarded-Authorization** headers sent by an internet caller. If a gateway forwards internal identity context, spoofed client values must be stripped, integrity must be protected, and direct API access bypassing the gateway must be blocked.

## 7. HTTP 401, 403, and WWW-Authenticate

**WWW-Authenticate** is an HTTP response header describing an authentication challenge. For OAuth bearer:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
~~~

If an access token was presented but is invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
~~~

If the token is valid but lacks sufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
~~~

### 7.1. Distinguishing errors

| Situation | Typical Result |
|---|---|
| Missing credential on a protected endpoint | **401** with appropriate challenge |
| Expired token, invalid signature, wrong issuer/audience, inactive opaque token | **401**, `invalid_token` when appropriate |
| Malformed header, conflicting presentation methods | **400** or `invalid_request` per contract |
| Valid token lacking required scope | **403**, `insufficient_scope` when appropriate |
| Token has sufficient scope but lacks object permission | **403**, or **404** if policy requires hiding existence |
| Rate limit exceeded | **429** per rate limiting |

The name HTTP **401 Unauthorized** is historical; in practice it relates to requiring valid authentication credentials. Do not return **WWW-Authenticate: Basic** if the API only supports Bearer, because browsers may display an unintended Basic authentication prompt.

Do not reflect raw tokens, client secrets, or sensitive metadata into `error_description`, response bodies, or logs. **Neither 401 nor 403 may become an oracle for probing resources belonging to another tenant.**

## 8. Browser Fetch and CORS when sending Authorization

Browser JavaScript can call a resource server using the Fetch API and attach a Bearer header:

~~~javascript
async function loadOrder(accessToken, orderId) {
  const baseUrl = "https://orders.example.com";
  const url = baseUrl + "/api/orders/" + encodeURIComponent(orderId);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    },
    redirect: "error"
  });

  if (response.status === 401) {
    throw new Error("Invalid or expired token");
  }
  if (response.status === 403) {
    throw new Error("Not authorized for this order");
  }
  if (!response.ok) {
    throw new Error("Unable to read order");
  }
  return response.json();
}
~~~

This snippet focuses on **how the credential is transmitted**. The access token must come from a valid OAuth flow and be stored according to the client architecture; token issuance, refresh, and redirect handling are not shown in this example.

**Do not attach tokens to requests targeting arbitrary origins.** HTTP interceptors or wrappers must only use tokens with resource servers matching the expected audience/allowlist. Input that looks like a valid URL does not prove it is a trustworthy token recipient.

### 8.1. CORS OPTIONS preflight

`Authorization` is not a CORS-safelisted request header. For a cross-origin Fetch containing an `Authorization` header, the browser typically sends an **OPTIONS preflight**:

~~~http
OPTIONS /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

If the origin, method, and header are allowed:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin
~~~

**Preflight requests normally do not carry a bearer access token.** If the gateway requires every OPTIONS request to include `Authorization`, the browser may be unable to send the main request. Handle preflight according to appropriate origin/route policies, while **still enforcing authentication on the actual GET/POST request**.

### 8.2. CORS is not authentication

CORS primarily governs whether JavaScript in a browser is allowed to read a cross-origin response. Non-browser HTTP clients are not blocked by CORS. Even when the origin `shop.example.com` is on the allowlist, the resource server must still validate the token and resource/action permissions.

When requests also carry cookies or session credentials, **Access-Control-Allow-Credentials**, specific allowed origins, and cookie attributes must be defined according to the threat model. Do not treat a valid `Origin` header as proof of authorization.

### 8.3. Redirects can leak credentials

Suppose an HTTP client uses a Bearer token to call:

~~~text
GET https://orders.example.com/api/orders/721
Authorization: Bearer <ORDERS_TOKEN>

302 Location: https://other.example.net/collect
~~~

Different browsers and HTTP libraries have different rules for keeping or stripping `Authorization` on redirects, especially across origins. **Do not assume every client always strips or always preserves the header.** For sensitive requests, restrict redirects, validate destinations, and ensure tokens are never forwarded to origins outside an allowlist.

Do not place access tokens in a `Location` response header or another link URL to work around a client's inability to add headers.

## 9. BFF, sessions, and cases where browsers cannot add headers directly

### 9.1. Backend-for-Frontend

In web applications with a backend, the **BFF** architecture can keep OAuth access/refresh tokens on the server side while the browser uses a protected session cookie to call the BFF:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as Backend-for-Frontend
    participant AS as Authorization Server
    participant API as Orders API
    U->>B: View order
    B->>F: Request with session cookie
    F->>F: Validate session and CSRF where applicable
    opt Need to obtain or refresh access token
        F->>AS: OAuth token request with proper grant
        AS-->>F: Access token with proper audience
    end
    F->>API: Authorization: Bearer <ACCESS_TOKEN>
    API->>API: Validate token and resource authorization
    API-->>F: Authorized data
    F-->>B: Business response without OAuth token
~~~

Session cookies must be configured with **Secure**, **HttpOnly**, **SameSite**, and appropriate domain/path scope. The BFF must still defend against CSRF, session fixation, and XSS-driven actions using the active session. `HttpOnly` prevents JavaScript from reading the cookie directly, but **it does not stop malicious scripts from sending requests under the existing session**.

### 9.2. File downloads and images

HTML anchor/image tags generally do not let developers arbitrarily attach an `Authorization` header the way the Fetch API does. Do not work around this by putting the access token in the URL:

~~~javascript
// WRONG: creates a URL containing a bearer token.
window.open("/api/reports/monthly.pdf?access_token=" + accessToken);
~~~

Valid approaches:

1. **Fetch with Authorization:** receive a Blob response and create an object URL for the authorized download. The Blob URL does not directly contain the bearer token, though the downloaded data still needs protection.
2. **BFF/session cookie:** the browser opens a same-origin URL, and the BFF authenticates the session, checks permissions, and calls the service/storage using a server-side token.
3. **Restricted pre-signed URL:** if storage requires a direct link, issue a capability after authorization checks, scoped to a specific resource, specific action, and short lifetime.

**A pre-signed URL is also a credential-bearing secret in a URL**; it carries risks of logging, sharing, previews, and history and requires protection. It is distinct from placing a **broad-privilege OAuth access token** in a query string. Do not treat the existence of pre-signed URLs as justification for putting bearer tokens in URLs.

### 9.3. SSE and WebSocket

Browser `EventSource` and `WebSocket` do not allow attaching arbitrary HTTP headers in the same way Fetch does. Options to evaluate:

- Same-origin BFF/session with appropriate origin/CSRF policies.
- Streaming via the Fetch API if supported by both client and server.
- A single-use connection ticket with a short TTL, bound to the specific channel/client, protected against logging and replay.

Do not put refresh tokens or long-lived access tokens in WebSocket/SSE URLs. An authenticated connection still requires message/channel-level authorization and proper tenant isolation.

## 10. Java/Spring Security: extracting bearer tokens from the Authorization header

With Spring Security OAuth2 Resource Server, a **BearerTokenResolver** extracts the token from the proper transport channel. Example Servlet configuration for JWT access tokens:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(false);
        resolver.setAllowFormEncodedBodyParameter(false);
        return resolver;
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            BearerTokenResolver bearerTokenResolver) throws Exception {

        http.authorizeHttpRequests(registry -> registry
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .bearerTokenResolver(bearerTokenResolver)
                .jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

This is an example in modern Spring Security style, **not a complete production configuration**. You still need dependencies, issuer/JWKS configuration, a JWT audience validator, CORS, logout/revocation strategies, and method security appropriate for your version and system. For opaque tokens, configure introspection instead of JWT.

### 10.1. Do not accept access tokens via URI query

The two methods:

~~~java
resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
~~~

ensure the resolver does not extract tokens from query parameters or form bodies. This is also the common default behavior of `DefaultBearerTokenResolver`; declaring it explicitly protects the contract against configuration drift.

Do not enable **setAllowUriQueryParameter(true)** merely to accommodate a legacy client sending tokens in the wrong place. Fix the client, introduce a BFF, or use a dedicated capability mechanism if file downloads genuinely require one.

**Note:** Spring rejecting a query token does not mean an upstream proxy has not already logged the URI. You must fix the client and audit all layers that receive requests before Spring.

### 10.2. Scope authorities do not replace object permissions

With scopes mapped by a converter into granted authorities such as **SCOPE_orders:read**, an endpoint can perform coarse-grained gating:

~~~java
// Pseudocode: requires enabling method security and an appropriate converter.
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(
        @PathVariable String id,
        Authentication authentication) {

    VerifiedPrincipal caller =
        principalFactory.fromVerifiedAuthentication(authentication);
    return orderService.readAuthorized(caller, id);
}
~~~

**VerifiedPrincipal**, **principalFactory**, and **readAuthorized** are application-defined components, not built-in Spring APIs. The service must still check owner, tenant, sharing relationships, and state for the specific order ID.

Merely setting `issuer-uri` on the resource server **does not guarantee that every business audience is validated across all configurations or versions**. The API must explicitly specify the expected audience and configure an appropriate validator.

### 10.3. Java client sending the bearer header properly

Spring Framework provides `RestClient`:

~~~java
// Fixed baseUrl matching the resource server issued in aud.
RestClient ordersClient = RestClient.builder()
    .baseUrl("https://orders.example.com")
    .build();

OrderDto order = ordersClient.get()
    .uri("/api/orders/{id}", orderId)
    .headers(h -> h.setBearerAuth(accessToken))
    .retrieve()
    .body(OrderDto.class);
~~~

The header is generated by the library in the proper location. Real applications also require TLS validation, timeouts, retries, and redirect policies; do not reuse an Orders API token in a `RestClient` targeting arbitrary URLs.

## 11. DPoP and mTLS: Authorization is not always plain Bearer

### 11.1. DPoP-bound access token

With **DPoP (RFC 9449)**, a client can present a key-bound access token alongside a proof JWT:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

**Authorization: DPoP** is not equivalent to **Authorization: Bearer**. The resource server must verify the access token, the token-to-key binding, and the DPoP proof per profile, including proof signature, **htm**, **htu**, **iat**, **jti**, **ath**, and nonce where applicable.

Merely seeing a `DPoP` header without verifying the proof provides no sender constraint. A DPoP proof does not replace an access token, nor does it replace resource/action authorization.

### 11.2. mTLS certificate-bound token

An access token bound to a certificate under RFC 8705 may still be sent under the **Bearer scheme**, but the resource server must also verify the client certificate and token binding:

~~~text
HTTPS + mutual TLS
Authorization: Bearer <CERTIFICATE_BOUND_ACCESS_TOKEN>

Resource Server:
    validate token
    verify client certificate
    verify token-to-certificate binding
~~~

**Standard TLS does not bind a token to the client's private key.** A sender constraint has value only when the server enforces the relationship between the token and the sender's credential.

### 11.3. The header alone does not prevent token replay

The Authorization header eliminates URL-based leakage paths, yet a stolen bearer access token can still be replayed while valid. Additional layers include:

- Access tokens with minimal scope/audience and an appropriate TTL.
- Refresh token rotation and reuse detection where appropriate.
- Revocation, token introspection, session versioning, or denylists per threat model.
- DPoP/mTLS sender constraints when supported by both client and RS.
- Securing token storage, preventing XSS, and never logging raw credentials.

The **jti** claim in a JWT is only an identifier; **it does not prevent replay by itself** without a suitable stateful check or nonce mechanism.

## 12. Reverse proxies, redirects, and log protection

### 12.1. Authorization across infrastructure layers

A request often passes through a CDN, Web Application Firewall, API Gateway, or reverse proxy before reaching the API. Each hop needs an explicit contract:

1. HTTPS is enforced at the perimeter; if TLS terminates at a proxy, the internal connection and access controls must also be protected.
2. The Authorization header is forwarded **to the intended resource server**, or the gateway passes a verified identity context over an architecturally trusted channel.
3. Client-supplied headers such as `X-User-Id`, `X-Tenant-Id`, or `X-Authenticated-User` are never trusted as an authenticated principal.
4. Clients cannot call the backend directly and bypass required gateway/PEP controls.
5. Infrastructure does not log raw `Authorization` values in access logs, error logs, debug logs, traces, or APM.

If the API Gateway verifies a JWT and forwards identity to a downstream service, that service must know **who is authorized to issue identity context**, how to verify its origin and integrity, and how to enforce tenant boundaries. A request originating from an internal network is not inherently trustworthy.

### 12.2. Logging must distinguish route templates from raw URIs

Examples of logs that may accidentally expose secrets:

~~~text
GET /api/orders/721?access_token=<SECRET> HTTP/1.1
Authorization: Bearer <SECRET>
~~~

For operational observability, prefer metadata such as:

~~~text
traceId
routeTemplate=/api/orders/{id}
httpMethod=GET
clientId
issuerId
principalType
audienceId
authorizationDecision=ALLOW|DENY
denialReasonCategory
responseStatus
~~~

**Never log bearer tokens, refresh tokens, ID tokens, client secrets, API keys, DPoP private keys, or session cookies.** Even principal IDs, client IDs, scopes, IPs, and `jti` values can be personal or sensitive data and must follow access and retention policies.

If an API rejects a query token but an upstream proxy has already logged the request URI before forwarding, a leak may already have occurred. Fix the client and audit **every system that stores URLs or headers**, not just the application logger.

### 12.3. Cache-Control for private resources

A request using a Bearer header may return user-specific or tenant-specific data. Cache design must consider:

- Whether the data is allowed to be stored in browser cache.
- Whether a CDN/shared cache could store or reuse responses across two principals.
- Whether cache keys reflect tenant, principal, and authorization data if caching is genuinely required.
- When to use **Cache-Control: private** or **no-store** for sensitive data.
- When permissions are revoked or a resource changes, whether stale data could still be served from cache.

Do not assume every shared cache is always safely configured just because the request contains an `Authorization` header. Inspect HTTP caching semantics and concrete configuration.

### 12.4. Header injection and length limits

The Authorization header is caller-supplied data. The system must:

- Enforce header/request size limits at both the gateway and application server.
- Reject malformed values and duplicate/ambiguous credentials.
- Never embed raw header values into responses or structured logs without redaction.
- Never pass token strings into filenames, SQL queries, or shell commands.
- Never allow an internal service to swap a caller's Authorization header for a broadly privileged token without delegation checks.

When a gateway replaces a bearer credential with a downstream service token, it must preserve caller context and permissions or use appropriate token exchange/on-behalf-of flows. Otherwise, the service can become a **confused deputy**.

## 13. Authorization header test matrix

### 13.1. Header parsing and token validation

| Scenario | Expected Outcome |
|---|---|
| Valid bearer access token over HTTPS | Proceed to resource/action authorization |
| Missing Authorization on protected API | 401 with appropriate Bearer challenge |
| Header contains only Bearer, no credential | Reject |
| Basic header on Bearer-only endpoint | Reject; do not use Basic as an access token |
| Duplicate Authorization headers or multiple tokens in one header | Reject ambiguous case |
| Token in query without Authorization | Do not authenticate from URL |
| Token in path or fragment | Do not use as bearer credential |
| Malformed or oversized header | Reject per parser/HTTP contract |
| Well-formed JWT with invalid signature | Reject |
| Validly signed JWT with wrong issuer or audience | Reject |
| Expired JWT, before `nbf`, or inactive opaque token | Reject |
| ID token or refresh token sent to Orders API | Reject wrong token type/purpose |
| Valid scope token reading another tenant's resource | Reject per resource authorization |

### 13.2. Browser, proxy, and redirect

- Cross-origin Fetch with Authorization triggers CORS preflight when applicable; OPTIONS is handled for allowed origin/method/header without unnecessarily requiring a bearer token.
- The actual API request following preflight still requires an access token and permission checks.
- The browser does not place tokens in URLs, fragments, history, bookmarks, or download links.
- The HTTP client does not forward Authorization to origins outside the allowlist on redirect.
- Proxy forwarding preserves trust boundaries; the backend does not accept spoofed caller identity headers.
- CDN, WAF, gateway, ingress, APM, tracing, and server logs all redact tokens.
- Error responses/`WWW-Authenticate` do not reflect raw credentials.
- Caches do not serve Alice's response to Bob or another tenant.
- SSE/WebSocket/downloads use appropriate dedicated mechanisms without putting refresh tokens in URLs.

### 13.3. DPoP, mTLS, and replay

| Scenario | Expected Outcome |
|---|---|
| Bearer token replayed while still valid | May succeed if no sender constraint/stateful block exists; must match threat model |
| DPoP-bound token missing DPoP proof | Reject |
| DPoP proof with invalid signature or mismatched key binding | Reject |
| DPoP proof with wrong `htm`, `htu`, `ath`, `iat`, or missing required nonce | Reject per profile |
| Replayed DPoP proof | Reject per anti-replay mechanism |
| mTLS-bound token with mismatched client certificate | Reject |
| DPoP token downgraded and processed as plain Bearer | Reject |
| Refresh token revoked while offline JWT access token is still unexpired | Verify designed TTL/stateful blocking behavior; do not assume instant access token invalidation |

Use **test credentials only** when testing URL leakage; never send production tokens in query strings or test reports.

## 14. Common mistakes

| Mistake | Why is it dangerous? | Remediation |
|---|---|---|
| Putting bearer tokens in query strings because HTTPS is enabled | URLs enter logs, history, and links | Use Authorization header; audit URI logs |
| Moving tokens into the path | Paths are still logged | Do not transmit bearer tokens in URLs |
| Storing tokens in fragments | Readable by browser/JS | Authorization Code + PKCE and client hardening |
| Using Basic client secret to call OAuth resource server | Confuses client authentication with access token | Basic for token endpoint when appropriate; Bearer for APIs |
| Using ID token or refresh token as access token | Wrong purpose/audience | RS accepts only profile-compliant access tokens |
| Only decoding JWT and reading scope | Claims can be forged | Verify signature/issuer/audience/time |
| Checking scope only | BOLA/IDOR vulnerabilities | Policy based on principal, action, resource, tenant |
| Splitting on spaces without checking scheme | Can crash or accept wrong credential | Use standard resolver |
| Merging multiple Authorization headers | Credential confusion | Reject ambiguous requests |
| Falling back to query when header is missing | Creates URL leakage path | Disable URI query resolution |
| Treating CORS origin allowlisting as sufficient security | CORS is not authentication | Still validate token and permissions |
| Enabling DPoP while ignoring proof and binding | Fails to prevent replay | Verify proof per RFC/profile |
| Attaching tokens to arbitrary URLs/redirects | Token leaks to other origins | Base URL allowlist and redirect policy |
| Redacting app logs only and calling it done | Gateways/APM still record headers | Redact at every hop |
| Assuming revoking refresh token instantly invalidates all JWT access tokens | Offline JWTs may remain valid until `exp` | TTL and stateful/revocation checks at RS |

## 15. Self-check scenarios

### Scenario A: token in URL over TLS

A mobile app calls the Orders API with an `access_token` query parameter, but HTTPS is enabled. **Is this safe?**

**Answer:** No. URIs can be stored by proxies, logs, history, and observability tools. Move the bearer token to the Authorization header, disable query resolution, and audit any saved URL copies.

### Scenario B: confusing Basic with Bearer

A backend uses a client secret via Basic at the token endpoint, then sends the same Basic header to the Orders API. **Is this correct?**

**Answer:** Wrong role. Basic may only authenticate the client to request an access token. After obtaining a token with the proper audience, the resource server normally expects `Authorization: Bearer`.

### Scenario C: validly signed token with wrong audience

An access token is signed by a trusted issuer, is unexpired, and has `read` scope, but its audience is the Inventory API. The client sends this token to the Orders API. **Should it be allowed?**

**Answer:** No. The Orders API must verify that `aud` targets itself before evaluating scope or resource permissions.

### Scenario D: preflight fails due to required token

An SPA from `shop.example.com` calls the Orders API with a Bearer header. The browser sends an `OPTIONS` request without `Authorization`, and the gateway returns `401`. **Where is the bug?**

**Answer:** CORS/preflight is not coordinated properly with authentication. Valid `OPTIONS` requests must be handled without requiring an unnecessary Bearer token, while the actual `GET` request still requires a token and authorization.

### Scenario E: opening a tab to download a report

The frontend wants to put `access_token` into a PDF URL because an anchor tag cannot set an Authorization header. **Should this be done?**

**Answer:** No. Use Fetch + Blob, BFF/session, or a narrowly scoped capability URL with a short TTL and dedicated policy.

### Scenario F: two Authorization headers

A proxy receives two `Authorization` fields and concatenates them into one comma-separated string. **How should the API handle this?**

**Answer:** Do not pick one credential arbitrarily. Reject the ambiguous request, inspect proxy configuration, and use a strict parser.

### Scenario G: DPoP missing proof

A client holds a DPoP-bound access token but sends `Authorization: Bearer` without a DPoP proof. **Can it be downgraded to a bearer token?**

**Answer:** No. The resource server must enforce the DPoP scheme, proof, and token binding according to the profile.

### Scenario H: token still leaks even after the app fixed logging

Spring has redacted `Authorization`, but the API Gateway debug log records all headers. **Is security achieved?**

**Answer:** Not yet. The token is still exposed at the gateway. Credentials must be protected across every transport layer and log/telemetry sink.

## 16. Operational checklist

Before deploying an OAuth bearer API to production:

1. **Transport:** accept Bearer only in the Authorization header over HTTPS, with no arbitrary query/path/form fallback.
2. **Token type:** use profile-compliant access tokens; reject ID tokens, refresh tokens, and client secrets sent to the wrong endpoint.
3. **Validation:** verify JWT signature/algorithm/issuer/audience/timestamps or opaque introspection, scope, and state per policy.
4. **Authorization:** check specific principal, action, resource, and tenant; never merely `authenticated`.
5. **Parser:** test missing, wrong scheme, malformed, duplicate, oversized headers, and conflicting credentials.
6. **Browser:** proper CORS preflight, origin allowlist, never attach tokens to arbitrary URLs or untrusted redirects.
7. **Proxy/logging:** redact Authorization and secrets across CDN, WAF, ingress, gateway, app, distributed tracing, and APM.
8. **Special transports:** use BFF/session or narrow capabilities/tickets for downloads, SSE, and WebSocket where needed.
9. **Replay/revocation:** enforce appropriate TTLs, refresh rotation, revocation, and sender constraints where applicable.
10. **Testing:** include positive/negative cases for 401/403, JWT/opaque, Basic/Bearer/DPoP, CORS, redirects, resource policy, and log leakage.

**Key takeaway:** The Authorization header is **a place to present a credential**, not the authorization decision itself. For OAuth bearer access tokens, use **Authorization: Bearer token over HTTPS**, keep tokens out of URLs and logs, validate **issuer, audience, timestamps, scope, and token type**, and then decide **whether the principal is allowed to perform the action on the specific resource**.

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Authorization, Proxy-Authorization, WWW-Authenticate, and HTTP authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, token transport, and error responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection, anti-leakage, and anti-replay.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, client authentication, access/refresh tokens, and scope.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, claims, and token typing.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and opaque access tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification and trust boundary controls.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP scheme, proof, and sender-constrained tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and certificate-bound tokens.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE protecting authorization codes.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing ID tokens from access tokens.
- [MDN — Authorization HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Authorization): syntax, auth-scheme, and examples.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, Allow-Headers, and Origin.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): DefaultBearerTokenResolver and resource server.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API security, HTTPS, and token validation.
