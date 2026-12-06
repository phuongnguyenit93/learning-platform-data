# How Access Tokens Differ from ID Tokens and Refresh Tokens

## 1. The Problem: Logging In and Then Calling a REST API

Suppose a store has a web app **Shop Web**, an API **Orders API**, and an identity server **Login Server**. A user signs in once and views their orders. The system must answer three distinct questions:

1. **Who just signed in, and at which identity system?** The client application needs proof of the authentication event: the **ID token** (when using OpenID Connect).
2. **What is this API call allowed to do, and on which resources?** The Orders API needs an authorization credential issued specifically for itself: the **access token**.
3. **When short-lived access expires, can the app request fresh access without asking the user to sign in again?** The authorization server may issue a **refresh token**.

All three tokens may be returned together after a single login, yet **they cannot be used interchangeably**. Token names describe **protocol roles**, not formats: an access token can be a JWT or an opaque string; an ID token in OpenID Connect is a JWT; a refresh token is typically an opaque secret understood only by the Authorization Server.

### Learning Objectives

After this lesson, learners can read an OAuth 2.0/OpenID Connect response, decide which token goes to which API, explain **issuer/audience/scope/expiry** fields, recognize authentication and authorization errors, configure a Java/Spring REST Resource Server, and design tests preventing token mix-ups.

## 2. Comparison Table of the Three Tokens

| Criterion | Access Token | ID Token | Refresh Token |
|---|---|---|---|
| Purpose | Authorizes the client to access a Resource Server under granted permissions | Proves a user authentication event to the OIDC Client/Relying Party | Requests a new access token from the Authorization Server |
| Consumer | Resource Server/API | OIDC Client (the app handling sign-in) | Authorization Server via the token endpoint; stored and sent back by the client |
| Intended recipient (audience) | Protected API/resource, e.g., **orders-api** when using a JWT with aud | OIDC client, e.g., **shop-web** | Not exposed to APIs; the authorization server checks client/session binding |
| Format | JWT or opaque, depending on provider and configuration | Signed JWT, optionally encrypted | Usually opaque, may have internal structure |
| Lifetime | Usually short, based on configuration and risk | Short; used to complete and verify sign-in | Usually longer than access tokens, though revocable, expirable, or rotated |
| Where sent | **Authorization: Bearer** header to the proper API (for bearer tokens) | OIDC authentication flow inside the client; never used as an API bearer | Only to the token endpoint over a secure channel |
| Key validations | Signature or introspection, issuer, audience, timestamps, permissions, and object-level permissions | Signature, issuer, audience matching the client, timestamps, nonce if requested, other OIDC rules | Validity, client binding, expiry, revocation, rotation/replay per server policy |
| When issued | Present when authorization succeeds | Only with OpenID Connect (e.g., requesting the **openid** scope) | Not guaranteed; depends on client type, grant, scope, and provider policy |

Two foundational concepts must be separated:

- **OAuth 2.0** addresses resource access delegation. Returning an access token **does not automatically** mean the client authenticated a user's identity under OpenID Connect; a **client_credentials** access token can represent the application itself, with no end user.
- **OpenID Connect (OIDC)** is an identity layer built on OAuth 2.0. The ID token is specific to OIDC, issued to the Relying Party to confirm a sign-in event. An API must validate an access token issued specifically for that API.

## 3. Standard Flow: Authorization Code + PKCE

Participants:

- **Resource Owner**: the user signing in.
- **Client/Relying Party**: Shop Web, the app calling APIs and receiving login info.
- **Authorization Server/OpenID Provider**: Login Server issuing tokens.
- **Resource Server**: Orders API protecting order data.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Shop Web (OIDC Client)
    participant A as Login Server (AS/OP)
    participant R as Orders API (Resource Server)
    U->>C: View orders
    C->>A: /authorize?response_type=code + state + nonce + PKCE
    A->>U: Authenticate, request consent if needed
    A-->>C: Redirect back to callback with code + state
    C->>A: POST /token: code + code_verifier
    A-->>C: access_token + id_token (+ refresh_token if issued)
    Note over C: Verify ID token, create app session
    C->>R: GET /api/orders with Bearer access_token
    R-->>C: 200 OK: authorized orders
    Note over C,A: Access token expires
    C->>A: POST /token: grant_type=refresh_token (if available)
    A-->>C: New access token (+ new refresh token if rotated)
    C->>R: GET /api/orders with new access token
~~~

### 3.1. Step to Obtain the Authorization Code

Simplified request example for clarity (sample values are not real credentials):

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&scope=openid%20profile%20orders.read&state=state-random-123&nonce=nonce-random-456&code_challenge=challenge-value&code_challenge_method=S256 HTTP/1.1
Host: login.example.test
~~~

Login Server authenticates the user and returns an **authorization code**, never returning tokens in the callback URL in this flow. The client verifies **state** against response swapping and supplies the **code_verifier** matching **code_challenge** (PKCE) when exchanging the code. **Nonce**, if sent in the OIDC request, must match the returned ID token. Values for state, nonce, and PKCE verifier must be cryptographically random and bound to the exact login transaction.

~~~http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=one-time-code&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&client_id=shop-web&code_verifier=original-random-verifier
~~~

A confidential client must also authenticate itself as configured (client authentication); public clients must never assume they can keep a client secret confidential.

### 3.2. Token Endpoint Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "example-access-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile orders.read",
  "id_token": "example-signed-id-token-jwt",
  "refresh_token": "example-opaque-refresh-secret"
}
~~~

This is an **illustrative** response, not a rule that every provider returns all three tokens. **expires_in** gives the access token lifetime in seconds; do not treat it as the default lifetime of the ID token or refresh token. Depending on the provider, a refresh token may be omitted, require **offline_access**, or have separate conditions. On subsequent refreshes, the response also does not necessarily include a new ID token.

### 3.3. Calling the REST API with the Access Token

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json
~~~

Orders API must confirm the token was issued **for Orders API**, is still valid, and grants order-reading permission. Even when valid, the API must still verify the user/tenant has access to **each specific order**; having scope **orders.read** does not mean reading every order.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-101", "ownerId": "user-42", "total": 320000 }
  ]
}
~~~

Never substitute the ID token for the access token in the header, even if both tokens are signed by Login Server and contain the same **sub** field.

## 4. Examining Each Token Type

### 4.1. Access Token: Authorization Credential for a Resource

If the access token is a JWT, its payload **might** look like this:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders.read",
  "iat": 1780000000,
  "nbf": 1780000000,
  "exp": 1780000600,
  "jti": "at-001"
}
~~~

- **iss**: issuer; must match the identity provider trusted by the API.
- **aud**: audience. Orders API expects **orders-api**; an access token with aud **billing-api** must be rejected, even with a valid signature.
- **exp/nbf/iat**: expiration, not-before, and issued-at timestamps. The API validates time bounds with a reasonable clock skew.
- **scope** (or another permission claim per provider): limits delegated capabilities. Enforcing permissions per endpoint and resource remains the API's responsibility.
- **sub**: token subject; interpretation depends on the grant and issuer contract. It is not always an end user's ID.
- **jti**: optional token identifier, useful for correlating logs/revocation events by design; does not replace signature, audience, or expiry checks.

**JWT is only an encapsulation format for claims**, not a permission type. An access token can be an opaque string; the Resource Server then uses **token introspection** or an issuer-specified verification mechanism to check whether the token is active and inspect its audience and permissions. Never try to parse an opaque string as a JWT, and never assume a JWT is valid for every API in the same system.

A **Bearer** access token means **anyone possessing the token can use it** within its allowed scope. To reduce replay risk after token leakage, consider sender-constrained tokens via DPoP or mTLS where infrastructure supports it; the Resource Server must then verify the binding proof, not just the JWT.

### 4.2. ID Token: Authentication Result for the OIDC Client

Illustrative ID token payload:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user-42",
  "aud": "shop-web",
  "iat": 1780000000,
  "exp": 1780000300,
  "auth_time": 1779999950,
  "nonce": "nonce-random-456",
  "email": "customer@example.test"
}
~~~

Key point: **aud is shop-web**, because the ID token answers "which subject did Login Server authenticate for this client?" It is not a ticket issued for Orders API. The OIDC client must validate the signature with the issuer's trusted keys, **iss**, **aud** containing its own client_id, validity timestamps, **nonce** if sent, and OIDC checks for the flow. If **azp** is present, verify the authorized party per OIDC rules; claims like **auth_time** and **at_hash** must be handled when required by the protocol.

**sub** (paired with **iss**) is usually a more stable identity key than email. Email addresses can change and are not guaranteed verified or globally unique; avoid using email as an internal authorization key merely because it appears in the ID token.

After validating the ID token, the web app can establish its **own login session** via a secure session cookie. This session is distinct from the API access token: browser-to-web-server requests can use the session cookie, while the web server uses the access token when calling Orders API.

**Typical mistake:** an API receives a validly signed ID token and infers the user may view orders. The signature only proves the token was signed by the issuer and unmodified; the audience is still **shop-web**, not **orders-api**. Accepting it creates a **token substitution/confused deputy** vulnerability.

### 4.3. Refresh Token: Credential to Request New Tokens at the Authorization Server

A refresh token is a high-value secret because it can sustain access across multiple access-token lifetimes. The client sends it **only to the token endpoint**:

~~~http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=example-opaque-refresh-secret&client_id=shop-web
~~~

The authorization server checks that the token belongs to the matching client/grant, is unexpired, has not been revoked, and satisfies replay protection policies. Confidential clients authenticate as configured. A response might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "new-example-access-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "new-example-refresh-secret"
}
~~~

With **refresh-token rotation**, each successful refresh returns a new refresh token; the client stores the new token securely and stops using the old one. If reuse of an old token is detected, the Authorization Server may treat it as compromise and invalidate the session chain per policy. For public clients, replay defenses like rotation or sender-constraining are especially important. Not all providers implement rotation identically; clients must follow the provider contract and also handle responses **without** a new refresh token.

If a refresh token is expired/revoked/invalid, the token endpoint typically returns the OAuth error **invalid_grant**; the client must clear related authorization state and restart the login/consent flow when appropriate. Never retry indefinitely, never send refresh tokens to a Resource Server, and never place them in URLs or logs.

## 5. Who Checks What? Trust Boundaries

| Component | Data Received | Must Verify | Must Never Do |
|---|---|---|---|
| Shop Web (OIDC client) | ID token from Login Server | Issuer, signature/algorithm, audience matching client_id, exp/iat, nonce if present, OIDC conditions | Use the ID token as a bearer token for Orders API |
| Orders API (Resource Server) | Access token in Authorization header | JWT: signature, issuer, audience, exp/nbf, permissions; opaque: introspection and corresponding attributes; plus per-order permissions | Only decode the JWT or check sub/email; accept tokens issued for another client/API |
| Login Server (Authorization Server) | Authorization code, refresh token, client authentication, PKCE verifier | Code/client/redirect URI/PKCE binding; refresh token/client/revocation/rotation | Issue new tokens from an invalidated refresh token |
| Browser/mobile app | Session data and permitted tokens | State and transaction binding; PKCE; storage and lifecycle per client type | Put tokens in query URLs, public logs, or hardcode long-lived secrets |

### Distinguishing Authentication, Authorization, and Object-Level Authorization

- **Authentication**: "Who signed in?" The OIDC client verifies the ID token and manages the session.
- **Authorization at the API boundary**: "Does the request carry a valid access token and required scope?" The Resource Server checks the bearer token and permissions.
- **Object-level authorization**: "Is this subject/tenant allowed to view ord-101?" The business layer checks owner, tenant, role, and policy; never infer full access from scope alone.

Two access tokens may carry the exact same **orders.read** scope, yet if **sub/tenant** differ, the returned orders must differ. A client sending **userId** in a query parameter has no security value unless the API matches it against the verified principal.

### JWT vs. Opaque Does Not Determine a Token's Purpose

A properly signed JWT can still be rejected for wrong **aud**, wrong **iss**, expiration, missing scope, or being meant only for an OIDC client. Conversely, an opaque access token is valid if the API obtains a trusted introspection result from the Authorization Server confirming active status and required constraints. Never identify a token's purpose merely by whether the string has three dot-separated segments.

## 6. HTTP Status Codes and Client Behavior

Suppose Orders API requires a valid access token with scope **orders.read**.

| Case | Correct API Response | What Should the Client Do? |
|---|---|---|
| No access token provided | **401 Unauthorized**, usually with **WWW-Authenticate: Bearer** | Obtain a valid access token before retrying |
| Expired access token, bad signature, wrong issuer or audience | **401 Unauthorized**, optionally with **invalid_token** | If a valid refresh token exists, attempt controlled refresh; otherwise re-authorize |
| Valid access token lacking **orders.read** | **403 Forbidden**, optionally with **insufficient_scope** | Do not retry indefinitely; request proper permissions if UX permits |
| Sufficient scope, not permitted to view specific order | **403 Forbidden** or **404 Not Found** per resource-hiding policy | Do not infer resource permissions solely from scope |
| Valid token and permissions | **200 OK** (or appropriate 2xx per operation) | Process the response data |
| Refresh token no longer valid | **400 Bad Request** at the **token endpoint**, typically **invalid_grant** | Discard refresh state and restart the login/authorization flow |

Example response for an invalid bearer token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Example response for insufficient permissions:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
~~~

**401** expresses missing or unacceptable authentication credentials for the API; **403** expresses accepted credentials with insufficient permissions. The **WWW-Authenticate** header follows RFC 6750 and operational policy; never return token contents, signing keys, or sensitive internals in error bodies. The refresh endpoint is not a Resource Server endpoint, so **invalid_grant** does not necessarily return 401.

## 7. Implementation with Java and Spring Security

The following example uses **two separate applications**: Orders API acting as the Resource Server, and Shop Web acting as the OIDC Client. Separating roles prevents accidentally sending an ID token to the API. Examples use Spring Boot 3.x/Spring Security 6.x and modern Java; URLs/issuer/audience are illustrative placeholders to replace per provider.

### 7.1. Orders API: Validating Access Tokens and Audience

Add **spring-boot-starter-web**, **spring-boot-starter-security**, and **spring-boot-starter-oauth2-resource-server**. Login Server publishes JWKS at a configured/trusted address; the app never trusts **jku** or key URLs supplied by a token.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurity {
    private static final String ISSUER = "https://login.example.test";
    private static final String AUDIENCE = "orders-api";

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            // Only justified for stateless APIs using bearer headers,
            // without cookie sessions authenticating requests.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://login.example.test/.well-known/jwks.json")
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience() != null
                && jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Wrong token audience", null));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator
        ));
        return decoder;
    }
}
~~~

Here **JwtValidators.createDefaultWithIssuer** validates the issuer and default JWT rules (including timestamps); the custom validator checks **audience**. NimbusJwtDecoder verifies the signature using trusted keys from JWKS. Spring Security maps **scope/scp** claims by default into authorities prefixed with **SCOPE_**, so **orders.read** matches **SCOPE_orders.read**. If the provider uses a different permission claim, configure an explicit **JwtAuthenticationConverter**.

**Implementation note:** disable CSRF as shown only if the API truly relies solely on bearer headers and uses no browser-attached cookies/sessions for authentication. Cookie-based web applications need their own CSRF policy. For opaque access tokens, replace the JWT setup with **opaqueToken/introspection** and proper authentication to the introspection endpoint; never try to decode opaque tokens as JWTs.

Illustrative controller reading the verified principal:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {
    @GetMapping("/api/orders")
    Map<String, Object> myOrders(@AuthenticationPrincipal Jwt jwt) {
        String subject = jwt.getSubject();

        // Replace empty list with a query filtering by owner/tenant
        // based on the server-verified subject and permissions.
        return Map.of("subject", subject, "items", List.of());
    }
}
~~~

In a real application, the service/repository must filter by principal/tenant or enforce per-record policies; the sample controller only illustrates reading the verified **sub**, not complete order management logic.

### 7.2. Shop Web: Using the ID Token for Sign-In and the Access Token for API Calls

The OIDC Client app uses **spring-boot-starter-oauth2-client**, with a client registration specifying issuer-uri, client-id, redirect-uri, the **openid** scope, and proper client authentication. For confidential web apps, the client secret must live in a secret manager or secure config. The **web application's** Spring Security configuration might look like:

~~~java
@Bean
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/").permitAll()
            .anyRequest().authenticated())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
~~~

After OIDC login, Spring Security validates the ID token during the OIDC flow, constructs an **OidcUser**, and manages the web session. When calling the API, retrieve the authorized client's **OAuth2AccessToken**:

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.stereotype.Controller;
import org.springframework.web.client.RestClient;

@Controller
class ShopWebController {
    private final RestClient ordersApi =
        RestClient.create("https://api.example.test");

    @GetMapping("/my-orders")
    @ResponseBody
    String orders(
        @AuthenticationPrincipal OidcUser user,
        @RegisteredOAuth2AuthorizedClient("shop-web")
            OAuth2AuthorizedClient authorizedClient
    ) {
        String loggedInSubject = user.getSubject();
        // The ID token was already processed during OIDC login:
        // loggedInSubject is only used for application session context.

        String accessToken =
            authorizedClient.getAccessToken().getTokenValue();

        return ordersApi.get()
            .uri("/api/orders")
            .headers(headers -> headers.setBearerAuth(accessToken))
            .retrieve()
            .body(String.class);
    }
}
~~~

**shop-web** in the annotation is the configured **registrationId**; real clients may use another name. For automatic refresh, integrate **OAuth2AuthorizedClientManager** with a provider supporting **refreshToken()** and store authorized clients securely server-side. The code shows how to pick the proper token; whether a refresh token is issued and auto-refresh applies depends on configuration/provider and must not be assumed unconditionally.

Pure browser SPAs have different constraints than backend web apps: SPAs are public clients and cannot keep a client secret. Choose Authorization Code + PKCE; when architecture permits, a **Backend-for-Frontend (BFF)** holding access/refresh tokens on the backend and sending only **HttpOnly, Secure, SameSite** session cookies to the browser reduces JavaScript token exposure. Session cookies require proper CSRF protection. Mobile apps should use OS secure key storage and PKCE.

### 7.3. When Should a Java Client Retry or Refresh?

A safe practice:

1. Check access-token expiration with a small safety buffer to avoid clock-skew failures.
2. When refresh is needed and the client actually holds a refresh token, send the **refresh token to the token endpoint** via the authorized client manager.
3. Persist new tokens atomically; with rotation, replace the old refresh token immediately and synchronize concurrent requests so two threads do not reuse the same refresh token.
4. Perform controlled API retries on **401 invalid_token** when refresh applies. Only retry write requests after evaluating **idempotency** and replay safety.
5. If refresh fails with **invalid_grant**, clear related authorization state and require re-authentication/re-consent. **403 insufficient_scope** must never be "fixed" by an infinite refresh loop.

Never log raw tokens, even in HTTP loggers, exceptions, or tracing systems. When investigating incidents, log error codes, request IDs, hashed token IDs, or approved non-secret metadata.

## 8. Security and Common Design Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| API accepts ID token because signature is valid | Client-intended token used to access API (token substitution) | API accepts only access tokens with matching issuer/audience and permissions |
| Only Base64-decoding JWT and reading sub/scope | Forged or tampered tokens bypass validation | Verify signature/algorithm, issuer, audience, timestamps, permissions; never trust unverified data |
| API checks scope only, skips owner/tenant | Leaking other users' orders (BOLA/IDOR) | Enforce per-record authorization in the business layer |
| Sending refresh token in Authorization header to API | Long-lived secret exposed to systems that should not receive it | Send refresh tokens only to the trusted token endpoint |
| Reusing one access token across all APIs of the same issuer | Token used outside its target resource | Bind audience, scope, and policy per API |
| Storing long-lived tokens in localStorage or URLs | XSS, browser history, logs/proxies can expose tokens | Prefer BFF/secure sessions where appropriate; dedicated secure storage for native apps |
| Skipping nonce/state/PKCE checks | Vulnerable to response swapping or authorization code interception | Enforce state, PKCE S256, OIDC nonce when used, and exact redirect URIs |
| No rotation/revocation or inconsistent concurrent refresh handling | Stolen tokens reused longer; races trigger invalid_grant | Policy-driven rotation/sender-constraining, atomic replacement, reuse detection |
| Using ID token email as an immutable key | Misattributed identity when emails change or get recycled | Use issuer + subject pair and internal identity mapping |
| Treating logout as immediate revocation of all JWTs | Unexpired access tokens remain usable | Revoke refresh/session, keep access token TTL short; use state checks if immediate revocation is needed |

Additional operational points: enforce **HTTPS** for all endpoints and token transport; keep tokens out of query strings, logs, analytics, and error messages; apply least-privilege **scopes**; use pre-configured JWKS/issuers and allowed algorithms only; handle key rotation; apply rate limits and monitor refresh/reuse errors. **CORS** is a browser policy, not a substitute for backend token verification or authorization.

## 9. Testing Spring Security and HTTP Contracts

Testing must separate two layers: controller/filter-chain **authorization rules** and real token **validation**.

### 9.1. Testing Scope Rules with MockMvc

Add **spring-security-test** alongside test starters. Examples below assume **ApiSecurity** and **OrderController** above are loaded into the Spring context.

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturns401() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validPrincipalButMissingScopeReturns403() throws Exception {
        mvc.perform(get("/api/orders").with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void grantedScopeAllowsRequest() throws Exception {
        mvc.perform(get("/api/orders").with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }
}
~~~

**Important limitation:** MockMvc **jwt()** builds a test principal and **does not prove** the system validates real JWT signatures, issuers, audiences, or expirations. To test **JwtDecoder** configuration, sign tokens with a test key against a test JWKS server and send requests carrying **Authorization: Bearer** through the real filter chain; test bad signatures, wrong issuers, **aud=shop-web**, **aud=billing-api**, expired tokens, and key rotation.

### 9.2. Minimum Integration Test Matrix

| Input | Expected | Area to Observe |
|---|---|---|
| Missing Authorization | 401 + Bearer challenge | Security filter chain |
| Bearer ID token with aud **shop-web** | 401, even with valid issuer signature | Audience validation |
| Access token aud **billing-api** | 401 | Audience validation |
| Expired or signature-tampered access token | 401 | Time/signature validation |
| Valid access token missing **orders.read** | 403 | Scope authorization |
| Valid access token, sufficient scope, order belongs to another subject | 403/404 per policy | Object-level authorization |
| Valid access token, sufficient scope, matching owner | 200 | Happy path |
| Valid refresh token, rotation enabled | Issues new access token and refresh token | Token endpoint, atomic storage |
| Reusing a rotated refresh token | Rejected; reuse detected per policy | Replay detection |
| Invalid/revoked refresh token | Token endpoint returns **invalid_grant** | Client restarts login, no infinite retry |

Do not test only 2xx responses: test **POST/PATCH** with an expired access token to ensure clients do not blindly replay non-idempotent operations without protection, and test accessing another user's order even when the caller holds a valid scope.

## 10. Practice Scenarios

### Exercise 1: Choosing the Right Token

Given three credentials (all issued by Login Server):

- **T1**: JWT with **aud=shop-web**, **sub=user-42**, **nonce=n-1**, expiring in 5 minutes.
- **T2**: JWT with **aud=orders-api**, **scope=orders.read**, expiring in 10 minutes.
- **T3**: opaque string allowing fresh grants at the token endpoint, subject to a rotation policy.

Identify which token Shop Web uses to complete sign-in, which token calls **GET /api/orders**, and which token is used when T2 expires. Explain why Orders API must reject T1 even though both T1 and T2 are signed by the same issuer.

**Hint:** T1 is the ID token for the client; T2 is the access token for the API; T3 is the refresh token for the Authorization Server. Sharing an issuer does not make audiences equivalent.

### Exercise 2: Fixing an API Configuration

A Spring API contains code that only checks:

~~~java
if (jwt.getSubject() != null) {
    return orderService.listAll();
}
~~~

Redesign it to (1) verify issuer, signature, expiry, and **aud=orders-api** in the resource-server filter; (2) require scope **orders.read**; (3) filter orders by subject/tenant; (4) return 401 for invalid tokens and 403/404 for unauthorized resources. Write at least five tests covering the critical paths.

**Passing criteria:** Tokens with another client's aud are rejected; a valid access token does not allow reading every order; signature/audience tests run at the real token-verification layer, not just MockMvc jwt().

### Exercise 3: Handling a Refresh Race

Shop Web sends two concurrent requests after the access token expires. Both read the same refresh token **r1**; the first succeeds and receives **r2**, while the second resends **r1**, causing the provider to flag reuse.

Draw the sequence and propose a server-side **single-flight refresh** mechanism: all requests in the same session share one in-flight refresh operation, persist **r2** once under an appropriate transaction/lock, and then use the new access token. Specify how to handle refresh failure with **invalid_grant** and explain why an order-creating POST should not be arbitrarily replayed.

### Exercise 4: Inspecting an OAuth Response

A developer sees a response containing **access_token** and **expires_in**, with no **id_token** or **refresh_token**. State three valid hypotheses to check (e.g., whether the request included the **openid** scope, whether OIDC was actually used, and what the grant type/refresh-token policy is). Why does the absence of a refresh token not automatically indicate a protocol error?

## 11. Self-Check Questions

1. **If an access token is a JWT, is it an ID token?** No. JWT is a format; token type depends on purpose, issuer, audience, and issuance contract.
2. **Can an ID token be used as Bearer auth for a REST API?** Not in this standard design; ID tokens are issued for OIDC clients, while APIs require access tokens with matching audiences.
3. **Where should a refresh token be sent?** To the Authorization Server's token endpoint with appropriate client authentication/binding; never to a Resource Server.
4. **Is scope orders.read enough to view every order?** No. The API must still enforce object-level and tenant-level authorization.
5. **Can an expired access token always be refreshed?** No. A valid refresh token and provider permission are required; otherwise the authorization/login flow must restart.
6. **Is a JWT with a valid signature guaranteed to be accepted by the API?** No. Issuer, audience, timestamps, scopes, user bindings, and other policies also apply.

## 12. Standards References

- **OAuth 2.0 Framework**, RFC 6749: roles, authorization grants, access and refresh tokens — https://www.rfc-editor.org/rfc/rfc6749
- **Bearer Token Usage**, RFC 6750: Authorization header, WWW-Authenticate, invalid_token, and insufficient_scope — https://www.rfc-editor.org/rfc/rfc6750
- **PKCE**, RFC 7636: binding authorization codes to code_verifier — https://www.rfc-editor.org/rfc/rfc7636
- **Token Introspection**, RFC 7662; **Token Revocation**, RFC 7009: verifying opaque tokens and revoking grants — https://www.rfc-editor.org/rfc/rfc7662 and https://www.rfc-editor.org/rfc/rfc7009
- **JWT Best Current Practices**, RFC 8725; **OAuth 2.0 Security Best Current Practice**, RFC 9700: preventing token confusion, replay, and protecting refresh tokens — https://www.rfc-editor.org/rfc/rfc8725 and https://www.rfc-editor.org/rfc/rfc9700
- **OpenID Connect Core 1.0**: ID tokens, issuer/audience/nonce validation, and OIDC flows — https://openid.net/specs/openid-connect-core-1_0.html

**Takeaway in REST design:** Clients use **ID tokens** to understand OIDC sign-in results, Resource Servers use **access tokens** to authorize resource access, and Authorization Servers use **refresh tokens** to evaluate re-issuance requests. Every token must be validated by its intended recipient, with the right audience and security responsibilities.
