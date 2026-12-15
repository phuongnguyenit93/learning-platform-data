# Token Endpoint in OAuth 2.0 / OpenID Connect

## 1. What Is the Token Endpoint and Where Does It Sit in the Trust Model?

In OAuth 2.0, the **token endpoint** is the **Authorization Server** endpoint to which a client sends requests to **obtain an access token**, and when permitted, a **refresh token**. Depending on the grant type and OpenID Connect (OIDC) support, the response may also contain an **ID token**. This endpoint is where the Authorization Server verifies the client's authority and the validity of the grant, determines scope, lifetime, and token recipient, and issues credentials for the client to access a Resource Server.

Example URL in a Spring Authorization Server deployment:

```text
POST https://auth.example.com/oauth2/token
```

The `/oauth2/token` path is a common default in **Spring Authorization Server**, not a mandatory path across all OAuth/OIDC providers. Clients must read the provider's configuration, such as the `token_endpoint` field in metadata, or use an explicitly registered endpoint.

Within the **`SECURITY_TOKEN_SECURITY_FUNDAMENTALS`** module, the token endpoint should be viewed across the entire token lifecycle: **issuance → validating claims/scope/audience → use at the Resource Server → expiration/renewal → revocation or invalidation → detecting token theft/replay**. The token endpoint handles issuance and renewal; it connects with other components to enforce security decisions throughout the lifecycle.

### Learning Outcomes

After this lesson, you should be able to:

1. Accurately describe the role of the token endpoint compared to authorization, introspection, revocation, and the Resource Server.
2. Construct and parse token requests/responses using `application/x-www-form-urlencoded` and JSON.
3. Explain the `authorization_code`, `client_credentials`, and `refresh_token` grant types and the role of PKCE.
4. Distinguish access tokens, refresh tokens, ID tokens, JWTs, and opaque tokens; understand scope, audience, issuer, and claims.
5. Configure a basic token endpoint using Spring Authorization Server and identify the required checks and constraints.
6. Analyze errors, token replay, credential leakage, and scenarios where tokens must not be issued.

## 2. How Do the Authorization Server, Client, and Resource Server Interact?

Roles to distinguish:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity with authority to grant access to resources; usually a user. | A user granting an application permission to read orders. |
| **Client** | Application requesting authorization and using access tokens. | Web app, mobile app, backend job. |
| **Authorization Server** | Authenticates/approves grants, manages clients, issues and controls tokens. | `https://auth.example.com`. |
| **Resource Server** | Validates access tokens and enforces authorization to protect APIs. | `https://api.example.com`. |

Common endpoints:

| Endpoint | Purpose | Difference from the Token Endpoint |
| --- | --- | --- |
| `/oauth2/authorize` | Creates authorization requests, interacts with the user, and issues an authorization code when permitted. | Not where the client directly exchanges a code for an access token. |
| `/oauth2/token` | Processes grants, authenticates the client when required, and issues corresponding access/refresh/ID tokens. | Central topic of this lesson. |
| `/oauth2/introspect` | Allows authorized callers to check token status and attributes. | Not a token refresh endpoint. |
| `/oauth2/revoke` | Receives requests to revoke tokens per policy. | Revocation is distinct from refreshing. |
| `/oauth2/jwks` | Publishes public keys for JWT verifiers to check signatures. | Does not issue tokens and contains no private keys. |
| OIDC Discovery / OAuth metadata | Publishes endpoint URLs, client authentication methods, supported capabilities, etc. | Enables clients to locate the exact `token_endpoint`. |

The paths in the table illustrate a common configuration; never guess paths by string concatenation when integrating with another provider.

### Authorization Code + PKCE Flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Start login
    C->>C: Generate code_verifier, code_challenge, and state
    C-->>U: Redirect to authorization endpoint
    U->>AS: /authorize + client_id + redirect_uri + code_challenge
    AS->>AS: Authenticate user, handle consent and grant
    AS-->>U: Redirect to client with code and state
    U->>C: /callback?code=...&state=...
    C->>C: Verify state and retrieve corresponding code_verifier
    C->>AS: POST /token (code, redirect_uri, code_verifier)
    AS->>AS: Verify client, code, redirect_uri, and PKCE
    AS-->>C: access_token, possibly refresh_token and id_token
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify signature/introspection, aud, scope, exp...
    RS-->>C: Authorized data
```

**Key takeaway:** an authorization code is a temporary credential for exchanging tokens, not an access token. The user does not send username/password to the token endpoint in this flow. The token endpoint receives an **issued grant** and enforces the conditions for using that grant.

## 3. HTTP Contract of the Token Endpoint

### 3.1. Method, Content-Type, and HTTPS

In common OAuth 2.0 grant types, the client calls the token endpoint via **HTTP POST** over **TLS (HTTPS)**. Grant parameters are sent in form format:

```http
Content-Type: application/x-www-form-urlencoded
```

Do not send JSON such as `{"grant_type":"authorization_code"}` if the endpoint only supports standard OAuth form encoding; `Accept: application/json` does not alter the request body format the server expects.

Example request exchanging an authorization code from a **confidential client**, authenticated via HTTP Basic:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <BASE64_CLIENT_ID_COLON_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&
code=DEMO_CODE&
redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&
code_verifier=DEMO_PKCE_VERIFIER
```

Line breaks are added for readability. In an actual request, the body is a properly form-encoded string; the `Basic` credential contains the Base64 encoding of `client_id:client_secret` per the protocol encoding rules—**Base64 is not security encryption**. HTTPS protects credentials in transit. Never log the `Authorization` header value or token fields.

### 3.2. Successful Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_SAMPLE",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "REFRESH_TOKEN_SAMPLE",
  "scope": "orders.read"
}
```

Meaning of each field:

| Field | Meaning and Notes |
| --- | --- |
| `access_token` | Credential used by the client to call the Resource Server. May be a JWT or opaque token. |
| `token_type` | How to use the token; `Bearer` is common. A bearer token means anyone holding the token string can use it unless additional constraints apply. |
| `expires_in` | Access token lifetime in seconds from the response timestamp per server policy. |
| `refresh_token` | Token that may be used to request a new access token. **Not every grant/client is issued** a refresh token. |
| `scope` | Actual granted scopes (may differ from requested scopes). Per protocol, the response may omit `scope` when identical to the requested scopes. |
| `id_token` | May appear in an eligible OIDC flow; serves as authentication proof for the **OIDC client**, not a replacement for an API access token. |

Responses containing credentials must include `Cache-Control: no-store` and `Pragma: no-cache` per OAuth 2.0 requirements to prevent caching sensitive responses. `access_token` is not required to be a JWT: clients should treat it as an opaque string to be sent for its intended purpose.

### 3.3. Client Authentication at the Token Endpoint

| Client Type | Ability to Keep Secrets | Typical Approach at the Token Endpoint |
| --- | --- | --- |
| Backend/confidential client | Can store secrets/private keys in a protected server environment. | `client_secret_basic`, `private_key_jwt`, or another strong method supported by the server. |
| SPA running in browser | Cannot keep a client secret hidden from the user/browser. | Public client with `client_id`, Authorization Code + PKCE; never hardcode secrets in JavaScript. |
| Mobile app installed on user devices | Cannot rely on an embedded client secret as a confidential credential. | Public client + PKCE; apply platform-appropriate storage and redirect URI protections. |
| Machine-to-machine | Automated backend with secret/key management mechanisms. | Confidential client authenticating at the token endpoint, typically via `client_credentials`. |

**`client_id` is merely an identifier**, not authentication proof. Public clients lacking strong secrets can still participate in the Authorization Code Flow using PKCE and grant/redirect URI checks. Confidential clients must authenticate using their registered method; PKCE may additionally be required.

Do not accept multiple simultaneous client authentication methods in the same request when not permitted by the protocol/method, and never treat a `client_secret` embedded in a mobile app as a confidential secret.

## 4. The `authorization_code` Grant Type and PKCE

### 4.1. Why Does the Code Need Binding?

The Authorization Server issues a `code` for a specific client and redirect URI after processing an authorization request. The code:

- must have a short lifetime;
- must be exchangeable **only once**;
- must be bound to the exact `client_id` and verified redirect URI;
- must be bound to the PKCE `code_challenge` from the authorization request when PKCE is used;
- must not be used to obtain scopes outside the issued grant.

PKCE reduces the risk of **authorization code interception**: even if an attacker obtains the code, they lack the original `code_verifier` to exchange it for tokens. PKCE does not eliminate the need for confidential client authentication, redirect URI validation, CSRF prevention, or protection of issued tokens.

### 4.2. Generating `code_verifier` and `code_challenge`

The client generates a random `code_verifier` with sufficient entropy and a valid length per RFC 7636 (43–128 characters from the allowed character set). With the `S256` method:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

Java example generating verifier and challenge:

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class PkceUtil {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newVerifier() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    public static String challengeS256(String verifier) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
    }
}
```

`newVerifier()` in the example generates 32 random bytes and encodes them with unpadded Base64URL into 43 characters, meeting the minimum length. The client must keep `verifier` securely bound to a **specific authorization request**, and never include the verifier in the authorization URL.

### 4.3. Initial Request and Code Exchange Request

The client constructs an authorization request (URL-encoded when sent):

```text
GET /oauth2/authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&
  scope=openid%20orders.read&
  state=STATE_RANDOM&
  code_challenge=CHALLENGE_S256&
  code_challenge_method=S256
```

For OIDC, the client may send `nonce` according to flow requirements and characteristics; the nonce is verified when validating the ID token. After the Authorization Server approves, the client receives:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback?code=ONE_TIME_CODE&state=STATE_RANDOM
```

The client must **verify `state`** against the value bound to the request session before exchanging the code. Then it calls:

```bash
curl -i -X POST "https://auth.example.com/oauth2/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=authorization_code" \
  --data-urlencode "client_id=public-web-client" \
  --data-urlencode "code=ONE_TIME_CODE" \
  --data-urlencode "redirect_uri=https://client.example.com/callback" \
  --data-urlencode "code_verifier=ORIGINAL_VERIFIER"
```

The curl snippet illustrates a public client: it **does not** include a client secret in the request. In a real system, `public-web-client` must be registered with authentication method `none` and PKCE. For a confidential client, add the registered client authentication method (e.g., HTTP Basic); do not omit authentication simply because PKCE is used.

### 4.4. What Does the Token Endpoint Check?

1. Is `grant_type` supported and allowed for the client?
2. Which client is calling? If confidential, is the client authentication valid and using the registered method?
3. Does the code exist, is it unexpired, **unused**, and issued to the exact client?
4. Does `redirect_uri` in the token request match the binding of the authorization request? If present in the authorization request, exact matching per protocol rules must be verified.
5. When required, does `code_verifier` match the stored `code_challenge`, including `S256`?
6. Is the grant still valid, did the user approve the scopes, and are tokens issued within the granted scope?
7. Is the code state marked as used **atomically** to prevent concurrent requests from exchanging the same code twice?

If any condition fails, issue no token. The typical error for an expired, reused, or invalid-verifier code is `invalid_grant`.

> `state` and PKCE solve two different problems: `state` binds the callback to the client-initiated request (preventing CSRF/mix-up in appropriate designs); PKCE binds the **code exchange** to the client holding the verifier. In OIDC, `nonce` binds the ID token to the request context. One mechanism cannot completely replace the others.

## 5. The `client_credentials` Grant Type: Service-to-Service Calls

In machine-to-machine communication, the client represents **the application/service itself**; there is no user logging in or clicking consent on each request. The Authorization Server authenticates the confidential client and issues an access token with the scopes allowed for that client.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <ENCODED_SERVICE_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

Typical response:

```json
{
  "access_token": "SERVICE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "inventory.read"
}
```

Per OAuth 2.0, **refresh tokens are typically not issued** in `client_credentials`: upon expiration, the service can re-authenticate the client to obtain a new access token. Do not assume `sub` represents a human user or grant user-level permissions to a service token. The Resource Server must distinguish an application principal from a user principal if required by policy.

Test curl example (using placeholder values; never put real secrets in documentation or logs):

```bash
curl -i "https://auth.example.com/oauth2/token" \
  -u "inventory-service:DEMO_ONLY_SECRET" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=inventory.read"
```

In real deployments, retrieve secrets from a secret manager or secure runtime mechanism rather than passing them in command history.

## 6. The `refresh_token` Grant Type: Renewing Without Re-authenticating

Access tokens typically have short lifetimes to limit impact if stolen. A refresh token is a credential used at the **token endpoint** to request a new access token without repeating the full authorization flow.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>RS: Send old access token
    RS-->>C: 401 if token expired
    C->>AS: POST /token grant_type=refresh_token
    Note over AS: Authenticate client if applicable, verify refresh token
    AS-->>C: New access token, possibly new refresh token
    C->>RS: Send new access token
    RS-->>C: Return data if authorized
```

Example request from a confidential client:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_SAMPLE&scope=orders.read
```

During processing, the token endpoint must verify:

- Was the refresh token issued by the server, is it valid, unexpired, and unrevoked?
- Is the token **bound to the exact client** using it?
- Is client authentication required and properly verified?
- Are newly requested scopes a subset of the approved scopes? **Never expand permissions** during refresh alone.
- Are there revocation, rotation, reuse/replay detection, or sender-constrained token policies?
- Do session/user/tenant policies still permit issuing a new token?

### Refresh-Token Rotation and Replay

With **rotation**, upon each successful refresh, the Authorization Server issues a new refresh token and invalidates the previous one. If the old refresh token is presented again, the system can treat that as a signal that the credential was copied and act per policy, such as revoking the entire token family or requiring re-authentication.

```text
Initial: RT-1
  └── valid refresh → AT-2 + RT-2; RT-1 invalidated
        └── valid refresh → AT-3 + RT-3; RT-2 invalidated

Attacker replays RT-1 → reject; trigger suspicious handling if reuse detection is designed
```

**Note:** Enabling non-reuse of refresh tokens **does not automatically guarantee** full reuse detection and token-family revocation; you must verify the actual behavior of the implementation, state storage, and race conditions. For public clients, the OAuth Security BCP requires refresh tokens to be **sender-constrained or use rotation** to detect replay, if the server issues refresh tokens to that client type.

Refresh tokens must not be sent to the Resource Server or used as access tokens. Protect storage on the client, restrict scope/lifetime, and proactively revoke upon logout or detected risk per policy.

## 7. Other Grants and Extension Capabilities

The token endpoint can support additional grants if the **Authorization Server and client are registered** accordingly.

| Grant / Feature | Meaning | Implementation Notes |
| --- | --- | --- |
| Device Authorization Grant (RFC 8628) | Input-constrained devices use `device_code` to poll the token endpoint after the user approves on another device. | Enforce polling intervals, `authorization_pending`, `slow_down`, and expiry. |
| Token Exchange (RFC 8693) | Exchanges a subject token (and optionally an actor token) for a token better suited to a new resource/audience. | Must explicitly control delegation, audience, and actor relationships; never expand privileges unconditionally. |
| JWT Bearer Authorization Grant (RFC 7523) | Uses a JWT assertion as a grant in appropriate integrations. | Do not confuse the assertion grant with `private_key_jwt` used for client authentication. |
| Application-defined extension grant | Supports custom business flows when genuinely needed. | Requires a validator, policy, client allowlist, and equivalent security testing. |

**Resource Owner Password Credentials** and **Implicit Flow** are legacy designs with significant security risks; the OAuth 2.0 Security BCP recommends not using ROPC and avoiding issuing access tokens via implicit responses. For modern user-login applications, prefer Authorization Code + PKCE.

Never assume every Spring Authorization Server deployment supports extension grants just because an RFC exists. Check the library version and corresponding provider configurations.

## 8. How Are Access Tokens, Refresh Tokens, and ID Tokens Issued?

### 8.1. Distinguish Purpose Before Choosing Format

| Token Type | Valid Consumer | Purpose | Should It Be Used to Call Business APIs? |
| --- | --- | --- | --- |
| **Access token** | Resource Server specified by audience/architecture. | Authorizes resource access with granted scopes/permissions. | **Yes**, when the token was issued for that API. |
| **Refresh token** | Token endpoint / Authorization Server. | Requests new access tokens under an active grant. | **No.** |
| **ID token** (OIDC) | OIDC client (Relying Party). | Verifies user authentication outcome and login session claims. | **Not by default**; does not replace an access token. |
| **Authorization code** | Token endpoint when the client exchanges a valid code. | Temporary proof of grant in the Authorization Code Flow. | **No.** |

**JWT and opaque** are **formats/representation and validation strategies**, not synonymous with access/refresh/ID token types. An access token can be a self-contained JWT or an opaque string. A token having three dot-separated parts is not proof that it is trusted.

### 8.2. Example JWT Access Token

A JWT access token issued by the Authorization Server may have an illustrative payload like:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1900000900,
  "iat": 1900000000,
  "jti": "token-id-123",
  "client_id": "web-client",
  "scope": "orders.read orders.write"
}
```

| Claim | Why Is It Important? |
| --- | --- |
| `iss` | The Resource Server checks that the token was issued by a trusted issuer. |
| `sub` | The subject the token represents; must be understood as a user or client/service per grant. |
| `aud` | Target Resource Server(s) for the token; prevents using API A's token at API B. |
| `exp` / `nbf` / `iat` | Manages validity window and token usage conditions. |
| `scope` or `scp` | Granted permissions; mapped to authorities per Resource Server policy. |
| `client_id` | Client to which the token was issued; meaning and representation depend on profile/implementation. |
| `jti` | Token identifier, usable for monitoring/tracing/denylists by design. |

The Resource Server must verify the **signature and allowed algorithm**, trusted keys, `iss`, `aud`, timestamps, scope, and permissions on the business object. Clients must not add scopes/audiences to a payload and treat them as rights; claims in a token only carry authority after being issued by the Authorization Server and verified by the Resource Server.

JWTs typically **do not encrypt** the payload: Base64URL can be decoded to read claims. Avoid putting passwords, refresh tokens, unnecessary personal data, or secrets inside a JWT.

### 8.3. Opaque Tokens

An opaque access token can be a random string with no self-interpretable content. The Resource Server typically calls the introspection endpoint to check if `active=true`, along with client/user info, scope, and expiration. The advantage is centralized validity control by the Authorization Server; the trade-off involves latency, availability, and introspection caching.

Do not conclude that JWTs are "irrevocable" or opaque tokens are "instantly revocable" in every system: JWTs can use denylists/revocation or very short lifetimes; opaque introspection can be cached. The **issuance, verification, and revocation model** determines actual protection.

### 8.4. Scope, Audience, and Resource Indicators

A client permitted to request `orders.read` does not mean the token can be used at **every** Resource Server that understands that scope. The token endpoint must set the exact audience according to the client, grant, policy, and requested target resource.

If using **Resource Indicators for OAuth 2.0** (RFC 8707), the client can include `resource` in the authorization/token request per supported protocol to indicate the target resource. The server must validate and bind the appropriate audience; this is not a parameter letting the client arbitrarily pick any API.

```text
Client requests: scope=orders.read, resource=https://api.example.com/orders
Server verifies: client + grant + consent + policy
Server issues:   aud matching orders API, scope within granted set
Orders Resource Server: verifies aud + scope + data permissions
```

## 9. Internal Processing Pipeline of a Token Endpoint

An Authorization Server can model processing as follows:

```mermaid
flowchart TD
    A["POST /oauth2/token"] --> B{"Valid request?<br/>form, grant_type"}
    B -->|No| Z["Return OAuth error"]
    B -->|Yes| C["Identify and authenticate client<br/>if required"]
    C --> D{"Client allowed to use grant?"}
    D -->|No| Z
    D -->|Yes| E["Validate grant:<br/>code + PKCE / credentials / refresh"]
    E --> F{"Grant valid, not reused?"}
    F -->|No| Z
    F -->|Yes| G["Apply policy, scope, audience,<br/>TTL, token binding"]
    G --> H["Generate token + claims + signature<br/>or opaque string"]
    H --> I["Save authorization / rotation<br/>per design"]
    I --> J["200 JSON + no-store"]
```

**Ensuring atomicity:** marking an authorization code as "used" and rotating a refresh token must be protected against concurrent requests. If two requests can both exchange the same code or refresh from the same old token, that is a state-design bug, even if individual checks pass.

With OIDC, the token endpoint can issue an ID token when the grant matches the `openid` scope. The ID token needs issuer, subject, client audience, expiration, authentication time, and nonce if applicable; the OIDC client must **validate the ID token** per specification, not just decode JSON.

## 10. Configuring Spring Authorization Server

This section illustrates **Spring Boot 3 + Spring Security 6 + Spring Authorization Server 1.x** in a Servlet application. Specific APIs may vary by version; these are educational configuration snippets that must be paired with user login configuration, persistence, signing keys, and real dependencies.

### 10.1. SecurityFilterChain for the Authorization Server

Spring Authorization Server provides filters and authentication providers for its endpoints. Normally, you do not need to write a custom `POST /oauth2/token` controller to handle standard grants.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.authorization.config.annotation.web.configurers.OAuth2AuthorizationServerConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class AuthorizationServerSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain authorizationServerFilterChain(
            HttpSecurity http) throws Exception {
        OAuth2AuthorizationServerConfigurer authorizationServer =
                OAuth2AuthorizationServerConfigurer.authorizationServer();

        http
            .securityMatcher(authorizationServer.getEndpointsMatcher())
            .with(authorizationServer, server ->
                server.oidc(Customizer.withDefaults())
            )
            .authorizeHttpRequests(authorize ->
                authorize.anyRequest().authenticated()
            );

        return http.build();
    }
}
```

This registers the OAuth 2.0 Authorization Server infrastructure (and enables OIDC in the example) on the appropriate filter chain. For the Authorization Code Flow to prompt user login, the application must configure a **login filter chain** and corresponding user/session store. Without a client registry, signing keys, and an authorization service, the snippet above **is not a complete runnable application**.

In production, configure CSRF/cookie policies, redirects, sessions, and login flows appropriately rather than disabling CSRF application-wide simply because the token endpoint uses POST.

### 10.2. Setting the Issuer and Token Endpoint Path

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.authorization.settings.AuthorizationServerSettings;

@Bean
AuthorizationServerSettings authorizationServerSettings() {
    return AuthorizationServerSettings.builder()
            .issuer("https://auth.example.com")
            .tokenEndpoint("/oauth2/token")
            .build();
}
```

`issuer` is the Authorization Server's identity that JWTs and Resource Servers must match. Behind a reverse proxy, ensure the public issuer is configured **consistently** with the URL used by clients and APIs. Never allow an internal issuer to accidentally appear as a different public issuer across environments.

### 10.3. Registering a Confidential Client with Authorization Code + PKCE

```java
import java.time.Duration;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.oidc.OidcScopes;
import org.springframework.security.oauth2.server.authorization.client.InMemoryRegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

@Bean
RegisteredClientRepository registeredClientRepository(
        PasswordEncoder encoder) {
    RegisteredClient webClient = RegisteredClient.withId(
                UUID.randomUUID().toString())
            .clientId("web-client")
            .clientSecret(encoder.encode("DEMO_CHANGE_ME"))
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE)
            .authorizationGrantType(
                AuthorizationGrantType.REFRESH_TOKEN)
            .redirectUri("https://client.example.com/callback")
            .scope(OidcScopes.OPENID)
            .scope("orders.read")
            .clientSettings(ClientSettings.builder()
                .requireProofKey(true)
                .requireAuthorizationConsent(true)
                .build())
            .tokenSettings(TokenSettings.builder()
                .accessTokenTimeToLive(Duration.ofMinutes(15))
                .refreshTokenTimeToLive(Duration.ofDays(7))
                .reuseRefreshTokens(false)
                .build())
            .build();

    return new InMemoryRegisteredClientRepository(webClient);
}
```

Meaning:

- `client_secret_basic`: confidential client authenticates at the token endpoint using HTTP Basic; the secret must be managed securely, never hardcoded as `DEMO_CHANGE_ME`.
- `requireProofKey(true)`: requires PKCE when using Authorization Code Flow.
- `AUTHORIZATION_CODE` and `REFRESH_TOKEN`: the client may only use registered grants.
- `scope("orders.read")`: defines requestable scopes; the server still enforces grant/policy.
- `accessTokenTimeToLive` and `refreshTokenTimeToLive`: lifetimes aligned with system risk level.
- `reuseRefreshTokens(false)`: configures issuing a new refresh token on refresh per policy and implementation support; **does not guarantee automatic token-family reuse detection**.

`InMemoryRegisteredClientRepository` should only be used to understand flows or for testing. Production requires durable client and authorization/token state storage, secret management via secure tools, JWK/signing key configuration, rotation, and monitoring. Generating a new `UUID` on startup is also unsuitable for long-lived stable client configurations.

### 10.4. Public Client and PKCE

For SPAs/mobile apps unable to store a secret, create a `RegisteredClient` with:

```java
RegisteredClient publicClient = RegisteredClient.withId(
            UUID.randomUUID().toString())
        .clientId("mobile-client")
        .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("com.example.app:/oauth2redirect")
        .scope("orders.read")
        .clientSettings(ClientSettings.builder()
            .requireProofKey(true)
            .build())
        .build();
```

`ClientAuthenticationMethod.NONE` means the public client **does not use a client secret**, not that the Authorization Server skips grant validation. Redirect URIs must be strictly checked, PKCE must be enforced, and platform-appropriate token storage and callback protection must be defined. Issuing refresh tokens to public clients is a separate decision requiring review of library version and rotation/sender-constraint rules; do not assume refresh tokens will be issued merely because the grant is registered.

### 10.5. Self-Contained JWT, Opaque, and Access Token Configuration

Spring Authorization Server allows selecting the access token format per RegisteredClient. Example:

```java
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;
import org.springframework.security.oauth2.server.authorization.settings.OAuth2TokenFormat;

TokenSettings jwtTokens = TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.SELF_CONTAINED)
        .build();

TokenSettings opaqueTokens = TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .build();
```

- `SELF_CONTAINED` is a self-contained format typically implemented as a signed JWT; requires signing keys and an appropriate decoder.
- `REFERENCE` uses a reference/opaque token string; the Resource Server needs an appropriate validation mechanism, typically via introspection.

These are **illustrative TokenSettings objects**; they must be attached to the corresponding `RegisteredClient.tokenSettings(...)`. The token endpoint still returns `access_token` as a JSON string; the Resource Server chooses how to validate based on architecture and trusted configuration, not unverified content.

### 10.6. Adding Audience to a JWT Access Token

For JWT access tokens, a token customizer (applied only to the JWT encoding context) can set a server-determined audience:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.JwtEncodingContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Bean
OAuth2TokenCustomizer<JwtEncodingContext> jwtTokenCustomizer() {
    return context -> {
        if (OAuth2TokenType.ACCESS_TOKEN.equals(context.getTokenType())) {
            // Example: only grant audience matching approved policy.
            context.getClaims().audience(List.of("orders-api"));
        }
    };
}
```

In applications with **multiple Resource Servers**, do not hardcode `orders-api` for every client/token. Base audience (and scope) selection on registered policy and valid grants. You may need to check resource indicators or client-specific configuration. The Resource Server must then require the exact issued audience.

**Never arbitrarily write claims sent by the request** into the JWT without validation. Any `roles`, `tenant_id`, or `aud` must originate from verified sources and Authorization Server policy.

### 10.7. Key Components on the Spring Authorization Server Side

| Component | Role |
| --- | --- |
| `RegisteredClientRepository` | Stores client configuration: authentication method, grants, redirect URIs, scopes, token/client settings. |
| `OAuth2AuthorizationService` | Stores and retrieves authorization/code/token state to validate grants, refreshes, and revocation per design. |
| `OAuth2AuthorizationConsentService` | Manages consent when interactive user approval is used. |
| `OAuth2TokenGenerator<?>` | Generates appropriate tokens; can combine JWT generator and access/refresh token generators. |
| `OAuth2TokenCustomizer<JwtEncodingContext>` | Customizes JWT claims during token generation. |
| `AuthorizationServerSettings` | Configures issuer and public endpoints. |
| `OAuth2ClientAuthenticationFilter` | Handles OAuth client authentication at endpoints requiring client authentication. |
| `OAuth2TokenEndpointFilter` | Receives token requests and delegates to the grant-appropriate authentication provider. |

Usually, customize at library-supported extension points such as `tokenEndpoint(...)` with authentication converters/providers or success/error handlers for specialized requirements. If writing a new grant, design a dedicated token request converter, `AuthenticationProvider`, client/grant validation, and authorization persistence; do not add a custom controller issuing tokens while bypassing these layers.

## 11. OAuth Error Handling at the Token Endpoint

OAuth 2.0 defines JSON error responses using `error` codes. Examples:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "Authorization grant is invalid"
}
```

| `error` | Common Cause | Typical Status |
| --- | --- | --- |
| `invalid_request` | Missing/duplicate invalid parameter, malformed body, request violates protocol rules. | 400 |
| `invalid_client` | Unrecognized client or client authentication failed. | 401 when via appropriate HTTP authentication; possibly 400 depending on method. |
| `invalid_grant` | Code/refresh token expired, revoked, already used, wrong client/redirect URI/PKCE. | 400 |
| `unauthorized_client` | Client is not authorized to use the requested grant type. | 400 |
| `unsupported_grant_type` | Authorization Server does not support the submitted grant. | 400 |
| `invalid_scope` | Requested scope is malformed, invalid, or exceeds granted permissions. | 400 |

Do not return internal details to callers, such as "user A's refresh token exists but was revoked at 10:03", as this helps attackers infer credentials. Standard error codes paired with correlation IDs and server-side telemetry are usually sufficient for diagnostics.

### Distinguishing Errors at the Authorization Server and Resource Server

| Issue | Endpoint Typically Returning the Error | Points to Check |
| --- | --- | --- |
| Code used twice | Token endpoint: `invalid_grant` | One-time code, transaction/atomic update. |
| Wrong confidential client secret | Token endpoint: `invalid_client` | Client registration, credential, client authentication method. |
| Unregistered `client_credentials` grant | Token endpoint: `unauthorized_client` | Grant types on `RegisteredClient`. |
| Expired access token on API call | Resource Server: typically **401** | `exp`, introspection, decoder, clock skew. |
| Valid access token lacking scope | Resource Server: typically **403** | Authority mapping and endpoint policy. |
| Token carrying another API's audience | Resource Server: typically **401** | Token validation `aud`. |

**401/403 from a Resource Server does not mean the token endpoint must automatically re-issue permissions.** A client can only refresh if it holds a valid refresh token; scope/authorization errors require adjusting grants/consent or policy, and cannot be solved by infinite refresh retries.

## 12. Protecting the Token Endpoint Against Real-World Risks

### 12.1. Credential Stuffing and Brute Force

Attackers may attempt bulk guessing of client secrets, authorization codes, or refresh tokens. Required controls:

- Rate limiting, alerting, and monitoring per client, IP, and anomalous indicators as appropriate.
- Strong secrets stored in a secret manager; consider `private_key_jwt` or mTLS based on risk requirements.
- Short-lived, single-use authorization codes; enforce PKCE, client, and redirect URI checks.
- Error responses that do not disclose whether a client/username/token exists.

### 12.2. Token Theft and Replay

Stolen bearer access tokens can be replayed while still valid. Defense layers:

- Short access token TTL, narrow scope, narrow audience, and issue only when needed.
- Refresh-token rotation or sender-constrained refresh tokens as required for public clients; implement appropriate reuse detection.
- Consider **sender-constrained access tokens** via mTLS or DPoP when ecosystem-supported; the Resource Server must enforce the corresponding `cnf`/proof binding.
- Prevent token logging, credentials in URL query strings, uncontrolled browser local storage, XSS, and insecure transmission channels.
- Revocation mechanisms when risk is detected; note that already-issued JWTs may remain accepted until expiration if the Resource Server only checks offline.

**DPoP** requires proper proofs at relevant endpoints and replay controls (`jti`, `iat`, method/URL binding, etc.) per specification; simply adding a claim to a JWT does not automatically make a bearer token sender-constrained.

### 12.3. Browser-Based Authorization Code Flow

Authorization codes appearing in callback URLs can leak into browser history, server logs, telemetry, or `Referer` headers. Recommended practices:

- use `Referrer-Policy: no-referrer` on sensitive callbacks;
- process the code, verify state/PKCE, and navigate early to a clean URL;
- avoid embedding third-party scripts/pixels on the callback page before processing completes;
- never put access tokens/refresh tokens in query URLs;
- protect sessions/cookies and configure exact redirect URIs.

`Referrer-Policy` only restricts the source URL sent in `Referer`; it does not scrub data already written to logs, nor does it replace PKCE or XSS defenses.

### 12.4. Signing Key, Issuer, and Audience Management

- Only use approved signing algorithms and keys; never accept algorithm `none` or uncontrolled key selection from JWT headers.
- Establish JWK rotation, `kid`, and public key publication procedures; never publish private keys.
- Configure a stable public issuer, including exact scheme/host/path; keep metadata consistent.
- Bind audience to the target API; do not issue a "universal access token" for all Resource Servers merely because scope names overlap.
- Resource Servers must independently verify signatures/claims or introspection. A token endpoint 200 response **does not exempt** the Resource Server from validating the token.

### 12.5. Storage and Revocation

The Authorization Server needs to store sufficient information to manage grants, codes, refresh tokens, consent, and audit trails; consider hashes/token references instead of raw secrets/tokens where compatible with the library and verification requirements. Maintain logout/revocation workflows, client and user deactivation, retention policies, and protection of sensitive data.

In multi-node deployments, token issuance/exchange/revocation must synchronize necessary state so the same code/refresh token cannot be redeemed multiple times. When caching introspection or denylist results, define an acceptable staleness window.

## 13. Observability, Testing, and Troubleshooting

### 13.1. Check Metadata First

Before crafting requests manually, inspect provider metadata:

```text
https://auth.example.com/.well-known/openid-configuration
```

If the Authorization Server supports OIDC Discovery, the JSON metadata typically includes `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, and supported client authentication methods. For pure OAuth metadata, the discovery endpoint may differ. Never guess paths when the provider publishes them.

### 13.2. Minimum Test Cases

| Test Case | Request | Expected Outcome |
| --- | --- | --- |
| Valid authorization code | Fresh code, matching client/redirect/PKCE | 200, tokens issued within granted scope. |
| Code replay | Exchange the same code a second time | `invalid_grant`. |
| Wrong PKCE verifier | Valid code, wrong verifier | `invalid_grant`, no token issued. |
| Wrong redirect URI | Callback URI differs from bound value | Reject grant. |
| Invalid client credential | Invalid Basic secret/key | `invalid_client`. |
| Unregistered grant | Public client calls `client_credentials` | `unauthorized_client`. |
| Excessive scope | Requests additional unpermitted scope | Reject or grant only policy-permitted scope per protocol/policy; never escalate privileges unlawfully. |
| Expired refresh token | `grant_type=refresh_token` with expired token | `invalid_grant`. |
| Another client's refresh token | Client B uses refresh token issued to A | Reject grant. |
| Replay of rotated refresh token | Reuse old refresh token | Reject; handle reuse per policy if supported. |
| Access token with wrong audience | Use token issued for API A at API B | Resource Server B rejects. |
| Token endpoint without HTTPS | Attempt misconfiguration sending credentials over HTTP | Deployment must reject or redirect safely per architecture; never pass credentials over HTTP. |

### 13.3. Observability

Safe logs/metrics may record: request ID, client ID (once identified), grant type, success/failure outcome, OAuth error category, latency, issuer, token type, and applied policy (excluding tokens). **Never log** `client_secret`, `code`, `code_verifier`, `refresh_token`, `access_token`, or the full HTTP `Authorization` header.

For the issue "a newly issued token was rejected by the API", inspect in order: actual `issuer` and audience, algorithm/JWKS, time claims, scope, authority mapping, introspection configuration, and clock skew. The system must never lower authentication strictness to "fix" a 401.

## 14. Applied Scenarios

### Scenario A — SPA With a Secret in JavaScript Code

A frontend team wants to call `/oauth2/token` using `client_secret_basic` and places `client_secret` in the JavaScript bundle to reduce backend components.

**Analysis:** Any user loading the application can extract the secret; it is no longer a confidential credential. Design it as a public client + Authorization Code + PKCE, or use a backend-for-frontend (BFF) to keep tokens/secrets on the server according to the appropriate architecture.

### Scenario B — Expired Code, Requesting a "Temporary Grace"

The client resends an expired authorization code after a network interruption. Should the token endpoint issue an access token if `state` is still valid?

**Analysis:** No. `state` does not restore a code's validity. The client must initiate a new authorization flow when needed, preserving single-use code semantics and preventing replay.

### Scenario C — Token Issued for One API Used at Another API

The payment service sends an access token with `aud=["payments-api"]` to `orders-api`. Both APIs trust the same issuer and the token contains `scope=read`.

**Analysis:** The orders Resource Server must reject because the audience is not intended for it. The Authorization Server must issue a token with the correct audience for orders when the client is authorized; the token endpoint must not rely on a generic "read" scope to grant cross-API access.

### Scenario D — Copied Refresh Token

A legitimate client exchanges RT-7 for AT-8 + RT-8, and then an attacker reuses RT-7.

**Analysis:** With rotation, RT-7 must be rejected. With reuse detection, the server can flag suspicion and revoke the token family, lock the session, or require re-authentication. This requires explicit state and policy; the JSON response of the token endpoint alone does not solve the problem.

### Scenario E — A Client Using `client_credentials` Requests an `id_token`

A service account calls the token endpoint. The development team wants an `id_token` to call an API because "an ID token is also a JWT."

**Analysis:** `client_credentials` represents the client, not a user's OIDC login session. The Resource Server must receive an access token with the proper audience/scope; an ID token is a credential for the OIDC client to verify authentication, not a business bearer access token.

## 15. Summary and Deployment Checklist

1. The token endpoint processes **grants**, authenticates the client when appropriate, and issues **access tokens** and optionally **refresh tokens/ID tokens** depending on grant/protocol.
2. Standard OAuth token requests use **POST + `application/x-www-form-urlencoded` + HTTPS**; responses containing tokens are JSON and must prevent caching.
3. The Authorization Code Flow requires binding the code to client, redirect URI, expiration, single use, and **PKCE**; validate `state` on the client and OIDC `nonce` when applicable.
4. `client_credentials` is for applications/services, while `refresh_token` renews already-granted access **without automatically expanding scopes**.
5. Access tokens can be **JWT or opaque**; the two formats have different verification/revocation trade-offs. Refresh tokens and ID tokens serve different purposes than access tokens.
6. The Authorization Server must enforce **issuer, audience, scope, TTL, client policy, signing keys, rotation, revocation, and replay protection** per the trust model.
7. The Resource Server must still validate tokens and authorize resources; **a successful token issuance from the token endpoint does not guarantee the client is allowed to call every API**.
8. Test the token endpoint with reused codes, invalid PKCE, invalid issuer/client/grant, revoked refresh tokens, and mismatched audience/scope.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint, grant types, client authentication, token response, and errors.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): `code_verifier`, `S256`, and authorization code binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): avoiding weak flows, protecting refresh tokens, mitigating OAuth risks.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC token response, ID token, nonce, and verification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): checking token state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying target resources in tokens/grants.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): configuring and extending endpoints in Spring.
- [Spring Authorization Server — Core Model / RegisteredClient](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): client configuration, token settings, and authorization service.
