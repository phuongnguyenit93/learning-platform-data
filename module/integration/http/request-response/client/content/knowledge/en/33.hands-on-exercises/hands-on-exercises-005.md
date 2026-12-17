# Integrating OAuth 2.0 APIs and Coordinating Token Refresh

## 1. Capstone Problem: One Partner API, Fifty Concurrent Requests, and an Expiring Token

A Java order-processing service needs to fetch invoice statuses from a partner API. The partner uses **OAuth 2.0 Bearer access tokens**, with separate token and resource endpoints. During traffic spikes, 50 requests simultaneously notice the token is about to expire; if each request asks for a new token on its own, the authorization server gets hit 50 times, risking HTTP 429, timeouts, or cascading failures.

The integration team must implement a **reliable HTTP client** capable of:

- Acquiring an access token using the appropriate grant and attaching `Authorization: Bearer ...` **only to approved origins**.
- Reusing an access token while still valid; calculating expiry with a safety window ahead of expiration.
- Coordinating so concurrent requests **do not refresh simultaneously** (single-flight / token refresh coordination).
- Handling resource-server HTTP 401 with Bearer `invalid_token` in a bounded way; never looping indefinitely.
- Distinguishing 403 `insufficient_scope`, token-endpoint `invalid_client`/`invalid_grant`, HTTP 429/503, and pre-response network errors.
- Managing timeouts, retries, connection pools, and cancellation under an operation deadline.
- Writing tests against local stubs, verifying **token request counts** and **API request counts** without real tokens.
- Never leaking `client_secret`, access tokens, refresh tokens, or user data via logs, metrics, redirects, or URLs.

This lesson belongs to the **Hands-on Exercises** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: designing reliable HTTP clients for service integrations from URI, method, header, and response handling to OAuth, timeouts, retries, pooling, observability, and abnormal network testing. The direct topic is **Integrating OAuth 2.0 APIs and Coordinating Token Refresh**.

### Completion Goals

Learners must deliver **an integration adapter, a test suite controlling race conditions, and operational documentation**. There are two tiers:

- **Mandatory — machine-to-machine:** `client_credentials` on Java 17 / Spring `RestClient` or `WebClient`, token acquisition/caching, in-JVM synchronization, 401 handling, and core tests.
- **Advanced — user-delegated:** `authorization_code` + PKCE, `refresh_token` rotation, multi-pod coordination, optimistic concurrency / compare-and-swap, `invalid_grant` handling, and token revocation.

These two tiers **must not be blended into an improvised custom grant**. In OAuth 2.0, `client_credentials` generally **does not receive a refresh token** and renews access tokens by issuing a **new `client_credentials` token request**. Conversely, grants with user consent may use `refresh_token` if the authorization server actually issues one, per the contract and RFC 9700.

### Technical Scope

Java 17, Spring Boot 3.x / Spring Security OAuth2 Client 6.x (some `RestClient` interceptor APIs start in Spring Security 6.4), JDK `java.net.http.HttpClient`, Spring `RestClient`/`WebClient`, JUnit 5, MockWebServer or WireMock. All `*.example.invalid` names are **unreachable documentation domains**; local tests use loopback and fake credentials. All version- and API-specific conditions are explicitly noted.

## 2. Identifying Five Roles: Never Send the Client Secret to the Resource Server

```mermaid
sequenceDiagram
    participant App as Order Integration (OAuth Client)
    participant AS as Authorization Server /token
    participant RS as Resource Server /v1/invoices
    App->>AS: POST grant_type=client_credentials, client authentication
    AS-->>App: 200 access_token, token_type=Bearer, expires_in
    App->>App: Cache with expiry/skew and single-flight gate
    App->>RS: GET /v1/invoices/42 + Authorization: Bearer access_token
    RS-->>App: 200 JSON invoice
    Note over App,RS: Many resource requests reuse same valid token
```

| Role | Responsibility | Must not receive |
|---|---|---|
| **Client** | Acquires/stores access tokens per grant and supplies them to authorized requests | Untrusted callbacks/URIs that could steal secrets |
| **Authorization server** | Authenticates clients, issues/renews/revokes tokens | Not the place for invoice business logic |
| **Resource server** | Verifies tokens and scopes/audience, serves invoice API | Needs neither `client_secret` nor `refresh_token` |
| **Resource owner** | User/data owner in delegated grants | Not directly present in `client_credentials` |
| **OAuth client registration** | `client_id`, grant type, token URI, scopes, auth method | Must not have wildcard audiences/hosts |

**Access token** is the credential for calling the API; **client_secret** is the credential authenticating a confidential client at the token endpoint; **refresh_token** (if any) is a highly sensitive credential for obtaining new access tokens. Never forward refresh tokens to the API resource server and never place any of these three in query strings. With bearer tokens, anyone holding the token can usually act as the owner unless sender constraints like mTLS/DPoP are enforced.

## 3. Distinguishing Renewal in client_credentials vs. refresh_token Grants

| Case | Initial token acquisition | When access token expires | Primary concurrency risk |
|---|---|---|---|
| `client_credentials` | POST `grant_type=client_credentials` | **Send `client_credentials` again**, per server contract | Thundering herd to token endpoint |
| `authorization_code` | User login/consent + authorization code exchange | POST `grant_type=refresh_token` if refresh token is valid | Refresh-token rotation race/`invalid_grant` |
| `authorization_code` without refresh token | Authorization code exchange | Re-run a valid authorization flow | Cannot "invent" a refresh token |
| Token revoked before expiry | Session-dependent grant | Reauthorize per policy | 401 invalidation/race |
| Public client | Auth code + PKCE, no embedded secret | Refresh rotation/sender constraints if issued | Token theft/replay protection |

Per **RFC 6749 `4.4.3`**, for client credentials the authorization server **SHOULD NOT** include a refresh token. If a specific IdP has a proprietary extension, do not assume it is a universal standard; document it explicitly. Per **RFC 9700 (2025)**, refresh tokens for public clients must be sender-constrained or use rotation. With refresh-token rotation, replaying an old token can invalidate the entire token family, forcing the user to log in again.

### 3.1. Do Not Call Every Token Renewal a "Refresh Grant"

In operations, people may say "refresh token" loosely to mean *getting a new token*, yet code and metrics must distinguish:
- `oauth.token.acquire{grant=client_credentials}` is acquisition/reacquisition.
- `oauth.token.refresh{grant=refresh_token}` is a true refresh with old/new refresh tokens.
- `oauth.token.reauthorize{grant=authorization_code}` requires user authorization.
- `oauth.token.rejected{reason=invalid_grant}` is a token-endpoint failure, not an HTTP 401 from the API resource server.

## 4. Synthetic Lab Contract

Use two separate origins to verify zero credential leakage:

| Endpoint | Method | Request | Success | Failure modes to test |
|---|---|---|---|---|
| `https://auth.example.invalid/oauth2/token` | POST | form-urlencoded `grant_type=client_credentials`, client authentication | 200 token JSON | 400 `invalid_scope`, 401 `invalid_client`, 429, 503 |
| `https://api.partner.example.invalid/v1/invoices/{id}` | GET | `Authorization: Bearer {access_token}` | 200 JSON | 401 `invalid_token`, 403 `insufficient_scope`, 429, 503 |
| `https://api.partner.example.invalid/v1/invoices` | POST | JSON invoice, same Authorization | 201 result | 409/idempotency, timeout/unknown outcome |

### 4.1. Sample Token Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "FAKE_TOKEN_A_NOT_FOR_PRODUCTION",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoice.read invoice.write"
}
```

The token string here is **strictly synthetic data for a local stub**, never to be used as a real credential. The token response **has no `refresh_token`** in the `client_credentials` lab. `expires_in` is measured in seconds per RFC 6749, and expiry is computed from the issue/receive timestamp accounting for clock skew/network delay—never decode an unverified JWT `exp` claim to replace the authorization server contract.

### 4.2. API Success and Bearer Errors

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"42","status":"PAID","currency":"VND"}
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice.read"
```

**Never** treat a `403` as a command to "refresh tokens until a broader scope is granted." Scopes/roles/audiences are governed by the authorization contract and cannot be self-elevated. Token-endpoint `invalid_client` or `invalid_grant` normally requires fixing credentials or reauthorizing, not infinite retries.

## 5. Deliverables and Grading Criteria

Learners must provide:

1. **Sequence diagram:** acquisition → cached reuse → renewal → concurrent callers → 401/single retry.
2. **Secure configuration:** registration, token endpoint, resource base URL, scopes, timeouts; secrets via secret manager/environment.
3. **Token cache/coordinator:** expiry/skew, per-key isolation, single-flight, controlled failure recovery.
4. **API adapter:** calls only approved HTTPS origins, typed requests/responses, per-request Bearer, accurate 401/403/429/5xx handling.
5. **Test suite:** at minimum happy path, cache reuse, pre-expiry renewal, 50 concurrent requests causing one token fetch, 401 race, 403 no-refresh, token-endpoint failures/timeouts, cancellation, and no secret leakage.
6. **Evidence:** token-endpoint request count, resource-endpoint request count, final business outcome, latency/attempt metrics.
7. **Runbook and lab README:** how to start stubs, configure clocks, troubleshoot errors, roll back, and harden for production.

Either a **Spring-managed token cache** or a **pedagogical custom token provider** is acceptable, but never accidentally enable Spring's OAuth interceptor while also attaching Bearer tokens in another interceptor, resulting in two competing refresh owners. In this lab, choose **one authorization owner** and explain its synchronization scope.

## 6. Exercise Code Organization Diagram

The **suggested** layout below is a blueprint for learners building their own project—**not files created in this turn**:

```text
partner-integration-lab/
  build.gradle (or pom.xml)
  src/main/java/example/integration/
    OAuthClientConfig.java
    InvoiceGateway.java
    TokenCoordinator.java          # optional: custom approach
    TokenEndpointClient.java       # optional: custom approach
    TokenCacheKey.java
    RetryAndErrorPolicy.java
    OperationMetrics.java
  src/test/java/example/integration/
    TokenCoordinatorTest.java
    InvoiceGatewayIntegrationTest.java
    TokenRotationRaceTest.java
    OAuthFailureMatrixTest.java
  src/test/resources/
    application-test.yml
```

Two tracks:
- **Track A (production-preferred):** Spring Security `OAuth2AuthorizedClientManager` + `RestClient` OAuth2 interceptor. Authorized clients are persisted via framework-backed service/repository abstractions.
- **Track B (understanding concurrency):** implement an in-memory **single-flight token source** with a local token stub and JDK `HttpClient` to expose races and invalidation clearly. Only promote a custom token cache to production after security review, lifecycle/distributed-consistency review, and clear justification.

## 7. Pre-Coding Check: Defining Trust Boundaries and the Right Grant

Fill in these values before writing code:

| Question | Reference answer |
|---|---|
| Who is the resource owner? | No individual human user in Track A `client_credentials` |
| Who holds `client_secret`? | Server-side integration service / secret manager |
| Token URI? | Fixed HTTPS authorization server origin |
| Resource URI? | Fixed HTTPS partner API origin |
| Token grant? | `client_credentials` |
| Token authentication? | `client_secret_basic` or approved `private_key_jwt`/mTLS |
| Token lifetime? | Response `expires_in`, with clock skew/safety window |
| Token key? | Registration/client identity + principal/subject, scopes, audience/resource, tenant if distinct |
| Retry authorization? | Single owner, bounded timeouts and budget |
| Does HTTP POST have side effects? | Yes; use idempotency per server contract |
| Cross-origin redirect? | Disabled or allowlisted per hop, never forward Bearer |
| Multiple replicas? | Per-JVM single-flight is insufficient; separate distributed policy required |

Having a valid OAuth token does not mean the client may call **any HTTPS URL**. Tokens bind specific scopes, audiences, and tenants; if callers can supply arbitrary absolute URIs, a `RestClient`/`WebClient` could leak the Bearer token to an unauthorized origin. Enforce boundaries at the gateway API and network egress—never treat `baseUrl` alone as a security boundary.

## 8. OAuth2 Flow Over HTTP: Form Body, Never Client Secret in URL

### 8.1. Client Credentials Token Request

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.invalid
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-id-and-secret-encoded>

grant_type=client_credentials&scope=invoice.read
```

`Authorization: Basic <...>` is purely a **placeholder** containing no secret. For confidential clients, `client_secret_basic` authenticates the client at the token endpoint; `client_secret_post` may be allowed by some providers but generally warrants careful review. Never pass `client_id`/`client_secret` in query strings. When using `private_key_jwt`/mTLS per contract, client authentication takes a different form.

### 8.2. Calling the Resource

```http
GET /v1/invoices/42 HTTP/1.1
Host: api.partner.example.invalid
Accept: application/json
Authorization: Bearer <access-token>
```

Never attach a Bearer token to:
- HTTP URL queries, redirect locations, or referrers.
- Token-endpoint requests (which use client authentication and `refresh_token` where applicable).
- Public `curl -v` logs, exception messages, or tracing URLs.
- Another host, even if returned in a 302 `Location`, unless explicitly authorized for that token/audience.

### 8.3. 401 invalid_token Is Not Equivalent to 403 insufficient_scope

| Response | What the client should do | What not to do |
|---|---|---|
| 401 Bearer `invalid_token` | Invalidate **the matching generation** if still current, acquire a new token, and retry an eligible request at most once | Retry indefinitely, or clear a newer token due to a stale 401 |
| 401 without Bearer challenge | Classify per resource-server contract; do not assume expiry | Blindly refresh when a proxy/endpoint returns an HTML login page |
| 403 `insufficient_scope` | Report missing scope/permission; fix registration/authorization | Self-elevate scope or refresh repeatedly |
| 429 `Retry-After` | Bounded backoff within operation deadline | Fire 50 token requests simultaneously |
| 503 / token endpoint outage | Classify as transient; apply budget/circuit/bulkhead | Cache failure permanently or trigger a retry storm |
| 400 `invalid_scope` | Config/registration error; fail fast | Retry with the same payload |
| 401 token endpoint `invalid_client` | Credential/client auth error; alert and rotate properly | Log secret or retry indefinitely |
| 400 `invalid_grant` refresh | Check rotation race/token reuse; reauthorize if needed | Delete a newer refresh token due to a stale request failing |

### 8.4. HTTP Statuses Always Need an Origin

An HTTP 401 from the **authorization server** is a client authentication failure; an HTTP 401 from the **resource server** may require inspecting the Bearer challenge; an HTTP 401 from a **proxy/SSO gateway** can indicate a different misconfiguration. Tag `origin=token_endpoint|resource_api|proxy` in normalized logging; never use arbitrary hostnames as metric labels.

## 9. Token State Machine: Transitions Must Be Conditional

```mermaid
stateDiagram-v2
    [*] --> EMPTY
    EMPTY --> FETCHING: first caller
    FETCHING --> VALID: token acquired + validated
    FETCHING --> BACKOFF: token endpoint transient failure
    BACKOFF --> FETCHING: bounded retry under deadline
    VALID --> VALID: concurrent callers reuse
    VALID --> FETCHING: within expiry safety window
    VALID --> INVALIDATED: 401 invalid_token for current generation
    INVALIDATED --> FETCHING: single next acquisition
    FETCHING --> REAUTHORIZE: invalid_grant in refresh-token flow
    REAUTHORIZE --> VALID: new authorization grant
    VALID --> [*]: shutdown + protected cleanup
```

**Note:** the `REAUTHORIZE` state applies only to grants with user authorization/refresh tokens; `client_credentials` should not display a "log in again" UI when missing a token—instead it fails with a client configuration/authorization server error and re-acquires per policy.

An effective token cache requires:
- **Exact key:** share only among matching credential contexts and scopes/audiences/tenants.
- **Valid expiry:** never serve a token if `expiresAt ≤ now + skew`.
- **Coalescing:** the first caller starts one flight; subsequent callers await **the same future**, issuing no extra requests.
- **Recovery:** on fetch failure, clear the flight so later eligible retries can run; never retain a failed future forever.
- **Race safety:** a 401 from an older attempt invalidates only the token generation it used, never deleting a newer token.
- **Cancellation policy:** one caller timing out must not cancel a shared token fetch serving other callers, though the fetch itself needs its own timeout and owner lifecycle.
- **Failure budgets:** token acquisition also needs timeouts, rate limiting, bounded retries, and circuit breakers; never block an event loop with synchronous calls.

## 10. Track A — Declaring Spring OAuth2 Client Registration in the Right Place

### 10.1. Minimum Dependencies

With Spring Boot 3.x and Java 17, rely on the project's dependency management/BOM instead of mixing Spring Security modules across different minor versions.

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-client</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

When using Gradle with the Boot plugin/BOM:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

For the track using `OAuth2ClientHttpRequestInterceptor`, ensure Spring Security **6.4+** compatibility with your Spring Boot BOM. If a project pins Spring Security 6.2/6.3, do not copy 6.4 APIs into an older build; use `OAuth2AuthorizedClientManager` manually or a version-appropriate WebClient OAuth2 filter.

### 10.2. application.yml Without Real Secrets

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner:
            provider: partner-idp
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - invoice.read
              - invoice.write
        provider:
          partner-idp:
            token-uri: https://auth.example.invalid/oauth2/token

partner:
  api:
    base-url: https://api.partner.example.invalid
```

`${...}` is a Spring property placeholder read from process environment/secret injection; never commit credentials to git, test snapshots, error logs, or build artifacts. Client secrets are highly sensitive by default; where possible, prefer `private_key_jwt`/mTLS per security contract and IdP policy.

### 10.3. Two Endpoints Are Two Trust Boundaries

The fixed token URI belongs to the authorization server; the API base URL belongs to the resource server. Only `client_secret_basic` goes to the token endpoint, while the API receives only Bearer access tokens. If the partner returns a redirect to another origin, **never** auto-forward Authorization, and never disable TLS hostname verification to pass a test. A test profile can override these to **two local stubs** with dummy credentials; production must use verified HTTPS.

## 11. OAuth2AuthorizedClientManager: Service Tier vs. Servlet Request

Spring Security's `OAuth2AuthorizedClientManager` handles authorization/re-authorization and coordinates with `OAuth2AuthorizedClientService`/repositories to store authorized clients. For **background jobs, scheduled tasks, or service integrations** without a servlet request, use `AuthorizedClientServiceOAuth2AuthorizedClientManager`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.*;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class OAuthClientConfiguration {

    @Bean
    OAuth2AuthorizedClientManager partnerAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

In Track A `client_credentials`, enable only `.clientCredentials()`. If the same application also runs user-delegated flows, a provider may add `.refreshToken()` **for authorized clients that genuinely carry refresh tokens**, though registrations and service ownership should be separated across distinct trust boundaries. Never add `.password()` / Resource Owner Password Credentials: RFC 9700 forbids this insecure grant in new designs.

### 11.1. Check the Authorized Client Storage Key

Spring's `OAuth2AuthorizedClientService` keys `OAuth2AuthorizedClient` by **clientRegistrationId + principalName**. With a fixed technical service principal, calls from the same service reuse the authorized client. If you pass the **logged-in end user's name** as the principal in `client_credentials`, identical tokens may be stored as redundant entries; conversely, using one principal across two tenants with distinct credentials/audiences breaks isolation if the registration key is shared.

Separate:
- `registrationId` or credential profile when client identity, scopes, or audiences differ.
- A fixed `principalName` such as `service:billing` for the corresponding machine identity.
- Tenant/subject/user identity in user-delegated flows.
- Server-side authorized-client persistence, encrypted/secured whenever refresh tokens are stored.

**Never** allow callers to pass arbitrary `principalName`/registration IDs to access another tenant's token.

### 11.2. The Manager Is Not Automatically a Distributed Single-Flight Lock

The Spring manager/provider handles acquiring new tokens and saving authorized clients, but **never blindly assume every `OAuth2AuthorizedClientService` configuration provides per-key single-flight across threads or pods**. If 50 threads simultaneously see an expired token, several may attempt authorization depending on service/provider/instrumentation. Test by counting token-endpoint requests. Where needed, wrap with a **properly scoped coalescing layer** or distributed coordination; never wrap the manager in one global lock across all clients.

### 11.3. Failure Handlers Must Not Delete a Newer Generation Token

Spring provides `OAuth2AuthorizationSuccessHandler`/`FailureHandler`, and some defaults remove an authorized client upon failure. With **refresh token rotation**, if two pods race and an older refresh returns `invalid_grant` late, an unversioned delete can wipe out the valid new refresh token saved by the winning pod. Distributed setups require CAS/versioned storage and invalidate-if-current rules rather than relying solely on framework defaults.

## 12. Attaching Bearer to RestClient via OAuth2ClientHttpRequestInterceptor

With Spring Security 6.4+ (and Spring Framework `RestClient`), the framework provides an interceptor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.web.client.OAuth2ClientHttpRequestInterceptor;
import org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver;
import org.springframework.web.client.RestClient;

@Bean
RestClient partnerRestClient(
        OAuth2AuthorizedClientManager authorizedClientManager,
        OAuth2AuthorizedClientService authorizedClientService) {

    OAuth2ClientHttpRequestInterceptor oauth =
        new OAuth2ClientHttpRequestInterceptor(
            authorizedClientManager);

    oauth.setPrincipalResolver(
        new RequestAttributePrincipalResolver());

    oauth.setAuthorizationFailureHandler(
        OAuth2ClientHttpRequestInterceptor
            .authorizationFailureHandler(
                authorizedClientService));

    return RestClient.builder()
        .baseUrl("https://api.partner.example.invalid")
        .requestInterceptor(oauth)
        .build();
}
```

Configure `requestFactory`, TLS, proxy, pooling, and connection timeouts appropriately for the underlying client (Apache HC5, JDK `HttpClient`, etc.). This snippet focuses on OAuth; **a default `RestClient` does not provide full resilience/security on its own**. For other Spring Security versions, check packages/APIs against your BOM.

### 12.1. Invoking with the Right Client Registration and Technical Principal

```java
import static org.springframework.security.oauth2.client.web.client.RequestAttributeClientRegistrationIdResolver.clientRegistrationId;
import static org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver.principal;

// Place inside a method of PartnerInvoiceGateway.
String json = partnerRestClient.get()
    .uri("/v1/invoices/{id}", invoiceId)
    .attributes(clientRegistrationId("partner"))
    .attributes(principal("service:billing"))
    .retrieve()
    .body(String.class);
```

`invoiceId` must be validated/encoded via URI template variables, never raw concatenation. Never call `.uri("https://unapproved-host/...")` on a client wired with the OAuth interceptor; an absolute URL bypasses `baseUrl` and leaks Bearer tokens to unintended hosts. Constrain routes inside a typed gateway, disable/allowlist redirects, and enforce egress rules.

### 12.2. A Failure Handler Does Not Mean Automatic Retry on 401

`setAuthorizationFailureHandler(...)` removes invalid authorized clients per Spring's failure semantics. **It does not automatically replay the failed HTTP request** or guarantee the request body is replayable. To recover from a 401, design the retry policy in the gateway (GET/idempotency-protected only, at most one extra attempt) and test exact wire request counts. Never stack a retry decorator onto an OAuth interceptor without knowing exact attempt counts.

## 13. Using the Manager Manually When Controlling Token and Origin

For Java/Spring services needing direct control over the token before setting headers:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("partner")
        .principal("service:billing")
        .build();

OAuth2AuthorizedClient authorized =
    authorizedClientManager.authorize(request);

if (authorized == null) {
    throw new IllegalStateException(
        "Partner OAuth authorization unavailable");
}

String accessToken =
    authorized.getAccessToken().getTokenValue();

// Call setBearerAuth(accessToken) only on the approved HTTPS API origin.
// Never log accessToken and never embed it in DTOs returned to callers.
```

Use this pattern inside `PartnerInvoiceGateway` targeting the exact approved hostname when managing Bearer attachment and 401 recovery explicitly. **Do not** simultaneously enable the built-in `OAuth2ClientHttpRequestInterceptor` on the same `RestClient`, avoiding dual token owners and unpredictable interceptor ordering.

### 13.1. Why Not Instantiate a New Manager Per Request?

The manager uses the authorized client service, token response client, and security configuration. Creating a new manager, client, or request factory per request breaks pooling and token reuse while inflating token-endpoint traffic. Share beans per trust boundary; separate state by registration/tenant key.

### 13.2. When Not to Use the Request-Bound Default Manager

`DefaultOAuth2AuthorizedClientManager` is designed for servlet request contexts; in background jobs or scheduled tasks without an `HttpServletRequest`, use `AuthorizedClientServiceOAuth2AuthorizedClientManager`. Never fabricate a mock servlet request or rely on an empty `ThreadLocal` security context as a workaround.

## 14. WebClient/Reactive: Never Call block() While Refreshing Tokens

In Spring WebFlux, OAuth2 authorization must also use **reactive APIs** without blocking the Netty event loop. Example service-tier manager:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Bean
ReactiveOAuth2AuthorizedClientManager reactivePartnerManager(
        ReactiveClientRegistrationRepository registrations,
        ReactiveOAuth2AuthorizedClientService service) {

    ReactiveOAuth2AuthorizedClientProvider provider =
        ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .build();

    AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
        new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
            registrations, service);

    manager.setAuthorizedClientProvider(provider);
    return manager;
}
```

Depending on whether the WebFlux application handles logged-in users or background jobs, choose `DefaultReactiveOAuth2AuthorizedClientManager`/server repository vs. the service manager. **Never** call a blocking Spring manager inside `map`/`flatMap` running on the Reactor Netty event loop.

### 14.1. Spring WebClient OAuth2 Filter

```java
import org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

@Bean
WebClient partnerWebClient(
        ReactiveOAuth2AuthorizedClientManager manager) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return WebClient.builder()
        .baseUrl("https://api.partner.example.invalid")
        .filter(oauth)
        .build();
}
```

When calling, select the client registration:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

Mono<String> result = partnerWebClient.get()
    .uri("/v1/invoices/{id}", invoiceId)
    .attributes(clientRegistrationId("partner"))
    .retrieve()
    .bodyToMono(String.class);
```

The filter may require a valid **reactive `Authentication`/principal context** for service-tier calls; a background job with no authenticated user should not assume Spring will infer a principal automatically. Depending on API version, pass an explicit `OAuth2AuthorizedClient`/`Authentication` or invoke the reactive manager directly with an `OAuth2AuthorizeRequest` and fixed service principal inside a typed gateway. Test with job context and no `WebSession`, not solely inside authenticated HTTP handlers.

### 14.2. Avoid Manual subscribe() to Fetch a Token

Anti-pattern:
```java
AtomicReference<String> token = new AtomicReference<>();
oauthManager.authorize(request)
    .subscribe(ac -> token.set(
        ac.getAccessToken().getTokenValue()));
// Calling partner immediately afterward: token may still be null.
```

Compose `Mono<OAuth2AuthorizedClient>` with `flatMap` and the resource `WebClient` call. An unsubscribed `Mono` makes no HTTP token request; two subscriptions to a cold publisher can trigger two operations unless backed by a shared token store/coordinator.

## 15. Expiry, Clock Skew, and Safety Windows: Don't Wait Until the Last Millisecond

The token endpoint returns `expires_in=300` (seconds). If the response completes at `12:00:00Z`, expiry is roughly `12:05:00Z`; callers should not send a token with 1 ms left given network delay, server clock skew, and connection queue times.

### 15.1. Checking with an Injected Clock

```java
record AccessTokenSnapshot(
    String value,
    Instant expiresAt,
    long generation) {

    boolean usableAt(Instant now, Duration safetyWindow) {
        return expiresAt.isAfter(
            now.plus(safetyWindow));
    }
}
```

For example, `safetyWindow=30s` on a 300 s token lifetime. In tests, use `Clock.fixed` or a mutable test clock—never `Thread.sleep(5 minutes)`. Skew must fit the real TTL: if a token lives only 10 s while `skew=30s`, every token appears unusable → fetch storm. Validate `expires_in > 0` and minimum policy lifetimes; for very short TTLs, apply a controlled smaller leeway.

### 15.2. Clock Jumps and HTTP Latency

Compute expiry using server issuedAt metadata if available, or the local receive timestamp with reasonable adjustment; network latency before receiving the token already consumes TTL. `Clock.instant()` can shift under NTP adjustments; measure operation deadlines with monotonic elapsed time/timers while anchoring expiry timestamps to a trusted clock. Test clock skew in both directions, not only "clock set accurately".

### 15.3. Proactive vs. Reactive Renewal

- **Proactive:** renew early before expiry to reduce request latency; requires thundering-herd protection and avoiding scheduled token storms across many registrations.
- **On-demand:** the first caller seeing missing/near-expiry state initiates the token fetch; subsequent callers join the same flight.
- **401-driven:** token revoked early; invalidate only the rejected token and retry within bounds.
- **Fail closed:** if the token endpoint fails and the cached token is genuinely expired, never serve an expired token hoping the resource server accepts it.

Whichever strategy is chosen, enforce scope/tenant/audience checks, max wait bounds, and cancellation.

## 16. What Is Single-Flight? One Shared Fetch, Many Waiting Callers

```mermaid
sequenceDiagram
    participant A as Caller A
    participant B as Caller B
    participant C as Caller C
    participant P as TokenCoordinator
    participant AS as Authorization server
    A->>P: get token (expired)
    P->>AS: POST token (one in-flight)
    B->>P: get token (expired)
    C->>P: get token (expired)
    Note over P: B and C join same shared promise
    AS-->>P: access_token B, expires_in 300
    P-->>A: TokenSnapshot generation 2
    P-->>B: Same TokenSnapshot generation 2
    P-->>C: Same TokenSnapshot generation 2
```

Within **one JVM**, maintain a map `TokenCacheKey → inFlight CompletableFuture` using `synchronized`/`ConcurrentHashMap.compute`/atomic state so only one caller triggers a token request. **A single global lock across all tenants/registrations is wrong**: if partner A's token endpoint is slow, it must not block partner B.

Across **multiple pods**, each JVM has its own map, so 50 callers spread across 10 pods can emit up to 10 concurrent token requests with local coalescing alone. For `client_credentials`, that is often acceptable with rate limits and jitter; for **refresh-token rotation**, racing pods can destroy the refresh token family and require distributed coordination/CAS.

### 16.1. Shared Futures and Cancellation

Never let one caller cancel the **shared underlying future** serving other callers. A timed-out caller should stop waiting for its own result while the token fetch retains its own timeout, owner lifecycle, and bounded connection. Sharing a raw `CompletableFuture` allows any caller to invoke `cancel(true)` on the shared object; wrap it in a non-cancelling stage or dependent wrapper so callers cannot disrupt the shared acquisition. Your lab must test this cancellation behavior.

### 16.2. No Caching on Failure

If the token endpoint times out or returns 503, **never cache a failed future permanently**. Clear the in-flight entry after failure; if negative backoff/rate limiting is needed, track a separate bounded `retryNotBefore` or circuit state per key rather than turning a transient outage into a permanently broken cache.

## 17. Defining Token Keys and Tenant Isolation Before Writing Cache Code

```java
record TokenCacheKey(
    String registrationId,
    String principalId,
    String audience,
    String scopesKey,
    String tenantId) {}
```

For single-tenant `client_credentials`, you can use `registrationId="partner"` + `principal="service:billing"`, with audience/scopes fixed by the registration. In a multi-tenant service, the cache key **must** reflect the actual credential/authorization context (whenever tokens differ); never cache solely by `host` or `client_id` while omitting scope/audience/subject.

`tenantId`/`principalId` fields are not self-authenticating; they must come from server-side authenticated/validated context, never untrusted user query/header values. Normalize `scopesKey` as a **set** with canonical stable ordering and exact values—never join scopes from random `HashSet` iteration order. Keep RFC 8707 resource indicators distinct if the authorization server issues tokens per resource/audience.

### 17.1. One Service/Tenant Must Never Use Another Tenant's Token

Mandatory tests:
- Two keys A and B with different client identities/scopes → token endpoint is called separately.
- 20 callers for A join only A; 20 callers for B join only B.
- A hitting 401 never invalidates B.
- Coincidentally identical access token strings must not be used as cache keys.
- Logging out / revoking user A never deletes user B's authorized client.
- Metric tags use only **low-cardinality tenant classes/aliases**, never raw user IDs or token values.

## 18. Track B — Implementing a Per-Key Single-Flight Coordinator in Java 17

The example below is **core code suitable as a starting point for a JUnit lab**, not a drop-in replacement for Spring OAuth2 in production. It demonstrates four invariants:
1. Each key has at most one token acquisition running in the **current JVM**.
2. Tokens with sufficient remaining lifetime are returned immediately without calling the token endpoint.
3. On failure, the in-flight future is cleared so a subsequent call can retry per policy.
4. A 401 carrying an older generation **never deletes a newer token**.

### 18.1. A Java Class That Never Leaks Tokens in toString()

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

public final class SingleFlightTokenCoordinator {

    public record Key(
        String registrationId,
        String subject,
        String audience,
        String scopes,
        String tenant) {}

    public record TokenReply(
        String accessToken, Instant expiresAt) {
        @Override public String toString() {
            return "TokenReply[REDACTED]";
        }
    }

    public static final class Lease {
        private final String value;
        private final Instant expiresAt;
        private final long generation;

        private Lease(String value, Instant expiresAt, long generation) {
            this.value = value;
            this.expiresAt = expiresAt;
            this.generation = generation;
        }

        // Only the outbound HTTP adapter should read accessToken().
        public String accessToken() { return value; }
        public Instant expiresAt() { return expiresAt; }
        public long generation() { return generation; }

        @Override public String toString() {
            return "Lease[REDACTED,generation=" + generation + "]";
        }
    }

    @FunctionalInterface
    public interface Fetcher {
        CompletionStage<TokenReply> fetch(Key key);
    }

    private static final class Slot {
        Lease current;
        CompletableFuture<Lease> flight;
        long nextGeneration;
    }

    private final ConcurrentHashMap<Key, Slot> slots =
        new ConcurrentHashMap<>();
    private final Fetcher fetcher;
    private final Clock clock;
    private final Duration skew;

    public SingleFlightTokenCoordinator(
            Fetcher fetcher, Clock clock, Duration skew) {
        this.fetcher = Objects.requireNonNull(fetcher);
        this.clock = Objects.requireNonNull(clock);
        if (skew.isNegative()) {
            throw new IllegalArgumentException("skew must be nonnegative");
        }
        this.skew = skew;
    }

    public CompletionStage<Lease> acquire(Key key) {
        Objects.requireNonNull(key);
        Slot slot = slots.computeIfAbsent(key, k -> new Slot());
        CompletableFuture<Lease> shared;

        synchronized (slot) {
            if (usable(slot.current)) {
                return CompletableFuture.completedFuture(slot.current);
            }
            if (slot.flight != null) {
                // Each caller gets its own dependent future.
                // Cancelling a dependent does not cancel the shared flight.
                return slot.flight.thenApply(Function.identity());
            }

            shared = new CompletableFuture<>();
            slot.flight = shared;
        }

        // Invoke fetcher outside synchronized so the lock is not held over I/O.
        try {
            fetcher.fetch(key).whenComplete((reply, failure) -> {
                Lease completed = null;
                Throwable error = failure;

                synchronized (slot) {
                    if (error == null) {
                        if (reply == null ||
                            reply.accessToken() == null ||
                            reply.accessToken().isBlank() ||
                            reply.expiresAt() == null ||
                            !reply.expiresAt().isAfter(
                                clock.instant().plus(skew))) {
                            error = new IllegalStateException(
                                "Token has insufficient lifetime");
                        } else {
                            completed = new Lease(
                                reply.accessToken(),
                                reply.expiresAt(),
                                ++slot.nextGeneration);
                            slot.current = completed;
                        }
                    }
                    if (slot.flight == shared) {
                        slot.flight = null;
                    }
                }

                if (error != null) {
                    shared.completeExceptionally(error);
                } else {
                    shared.complete(completed);
                }
            });
        } catch (RuntimeException e) {
            synchronized (slot) {
                if (slot.flight == shared) {
                    slot.flight = null;
                }
            }
            shared.completeExceptionally(e);
        }

        return shared.thenApply(Function.identity());
    }

    public void invalidateIfCurrent(Key key, Lease rejected) {
        Slot slot = slots.get(key);
        if (slot == null || rejected == null) return;

        synchronized (slot) {
            if (slot.current != null &&
                slot.current.generation() == rejected.generation()) {
                slot.current = null;
            }
        }
    }

    private boolean usable(Lease lease) {
        return lease != null &&
            lease.expiresAt().isAfter(clock.instant().plus(skew));
    }
}
```

### 18.2. Reading the Code as a Transaction

- `ConcurrentHashMap.computeIfAbsent` creates **one Slot per token key**; locking `synchronized(slot)` guards only that key's state.
- `slot.flight` is published **before** calling the HTTP token endpoint; all other callers join the same flight.
- `fetcher.fetch(key)` runs **outside the lock** returning a `CompletionStage`; no synchronized monitor is held during slow network I/O.
- The response is validated (non-blank bearer, sufficiently distant expiry) **before caching**.
- `nextGeneration` increments on every fresh token response, enabling stale 401 detection.
- After success or failure, `slot.flight` is cleared; callbacks complete a single `CompletableFuture`.
- Each caller receives its own `thenApply(Function.identity())` stage, preventing callers from directly cancelling the shared root.
- `invalidateIfCurrent` compares generation numbers rather than raw token strings and logs no credentials.

**Intentional limitations:** this prototype omits bounded cache-key eviction, token-endpoint retries, encrypted token storage, distributed locks, live secret rotation, sophisticated cancellation/deadlines, fault injection, and sender-constrained tokens. Never promote this prototype to production without security and scale reviews. With unbounded caller-supplied tenant IDs, `slots` can grow without bound; applications must validate keys and enforce cardinality/TTL/eviction.

### 18.3. Never Block the Event Loop Calling acquire()

`acquire()` is asynchronous; compose with `thenCompose` or `Mono.fromCompletionStage(...)`. Never call `.toCompletableFuture().join()` on a Reactor Netty event loop. When using Spring's reactive stack, prefer the reactive OAuth2 library; this custom coordinator is strictly a concurrency lab exercise.

## 19. Designing the Fetcher: The Token Endpoint Is Also an HTTP Dependency

`Fetcher` is an adapter `Key → CompletionStage<TokenReply>`, implemented via JDK `HttpClient` or Spring client configured with:
- Fixed HTTPS token URI, verified TLS CA/SAN, and mTLS/private-key JWT if required by contract.
- Client authentication sent **only to the token endpoint**, never to the resource API.
- Properly form-encoded `grant_type` and scopes.
- Bounded token response body size (a few KB), JSON schema validation, and numeric `expires_in`.
- Short connect timeout, response timeout, and **overall token acquisition budget**.
- Connection reuse, fixed concurrency budget, and dedicated token-endpoint rate limiting.
- Never attach `Authorization: Bearer <existing access token>` to a token request (unless explicitly required by a specific protocol).
- Never share retry rules with resource API POSTs; follow token-endpoint error contracts.
- Never log `client_secret`, `access_token`, `refresh_token`, or raw HTTP bodies.
- 429/503 → bounded backoff/jitter/deadline; 400 `invalid_scope`/401 `invalid_client` → fail-fast/config alert.

### 19.1. Encoding client_secret_basic Properly per RFC 6749

For OAuth2 Basic client authentication, `client_id` and `client_secret` are individually form-encoded per `application/x-www-form-urlencoded` **before** joining with a colon and UTF-8 Base64 encoding. Never naively do `Base64(clientId + ":" + clientSecret)` when credentials may contain `:`, `+`, spaces, or international characters.

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String oauthBasic(String clientId, String secret) {
    String pair = URLEncoder.encode(
            clientId, StandardCharsets.UTF_8)
        + ":"
        + URLEncoder.encode(
            secret, StandardCharsets.UTF_8);

    return "Basic " + Base64.getEncoder().encodeToString(
        pair.getBytes(StandardCharsets.UTF_8));
}
```

This snippet helps **understand the encoding and verify stubs**; production should rely on Spring's OAuth2 client provider, which already implements `client_secret_basic`, secret management, and TLS. Never print `oauthBasic` output to debug logs. Java `String` objects cannot be wiped reliably from heap memory; protect memory dumps, actuator endpoints, and log access.

### 19.2. Validating the JSON Token Response

Illustrative Jackson logic:

```java
// Placed inside parseTokenResponse;
// responseBody has already been read with a size cap.
JsonNode root = objectMapper.readTree(responseBody);

if (!"Bearer".equalsIgnoreCase(
        root.path("token_type").asText())) {
    throw new IllegalStateException("Unsupported token type");
}

JsonNode ttlNode = root.path("expires_in");
if (!ttlNode.canConvertToLong()) {
    throw new IllegalStateException("Invalid token lifetime");
}
long ttlSeconds = ttlNode.asLong();

if (ttlSeconds < 60 || ttlSeconds > 86400) {
    throw new IllegalStateException(
        "Token lifetime outside lab policy");
}
String rawToken = root.path("access_token").asText("");
if (rawToken.isBlank()) {
    throw new IllegalStateException(
        "Missing access token");
}

Instant expiresAt = clock.instant()
    .plusSeconds(ttlSeconds);

return new SingleFlightTokenCoordinator.TokenReply(
    rawToken, expiresAt);
```

The 60–86400 second range is **strictly a synthetic lab policy**; production must match the IdP's token lifetime and corresponding skew. Never parse a JWT payload and trust `exp` without verification, and never assume every access token is a JWT (opaque tokens are common). `Cache-Control: no-store` on the token response targets intermediary HTTP caches and **does not forbid the client from caching the access token securely in memory per protocol**.

### 19.3. JDK HttpClient for the Track B Token Path

```java
HttpClient tokenHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest tokenRequest = HttpRequest.newBuilder(
        URI.create("https://auth.example.invalid/oauth2/token"))
    .timeout(Duration.ofSeconds(3))
    .header("Content-Type",
        "application/x-www-form-urlencoded")
    .header("Accept", "application/json")
    .header("Authorization",
        oauthBasic(clientId, clientSecret))
    .POST(HttpRequest.BodyPublishers.ofString(
        "grant_type=client_credentials&scope=invoice.read"))
    .build();

CompletableFuture<HttpResponse<String>> response =
    tokenHttp.sendAsync(tokenRequest,
        HttpResponse.BodyHandlers.ofString(
            StandardCharsets.UTF_8));
```

`clientId`/`clientSecret` come from trusted configuration/secret managers, never hardcoded. This snippet focuses on request encoding; token JSON parsing, status handling, bounded body reads, rate limiting, and tests still need implementation. `BodyHandlers.ofString` can buffer unboundedly if a malicious peer sends a huge body—production should enforce a bounded response decoder/stream with a max size cap. Never use `BodyPublishers.ofString` for large file uploads.

## 20. Resource HTTP Adapter: Only Attach Bearer to Allowlisted API Origins

Define an interface so the domain layer cannot assemble arbitrary URLs:

```java
public interface PartnerInvoiceGateway {
    CompletionStage<InvoiceView> findById(String invoiceId);
}

public record InvoiceView(
    String id, String status, String currency) {}
```

In the Java 17 lab, a side-effect-free GET enforces:
- `invoiceId` matches an allowlisted pattern (e.g., ASCII digits 1–16 characters).
- URI is built from a fixed approved HTTPS base URL and encoded path segment.
- `HttpClient#followRedirects(NEVER)` and verified server identity.
- `Authorization: Bearer` taken from `Lease.accessToken()`, never logged.
- At most **one retry** when genuinely receiving 401 Bearer `invalid_token` with deadline remaining.
- Status 403 (`insufficient_scope`) → fail-fast; HTTP 429/503 → separate budget/backoff.
- Bounded response body, validated `Content-Type` and schema.

### 20.1. Sequence Diagram for GET and 401 Compare-and-Invalidate

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as TokenCoordinator
    participant R as Resource API
    C->>T: acquire(key)
    T-->>C: Lease generation=7
    C->>R: GET /invoice/42 Bearer token(g=7)
    R-->>C: 401 Bearer invalid_token
    Note over C,T: Other caller may already fetch generation=8
    C->>T: invalidateIfCurrent(key,g=7)
    T->>T: If cached g=8, leave it intact
    C->>T: acquire(key)
    T-->>C: Lease generation=8
    C->>R: Retry GET once using g=8
    R-->>C: 200 JSON or terminal error
```

**Key takeaway:** Multiple in-flight requests may be holding token `g=7`. When one request receives a late 401, another thread may have already refreshed `g=8` successfully. Calling `cache.clear()` unconditionally wipes out `g=8` and forces an unnecessary extra token fetch. With refresh-token rotation, the fallout is even worse.

## 21. Sample GET Gateway with At-Most-One 401 Retry Using JDK HttpClient

This illustrative code omits typed JSON deserialization to focus on token policy; it issues GET only because GET is repeatable with no write side effects per API contract.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Function;

final class PartnerReadClient {
    private final HttpClient http;
    private final SingleFlightTokenCoordinator tokens;
    private final SingleFlightTokenCoordinator.Key key;
    private final String approvedBaseUrl;

    PartnerReadClient(
            HttpClient http,
            SingleFlightTokenCoordinator tokens,
            SingleFlightTokenCoordinator.Key key,
            String approvedBaseUrl) {
        this.http = http;
        this.tokens = tokens;
        this.key = key;
        this.approvedBaseUrl = approvedBaseUrl;
    }

    CompletionStage<HttpResponse<String>> getInvoice(
            String invoiceId) {

        if (!invoiceId.matches("[0-9]{1,16}")) {
            throw new IllegalArgumentException("Invalid invoiceId");
        }

        URI target = URI.create(
            approvedBaseUrl + "/v1/invoices/" + invoiceId);

        return tokens.acquire(key).thenCompose(first ->
            sendGet(target, first).thenCompose(resp -> {
                if (!invalidBearerToken(resp)) {
                    return CompletableFuture.completedFuture(resp);
                }

                tokens.invalidateIfCurrent(key, first);

                return tokens.acquire(key).thenCompose(fresh -> {
                    if (fresh.generation() == first.generation()) {
                        return CompletableFuture.completedFuture(resp);
                    }
                    // EXACTLY ONE extra HTTP send, no recursive retry.
                    return sendGet(target, fresh);
                });
            })
        );
    }

    private CompletionStage<HttpResponse<String>> sendGet(
            URI target,
            SingleFlightTokenCoordinator.Lease token) {

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .header("Authorization",
                "Bearer " + token.accessToken())
            .GET()
            .build();

        return http.sendAsync(request,
            HttpResponse.BodyHandlers.ofString());
    }

    private static boolean invalidBearerToken(
            HttpResponse<?> resp) {
        if (resp.statusCode() != 401) return false;

        return resp.headers()
            .allValues("WWW-Authenticate").stream()
            .map(v -> v.toLowerCase(Locale.ROOT))
            .anyMatch(v -> v.contains("bearer")
                && v.contains("error=\"invalid_token\""));
    }
}
```

### 21.1. Limitations of the Sample Code

- `approvedBaseUrl` must be fixed from approved startup config with HTTPS/host/port validation and egress policy; never accept arbitrary URLs from callers. Here `invoiceId` is digits-only so path concatenation cannot inject; complex IDs require URI template encoding.
- The injected `HttpClient` must disable automatic cross-origin redirects (`Redirect.NEVER`), enforce TLS hostname verification, and apply request timeouts.
- `invalidBearerToken` uses substring matching suitable only for a **fixed test challenge**; production needs an RFC-compliant `WWW-Authenticate` parser handling multiple challenges, quoted escapes, and case/format variations.
- `getInvoice` returns raw responses for testing; production must map 2xx DTOs, 3xx/4xx/5xx failures, bound bodies, validate `Content-Type`/schema, and run business validation.
- If the token endpoint is down, the stage fails; distinguish acquisition errors from resource 401s.
- A token rejected with 401 **due to wrong audience/scope/config** will still return 401 after refresh; retry **at most once**, never loop infinitely.
- The code has no **overall business deadline** spanning acquisition + API send + second acquisition + retry; add that at the orchestration/bulkhead layer.
- Never apply this GET retry directly to POST without a contract confirming idempotency, replayable bodies, and unknown-outcome policy.

### 21.2. Never Refresh Unconditionally Inside a Request Interceptor

Some HTTP libraries/interceptors do not expose enough response context or handle body replay/cancellation cleanly enough to auto-retry safely. Separate the **authorization header interceptor** (attaching tokens) from **business retry policy** (deciding when to resend HTTP). With Spring's OAuth2 interceptor, never stack an unguarded retry interceptor on top (multiplying sends up to `2×N`).

## 22. The 401 Mechanism: Generation-Based Invalidation and Distributed Bugs

Simulate two callers both carrying `g=7`:

```text
t0: cached access token generation 7
t1: caller A sends GET with g7
t2: token cache proactively acquires g8
t3: caller B sends GET with g8 → 200
t4: caller A receives late 401 for g7
t5: A invalidatesIfCurrent(g7)
    cached generation is 8 → no deletion
t6: A retry once with g8 → 200
```

If A called `removeAuthorizedClient(registrationId, principal)` unconditionally without checking generation, `g8` would be deleted. That is a **stale-invalidation race wiping new state**. If framework persistence lacks conditional versioned deletes, add a coalescing/transactional CAS layer or verify whether the authorization failure handler is race-prone. Never assume an in-memory `synchronized` prevents races when A and B run on separate pods.

### 22.1. What If 401 Still Fails With Token g8?

If the resource server rejects `g8` due to wrong audience, revoked role, server clock skew, or missing scope, fetching yet another token will not help. Return a terminal auth error, alert the right owner, and stop looping—never work around it with trust-all/disabled TLS or by tampering with `aud`.

### 22.2. 403 Does Not Clear the Token Cache by Default

`insufficient_scope` means **insufficient permissions**, not an expired token. Invalidating and re-requesting a token with the same scopes only triggers a token-endpoint storm. Investigate client registration, user consent, resource indicators, and role policies; fail fast and log a low-cardinality error type.

## 23. Retries and Deadlines for Two Distinct Types of HTTP Requests

There are **two** dependency calls:
- **Token-endpoint POST:** carries form body `grant_type=client_credentials` or `refresh_token`; retryability depends on OAuth server behavior, rotation, and idempotency.
- **Resource API call:** GET/POST per business contract; retryability depends on HTTP method, status, and side effects.

| Error | Token endpoint | Resource endpoint |
|---|---|---|
| DNS misconfiguration | Fail-fast until config fixed | Fail-fast; never use token renewal to "fix" DNS |
| Pre-send connect timeout | Bounded retry if eligible | Possible for safe GET |
| HTTP 429 | Honor `Retry-After` + shared rate limit | Honor partner quota |
| HTTP 503 | Backoff/circuit/bulkhead budget | Backoff only for eligible operations |
| HTTP 400 `invalid_scope` | Fix registration; no retry | Not applicable |
| HTTP 401 `invalid_client` | Fix client auth/secret | Do not treat as Bearer `invalid_token` |
| HTTP 400 `invalid_grant` | Refresh token invalid/replay; reauthorize | Not applicable |
| HTTP 401 Bearer `invalid_token` | Not applicable | Conditional invalidation + at most one eligible replay |
| HTTP 403 `insufficient_scope` | Not applicable | Authorization failure; no blind renewal |
| POST read timeout | Token server may have already issued/rotated token | Remote may have committed business side effect |

### 23.1. Never Unconditionally Retry Refresh-Token Rotation

With `grant_type=refresh_token` and rotating refresh token `R7`, the client sends the request, the server issues `R8` and **revokes `R7`**, and then the response times out. The client **does not know `R8`**; retrying `R7` may trigger replay detection and cascade-revoke the whole family. This is an **unknown outcome** at the token endpoint, unlike retrying a read-only GET. It requires an IdP contract, session recovery/re-authorization, and durable rotation coordination—never apply generic retry-on-IOException to all token POSTs.

### 23.2. Example End-to-End Budget

```text
Business deadline:                         4.0 s
  Acquire token (if needed):               ≤ 1.2 s
    Pending OAuth bulkhead:                ≤ 0.2 s
    Token HTTP call:                       ≤ 0.8 s
    Optional backoff under remaining time: ≤ 0.2 s
  Resource GET first attempt:              ≤ 1.5 s
  401 invalid_token + token re-acquire:    ≤ 0.7 s
  GET retry once:                          ≤ remaining budget
```

These numbers are **illustrative only**; do not sum them mechanically as steps that always execute. Token fetches use TLS/proxy/DNS and a separate pool from resource HTTP; each stage must fail/cancel cleanly. If one caller times out while a shared token fetch is still running for other callers, that caller exits while the shared operation may finish under its own independent timeout. Measure `logical operation duration` separately from `token acquisition latency` and `resource HTTP attempt duration`.

### 23.3. A Retry Budget Is Not a Token Cache

Use a token cache to avoid **redundant token acquisitions**, retry/backoff for **transient failures**, rate limiters/bulkheads to cap **concurrency scale**, and circuit breakers to stop overloading unhealthy dependencies. All four mechanisms serve distinct purposes; none substitutes for another.

## 24. Concurrency + Pooling: The Token Endpoint Can Exhaust Its Own Connections

When 50 requests see an expired token and all hit `/token`:
- Each token POST consumes DNS/TCP/TLS, pool slots, and authorization-server quota.
- Error responses (429/503) can cause retries that multiply sends further.
- Servlet workers or Reactor schedulers block waiting for tokens, backing up upstream queues.
- Slow token fetches burn through the business operation deadline before reaching the resource API.

### 24.1. Bounded Admission Control

```text
Business requests
    |
    v
validate scope / approved origin
    |
    v
per-token-key single-flight  (one token POST within JVM)
    |
    v
shared OAuth RateLimiter / Bulkhead  (bounded across keys)
    |
    v
OAuth HTTP client with connect/read deadlines
    |
    v
authorized client cache
    |
    v
resource API HTTP client (separate pool/timeout/retry budget)
```

If an app has 1,000 distinct token keys, per-key single-flight alone can still fire 1,000 concurrent token requests; add an owned **global/per-IdP concurrency cap**. Never hold a synchronized map lock across network calls. In reactive stacks, never call `block()` on the Netty event loop; compose `Mono`/`CompletionStage` and isolate legacy blocking components onto dedicated schedulers.

### 24.2. Tenant Partitioning and Traffic Isolation

One tenant sending 10,000 requests must not starve the token endpoint budget for other tenants. Consider per-tenant queueing/rate limits, fairness, and priority lanes for recovery traffic. Keep token cache-key counts and bulkhead labels bounded; never put arbitrary tenant IDs into metric tags.

## 25. Conditions for Safely Reusing a Token

Do not check only "not expired":

| Property | What must match |
|---|---|
| Client identity | Same registered client and credential profile |
| Grant | Issued under the proper grant/subject |
| Audience/resource | Intended for this resource server |
| Scope | Holds the minimum required scopes/permissions |
| Tenant | Belongs to the exact tenant/subject |
| Expiry | `expiresAt > now + safetyWindow` |
| Revocation | Not rejected by IdP/resource server per policy |
| Sender constraints | For mTLS/DPoP, uses the matching sender key/certificate |
| Issuer | Valid trusted issuer; never accept from untrusted AS |
| Storage | In-memory or encrypted at rest with controlled lifecycle |
| Replay/cancellation | Resend requests only if HTTP/business semantics allow |
| Logging | Never exposed via `toString`, queries, or header dumps |

The resource server is responsible for **verifying tokens** (opaque token introspection or JWT signature/`iss`/`aud`/`exp`/scopes depending on architecture). Clients must not parse an opaque token or unverified JWT claims to "check scope" and forward it to an unrelated host. For sender-constrained tokens (DPoP/mTLS), the HTTP client must attach the matching proof-of-possession identity; copying the Bearer string alone is insufficient and will be rejected.

## 26. Advanced: authorization_code + refresh_token Rotation

In a user-delegated OAuth 2.0 flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth client application
    participant AS as Authorization server
    U->>C: Access delegated feature
    C->>AS: Authorization code + PKCE exchange
    AS-->>C: access A7, refresh R7
    C->>AS: POST /token grant_type=refresh_token, R7
    AS-->>C: access A8, refresh R8
    Note over AS,C: R7 may be invalidated when R8 issued
    C->>C: Atomically persist A8,R8,expiry,version=8
```

A refresh token is a long-lived credential capable of minting new access tokens; protect it **more strongly than, or at least as strongly as, access tokens**. RFC 9700 requires public clients to use sender-constrained refresh tokens or rotation; the authorization server decides whether refresh tokens are issued. Never adopt the password grant or implicit flow just to avoid authorization code + PKCE.

### 26.1. What Goes Wrong When Two Pods Refresh R7 Simultaneously

```text
Database: refresh_token=R7, version=7

Pod A reads R7                  Pod B reads R7
    |                               |
POST refresh_token=R7        POST refresh_token=R7
    |                               |
AS returns A8,R8            AS returns invalid_grant
    |                               |
DB writes R8 version 8       B deletes authorized client!
    |                               |
Future requests fail because valid R8 was removed.
```

Worse still: the IdP may interpret the second use of `R7` as **refresh-token replay** and revoke the entire token family, including `R8`. In that case, adding DB compare-and-swap only when **writing the result** is **insufficient**: the second request already reached the IdP. You must ensure as strictly as possible that **at most one refresh POST runs per credential state** cluster-wide, or follow the IdP's official concurrency/grace/idempotency contract.

### 26.2. invalid_grant Does Not Always Mean "User Changed Password"

`invalid_grant` can mean expired/revoked token, wrong binding, rotation reuse, unauthorized context, or concurrent refresh attempts. If the database already holds version 8 while a Pod from a version 7 attempt receives `invalid_grant`, **never delete the version 8 row** on that exception. Reload persistent state/version and follow the IdP contract to continue or reauthorize. Never infinitely retry `R7`.

## 27. A Versioned/CAS State Row for Refresh Tokens

Illustrative storage schema:

```sql
CREATE TABLE oauth_authorized_client_state (
    credential_key        VARCHAR(200) PRIMARY KEY,
    access_token_cipher   BYTEA NOT NULL,
    refresh_token_cipher  BYTEA,
    access_expires_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    token_version         BIGINT NOT NULL,
    lease_owner           VARCHAR(100),
    lease_fence           BIGINT NOT NULL DEFAULT 0,
    lease_expires_at      TIMESTAMP WITH TIME ZONE,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

This PostgreSQL-style schema is **for learning**, containing no real secrets. `credential_key` is a server-generated opaque key or validated composite; never use raw tokens or user emails as visible primary keys. Token ciphertexts are encrypted via KMS/envelope encryption, with keys, permissions, and retention governed by the security owner; protect DB backups and logs as well.

### 27.1. Atomic Compare-and-Swap When Persisting New Tokens

Assuming the refresh started from version 7:

```sql
UPDATE oauth_authorized_client_state
SET access_token_cipher = :new_access_cipher,
    refresh_token_cipher = :new_refresh_cipher,
    access_expires_at = :new_access_expiry,
    token_version = token_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE credential_key = :key
  AND token_version = :expected_version;
```

If **`rows_updated = 1`**, the caller cleanly replaced version 7 with version 8. If **`0`**, another writer won or the state was revoked; **reload** and act per policy—never blindly overwrite with stale `R7`. Still, as section 26 stressed: **CAS protects the DB from stale writes, not the IdP from duplicate refresh requests**.

### 27.2. Conditional Invalidation

```sql
DELETE FROM oauth_authorized_client_state
WHERE credential_key = :key
  AND token_version = :observed_version;
```

This illustrates `delete-if-current` where policy allows deletion; when an older attempt fails with `invalid_grant`, the query will not delete the newer version. In production, prefer keeping an audit trail/tombstone and soft-delete per retention/security policies over untracked hard deletes. Never log ciphertext keys or tokens.

### 27.3. Token Rotation Must Commit in One Transaction

If the OAuth response returns **both a new access token and a new refresh token**, persist them **in the same transaction**. Never save `A8` first, `R8` later, and risk crashing in between; that leaves `A8/R7`, which fails with revoked `R7` once `A8` expires. If the IdP omits a new refresh token, follow the contract (`refresh_token` may remain unchanged/omitted); **never silently delete the old refresh token** just because the field is absent.

## 28. Cross-Pod Coordination: Lease + Fencing + CAS, and Practical Limits

Proposed algorithm per **credential key**:

1. Caller reads encrypted token state at version `V`.
2. If access token has sufficient expiry and matching scope/audience → use it; no lease needed.
3. If refresh is needed, check for an active distributed lease owner for that key.
4. One worker acquires a lease with a **monotonically increasing fencing token** and bounded `lease_expires_at`.
5. Other pods **wait boundedly** and reload state/version instead of firing parallel refreshes.
6. The winner verifies state version `V` is still current and calls the IdP `refresh_token=RV` once.
7. The winner writes the new access/refresh pair conditioned on version CAS + fencing, releases the lease, and publishes an invalidation event.
8. Losers reload state version `V+1` and use the new access token if valid.
9. If refresh fails, distinguish timeouts/unknown outcomes from `invalid_grant`/revocation; fail safe or reauthorize.
10. If the lease expires mid-network call, the old worker **must not persist** new state after another worker acquires a higher fence.

### 28.1. Illustrative Pseudocode

```text
refreshIfNeeded(key):
    row = loadEncryptedState(key)
    if row.accessUsable(): return row.access

    lease = tryAcquireDistributedLease(key)
    if lease.notOwned:
        return boundedWaitThenReload(key)

    try:
        current = reloadAndDecrypt(key)
        if current.accessUsable(): return current.access

        reply = IDP.refresh(current.refreshToken)  # at-most-one by owner
        saved = CAS_update(
            key,
            expectedVersion=current.version,
            expectedFence=lease.fence,
            nextAccess=reply.accessToken,
            nextRefresh=reply.newRefreshTokenIfAny
        )
        if not saved:
            return reloadAndValidate(key)
        return reply.accessToken
    finally:
        releaseLeaseIfStillOwner(key, lease.fence)
```

This is a **design algorithm**, not copy-paste production source code. It requires explicit DB isolation, lock TTL, KMS, idempotency, retry/no-retry, and consistency choices.

### 28.2. Why Lease + Fencing Still Cannot Guarantee Zero Duplicate Refresh POSTs

Suppose Pod A sends a refresh POST and stalls in the network; the lease expires; Pod B acquires a new lease and also sends a refresh POST with `R7`. Fencing prevents A from overwriting the DB after B, **but cannot recall A's HTTP request already delivered to the IdP**; the IdP can still issue a token or trigger replay detection. To approach single execution:
- Set refresh HTTP **strict timeout shorter than the lease TTL** minus a clock safety margin.
- Renew lease ownership carefully while an active call runs; even then, under network partitions, client-side duplicates cannot be eliminated 100%.
- Use a **dedicated token broker / serialized refresh owner** backed by a durable queue/leadership where strict guarantees are required.
- Prefer **IdP-supported** grace periods, idempotency, or sender-constrained mechanisms where available.
- Accept a fail-safe/re-authorization path when an unknown outcome invalidates the refresh token.
- Test network partitions and crashes—never claim "exactly-once refresh" simply because a Redis lock exists.

### 28.3. When Is a Distributed Lock Unnecessary?

With `client_credentials` and no refresh-token rotation, each pod issuing one `client_credentials` POST near expiry **does not trigger `invalid_grant`** in standard protocol behavior; if IdP quotas allow, per-pod caching + jitter/bulkhead is often simpler and safer than complex distributed locking. Base the choice on token-endpoint load, scopes, QPS, and SLOs; **do not blindly mandate a distributed Redis token cache for every scenario**.

## 29. Safe Storage and Refresh-Token Rotation Rules

- Encrypt refresh tokens at rest, and rotate encryption keys with tested migration and backup policies.
- Store refresh tokens strictly server-side; never place them in browser `localStorage`, URLs, third-party logs, or metrics.
- Restrict DB and KMS permissions, and audit access to token records.
- Authenticate clients at the token endpoint, enforce TLS hostname validation, and disable insecure redirects.
- Bind refresh tokens to the exact client identity, consented scopes, and resources; never share across tenants.
- When the AS supports sender-constrained mTLS/DPoP tokens, preserve the exact sender key/proof identity.
- Use CAS/versioning, explicit leader/lease ownership, bounded timeouts, and conditional invalidation.
- If a refresh response omits a new refresh token, retain or handle the old token per IdP contract.
- Refresh-token revocation, logout, or password reset may require user reauthorization—do not retry infinitely.
- Token-family replay detection may revoke the family; log sanitized `auth_error=refresh_reuse_suspected`, never token values.
- Cache invalidation/pubsub events carry **key aliases/versions**, never access or refresh tokens.
- Backups and observability dumps containing ciphertexts and KMS metadata also require governance.
- Test rotation against local fixtures and approved sandbox IdPs; never use production user credentials.

### 29.1. Decision Flow on invalid_grant

```mermaid
flowchart TD
    A["Refresh POST returns invalid_grant"] --> B["Reload token state/version"]
    B --> C{"Version advanced from attempted V?"}
    C -->|Yes| D["Never delete newer state; validate it"]
    C -->|No| E{"Another owner still active?"}
    E -->|Yes| F["Wait boundedly and reload; do not replay Rv"]
    E -->|No| G["Treat refresh as invalid/revoked; reauthorize per policy"]
    D --> H["Can API access with new token?" ]
    H -->|Yes| I["Continue"]
    H -->|No| G
```

An IdP may revoke the entire token family immediately upon detecting replay, so even if the DB version advanced, the new token may be rejected. Therefore, **version advancement alone does not guarantee the new session is valid**; wait boundedly, verify with the resource server/IdP per contract, and be ready to reauthorize.

## 30. Token Errors, Business Errors, and HTTP Statuses Are Three Namespaces

One logical operation can involve:

```text
Logical operation: read invoice 42
  Step A: OAuth acquisition /token (HTTP 200, token issued)
  Step B: resource GET /invoice/42 (HTTP 401 invalid_token)
  Step C: OAuth acquisition /token (HTTP 200, token renewed)
  Step D: resource GET /invoice/42 (HTTP 200, invoice returned)
Final business outcome: SUCCESS
Actual HTTP executions: 4 (2 token + 2 resource)
```

Never report this as **4 business operations** or **HTTP 401 from the token server**. If a token fetch times out before receiving an HTTP response, there is no token-endpoint status; if the resource server returns 401, that is not client-secret `invalid_client`.

| Error category | Origin/phase | Example | Action |
|---|---|---|---|
| `oauth.client_invalid` | Authorization server HTTP 401 | `invalid_client` | Fix secret/client auth |
| `oauth.scope_invalid` | Authorization server HTTP 400 | `invalid_scope` | Fix scopes |
| `oauth.refresh_invalid` | Authorization server HTTP 400 | `invalid_grant` | Rotation/revoke/re-authorize |
| `oauth.rate_limited` | Authorization server HTTP 429 | `Retry-After` | Bounded backoff |
| `oauth.unavailable` | Token endpoint timeout/503 | No response / 503 | SLO/bulkhead/circuit |
| `resource.token_invalid` | API HTTP 401 | Bearer `invalid_token` | Conditional renewal + once-only GET retry |
| `resource.scope_denied` | API HTTP 403 | `insufficient_scope` | No blind refresh |
| `resource.rate_limited` | API HTTP 429 | `Retry-After` | Business retry policy |
| `resource.unavailable` | API HTTP 503 | Server overload | Bounded eligible retry |
| `resource.unknown_outcome` | POST after body send | Read timeout | Reconcile/idempotency |
| `client.local_capacity` | Pool acquire/executor | No HTTP response | Backpressure, not OAuth refresh |
| `client.tls_failure` | Handshake | Wrong SAN/CA | Fix TLS, never trust-all |

### 30.1. Spring Exception Wrappers Must Not Erase the Phase

Spring `RestClient` may throw `ResourceAccessException` for DNS/connect/read errors, `HttpClientErrorException.Unauthorized` for 401 via `retrieve()`, or client-specific wrappers. `WebClient` throws `WebClientRequestException` and `WebClientResponseException`. Classify by HTTP response presence, typed cause, and server identity. Never sweep every exception into `refreshToken()` inside `catch(Exception)`.

## 31. Observability and SLOs: Token Acquisition Is Not a Business Request

Suggested application-defined metrics:

| Signal | Unit and scope | Low-cardinality tags |
|---|---|---|
| `integration.operation.total` | One final business outcome | `partner`, `operation`, `outcome` |
| `integration.operation.duration` | End-to-end user-visible | `partner`, `operation` |
| `oauth.token.acquisition.total` | Real token POST attempts | `registration` alias, `grant`, `outcome` |
| `oauth.token.acquisition.duration` | Token HTTP latency | `registration` alias, `outcome` |
| `oauth.token.cache.hit` | Cached usable token returned | `registration` alias |
| `oauth.token.singleflight.joined` | Callers joined an in-flight fetch | `registration` alias |
| `oauth.token.singleflight.started` | First caller actually sent token fetch | `registration` alias |
| `oauth.token.invalidation.total` | Actual version-conditional invalidations | `reason` enum |
| `oauth.refresh.rotation.conflict` | CAS/version/`invalid_grant` race | `credential` class alias |
| `oauth.token.http.429` | Rate limit from IdP | `IdP` alias |
| `resource.http.attempts` | Actual resource sends | `partner`, `operation`, `status` class |
| `resource.http.retry.total` | Extra eligible sends | `operation`, `reason` enum |
| `resource.http.401.invalid_token` | Bearer challenge outcomes | `partner` |
| `integration.secret.leak.prevented` | Policy blocked untrusted target | `policy` alias |

**Never** place raw access tokens, refresh tokens, client secrets, user IDs, tenant IDs, full URL queries, or `Exception.getMessage()` in Prometheus labels. To trace a specific business transaction, put trace/correlation IDs in access-controlled logs/traces with retention, never in time-series labels.

### 31.1. Three Indicators for Controlling Thundering Herds

- `acquisitions_per_expiry_cycle`: with 50 concurrent callers on one key in one JVM, target **1 successful token request** per normal cycle.
- `oauth.token.singleflight.joined / started`: a high join ratio during bursts confirms expected coalescing.
- Token-endpoint 429/503 and pending acquisition p99: if elevated, inspect key/pod counts, retries, and rate limits.

**Never** set a global target like "at most 1 token request every 5 minutes across 100 pods" without distributed coordination; always state the exact scope of each invariant.

### 31.2. Tracing a 401 Recovery

```text
trace: business readInvoice
  operation span: readInvoice
    oauth acquire: cache hit (g7)
    resource HTTP GET: 401 invalid_token
    oauth invalidation: applied g7
    oauth acquire: token endpoint POST 200 (g8)
    resource HTTP GET: 200
  final: success
```

Spans may include `token_generation` only if it leaks no session/PII/cardinality (e.g., as an internal event/log); never log token contents, full `Authorization` headers, or refresh bodies. Keep HTTP statuses on token POSTs separate from resource GETs; DNS/connect timeouts before a response must never be tagged as fake HTTP 500/503.

## 32. Designing a Local Integration Harness: Two MockWebServers and a Mutable Clock

To test real OAuth flows without hitting a real IdP or partner:

```text
JUnit 5 test process
 ├─ authServer = MockWebServer on 127.0.0.1:randomPort
 │    /oauth2/token
 │    scripted replies, request counter, optional latch
 ├─ resourceServer = MockWebServer on 127.0.0.1:randomPort
 │    /v1/invoices/42
 │    scripted 200/401/403/429, request counter
 ├─ TokenCoordinator = per-key in-memory state
 │    injected MutableClock and fake Fetcher or real HTTP fetcher
 └─ PartnerInvoiceGateway = JDK HttpClient / Spring RestClient
      approved resource URL = resourceServer.url("/").toString()
```

Separate:
- **Unit tests:** fake `Fetcher` `CompletionStage` + injected `Clock`, deterministic single-flight/expiry/cancellation.
- **Integration tests:** real local HTTP token server + resource server, checking bytes/headers/status/attempt counts and timeouts.
- **Distributed tests:** multiple instances sharing DB/KMS mocks/lease service, rotating refresh IdP stub; controlled scheduling/crashes/partitions.
- **Security tests:** local HTTPS with valid/invalid cert SANs, redirects to origin B, secret leakage guards.

### 32.1. Two Test HTTP Origins Are Intentional

If you point one `MockWebServer` at both `/oauth2/token` and resource paths, it becomes hard to prove credentials stay within **separate trust boundaries**. Use two listeners and verify headers:
- The token server must receive client authentication (dummy Basic) and `grant_type`.
- The resource server receives only `Bearer`, **never** client secrets or refresh tokens.
- If the resource server redirects to an unapproved third listener, that third listener receives **0 requests** or strictly zero protected credentials per policy.

### 32.2. No Public DNS or External Network Needed

Unit and integration tests run on loopback with ephemeral ports and deterministic clocks/latches. Never modify global `/etc/hosts`, JVM DNS caches, or real OAuth servers. HTTPS tests must trust a test CA/cert with matching SANs; **never use trust-all**. All test values are fake.

## 33. Test 1 — 50 Callers Awaiting One Token Fetch in One JVM

Goal of the most critical verification:

> When the cache for **one key** expires and 50 callers need a token simultaneously, **the token endpoint is called only once in the JVM**, as long as the initial fetch is in flight and the coordinator does not fail.

### 33.1. Fake Fetcher Holding an Incomplete Token Reply

```java
@Test
void concurrentCallersJoinOneInFlightAcquisition()
        throws Exception {

    Instant initialTime =
        Instant.parse("2026-01-01T00:00:00Z");
    Clock clock = Clock.fixed(
        initialTime, ZoneOffset.UTC);

    AtomicInteger fetches = new AtomicInteger();
    CompletableFuture<
        SingleFlightTokenCoordinator.TokenReply> tokenReply =
            new CompletableFuture<>();

    SingleFlightTokenCoordinator tokens =
        new SingleFlightTokenCoordinator(
            key -> {
                fetches.incrementAndGet();
                return tokenReply;
            },
            clock,
            Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner",
        "service:billing",
        "partner-invoice-api",
        "invoice.read",
        "tenant-A");

    ExecutorService workers =
        Executors.newFixedThreadPool(16);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch arrived = new CountDownLatch(50);

    try {
        List<Future<CompletionStage<
            SingleFlightTokenCoordinator.Lease>>> calls =
            new ArrayList<>();

        for (int i = 0; i < 50; i++) {
            calls.add(workers.submit(() -> {
                start.await();
                CompletionStage<
                    SingleFlightTokenCoordinator.Lease> stage =
                    tokens.acquire(key);
                arrived.countDown();
                return stage;
            }));
        }

        start.countDown();
        assertTrue(arrived.await(4, TimeUnit.SECONDS));
        assertEquals(1, fetches.get());

        tokenReply.complete(
            new SingleFlightTokenCoordinator.TokenReply(
                "FAKE_ACCESS_A",
                initialTime.plusSeconds(300)));

        for (var call : calls) {
            var acquired =
                call.get(2, TimeUnit.SECONDS)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);
            assertEquals(1L, acquired.generation());
        }

        assertEquals(1, fetches.get());
    } finally {
        start.countDown();
        workers.shutdownNow();
    }
}
```

Imports from JUnit 5, `java.time`, `java.util`, and `java.util.concurrent`; `SingleFlightTokenCoordinator` was defined in section 18. This is a pure logic test **requiring no network**; the proof is `fetches==1`, independent of machine speed or `sleep(500ms)`. If 50 tasks fail to arrive in time, the test deadline fails clearly without hanging.

### 33.2. Scaling 50 to 500 in Tests Does Not Prove Production Handles 500

This only proves coordination. 500 concurrent callers still consume memory, thread pools/schedulers, overall deadlines, and wait queues. Run separate load tests to bound worker counts and HTTP operations. Never increase max concurrent callers recklessly just because the token endpoint sees one POST.

### 33.3. Testing Concurrent Distinct Keys

Create keys `A` and `B`, two pending fake replies, and 20 callers per key. Assert:
- `fetches(A)==1`, `fetches(B)==1`.
- Token response A does not complete B.
- Invalidating A leaves B untouched.
- Auth/tenant boundaries between A and B hold.
- Keys are never raw arbitrary user input or unbounded cache entries.

## 34. Test 2 — Cache Hit, Expiry Boundary, and Proactive Renewal

Use an advanceable fake `Clock`:

```java
final class MutableClock extends Clock {
    private final AtomicReference<Instant> now;
    MutableClock(Instant initial) {
        this.now = new AtomicReference<>(initial);
    }
    void advance(Duration amount) {
        now.updateAndGet(t -> t.plus(amount));
    }
    @Override public ZoneId getZone() {
        return ZoneOffset.UTC;
    }
    @Override public Clock withZone(ZoneId zone) {
        if (!ZoneOffset.UTC.equals(zone)) {
            throw new UnsupportedOperationException(
                "Test clock only supports UTC");
        }
        return this;
    }
    @Override public Instant instant() {
        return now.get();
    }
}
```

Test sequence:

```java
@Test
void reusableTokenRenewsOnlyInsideSafetyWindow() {
    MutableClock time = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));
    AtomicInteger calls = new AtomicInteger();

    SingleFlightTokenCoordinator tokens =
        new SingleFlightTokenCoordinator(
            key -> {
                int n = calls.incrementAndGet();
                var reply =
                    new SingleFlightTokenCoordinator.TokenReply(
                        "FAKE_TOKEN_" + n,
                        time.instant().plusSeconds(300));
                return CompletableFuture.completedFuture(reply);
            },
            time,
            Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "service:billing",
        "invoice-api", "invoice.read", "tenant-A");

    var first = tokens.acquire(key)
        .toCompletableFuture().join();

    time.advance(Duration.ofSeconds(269));
    var reused = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(1, calls.get());
    assertEquals(first.generation(), reused.generation());

    time.advance(Duration.ofSeconds(1));
    var renewed = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(2, calls.get());
    assertTrue(renewed.generation() > first.generation());
}
```

The boundary is `expiresAt.isAfter(now.plus(skew))`, so right when 30 s remain on TTL, the token is no longer reused and renewal begins. No `Thread.sleep(270s)` needed. Also test that a 10 s token lifetime with 30 s skew is rejected per lab policy, avoiding infinite acquisition loops if an IdP unexpectedly returns a tiny TTL.

### 34.1. What If Token Fetch Fails Right Before Expiry?

Is the cached token still usable inside the safety window? In this **coordinator sample**, once a token enters the safety window, `acquire` starts a new fetch; if it fails, callers receive the error rather than **falling back to the old token** even with a few seconds left. This fail-closed choice avoids sending near-expired tokens over the wire; production can apply a stale-while-revalidate policy **only within the actual valid lifetime** if security/IdP contracts permit and deadlines allow, but never use an expired token.

## 35. Test 3 — One Caller Cancelling Does Not Cancel the Shared Fetch

A common concurrency bug is returning **the exact shared `CompletableFuture`** to all callers. Caller A times out and calls `cancel(true)` on the root future, failing Caller B as well even though B has a longer deadline.

### 35.1. Testing Independent Dependent Stages

```java
@Test
void oneCallerCancellationDoesNotCancelSharedFetch() {
    var reply = new CompletableFuture<
        SingleFlightTokenCoordinator.TokenReply>();

    var tokens = new SingleFlightTokenCoordinator(
        key -> reply,
        Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC),
        Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    CompletableFuture<SingleFlightTokenCoordinator.Lease> a =
        tokens.acquire(key).toCompletableFuture();

    CompletableFuture<SingleFlightTokenCoordinator.Lease> b =
        tokens.acquire(key).toCompletableFuture();

    assertTrue(a.cancel(true));
    assertFalse(reply.isCancelled());

    reply.complete(
        new SingleFlightTokenCoordinator.TokenReply(
            "FAKE_B",
            Instant.parse("2026-01-01T00:05:00Z")));

    assertEquals(1L, b.join().generation());
}
```

**Do not** assume all cancellation cases are solved: the underlying HTTP fetch still needs its own timeout/abort when the **owner decides** (app shutdown, global circuit, or no-waiters policy). If the token endpoint already received a rotating refresh request, cancelling locally does not guarantee the AS did not issue a new token—handle unknown outcomes per contract.

## 36. Test 4 — Late 401 Does Not Delete a Newer Token Generation

### 36.1. Testing Compare-and-Invalidate

```java
@Test
void stale401MustNotInvalidateNewGeneration() {
    MutableClock time = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));
    AtomicInteger tokenRequests = new AtomicInteger();

    var tokens = new SingleFlightTokenCoordinator(
        key -> {
            int n = tokenRequests.incrementAndGet();
            return CompletableFuture.completedFuture(
                new SingleFlightTokenCoordinator.TokenReply(
                    "FAKE_" + n,
                    time.instant().plusSeconds(300)));
        },
        time, Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    var old = tokens.acquire(key)
        .toCompletableFuture().join();

    time.advance(Duration.ofSeconds(270));
    var fresh = tokens.acquire(key)
        .toCompletableFuture().join();

    // Late 401 response from the older request arrives later.
    tokens.invalidateIfCurrent(key, old);

    var stillFresh = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(fresh.generation(),
        stillFresh.generation());
    assertEquals(2, tokenRequests.get());
}
```

With an unconditional `cache.clear()`, this test would observe `tokenRequests==3`—exposing the bug. In practice, a 401 for an early-revoked Bearer token may still demand refresh before expiry; test `invalidateIfCurrent(key, fresh)` followed by `acquire(key)` produces `g3` and **does not retain stale `g2`**.

### 36.2. End-to-End HTTP Test for invalid_token

Have the token stub return `FAKE_A` then `FAKE_B`; have the API stub return:
1. HTTP 401 `WWW-Authenticate: Bearer error="invalid_token"` when receiving `A`.
2. HTTP 200 when receiving `B`.

Assert **token endpoint count = 2**, **resource count = 2**, final API success, and both resource requests hit the **approved origin**. If the API returns 401 a second time, the gateway **must stop**; never hit the token endpoint a third time for the same operation. Test that a 401 lacking the expected Bearer challenge does not trigger auto-refresh per contract.

### 36.3. Subtle Race When 401 Arrives Before Cache Update

If a token refresh is already in flight while a request carrying the old token gets 401, `invalidateIfCurrent` may null out the old cache while `slot.flight` is still pending. Callers calling `acquire` must **join the existing flight** rather than launching a second flight. Test this by enforcing event ordering with `CompletableFuture`/latches rather than random sleeps.

## 37. Test 5 — 403 insufficient_scope Must Not Increase Token Fetches

An API stub returns:
```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice.read"
```

Expectations:
- Caller receives a terminal authorization error without self-escalating scopes.
- Token endpoint is **not** called again simply due to 403.
- Resource request count = 1 for this operation (unless a buggy retry policy runs, which tests must catch).
- Business outcome classifies as `forbidden/insufficient_scope`, not `oauth.token_expired`.
- Logs record only `error_type=resource_scope_denied`, no raw tokens/headers.
- Never switch to another scope/registration to "probe permissions" when unauthorized.

**Advanced case:** the resource API returns 401 without a Bearer challenge and an HTML login body from an SSO proxy. The client must classify origin/content-type/config rather than treating it as token expiry. This identifies wrong endpoints or gateway policies instead of hammering the token server.

## 38. Test 6 — Token Endpoint 429/503 and Recovery After a Failed Flight

Use a fake `Fetcher` that fails on the first call via `completeExceptionally`:

```java
@Test
void failedFlightCanRecoverOnLaterAcquire() {
    AtomicInteger attempts = new AtomicInteger();
    Instant now = Instant.parse("2026-01-01T00:00:00Z");

    var tokens = new SingleFlightTokenCoordinator(
        key -> {
            if (attempts.incrementAndGet() == 1) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException(
                        "Simulated IdP unavailable"));
            }
            return CompletableFuture.completedFuture(
                new SingleFlightTokenCoordinator.TokenReply(
                    "FAKE_SUCCESS",
                    now.plusSeconds(300)));
        },
        Clock.fixed(now, ZoneOffset.UTC),
        Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    assertThrows(CompletionException.class,
        () -> tokens.acquire(key)
            .toCompletableFuture().join());

    var fresh = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(2, attempts.get());
    assertEquals(1L, fresh.generation());
}
```

Here the failed flight is cleared so the next call recovers. **This is not a recommendation to retry immediately after 503 in production.** A token endpoint failing across 1,000 keys simultaneously can trigger a retry storm if every caller retries immediately; add backoff/jitter/bulkhead/`Retry-After`/circuit breakers and a bounded negative `retryNotBefore` policy. Never leave a rejected future cached forever or cache `null` as a valid token.

### 38.1. Testing 429 Retry-After

IdP returns 429 with `Retry-After`. If the remaining operation budget is less than the wait, fail boundedly. If sufficient, schedule one attempt per IdP policy while callers for the same key still coalesce—never let each caller spawn its own timer and fire separate HTTP requests. Verify:
- Exact token-endpoint request counts.
- No raw credentials in logs.
- Jitter never pushes past the business deadline.
- Cancelling all callers stops orphaned infinite requests per owner policy.
- A local CircuitBreaker does not discard cached tokens that are still usable.

### 38.2. Testing invalid_client / invalid_scope

Fake token endpoint returns 401 `{"error":"invalid_client"}` or 400 `{"error":"invalid_scope"}`. **Do not auto-retry**, do not clear tokens of other registrations, and never log bodies if secrets appear; alert the owner to fix credentials/scopes. When a client secret rotates, reload the approved secret per lifecycle instead of endlessly sending the stale password.

## 39. Test 7 — Refresh-Token Rotation Race Between Two Pods

A fake rotating IdP holds `currentRefreshToken="R7"`:
- First POST `R7` → issues `A8,R8`, invalidates `R7`.
- Second POST `R7` → returns `invalid_grant` and per **test fixture policy** may revoke the token family.

### 39.1. Scenario Without Cross-Pod Coordination (Expected Failure)

```text
t0 DB version 7, refresh R7
t1 Pod A reads V7/R7
t2 Pod B reads V7/R7
t3 A POST R7 → receives A8/R8
t4 B POST R7 → invalid_grant (possible reuse detection)
t5 A CAS writes V8/A8/R8
t6 B conditional delete WHERE version=7 → 0 rows
```

CAS **prevents deleting row V8**, **but does not stop the IdP from receiving `R7` twice**; if the IdP revokes the family, `A8/R8` in the DB may still be unusable. Tests must distinguish these two effects.

### 39.2. Scenario With a Serialized Refresh Owner

1. A acquires per-key distributed lease/fencing; B waits boundedly.
2. A reloads DB V7, sends exactly one POST `R7`, and atomically saves `V8/A8/R8`.
3. A releases the lease; B reloads V8 and uses `A8`.
4. **Assert IdP refresh count = 1**, DB version = 8, and B never sends `R7`.
5. Force A crash **before IdP POST**: B can take over after lease TTL.
6. Force A crash **after IdP accepted `R7`, before DB commit**: expect **unknown outcome**, follow fail-safe/re-authorize path; never claim `R7` can be safely retried.
7. Force network partition + lease expiry: document the possibility of duplicate POST despite fencing and server replay detection.
8. Test `invalid_grant` from an obsolete version does not delete a newer row.

### 39.3. IdP Grace/Rotation Semantics Vary by Product

Some IdPs offer a grace window for the same refresh token, some revoke the family immediately, and some replay the same refresh response within a grace period; never assume all behaviors from RFCs alone. Lab docs must specify the fake IdP's exact behavior, and production must follow the actual issuer contract. **Never** instruct disabling replay detection or keeping eternal refresh tokens to "avoid race bugs".

## 40. Test 8 — Protecting Secrets and Origins Under Redirects/SSRF

Spin up a third local server `evilSink` representing an unapproved origin:

```text
authServer      : /oauth2/token
resourceServer  : /v1/invoices/42
evilSink        : /collect
```

Assertions:

- Token server receives client authentication **only at `/token`**; resource server and `evilSink` never see `client_secret`/`Proxy-Authorization`.
- Resource server receives `Authorization: Bearer FAKE_A`; token server never sees a misplaced Bearer header.
- Resource server returns 302 `Location` pointing to `evilSink`; gateway **does not follow** or blocks by destination policy, so `evilSink` request count = 0.
- If same-origin redirects are allowed per contract, enforce bounded redirect counts and validate method/secret scope.
- Negative TLS test with wrong SAN/CA **FAILS**; never use trust-all to fake green tests.
- User-supplied `invoiceId` containing `../`, `?`, `#`, or encoded slashes is rejected/encoded and never becomes an arbitrary URL.
- Responses/exceptions/logs/traces never contain `FAKE_A`, `FAKE_REFRESH_R7`, client secrets, or raw `Authorization` headers (even in test logs).
- Token values never appear in `toString()` of caches/models; `Lease.toString()` must say `REDACTED`.
- Metrics record only `partner=invoice`/`grant=client_credentials`, never tokens, tenant IDs, or raw callback URLs.

### 40.1. Do Not Only Unit-Test Hostname Validation

Test actual HTTP client redirect and proxy behavior: a business-layer allowlist can be bypassed via absolute `uri(...)` calls or HTTP redirects. Combine an approved destination policy with network egress controls; token scopes/audiences alone will not protect secrets if the Bearer token is sent to an attacker-controlled HTTPS host.

### 40.2. Fake Credentials Should Still Be Redacted

In fixtures, `FAKE_A` is not a real secret, yet test frameworks often enable full HTTP wire logging by default. That builds dangerous habits when configs get copied to production. Test logging appenders/redactors to confirm `Authorization`, `Cookie`, `client_secret`, and refresh payloads are masked.

## 41. Mandatory Test Matrix: Behavior, HTTP Counts, and State

Every test must record **initial conditions**, **actual HTTP requests reaching stubs**, **token state/version**, and **final outcome**. Just calling `expectError()` without checking the phase is insufficient.

| Test ID | Condition | Observable expectation |
|---|---|---|
| CC-01 | Empty cache, first GET | Token POST=1, API GET=1, final 200 |
| CC-02 | Subsequent GET while token valid | Token POST unchanged, API GET +1 |
| CC-03 | Clock reaches `expiry - skew - 1s` | Cache hit, token POST unchanged |
| CC-04 | Clock reaches `expiry - skew` | One new token request, generation increments |
| CC-05 | 50 callers same key, stalled token response | Exactly one in-flight token POST per JVM |
| CC-06 | 50 callers same key, token response completes | All observe same token generation |
| CC-07 | Two distinct registration/tenant keys | Separate token acquisitions; no leakage |
| CC-08 | Token `expires_in` shorter than skew | Reject short-lived token; no busy loop |
| CC-09 | Token response missing `token_type` | Schema violation, not cached |
| CC-10 | Token response wrong `token_type` | Reject unsupported token type |
| CC-11 | `access_token` missing/blank | Fail, never call resource API |
| CC-12 | `expires_in` malformed/negative | Fail, not cached |
| CC-13 | One caller cancels during shared fetch | Other callers still complete |
| CC-14 | Token fetch fails once then recovers | Flight cleared, later eligible acquisition succeeds |
| CC-15 | Token endpoint 429 + `Retry-After` | Bounded wait, no storm |
| CC-16 | Token endpoint 503 repeatedly | Circuit/budget and fail closed |
| CC-17 | Token endpoint `invalid_client` | Fail-fast; no repeat auth attempts |
| CC-18 | Token endpoint `invalid_scope` | Fail-fast; configuration error |
| CC-19 | Token endpoint timeout before response | Typed token transport error, no fake 503 |
| CC-20 | Resource API 401 Bearer `invalid_token` | Conditional invalidation, max 1 GET retry |
| CC-21 | Second resource GET also 401 | Terminal auth failure, no recursion |
| CC-22 | 401 arrives from old generation | Does not invalidate newer cached token |
| CC-23 | 401 without expected Bearer challenge | No blind renewal |
| CC-24 | Resource API 403 `insufficient_scope` | No token reacquisition |
| CC-25 | Resource API 429 | Business retry policy independent from OAuth |
| CC-26 | Resource API 503 | Eligible bounded retry only |
| CC-27 | Resource POST unknown outcome | No automatic duplicate write |
| CC-28 | Invalid `invoiceId` path traversal | Reject before HTTP send |
| CC-29 | Redirect to unapproved origin | Blocked; no bearer/token secret leaked |
| CC-30 | Wrong TLS SAN/CA at API | TLS failure, no HTTP response |
| CC-31 | Wrong TLS SAN/CA at IdP | Acquisition fails securely |
| CC-32 | Resource API returns 200 bad JSON | Business decode/validation error |
| CC-33 | GET success with missing required field | Typed schema failure; not silent 200 |
| CC-34 | Cached token for tenant A used by tenant B | Test must fail if leaked |
| CC-35 | Client registration scopes differ | Keys isolated; correct access rights |
| CC-36 | Token acquisition shared among 1000 distinct keys | Global rate limiter/bulkhead prevents storm |
| CC-37 | 50 requests cancel in backoff | No unbounded delayed sends |
| CC-38 | No active subscriber to reactive `Mono` | No HTTP token/resource fetch |
| CC-39 | Two subscriptions to cold resource flow | Request counts reflect subscriptions |
| CC-40 | WebFlux handler accidentally calls `block()` | NonBlocking test fails before release |
| ROT-01 | One refresh R7 → R8 | Atomically store access/refresh pair version 8 |
| ROT-02 | Two pods read R7 without lock | Reproduction of duplicate refresh + `invalid_grant` |
| ROT-03 | Version 7 stale delete after version 8 write | CAS prevents deletion of version 8 |
| ROT-04 | Two pods serialized by key | Exactly one refresh POST under normal conditions |
| ROT-05 | Winner crashes before token POST | Bounded takeover may reacquire |
| ROT-06 | Winner crashes after IdP rotation before DB commit | Unknown outcome; fail-safe/reauthorize |
| ROT-07 | Lease expires during outstanding network POST | Fencing protects DB but cannot prevent IdP duplicate |
| ROT-08 | IdP detects reused refresh token | Family may revoke; do not retry old R7 |
| ROT-09 | Refresh response omits new refresh token | Retain/handle old according to IdP contract |
| ROT-10 | KMS decrypt/DB CAS fails | No plaintext logs or state corruption |
| OPS-01 | Logs/traces include a fake token marker | Redaction test detects leak |
| OPS-02 | Metrics tenant/token value included in labels | Static/dynamic tag audit fails |
| OPS-03 | Changed host via absolute URI | Egress guard denies before send |
| OPS-04 | Auth token issued to wrong audience | Client doesn't send to unrelated API |
| OPS-05 | Client secret rotated | Authorized client lifecycle responds per policy |
| OPS-06 | TLS/proxy change breaks IdP | Correct phase classification/runbook |
| OPS-07 | 20 GET callers under token endpoint outage | Bounded waiting and p99 |
| OPS-08 | Huge token response body | Bounded decoder rejects without OOM |
| OPS-09 | Application shutdown during acquisition | Graceful bounded cleanup |
| OPS-10 | Client credentials across 10 pods | Document max 10 local flights; rate limit permits |

### 41.1. Measure Test Counts at the Exact Origin

Two separate HTTP counters:
- `authServer.getRequestCount()` = **actual** token-endpoint HTTP requests.
- `resourceServer.getRequestCount()` = **actual** API requests.

One logical operation may generate one or two resource requests on 401 `invalid_token`; token fetches can run independently. Never assert `totalHttpRequests == businessOperations` unless the contract strictly enforces it. Creating an `OAuth2AuthorizeRequest` or `Mono` does not guarantee a network send; requests run only when actually executed/subscribed.

### 41.2. Race Tests Must Enforce Controlled Ordering

Use `CountDownLatch`, `CompletableFuture`, `CyclicBarrier` matching worker counts, mutable clocks, and scripted HTTP stubs. Avoid:
- `Thread.sleep(200)` hoping 50 requests overlap simultaneously.
- A 50-party barrier on a 16-thread executor (deadlock).
- Asserting `pending==0` a microsecond after cancel (network cleanup is async).
- Unbounded tests that hang CI.
- Global static fake token state not reset between tests.
- Calling a production IdP/partner to provoke duplicate refreshes.

## 42. Organizing the Practice Lab by Assessable Milestones

### 42.1. Milestone M1 — Standard OAuth Client

**Input:** `partner` registration, fake token endpoint returning 200 `expires_in=300`.

**Requirements:** configure Spring OAuth2 client registration + manager or custom JDK fetcher; call the proper HTTPS token endpoint with the exact grant/body/client auth and send Bearer only to the API.

**PASS evidence:** two local servers log requests; token server receives fake Basic auth, resource server receives Bearer; 1 token POST + 1 API GET; zero credentials leaked in URLs/logs.

**Common mistakes:** resource server receives client secret; HTTP GET includes `?access_token`; wrong grant used; new `HttpClient` created per request.

### 42.2. Milestone M2 — Cache, Expiry, and Scopes

**Input:** same key called twice; fake clock advanced near expiry; second key for tenant B.

**Requirements:** reuse while valid, renew ahead of expiry, isolate token keys, and validate response fields.

**PASS evidence:** request count = 1 before boundary, = 2 at `expiry - skew`; tenant B never receives A's token; negative TTL/blank tokens fail.

**Common mistakes:** caching tokens solely by hostname, serving expired tokens, record `toString` leaking tokens, failing to validate `expires_in`.

### 42.3. Milestone M3 — 50 Concurrent Callers / One JVM

**Input:** `CountDownLatch` releasing 50 callers, fetcher returning a pending `CompletableFuture`.

**Requirements:** per-key single-flight, all callers join, one caller cancelling does not abort the flight, failed flights clear properly.

**PASS evidence:** fetch count = 1 before completion; all non-cancelled callers share the same generation; after a first failure a later request recovers; two distinct keys run independently.

**Common mistakes:** network call inside `synchronized`; one company-wide lock; returning the shared root future to cancellable callers; caching failed futures forever.

### 42.4. Milestone M4 — 401 / 403 and Properly Scoped Retries

**Input:** resource API scripted to return 401 Bearer `invalid_token` then 200, followed by 403 `insufficient_scope`.

**Requirements:** invalidate-if-generation, exactly-one GET replay, no infinite 401 loop; 403 never triggers refresh.

**PASS evidence:** 401→200 yields token POST = 2, resource GET = 2; stale 401 does not delete newer token; 403 keeps token count unchanged; second 401 terminates cleanly.

**Common mistakes:** unconditional cache clear, retrying all 4xx, rotating tokens on 403, adding backoff retries in both interceptor and gateway.

### 42.5. Milestone M5 — Resilience and Security

**Input:** token endpoint 429, 503, timeout; resource redirect to unapproved host; wrong TLS cert.

**Requirements:** per-origin timeouts/deadlines, bounded retry budgets, log redaction, allowlist + egress, TLS verification, no blind retries of side-effecting POSTs.

**PASS evidence:** typed error categories, exact token/resource request counts, zero token leaks to resource endpoint/`evilSink`, bounded latency, tests fail closed on wrong CA/SAN.

**Common mistakes:** trust-all, unlimited retries, oversized response buffering, fake HTTP 503 for connect failures, leaked `Authorization` headers.

### 42.6. Milestone M6 — Distributed Refresh Rotation (Advanced)

**Input:** DB row `V7/R7`, 2 pods, fake rotating IdP, controlled winner/loser scheduling.

**Requirements:** lease/fencing/CAS, atomic save of access+refresh pair, losers reload version, `invalid_grant` does not delete newer version; documented unknown-outcome path.

**PASS evidence:** under normal serialization, exactly one refresh POST and state V8; under crash-after-IdP-rotation, **fail-safe/reauthorize** without reporting false success; replay detection stays active.

**Common mistakes:** Redis lock TTL shorter than refresh HTTP timeout, blind DB updates, delete-on-any-`invalid_grant`, retrying `R7` after an unknown outcome.

### 42.7. Milestone M7 — Observability, Operations Docs, and Rollback

**Input:** 100-operation test batch mixing healthy, 401, 429, 503, and slow token endpoint responses.

**Requirements:** dashboard separating operations vs. token acquisitions vs. API sends, low-cardinality tags, runbook, sandbox/no-secret safeguards.

**PASS evidence:** reports exact business successes, cache hits, joined flights, actual token POSTs, resource retries, p95/p99, auth errors, and safe recovery; documented rollout flag/config rollback.

## 43. Suggested Grading Rubric (100 Points)

| Group | Points | Must prove |
|---|---:|---|
| Accurate OAuth flow/grant, client auth, and trust boundaries | 15 | `client_credentials` acquisition, Bearer API, no misuse of `refresh_token` |
| Spring/JDK integration + safe HTTP configuration | 10 | Real backend, fixed origins, TLS/timeouts, bean lifecycle |
| Cache key/expiry/skew/validation | 15 | No stale tokens, no cross-tenant/scope reuse |
| Per-key single-flight + cancellation/failure races | 20 | 50 callers → one fetch, failed flights recover, independent caller cancel |
| 401 `invalid_token` vs. 403 `insufficient_scope` | 10 | Generation-safe invalidation, max one GET retry, no blind 403 refresh |
| Resilience/deadlines/no unsafe POST retries | 10 | Budgets/backoff/idempotency/no storms |
| Automated tests and evidence | 10 | Local two-server counts, clock/latches, negative tests |
| Security/observability/runbook | 10 | No secret leaks, origin validation, metrics, and rollback |
| **Total** | **100** | |

**Advanced Milestone M6** is graded as a separate bonus/extension when the class focuses on machine-to-machine: +15 bonus points or substituting the current concurrency module per instructor policy. Never penalize learners because `client_credentials` lacks a refresh token—that is protocol-correct. If the course covers user-delegated OAuth, instructors can shift weight to M6 while specifying the issuer contract.

### 43.1. Mandatory Security PASS Threshold

Regardless of total score, mark the submission **not passing** if it:
- Leaks client secrets, refresh tokens, or `Authorization` to another origin.
- Disables TLS hostname verification or trust chains on production paths.
- Reuses another tenant's or user's token.
- Retries POST causing duplicate side effects or uncontrolled refresh-token reuse.
- Writes raw tokens to logs, metrics, or query strings.
- Blindly refreshes/reauthorizes on 403 `insufficient_scope`.

### 43.2. High-Value Academic Bonus Items

- Per-key token broker with backpressure and cross-tenant fairness.
- Distributed lease fencing + crash/partition injection with documented limits.
- Sender-constrained access tokens (mTLS/DPoP) per IdP contract.
- Virtual-clock tests with deterministic scheduling.
- OpenTelemetry traces separating token acquisition vs. resource attempts without secret leaks.
- Fault injection measuring p99 under 429/503 and network partitions.
- Explicit threat model / ADR comparing custom token cache vs. framework manager.

## 44. Common Anti-Patterns in Token Coordination

1. **Every request POSTs the token endpoint.** Causes thundering herds and 429s.
2. **Assuming `client_credentials` always gets a refresh token.** RFC 6749 recommends against it.
3. **Calling `refresh_token` grant without a refresh token.** Wrong flow.
4. **Using password grant for easy testing.** Violates OAuth security best current practice.
5. **Putting access tokens in query strings.** Leaks via logs and referrers.
6. **Sending `client_secret` to the resource server.** Violates trust boundaries.
7. **Storing refresh tokens in browser `localStorage`.** Exfiltration risk.
8. **Using plaintext HTTP outside controlled local tests.** Bearer credentials can be sniffed.
9. **Disabling hostname verification for production tests.** Masks security regressions.
10. **Equating `client_id` with an access token.** Distinct credential types.
11. **Treating any `token_type` as Bearer.** Must validate explicitly.
12. **Skipping numeric/positive checks on `expires_in`.** Risks corrupt caching.
13. **Waiting until exact expiration before renewing.** Clock/network skew causes 401s.
14. **Skew longer than token lifetime unhandled.** Triggers fetch loops.
15. **Decoding unverified JWT `exp` on the client for authorization.** Never replaces IdP/resource validation.
16. **Assuming every access token is a JWT.** Opaque tokens are valid and common.
17. **Caching tokens only by host.** Ignores scopes, audiences, tenants, and client identities.
18. **Caching tokens by raw untrusted user keys.** Cross-tenant abuse and unbounded growth.
19. **Using one global lock across all registrations.** One slow IdP stalls all others.
20. **Holding `synchronized` across HTTP token fetches.** Long lock contention, deadlocks, high latency.
21. **Assuming `ConcurrentHashMap` alone gives single-flight.** Thread-safe maps still allow duplicate network calls under broken check-then-act logic.
22. **Returning the shared root `CompletableFuture`.** One caller's cancel breaks everyone.
23. **Caching failed futures permanently.** System fails to recover.
24. **Retrying token endpoints infinitely right after 503.** Amplifies outages.
25. **Not rate-limiting total token keys.** Per-key single-flight does not protect against 1,000 keys.
26. **Treating `RestClient` `baseUrl` as a security allowlist.** Absolute URIs bypass it.
27. **Auto-following 302 to another origin with Bearer.** Token leakage.
28. **Logging `Authorization` headers in HTTP debug logs.** Credential exposure.
29. **Using default `toString()` on a record holding `accessToken`.** Leaks tokens into logs.
30. **Assuming every 401 means an expired token.** Could be a login gateway, wrong origin, or config error.
31. **Refreshing repeatedly on 403 `insufficient_scope`.** Does not grant permissions.
32. **Confusing token-endpoint 401 with resource-server Bearer 401.** Different identities and fixes.
33. **Retrying token-endpoint `invalid_client` until overloaded.** Fix the secret/client auth.
34. **Assuming refresh `invalid_grant` always means user password change.** Could be rotation race or revocation.
35. **Not counting token POST requests.** Hides thundering herds.
36. **Calling `cache.clear()` when a stale 401 arrives.** Deletes the newer token generation.
37. **Sharing JWT scopes/audiences across unrelated APIs.** Scope/issuer/resource binding matters.
38. **Enabling an auth interceptor while also attaching Bearer manually.** Conflicting dual owners.
39. **Assuming Spring `AuthorizedClientManager` is always distributed single-flight.** Never assume; verify and design explicitly.
40. **Assuming multiple pods refreshing rotating tokens is safe via DB CAS alone.** The IdP already received the duplicate.
41. **Assuming a Redis lock guarantees exactly-once remote refresh.** Network partitions still cause unknown outcomes.
42. **Assuming lease expiry cancels the old HTTP request at the AS.** It does not.
43. **Assuming fencing tokens block duplicate POSTs at the IdP.** They only prevent stale DB writes.
44. **Persisting the new access token first and the refresh token later.** A crash leaves inconsistent state.
45. **Retrying `R7` after family reuse detection.** Can trigger further revocation.
46. **Force-overwriting when CAS `rows_updated=0`.** Stale writer clobbers newer state.
47. **Letting `invalid_grant` from V7 delete V8.** Requires conditional invalidation.
48. **Assuming `R7` is still usable after a refresh timeout.** Unknown outcome.
49. **Assuming a timed-out future means the remote POST never committed.** False.
50. **Treating "re-login" as the default fix for machine-to-machine `client_credentials`.** No user login is involved.
51. **Creating a new manager/`HttpClient` per request.** Loses reuse and spikes sockets/tokens.
52. **Using WebFlux `block()` to fetch tokens.** Blocks the event loop.
53. **Manual `subscribe()` followed immediately by reading `AtomicReference`.** Race condition.
54. **Assuming a cold `Flux` runs the token request only once across two subscriptions.** Depends on caching/manager behavior.
55. **Putting tokens into Prometheus labels for debugging.** Security leak and cardinality explosion.
56. **Using HTTP attempts as the business SLO denominator.** One operation can span multiple sends.
57. **Recording resource 401 as token-endpoint 500.** Wrong origin and status.
58. **Assuming HTTP 200 from `/token` guarantees the right audience.** Resource server may reject it later.
59. **Claiming mocking `send()` tests TLS/redirects.** No real network is exercised.
60. **Using `Thread.sleep` to enforce race order in tests.** Flaky.
61. **Cancelling one waiter cancels the shared group token fetch.** Must not be the default.
62. **Refreshing only after local clock expiry without skew.** Sends stale tokens near the boundary.
63. **Testing with only one tenant.** Misses isolation bugs.
64. **Assuming retrying 401 on POST is always safe.** Unknown outcome / idempotency risk.
65. **Firing all retries simultaneously once `Retry-After` elapses on 429.** Needs jitter and rate limiting.
66. **Omitting timeouts on the OAuth token HTTP client.** Pending callers hang indefinitely.
67. **Requesting every possible scope to avoid permission errors.** Violates least privilege.
68. **Skipping AS issuer/trust verification because tokens are opaque.** Still requires trusting the right AS and TLS.
69. **Requiring distributed Redis for all token caches.** Unnecessary complexity for many `client_credentials` setups.
70. **Declaring completion when one request returns 200.** Requires concurrency, failure, and security evidence.

## 45. Checklist for Promoting to a Secure Integration Environment

### 45.1. OAuth Registration and Protocol

- [ ] Confirm whether the grant is `client_credentials` or user-delegated `authorization_code`; never mix them.
- [ ] `client_credentials` does not request or expect `refresh_token`.
- [ ] Authorized client credentials come from a secret manager, never hardcoded.
- [ ] Token URI, issuer, and resource URI are approved HTTPS origins.
- [ ] Token requests use proper form encoding and `client_secret_basic` / `private_key_jwt` / mTLS.
- [ ] Scopes follow least privilege, with accurate resource/audience restrictions.
- [ ] Token response `token_type`, `access_token`, and `expires_in` are validated.
- [ ] Token response size is bounded, and `Cache-Control: no-store` is understood properly.
- [ ] Expired/revoked tokens are never reused outside policy.
- [ ] Never parse raw JWT claims from opaque tokens or bypass resource-server validation.
- [ ] User-delegated flows use auth code + PKCE and allowlisted redirect URIs.
- [ ] Refresh tokens, if present, are bound to client/scope/resource and stored securely.
- [ ] Password grant and implicit flow are absent from new applications.

### 45.2. Coordination, Concurrency, and Storage

- [ ] Token cache key reflects registration/principal/audience/scopes/tenant.
- [ ] Token cache isolation across users/tenants/credential profiles is tested.
- [ ] `expiresAt > now + safetyWindow` is enforced with leeway proportional to token TTL.
- [ ] Injected `Clock` tests verify expiry boundaries; NTP/skew assumptions are documented.
- [ ] Local in-flight coalescing issues at most one HTTP token POST per key in the JVM.
- [ ] Cancelling one waiter never cancels the shared fetch for other callers.
- [ ] Flights clear after success/failure; failed futures are never cached permanently.
- [ ] Key count/eviction is bounded, or registrations are a controlled finite set.
- [ ] Global/per-registration rate limiter/bulkhead protects the token endpoint.
- [ ] Backoff/jitter/deadlines govern IdP transient 429/503 responses.
- [ ] 401 invalidates only the exact generation that was rejected.
- [ ] Spring manager caching behavior is tested under concurrency; atomicity is never assumed.
- [ ] With multiple pods, invariant scope is explicitly documented.
- [ ] With rotating refresh tokens, a serialized refresh owner + CAS/versioning are in place.
- [ ] Distributed lock TTL, fencing, and partition/unknown-outcome limits are reviewed.
- [ ] Access+refresh token pairs persist atomically and encrypted at rest.
- [ ] `invalid_grant` from stale versions uses conditional invalidation.
- [ ] A reauthorization/recovery path exists if a refresh-token family is revoked.

### 45.3. HTTP Client and Retry Policy

- [ ] Resource gateway constructs only relative paths under approved base URLs.
- [ ] Egress/SSRF policies cannot be bypassed by absolute URIs or redirects.
- [ ] No automatic cross-origin Bearer forwarding.
- [ ] TLS CA/SAN verified; zero trust-all configs.
- [ ] mTLS/DPoP, if used, binds the exact sender key/cert.
- [ ] Token HTTP client and resource HTTP client maintain separate timeouts/pools/budgets per dependency.
- [ ] Per-phase lease/connect/read/overall deadlines are tested.
- [ ] Resource GET 401 `invalid_token` has bounded one-time recovery per contract.
- [ ] Resource 403 `insufficient_scope` does not trigger blind refreshes.
- [ ] Token-endpoint `invalid_client`/`invalid_scope` fail fast.
- [ ] Token-endpoint `invalid_grant` never blindly retries rotating refresh tokens.
- [ ] Apache/Resilience4j/Spring/proxy retries are never multiplied unintentionally.
- [ ] Business POST side effects have idempotency/reconciliation/unknown-outcome policies.
- [ ] HTTP 429 `Retry-After` is respected within remaining deadlines.
- [ ] Response bodies are consumed/closed and bounded.
- [ ] WebClient reactive code never calls `block()` or blocking JDBC on the event loop.
- [ ] OAuth authorized client manager / `RestClient` / `WebClient` have clear lifecycle owners.
- [ ] Never instantiate a new `HttpClient`/manager/provider per inbound request.

### 45.4. Test Suite, CI, and Operations

- [ ] Local stubs include separate auth/resource origins plus a third `evilSink`.
- [ ] 50 concurrent callers on the same key → exactly one token fetch/JVM.
- [ ] Token reuse and expiry/skew boundary tests exist.
- [ ] Two concurrent tenant keys never share tokens or cross-invalidate on 401.
- [ ] Late 401 for `g7` arriving after `g8` is cached does not delete `g8`.
- [ ] Second 401 terminates cleanly; zero infinite loops.
- [ ] 403 `insufficient_scope` emits zero extra token POSTs.
- [ ] One caller cancelling preserves the flight for remaining callers.
- [ ] Failed acquisition does not leave a permanently broken cache.
- [ ] Token HTTP 429/503/timeouts have bounded budgets and typed errors.
- [ ] HTTPS wrong CA/SAN tests fail deterministically.
- [ ] Cross-origin redirects leak zero tokens.
- [ ] Token values are redacted in logs, traces, and `toString`.
- [ ] Mock tests record auth/resource request counts and identities.
- [ ] Refresh-token rotation tests cover 2 pod owners, CAS, and lease/partition/crash scenarios.
- [ ] CI tests never call production IdPs/partners or use real secrets.
- [ ] Low-cardinality metrics separate business SLOs from HTTP attempts.
- [ ] Thread/resource cleanup after cancellation/timeout is verified.
- [ ] On-call runbook and rollback/re-authorization owners are clear.
- [ ] Spring Security schema/API/version compatibility is locked via BOM.
- [ ] Security review approved any custom token cache used instead of the framework manager.
- [ ] Regression tests are added whenever incidents are resolved.

## 46. Runbook: Mass OAuth Token Acquisition Failures in Production

```mermaid
flowchart TD
    A["Alert: resource API 401 / token endpoint 429 / p99 high"] --> B["Identify token grant and actual client backend"]
    B --> C{"Failure from AS /token or resource API?"}
    C -->|Auth server| D{"HTTP status / typed exception?"}
    C -->|Resource| E{"401 invalid_token vs 403 insufficient_scope?"}
    D -->|invalid_client or invalid_scope| F["Config/credential/scopes: fail-fast"]
    D -->|429/503/timeout| G["Bound retries, rate limit, check token cache/flight"]
    D -->|invalid_grant| H["Check refresh version, IdP rotation/replay"]
    E -->|401 invalid_token| I["Check expiry/generation, conditional invalidate"]
    E -->|403 insufficient_scope| J["Fix authorization contract; no blind refresh"]
    G --> K["Count token HTTP sends per key/pod"]
    H --> L["Reload version; avoid stale delete; reauthorize if required"]
    I --> M["At most one eligible GET retry"]
    F --> N["Canary remediation and verify"]
    J --> N
    K --> N
    L --> N
    M --> N
    N --> O["Business success, p99, token counts, security checks"]
```

### 46.1. First 15 Minutes: Evidence-First Triage Flow

| Exercise milestone | Owner | Action | Evidence |
|---|---|---|---|
| 0–3 min | Incident lead | Assess business impact; pause risky writes if needed | Failed operations / duplicate risk |
| 3–5 min | OAuth owner | Identify grant/registration/client identity/scopes | Approved metadata, redacted config |
| 5–7 min | HTTP owner | Separate AS vs. RS vs. proxy errors; count requests | Token POST QPS, resource statuses |
| 7–9 min | Runtime owner | Inspect cache hits, joined flights, per-pod/pending requests | Singleflight started/joined, 429 |
| 9–11 min | Security owner | Check TLS/auth/redirect/rotation replay, zero log leaks | Failed SAN/IdP audit, no raw tokens |
| 11–13 min | Integration lead | Canary mitigation: bound requests, fix cache/version | Lower tokens/s, p99 recovery |
| 13–15 min | Incident lead | Verify business outcomes and reconcile side effects | Stable success/SLO, zero double writes |

This 15-minute window is **strictly a coordination drill**, not a promise that incidents resolve in 15 minutes. If credential leakage or refresh-token replay is suspected, prioritize containment, revocation/rotation, and IdP/security coordination over returning 200 quickly.

### 46.2. Questions On-Call Must Answer

1. Is the failure at the authorization server, resource server, proxy, or local HTTP pool?
2. Is there an actual **HTTP response**, or a pre-response connect/lease/timeout failure?
3. How many times is the token endpoint called per expiry cycle/key/pod?
4. Did any recent release change principal/registration/scopes/audience/clock skew?
5. How many token keys and pods are refreshing concurrently?
6. Is a newer token being deleted by a stale 401 or stale `invalid_grant`?
7. Are rotating refresh tokens and IdP reuse detection enabled?
8. At which layers is HTTP 429/503 retry amplification occurring?
9. Have side-effecting POSTs been sent with unknown outcomes?
10. Are credentials/tokens leaking through loggers, proxies, redirects, or metrics?
11. Can code roll back safely without losing or corrupting refresh-token state?
12. After the fix, is there evidence of accurate **auth requests, resource requests, and business outcomes**?

### 46.3. Two Frequently Confused Root Causes

**Overloaded token endpoint:** `/token` QPS jumps 50×, while the API may barely be reached. Fix: coalescing/rate limits/expiry handling, check IdP rate limits—never increase request retries.

**Resource server rejecting scopes:** API returns 403 while the token endpoint still issues valid tokens; fix authorization policies/consent/scopes—do not refresh repeatedly. Lumping both into `oauth_error` misdirects on-call remediation.

### 46.4. Rolling Back Without Deleting Newer Rotating Tokens

If rolling back an application from version 8 to version 7, the database may already hold **refresh token `R8`**, while older code assumes version 7 schema/serialization. Before rolling back, verify a **backward-compatible token store schema**, KMS keys, rotation state, and leader leases. Never roll back code by restoring a DB snapshot containing revoked `R7`, since the IdP already issued `R8` and refresh capability would be lost.

## 47. Extension Scenarios for Learners

### 47.1. Scenario A — IdP Issues Tokens That Live Only 15 Seconds

A cache with `skew=30s` rejects every token. Design token-lifetime inspection, automatically choose bounded leeway scaled to TTL or fail explicitly per policy, and prove no acquisition loop forms. Also guard downstream calls if the lifetime is too short for the resource request duration.

### 47.2. Scenario B — API Returns 401 Without WWW-Authenticate

A reverse proxy returns an HTML 401 login page rather than a Bearer resource-server challenge. Inspect `Content-Type`/server identity, disabled redirects, and expected challenges; never wipe the token cache or send tokens to the login origin.

### 47.3. Scenario C — Newly Acquired Token Immediately Gets 403

`invoice.read` was not granted by the IdP even though client config requested it. Distinguish:
- `scope` returned in the token response.
- Scope required by the resource API.
- Authorization policies / resource indicators / audience.
- Principal/tenant consent.
- User vs. client credentials.
Never swap `tenant` or scopes arbitrarily to hunt for broader permissions.

### 47.4. Scenario D — Token Response Succeeds, Then Server Closes Socket

Client sends `grant_type=refresh_token` `R7`; the AS issues `R8`, but the TCP response drops. Describe the **unknown outcome**, avoid automatic `R7` retries, simulate an AS with replay detection in tests, and document recovery/reauthorization. Note the limits of distributed locks/fencing under network partitions.

### 47.5. Scenario E — 10 Pods Share an Expiring client_credentials Token

Each pod's local single-flight works, yet the IdP receives ~10 nearly simultaneous POSTs. Compare:
- Accepting 10 POSTs with jitter and proactive renewal.
- Shared rate limiter/bulkhead aligned to IdP quota.
- Distributed token broker with encrypted storage.
- Token-service outage blast radius and availability tradeoffs.
Avoid knee-jerk answers like "every app must use Redis".

### 47.6. Scenario F — Spring RestClient Uses User Principal in Background Jobs

The app configures `client_credentials`, yet `OAuth2ClientHttpRequestInterceptor` defaults to reading `SecurityContext`. In background jobs, the principal is empty or varies by worker thread, fragmenting tokens or failing. Use `RequestAttributePrincipalResolver` + an explicit fixed technical principal, or call the service manager `authorize` directly; test with and without a servlet context.

### 47.7. Scenario G — Retries Multiplying Across Libraries

Spring Retry `maxAttempts=3`, HTTP client library retries 1 additional request, gateway mesh retries 2 additional hops. Compute the theoretical worst-case number of sends when all layers are eligible, then design a single-owner retry budget. Avoid blindly multiplying when policies exclude different statuses/methods; verify actual wire counts with tests.

### 47.8. Scenario H — JWT/Opaque and Sender-Constrained Tokens

The IdP switches from opaque Bearer to a JWT with strict `aud`; unrelated resource APIs must reject it. Later, the IdP mandates DPoP/mTLS sender-constrained tokens. Explain why copying a token value without its proof/key fails, and why tests must verify exact TLS client-cert / DPoP proof binding rather than skipping validation.

## 48. Self-Check Questions with Guiding Answers

1. **In `client_credentials`, is there always a refresh token?** No; normally acquire a new access token via the same grant; RFC 6749 `4.4.3` recommends against issuing refresh tokens.
2. **Who may receive `client_secret`?** Only the trusted authorization server token endpoint per the client authentication contract.
3. **What does the resource server receive?** Access tokens per Bearer/sender-constrained contract, never refresh tokens.
4. **What is the expiry safety window for?** Avoids sending tokens right on the edge of expiry due to network/clock skew.
5. **What should the cache key contain?** Registration/credential identity, principal, audience/resource, scopes, and tenant when contexts differ.
6. **Why not cache solely by host?** One host can serve multiple scopes, tenants, and clients.
7. **What does single-flight solve?** Multiple callers for the same key wait on a single network token fetch.
8. **Does single-flight within one JVM stop 10 pods from fetching concurrently?** No.
9. **When is distributed coordination needed?** When quotas or rotating refresh-token semantics demand it, weighed against cost and risk.
10. **How do you prevent one caller cancelling from affecting others?** Return dependent per-caller futures, never the raw shared future.
11. **Should a failed flight stay cached forever?** No; clear it and regulate retries via a separate policy.
12. **Why doesn't an old 401 delete a new token?** Generation comparisons / CAS prevent stale invalidation.
13. **What should happen on 401 Bearer `invalid_token`?** Conditional invalidation, plus at most 1 eligible GET retry per contract.
14. **Should 403 `insufficient_scope` refresh repeatedly?** No; missing permissions are a contract issue.
15. **What does 401 from the token endpoint mean?** Usually invalid client auth per OAuth error specs; distinguish from resource 401.
16. **How is token-endpoint 429 handled?** Rate limit/backoff/`Retry-After` within deadline.
17. **Token-endpoint `invalid_client`?** Fail fast, check secret/registration.
18. **Refresh-token `invalid_grant`?** May be expired/revoked/replayed; check version and issuer policy.
19. **What is refresh-token rotation?** AS issues `R8`, invalidates `R7`, with replay detection.
20. **Does DB CAS prevent two `R7` POSTs?** No; it only prevents stale DB writes.
21. **Does a distributed lease guarantee exactly-once refresh under partitions?** Not strictly; in-flight network requests can still take effect.
22. **What does a fencing token protect?** Prevents a stale lease owner from overwriting state after a newer owner.
23. **What conditions must a CAS delete on `invalid_grant` check?** Credential key and observed version/generation.
24. **When a refresh response is lost after AS commit?** Unknown outcome; safe recovery/reauthorization, never blind `R7` retry.
25. **Where should refresh tokens be stored?** Encrypted server-side store with strict access controls/KMS/retention.
26. **What must be validated in token-endpoint responses?** `token_type` Bearer, `access_token`, `expires_in`, per actual contract.
27. **Is every access token a JWT?** No; opaque tokens are common.
28. **Should raw access tokens be logged?** No.
29. **Can raw tokens be Prometheus labels?** No—secret leak and cardinality risk.
30. **Can Bearer tokens go in query strings?** Avoid; use the `Authorization` header.
31. **Which Spring manager fits background jobs?** `AuthorizedClientServiceOAuth2AuthorizedClientManager`.
32. **Does the default servlet manager require `HttpServletRequest`?** It is designed for request contexts; background jobs use the service manager.
33. **Does Spring's manager guarantee distributed single-flight?** Not by default; test and design explicitly if required.
34. **Does `RestClient` OAuth interceptor automatically retry 401 business requests?** Do not assume so; test exact behavior.
35. **Can WebFlux call `.block()` for tokens?** Never on the event loop.
36. **Does an unsubscribed reactive `Mono` send a token POST?** Not by default.
37. **What can an unauthorized redirect do?** Forward Bearer tokens to an unapproved origin if policy is weak.
38. **Is `baseUrl` a security allowlist?** No; absolute URIs or redirects can bypass it.
39. **After revocation, will a token always stay valid until expiry?** No; the resource server can reject it early.
40. **If a resource call returns 200 after a retry, how many sends occurred?** Potentially 2 resource requests plus separate token requests.
41. **How does API 503 differ from AS 503?** Different origins, phases, and retry policies.
42. **Does a pool acquire timeout have an HTTP status?** Not necessarily; usually pre-response.
43. **Does a POST read timeout after sending body prove the server didn't commit?** No—unknown outcome.
44. **Can you auto-retry refresh `R7` after a timeout?** Dangerous with rotation and replay detection.
45. **Does authorization code grant need PKCE?** Yes, per current security best practices.
46. **What protects refresh tokens for public clients?** Sender constraints or rotation per RFC 9700.
47. **How do OAuth scopes differ from audience?** Scopes represent permissions; audience/resource identifies which API may accept the token.
48. **What does token generation enable testing?** Stale 401 invalidation and fresh token issuance.
49. **In the 50-caller test, what is the right token POST count?** 1 per JVM/key/in-flight cycle.
50. **When is this exercise complete?** When concurrency, error, security, and operational evidence all pass—not merely HTTP 200.

## 49. Official Documentation and Reference Standards

### 49.1. OAuth 2.0 / Bearer / Refresh-Token Security

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization grants, `client_credentials` (`4.4`), token responses (`5.1`), refresh token grant (`6`), `invalid_grant`, and `invalid_client`. Notably `4.4.3` states the authorization server **SHOULD NOT** include a refresh token with client credentials. https://www.rfc-editor.org/rfc/rfc6749
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `invalid_token`/`insufficient_scope`, and HTTP status expectations. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security (January 2025):** PKCE, access token audience restrictions, confidential/public clients, refresh-token rotation/sender constraints, replay detection, and credential protection. https://www.rfc-editor.org/rfc/rfc9700
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/sessions and lifecycle on logout/security events. https://www.rfc-editor.org/rfc/rfc7009
- **RFC 7662 — OAuth 2.0 Token Introspection:** resource server checking opaque token state when using introspection. https://www.rfc-editor.org/rfc/rfc7662
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery/`token_endpoint` configuration and issuer metadata. https://www.rfc-editor.org/rfc/rfc8414
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`/`code_challenge` for authorization code grants. https://www.rfc-editor.org/rfc/rfc7636
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token resource targeting/audience concerns. https://www.rfc-editor.org/rfc/rfc8707
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens with client certificates. https://www.rfc-editor.org/rfc/rfc8705
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and token sender binding. https://www.rfc-editor.org/rfc/rfc9449
- **RFC 9110 — HTTP Semantics:** 401/403/429/503, `Retry-After`, safe/idempotent methods, and redirects. https://www.rfc-editor.org/rfc/rfc9110

### 49.2. Spring Security OAuth2 Client on Servlet and Reactive

- **Spring Security 6.5 — OAuth2 Client Core:** `ClientRegistration`, `OAuth2AuthorizedClientManager`, `AuthorizedClientServiceOAuth2AuthorizedClientManager` for services/background jobs, auth success/failure handlers. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/core.html
- **Spring Security 6.5 — Authorized Client Features:** `RestClient` `OAuth2ClientHttpRequestInterceptor`, registration/principal attributes, resource-server failure handling, servlet `WebClient` OAuth2 filters. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorized-clients.html
- **Spring Security 6.5 — OAuth2 Client Authorization Grants:** client credentials and refresh token providers. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorization-grants.html
- **Spring Security — AuthorizedClientServiceOAuth2AuthorizedClientManager Javadoc:** service tier without `HttpServletRequest` and persistence hooks. https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/oauth2/client/AuthorizedClientServiceOAuth2AuthorizedClientManager.html
- **Spring Security — OAuth2ClientHttpRequestInterceptor Javadoc:** interceptor, principal resolver, registration resolver, and failure handlers. https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/client/OAuth2ClientHttpRequestInterceptor.html
- **Spring Security — Reactive Authorized Clients:** `ReactiveOAuth2AuthorizedClientManager` and `ServerOAuth2AuthorizedClientExchangeFilterFunction`, noting reactive `Authentication` context. https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html
- **Spring Framework — REST Clients:** `RestClient`/`HttpClient` request factory, URI templates, status/exception handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP composition, retrieve/error handling, filters. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html

### 49.3. Java, Testing, Concurrency, and Operational Security

- **Java 17 — HttpClient:** `sendAsync`, response handlers, connection management, timeouts, redirects. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java 17 — HttpRequest.Builder:** `timeout`, URI, headers, and request body publishers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java 17 — CompletableFuture:** `thenCompose`, `whenComplete`, `cancel`, dependent stage semantics. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **Java 17 — Clock:** injected time source for deterministic expiry tests. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html
- **Java 17 — ConcurrentHashMap:** per-key state with concurrency control. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- **OkHttp — MockWebServer:** local authorization/resource HTTP fixtures and `RecordedRequest` request counts. https://square.github.io/okhttp/
- **WireMock — Stubbing and Verification:** programmable response statuses and delays. https://wiremock.org/docs/stubbing/
- **JUnit 5 User Guide:** `@Test`, lifecycle, assertions, timeouts. https://junit.org/junit5/docs/current/user-guide/
- **Project Reactor — Testing:** `StepVerifier`, `VirtualTimeScheduler`/deterministic publisher tests. https://projectreactor.io/docs/core/release/reference/testing.html
- **Micrometer — Metrics Concepts:** low-cardinality counters/timers/gauges. https://docs.micrometer.io/micrometer/reference/concepts.html
- **OpenTelemetry — HTTP Semantic Conventions:** HTTP client spans, `error.type`, no `http.response.status_code` before an HTTP response. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OWASP — OAuth 2.0 Cheat Sheet:** client/token security considerations. https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** destination allowlist, DNS rebinding, proxy/redirect safety. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** protecting access tokens, refresh tokens, and secrets in logs. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

**How to use these sources:** RFCs are standards/BCPs; Spring Javadocs are contracts for the **actual library version**. `RestClient` interceptor features may not exist in Spring Security 6.2/6.3; inspect your BOM and test actual beans/registrations. For any IdP, refresh-token rotation/grace periods, token lifetimes, rate limits, and sender-constrained tokens always require the **specific provider's contract**, never inferred from snippets in this lesson.

## 50. Summary: Proper Token Renewal Requires Boundaries, Versions, and Concurrency Evidence

The exercise is complete when the learner proves the entire chain below:

```mermaid
flowchart LR
    A["Choose correct OAuth grant"] --> B["Acquire via trusted token endpoint"]
    B --> C["Validate, cache by correct identity"]
    C --> D["Single-flight on expiry/401"]
    D --> E["Attach token to approved API origin"]
    E --> F{"HTTP result?"}
    F -->|2xx| G["Decode + business validation"]
    F -->|401 invalid_token| H["Invalidate current generation only"]
    H --> I["Acquire once; replay eligible call at most once"]
    I --> G
    F -->|403 insufficient_scope| J["Fail authorization; no blind renewal"]
    F -->|429/5xx| K["Bounded retry/backoff by operation policy"]
    G --> L["Metrics + SLO + resource cleanup"]
    J --> L
    K --> L
```

**Six principles to remember:**

1. **Right grant.** With `client_credentials`, when an access token expires, normally request a new one with the same grant; use `refresh_token` only when genuinely issued and permitted.
2. **Right trust boundaries.** Client secrets and refresh tokens belong strictly on the authorization side; resource APIs receive Bearer/sender-constrained access tokens; never forward credentials cross-origin.
3. **Right cache keys and expiry.** Share tokens only among callers matching registration/principal/scopes/audience/tenant, using a sensible safety window and never exposing raw secrets in logs.
4. **Right single-flight and invalidation.** Concurrent callers on the same key coalesce into one token POST per JVM; one caller cancelling never aborts the shared fetch; stale 401s never delete newer token generations.
5. **Right semantics under refresh rotation.** Two pods using `R7` concurrently can trigger replay detection. CAS protects DB writes but cannot recall in-flight HTTP POSTs; apply bounded distributed coordination and recovery/reauthorization for unknown outcomes.
6. **Right testing and operations.** Count token POSTs, resource HTTP sends, and business outcomes separately; test 50 concurrent callers, expiry, 401/403, 429/503, TLS, redirects, cancellation, and rotation with **local fixtures**, monitor SLOs/latency, and maintain runbooks and rollback plans.

**Key message:** An API returning HTTP 200 does not prove reliable OAuth 2.0 integration. Real quality lies in **tokens with the right permissions and destination, zero thundering-herd refreshes, never wiping newer state on stale responses, never dangerously replaying rotating refresh tokens, zero credential leaks, and bounded recovery when networks or IdPs misbehave**. Only when every invariant is backed by test and telemetry evidence does this exercise meet its goal.
