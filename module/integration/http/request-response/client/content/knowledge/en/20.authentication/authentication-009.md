# Separating Accounts, Scopes, and Tokens per Provider

An integration service connecting simultaneously to a CRM, a payment gateway, and a notification platform typically holds multiple external accounts. Each account has its own `client_id`, secret, access permissions, and tokens. If the HTTP client mistakenly picks the token of CRM account A to call CRM B, or attaches a CRM token to a payment API request, the system may return `401`/`403`, read the wrong customer's data, or worse—**expose credentials to an unauthorized destination**.

The **Authentication** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module covers designing reliable HTTP clients: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, and testing abnormal network conditions. This lesson focuses on **separating accounts, scopes, and tokens per provider** and per account/tenant so every API call always uses the right identity, right permissions, and right target.

> **Principle:** A token is not a “global Authorization string” used wherever an HTTP call happens. A token is an access grant scoped to **issuer/authorization server, client, account or subject, audience/resource, scope, lifetime, and binding policy**. Select that context before acquiring the token and keep it consistent across both requests and retries.

The examples below use OAuth 2.0 `client_credentials` for service-to-service calls, Spring Security OAuth2 Client, and `RestClient`/`WebClient`. Providers may use API keys, HMAC, mTLS, or custom OAuth schemes; **no standard makes two providers' tokens automatically interchangeable**. `*.example` URLs, accounts, and secret variables are illustrative only.

## 1. Why a Shared `ACCESS_TOKEN` Variable Is Dangerous

Consider an integration gateway serving two internal tenants:

- Tenant `t-42` connects to CRM account `crm-acme`.
- Tenant `t-88` connects to CRM account `crm-beta`.
- The system also connects to payment platform `ledger-main`, using a different authentication provider.
- The CRM API defines `contacts.read` and `contacts.write`; the payment API defines `invoices.read` and `invoices.write`.

A flawed implementation looks like:

```java
// Wrong: a global token carries neither provider nor account identity.
static volatile String accessToken;

void updateTokenFromProvider(String newlyIssuedToken) {
    accessToken = newlyIssuedToken;
}

void callExternalApi(RestClient client) {
    client.get()
            .uri("/v1/contacts")
            .header("Authorization", "Bearer " + accessToken)
            .retrieve()
            .toBodilessEntity();
}
```

This code may appear to work when testing one provider and one account, then fail under concurrency:

1. Thread A acquires a token for CRM `crm-acme`.
2. Thread B overwrites the variable with CRM `crm-beta`'s token.
3. Thread A attaches B's token to a request targeting account A.
4. If the provider authorizes solely from the token, the request may access the wrong account's data or be rejected.
5. If the client uses a global HTTP interceptor attaching that token, the CRM token can even be sent to the payment host.

Switching to `AtomicReference<String>` or adding more synchronization locks does not fix this: **missing identity keys** are the root cause. Select the provider/account/operation first, then acquire the token for that exact context.

## 2. Separating Security Concepts

| Concept | Meaning | Example | Never equate with |
| --- | --- | --- | --- |
| Provider | External API/integration vendor | CRM A, Ledger B | A provider does not imply a single account |
| Authorization server / issuer | Component issuing tokens and asserting its identity | `https://auth.crm.example` | Not necessarily the same host as the API |
| Resource server / audience | API receiving and validating tokens | `https://api.crm.example` | A token for resource server X does not work for Y by default |
| External account / workspace | Customer account at the provider | `crm-acme`, `crm-beta` | Not the same as the internal tenant ID |
| Internal tenant | Owner of the integration inside your app | `t-42`, `t-88` | Must have a controlled mapping to external accounts |
| OAuth client registration | Config of client ID, credential, grant type, token endpoint, and scopes | `crm-acme` | Not the access token itself |
| Principal/subject | Subject represented by the authorization | Service account or end user | `client_credentials` does not represent an end user |
| Scope | Permission/operation-type string defined by provider | `contacts.read` | Identical scope names across two providers may mean different things |
| Audience/resource | Target permitted to accept the token | CRM Contacts API | Not every hostname in an org shares one audience |
| Access token | Credential for accessing a resource server | Opaque string or JWT | Not an immutable credential or OIDC login token |
| Refresh token | Credential for obtaining new access tokens when supported by flow | Protected and stored separately | Never send to a resource server |
| ID token | Proof of user authentication under OpenID Connect | JWT whose audience is the OAuth client | Never use an ID token as a bearer API access token |

**Important:** OAuth client ID/secret authenticate the application to the authorization server. An access token proves access rights under the grant issued at that time; a token with `contacts.read` does not grant `contacts.write` and does not verify that the internal user is authorized to view that CRM account.

### Three control layers must all agree

1. **Who may request:** Is the internal tenant/user or job allowed to use that integration/account?
2. **Who the token is for, with what rights:** Which provider/issuer, OAuth client, subject, scope, and audience?
3. **Where it is sent:** Does the actual URI belong to the API host/resource permitted to receive that credential?

A call is valid only when **all three layers** agree. Having a cryptographically valid token is insufficient if the internal account is not authorized to use it.

## 3. Context-Routing Model Before Acquiring Tokens

```mermaid
flowchart TD
    A["Business request: tenant + operation"] --> B["Verify integration access permissions"]
    B --> C["Lookup registry: provider + externalAccount"]
    C --> D["Map operation -> required scopes"]
    D --> E["Select registration + issuer + audience"]
    E --> F["Token manager: scoped cache or new issuance"]
    F --> G["Select HTTP client with fixed origin"]
    G --> H["Attach bearer token only for permitted origin"]
    H --> I["Send request; classify status/transport error"]
    I --> J["Log safe metadata, never log token"]
```

An application data model can represent this boundary:

```java
enum Provider { CRM, LEDGER }

enum Operation {
    CRM_READ_CONTACTS,
    CRM_UPDATE_CONTACT,
    LEDGER_READ_INVOICES,
    LEDGER_CREATE_INVOICE
}

record IntegrationKey(
        String tenantId,
        Provider provider,
        String externalAccountId) {}

record ApprovedRoute(
        IntegrationKey integration,
        Operation operation,
        String registrationId,
        java.net.URI apiOrigin,
        String requiredScope,
        String expectedAudience) {}
```

`ApprovedRoute` **must come from a governed registry**, never built by concatenating user input into a URL or arbitrarily selecting a token registration. The app must verify the caller belongs to the right tenant, has access to the external account, and the operation is allowlisted for the provider.

Example registry table:

| Tenant | Provider | External account | Registration ID | Permitted operations |
| --- | --- | --- | --- | --- |
| `t-42` | CRM | `crm-acme` | `crm-acme` | Read contacts; update contacts |
| `t-88` | CRM | `crm-beta` | `crm-beta` | Read contacts only |
| `t-42` | Ledger | `ledger-main` | `ledger-main` | Read invoices; create invoices |

Never use mutable emails, display names, or company names as primary keys for external accounts. Prefer a **stable external account ID**, controlled mappings, connection/revocation history, and states like `ACTIVE`/`REVOKED`/`ROTATING`.

## 4. Scopes Belong to Each Provider, Not a Universal Catalog

Two providers using the string `read` do not grant equivalent permissions. Provider A may define `contacts.read`, provider B `crm.objects.contacts.read`, while provider C assigns permissions via service-account roles instead of OAuth scope strings.

| Internal operation | CRM A: required scope | Ledger B: required scope | Notes |
| --- | --- | --- | --- |
| Read contacts | `contacts.read` | Not applicable | Issue CRM token only |
| Update contact | `contacts.write` | Not applicable | Never use read-only token |
| Read invoices | Not applicable | `invoices.read` | Separate Ledger audience |
| Create invoice | Not applicable | `invoices.write` | Side-effecting; requires idempotency |
| Tenant admin | Not granted via above APIs | Not granted via above APIs | Separate into controlled operational credentials |

An API client authorized for `CRM_READ_CONTACTS` must not request `contacts.write` “just in case we need it later.” **Least privilege** limits blast radius if a token leaks or logic dispatches an unintended request.

### Distinguish requested, granted, and required scopes

- **Required scopes:** minimum permissions an operation needs, defined in your internal contract.
- **Requested scopes:** scopes passed to the authorization server when requesting a token.
- **Granted scopes:** scopes actually issued on the token by the server; never assume they equal requested scopes.
- **Provider roles/permissions:** access may also depend on service-account roles, tenant consent, and resource-level ACLs.

When a provider issues a token with fewer scopes than required, the client must not repeatedly call the write API and retry infinitely. Return an actionable authorization/missing-consent error; never **auto-expand** requested scopes from error messages without policy and approval.

Never parse scopes out of a JWT string and treat that as absolute truth. Tokens may be opaque, claims can vary, and the resource server enforces scope/audience. Clients use scope metadata to pick the right grant and spot misconfiguration; **they never replace server-side authorization checks**.

## 5. Access Tokens Must Be Scoped by Issuer, Audience, and Account

An access token can be a JWT or an opaque string. For JWTs, operators may encounter claims like:

```json
{
  "iss": "https://auth.crm.example",
  "sub": "service-account-701",
  "aud": ["https://api.crm.example"],
  "scope": "contacts.read",
  "exp": 1796904000,
  "iat": 1796900400,
  "client_id": "crm-app-acme",
  "tenant_id": "crm-acme"
}
```

This is an **unsigned illustrative JWT payload**, not a real token. Claims such as `tenant_id`, `scope`, and `client_id` depend on the profile/provider; not every JWT carries all of them, and many access tokens are opaque. Never declare a token “verified” merely because its payload Base64URL-decodes.

| Property | What must be verified? |
| --- | --- |
| `iss` | Did the configured authorization server for this provider issue the token? |
| `aud` | Is the token intended for the resource server/API being called? |
| `sub` | Does the service principal or user identity match the grant model? |
| `scope` or `scp` | Do permissions satisfy the operation per provider rules? |
| `exp`/`nbf` | Is the token valid across expected transit/call duration? |
| External account claim/header | Do the token and resource target belong to the same external account? |
| Client binding `cnf` if used | Is the token bound to the DPoP/mTLS key/certificate? |

RFC 9700 recommends restricting token power by **audience and resource/action**; RFC 8707 defines the `resource` parameter to designate where a token is meant to be used. When one authorization server serves multiple APIs, `scope=read` alone may not distinguish **which API** may receive the token.

Example of two tokens issued by the same issuer:

```text
Token T1: issuer=auth.vendor.example
          audience=https://contacts.vendor.example
          scopes=[contacts.read]

Token T2: issuer=auth.vendor.example
          audience=https://billing.vendor.example
          scopes=[invoices.read]
```

**Never attach T1 to a Billing request** just because its issuer matches T2. Some providers accept audience via `resource`, others via `audience` or proprietary config. Build the matching adapter rather than **sending unsupported server parameters and guessing**.

### Clients do not replace resource servers in validating tokens

On the resource server, JWT validation covers signature, issuer, audience, lifetime, and authorization policies. For opaque tokens, the resource server may introspect tokens per contract. On the HTTP client side, the primary job is **picking the right issued token and sending it only to valid destinations**; decoding JWTs client-side cannot prove full security compliance.


## 6. Choosing the Right Grant: Machine-to-Machine or User-Delegated?

Not all tokens follow the same issuance pattern. Before designing caching, know whether the HTTP client calls **as the service itself** or **on behalf of a user**.

| Scenario | Common OAuth grant | Must partition by |
| --- | --- | --- |
| Background CRM sync job | `client_credentials` | Provider, client registration/credential, account, and resource |
| User connects their own workspace | `authorization_code` (with PKCE where applicable) | Provider, external account, user/grant, scope, audience |
| Passing user rights to another API | Token exchange / on-behalf-of if supported by provider | Source subject, target audience, and delegated rights |
| Provider issues API key/HMAC | Not an OAuth2 grant | Provider, account, secret version, and signing policy |
| Client uses mTLS/private-key JWT | Specific client auth, possibly with `client_credentials` | Key/certificate, client identity, and provider |

With `client_credentials`, access tokens normally belong to an **application or service account**. Never assume a 1:1 mapping between token and external account: some providers grant one client credential access to multiple workspaces and require an account ID in the URL or header. Even then, **internal tenant → external account** authorization must still be checked before the request.

With `authorization_code`, refresh tokens belong to the user's grant and require separate management, revocation, and storage. Using one shared principal for all users causes user B to overwrite user A's authorized-client record.

### Access tokens differ from ID tokens and refresh tokens

OIDC `id_token` proves authentication to a relying party and is not accepted by APIs by default. Resource requests must use an `access_token` with the right scope/audience. `refresh_token` is used only at the token endpoint per grant—never sent directly to CRM/Billing APIs.

## 7. Spring Boot: Separate OAuth Client Registrations per External Account

Suppose two CRM accounts and one Ledger account use three independent client credential sets. With Spring Boot and `spring-boot-starter-oauth2-client`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          crm-acme:
            provider: crm-oauth
            client-id: ${CRM_ACME_CLIENT_ID}
            client-secret: ${CRM_ACME_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - contacts.read
              - contacts.write
          crm-beta:
            provider: crm-oauth
            client-id: ${CRM_BETA_CLIENT_ID}
            client-secret: ${CRM_BETA_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - contacts.read
          ledger-main:
            provider: ledger-oauth
            client-id: ${LEDGER_MAIN_CLIENT_ID}
            client-secret: ${LEDGER_MAIN_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - invoices.read
              - invoices.write
        provider:
          crm-oauth:
            token-uri: https://auth.crm.example/oauth2/token
          ledger-oauth:
            token-uri: https://auth.ledger.example/oauth2/token
```

The `${...}` syntax is a Spring placeholder for environment variables/secret injection (e.g., `CRM_ACME_CLIENT_SECRET`), **containing zero real secrets**. Never commit production credentials in YAML, container images, application logs, or test fixtures.

Key points:

- `crm-acme` and `crm-beta` use **two distinct registration IDs** despite sharing the `crm-oauth` authorization provider.
- `ledger-main` uses different credentials, token endpoint, and scopes from CRM.
- Configured scopes are **requested scopes**; the authorization server may reject or grant narrower permissions.
- Token URI is not the resource API origin: separately allowlist `https://api.crm.example` and `https://api.ledger.example`.
- A provider may require `client_secret_post`, private-key JWT, mTLS, resource indicators, or custom token parameters. Configure only after reading provider docs; never send credentials to unapproved endpoints.

If the system manages thousands of external accounts, back a custom `ClientRegistrationRepository` with a DB registry instead of thousands of YAML entries. Protect that registry strictly: tenants must never pick arbitrary token endpoints, issuers, or redirect URIs; encrypt secrets or reference a secrets manager; and partition rotation, revocation, and auditing by provider/account.

**Do not confuse per-account registration with needing one OAuth application per tenant on every provider.** A provider may use one shared OAuth app with separate per-user authorization grants, or one application credential managing multiple external accounts. Base your isolation model on the **actual authorization grant and contract** instead of blindly copying the `client_credentials` layout above.

## 8. Caching Tokens: Right Keys, Right Lifetimes, Right Eviction Scope

Caching tokens by scope name alone is wrong:

```java
// Anti-pattern: two providers/accounts sharing "read" mix up tokens.
Map<String, String> tokenCacheByScope = new ConcurrentHashMap<>();
String token = tokenCacheByScope.get("read");
```

Dimensions that must never bleed across:

| Dimension | Why it is required |
| --- | --- |
| Provider, issuer, environment | Dev/staging/prod and distinct authorization servers never share tokens |
| Client registration / credential identity | Two accounts or client IDs never substitute each other's tokens |
| Subject/grant owner | Delegated user A must never receive user B's authorized client |
| External account / tenant scope | Never send account A's token to account B |
| Requested scopes/permission policy | A read-only token lacks write privileges |
| Resource/audience | CRM tokens must never go to Billing APIs |
| Token binding/credential version | mTLS/DPoP keys and credential rotations change validity |
| Token expiration/clock skew | Expired or nearly expired tokens must be refreshed |

Representing the key in application code:

```java
record TokenContext(
        String environment,
        String providerId,
        String registrationId,
        String externalAccountId,
        String subjectId,
        java.util.Set<String> scopes,
        String audience,
        String credentialVersion) {

    TokenContext {
        scopes = java.util.Set.copyOf(scopes);
    }
}
```

Never log tokens, refresh tokens, or raw keys holding sensitive info. Cache-key dimensions may be encoded inside an immutable registration ID; you do not need to concatenate everything into a giant string if your system reliably governs that identity.

### Important note on `OAuth2AuthorizedClientService`

Spring Security stores authorized clients by **registration ID + principal name**. Therefore:

- If each registration fixes provider, credential, account, scope, and resource, a stable per-registration service principal works cleanly.
- If the same registration requests tokens with **different resources/scopes per request**, the default store does not distinguish those extra dimensions automatically. Split registrations or use a token manager/cache keyed by those dimensions.
- If the grant represents **end users**, the principal/grant key must stay distinct across users and authorization grants. Never share one generic principal across all users.

**Changing `principal` does not change the client ID/secret bound to a registration.** If accounts A and B have different credentials, two principals pointing to registration A cannot turn B's credentials into the right token.

### Expiry, clock skew, and refresh stampedes

- Rely on `expires_in`/expiration from the authorization server and synchronized clocks.
- Subtract an appropriate clock skew; never wait until the exact `exp` instant before requesting a new token.
- Apply single-flight/locking per **exact token context** when thousands of requests hit expiry simultaneously to avoid flooding the token endpoint.
- Credential rotation or account revocation must evict the associated authorized-client record.
- `client_credentials` grants normally **acquire a new access token** on expiry; do not assume a refresh token exists.
- Caches across replicas may be per-process or backed by secure shared storage; the choice depends on token endpoint load/SLA, revocation latency, and encryption policy.

## 9. Request Flow: Select Account First, Acquire Token Second

```mermaid
sequenceDiagram
    participant App as Integration Job
    participant R as Approved Registry
    participant T as OAuth Token Manager
    participant AS as CRM Authorization Server
    participant API as CRM API
    App->>R: tenant=t-42, operation=READ_CONTACTS
    R-->>App: account=crm-acme, registration=crm-acme
    App->>T: authorize crm-acme
    alt Valid access token cached for registration
        T-->>App: CRM token
    else Missing or needs renewal
        T->>AS: client_credentials + crm-acme secret
        AS-->>T: access_token, scope, expires_in
        T-->>App: CRM token
    end
    App->>API: GET /v1/contacts, Bearer CRM token
    API-->>App: 200 OK or status per contract
```

Tenant `t-88` must select registration `crm-beta`, never “whichever CRM token is handy.” Ledger must select `ledger-main`; never send CRM tokens to `auth.ledger.example` or `api.ledger.example`.

### Token acquisition needs its own failure budget

Token endpoints can return `invalid_client`, `invalid_scope`, `429`, or time out. Separate configuration/permission errors (never blindly retry) from transient errors (bounded retry within budget/deadline), avoiding infinite retries after a secret rotates. Never attach an existing resource access token to requests **fetching** a new token, and never log `client_secret`.

## 10. Spring Security: Managing `client_credentials` for Background Services

In a Servlet/service-tier app lacking `HttpServletRequest` (batch jobs, schedulers), use `AuthorizedClientServiceOAuth2AuthorizedClientManager` instead of web-request-based managers. Example assuming `ClientRegistrationRepository` and `OAuth2AuthorizedClientService` are configured:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
class MachineOAuthConfig {
    @Bean
    OAuth2AuthorizedClientManager machineClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {
        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClientService);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Select registration from an authorization-checked `ApprovedRoute`:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

final class MachineTokenProvider {
    private final OAuth2AuthorizedClientManager manager;

    MachineTokenProvider(OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    String tokenFor(ApprovedRoute route) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId(route.registrationId())
                .principal("service:" + route.registrationId())
                .build();

        OAuth2AuthorizedClient client = manager.authorize(request);
        if (client == null) {
            throw new IllegalStateException(
                    "Grant type is not supported for this registration");
        }
        return client.getAccessToken().getTokenValue();
    }
}
```

This assumes `route` came from an **allowlisted registry** beforehand, never accepting a user-supplied registration ID to mint arbitrary tokens. It handles only token retrieval; caller authn/authz, external account verification, and binding the token to the **right HTTP destination** happen in surrounding layers.

With `InMemoryOAuth2AuthorizedClientService`, caching is per process; independent replicas may fetch tokens concurrently on expiry. If sharing authorized-client storage, protect tokens with encryption at rest, least privilege, and tenant partitioning; never expose the token store like an ordinary value cache.


## 11. Spring RestClient: Attach Tokens Only for Permitted API Origins

Holding the right token is not enough: the HTTP client must send it to the **right resource server**, never to an arbitrary caller-supplied URL. For each integration, configure a `RestClient` bound to an allowlisted origin (or a factory enforcing strict host/scheme validation) and acquire tokens from `ApprovedRoute`.

Example sending GET with Spring `RestClient` and JDK HTTP transport:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

record ContactDto(String id, String name) {}

final class CrmContactsClient {
    private final RestClient http;
    private final MachineTokenProvider tokens;
    private final ApprovedRoute route;

    CrmContactsClient(MachineTokenProvider tokens, ApprovedRoute route) {
        if (route.integration().provider() != Provider.CRM
                || !route.apiOrigin().getScheme().equals("https")
                || !route.apiOrigin().getHost().equals("api.crm.example")) {
            throw new IllegalArgumentException("Unapproved CRM route");
        }
        this.tokens = tokens;
        this.route = route;

        HttpClient transport = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        this.http = RestClient.builder()
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .baseUrl(route.apiOrigin().toString())
                .build();
    }

    ContactDto getContact(String contactId) {
        // Build URI strictly from a fixed path template; never accept absolute URLs from callers.
        return http.get()
                .uri("/v1/contacts/{id}", contactId)
                .headers(headers ->
                        headers.setBearerAuth(tokens.tokenFor(route)))
                .retrieve()
                .body(ContactDto.class);
    }
}
```

This example enforces a **fixed HTTPS host** and disables automatic redirects on the JDK transport. It remains a technical skeleton: production must also verify normalized origins (scheme, host, port), consistency between token audience/resource and API route, tenant authorization, TLS policies, overall timeouts, credential rotation, and request lifecycles.

**Never let callers invoke `http.get().uri(userProvidedAbsoluteUrl)` using the same Bearer token.** An absolute URI bypasses `baseUrl`, sending the token to an unapproved host. Obtaining a token from a registry never proves every URI passed to `RestClient` is safe.

### Attach tokens by provider, not by global thread state

A request interceptor reading `ThreadLocal<AccessToken>` or `static String currentToken` is risky: async jobs, thread pools, and reactive publishers shift threads or reuse threads. Instead:

- Pick `ApprovedRoute` for the **logical operation**.
- Acquire the authorized client/token from a provider-specific manager/context.
- Attach the token on the **specific request** after validating the destination.
- Keep context unchanged across retries; if renewal is needed, swap only for a **token of the same identity**, never switching accounts or providers.
- Close/consume responses so connection pools reuse connections safely.

### Never forward incoming Authorization by default

A gateway receiving `Authorization: Bearer USER_TOKEN` on an internal API **must not** copy that header to a CRM provider. User tokens carry different issuers/audiences and may grant internal privileges; forwarding creates confused-deputy and credential-leakage risks. If delegated access is needed, use an on-behalf-of/token-exchange flow supported by both authorization servers with explicit target audience checks.

## 12. Spring WebClient: Isolating Token Context in Reactive Flows

In Spring WebFlux or reactive background services, use the `ReactiveOAuth2AuthorizedClientManager` suited to your runtime. Specifically, `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` is built to run outside `ServerWebExchange`, such as in scheduled jobs.

Configuration example for `client_credentials`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
class ReactiveMachineOAuthConfig {
    @Bean
    ReactiveOAuth2AuthorizedClientManager reactiveMachineManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        ReactiveOAuth2AuthorizedClientProvider provider =
                ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        var manager =
                new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Once the registry picks `crm-acme` and the HTTP client is locked to the CRM origin:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record CrmContact(String id, String name) {}

final class ReactiveCrmContactsClient {
    private final ReactiveOAuth2AuthorizedClientManager manager;
    private final WebClient crmWebClient;

    ReactiveCrmContactsClient(
            ReactiveOAuth2AuthorizedClientManager manager) {
        this.manager = manager;
        this.crmWebClient = WebClient.builder()
                .baseUrl("https://api.crm.example")
                .build();
    }

    Mono<CrmContact> readContact(String contactId) {
        OAuth2AuthorizeRequest authRequest = OAuth2AuthorizeRequest
                .withClientRegistrationId("crm-acme")
                .principal("service:crm-acme")
                .build();

        return manager.authorize(authRequest)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Unable to authorize CRM")))
                .flatMap(authorized -> crmWebClient.get()
                        .uri("/v1/contacts/{id}", contactId)
                        .headers(headers -> headers.setBearerAuth(
                                authorized.getAccessToken().getTokenValue()))
                        .retrieve()
                        .bodyToMono(CrmContact.class));
    }
}
```

This example **pins** account `crm-acme` for illustration; production must choose the registration dynamically from an authenticated, authorized `ApprovedRoute`, never hardcoding one account for all tenants. Reuse `WebClient`/`RestClient` instances and connection pools rather than building a new client per request; **separating authentication context does not require spawning new threads or connection pools per token**.

Never call `block()` on the Netty event loop while awaiting a token. If the token endpoint is slow, add per-dependency timeouts, bulkheads, and circuit breakers to the reactive pipeline. With WebClient filters like `ServerOAuth2AuthorizedClientExchangeFilterFunction`, always specify the registration ID and authorized client for the **exact request** rather than implicitly applying the current user's default authorized client to arbitrary outbound URLs.

## 13. Distinguishing Authentication Errors from Insufficient Permissions

| HTTP/status | Likely cause | Handling |
| --- | --- | --- |
| Token endpoint `invalid_client` | Wrong client ID/secret, uncoordinated rotation, revoked credential | Stop retrying; check secrets/config and rotation |
| Token endpoint `invalid_scope` | Registration asks for disallowed scope | Fix permissions/consent/config; do not retry continuously |
| Resource server `401 invalid_token` | Bad, expired, revoked token, or audience/issuer mismatch | Verify registration/audience; consider re-acquiring **once** per contract |
| Resource server `401` without detail | Missing credentials or rejected token | Do not assume expired; inspect `WWW-Authenticate` and provider diagnostics |
| Resource server `403 insufficient_scope` | Token accepted yet lacks permissions | Never re-acquire same scopes and loop endlessly; resolve permissions/consent |
| `403` with sufficient scope | Account/resource ACL or role block | Check external account binding and access policy |
| `404` | Missing resource or intentionally concealed by provider | Do not infer bad token |
| `429` from token endpoint | Excessive token acquisition rate or provider throttling | Backoff, concurrency cap, token caching |
| TLS/certificate error | Invalid hostname/SNI/certificate | Never disable TLS verification to push tokens through |
| Timeout after side-effecting POST | Business outcome unknown | Idempotency key, operation lookup, and reconciliation |

When a resource server returns `WWW-Authenticate: Bearer error="invalid_token"`, evict that exact authorized-client record and request a fresh token **under the same registration/principal/account**, then evaluate retry safety. Never “fix” it by falling back to another account's token or adding admin scopes.

**Especially for mutating POSTs:** a 401 is not always proof you can waive business retry conditions. If the request might have reached gateway/server execution before failing or responses were altered across layers, enforce an idempotency contract. Never replay one-shot bodies or mint a new operation ID just because a new token was issued.

### Eviction must be scoped

If one integration `crm-beta` is revoked, evict **only `crm-beta`**—never wipe the entire token store and trigger a token-acquisition storm across every provider. With Spring `OAuth2AuthorizedClientService`, persistence/removal by `registrationId + principalName` must match the exact identity used by the manager. If a store holds multiple grants/scopes/resources under one registration, design finer-grained eviction.

## 14. Preventing Token Leakage Across HTTP Boundaries

A bearer token is a credential: anyone capturing it can use it within its permitted scope and lifetime (absent sender constraints). Common leak vectors:

| Leak vector | Countermeasure |
| --- | --- |
| Redirect from CRM host to unfamiliar host | Disable automatic redirects with bearer tokens, or validate every destination before selecting matching token |
| User-supplied URI | Allowlist scheme/host/port, guard against SSRF and DNS rebinding, disallow raw absolute URLs |
| Logging HTTP headers or exceptions | Redact `Authorization`, `Proxy-Authorization`, client secrets, and refresh tokens; configure proxy/trace redaction |
| Putting tokens in URLs/queries | Use `Authorization: Bearer` over HTTPS; never place tokens in query strings |
| Proxies/reverse proxies | Verify trust boundaries, header stripping, TLS/mTLS, and proxy log redaction |
| Global filter applying default bearer | Attach credentials only after selecting exact provider/account/request route |
| Shared token cache across tenants | Partition caches and authorized clients by exact identity |
| Client secrets in source or images | Secret manager, secret injection, least privilege, rotation |
| Tokens in telemetry | Keep tokens and reversible fingerprints out of span attributes and metric labels |
| Unchecked redirects/host aliases | Enforce host checks, resource audiences, and TLS hostname validation |

### Hostnames and audiences must align

Never treat a token as a “skeleton key” just because two hostnames resolve to the same IP. HTTP origins differ by scheme/host/port; TLS/SNI, `Host`, and resource audiences have independent semantics. Two hosts sharing an IP **is not** evidence they can share a token.

When a provider migrates an API to a new hostname, update your registry/allowlist via controlled configuration, verifying TLS and token audience. Never follow an HTTP 302 from an unfamiliar server and blindly forward `Authorization` to the redirected hostname.

### DPoP and mTLS bind tokens optionally—they do not replace authorization

Some systems use sender-constrained tokens via mTLS or DPoP to limit damage if a token leaks. That requires binding the token to a key/certificate, safeguarding the private key, and signing proofs per request; sending a token with the wrong key proof still fails. Those mechanisms **do not** replace `tenant → provider account → scope/audience` mapping.

### Never authorize solely from client-supplied claims

A custom header like `X-Account-Id: crm-acme` may be required by a provider API, yet the resource server must verify the token/principal actually holds rights on that account. If an internal app lets callers pass arbitrary account IDs without validating the mapping, a system-wide token becomes a confused deputy enabling cross-tenant access.

## 15. Rotation, Revocation, and Operating Multiple Providers

Secrets and tokens have distinct lifecycles:

- **Client secret/certificate:** root credential of the OAuth client; lives in a secret manager and rotates per policy, possibly overlapping two versions when supported by the provider.
- **Access token:** typically short-lived; cached with TTL, clock skew, and eviction policies.
- **Refresh token:** exists only in supporting flows; requires encryption, rotation/revocation, and per-user/grant management.
- **External account authorization/consent:** can be revoked by the user or provider anytime; APIs may return 401/403 even before nominal expiry.
- **Registry connection:** internal statuses like `ACTIVE`/`SUSPENDED`/`REVOKED`; must be checked before dispatching requests.

Rotation workflow for a CRM account:

1. Identify the affected integration key and registration ID.
2. Create or import the new credential into the secret manager—never paste into logs/chats/code.
3. Update registry/version and ensure app instances pick up the new identity.
4. Evict only that registration's authorized-client cache (and refresh grants if applicable).
5. Acquire a fresh token and send a small canary GET to the target resource API, verifying scope/audience.
6. Revoke the old credential per provider capability once no in-flight requests rely on it.
7. Record audit logs with timestamp, approver, registration ID, and outcome—never recording secrets/tokens.
8. Keep a rollback plan if permitted by the provider; if the old secret was compromised, never roll back to it.

### Observability without leaking secrets

Measure: token request counts per provider, cache hits/misses, token issuance duration, `invalid_client`/`invalid_scope` errors, token refreshes/reauthorizations, HTTP 401/403 by endpoint template, revoked account counts, and p95/p99 latencies. Never put raw access tokens, ultra-high-cardinality account IDs, or user identifiers into metric labels. Emit structured logs with correlation IDs and policy-redacted internal integration aliases.

**Watch out for retry cascades:** if 10,000 outbound requests hit expiration simultaneously, they must not all hit the token endpoint together. On provider failures, token acquisition needs circuit breakers, bulkheads, backoffs, and deadlines; never return 401 to callers suggesting internal users entered a wrong password when the real cause is an authorization server outage.


## 16. Testing Token Isolation Across Providers and Accounts

A solid integration test must prove **provider A's token never appears on requests sent to provider B**, and account A's token is never reused for account B. Asserting merely “an `Authorization` header exists” is insufficient; assert the **exact mock token value matches the request's identity**.

### HTTP tests using zero real credentials

Example with JUnit Jupiter, Spring `RestClient`, and MockWebServer 4.x. Two local servers stand in for CRM and Ledger; static tokens are test strings only:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class ProviderTokenIsolationTest {
    @Test
    void doesNotSendCrmTokenToLedgerApi() throws Exception {
        try (MockWebServer crm = new MockWebServer();
             MockWebServer ledger = new MockWebServer()) {

            crm.enqueue(new MockResponse().setResponseCode(204));
            ledger.enqueue(new MockResponse().setResponseCode(204));
            crm.start();
            ledger.start();

            RestClient crmClient = RestClient.builder()
                    .baseUrl(crm.url("/").toString())
                    .build();
            RestClient ledgerClient = RestClient.builder()
                    .baseUrl(ledger.url("/").toString())
                    .build();

            crmClient.get()
                    .uri("/v1/contacts")
                    .headers(h -> h.setBearerAuth("fake-crm-acme-token"))
                    .retrieve()
                    .toBodilessEntity();

            ledgerClient.get()
                    .uri("/v1/invoices")
                    .headers(h -> h.setBearerAuth("fake-ledger-main-token"))
                    .retrieve()
                    .toBodilessEntity();

            RecordedRequest crmCall = crm.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest ledgerCall =
                    ledger.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(crmCall);
            assertNotNull(ledgerCall);
            assertEquals("Bearer fake-crm-acme-token",
                    crmCall.getHeader("Authorization"));
            assertEquals("Bearer fake-ledger-main-token",
                    ledgerCall.getHeader("Authorization"));
        }
    }
}
```

This tests **token and HTTP-target isolation** at a minimal level, without yet testing real registry/authorization logic. Production test suites should swap fixed tokens for a fake token manager, assert `registrationId` selection from `IntegrationKey`/`ApprovedRoute`, and cover negative scenarios. Never print real secrets or access tokens in test output.

### Mandatory scenario suite

| Scenario | Expected outcome |
| --- | --- |
| Tenant `t-42` calls CRM acme | Selects `crm-acme`, uses CRM token only |
| Tenant `t-88` calls CRM beta | Selects `crm-beta`; acme token never appears |
| Tenant `t-42` calls Ledger | Selects `ledger-main`, Ledger audience, never CRM token |
| Tenant does not own requested external account | Denied **before** acquiring tokens or calling API |
| Operation needs `contacts.write`, account holds only `contacts.read` | Denied or reports missing permission; never requests admin scope |
| Same account, grant, and audience with valid token | Reuses cache in right partition |
| Identical scope string on two providers | Never shares tokens despite matching scope name |
| Same issuer, different resource/audience | Never sends audience A's token to API B |
| Multiple users with `authorization_code` | Each user/grant keeps a separate authorized client |
| Token expired near deadline | Re-authorizes per policy; never fires requests with known-expired token |
| Token revoked on account A | Invalidates only context A |
| Credential rotation on CRM beta | Zero impact on Ledger or CRM acme |
| Provider returns `401 invalid_token` | Does not fall back to another provider; evicts/reacquires exact context per contract |
| Provider returns `403 insufficient_scope` | Never retries endlessly; reports missing grant/consent |
| Token endpoint returns `429` | Backoff/budget and thundering-herd protection |
| Redirect to host outside allowlist | Never sends `Authorization` to new destination |
| User-supplied absolute URL | Blocked or permitted only after authorization/allowlist and SSRF checks |
| Two accounts called concurrently | No race causing request A's header to carry B's token |
| Lost response after invoice POST | Preserves idempotency key/account on retry or reconciliation |
| Provider issues opaque tokens | Does not attempt JWT parsing or assume internal claims |

### Separate tests with OAuth token endpoints

Use separate stub authorization servers returning two distinct tokens:

```json
{
  "access_token": "fake-crm-token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "contacts.read"
}
```

For Ledger:

```json
{
  "access_token": "fake-ledger-token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "invoices.read"
}
```

Each stub token endpoint must verify the right client authentication for its provider. Tests should catch CRM client secrets accidentally sent to the Ledger token endpoint—do not assert only the resource server's bearer token. Test expiry/refresh timing via a controllable clock while avoiding tight wall-clock assertions that flake on CI.

For JWT providers, use a test authorization server/JWKS signing valid dummy tokens to verify `iss`/`aud`/scope and expiry. Never use an unsigned JSON payload to simulate a “verified JWT.”

## 17. Practice Scenario: CRM A, CRM B, and Ledger Sharing a Gateway

A retail system maintains these connections:

| Tenant | Provider/account | Client credential | Permissions |
| --- | --- | --- | --- |
| Store A | CRM workspace A | OAuth client A | `contacts.read`, `contacts.write` |
| Store B | CRM workspace B | OAuth client B | `contacts.read` |
| Store A | Ledger account A | OAuth client Ledger | `invoices.read`, `invoices.write` |

A developer caches tokens by scope name:

```java
// Wrong: scope alone cannot identify issuer, account, or audience.
Map<String, OAuth2AccessToken> cachedByScope = new ConcurrentHashMap<>();
```

At 09:00, Store A fetches a `contacts.read` token for CRM A. At 09:01, Store B also needs `contacts.read`, and the cache returns CRM A's token. The request to CRM B may get 403—or if the token had broader rights and the API lacked strict account checks, cause **cross-workspace data access**. At 09:02, a shared interceptor even attaches CRM A's token to a Ledger request after a URL redirect.

### Error analysis

1. Scope represents **permissions**, not token identity; matching scopes do not imply matching providers or accounts.
2. Tokens also carry issuer, audience, client identity, principal, and credential bindings.
3. The registry never verified Store B is authorized for the workspace that the cached token actually represents.
4. An interceptor picking “the latest” token races dangerously under concurrent requests.
5. Redirects and absolute URIs defeat the assumption that “every `RestClient` request goes only to `baseUrl`.”
6. Catching 403 and retrying with a higher-privilege token is **privilege escalation**, not network fault recovery.

### Redesign

- Introduce `IntegrationKey(tenantId, provider, externalAccountId)` to identify approved connections.
- Select registration `crm-acme`, `crm-beta`, or `ledger-main` from the registry, never by scope string.
- Key caches by registration/grant, account, audience, scope policy, and credential version—or use `OAuth2AuthorizedClientService` with matching registration/principal partitions.
- Give each API route a fixed origin and permitted operations; block callers from substituting unapproved absolute URLs.
- Provision the narrowest scopes needed per operation; restrict service accounts holding write rights.
- On 401/403, separate expired tokens, invalid scopes, tenant ACLs, and revoked credentials—never borrow another account's token.
- Monitor cache hits/misses, token endpoint errors, 401/403s, rejected cross-tenant attempts, and revoked accounts without logging raw tokens.
- Test concurrency, credential rotation, redirects, token-endpoint outages, and unknown outcomes on invoice writes.

### Self-Check Questions

1. Why is `providerId + scope` insufficient as a token cache key in a multi-account system?
2. How does `client_credentials` differ from `authorization_code` regarding user delegation?
3. Why can't a CRM access token call Ledger even though both use OAuth 2.0?
4. When one authorization server issues tokens for multiple APIs, what does `audience` solve?
5. Can an opaque token be validated by parsing `exp` or `scope` from a JWT payload?
6. Why should `crm-acme` and `crm-beta` have distinct registration IDs when their credentials differ?
7. Which dimensions does Spring `OAuth2AuthorizedClientService` normally use to identify an authorized client?
8. If one registration requests tokens for different audiences, does the default store automatically separate the two tokens?
9. An OAuth token carries `contacts.read` yet the external account was revoked; can it keep being used just because `exp` hasn't arrived?
10. Why can a 302 response to a new hostname create a token-leakage risk?
11. Should `403 insufficient_scope` be retried by requesting unapproved extra scopes?
12. When a client credential rotates, which slice of the cache must be invalidated?
13. Why are a token endpoint outage and a resource server 401 distinct error categories?
14. Why shouldn't an incoming request's `Authorization` be forwarded directly to external providers?
15. If `POST /invoices` times out after the server commits, how must account/token context and idempotency keys be handled?

**Answer hints:** (1) Lacks issuer, client/account, audience, and grant owner. (2) Client credentials authenticates the service; authorization code represents a user grant. (3) Different resource audiences and issuers/rights. (4) Constrains where a token is valid. (5) No; tokens may be opaque. (6) To isolate credential/token identities. (7) Registration ID + principal name. (8) Not by default; requires registrations/stores aligned with resource policy. (9) No; provider/ACLs can still reject it. (10) Bearer may be sent to an unauthorized host. (11) No. (12) Only the matching credential/registration/grant. (13) One issues tokens; the other validates access tokens on APIs. (14) Inbound tokens have different issuers/audiences. (15) Keep context/key stable and reconcile `UNKNOWN`; never switch accounts or mint a new operation.

## 18. Implementation Checklist and References

- [ ] Maintain a model separating **provider, authorization server, resource server, external account, tenant, principal/grant, and client registration**.
- [ ] Never use global access token variables or caches shared across all providers or tenants.
- [ ] Look up allowlisted registries and verify caller authorization for the account before acquiring tokens.
- [ ] Pick the right grant: `client_credentials` for service identity, `authorization_code` for user-delegated access; never substitute ID tokens for access tokens.
- [ ] Define required scopes per operation and per-provider scope mappings; enforce least privilege.
- [ ] Control requested/granted scopes and resource-level ACLs; never auto-request admin scopes to bypass 403.
- [ ] Separate credentials, client registrations, and token endpoints per provider/account where needed.
- [ ] Token cache keys isolate issuer, registration/credentials, principal/grant, account, scope policy, audience, and environment whenever any dimension changes token validity.
- [ ] Understand `OAuth2AuthorizedClientService` keys by registration ID + principal name, which is insufficient on its own for dynamic scopes/resources.
- [ ] Apply clock skew, expiry, targeted eviction, rotation, and concurrency controls to prevent refresh stampedes.
- [ ] Attach bearer tokens only after route authorization and HTTPS origin validation pass.
- [ ] Block arbitrary absolute URIs, SSRF, DNS rebinding, and redirects that could send `Authorization` to unfamiliar hosts.
- [ ] Never forward inbound user tokens, refresh tokens, or client secrets to resource APIs by default.
- [ ] Never log `Authorization`, client secrets, refresh tokens, token payloads, or credential-bearing queries; configure proxy/trace redaction.
- [ ] Handle `401 invalid_token`, `403 insufficient_scope`, `invalid_client`, `invalid_scope`, and token-endpoint outages separately.
- [ ] Never retry side-effecting POSTs merely because a new token was acquired; preserve idempotency keys/operation context and reconcile `UNKNOWN` outcomes.
- [ ] Maintain connection/revocation audits, per-account rotation, and compromised-credential lockout runbooks.
- [ ] Test at least two providers, two accounts on one provider, differing scopes, audience mismatches, redirects, revocation, and concurrent calls.
- [ ] Verify Spring Security OAuth2 Client startup/configuration and dependency versions; never assume Servlet/Reactive managers are interchangeable.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — authorization grants, client credentials, scopes, and token endpoints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — `Authorization` header, `WWW-Authenticate`, and bearer token risks.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — modern guidance on limiting permissions, audiences, and OAuth safety.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) — `resource` parameter for constraining token targets.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414) — issuers and authorization server metadata.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — verifying opaque tokens at resource servers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) — standard claims/structure when providers issue profiled JWT access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) — exchanging tokens for authorized targets/resources.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) — sender-constrained tokens via proof of possession.
- [Spring Security — OAuth2 Client Core (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html) — client registrations, authorized-client service, and manager.
- [Spring Security — OAuth2 Authorized Clients](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html) — managing grants and WebClient/RestClient integrations.
- [Spring Security — Reactive OAuth2 Client Core](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/core.html) — `ReactiveOAuth2AuthorizedClientManager` and reactive authorized-client services.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — handling outbound RestClient/WebClient, headers, and errors.
