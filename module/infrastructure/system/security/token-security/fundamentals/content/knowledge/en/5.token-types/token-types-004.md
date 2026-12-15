# Bearer tokens

## 1. What is a bearer token?

In the **Token types** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, **bearer token** is an important concept because it describes **how the holder of a token is permitted to use it**, rather than describing the token's data format. According to OAuth 2.0 Bearer Token Usage (RFC 6750), any party possessing a valid bearer token can present it to access protected resources; the recipient does not require the sender to additionally prove possession of a separate cryptographic key bound to the token.

In short:

> **Bearer = whoever holds the token can use the token, within the permission and lifetime boundaries accepted by the resource server.**

Suppose `order-service` has an access token containing the `inventory.read` permission and issued for `inventory-api`:

~~~http
GET /v1/inventory/sku-123 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer eyJhbGciOi...
~~~

If an attacker obtains the **entire valid token**, in a system requiring only a bearer token, the attacker can resend the same token from another machine and be evaluated by the API as the legitimate user/client—provided the request satisfies token validation, audience, scope, and API policy checks. This is the risk of **token theft** and **replay**.

Bearer token **does not equate** to JWT; a JWT is **not inherently** a bearer token. An access token can be a signed JWT or an opaque string, and both can be used with bearer semantics.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **bearer usage** from **JWT/opaque format** and **access/ID/refresh token purpose**.
2. Transmit bearer access tokens properly per OAuth 2.0 and understand error responses from a resource server.
3. Identify precisely what an API must verify before accepting a token.
4. Analyze why HTTPS, short-lived tokens, narrow scope/audience, and secure storage are mandatory.
5. Know when to upgrade to **sender-constrained access tokens** such as mTLS certificate-bound tokens or DPoP.

## 2. Placing bearer tokens on the right classification axes

Token security terms belong to different questions:

| Question | Common types | Explanation |
| --- | --- | --- |
| **What is the token used for?** | Access token, ID token, refresh token | Access tokens access resource servers; OIDC ID tokens describe end-user authentication sessions for clients; refresh tokens request new tokens at the authorization server. |
| **What data format does the token have?** | JWT, opaque/reference token | JWTs have a claims structure; opaque tokens have no contract for the resource server to parse on its own. |
| **How does the sender prove usage rights?** | Bearer, sender-constrained/proof-of-possession | Bearer relies on possessing the token string; sender-constrained additionally requires proof of a matching key/certificate. |
| **Where is the token verified?** | Local JWT verification via JWKS; introspection at the AS | How the resource server checks issuer, status, and validity conditions. |

Two illustrative combinations:

- **Bearer JWT access token:** The API uses a trusted public key to verify the JWT signature, then checks `iss`, `aud`, `exp`, and `scope`. Even then, the token still has bearer properties: anyone obtaining the JWT string can use it until rejected.
- **Bearer opaque access token:** The API calls a trusted introspection endpoint to learn whether the token is still `active` and what permissions it holds. Because the token string is a bearer credential, anyone obtaining that string can also send it to the API.

**Do not conclude:** "A JWT is signed, so a thief cannot use it." The signature proves the token was not altered after the issuer signed it; the signature **does not authenticate who is currently holding the token**. An attacker does not need to modify the token: replaying the exact token is enough.

### 2.1. Bearer access tokens differ from refresh tokens and ID tokens

| Token | Intended recipient | Role | Mistake to avoid |
| --- | --- | --- | --- |
| **Bearer access token** | API/resource server matching `aud` | Authorizes resource access with limited scope/permissions | Letting an API accept an access token meant for another API |
| **ID token (OIDC)** | Client application performing login, typically with `aud` set to client ID | Reports user authentication result | Sending an ID token to an API as an access token |
| **Refresh token** | Authorization server's token endpoint | Requests a new access token per appropriate grant/policy | Putting a refresh token in `Authorization: Bearer` when calling a resource API |

Refresh tokens are also sensitive credentials; some implementations may issue refresh tokens using sender-constrained mechanisms or in bearer form. However, in this lesson, the term **Bearer** when calling a resource server primarily refers to **bearer access tokens** in OAuth 2.0. `token_type: "Bearer"` in a token endpoint response tells the client how to present the **access token** to an API; it does not say whether the token is JWT or opaque.

## 3. Bearer access token flow in OAuth 2.0

The model involves a **resource owner** (if a user is present), **client**, **authorization server (AS)**, and **resource server (RS)**. The client receives an access token from the AS via a supported OAuth grant, then uses that token to call the RS.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (inventory-api)
    C->>AS: Request access token via appropriate OAuth flow
    AS->>AS: Authenticate/authorize and decide scope, audience, TTL
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: Authorization: Bearer <access_token> (HTTPS)
    RS->>RS: Verify issuer, signature/introspection, aud, exp, scope
    RS->>RS: Check permissions on specific resource/tenant
    alt Token valid and sufficiently authorized
        RS-->>C: 200 OK and permitted data
    else Token invalid or lacking permissions
        RS-->>C: 401 / 403 with appropriate WWW-Authenticate
    end
~~~

Note that bearer tokens do not necessarily involve an interactive user. When `order-service` is issued a token via `client_credentials`, the token represents the permissions of the service/client itself. When Alice signs in and consents to authorization, the token can represent permissions on behalf of Alice. **Bearer semantics remain the same**: the RS does not know whether the current sender is genuinely Alice or `order-service` purely from possession of the token string.

### 3.1. Token endpoint response

An illustrative OAuth 2.0 response:

~~~json
{
  "access_token": "eyJhbGciOiJSUzI1NiIs...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

Here `expires_in: 300` indicates a validity lifetime of 300 seconds from token issuance. The client needs to calculate expiration with a safety margin to request a new token before calling the API; `expires_in` does not override `exp` or revocation status on the RS side. An access token can be opaque even though the example uses a common JWT prefix.

Do not assume the token contains every scope the client requested: the AS may grant a narrower scope. When `scope` is returned, the client must handle the actually granted permissions; the RS must check permissions from the token or introspection metadata, not from scopes self-reported by the client.

## 4. Three ways to transmit bearer tokens per RFC 6750

RFC 6750 describes ways to use bearer access tokens in HTTP. **Prefer the `Authorization` header**; the other methods carry specific conditions and risks.

### 4.1. Recommended method: HTTP Authorization header

~~~http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
~~~

This is the standard and recommended method for web, mobile, backend, or gateway applications. The scheme name is `Bearer`, which per HTTP is case-insensitive; for readability and compatibility, use `Authorization: Bearer ...` verbatim. The client must ensure the target API is the correct endpoint and the HTTPS connection is authenticated. Tokens must not be put into `Referer`, log contents, shared URLs, or tracking parameters.

`curl` example using an environment variable / dynamically issued token:

~~~bash
curl --fail-with-body \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  "https://api.example.test/v1/orders/123"
~~~

`$ACCESS_TOKEN` is a placeholder for a Unix-style shell environment variable; avoid putting real values directly into history or logs. The command only illustrates setting the header and does not imply a usable sample token.

### 4.2. HTTP form-encoded body: only under appropriate conditions

RFC 6750 also describes sending the token in a request body with `Content-Type: application/x-www-form-urlencoded` and the `access_token` parameter, but only under restricted conditions: the body must be form-encoded, the request must have an entity body, it must not be used with methods where a body lacks appropriate semantics like GET, and the token must not be repeated elsewhere in the same request.

~~~http
POST /legacy-endpoint HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=<url-encoded-token>&action=read
~~~

This technique is **not recommended** for modern APIs. Even though the token avoids the URL, it can still leak into body logs, tracing, errors, or form-collection systems; moreover, many frameworks do not recognize tokens this way without custom configuration. Use it only when there is an explicit compatibility reason and full RFC compliance.

### 4.3. URI query parameter: avoid

~~~http
GET /v1/orders/123?access_token=<token> HTTP/1.1
Host: api.example.test
~~~

RFC 6750 describes placing `access_token` in the query string, but **discourages** it because URLs are routinely saved in browser history, reverse-proxy logs, analytics, APM, caches, and may be sent in the referrer under certain conditions. A screenshotted, shared, or logged URL can become a bearer token leak vector.

Do not implement `?token=...` or `?access_token=...` for APIs simply for ease of testing in a browser. If a legacy system forces its use, evaluate the risk, restrict token lifetime and scope, and disable sensitive URL capture, while prioritizing fixing the protocol to use headers.

### 4.4. Do not transmit a token in multiple locations

A request must not simultaneously place the same bearer token in the header, query, and form body. Doing so increases the leakage surface and can cause proxies, gateways, and backends to verify **two different values**. Clients should pick exactly one mechanism; the RS/gateway must define rules to reject ambiguous requests rather than arbitrarily picking one token.

## 5. What must the resource server verify?

Receiving a bearer header is **not enough** to allow access. The resource server needs to decide **whether the token is trustworthy and meant for this API**, and only then authorize the request.

| Check | Question the API must answer | Consequence if skipped |
| --- | --- | --- |
| **Issuer / trust anchor** | Which AS is permitted to issue tokens for this API? | Accepting tokens from an unauthorized system or attacker |
| **Signature or introspection** | Was the token genuinely issued by the trusted AS and is it still `active`? | Accepting forged, tampered, or invalidated tokens |
| **Audience (`aud`)** | Was the token issued for this API/resource? | A token meant for API A gets used at API B |
| **Timestamps (`exp`, `nbf`, …)** | Has the token expired or is it not yet valid? | Reusing stale tokens or premature tokens |
| **Right purpose** | Is this an access token rather than an ID/refresh token or client assertion? | Token confusion, wrong-purpose validation |
| **Scope/permission** | Does the endpoint require `orders.read` or `orders.write`; does the token have that permission? | Exceeding granted permission boundaries |
| **Resource rules** | Does the principal have rights to order 123 and this tenant? | Accessing another user's or another tenant's records |
| **Sender binding (if any)** | Does the token require DPoP/mTLS and is the sender proof valid? | A token meant to be bound gets mistakenly treated as bearer |

### 5.1. For bearer JWT access tokens

A JWT may contain claims such as:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400300
}
~~~

This is only an **illustrative payload**, not a signed JWT. The RS must:

1. Trust a specific issuer via configuration or an allowlist of issuers; retrieve the JWKS for that exact issuer over TLS and verified metadata mechanisms if needed.
2. Verify the signature using configured allowed algorithms. `kid` only selects a key within the trusted key set; never load arbitrary `jku`/`x5u` URLs from a token or allow `alg=none`.
3. Validate `iss`, `aud`, `exp`, `nbf`, and appropriate token profile requirements (e.g., JWT access tokens per RFC 9068). Do not extract `scope` before the token is verified and use it to make authorization decisions.
4. Check permissions at the endpoint and resource level. The `orders.read` scope still does not guarantee the user can read **every** order.

**Limitation of local JWT verification:** If a token is stolen while its signature, audience, and lifetime remain valid, the RS cannot detect that the holder is a thief. Without an additional state mechanism, a prematurely revoked token may still be accepted until `exp`.

### 5.2. For bearer opaque access tokens

An opaque token is a string for which the RS has no contract to interpret on its own. The RS calls the **trusted AS introspection endpoint** (RFC 7662), authenticates itself as an RS to the AS via an allowed method, and receives status metadata:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1795400300
}
~~~

`active` is the crucial introspection field; remaining fields may or may not be present depending on the AS and integration contract. `active: true` **does not automatically prove** the token is intended for every API. If the response lacks an audience, an AS/RS contract is required ensuring the token is introspected within the proper resource context and cannot be misused across APIs.

The API must reject when `active: false`, the token has the wrong audience, lacks scope, or is not recognized by the AS for that API. If the introspection endpoint times out or errors, **do not default to treating the token as valid**. Caching responses reduces latency but creates a window during which revoked tokens are accepted; cache TTL must be bounded by `exp` and the application's revocation requirements.

### 5.3. Why doesn't a JWT signature turn bearer into proof-of-possession?

A JWT signature answers **"did the issuer sign the token contents?"** Proof-of-possession answers **"does the request sender hold the private key bound to the token?"** These are two different checks.

~~~mermaid
flowchart LR
    T["Stolen access token"] --> B["Bearer API"]
    B --> V["Valid JWT / active opaque"]
    V --> OK["Can access within token scope"]
    T --> P["Sender-constrained API"]
    P --> PROOF{"Valid key/certificate proof present?"}
    PROOF -->|"No"| DENY["Reject request"]
    PROOF -->|"Yes"| CHECK["Proceed with token and permission checks"]
~~~

A bearer token can be a strongly signed asymmetric JWT and still be replayed verbatim if leaked. That explains why protecting tokens in transit, in storage, and in logs is essential to token security.

## 6. HTTP 401, 403, and WWW-Authenticate: how APIs report bearer errors

OAuth 2.0 Bearer Token Usage standardizes how resource servers return authentication/authorization errors via the `WWW-Authenticate` header. This is important so clients know whether to request a new token or different permissions.

| Scenario | Common HTTP status | Related values | How the client should handle |
| --- | --- | --- | --- |
| No access token sent to an auth-required API | `401 Unauthorized` | `WWW-Authenticate: Bearer realm="orders"` | Perform appropriate OAuth flow to obtain a token |
| Token expired, invalid, or revoked | `401 Unauthorized` | `error="invalid_token"` | Request a valid access token; avoid infinitely retrying the same token |
| Token valid but missing `orders.write` | `403 Forbidden` | `error="insufficient_scope"` and optionally `scope="orders.write"` | Do not automatically escalate privileges; must request proper scope/authorization |
| Request carries malformed token or multiple token locations | `400 Bad Request` common | `error="invalid_request"` | Fix request/headers per protocol |

Example expired token response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

Example valid token missing write permission:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

These headers help clients distinguish **authentication** (token not accepted) from **authorization** (token accepted but lacks permission). Do not return the full token or internal infrastructure details in `error_description`; returned info should be just enough for the client to handle without exposing security data.

Not every error should become a `401`. If the AS introspection endpoint times out, the system may return an operational error such as `503 Service Unavailable` depending on design so the client does not mistake it for a revoked token. However, while verification cannot complete, the resource server must **deny access**.

### 6.1. May the client retry automatically?

For `invalid_token` due to expiration, a legitimate client may obtain a new access token and perform a **bounded retry**, especially for idempotent requests. For data-mutating commands, be careful with retries to avoid executing twice if the prior request was already processed; use idempotency keys / retry policies when needed. For `insufficient_scope`, repeating with the same token only produces 403 errors; granted permissions must change or an insufficient-permissions message must be shown.

## 7. Risks of bearer token theft and replay

The core weakness of bearer tokens lies not in the signing algorithm, but in **token copying**. If a token leaks outside the trust boundary while still valid, an attacker can replay a request containing the `Authorization` header.

### 7.1. Real-world attack scenario

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Legitimate client
    participant L as Exposed Log / Browser / Proxy
    participant A as Attacker
    participant API as Resource server
    U->>API: Authorization: Bearer token-123
    U-->>L: Accidentally logs token-123
    A->>L: Reads or steals token-123
    A->>API: Authorization: Bearer token-123
    API->>API: Token still valid, aud/scope match
    API-->>A: Returns data if only bearer auth is used
~~~

Common leak sources:

- **URLs and query strings:** access tokens appearing in browser history, reverse proxy logs, APM, or shared links.
- **Logs and tracing:** logging raw `Authorization`, HTTP requests/responses, crash dumps, or errors containing tokens.
- **JavaScript/browser:** XSS vulnerabilities and malicious dependencies can read tokens wherever JavaScript has access.
- **Mobile and desktop apps:** storing tokens in unprotected files, debug logs, or unintended sync/backups.
- **Backend systems:** secrets/tokens placed into container images, environment dumps, CI logs, queue messages, shared caches, or observability systems.
- **Forwarding tokens to the wrong place:** HTTP clients automatically attaching tokens to requests toward untrusted hosts, or forwarding tokens across uncontrolled proxies/redirects.

An exposed bearer token can be **replayed** from another network, another device, or another session. Rate limiting API calls or checking IP addresses can sometimes help detect anomalies, but **simple IP binding is not reliable cryptographic protection**, because NAT, proxies, and network roaming can legitimately change IPs.

### 7.2. What does HTTPS protect and what does it not protect?

HTTPS/TLS with proper server authentication protects the confidentiality and integrity of bearer tokens **in transit between the two TLS endpoints**. TLS cannot save a token already exposed in a browser, source code, logs, or a compromised process.

A request may traverse:

~~~text
Client --HTTPS--> CDN/Gateway --mTLS or HTTPS--> API
                      |
                 Access logs / tracing
~~~

If TLS terminates at the gateway, the token becomes data visible to the gateway. Logs, memory, gateway access rights, and backend connections must all be protected. When the backend trusts identity headers attached by the gateway, external clients must be blocked from spoofing those headers and the gateway–backend connection must be secured.

### 7.3. Layered mitigation measures

| Layer | Measure | Goal |
| --- | --- | --- |
| **Transport** | Mandatory HTTPS; certificate validation; internal mTLS where appropriate | Prevent token theft in transit |
| **Storage** | Avoid `localStorage` if threat model includes XSS; consider backend-for-frontend (BFF) or in-memory tokens, secure cookies/sessions appropriately | Narrow ability of scripts and third parties to read tokens |
| **Reduce token value** | Short-lived access tokens, narrow audience/scope/tenant | Reduce abuse window and blast radius after exposure |
| **Logging** | Mask `Authorization`, sensitive queries/bodies, headers, and exceptions; audit APM | Avoid creating token copies in monitoring systems |
| **Revocation** | Revocation, introspection, denylist as needed; short cache TTL | Block stolen tokens before expiration |
| **Detection** | Monitor anomalous access, token issuance, 401/403 spikes, credential compromise | Detect and respond early |
| **Sender binding** | DPoP or mTLS certificate-bound access tokens | Even if the token is copied, the attacker still needs the corresponding private key |

For browsers: moving a bearer token into an `HttpOnly` cookie reduces JavaScript's ability to read the token, **but automatically sent cookies introduce CSRF risk** and require `Secure`, `SameSite`, and Origin/CSRF token checks depending on architecture. A cookie holding a session ID is also a form of bearer credential if possessing that value alone suffices to use it. Thus no storage location replaces XSS, CSRF, and trust boundary controls.

## 8. Sender-constrained access tokens: the step forward when bearer is not enough

**Sender-constrained tokens** require the client to prove control over a key/certificate attached to the token. At that point, knowing the **access token string alone** is insufficient to use it. Two representative mechanisms:

### 8.1. Mutual TLS certificate-bound access tokens (RFC 8705)

The client has a TLS certificate and private key. The authorization server can issue an access token bound to the certificate's fingerprint, such as the `cnf` claim in a JWT:

~~~json
{
  "aud": ["payments-api"],
  "scope": "payments.read",
  "cnf": {
    "x5t#S256": "base64url-sha256-thumbprint"
  }
}
~~~

The resource server must validate the token as usual **and** verify that the certificate presented by the client during the mTLS session matches the thumbprint in the token. If a gateway performs mTLS termination, a secure, tamper-resistant, properly designed way to forward the authenticated certificate/identity to the RS is required.

Distinction to note: An access token may still be carried in the `Authorization: Bearer ...` header while simultaneously having a **certificate binding** at the verification layer. In that case, the token no longer exhibits pure bearer semantics wherever the RS fully enforces this binding. If the RS ignores `cnf`, the protection is neutralized.

### 8.2. Demonstrating Proof of Possession (DPoP, RFC 9449)

DPoP lets the client send a proof JWT signed with a private key, binding the proof to the request. A sample request:

~~~http
GET /v1/payments HTTP/1.1
Host: payments.example.test
Authorization: DPoP <access_token>
DPoP: <signed-DPoP-proof-JWT>
~~~

The resource server verifies the access token, the public key bound to the token (typically `cnf.jkt`), the proof signature, HTTP method `htm`, URI `htu`, timestamp `iat`, proof identifier `jti`, access token hash `ath`, and nonce if required. Replay checks and time limits must be enforced, rather than merely checking if the proof has a valid signature.

DPoP differs from merely adding a `DPoP` header to a bearer request. When a token is issued for DPoP and used per RFC 9449, the authorization scheme is `DPoP`; both the AS and resource server must support this mechanism. A system that only accepts `Bearer` while ignoring proofs fails to achieve sender binding.

| Property | Standard Bearer | mTLS certificate-bound | DPoP |
| --- | --- | --- | --- |
| Is the token string alone enough to call the API? | Yes, if token is valid and authorized | No, also requires the matching private key/certificate | No, also requires the private key to sign a valid proof |
| Where is the sender proved? | No private key proof | At TLS and fingerprint verification | At the proof JWT bound to each request |
| Supported for JWT/opaque? | Both by design | Both if AS/RS support binding | Both if AS/RS support binding |
| Implementation requirements | Token validation and authorization | PKI/mTLS, `cnf` checking | Client key management, proof, timing, and replay checks |

**Limitation:** Proof-of-possession does not solve every case. If an attacker compromises both the access token **and the private key**, or compromises a process able to request proof signatures, they can still abuse it. DPoP/mTLS helps defend against certain copied-token scenarios, but does not replace end-to-end defense.

## 9. Implementing bearer tokens with Java and Spring Security

### 9.1. Resource server: accept only tokens with right issuer, audience, and scope

Example in Spring Boot/Spring Security 6.x when an API uses JWT access tokens:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

`issuer-uri` denotes the trusted issuer. The framework can discover metadata/JWKS and validate issuer and standard timing conditions when configured properly. **You must still validate audience for the API**; merely verifying signature and issuer does not mean the token is intended for the current application.

Java example binding audience `orders-api` and checking scope on endpoints:

~~~java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://auth.example.test";
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);
        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                            "Access token has wrong audience", null));
        };
        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(standard, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll());
        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This snippet illustrates configuration in a security class; add the corresponding Spring Security imports and verify APIs for your version. To match the AS's JWT access token profile, add token type validation (`typ`/`token_use`) if the framework/AS does not guarantee it automatically; restrict allowed algorithms per the issuer contract. In production, add authorization on **specific orders** in the service/domain layer, not just checking the `orders.read` scope.

For opaque access tokens, Spring Security can be configured to use introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ENV_OR_SECRET_MANAGER_VALUE
~~~

`ENV_OR_SECRET_MANAGER_VALUE` is a placeholder, not a real secret. Retrieve credentials from a secret manager or secure environment variable. The introspection endpoint configuration must be part of the API's trust configuration; after introspection, still validate audience/resource binding and permissions per the AS profile. The example above is foundational configuration, **not** a complete production policy.

### 9.2. Java client: send tokens to the right endpoint with the right header

Once a service has obtained a valid access token from an OAuth client manager or AS, calling an API using Spring `RestClient` can look like:

~~~java
String accessToken = authorizedClient.getAccessToken().getTokenValue();

OrderView order = restClient.get()
        .uri("https://orders.example.test/v1/orders/{id}", orderId)
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .body(OrderView.class);
~~~

`authorizedClient` here is an OAuth2 authorized client already granted a token for the `orders-api` resource; the code only illustrates sending the request. The application needs to control target host/URI, token expiration, granted scopes, and 401/403 errors. Never blindly reuse a token when calling another domain or following redirects.

**Error handling note:** Do not log the `accessToken` value if the request fails. Only log safe metadata such as endpoint, status code, correlation ID, and error type; avoid logging raw request headers or OAuth token endpoint responses.

## 10. Bearer access token lifecycle and revocation

A token may go through these steps:

~~~mermaid
flowchart TD
    A["AS issues bearer access token"] --> B["Client protects/stores token"]
    B --> C["Client presents token to RS over HTTPS"]
    C --> D{"RS verifies and authorizes"}
    D -->|"Valid, authorized"| E["Grant access"]
    D -->|"Invalid/unauthorized"| F["401/403 or operational error"]
    E --> G{"Expired or revoked?"}
    G -->|"No"| C
    G -->|"Yes"| H["Request new access token via valid OAuth flow"]
    H --> A
~~~

| Stage | Primary controls | Incident example |
| --- | --- | --- |
| **Issuance** | AS authenticates/authorizes client, restricts scope/audience, TTL | Issuing an admin-scoped token to a read-only client |
| **Transmission** | TLS, right host and header, no logging | Bearer token leaking into URL query |
| **Storage** | Avoid exposure via scripts, logs, backups, shared caches | Putting tokens in `localStorage` on a page with XSS |
| **Verification** | JWT signature/JWKS or introspection, issuer, aud, exp, scope | Accepting a token meant for another API |
| **Renewal** | Client requests new access token upon expiration | Infinite retries overloading the token endpoint |
| **Revocation** | AS/RS supports revocation, introspection, or denylist by design | Old JWT remains valid until `exp` |
| **Disposal** | Delete copies of tokens/credentials upon completion or incident | Token remaining in logs even after app logout |

Short-lived bearer access tokens reduce the **exploitation window** if exposed, but do not replace token revocation. With locally verified JWTs, the RS may not know a token was revoked unless a denylist, introspection, or other mechanism exists. With opaque tokens, the AS can return `active: false`, though if the RS caches `active: true` for too long, revoked tokens remain accepted during the cache window.

**Logging out does not automatically erase tokens everywhere.** If the client deletes tokens from memory while an attacker copied them earlier, the token may still be usable. Logout and incident response processes must account for sessions, refresh tokens, already-issued access tokens, and RS status caches.

### 10.1. How much does a short TTL help?

Suppose a bearer access token has a 5-minute TTL. If an attacker steals the token 2 minutes after issuance, theoretically they have about 3 minutes left to abuse it—unless it is invalidated early or blocked by other controls. With a 24-hour TTL, the risk window is much larger.

There is no single TTL right for every system. The choice depends on operation sensitivity, token re-issuance capability, AS latency, offline requirements, and revocation needs. What matters is **constraining tokens simultaneously by lifetime, audience, and scope**, rather than optimizing just one factor.

## 11. Three design-deciding scenarios

### Scenario A: JWT access token copied from logs

An API receives a JWT with a valid signature, `aud = orders-api`, `scope = orders.read`, with 10 minutes remaining. An attacker copies the token from gateway logs and replays the API call.

**Outcome if the API only uses bearer:** The token can be accepted because the API checks that the token string is valid rather than authenticating the machine holding it. The JWT signature does not detect that the token was copied.

**Mitigations:** Mask `Authorization` in logs, shorten TTL, restrict scope/audience, enforce order-level permissions, monitor unusual access; consider sender-constrained tokens when risk is high.

### Scenario B: Access token of `payments-api` sent to `orders-api`

The client holds a valid token issued by the shared AS with a valid signature, but `aud = payments-api`. The client sends that token when calling `orders-api`.

**Correct outcome:** `orders-api` rejects it due to audience mismatch, even though the token is unexpired and has an identically named scope. If the API only verifies signature/issuer, the system suffers from *cross-resource token confusion*.

**Mitigations:** Each RS validates exact audience/resource and token type, restricts token forwarding across services; use explicit delegation/token exchange when one service calls on behalf of another.

### Scenario C: Revoked opaque token with cached introspection

The AS has marked the token `active = false`. The resource server still holds an earlier `active = true` introspection response in a 60-second cache.

**Outcome:** Within the cache window, the resource server may continue allowing the token if no invalidation mechanism exists. Opaque tokens do not guarantee immediate revocation purely due to their format.

**Mitigations:** Define a revocation SLA, set an appropriately short cache TTL, cap TTL so it never exceeds token expiration, and consider skipping caching for high-risk resources.

## 12. Checklist when building APIs using bearer tokens

1. **Right token type:** API accepts only purpose-built access tokens, rejecting ID tokens, refresh tokens, or assertions.
2. **Right trust sources:** issuer, metadata/JWKS, or introspection endpoints are configured and verified; never trust self-reported URLs/keys in tokens.
3. **Right resource:** verify `aud`/resource binding, `exp`, `nbf`, and timing policies; reject tokens intended for other APIs.
4. **Right permissions:** verify scopes/roles, then check business permissions down to each resource, tenant, and action.
5. **Right transmission:** use `Authorization: Bearer ...` over HTTPS; avoid query tokens, logged tokens, and sending tokens across redirects/unfamiliar hosts.
6. **Right storage:** protect tokens in browsers/backends/mobile, control XSS/CSRF where relevant, and keep them out of source code or build artifacts.
7. **Right lifecycle:** appropriate TTL, token renewal mechanism, revocation/introspection/caching, and handling when AS connectivity is lost.
8. **Right error reporting:** return 401/403 and appropriate `WWW-Authenticate`; do not leak tokens in errors.
9. **Right protection level:** for high-risk APIs, evaluate mTLS certificate-bound tokens or DPoP and ensure the RS **actually** verifies the proof.

### Self-check questions

**1. Is a JWT access token with a valid RS256 signature still a bearer token?**

Yes, if the recipient only requires possession of the token without verifying a proof from the sender. RS256 only proves the issuer's signature.

**2. Does "bearer token" mean the token must be in JWT format with a readable payload?**

No. Bearer describes usage semantics; JWT or opaque describes format.

**3. Can an OIDC ID token be sent in `Authorization: Bearer ...` to call `orders-api`?**

It should not be, and the API must reject it if the token is not an access token meant for `orders-api`. Valid header syntax does not turn an ID token into an access token.

**4. If an API returns `403 insufficient_scope`, should the client resend the same token multiple times?**

No. New valid scope/authorization is needed, or the request must be adjusted to fit existing permissions.

**5. If HTTPS is enabled but a token is written to access logs, does HTTPS prevent replay?**

No. HTTPS protects the wire, while exposed logs allow an attacker to copy the bearer token.

**6. Is a valid signature alone sufficient for a DPoP proof?**

Not yet. The RS must verify binding to the access token, HTTP method/URI, timing, token hash, nonce when applicable, and anti-replay policy.

## Standard references

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): defines bearer, token transmission methods, `WWW-Authenticate` header, and security risks.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client/AS/RS roles, token endpoint, and `token_type`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims structure.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and `active` status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation mechanisms at the authorization server.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): avoiding token purpose confusion, algorithm issues, and untrusted key sources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, issuer, audience, and token validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding certificates to access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): defending against token theft/replay using per-request signed proofs.

**Key takeaway:** A bearer token is a mechanism allowing **whichever party possesses the token string** to exercise the permissions it represents. JWT, opaque, access token, refresh token, and ID token belong to different classification axes and should not be conflated. Protecting bearer access tokens requires verifying the right issuer, audience, lifetime, scope, and business permissions, while keeping tokens confidential in transit/storage, controlling revocation, and considering sender-constrained tokens when replay protection is required.
