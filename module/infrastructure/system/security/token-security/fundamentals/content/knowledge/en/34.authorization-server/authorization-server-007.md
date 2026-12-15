# Authorization Service in an OAuth 2.0 Authorization Server

## 1. What Is the Authorization Service?

In the **OAuth 2.0/OIDC** model, the **Authorization Server (AS)** is the component that authenticates users or clients, processes authorization requests, and issues tokens for clients to access resources. After the AS issues an **authorization code**, **access token**, or **refresh token**, the system must track their grant state, usage conditions, and validity. That responsibility belongs to the **authorization service** layer.

In **Spring Authorization Server**, **`OAuth2AuthorizationService`** is the interface that saves, finds, and removes **`OAuth2Authorization`** objects. This is the core focus of this lesson. Distinguish clearly:

- **Authorization service** manages AS-side authorization/grant state.
- **`OAuth2TokenGenerator`** generates token values; the authorization service does not sign every JWT itself.
- **`OAuth2AuthorizationConsentService`** stores user consent for a client/scopes, separate from individual authorization lifecycles.
- **`RegisteredClientRepository`** stores registered client information, such as `client_id`, redirect URIs, and grant types.
- **Resource server** validates access tokens and enforces API permissions; it does not directly issue refresh tokens.
- **`AuthorizationFilter`** in Spring Security Resource Server protects endpoints; it differs from **`OAuth2AuthorizationService`** on the AS side.

An application logging in via the Authorization Code Flow needs to store the issued code so that **the subsequent code exchange** verifies the right client, redirect URI, PKCE, and unused state. After exchanging the code, the AS stores access/refresh token state to support refreshing, introspection, revocation, and related policies.

**The authorization service does not automatically ensure security merely by persisting data in a database.** Security comes from how providers validate tokens, synchronize transactions, configure clients, and enforce security policies end-to-end.

## 2. Position in the OAuth 2.0/OIDC Flow

| Component | Role |
|---|---|
| Client | Initiates the flow, receives authorization code/tokens, and uses access tokens for the right audience |
| Resource owner | User/entity capable of granting consent for an authorization request |
| Authorization server | Authenticates, approves grants, issues tokens, serves refresh/revocation/introspection |
| `OAuth2AuthorizationService` | Stores and retrieves `OAuth2Authorization` state of grants |
| `OAuth2AuthorizationConsentService` | Stores/retrieves principal consent information for a registered client |
| `RegisteredClientRepository` | Stores client registrations, redirect URIs, scopes, and settings |
| `OAuth2TokenGenerator` | Generates authorization/access/refresh/ID tokens according to the appropriate flow |
| Resource server | Validates access tokens and checks scope, audience, and business permissions |

~~~mermaid
flowchart LR
    C[Client] -->|Authorization and token requests| AS[Authorization Server]
    AS --> P[OAuth2 Authentication Providers]
    P --> RC[RegisteredClientRepository]
    P --> CS[OAuth2AuthorizationConsentService]
    P --> S[OAuth2AuthorizationService]
    P --> TG[OAuth2TokenGenerator]
    S --> DB[(Authorization Store)]
    CS --> CBD[(Consent Store)]
    AS -->|Access token| C
    C -->|Access token| RS[Resource Server]
    RS -->|Introspection if used| AS
~~~

In this architecture, an **access token** can be a **self-contained JWT** or an **opaque token**. The resource server can verify JWTs locally using the issuer's signature or query the AS via introspection; **refresh tokens** are strictly for the AS token endpoint. An **OIDC ID token** lets the OIDC client verify login and is not by default an access token for APIs.

Trust relationships must be maintained: **`client_id`** is not a secret; public clients cannot safely store `client_secret` in a browser; authorization codes must be restricted to single use; resource servers only accept allowed issuers/audiences and scopes.

## 3. What Does an `OAuth2Authorization` Object Store?

**`OAuth2Authorization`** models the state of a grant. It binds a registered client with a principal, grant type, granted scopes, and tokens/metadata within that authorization's scope.

| Attribute | Security Meaning |
|---|---|
| `id` | Internal identifier of the authorization record |
| `registeredClientId` | Connects the grant to an AS-registered/validated client |
| `principalName` | Subject associated with the grant |
| `authorizationGrantType` | Grant type, e.g., `authorization_code` or `client_credentials` |
| `authorizedScopes` | Effectively granted scopes, potentially narrower than requested client scopes |
| `attributes` | Protocol context stored by providers, never arbitrarily trusted from the client |
| `authorizationCode` | Authorization code if the flow issued one, with usage/expiration state |
| `accessToken` | Access token and associated metadata |
| `refreshToken` | Refresh token if permitted by grant/policy |
| OIDC ID token | ID token if the OIDC flow issued one |
| token metadata | Status info such as invalidated flag and token-type-specific claims |

Conceptual state after a successful authorization code exchange:

~~~text
Authorization grant:
  id                 = auth-123
  registeredClientId = browser-app-registered
  principalName      = user-42
  grantType          = authorization_code
  authorizedScopes   = { "orders.read" }

  CODE_A -> USED / INACTIVE
  AT1    -> ACTIVE, expiresAt: ...
  RT1    -> ACTIVE, expiresAt: ...
~~~

This is an **illustrative model**, not an official serialization format. Not every grant has a code, refresh token, or ID token. For instance, the **`client_credentials`** grant typically has no authorization code and must not be assumed to have a refresh token.

### 3.1. A Record Existing Does Not Mean the Token Is Still Valid

The authorization service may locate a record containing a token that is **expired**, **invalidated**, or otherwise no longer eligible for use. Therefore, OAuth logic cannot stop at calling `findByToken` and seeing a non-null result.

For tokens stored in the Spring Authorization Server model, the **active** status must be checked in the appropriate context. Other constraints such as registered client, redirect URI, PKCE, scope, sender binding, and grant policy must still be enforced by the provider.

### 3.2. Authorization Differs From Consent

**`OAuth2AuthorizationConsent`** records which permissions a user has approved for a client. Consent can remain after an authorization code is consumed or an access token expires. Conversely, deleting consent **does not automatically prove** that all existing refresh tokens have been revoked.

When a product offers a "Revoke application access" feature, decide explicitly whether to **remove consent**, **revoke authorizations/tokens**, or do both per policy. Never equate those operations.

## 4. Four Methods of `OAuth2AuthorizationService`

Conceptually, the interface has four operations:

~~~java
public interface OAuth2AuthorizationService {
    void save(OAuth2Authorization authorization);
    void remove(OAuth2Authorization authorization);
    OAuth2Authorization findById(String id);
    OAuth2Authorization findByToken(
        String token, OAuth2TokenType tokenType
    );
}
~~~

Signatures are simplified to focus on meaning; imports, annotations, and minor version differences are omitted.

| Method | Usage | Risk If Misused |
|---|---|---|
| `save` | Saves a new authorization or updates state after code exchange/refresh/revoke | Overwrites, lost updates, or issuing tokens when state was not persisted |
| `remove` | Removes an authorization per policy | Does not automatically invalidate JWTs verified offline by resource servers |
| `findById` | Looks up a grant by internal identifier | Returning sensitive data to an unauthorized party |
| `findByToken` | Looks up an authorization associated with a token of the specified type | Confusing "found" with "still active/permitted for use" |

Illustrative example of a refresh token lookup step:

~~~java
OAuth2Authorization authorization =
    authorizationService.findByToken(
        presentedRefreshToken,
        OAuth2TokenType.REFRESH_TOKEN
    );

if (authorization == null
        || authorization.getRefreshToken() == null
        || !authorization.getRefreshToken().isActive()) {
    throw invalidGrant();
}

// Must additionally check client binding, scope, expiration,
// sender-constraining, and refresh grant policy.
~~~

This is **pseudocode**: `invalidGrant` is an illustrative helper, not a guaranteed Spring method. This snippet is not a complete token endpoint; client authentication and atomicity checks must not be omitted.

Never log raw tokens during lookups, even when not found.

## 5. Authorization Service in the Authorization Code Flow

The Authorization Code Flow has two time-separated steps: **issuing the code** via redirect and **exchanging the code** at the token endpoint. The authorization service stores state to bridge both steps.

### 5.1. Issuing the Authorization Code

1. The client builds an authorization request with **`client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`**, and **`code_challenge`** if using PKCE.
2. The AS locates the registered client and validates redirect URI, grant type, scope, and policy.
3. The user authenticates/consents if required; the AS determines the effective granted scopes.
4. The AS generates a short-lived, random code bound to the registered client and grant conditions.
5. The provider saves the `OAuth2Authorization` containing the code into the authorization service.
6. The browser is redirected to the valid redirect URI with the code and state.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as OAuth2AuthorizationService
    B->>C: Log in
    C-->>B: Redirect to authorize + state + PKCE challenge
    B->>AS: Authorization request
    AS->>AS: Client validation, login, consent
    AS->>S: save authorization with CODE_A
    S-->>AS: Saved
    AS-->>B: Redirect code=CODE_A, state
    B->>C: Callback code + state
~~~

**PKCE `code_verifier`** must not be sent in the authorization request. For public browser clients, require **`S256`** and keep the per-transaction random verifier client-side until the token request.

### 5.2. Exchanging the Authorization Code

Typical token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=browser-app&code=<AUTH_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<VERIFIER>
~~~

The AS/provider must:

1. Identify the exact registered client and authenticate it if it is a confidential client.
2. Look up the authorization by code; confirm the code is unused, unexpired, and active.
3. Match client/redirect URI against the values bound when the code was issued.
4. For PKCE, validate `code_verifier` and match `S256(verifier)` against the stored `code_challenge`.
5. **Consume the code once only**, issuing access tokens and refresh tokens if permitted.
6. Save the updated authorization and return the token response.

~~~mermaid
flowchart TD
    A[Token request with code] --> B[Find authorization]
    B --> C{Code active?}
    C -- No --> X[invalid_grant]
    C -- Yes --> D{Matching client/redirect URI?}
    D -- No --> X
    D -- Yes --> E{PKCE and policy valid?}
    E -- No --> X
    E -- Yes --> F[Consume code, issue tokens]
    F --> G[save authorization state]
    G --> H[Return token response]
~~~

**Note on race conditions:** Two requests presenting `CODE_A` must not both succeed if both read the `ACTIVE` state. The `save`/`findByToken` interface **does not automatically guarantee atomic compare-and-swap**; checks and updates must be synchronized within the appropriate provider/store/transaction and tested across multiple instances.

## 6. Access Tokens: JWT, Opaque Tokens, and Authorization State

### 6.1. JWT Access Tokens

Example JWT claims signed by the AS:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "browser-app",
  "scope": "orders.read",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

When the resource server verifies **signature, issuer, audience, timestamps, token type, and scope** locally, it may not query the authorization service on every request.

Consequence: **deleting or invalidating an authorization at the AS does not cause this JWT to be rejected immediately** at the resource server if the RS only validates offline. Complementary mechanisms such as short TTLs, denylists, introspection, or appropriate status checks are needed if policy requires immediate revocation.

### 6.2. Opaque Access Tokens

An opaque token is a string without claims that a resource server can self-decode like a JWT. The RS typically calls **OAuth Token Introspection** at the AS, which looks up token state via the authorization service or an equivalent datastore.

Illustrative response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "browser-app",
  "scope": "orders.read",
  "aud": ["orders-api"],
  "exp": 1795400300
}
~~~

Aside from **`active`**, many metadata fields are optional depending on RFC 7662 and AS implementation. The RS must be certain it is querying **the right trusted AS** and check resource/audience, scope, client/tenant, and business permissions. **`active=true`** does not mean the token authorizes every action.

When the AS revokes a token, introspection can report **`active=false`**. However, if the RS caches introspection results, revocation propagation time depends on the cache TTL and consistency design.

### 6.3. Token Type and Audience

An **ID token** is issued for an OIDC client to verify login; an **access token** is issued for APIs; a **refresh token** is for the token endpoint. A valid signature does not make them interchangeable. Each component must verify **type, issuer, audience, expiry, and appropriate permissions**.

## 7. Refresh Tokens and Rotation Policy

Refresh tokens are sent to the AS token endpoint to request new access tokens. The authorization service helps the AS locate the grant associated with the refresh token and verify whether the token is still active.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Token Endpoint
    participant S as Authorization Service
    C->>AS: refresh_token=RT0
    AS->>S: findByToken RT0
    S-->>AS: Authorization + token state
    AS->>AS: Validate client, scope, expiry, binding
    AS->>AS: Issue AT1, optionally issue RT1
    AS->>S: save updated authorization
    S-->>AS: Saved
    AS-->>C: Token response
~~~

Before issuing new tokens, the AS must verify **the exact client**, that requested permissions do not exceed the grant, expiration, revoked state, and proof/binding where applicable.

### 7.1. Rotation Differs From Reuse Detection

One setting in Spring Authorization Server is:

~~~java
TokenSettings.builder()
    .accessTokenTimeToLive(Duration.ofMinutes(5))
    .refreshTokenTimeToLive(Duration.ofHours(8))
    .reuseRefreshTokens(false)
    .build();
~~~

This setting aims to **issue a new refresh token** during a refresh grant. It **does not automatically prove** that the implementation can detect every replay of an old token and correlate that replay to a **token family**.

| Need | Required State / Mechanism |
|---|---|
| Rotation | When RT0 is used successfully, RT1 is issued; RT0 can no longer be exchanged |
| Reuse detection | Recognizing RT0 is already USED when it reappears |
| Family revocation | When reuse is substantiated, revoking RT1 and family successors |
| Race safety | Two concurrent requests using RT0 must not issue two valid successors |
| Sender-constraining | Sender proves possession of a key/certificate bound to the token |

A model storing only the **current refresh token** may lose the lookup record for RT0 after rotation. The server then sees an unknown token without enough information to identify its family. Detecting reuse by family requires preserving **token digest, family ID, generation, USED/ACTIVE status, timestamps, and revocation scope** appropriately.

### 7.2. Legitimate Retries and Concurrent Contention

A client may resend RT0 because the response containing RT1 was lost. The server receives an already-used RT0, but cannot conclude from the token alone whether it is a legitimate retry or an attacker. Define a clear policy for this case; **never automatically return RT1 to anyone still holding RT0 during a grace period**, as that gives token thieves a window to continue access.

When two tabs send RT0 simultaneously, the backend must serialize or use **transactions + locking/CAS** so two active refresh tokens are never created. Clients should also coalesce refresh calls into a single task, while the server remains race-safe.

## 8. Authorization Service and Token State in a Security System

An authorization can transition through logical states:

~~~mermaid
stateDiagram-v2
    [*] --> Created: Issue authorization/code
    Created --> Issued: Valid code exchange
    Created --> Expired: Code expires
    Issued --> Refreshed: Valid refresh token
    Refreshed --> Refreshed: Subsequent refresh
    Issued --> Revoked: Revoked
    Refreshed --> Revoked: Revoked or reuse
    Issued --> Expired: Token/authorization expired
    Refreshed --> Expired: Expired
    Revoked --> [*]
    Expired --> [*]
~~~

This is a **conceptual lifecycle diagram**, not a mandatory status enum on `OAuth2Authorization`. In an implementation, individual tokens have their own expiration/invalidated states, and one authorization can contain both consumed tokens and active tokens.

Having an authorization service helps the AS track grants, but **protocol correctness** still depends on providers, validators, database consistency, and client policy.

## 9. Configuring `OAuth2AuthorizationService` in Spring Authorization Server

### 9.1. Using In-Memory in Learning Environments

Spring Authorization Server provides **`InMemoryOAuth2AuthorizationService`**, convenient for building examples or simple tests.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.InMemoryOAuth2AuthorizationService;

@Configuration
public class DevAuthorizationStoreConfig {

    @Bean
    OAuth2AuthorizationService authorizationService() {
        return new InMemoryOAuth2AuthorizationService();
    }
}
~~~

In-memory limitations:

- **Restarts lose data**, which can make authorization codes/refresh tokens unresolvable.
- Multiple instances maintain separate states, unsuitable for distributed grant handling.
- No durable storage, auditing, or large-scale cleanup mechanisms.
- Never equate a demo working on a single JVM with production architecture.

### 9.2. Using JDBC for Durable State

Another built-in implementation is **`JdbcOAuth2AuthorizationService`**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.server.authorization.JdbcOAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;

@Configuration
public class JdbcAuthorizationStoreConfig {

    @Bean
    OAuth2AuthorizationService authorizationService(
            JdbcTemplate jdbcTemplate,
            RegisteredClientRepository registeredClients) {

        return new JdbcOAuth2AuthorizationService(
            jdbcTemplate,
            registeredClients
        );
    }
}
~~~

**These two configurations are mutually exclusive alternatives**; do not register two beans of the same type in one application without an explicit selection mechanism.

For JDBC to work properly, you must:

1. Create a **schema compatible** with the Spring Authorization Server version in use, especially the authorization table and token/metadata columns.
2. Provide an appropriate **`RegisteredClientRepository`** so authorizations reference valid registered clients.
3. Manage DB migrations, indexes, connection pooling, and backups.
4. Protect DB credentials; enforce least-privilege access permissions.
5. Evaluate storage of sensitive tokens/attributes and encryption at rest where appropriate.
6. Verify **transactions and concurrency** during code exchange, refresh, and revocation.
7. Test thoroughly with multiple instances, failover, and concurrent requests.

**Do not assume `JdbcOAuth2AuthorizationService` hashes all tokens before storage.** Inspect the schema and serialization behavior of your running version; treat the authorization store and its backups as secret-containing assets. If choosing to store digests/HMACs for high-entropy opaque tokens, implement a compatible custom lookup; do not alter database columns and expect `findByToken` to continue working.

### 9.3. Registered Client and Token Policy Settings

The authorization service works with authorizations belonging to a registered client. Client registration, PKCE, grant types, token lifetimes, and scopes are managed separately. Sketch example for a **public browser client**:

~~~java
RegisteredClient browserClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("browser-app")
    .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
    .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
    .authorizationGrantType(AuthorizationGrantType.REFRESH_TOKEN)
    .redirectUri("https://app.example.test/callback")
    .scope("orders.read")
    .clientSettings(ClientSettings.builder()
        .requireProofKey(true)
        .build())
    .tokenSettings(TokenSettings.builder()
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .refreshTokenTimeToLive(Duration.ofHours(8))
        .reuseRefreshTokens(false)
        .build())
    .build();
~~~

This snippet shows only **relevant settings**, omitting imports, repositories, and full configuration. Allowing a public client to receive refresh tokens must be paired with appropriate protections, such as rotation or sender-constraining per the OAuth 2.0 Security Best Current Practice.

**`RegisteredClientRepository`** determines client registration and policy; **`OAuth2AuthorizationService`** stores actual authorization state. `TokenSettings` cannot replace replay checks, revocation, PKCE, or atomicity.

## 10. Boundaries Between Authorization Service and Other Components

To know where to fix an issue when a flow fails, pinpoint the exact responsibility.

| Component | What Does It Do? | What Does It Not Do Alone? |
|---|---|---|
| `RegisteredClientRepository` | Stores client metadata, redirect URIs, grants, and settings | Store consumed code state |
| `OAuth2AuthorizationService` | Saves/finds/removes grants and token metadata | Verify passwords or sign JWTs itself |
| `OAuth2AuthorizationConsentService` | Stores subject consent for a client | Automatically revoke all tokens when consent is deleted |
| `OAuth2TokenGenerator` | Generates tokens from token context | Transactionally persist authorization safely |
| Authorization Code Authentication Provider | Validates and processes code grants | Replace overall persistence |
| Refresh Token Authentication Provider | Processes refresh grants and token policies | Automatically guarantee token-family history under all configurations |
| Token Introspection Provider | Evaluates tokens per policy on introspection requests | Replace API resource authorization |
| Token Revocation Provider | Handles token revocation requests | Immediately invalidate offline JWTs at every RS |
| Resource Server `JwtDecoder` | Verifies signatures/claims at the API | Issue authorization codes or refresh tokens |

Specific class names and extension points must be checked against your application's **Spring Authorization Server version** during real implementation. Even though the framework supplies protocol providers, an authorization service extension must still respect the designed lifecycle and security invariants.

## 11. Revocation, Introspection, and Logout

### 11.1. Token Revocation via RFC 7009

A client can submit a token to the AS revocation endpoint:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_AUTHENTICATION>

token=<TOKEN_TO_REVOKE>&token_type_hint=refresh_token
~~~

This example assumes a confidential client with an appropriate authentication method. Public clients must not embed a static client secret in JavaScript; the endpoint must enforce constraints matching the client type.

The AS checks the client/authority, locates the related token, and records the revocation decision in authorization state. Per RFC 7009, revocation responses typically avoid disclosing whether a token exists. **Never allow an arbitrary client to revoke another client's token** unless permitted by policy.

Revoking a refresh token may also invalidate associated access tokens depending on policy and architectural capabilities. Distinguish **state at the AS** from **revocation visibility at the resource server**.

### 11.2. Introspection via RFC 7662

A resource server can ask the AS to inspect an access token:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RESOURCE_SERVER_AUTHENTICATION>

token=<ACCESS_TOKEN>
~~~

An expired, invalidated, or otherwise disallowed token may receive:

~~~json
{
  "active": false
}
~~~

However, not every RS calls introspection. A resource server verifying **JWT offline** will not automatically see that a token was marked revoked in the authorization service. With RSs using introspection and caching, revocation latency depends on cache TTL.

### 11.3. Logout, Consent Removal, and Token Revocation Are Not Synonymous

An application may:

- Clear its **session cookie** when the user logs out locally.
- Terminate the session at the **OpenID Provider** if OIDC logout is supported.
- Remove **`OAuth2AuthorizationConsent`** when the user revokes app permissions.
- Revoke **refresh tokens/authorizations** associated with the session or application.
- Invalidate access tokens if a mechanism coordinated with the resource server exists.

These are distinct operations that must be connected according to explicit policy. For example, a user logging out of one device does not necessarily log out all devices; conversely, when refresh token theft is detected, policy may require revoking an entire **token family**.

## 12. Consistency, Durability, and Anti-Replay

An **authorization store** is a security-critical component because it directly governs whether tokens can still be exchanged or validated.

### 12.1. Invariants to Protect

1. **Authorization codes are single-use** even under concurrent token requests.
2. Codes and refresh tokens must bind to the **exact registered client** and grant conditions.
3. **Redirect URI, PKCE, and issuer** must not be overridden by arbitrary values in subsequent token requests.
4. **Granted scopes** must not expand beyond the initial authorization.
5. **Expired/invalidated** tokens must not be used to issue new tokens.
6. **Refresh rotation** must not spawn multiple valid successors due to races.
7. **Revocation** must be durably saved before reporting success.
8. Never issue tokens if the AS cannot safely persist required state.
9. State across multiple instances must not conflict when deciding whether a token is active.
10. Tokens in databases, caches, backups, and logs must be protected as secrets.

### 12.2. Why Are Locks or Compare-and-Swap Needed?

Two concurrent requests exchanging `CODE_A`:

~~~text
Thread 1: findByToken(CODE_A) -> ACTIVE
Thread 2: findByToken(CODE_A) -> ACTIVE
Thread 1: issue tokens, save CODE_A USED
Thread 2: issue tokens, save CODE_A USED

Wrong result: the same code is exchanged twice.
~~~

A normal transaction does not always prevent this if both read the stale state and then write. **Atomic conditional updates**, row locking, optimistic locking/versioning, or appropriate serialization are required, with update results explicitly checked.

For refresh rotation, the same scenario can mint RT1a and RT1b from RT0. Such bugs must be tested against the real database and isolation level, including across multiple processes/instances.

### 12.3. Do Not Roll Back Revocation Decisions

If an application writes a revoked state inside a transaction and then throws an exception that rolls back the entire transaction before returning an OAuth error, the revocation decision may **fail to persist**. Design transaction boundaries so revocation decisions remain durable before returning error responses or completion notices.

Do not treat an HTTP success message as proof of revocation if the database commit failed.

### 12.4. Pruning Data Without Losing Reuse Evidence

Expired authorization records should be purged per retention policy. However, deleting consumed refresh token history too early can blind the AS to whether an old token is being replayed and which family it belongs to.

If policy requires reuse detection, retain **digests or identifiers of consumed tokens**, family, state, and timestamps for the defined window. Retention duration must balance detection capability against personal data protection and storage costs.

## 13. Issuer, Audience, and Multi-Tenant Isolation

The authorization service stores grants per registered client/principal, while the **resource server** must also check the issuer and audience of access tokens.

~~~text
Tenant A:
  issuer = https://identity.example.test/tenant-a
  audience = orders-a

Tenant B:
  issuer = https://identity.example.test/tenant-b
  audience = orders-b
~~~

If the system lets a token from Tenant B access `orders-a` simply because of a shared domain or key infrastructure, that is an **issuer/audience confusion** vulnerability. Required constraints:

- Issuers must be configured from trusted sources, never taken from an arbitrary URL in an unverified token.
- JWKS and signing keys are bound to the exact issuer; **`kid` is not globally unique**.
- Access token audience must target the exact API/resource server.
- Principals may need to be represented by the pair **`(issuer, subject)`** to avoid `sub` collisions across IdPs.
- Which tenant a registered client and authorization belong to must be enforced end-to-end across the flow.
- Introspection/revocation must be scoped to the proper AS/tenant and authenticate callers.

The authorization service does not replace checks in the token generator and resource server. An access token with a valid signature yet **wrong audience or token type** must still be rejected at the API.

## 14. Operations, Logging, and Data Protection

An authorization store may contain raw access/refresh tokens or sensitive attributes. At minimum:

- **Never log raw authorization codes, access tokens, refresh tokens, PKCE verifiers, or `client_secret`** values.
- Restrict DB access; protect backups, snapshots, and test environments containing sensitive data.
- Inspect how classes serialize/`toString` token metadata before enabling debug logging.
- Enforce TLS between the AS and databases/related services per deployment model.
- Maintain clear TTLs, retention policies, and cleanup jobs.
- Monitor transaction errors, `findByToken`/`save` latency, expired authorization counts, and DB health.
- Fail closed when protocol-required authorization state cannot be determined.

Events to log:

| Event | When Logged |
|---|---|
| `authorization_created` | New code/grant issued |
| `authorization_code_exchanged` | Code exchange succeeded |
| `authorization_code_reuse_rejected` | Consumed code reappeared |
| `refresh_succeeded` | Refresh grant succeeded |
| `refresh_reuse_detected` | Token history detected reuse |
| `authorization_revoked` | Grant/token revoked |
| `introspection_inactive` | Token no longer active |
| `consent_changed` | Consent updated/removed |
| `authorization_store_error` | Save/find/transaction failed |

Store request ID, authenticated client ID, verified issuer/tenant, grant type, error type, and a non-usable token fingerprint; avoid leaking credentials in observability payloads. A sudden spike in **`invalid_grant`** errors may stem from client retries, clock skew, concurrency bugs, or attacks: investigate in context.

## 15. Testing the Authorization Service

### 15.1. Essential Test Matrix

| Scenario | Expectation |
|---|---|
| Save and `findById` authorization | Accurately retrieves client, principal, scope, and token state |
| `findByToken` with valid token | Returns the exact associated authorization |
| Look up non-existent token | Returns no grant, leaks no sensitive info |
| Valid code, matching client/redirect/PKCE | Exchanged successfully once |
| Reuse authorization code | Rejected |
| Two requests exchanging the same code | At most one succeeds |
| Expired authorization code | No token issued |
| Wrong or missing PKCE verifier | No token issued when PKCE is required |
| Client mismatch or wrong redirect URI | Rejected |
| Scope request exceeding authorized scopes | Privileges not silently expanded |
| JWT revoked in AS | Introspection reflects state; verify offline RS limits |
| Inactive opaque token | Introspection returns inactive |
| Valid refresh | Issues new token within original permissions |
| Consumed refresh token after rotation | Rejected; handles reuse/family if policy requires |
| Two concurrent refreshes | Does not produce two valid successors against policy |
| Retry after lost refresh response | Follows defined retry/replay policy |
| Remove consent | Impact on grants/tokens enforced per policy, not assumed |
| Restart server using JDBC | Valid data retrieved again |
| Two AS instances | Observe consistent state, no double issuance from races |
| DB error saving state | Does not falsely report token issuance success |
| Revoke authorization | Grant unusable going forward; offline JWT handled separately |
| API receives token with wrong issuer/audience | Resource server rejects |
| Inspect logs and backups | No raw credential leakage |

### 15.2. Service-Level Test

Java pseudocode:

~~~java
OAuth2Authorization original =
    createAuthorizationForTest(registeredClient, principal);

authorizationService.save(original);

OAuth2Authorization loaded =
    authorizationService.findById(original.getId());

assertNotNull(loaded);
assertEquals(
    original.getRegisteredClientId(),
    loaded.getRegisteredClientId()
);

authorizationService.remove(loaded);

assertNull(
    authorizationService.findById(original.getId())
);
~~~

This test only proves **CRUD**. It **does not prove** single-use codes, safe refresh rotation, or enforcement of PKCE/client bindings.

### 15.3. End-to-End and Concurrency Testing

~~~text
Given:
  CODE_A is ACTIVE, bound to valid client and PKCE
When:
  Two token requests exchange CODE_A simultaneously, across two instances
Then:
  Only one request succeeds
  CODE_A cannot be exchanged again
  Authorization store holds consistent state
~~~

~~~text
Given:
  Refresh token RT0 ACTIVE and rotation policy
When:
  Two refresh requests use RT0 simultaneously
Then:
  Never produce two valid successors
  RT0 cannot be used further
  If token family reuse detection exists, reuse event is handled properly
~~~

Integration tests must use datastores and isolation levels sufficiently close to production. Sequential mocks will miss race conditions. Also test expiration, DB failures, restarts, key rotation, revocation/introspection, and API issuer/audience validation.

## 16. Common Misconceptions

**"`OAuth2AuthorizationService` is the JWT signature verifier."** False. It manages authorization state; token generators/decoders and providers handle cryptography and protocol logic.

**"`findByToken` returning a result means the token is active."** False. Status, expiration, client binding, and related policies must still be checked.

**"`OAuth2AuthorizationConsent` replaces `OAuth2Authorization`."** False. Consent and token issuance lifecycles are distinct.

**"Enabling refresh token rotation automatically detects every replay."** False. Identifying which family an old token belongs to requires retaining appropriate historical state; concurrency must also be solved.

**"Removing an authorization immediately kills all issued JWTs."** False if resource servers validate JWTs offline without introspection or denylist checks.

**"JDBC uses transactions, so all race conditions are eliminated."** Not automatically. Locking, isolation, and conditional updates must be verified.

**"In-memory is suitable for multi-instance production."** Not when durable authorization state shared consistently across nodes is required.

**"A token with the right scope can access every record."** False. The resource server must still enforce business authorization by resource owner, tenant, and other conditions.

## 17. Self-Check Questions

1. How does `OAuth2AuthorizationService` differ from `RegisteredClientRepository` and `OAuth2AuthorizationConsentService`?
2. What are the four methods of the `OAuth2AuthorizationService` interface?
3. Why is `findByToken` insufficient to determine whether a token can be used?
4. What details must an authorization code be bound to before issuing tokens?
5. What happens if two requests exchange the same authorization code without atomicity?
6. Why might revoking at the AS not cause a resource server to reject a JWT access token immediately?
7. When using opaque tokens, what is the role of introspection and what is the limitation of caching?
8. What is the difference between refresh token rotation and reuse detection?
9. Why must data in the authorization table, logs, and backups be protected like secrets?
10. When should `InMemoryOAuth2AuthorizationService` be used versus `JdbcOAuth2AuthorizationService`?
11. Why does deleting consent not equate to deleting all active tokens?
12. How do you separate issuers, audiences, and principals in a multi-tenant system?
13. Design a test proving a code cannot be exchanged twice across two AS instances.
14. If a revocation decision is saved but the transaction rolls back, what is the consequence?
15. When a refresh response is lost and the client retries the old token, what must be considered so as not to open a replay window?

**Remember:** In **Spring Authorization Server**, **`OAuth2AuthorizationService`** is the component managing authorization state. It stores and retrieves grant/token metadata so providers can handle issuance, exchange, refresh, introspection, and revocation. A system is only secure when combining **client registration, consent, token generation, issuer/audience/scope validation, durable storage, atomic transactions, revocation, and anti-theft/anti-replay protections**.

## References

- **Spring Authorization Server Reference — Core Model and Components:** `OAuth2Authorization`, `OAuth2AuthorizationService`, `OAuth2AuthorizationConsentService`, and `RegisteredClientRepository`.
- **Spring Authorization Server API — `OAuth2AuthorizationService`, `InMemoryOAuth2AuthorizationService`, `JdbcOAuth2AuthorizationService`:** storing/retrieving authorization state.
- **Spring Authorization Server Reference — Protocol Endpoints and Token Settings:** authorization, token, introspection, revocation, and token policies.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization codes, refresh grants, scopes, and clients.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** protecting authorization codes.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** using bearer access tokens at resource servers.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active status and token metadata.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims, issuer, and audience of JWT access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting authorization codes, refresh tokens, token rotation, and sender-constraining.
- **OpenID Connect Core 1.0:** ID tokens, issuer, audience, and login verification.
