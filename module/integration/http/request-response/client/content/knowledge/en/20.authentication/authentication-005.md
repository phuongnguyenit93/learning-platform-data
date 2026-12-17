# OAuth2AuthorizedClientManager or Reactive Authorized Client Manager

## 1. The Problem: Where Does an HTTP Client Get an Access Token?

A service-integration application often needs to send:

```http
GET /api/products/p-42 HTTP/1.1
Host: catalog.example.invalid
Authorization: Bearer <access-token>
Accept: application/json
```

The question is not just “add a header.” The application must know which **client registration** to use, **whose** access token it is, whether the token is still valid, whether expiry requires a **refresh** or a **new token request**, where tokens are stored, how to react when the Authorization Server or Resource Server rejects a call, and how to avoid attaching tokens to the wrong host.

If you hand-write an interceptor that reads a token string from a global variable and always injects `Authorization`, the code might work in a demo yet fail in real systems:

- The token expires over time; the app keeps sending the stale token and hits 401.
- Every request calls the token endpoint → the Authorization Server becomes overloaded.
- User A's token is used for user B because the cache fails to distinguish principals.
- A background job lacking an `HttpServletRequest` tries to use a Servlet-context-dependent manager.
- A reactive WebClient calls `.block()` on the event loop to fetch a token.
- Access tokens are written into logs, metric tags, or forwarded along redirects to untrusted domains.
- The Resource Server returns `invalid_token`, yet the authorized-client store retains the stale record.
- Multiple app instances/pods use client credentials simultaneously without load coordination during token rotation.

Spring Security provides **`OAuth2AuthorizedClientManager`** and **`ReactiveOAuth2AuthorizedClientManager`** to centralize OAuth2 client state management, delegate to matching providers, and persist `OAuth2AuthorizedClient`, allowing HTTP clients to integrate cleanly to attach Bearer tokens.

This lesson belongs to the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients: URIs, headers, HTTP methods and responses, authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. This lesson centers on **choosing the right authorized client manager for your execution environment** and wiring it to HTTP clients.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `ClientRegistration`, `OAuth2AuthorizedClient`, authorized-client providers, repositories/services, managers, and HTTP request interceptors/filters.
2. Select one of the **four manager implementations** based on Servlet/Reactive and web-request/background context.
3. Configure `client_credentials` for machine-to-machine calls and `authorization_code`/`refresh_token` when users are involved.
4. Integrate Spring RestClient and WebClient, as well as invoke the manager directly with JDK HttpClient/Apache clients when needed.
5. Explain cache keys by `registrationId + principalName`, token expiry, clock skew, refresh/re-authorization, and failure handlers.
6. Classify token endpoint failures, Resource Server 401/403 responses, quotas, timeouts, retries, and security management.
7. Test token reuse, refresh, principal isolation, request counts, authorization failures, and cancellation.

**Version scope:** examples primarily target Java 17, Spring Boot 3.x / Spring Security 6.4–6.5, and Spring Framework 6.x. Some integrations such as `OAuth2ClientHttpRequestInterceptor` appeared in Spring Security 6.4; Spring Security 7.x introduces changes and higher baseline requirements. Examples illustrate 6.x principles and APIs; always verify against your active BOM and reference docs.

## 2. Distinguishing Actors in OAuth 2.0

| Component | Role | Example |
|---|---|---|
| **Client application** | Application calling a protected HTTP resource | Spring Boot integration service |
| **Authorization Server (AS)** | Issues access tokens per registered grant | `https://idp.example.invalid` |
| **Resource Server (RS)** | API validating tokens and scopes/authorization | `https://catalog.example.invalid` |
| **Resource owner/end user** | Entity owning data/permissions in user-delegated flows | Logged-in user |
| **Client registration** | Configuration of OAuth client ID, grant, scopes, token URI | `catalog-machine` |
| **Authorized client** | Association of client registration, principal, and issued token | `catalog-machine + integration-service + token` |

**OAuth2 Client differs from OAuth2 Resource Server:**

- `spring-boot-starter-oauth2-client` helps the application **acquire and use tokens** to call other APIs.
- `spring-boot-starter-oauth2-resource-server` helps the application **validate incoming tokens** on inbound requests.
- A gateway/service can play **both roles**, but never reuse inbound JWT validation configuration as outbound token management.

The token endpoint belongs to the Authorization Server; protected APIs belong to the Resource Server. An access token valid for resource A is **not automatically** valid for resource B: inspect `audience`, scopes, tenant, issuer, credential grant, and each upstream's contract.

### 2.1. Overall flow

```mermaid
sequenceDiagram
    participant App as Business service
    participant M as AuthorizedClientManager
    participant S as AuthorizedClientService/Repository
    participant P as AuthorizedClientProvider
    participant AS as Authorization Server
    participant RS as Resource Server
    App->>M: authorize(registrationId, principal)
    M->>S: Load existing authorized client
    S-->>M: Existing token or empty
    M->>P: Authorize/re-authorize if needed
    opt Missing/expired token
        P->>AS: Token endpoint request
        AS-->>P: Access token + expires_in
        P-->>M: AuthorizedClient
        M->>S: Save/replace authorized client
    end
    M-->>App: AuthorizedClient
    App->>RS: HTTP request + Authorization: Bearer ...
    RS-->>App: 2xx or 401/403/5xx
    Note over App,M: Resource server failures need explicit handling
```

One point to remember: **the manager acquires or retrieves tokens**, while the HTTP interceptor/filter attaches `Bearer` to the **actual request**. Calling `manager.authorize(...)` alone does not send a protected API request.

## 3. Spring Security Data Types and Responsibilities

### 3.1. ClientRegistration

`ClientRegistration` holds:

- `registrationId`: configuration identifier name used in code to select the client.
- `clientId` and client authentication method (`client_secret_basic`, `private_key_jwt`, ...).
- `authorizationGrantType`: such as `client_credentials` or `authorization_code`.
- `clientSecret` or a credential method not relying on a shared secret.
- `authorizationUri`, `tokenUri`, `redirectUri` if required by the flow.
- `scope` and provider metadata.

`ClientRegistrationRepository` (Servlet) or `ReactiveClientRegistrationRepository` (Reactive) **stores registration configurations**, not access tokens.

### 3.2. OAuth2AuthorizedClient

`OAuth2AuthorizedClient` comprises:

1. `ClientRegistration`.
2. `principalName` associated with the token in the client store.
3. `OAuth2AccessToken` (token value, issued/expires timestamps, scopes).
4. `OAuth2RefreshToken` if issued by the Authorization Server.

An `OAuth2AuthorizedClient` represents **state that already holds a token**, not merely configuration. `principalName` is the identifying key for the authorized client; for machine-to-machine, this can be a stable system name established by convention, **not** an actual end-user identity the client is impersonating.

### 3.3. AuthorizedClientProvider

`OAuth2AuthorizedClientProvider` or `ReactiveOAuth2AuthorizedClientProvider` decides **which grants can authorize/re-authorize** and performs the necessary token endpoint interactions. A provider can be built via:

```java
OAuth2AuthorizedClientProvider provider =
    OAuth2AuthorizedClientProviderBuilder.builder()
        .authorizationCode()
        .refreshToken()
        .clientCredentials()
        .build();
```

`OAuth2AuthorizedClientProviderBuilder` builds a composite delegating across enabled grants. Do not enable every grant type “just in case”; enable only grants permitted by the client registration and security requirements.

### 3.4. AuthorizedClientManager

`OAuth2AuthorizedClientManager`:

- Accepts an `OAuth2AuthorizeRequest`.
- Loads the authorized client by `registrationId` and principal.
- Passes it to providers to issue or re-authorize when appropriate.
- Delegates persistence on success and failure handling to the repository/service.
- Returns the authorized client or `null` if no provider applies or the operation cannot proceed per contract.

The reactive equivalent uses:

```java
Mono<OAuth2AuthorizedClient> authorize(
    OAuth2AuthorizeRequest authorizeRequest
);
```

When no authorized client exists, the reactive manager may emit `Mono.empty()`, whereas token-issuance failures are typically emitted as error signals. Never treat every empty result as “Authorization Server down”; distinguish unsupported grants, insufficient context, and actual errors.

## 4. Decision Matrix: Which Manager for Which Environment?

| Environment | Recommended manager | Related store/API |
|---|---|---|
| **Spring MVC/Servlet inside HttpServletRequest** | `DefaultOAuth2AuthorizedClientManager` | `ClientRegistrationRepository` + `OAuth2AuthorizedClientRepository` |
| **Job/service tier without HttpServletRequest** | `AuthorizedClientServiceOAuth2AuthorizedClientManager` | `ClientRegistrationRepository` + `OAuth2AuthorizedClientService` |
| **Spring WebFlux inside ServerWebExchange** | `DefaultReactiveOAuth2AuthorizedClientManager` | `ReactiveClientRegistrationRepository` + `ServerOAuth2AuthorizedClientRepository` |
| **Reactive scheduler/background without ServerWebExchange** | `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` | `ReactiveClientRegistrationRepository` + `ReactiveOAuth2AuthorizedClientService` |

This choice is based on **request context**, not merely whether the project has Reactor or Servlet dependencies.

- A Spring MVC app **can use WebClient**, yet when code runs inside a Servlet request, the Servlet-oriented integration may still be the right choice.
- An `@Scheduled` job in a Spring MVC app **has no** Servlet request → do not grab `DefaultOAuth2AuthorizedClientManager` by default and expect it to work as in a controller.
- A Spring WebFlux app with a background consumer/scheduler **has no** `ServerWebExchange` → use the service-style reactive manager.
- Having `Mono` does not permit calling blocking `OAuth2AuthorizedClientManager.authorize()` on a Netty event loop.

### 4.1. Two independent dimensions

```text
                         Request context          Background/service context
Servlet / blocking       DefaultOAuth2...        AuthorizedClientServiceOAuth2...
Reactive / WebFlux       DefaultReactive...      AuthorizedClientServiceReactive...
```

If an app makes outbound HTTP calls to a partner from a Kafka consumer, that is a **service context** even if the same process also hosts a web server.

## 5. `client_credentials`: Application Permissions, Not User Permissions

`client_credentials` is an OAuth 2.0 grant for a confidential client calling protected APIs under the **application's identity**. There is no login redirect, no browser required, and typically **no refresh token**: when the old access token expires, the provider requests a **new access token** using client credentials.

Typical flow:

```mermaid
sequenceDiagram
    participant J as Background job
    participant M as Service AuthorizedClientManager
    participant AS as Authorization Server
    participant RS as Partner API
    J->>M: authorize(catalog-machine, integration-service)
    M->>AS: POST /oauth2/token grant_type=client_credentials
    AS-->>M: access_token + expires_in + scope
    M-->>J: OAuth2AuthorizedClient
    J->>RS: GET /catalog Authorization: Bearer token
    RS-->>J: 200 JSON
    Note over J,M: Subsequent calls may reuse token until expiry
```

The HTTP token request usually looks like:

```http
POST /oauth2/token HTTP/1.1
Host: idp.example.invalid
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-encoded>

grant_type=client_credentials&scope=catalog.read
```

This illustrates `client_secret_basic`; depending on the Authorization Server, client authentication may use JWT assertions, mTLS, or another method. Never put client secrets in URLs or commit them to code. `Basic` data is Base64-encoded credentials, **not security encryption**; send only over verified TLS.

### 5.1. Spring Boot configuration

Dependencies per project build:

```text
org.springframework.boot:spring-boot-starter-oauth2-client
org.springframework.boot:spring-boot-starter-web
```

For reactive apps, use `spring-boot-starter-webflux` instead of the Servlet web starter. Import compatible Spring Boot/Spring Cloud BOMs; never pick random standalone Security versions.

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          catalog-machine:
            provider: integration-idp
            client-id: ${CATALOG_OAUTH_CLIENT_ID}
            client-secret: ${CATALOG_OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - catalog.read
        provider:
          integration-idp:
            token-uri: https://idp.example.invalid/oauth2/token

clients:
  catalog:
    base-url: https://catalog.example.invalid
```

`${CATALOG_OAUTH_CLIENT_ID}` and the secret are **environment-provided placeholders**. `example.invalid` hosts are documentation placeholders, not real services. Store secrets in a secret manager/environment per policy, never in repositories or public test files.

### 5.2. No OAuth2 Login needed for `client_credentials`

`client_credentials` generally needs neither `oauth2Login()`, `authorizationUri`, nor `redirectUri`. Use it in service/background contexts and explicitly specify `registrationId` and a **system principal**. Never use a user login as the credential source for machine-to-machine calls unless the permission model specifically requires it.

## 6. Servlet Requests: DefaultOAuth2AuthorizedClientManager

Inside a Spring MVC controller handling HTTP requests with session/principal state, use `DefaultOAuth2AuthorizedClientManager` and a repository persisting authorized clients across web requests.

```java
@Configuration(proxyBeanMethods = false)
public class ServletOAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager servletAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientRepository authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .authorizationCode()
                .refreshToken()
                .clientCredentials()
                .build();

        DefaultOAuth2AuthorizedClientManager manager =
            new DefaultOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

This is one **configuration option**; you do not need to declare a duplicate bean if Spring Security/Boot already auto-configures a manager meeting your needs. When defining two managers, use `@Qualifier` or distinct bean names so they are never mis-injected.

This manager is designed for an `HttpServletRequest`/`HttpServletResponse` context and `OAuth2AuthorizedClientRepository`. When invoked from a background thread lacking a request context, merely “adding a principal string” does not turn it into a service manager.

### 6.1. User-delegated access

When a user signs in via `authorization_code`, the authorized client can be bound to that user's principal. Interceptors/filters can pick the client token from the current authentication or an explicit `registrationId`. Keep user A/B isolation, tenant boundaries, and permission scopes strict.

Never pull user A's access token from `SecurityContextHolder` and save it as a **global token** for all users. Authorization Code + PKCE, consent, session/logout/revocation, and refresh token storage must follow security policy.

## 7. Background/Service: AuthorizedClientServiceOAuth2AuthorizedClientManager

Consider a nightly scheduled job calling the catalog API with no inbound HTTP request. Use the service-based manager:

```java
@Configuration(proxyBeanMethods = false)
public class MachineOAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager machineAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClientService);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Unlike the Servlet manager:

- The store is `OAuth2AuthorizedClientService`, not a request/session-scoped repository.
- It can be invoked inside `@Scheduled`, `@Async`, consumers, and service classes.
- It uses the `clientCredentials()` provider to mint a new token when absent or expired per provider semantics.
- It does not fabricate user permissions; the token carries the identity/scopes granted to the confidential client.

### 7.1. Invoking the manager directly

```java
OAuth2AuthorizeRequest authorizeRequest =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("integration-service")
        .build();

OAuth2AuthorizedClient authorized =
    machineAuthorizedClientManager.authorize(authorizeRequest);

if (authorized == null) {
    throw new IllegalStateException(
        "No authorized client for catalog-machine"
    );
}

OAuth2AccessToken token = authorized.getAccessToken();
```

`principal("integration-service")` is the **scope key for the authorized-client store**, not an authenticated end user. Under `client_credentials`, the app needs a stable principal name identified distinctly per application/tenant when required by policy.

**Never** print `token.getTokenValue()` or include it in exceptions. Tokens are bearer credentials: anyone holding one can exercise its permissions unless holder-of-key or sender constraints are added.

### 7.2. Never use a random principal per request

Using:

```java
.principal(UUID.randomUUID().toString())
```

for every machine-to-machine request changes the cache key every time, forcing the manager to request a new token on each call and growing the authorized-client store without bound. A stable principal enables proper scoped reuse.

Conversely, **do not** share one system principal across multiple tenants if each tenant requires distinct tokens/permissions. In multi-tenant setups, design principal partitioning/registration mappings systematically and test against token leakage.

## 8. Reactive: The Two Corresponding Managers

On the reactive side, equivalent types exist:

- `ReactiveOAuth2AuthorizedClientManager` is the interface returning `Mono<OAuth2AuthorizedClient>`.
- `DefaultReactiveOAuth2AuthorizedClientManager` operates inside `ServerWebExchange`, using `ReactiveClientRegistrationRepository` and `ServerOAuth2AuthorizedClientRepository`.
- `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` operates **outside ServerWebExchange**, using `ReactiveClientRegistrationRepository` and `ReactiveOAuth2AuthorizedClientService`.

The class names are easy to mix up because **AuthorizedClientService** appears as a prefix in the reactive class, while the non-reactive one also contains that phrase. Use the table in section 4 as your source of truth.

### 8.1. WebFlux with ServerWebExchange

```java
@Configuration(proxyBeanMethods = false)
class ReactiveWebOAuth2Config {

    @Bean
    ReactiveOAuth2AuthorizedClientManager webAuthorizedClientManager(
            ReactiveClientRegistrationRepository registrations,
            ServerOAuth2AuthorizedClientRepository repository) {

        ReactiveOAuth2AuthorizedClientProvider provider =
            ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                .authorizationCode()
                .refreshToken()
                .clientCredentials()
                .build();

        DefaultReactiveOAuth2AuthorizedClientManager manager =
            new DefaultReactiveOAuth2AuthorizedClientManager(
                registrations, repository);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Use in WebFlux request contexts where Spring Security can access `ServerWebExchange` and `Authentication`. Never fabricate a fake `ServerWebExchange` inside a job just to satisfy the manager; use the service-based implementation for background work.

### 8.2. Reactive background job: service-based manager

```java
@Configuration(proxyBeanMethods = false)
class ReactiveMachineOAuth2Config {

    @Bean
    ReactiveOAuth2AuthorizedClientManager
    reactiveMachineAuthorizedClientManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        ReactiveOAuth2AuthorizedClientProvider provider =
            ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Never block on the Netty event loop:

```java
// Never do this inside a reactive handler:
OAuth2AuthorizedClient client = reactiveManager
    .authorize(authorizeRequest)
    .block();
```

Compose the `Mono` instead, as shown next.

### 8.3. Calling the reactive manager directly

```java
OAuth2AuthorizeRequest authRequest =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("integration-service")
        .build();

Mono<OAuth2AuthorizedClient> authorized =
    reactiveMachineAuthorizedClientManager
        .authorize(authRequest)
        .switchIfEmpty(Mono.error(
            new IllegalStateException(
                "No authorized client configured")));
```

The publisher executes only upon subscription. An `OAuth2AuthorizeRequest` does not hold a fresh token itself; the provider may call the token endpoint upon subscription and store the result. Never manually call `subscribe()` inside a service and wait on a mutable field for the token to appear.

## 9. Side-by-Side Comparison of Servlet and Reactive APIs

| Feature | Servlet/blocking | Reactive |
|---|---|---|
| Manager interface | `OAuth2AuthorizedClientManager` | `ReactiveOAuth2AuthorizedClientManager` |
| Authorize | `OAuth2AuthorizedClient authorize(...)` | `Mono<OAuth2AuthorizedClient> authorize(...)` |
| Provider | `OAuth2AuthorizedClientProvider` | `ReactiveOAuth2AuthorizedClientProvider` |
| Provider builder | `OAuth2AuthorizedClientProviderBuilder` | `ReactiveOAuth2AuthorizedClientProviderBuilder` |
| Registration store | `ClientRegistrationRepository` | `ReactiveClientRegistrationRepository` |
| Session/web token store | `OAuth2AuthorizedClientRepository` | `ServerOAuth2AuthorizedClientRepository` |
| Background token store | `OAuth2AuthorizedClientService` | `ReactiveOAuth2AuthorizedClientService` |
| Web context manager | `DefaultOAuth2AuthorizedClientManager` | `DefaultReactiveOAuth2AuthorizedClientManager` |
| Service context manager | `AuthorizedClientServiceOAuth2AuthorizedClientManager` | `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` |
| Typical outbound bridge | `OAuth2ClientHttpRequestInterceptor` for RestClient; Servlet WebClient filter | `ServerOAuth2AuthorizedClientExchangeFilterFunction` |
| Nonblocking requirement | Not inherently | Never `block()` on event loop |

**Never** inject a blocking `OAuth2AuthorizedClientManager` into a Reactive WebClient request and invoke it inside a filter via `.block()` on a Netty I/O thread. Doing so risks thread blocking, latency spikes, or Reactor errors. If a blocking library truly must run inside a reactive flow, offload with bounded isolation, though preferring the native reactive manager is best.

## 10. Access Token Lifecycle: Cache, Expiry, Refresh, Renewal

The manager/provider handles one of these states:

```mermaid
flowchart TD
    A["authorize(registrationId, principal)"] --> B{"Authorized client stored?"}
    B -->|No| C["Provider requests new access token"]
    B -->|Yes| D{"Token usable per expiry/clock skew?"}
    D -->|Yes| E["Reuse token"]
    D -->|No| F{"Refresh token present and grant supported?"}
    F -->|Yes| G["Refresh token grant"]
    F -->|No| H{"client_credentials?"}
    H -->|Yes| C
    H -->|No| I["Switch to appropriate authorization flow"]
    C --> J["Save authorized client"]
    G --> J
    J --> K["Attach Bearer token to outbound HTTP call"]
    E --> K
```

### 10.1. Token expiry does not guarantee a refresh token exists

- `authorization_code` can typically receive a refresh token **if** AS/scopes/policies allow it.
- `client_credentials` **usually has no refresh token** per OAuth 2.0; the provider simply requests a new access token.
- Grant extensions such as `private_key_jwt`/JWT bearer/token exchange follow distinct policies requiring compatible providers.

Use **re-authorize** rather than “refresh” when tokens may need re-issuance via client credentials.

### 10.2. Clock skew

Tokens carry `expiresAt`; server and client clocks may drift slightly, or a token may be seconds from expiry mid-call. Spring Security providers support configuring `clockSkew` per API/version to treat tokens as expired slightly earlier.

Never alter a token's `expiresAt` or arbitrarily pad cached lifetimes. For long-running calls, you may need a TTL exceeding expected call duration, or a Resource Server contract accommodating boundary timing.

### 10.3. Cache keys and lifecycle

`OAuth2AuthorizedClientService` normally indexes authorized clients by `registrationId + principalName`. In user flows, `principalName` tracks the user; in machine clients, the system `principalName` serves as the service's token key.

| Keying approach | Outcome |
|---|---|
| Fixed machine principal + registration | Token can be reused across requests for that service |
| Random principal per attempt | Excessive token acquisitions and store churn |
| Same principal for different tenants needing separate tokens | Risk of cross-tenant credential leakage |
| Single registration for multiple audiences disallowed by AS | Access token has wrong audience/scope |
| Shared store across apps without principal/credential isolation | Cross-app token confusion |

An in-memory service holds per-JVM state: multiple pods keep separate tokens and request tokens independently. JDBC/R2DBC/durable services expand persistence across nodes, yet **do not automatically guarantee single-flight token acquisition**, encryption at rest, or distributed cache coherency; design and test those explicitly.

## 11. Token Endpoint Outcomes Differ from Resource Server Errors

There are **two OAuth error surfaces**:

1. **Authorization Server:** `manager.authorize`/provider calls the token endpoint and receives errors like `invalid_client`, `invalid_grant`, timeouts, 429, or 503.
2. **Resource Server:** already holding an access token, the client sends `GET /api/...` and the API returns HTTP 401, 403, or 5xx.

Default success/failure handlers on a manager typically handle **authorization or re-authorization flows** (token endpoint). That **does not mean** every HTTP 401 from a protected API automatically evicts the authorized client; you need a filter/interceptor failure handler configured accordingly.

### 11.1. `invalid_grant` and broken refresh tokens

When a refresh token becomes invalid, default failure handlers on managers can remove the stored authorized client (commonly on `invalid_grant`) to stop reusing stale state. Never automatically retry refresh tokens infinitely, because the cause may be revocation or missing consent.

With `client_credentials`, an `invalid_client` error usually indicates wrong secret/mTLS/config: raise an alert instead of retrying dozens of times per second like a transient error.

### 11.2. 401 can mean bad token; 403 can mean missing scope

| Status/error | Possible cause | Suggested handling |
|---|---|---|
| Token endpoint `invalid_client` | Wrong client ID/secret, assertion, or mTLS | Fail fast; alert on config/rotation |
| Token endpoint `invalid_grant` | Refresh token revoked/expired | Clear state per policy; re-authorize |
| Token endpoint 429/503 | AS rate-limited/unavailable | Bounded backoff, deadline, separate circuit/bulkhead |
| Resource API `401 + invalid_token` | Token expired/revoked/invalid audience/signature | Evict flagged token per handler; consider bounded reacquisition |
| Resource API `403 + insufficient_scope` | Token lacks permissions | Fix scope/config/consent; do not blindly retry same scope |
| Resource API 403 by policy | User/client unauthorized | Fail closed; no allow fallback |
| Resource API 5xx | Downstream application error | Retry only per HTTP semantics/idempotency |

A Resource Server might omit standard `WWW-Authenticate` headers, depriving failure handlers of OAuth error codes. Verify integration against the real API rather than equating every 401/403 with “token expired.”

### 11.3. Never automatically resend POST after 401 or timeout

If the Resource Server returns 401 after consuming a body, or the client receives no response, server state may be uncertain. While an interceptor may acquire a fresh token for **subsequent requests**, never automatically replay side-effecting POST/PATCH calls.

Safe retries require **replayable bodies + idempotency/deduplication + budgets/deadlines**; OAuth management does not waive those requirements.

## 12. Authorized-Client Stores and Security

### 12.1. Servlet

- `OAuth2AuthorizedClientRepository` maintains authorized clients across web requests, often backed by the session.
- `OAuth2AuthorizedClientService` stores authorized clients at the application level; the default implementation is typically `InMemoryOAuth2AuthorizedClientService`.
- `JdbcOAuth2AuthorizedClientService` can persist to a database using the appropriate schema.

### 12.2. Reactive

- `ServerOAuth2AuthorizedClientRepository` stores authorized clients per web exchange/session.
- `ReactiveOAuth2AuthorizedClientService` serves reactive service contexts; implementations commonly include `InMemoryReactiveOAuth2AuthorizedClientService` or `R2dbcReactiveOAuth2AuthorizedClientService` when configured.
- A reactive store interface does not guarantee non-blocking execution if a custom implementation calls blocking JDBC underneath.

### 12.3. Token storage rules

Access tokens, refresh tokens, and client secrets must be protected as secrets. Mandatory practices:

- Encrypt at rest where organizational policy requires; manage key rotation.
- Never log token values, refresh tokens, client secrets, private keys, or full Authorization headers.
- Enforce least-privilege access controls on the store; never let support roles read arbitrary tokens.
- Bound retention/cleanup on logout, token expiry, revocation, and account deletion.
- Maintain session isolation for user flows and strict tenant boundaries in multi-tenant systems.
- Never place tokens in URL queries, metric tags, exception messages, or trace attributes.
- Never cache access tokens in a mutable global/static `String` shared across users and tenants.
- Test restore/restart and invalidation across multiple instances.

### 12.4. A shared store does not guarantee single token issuance

When 50 concurrent requests hit a newly expired token, all may run `authorize` and hit the token endpoint simultaneously. Neither a manager nor a shared store automatically guarantees **single-flight** across every version, store, and pod.

Monitor token endpoint QPS, refresh collisions, and retry storms. If needed, add bounded coordination around acquisition (per key) while avoiding a global lock that blocks unrelated registrations/tenants. Never hold locks or perform blocking I/O on an event loop.

## 13. RestClient: OAuth2ClientHttpRequestInterceptor

Starting in Spring Security **6.4**, `OAuth2ClientHttpRequestInterceptor` integrates directly with `RestClient`. It calls `OAuth2AuthorizedClientManager` to locate/acquire a token and adds `Authorization: Bearer ...` to requests toward the protected resource.

### 13.1. Service client with explicit principal and registration

Suppose a Spring MVC app has a background job calling the Catalog API, using the service manager from section 7:

```java
@Configuration(proxyBeanMethods = false)
class CatalogRestClientConfig {

    @Bean
    RestClient catalogRestClient(
            @Qualifier("machineAuthorizedClientManager")
                OAuth2AuthorizedClientManager manager,
            OAuth2AuthorizedClientService authorizedClientService,
            RestClient.Builder builder) {

        OAuth2ClientHttpRequestInterceptor oauth =
            new OAuth2ClientHttpRequestInterceptor(manager);

        oauth.setPrincipalResolver(
            new RequestAttributePrincipalResolver());

        oauth.setAuthorizationFailureHandler(
            OAuth2ClientHttpRequestInterceptor
                .authorizationFailureHandler(
                    authorizedClientService));

        return builder
            .baseUrl("https://catalog.example.invalid")
            .requestInterceptor(oauth)
            .build();
    }
}
```

Required static imports:

```java
import static org.springframework.security.oauth2.client.web.client.RequestAttributeClientRegistrationIdResolver.clientRegistrationId;
import static org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver.principal;
```

Invocation:

```java
ProductDto product = catalogRestClient.get()
    .uri("/api/products/{id}", productId)
    .attributes(clientRegistrationId("catalog-machine"))
    .attributes(principal("integration-service"))
    .retrieve()
    .body(ProductDto.class);
```

`ProductDto` is an application-defined DTO. The two request attributes serve **distinct roles**: `clientRegistrationId` selects the OAuth2 client/grant/scopes; `principal` selects the authorized-client storage key, here a stable machine identity name. By default, the interceptor may resolve the principal from `SecurityContextHolder`; background jobs must not depend on an authenticated user coincidentally present on the thread.

Create one `RestClient` per upstream/trust boundary; never attach tokens while allowing endpoints to route arbitrarily to hosts supplied directly by user input. Verify redirects, proxies, TLS, and token audiences. Spring Boot's auto-configured `RestClient.Builder` may carry shared observation/customizations; when defining client variants, use explicit `@Qualifier` annotations.

### 13.2. Resource Server 401 vs. token-endpoint errors

`OAuth2ClientHttpRequestInterceptor.authorizationFailureHandler(authorizedClientService)` creates a failure handler that removes an authorized client rejected by the Resource Server with a matching OAuth error so **subsequent** calls can acquire a fresh token. It **does not guarantee** every 401/403 clears the token, nor does the interceptor automatically retry the failed request itself.

Distinguish clearly:

- Token endpoint returns `invalid_grant`: manager/provider failure handler handles authorization/re-authorization.
- Protected API returns 401 with `WWW-Authenticate: Bearer error="invalid_token"`: interceptor/resource failure handler can evict the cached entry.
- Protected API returns 403 for `insufficient_scope`: usually requires updated permissions/scopes; do not blindly retry same scope.
- Protected API returns 503: API availability failure, not a signal to request a new access token.

In Spring Security **prior to 6.4**, this interceptor class may not exist; use the manager directly or the integration supported in your active version.

## 14. WebClient in a Servlet App: ServletOAuth2AuthorizedClientExchangeFilterFunction

A Spring MVC app can use WebClient as its outbound HTTP client while still executing inside an `HttpServletRequest` context; the matching filter is `ServletOAuth2AuthorizedClientExchangeFilterFunction` paired with a **non-reactive** manager:

```java
@Bean
WebClient servletPartnerWebClient(
        @Qualifier("servletAuthorizedClientManager")
            OAuth2AuthorizedClientManager manager,
        WebClient.Builder builder) {

    ServletOAuth2AuthorizedClientExchangeFilterFunction oauth2 =
        new ServletOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return builder
        .baseUrl("https://partner.example.invalid")
        .apply(oauth2.oauth2Configuration())
        .build();
}
```

Selecting registration:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServletOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

Mono<ProductDto> result = servletPartnerWebClient.get()
    .uri("/api/products/{id}", productId)
    .attributes(clientRegistrationId("catalog-user"))
    .retrieve()
    .bodyToMono(ProductDto.class);
```

This assumes a valid principal and Servlet context matching `catalog-user`. Never place the Servlet filter onto a WebFlux Netty event loop and invoke a blocking manager there. For background jobs, choose a service manager and integration requiring no Servlet context.

### 14.1. Default authorized clients risk token broadcasting

`setDefaultOAuth2AuthorizedClient(true)` or `setDefaultClientRegistrationId(...)` can cause **every request sent through that WebClient** to carry a bearer token. If a URI or redirect points to an external domain, token leakage occurs.

Prefer explicit request-attribute registrations, upstream-pinned WebClients, and scheme/host allowlists; never share one OAuth filter across arbitrary outbound destinations.

## 15. WebClient in WebFlux: ServerOAuth2AuthorizedClientExchangeFilterFunction

For WebFlux handlers with a `ServerWebExchange`, use `ReactiveOAuth2AuthorizedClientManager` and the reactive OAuth2 filter:

```java
@Bean
WebClient userPartnerWebClient(
        @Qualifier("webAuthorizedClientManager")
            ReactiveOAuth2AuthorizedClientManager manager,
        WebClient.Builder builder) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return builder
        .baseUrl("https://partner.example.invalid")
        .filter(oauth)
        .build();
}
```

Inside a handler:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

public Mono<ProductDto> getProduct(String productId) {
    return userPartnerWebClient.get()
        .uri("/api/products/{id}", productId)
        .attributes(clientRegistrationId("catalog-user"))
        .retrieve()
        .bodyToMono(ProductDto.class);
}
```

`catalog-user` represents a configured user-delegated registration. When a user/security context is present, the filter picks the authorized client and attaches Bearer. **Never** assign user A's token to a global/static field shared across other subscriptions.

### 15.1. Reactive Resource Server failure handler

Spring Security Javadoc notes that when `ServerOAuth2AuthorizedClientExchangeFilterFunction` is constructed with the **ReactiveOAuth2AuthorizedClientManager constructor**, 401/403 responses from a Resource Server **are not automatically** routed to a failure handler. Configure it explicitly if you want authorized clients evicted on matching OAuth error codes:

```java
ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
    new ServerOAuth2AuthorizedClientExchangeFilterFunction(
        reactiveAuthorizedClientManager);

RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler
    failureHandler =
        new RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler(
            (registrationId, principal, attributes) ->
                reactiveAuthorizedClientService
                    .removeAuthorizedClient(
                        registrationId, principal.getName()));

oauth.setAuthorizationFailureHandler(failureHandler);
```

These variables represent beans wired to your identity/store policy. `RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler` evicts state for configured error codes; it **does not** mean any 403 insufficient-permission error will be fixed by fetching another token. When using the constructor taking `ReactiveClientRegistrationRepository` and `ServerOAuth2AuthorizedClientRepository`, the default failure handler differs; verify the **exact constructor** for your version.

### 15.2. Default tokens must not spread across every call

`oauth.setDefaultOAuth2AuthorizedClient(true)` can pick the authenticated user's token for all requests. Use it only when the WebClient is locked to that exact protected resource and cannot target arbitrary hosts. In multi-tenant/multi-audience services, select tokens via explicit registration and principal.

## 16. Reactive Background WebClient: Compose authorize() Instead of block()

Kafka consumers, schedulers, or reactive background pipelines typically **lack** a `ServerWebExchange`. The manager to use is `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` (section 8.2).

```java
public Mono<ProductDto> findProduct(String productId) {
    OAuth2AuthorizeRequest request =
        OAuth2AuthorizeRequest.withClientRegistrationId(
                "catalog-machine")
            .principal("integration-service")
            .build();

    return reactiveMachineAuthorizedClientManager
        .authorize(request)
        .switchIfEmpty(Mono.error(
            new IllegalStateException(
                "OAuth2 client not authorized")))
        .flatMap(client ->
            catalogWebClient.get()
                .uri("/api/products/{id}", productId)
                .headers(headers ->
                    headers.setBearerAuth(
                        client.getAccessToken()
                            .getTokenValue()))
                .retrieve()
                .bodyToMono(ProductDto.class)
        );
}
```

`catalogWebClient` must lock down its base URL and trust boundary. This pattern never blocks the event loop, uses a stable machine principal, and returns a single composed publisher covering both token acquisition and the resource request.

**Limitations:** manually attaching Bearer does not automatically enable Resource Server 401 eviction handlers, the token audience must still match, and you must not both attach Bearer manually and let another OAuth filter overwrite the header. You can pair a filter with the reactive service manager, provided you define how principals resolve **without** a web security context; never fabricate a fake `ServerWebExchange` to mask the symptom.

## 17. JDK HttpClient, Apache HC5, and OkHttp: Managers Still Work

Spring Security's authorized-client managers can be invoked standalone to supply tokens to other HTTP libraries, though when wiring headers manually you remain responsible for token storage eviction, failure handlers, scopes, redirects, and logging.

JDK HttpClient example:

```java
OAuth2AuthorizedClient authorized =
    machineAuthorizedClientManager.authorize(
        OAuth2AuthorizeRequest.withClientRegistrationId(
                "catalog-machine")
            .principal("integration-service")
            .build()
    );

if (authorized == null) {
    throw new IllegalStateException("No OAuth2 client");
}

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://catalog.example.invalid/api/products/p-42"))
    .header("Accept", "application/json")
    .header("Authorization", "Bearer " +
        authorized.getAccessToken().getTokenValue())
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();

HttpResponse<String> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Never log tokens or Authorization headers, never follow redirects to untrusted hosts, and never substitute a machine token manager for a user token when the endpoint requires user delegation. Encapsulate this logic in a per-upstream adapter rather than copy-pasting at every call site where eviction/retry behavior can drift.

## 18. `authorization_code`: Per-User Tokens and `refresh_token`

Unlike `client_credentials`, the `authorization_code` grant involves browser redirects, user authentication/consent, and code exchange (typically with PKCE). After authorization, tokens are bound to the user principal and persisted in an authorized-client store suited to the web flow.

```mermaid
sequenceDiagram
    participant U as Browser
    participant App as Spring OAuth2 Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>App: Request protected route
    App-->>U: Redirect to AS
    U->>AS: Authenticate/consent
    AS-->>U: Redirect to callback with code
    U->>App: Callback code
    App->>AS: Exchange code + PKCE verifier
    AS-->>App: Access token (+ optional refresh token)
    App->>RS: Bearer user-bound token
    RS-->>App: Protected response
```

`OAuth2AuthorizedClientManager` does not replace Spring Security configuration for authorization redirects/callbacks. A background job without a browser cannot initiate an authorization code flow simply by adding `.authorizationCode()` to a provider builder.

### 18.1. User tokens, machine tokens, and token relay differ

- **User-delegated access:** token authorized by a user; must be isolated per principal and tenant.
- **Machine-to-machine:** `client_credentials` grant representing the application, never permitting user impersonation.
- **Token relay:** forwarding an inbound token upstream only when the security architecture permits it and audience/scopes match.
- **On-behalf-of/token exchange:** when a new user-representing token is needed upstream, an explicit flow/grant supported by the AS is required; basic managers do not perform every exchange pattern automatically.

Never forward an inbound user JWT to a partner arbitrarily merely because its signature is valid. Never use a high-privilege machine token to “patch over” a user token lacking scope.

## 19. Protecting the Token Endpoint Is Also an HTTP Client Problem

Token acquisition travels over HTTP to the Authorization Server (AS), so it likewise requires:

- DNS/connect/TLS/response timeouts and certificate validation.
- Dedicated pool/bulkhead so token requests cannot grow unbounded.
- Short retries with backoff/jitter only on genuinely transient failures, honoring 429/`Retry-After`.
- End-to-end business deadline covering both token acquisition and Resource Server calls.
- No infinite retries on `invalid_client`/`invalid_grant`.
- Observability for token latency and token-store latency.
- Policies for client secret rotation and token revocation.

**Separate the token-endpoint client from the protected-resource client.** Never route token requests through an interceptor that demands that very access token on the request itself, creating recursion/circular dependencies.

### 19.1. Token refresh stampede

If 500 HTTP calls concurrently see a nearly expired token, they may all trigger token acquisition; a shared store does not inherently ensure single-flight across threads/pods. Consider coordinating acquisition **per `(registrationId, principalName)`** and capping concurrent token calls. Avoid a global lock blocking unrelated registrations, and never block the Netty event loop.

### 19.2. Overall deadline

```text
End-to-end budget =
  authorized-client store lookup
+ token endpoint request if needed
+ resource connection pool acquire
+ resource network exchange + decode
+ bounded retries/backoff if allowed
```

If the resource read timeout is 2 seconds while acquiring a token takes 5 seconds, the API cannot meet a 2-second end-to-end SLO. Set deadlines per business SLO, enforce per-phase timeouts, and never start a retry once remaining budget is exhausted.

## 20. Classifying Missing Authorized Client Failures

`manager.authorize(...)` can return `null` and reactive managers can emit `Mono.empty()` when no provider applies or authorization cannot complete yet; **never assume every empty result means token endpoint 503**.

| Situation | Meaning | Handling |
|---|---|---|
| Registration ID does not exist | Configuration error | Fail fast |
| Provider does not support grant | Grant/provider config mismatch | Configure matching provider |
| Missing user authorization in `authorization_code` | Login/consent required | Route to web authorization flow |
| Token endpoint `invalid_client` | Wrong secret/mTLS/JWT client auth | Alert; do not flood with retries |
| Token endpoint `invalid_grant` | Unusable refresh token | Evict/re-authorize per policy |
| Token endpoint 429/503 | AS overloaded/unavailable | Bounded retry/backoff/deadline |
| Resource `401 invalid_token` | Token rejected | Failure handler/evict exact entry |
| Resource `403 insufficient_scope` | Insufficient permissions | Adjust scopes/permissions |
| Resource 500 | Upstream API error | Do not blame token manager |

Never catch `OAuth2AuthorizationException` and fall back to a higher-privilege grant or client registration to bypass it. Authentication/authorization failures must **fail closed**.

## 21. Multi-Tenancy, Scopes, and Multiple Client Registrations

An application may require both machine credentials and per-user permissions.

| Registration | Grant | Principal key | Example scopes |
|---|---|---|---|
| `catalog-machine` | `client_credentials` | `integration-catalog` | `catalog.read` |
| `inventory-machine` | `client_credentials` | `integration-inventory` | `inventory.read` |
| `orders-user` | `authorization_code` | User principal | `orders.read` / `orders.write` |

They may share an issuer while differing in audience, scopes, and client IDs. Never collapse all three identities into one `Bearer` string shared across the whole app. Least-privilege scopes are mandatory: a read-only GET must not require `admin.write`.

### 21.1. Registrations must come from trusted mappings

Never accept a `registrationId` straight from a user query to pull tokens for a privileged client. Tenant/upstream mappings must be governed by authorization-checked code or trusted data.

`principalName` is also a token cache key: setting it from unverified user input risks accessing another principal's cached authorized client. In multi-tenant apps, test isolation across users, tenant IDs, and client registrations during lookup, refresh, error eviction, and replay.

### 21.2. Never auto-escalate scopes when lacking permission

When the Resource Server returns `403 insufficient_scope`, never fall back to a higher-privilege registration and retry. Permissions must be granted through provisioning, consent, and AS policy. Also inspect token audience, issuer, and auth server policy: a token bearing the right scope name with the wrong audience will still be rejected.

### 21.3. Rotation and logout

Refresh tokens may need removal on logout/revocation; client secret rotation can trigger `invalid_client` at the token endpoint if older instances have not received the new secret. Manage secret distribution, restarts, key rotation, and auditing cleanly without putting credentials in logs.

## 22. Observability: Tracking Tokens Without Leaking Tokens

Recommended metrics (the names below are **system design suggestions**, not guarantees that Spring Security emits all of them automatically):

| Metric | Purpose |
|---|---|
| `oauth.manager.authorize.total` | Manager invocation count |
| `oauth.token.requests.total` | Token endpoint request rate |
| `oauth.token.requests.duration` | AS p95/p99 latency |
| `oauth.token.reuse.total` | Ratio of valid tokens reused |
| `oauth.token.renew.total` | New acquisitions/refreshes |
| `oauth.token.error.code` | `invalid_client`, `invalid_grant`, `temporarily_unavailable` |
| `oauth.resource.rejected.total` | 401/403 counts by upstream/error code |
| `authorized.client.store.duration` | Store latency |
| `oauth.token.acquisition.concurrent` | Token refresh stampedes |
| `http.outbound.attempts` | Retry amplification on protected APIs |

Never put token values, client secrets, user IDs, or raw URIs into metric labels. You may observe allowlisted `registrationId`, grant type, upstream name, status class, route template, and sanitized error codes.

**Never** log:

```java
log.info("Access token={}",
    authorized.getAccessToken().getTokenValue());
```

Avoid FULL HTTP logging on AS token responses or protected-resource requests. When debugging 401s, capture HTTP status, redacted `WWW-Authenticate` error code, and expiry delta; never print the Authorization header. Ensure error descriptions and trace attributes cannot accidentally capture credentials.

## 23. Testing the OAuth2 Manager and HTTP Client at the Right Layers

A unit test asserting only `headers.setBearerAuth("test-token")` proves neither token acquisition, caching, refreshing, nor eviction. Test providers/stores independently of HTTP integration tests, and build end-to-end stub servers for both AS and RS.

### 23.1. Scenario matrix

| Test | Key assertion |
|---|---|
| First `client_credentials` request | 1 AS token request and RS receives Bearer |
| Subsequent call with same principal while valid | Token reused without redundant AS calls |
| Expired token/clock skew | Acquires new access token per provider |
| `authorization_code` + `refresh_token` | Refreshes for right user and persists under right principal |
| `invalid_grant` | Stale state handled/evicted by proper handler |
| `invalid_client` | Fails fast without retrying every request |
| AS 429/503 | Bounded backoff, deadline, no unauthenticated RS call |
| RS `401 invalid_token` | Old token evicted when handler/error code matches |
| RS `403 insufficient_scope` | No scope escalation or infinite retries |
| Unknown registration | No fallback to an admin client |
| Multi-principal | Independent store entries |
| Multi-tenant | Zero cross-tenant token leaks |
| Background job in Servlet project | Service manager works without Servlet request |
| Reactive background | Works without `ServerWebExchange` |
| Concurrent expiry | AS request budget and resource cleanup |
| Redirect to external host | Bearer not forwarded against policy |
| Cancellation/timeout | No leaked sockets, subscriptions, or body buffers |
| POST after 401/timeout | No automatic side-effect replay without idempotency |

### 23.2. Mocking the token endpoint and protected API

A test using two `MockWebServer` instances (one AS, one RS) or WireMock:

1. `ClientRegistration` sets `tokenUri` pointing to the AS stub.
2. Service manager uses `clientCredentials()` and `InMemoryOAuth2AuthorizedClientService` for testing.
3. AS returns a synthetic token with `expires_in`:

```json
{
  "access_token": "test-token-123",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "catalog.read"
}
```

4. RS returns 200 JSON and records the `Authorization` request header.
5. Invoke RestClient twice with the same `registrationId` and principal.
6. Assert RS receives `Bearer test-token-123` both times while AS is called once while valid.
7. Switch principal, inject `401 invalid_token`, and verify the **subsequent** request receives a new token per eviction policy.

Test token expiry using an injectable `Clock`/fixture rather than `Thread.sleep(3600s)`. If the AS happens to issue identical token values for two principals, assert key separation and store isolation—**do not assume tokens must always be distinct strings**.

### 23.3. Creating a registration for integration tests

```java
ClientRegistration registration =
    ClientRegistration.withRegistrationId("catalog-machine")
        .clientId("test-client")
        .clientSecret("test-secret")
        .authorizationGrantType(
            AuthorizationGrantType.CLIENT_CREDENTIALS)
        .clientAuthenticationMethod(
            ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .tokenUri(tokenServer.url("/oauth2/token").toString())
        .scope("catalog.read")
        .build();

ClientRegistrationRepository registrations =
    new InMemoryClientRegistrationRepository(registration);

OAuth2AuthorizedClientService service =
    new InMemoryOAuth2AuthorizedClientService(registrations);

AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
    new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        registrations, service);

manager.setAuthorizedClientProvider(
    OAuth2AuthorizedClientProviderBuilder.builder()
        .clientCredentials()
        .build());
```

`tokenServer` is a test fixture, not a production AS. This snippet requires imports, a token stub, and network client test setup. When using `client_secret_basic`, the secret is normally sent via HTTP Basic at the token endpoint; do not assert it is in the form body unless required by contract.

### 23.4. Testing that two principals do not share entries

```java
OAuth2AuthorizeRequest forA =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("system-A")
        .build();

OAuth2AuthorizeRequest forB =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("system-B")
        .build();
```

Assert the authorized-client service stores and retrieves entries per principal. You need not assert the token values themselves are necessarily different strings; an AS may return identical or distinct tokens depending on policy.

### 23.5. Testing 401 and the Resource Server failure handler

1. AS returns token A.
2. Resource API returns `401` with `WWW-Authenticate: Bearer error="invalid_token"`.
3. Configure the authorization failure handler on the RestClient interceptor/WebClient filter.
4. After the error response, verify entry A is evicted if the code is handled.
5. The **next** request triggers the AS to issue token B.
6. Assert actual HTTP requests/headers; do not assume the original 401 request automatically retries itself.

For `403 insufficient_scope`, assert fail-closed behavior with no privilege escalation or endless loops.

### 23.6. Testing stampedes and deadlines

Use a latch across concurrent callers when a token expires. Instrument the AS stub for HTTP token request count, peak concurrent acquisitions, 429 handling, and actual deadlines. If single-flight is needed, test your application's coordination layer; do not claim an in-memory or durable authorized-client service guarantees a single call across all pods automatically.

## 24. Common Production Incidents

### 24.1. Token endpoint called on every HTTP request

**Symptom:** every 1,000 Catalog GETs produces nearly 1,000 token requests.

**Cause:** random principal generated per call, authorized client not persisted, unstable registration/key, or excessively short token TTL.

**Fix:** stabilize key scoping, store lifecycle, and expiry/skew; monitor AS QPS. Never replace with a global token causing tenant/user leaks.

### 24.2. Scheduled job fails while controllers succeed

**Symptom:** Servlet controller OAuth works cleanly, while `@Scheduled` jobs fail lacking `HttpServletRequest`.

**Cause:** using `DefaultOAuth2AuthorizedClientManager` outside a web-request context.

**Fix:** use the service manager with `OAuth2AuthorizedClientService` and a stable machine principal. For reactive background jobs, use `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager`.

### 24.3. Resource Server 403 after AS issued a token

**Symptom:** token request returns 200, yet the protected API returns 403.

**Cause:** missing scope, mismatched audience/issuer, or wrong tenant permissions.

**Fix:** verify the AS and RS authorization contracts; never retry 403 with the same token or fall back to admin credentials.

### 24.4. Token revoked yet application keeps sending the old token

**Symptom:** RS repeatedly returns `401 invalid_token`.

**Cause:** WebClient filter/RestClient interceptor lacks a proper failure handler or the server omits the required OAuth error code; state is never evicted.

**Fix:** configure per exact constructor/version, inspect `WWW-Authenticate` and key store. Never wipe all users'/tenants' tokens for a single failure.

### 24.5. Entire WebFlux app stalls during token expiration

**Symptom:** request latency spikes and the Netty event loop blocks.

**Cause:** invoking a blocking manager/`.block()` inside a reactive filter or running a synchronous store on I/O threads.

**Fix:** use reactive managers/services and publisher composition; offload unavoidable legacy blocking work onto bounded schedulers.

### 24.6. Token sent to a host outside the allowlist

**Symptom:** a WebClient with a default OAuth token is used to fetch a user-supplied external URL.

**Cause:** implicit token attachment paired with missing URL validation/redirect policies.

**Fix:** bind HTTP clients to fixed resource servers, require explicit registrations, enforce redirect/TLS/host checks, never log Authorization, and test SSRF/cross-origin redirects.

## 25. Pre-Production Checklist

- [ ] Clearly separate OAuth2 client vs. resource server roles in every application.
- [ ] `ClientRegistration` has the right grant, client authentication, AS token URI, and least-privilege scopes.
- [ ] Client secrets/private keys come from a secret manager/environment, never committed to source.
- [ ] `client_credentials` and `authorization_code` identities are never mixed.
- [ ] Chosen the right one of the four managers by Servlet/Reactive and request/background context.
- [ ] Background jobs never fake Servlet requests or `ServerWebExchange` to authorize.
- [ ] Registration/principal names follow stable rules, never arbitrary user input.
- [ ] Authorized-client stores isolate users/tenants and apply proper persistence/security.
- [ ] Provider grants are enabled intentionally with accurate refresh/renewal semantics.
- [ ] Timeouts, bounded retries, and rate limits protect the token endpoint.
- [ ] Token client never calls the AS through an interceptor needing the very token being acquired.
- [ ] Business deadlines include token acquisition + resource request + retries.
- [ ] Resource 401/403 failure handlers are configured and tested for your exact constructor/version.
- [ ] `403 insufficient_scope` never auto-escalates; auth failures fail closed.
- [ ] POST/PATCH retries require replayable bodies and idempotency/reconciliation.
- [ ] RestClient interceptor used where supported by your Spring Security version.
- [ ] Servlet WebClient filter and Reactive WebClient filter are never swapped.
- [ ] Never call `.block()` on the Netty event loop; cancellation/cleanup tested.
- [ ] WebClients with default tokens cannot call arbitrary hosts.
- [ ] Redirects and TLS are controlled; Bearer goes only to the right resource.
- [ ] Rotation/revocation, logout, and credential store cleanup are designed.
- [ ] Monitor token QPS, reuse, renewal, 401/403, and AS/RS timeouts.
- [ ] Never log token values, refresh tokens, Authorization headers, or client secrets.
- [ ] Test initial authorization, reuse, expiry, `invalid_grant`, `invalid_token`, and `insufficient_scope`.
- [ ] Test concurrency/expiry stampedes, tenant isolation, shutdown, and cancellation.

## 26. Self-Check Exercises

1. How does `ClientRegistration` differ from `OAuth2AuthorizedClient` in what information it holds?
2. How do the roles of manager, provider, and authorized-client service differ?
3. Select the right manager for a Servlet controller, a Servlet scheduled job, a WebFlux handler, and a reactive scheduler.
4. Why does a stable system principal enable machine-to-machine token reuse?
5. If every request supplies a new UUID principal, what happens to the token endpoint and store?
6. Does `client_credentials` require a refresh token? How are expired tokens handled?
7. What does `authorization_code` require in a web app beyond the manager itself?
8. When should `OAuth2AuthorizedClientRepository` be used instead of `OAuth2AuthorizedClientService`?
9. How are `RequestAttributeClientRegistrationIdResolver.clientRegistrationId` and `RequestAttributePrincipalResolver.principal` used in RestClient?
10. Why shouldn't you enable a default OAuth2 token on a WebClient capable of calling multiple origins?
11. How does the Servlet OAuth WebClient filter differ from the Server OAuth WebClient filter?
12. Why must `ReactiveOAuth2AuthorizedClientManager` never be invoked with `.block()` on the event loop?
13. Should a reactive background job construct a fake `ServerWebExchange`?
14. How does token endpoint `invalid_grant` differ from Resource Server `401 invalid_token`?
15. Why must `403 insufficient_scope` not be handled by retrying with the same scope?
16. Why doesn't a Resource Server 401 always automatically evict the authorized client?
17. Why does the `ServerOAuth2AuthorizedClientExchangeFilterFunction` constructor choice affect the default failure handler?
18. Why can post-authentication retries of POST create duplicate side effects?
19. Design a token reuse test using two mock servers counting actual AS requests.
20. Design a multi-tenant test proving tokens never leak across principals.
21. How do you diagnose a token endpoint QPS spike right as tokens approach expiration?
22. Propose a rate/coordination policy for the AS when 500 calls simultaneously need token refreshes.
23. Why shouldn't an inbound user JWT be relayed to a partner with a different audience?
24. Which metrics distinguish an AS timeout from a Resource Server 503?
25. Sketch an integration service combining Catalog `client_credentials` and Orders `authorization_code`, picking the right manager, store, and HTTP client for each.

## 27. References

- **Spring Security 6.5 — Servlet OAuth2 Client Core:** ClientRegistration, OAuth2AuthorizedClient, providers, managers, stores. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/core.html
- **Spring Security 6.5 — Servlet Authorized Client Features:** RestClient interceptor and Servlet WebClient filter. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorized-clients.html
- **Spring Security 6.5 — Reactive OAuth2 Client Core:** reactive managers, WebExchange, and background service implementations. https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/client/core.html
- **Spring Security 6.5 — Reactive Authorized Client Features:** Server OAuth2 WebClient filter. https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/client/authorized-clients.html
- **Spring Security 6.5 API — OAuth2ClientHttpRequestInterceptor:** registration/principal resolvers and failure handler. https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/client/web/client/OAuth2ClientHttpRequestInterceptor.html
- **Spring Security 6.5 API — ServerOAuth2AuthorizedClientExchangeFilterFunction:** constructor-specific failure handler behavior. https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/client/web/reactive/function/client/ServerOAuth2AuthorizedClientExchangeFilterFunction.html
- **Spring Security 6.5 — Authorization Grants:** client credentials, authorization code, and refresh token. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorization-grants.html
- **Spring Framework — RestClient:** interception, request/response lifecycle. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** exchange filters, network, and cancellation. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **RFC 6749 — OAuth 2.0 Authorization Framework:** grant types, access/refresh tokens. https://www.rfc-editor.org/rfc/rfc6749
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Authorization header and WWW-Authenticate. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 7636 — PKCE:** proof key for code exchange. https://www.rfc-editor.org/rfc/rfc7636
- **RFC 9700 — OAuth 2.0 Security Best Current Practice:** protecting credentials, redirects, and weaker flows. https://www.rfc-editor.org/rfc/rfc9700

**Takeaway:** `OAuth2AuthorizedClientManager` and `ReactiveOAuth2AuthorizedClientManager` are responsible for **finding, issuing, re-issuing, and storing token state**. The RestClient interceptor or WebClient filter attaches the Bearer token to the HTTP request. Pick the right manager by **Servlet/Reactive** and **web request/background service**, scope registration/principal keys properly, separate token expiry and 401/403 across the two error surfaces, keep tokens out of URLs/logs, and verify with HTTP stubs and real metrics.
