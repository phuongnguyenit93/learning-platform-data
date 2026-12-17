# Bearer Tokens and Distinguishing Access Tokens from Login Credentials

An integration service needs to call a partner's inventory API. The development team may receive a **client ID**, a **client secret**, a service account, and documentation requiring **Authorization: Bearer ...**. Putting the client secret directly into the Bearer header, treating an ID token as an access token, or logging access tokens while debugging will make the system fragile and can expose access privileges. Another mistake is treating **401 Unauthorized** as a signal to log in repeatedly and retry, causing a request storm against the authentication server.

This lesson belongs to the **Authentication** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module scope is designing reliable HTTP clients for service integration—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios. This lesson focuses on **Bearer tokens**, **access tokens**, and the distinction between values used to **prove identity or request authorization** versus values used to **access a protected API**.

After this lesson, you will be able to:

1. Explain Bearer authentication over HTTP, the **Authorization: Bearer** mechanism, and why possessing a token allows using the permissions granted to that token.
2. Distinguish **username/password, client ID/client secret, access token, refresh token, ID token, API key, session cookie**, and sender-constrained tokens.
3. Understand **OAuth 2.0 roles**, token endpoints, resource servers, access token scopes/audience/expiry, and two common token-issuance models.
4. Distinguish **opaque** access tokens from **JWT** access tokens, and the responsibilities of an HTTP client vs. a resource server.
5. Attach Bearer tokens properly using **JDK HttpClient**, **Spring RestClient**, **WebClient**, and **OkHttp** without leaking tokens to other hosts.
6. Design token providers, caching, expiry skew, concurrency handling, and safe refresh/reacquisition.
7. Handle **401, 403, WWW-Authenticate** and bounded retries without turning access errors into loops.
8. Test headers, scope isolation, token rotation, redirects, logs, and network fault scenarios using mock servers.

> **Example versions:** Java 17+, Spring Framework 6.x, Spring Security OAuth2 Client/Resource Server where needed, Reactor Core, and common OkHttp APIs. Package/bean names and auto-configuration behaviors depend on your Spring Boot/Security/BOM version; check actual JavaDocs before wiring into a project. All tokens, client IDs, secrets, and domains in the examples are **dummy values**, not real credentials.

## 1. Nature of a Bearer Token: Whoever Holds the Token Can Use It

Under the OAuth 2.0 Bearer model, a client sends an **access token** along with an HTTP request to a **resource server**. If the token is valid and authorized to access the corresponding resource, the server processes the request.

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer eyJ...example...not-a-real-token
~~~

**Authorization** is the standard HTTP header; **Bearer** is the authentication scheme, followed by the token. Some parsers accept scheme names case-insensitively per HTTP authentication semantics, but for compatibility and readability, send the exact casing **Bearer** with **a single space** between the scheme and the token.

Bearer means **possessing a valid token can be sufficient to exercise the permissions it grants**, without proving the caller holds another private key. Therefore, a live access token generally must be protected almost like a password for as long as it remains valid.

### 1.1. Minimal flow

~~~mermaid
sequenceDiagram
    participant App as Application HTTP client
    participant Auth as Authorization server
    participant API as Resource server
    App->>Auth: Request access token with appropriate grant and client authentication
    Auth-->>App: access_token, token_type=Bearer, expires_in, scope...
    App->>API: GET /v1/inventory with Authorization: Bearer ACCESS_TOKEN
    API->>API: Validate token, issuer/audience/expiry/scope per design
    API-->>App: 200 JSON or HTTP challenge/error
~~~

This flow has two separate legs:

- **Token acquisition:** the client communicates with the **authorization server/token endpoint** using the appropriate OAuth grant.
- **Token usage:** the client sends the **access token** to the **resource server/API endpoint**.

Do not use the same header or the same secret for both legs just because both use HTTPS. How the client authenticates with the token endpoint may be **HTTP Basic**, **private_key_jwt**, **mTLS**, or another server-supported mechanism; the API typically expects a **Bearer access token**.

### 1.2. A Bearer token is a credential

Be precise about what “an access token is different from login credentials” means:

- **An access token is not the username/password or client secret** used to obtain the token.
- However, **an access token is still a sensitive authentication/authorization credential** when sent to an API; any party holding a valid Bearer token can exploit its permissions.
- Access tokens typically carry **scope, audience, and expiry**, so they do not necessarily grant all permissions of the underlying account.
- Clients do not need and should not resend the user's password on every API request once the API expects a Bearer token.

Therefore, never treat an access token as “harmless data because it isn't a password.” Protect tokens in memory, HTTP headers, tracing, logs, crash dumps, and test fixtures.

### 1.3. Authentication and authorization are different

**Authentication** identifies or verifies the interacting entity using a trusted mechanism. **Authorization** determines which actions that entity is permitted to perform. OAuth is primarily an **authorization framework**. OIDC adds an identity authentication layer, where the **ID token** serves a different role from the access token.

A resource server receives a Bearer token and decides whether to allow or deny access based on **issuer, audience, scope, time, token state, and resource policy**. Having a valid token does not mean the caller can do everything.

## 2. Distinguishing Credential and Token Types

| Value type | Primary purpose | Sent where? | Used as Bearer access token for APIs? |
| --- | --- | --- | --- |
| **Username + password** | Proves an account's secret to a login system. | UI/identity provider per permitted flow. | **No**; do not arbitrarily substitute for an access token. |
| **Client ID** | Identifies an OAuth client registration; often public information. | Authorization/token endpoints. | **No.** |
| **Client secret** | Secret authenticating a **confidential client** to the authorization server. | Token endpoint per client authentication method. | **No.** Never send the secret to a resource API as Bearer. |
| **Access token** | Grants access to resources/APIs within the authorized scope. | Resource server matching audience and contract. | **Yes**, if token_type is Bearer and the API expects Bearer. |
| **Refresh token** | Requests a new access token per authorization server policy. | Token endpoint. | **No.** Never send to a resource server. |
| **ID token (OIDC)** | Conveys information about the authentication event/user to the OIDC relying party/client. | OIDC client matching audience. | **No**; never substitute for an API access token. |
| **API key** | Identifies/controls access per a provider's custom contract. | Header/query per API docs; prefer header. | **Not by default**; only if the provider explicitly defines it that way. |
| **Session cookie** | Binds a browser to a server session. | Session cookie's domain/path per cookie policy. | Not equivalent to an OAuth Bearer token. |
| **mTLS client certificate/private key** | Proves key possession during TLS/client authentication. | TLS handshake/token endpoint/API per contract. | Not a Bearer string; can bind a token to the certificate. |
| **DPoP-bound access token** | Access token bound to a proof-of-possession key. | Resource server with a DPoP proof per RFC. | Not used as plain Bearer; use the proper DPoP mechanism. |

### 2.1. Client ID is not a password

Many front-end or mobile apps are **public clients** that cannot reliably keep a client secret hidden in builds distributed to users. A **Client ID** normally only identifies a client registration; exposing a client ID **is not equivalent** to exposing a client secret.

Conversely, a **client secret** placed in a JavaScript bundle, mobile APK, or code repository is no longer a trustworthy secret. For public clients, use a flow designed for that environment—commonly **authorization code with PKCE**—instead of trying to hide a secret in application code.

### 2.2. A refresh token is not a “long-lived” access token

A refresh token is used to obtain a new access token and may have its own rotation/revocation policies. It **must not** be sent to the inventory API as `Authorization: Bearer` just because both look like random strings.

Refresh tokens typically require stricter protection because they can continue minting tokens over long periods. Some grants/clients receive no refresh token; for example, **client credentials** usually receives only an access token and requests a new one using client authentication upon expiry.

### 2.3. An ID token is not for calling resource APIs

An OIDC ID token typically has an **audience targeting the OIDC client** and claims proving a user authentication session. A resource server needs an **API access token**, validated against its audience, issuer, scope, and specific rules. If an API accepts an ID token merely because both are signed JWTs, that is a token-type confusion bug.

**JWT is only a format**; it does not tell you whether a token is an access token, ID token, or another assertion type. Intended usage must be determined by **protocol, token type, issuer, audience, and contract**.

### 2.4. API keys and Bearer tokens sometimes look similar

One provider may require:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.com
X-API-Key: example-key-not-real
~~~

Another provider requires:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
~~~

There is no universal rule that “a long string” must be a Bearer access token. Read the **security scheme** in OpenAPI/API documentation and distinguish **API key**, **HTTP Basic**, **OAuth 2.0**, **OpenID Connect**, and request-signing mechanisms.

## 3. OAuth 2.0: Who Issues Tokens, Who Consumes Tokens?

Standard OAuth 2.0 roles include:

| Role | Responsibility |
| --- | --- |
| **Resource owner** | Entity owning access to the resource; often a user, though not every flow involves interactive user action. |
| **Client** | Application wanting to access protected resources. |
| **Authorization server** | Authenticates/authorizes per flow and issues access tokens. |
| **Resource server** | API holding the data and validating tokens on incoming requests. |

In a backend-to-backend integration, the ordering service can be the **OAuth client**, the inventory API is the **resource server**, and the identity provider is the **authorization server**.

### 3.1. Client credentials grant for machine-to-machine

When a backend service needs to call an API using the application's own permissions, many systems use the **client credentials grant**. Illustrative token request leg:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_OF_CLIENT_ID_COLON_SECRET

grant_type=client_credentials&scope=inventory.read
~~~

This is **HTTP Basic** client authentication that a token endpoint may support; some providers require a different mechanism. **BASE64 is not security encryption**, so the entire leg must use proper TLS, and the ID/secret pair must come from a secret store rather than being embedded in source code.

Illustrative token response:

~~~json
{
  "access_token": "example-access-token-not-real",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "inventory.read"
}
~~~

Which fields appear in the response depends on the provider and OAuth contract. **expires_in** is typically the lifetime in seconds from issuance; the client can combine it with the receipt time to estimate expected expiry. Do not assume the token must be a JWT, and do not expect a `refresh_token` with client credentials.

Next, the client uses **access_token**:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
Accept: application/json
~~~

### 3.2. Authorization code + PKCE when a user grants permission

When an application needs API access **on behalf of a user**, the common flow is **authorization code with PKCE**:

1. The client redirects the user to the authorization endpoint with **state** and **code_challenge**.
2. The user authenticates/consents via the identity provider.
3. The authorization server returns an authorization code to a valid redirect URI.
4. The client exchanges the code for tokens at the token endpoint, providing the **code_verifier** bound to the challenge.
5. The client uses the access token to call the API matching the audience/scope.

**PKCE** mitigates the risk of a stolen authorization code being exchanged by someone else. **State** binds the authorization response to the original request and helps prevent CSRF in the appropriate context. PKCE does not turn an authorization code into an API token, nor does it replace protecting redirect URIs, TLS, or client authentication where applicable.

### 3.3. Do not default to the resource owner password grant

Some legacy docs show sending a **user's username/password** to the token endpoint to obtain a token. That model has serious security flaws, goes against modern OAuth best practices, and should not be chosen for new designs. If a legacy API forces it, assess the risk, plan migration, and follow provider policy instead of copying user-password storage into HTTP clients.

### 3.4. Do not treat every login token or session as any access token

An identity provider may return multiple artifacts from a login session: ID token, access token, refresh token, session cookie, or tokens targeting different APIs. **Only the artifact accepted by the target API/resource server** is valid to put in `Authorization`. An access token issued for the Profile API is not automatically authorized to call the Payment API.

## 4. The Authorization: Bearer Header and HTTP Semantics

Bearer access tokens are typically passed in the **Authorization header**:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
Accept: application/json
~~~

In OAuth Bearer, the **Authorization header** is the recommended method whenever possible. RFC 6750 describes other ways to pass a token, but **you should not put an access token in a URL query** because queries can be recorded in browser history, reverse-proxy access logs, referrers, metrics, or caches.

### 4.1. Avoid tokens in URLs

**Wrong in new designs:**

~~~http
GET /v1/orders/42?access_token=example-secret HTTP/1.1
Host: api.example.com
~~~

URLs can appear in monitoring, proxy logs, exception messages, shared links, or tracking. For Bearer credentials, use the **Authorization header over HTTPS** unless a specific protocol imposes an unavoidable constraint that has been risk-assessed.

### 4.2. The header must belong to a request targeting the right resource server

Do not attach a token on a **global HTTP client** used to call multiple hosts:

~~~text
RestClient for inventory API:
  Authorization: Bearer inventory-access-token

RestClient for payment API:
  Authorization: Bearer payment-access-token

Never share one default token across all hosts:
  https://api.example.com
  https://billing.example.net
  https://untrusted.example.org
~~~

Tokens are typically scoped by audience and permissions; sending a token to the wrong host can **expose the credential**, even if the target host only returns 401. The safe pattern is **one client per upstream**, fixed base URLs, destination validation, and tight control over where the header is applied.

### 4.3. HTTPS is mandatory in real operations

Bearer tokens carry no proof of key possession on ordinary requests. If stolen, anyone can replay the token to the API while it remains valid. Protect with:

- HTTPS with strict certificate and hostname verification.
- Never using trust-all SSL or disabling hostname verification.
- Never sending tokens over plain HTTP to Internet services.
- Short-lived tokens and least-privilege scopes.
- Restricting redirects, proxies, logs, and where tokens are retained.
- Considering sender-constrained tokens when your threat model requires replay mitigation.

**http://127.0.0.1** in unit/integration tests may be used to verify headers and behavior, but is **not** an excuse to allow sending Bearer tokens over plain HTTP outside isolated test environments.

### 4.4. An Authorization header is not proof of access

The resource server must validate the token; merely seeing **Authorization: Bearer ...** is never enough to grant access. Clients can send expired tokens, revoked tokens, wrong-audience tokens, or tampered tokens. An API may return:

- 200 when the token is valid and permissions suffice.
- 401 when credentials are missing or invalid for the resource.
- 403 when authentication/credentials are accepted but lack required permissions, per contract.

Beyond status codes, inspect **WWW-Authenticate** to parse the Bearer challenge properly instead of guessing solely from the response body.

## 5. Opaque vs. JWT Access Tokens: Format Does Not Determine Permission

An access token may be:

- **Opaque token:** a string carrying no public structure that the client should interpret; the resource server checks it via internal state or **token introspection** where the architecture allows.
- **JWT access token:** a token containing header/payload/signature parts in compact JWT form; the resource server can verify the signature and claims per contract.

A readable JWT **does not mean its payload is kept confidential**. Standard JWT payloads are merely **encoded**, not encrypted. Never put sensitive information in claims without appropriate protection.

### 5.1. Clients usually do not need to parse access tokens themselves

An HTTP client only needs to:

1. Obtain an access token from a trusted token provider.
2. Know the `token_type` expected by contract.
3. Attach the token only to the right resource server.
4. Track `expires_in`/expiry metadata to acquire a new token in time.
5. Classify 401/403 and perform bounded refresh/reacquisition when appropriate for the flow.

If the provider issues an opaque token, **there is no three-dot structure** to decode. Forcing a client to parse JWTs will break the exact same API integration if the provider switches token formats while tokens remain valid.

### 5.2. Who is responsible for validating JWTs?

When a **resource server** receives a JWT access token, it must validate it in accordance with the security contract:

| Check | Why is it needed? |
| --- | --- |
| **Signature/algorithm** | Prevents tampered tokens or disallowed algorithms. |
| **Issuer (iss)** | Token must be issued by a trusted authorization server. |
| **Audience (aud)** | Token must be intended for this API/resource server. |
| **Expiration (exp)** | Reject expired tokens. |
| **Not before (nbf), issued at (iat)** | Enforce time bounds when required by contract, with appropriate clock skew allowance. |
| **Scope/permissions** | Required permissions for the specific operation. |
| **Token type/profile** | Prevent accepting an ID token or other JWT assertion as an access token. |
| **Key rotation, revocation/token state** | According to the deployed token-checking model. |

Never select a signing algorithm solely from an untrusted token's **alg** header without constraining allowed algorithms. Never treat Base64-decoding a JWT into JSON as **verifying the signature**. Never fetch JWKS from an arbitrary URL supplied by the token itself without a trust policy.

### 5.3. Scope is not audience

Example token claims:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "exp": 1893456000
}
~~~

These are illustrative claims, not a real signed JWT. **aud** states which resource/API the token targets; **scope** describes the permission set granted per contract; **exp** is the Unix expiration timestamp in the relevant profile. A token with scope **inventory.read** but audience **payment-api** must still be rejected by the inventory API.

Moreover, scope **inventory.read** does not automatically grant access to every record of every tenant. The resource server may still enforce **resource ownership, tenant, role, and record-level policy**. OAuth scope is one layer of authorization, not a replacement for all business authorization.

### 5.4. Opaque tokens, introspection, and revocation

A resource server using opaque tokens may call an OAuth token introspection endpoint to check whether a token is active and inspect published attributes. The resource server must authenticate/authorize properly with the introspection endpoint; an application HTTP client **should not call introspection itself** simply because it cannot read a JWT.

Revocation can have latency depending on caches, self-contained JWTs, and state synchronization. Never claim every issued JWT is invalidated instantaneously when a user logs out. Systems must choose trade-offs across **token TTL, introspection, revocation, key rotation, and cache invalidation** based on risk.

## 6. JDK HttpClient: Attaching Bearer Tokens Per Request

JDK **java.net.http.HttpClient** supports constructing HTTP requests with headers. Once an access token is obtained from a token provider, the client attaches it to the exact target request:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

String accessToken = tokenProvider.getAccessToken();

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/inventory/SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**tokenProvider.getAccessToken()** is an illustrative application-supplied method, not part of the JDK. Access tokens must be validly issued per the OAuth/client authentication contract. In this example, **Redirect.NEVER** prevents automatically following a `Location` header to an untrusted URL that the application has not verified.

### 6.1. Never embed tokens in source code

**Never write:**

~~~java
String accessToken = "eyJhbGciOi...real-production-token...";
~~~

Real tokens must never be stored in source code, READMEs, pull requests, unit tests, CI output, or exceptions. Tokens should come from a **TokenProvider** responsible for fresh acquisition, bounded caching, log redaction, and lifecycle protection.

### 6.2. Use the right endpoint and validate origin

An API client should fix a base URI or use a controlled allowlist configuration:

~~~java
URI uri = URI.create("https://api.example.com/v1/inventory/SKU-42");

if (!"https".equalsIgnoreCase(uri.getScheme())
        || !"api.example.com".equalsIgnoreCase(uri.getHost())
        || uri.getPort() != -1) {
    throw new IllegalArgumentException("Untrusted resource origin");
}
~~~

The condition above is an **exact-origin example** for the default HTTPS port, not a complete SSRF defense. If an application accepts user-supplied URLs or follows redirects, it must also normalize hostnames/IDN, control DNS resolution and target IPs, proxies, redirect chains, and block transitions to private/link-local/metadata endpoints per threat model.

### 6.3. Choosing where to attach the header

Attaching the **Authorization header on a specific HttpRequest** is generally clearer than setting default credentials across everywhere an `HttpClient` instance might reach. When sharing a client across different hosts, per-request token attachment and target validation reduce **cross-origin credential leakage** risk.

Do not use JDK **Authenticator** (meant for HTTP Basic/Digest) assuming it knows how to acquire OAuth access tokens; OAuth token acquisition is a separate application workflow unless you use an integration designed for it.

## 7. Spring RestClient: setBearerAuth and Token Providers

With Spring RestClient, **HttpHeaders#setBearerAuth(String)** constructs the Authorization header using the Bearer scheme:

~~~java
import org.springframework.web.client.RestClient;

String token = tokenProvider.getAccessToken();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

ProductDto product = restClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .headers(headers -> headers.setBearerAuth(token))
        .retrieve()
        .body(ProductDto.class);
~~~

**ProductDto** is an illustrative business DTO; **tokenProvider** is an application-supplied dependency. Never place a token into a fixed **static final** variable when access tokens expire. For later requests minutes afterward, fetch a still-valid token from the provider.

### 7.1. Request-scoped headers vs. default headers

~~~java
RestClient scopedClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultHeader("Accept", "application/json")
        .build();
~~~

**defaultHeader** suits headers that remain constant for a client. However, Bearer tokens **vary across time, audience, scope, or tenant**, so attach the token at send time rather than capturing a stale access token when constructing the builder.

An application targeting a single upstream can use a request interceptor to fetch the token per exchange. The interceptor must verify the request target is allowed to receive credentials, avoid logging the token, and avoid calling the token endpoint through that very same HTTP client (causing recursion).

### 7.2. Interceptor example for synchronous RestClient

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor bearerInterceptor =
        (request, body, execution) -> {
            URI target = request.getURI();
            if (!"https".equalsIgnoreCase(target.getScheme())
                    || !"api.example.com".equalsIgnoreCase(target.getHost())
                    || target.getPort() != -1) {
                throw new IOException("Untrusted resource origin");
            }

            String token = tokenProvider.getAccessToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        };

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestInterceptor(bearerInterceptor)
        .build();
~~~

A synchronous interceptor may wait on the token endpoint or cache. If every request blocks waiting to mint a new token, throughput drops and you risk a **token endpoint stampede**. Use a caching token provider with single-flight coordination to prevent concurrent refreshes. **Never call the token endpoint through the same inventoryClient** carrying this interceptor: it can recurse or leak the resource API token.

### 7.3. RestTemplate and HTTP Interface

`RestTemplate` also allows setting Authorization via headers/HttpEntity or interceptors. HTTP Interface proxies built from **RestClientAdapter** inherit the authorization and transport configuration of the underlying RestClient.

However, **an interface proxy does not fix wrong scope, audience, or token expiry on its own**. If a token with the wrong audience is wired into RestClient, every HTTP Interface method will still get 401/403. That security mistake must be fixed in token acquisition/client configuration, not by unconditionally retrying the proxy method.

### 7.4. Do not log full request headers

Logging interceptors or diagnostics can inadvertently record **Authorization: Bearer ...**. When logging is needed, record only:

~~~text
method=GET
route=/v1/products/{id}
upstream=inventory
auth_scheme=Bearer
token_present=true
credential_value=[REDACTED]
~~~

Do not log token prefixes or suffixes to “tell them apart” unless a carefully audited mechanism requires it; even partial tokens can correlate identities or weaken secret confidentiality.

## 8. Spring WebClient: Bearer Tokens in a Reactive Pipeline

With WebClient, each request can likewise attach a token via headers:

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<ProductDto> product = tokenProvider.getAccessTokenMono()
        .flatMap(token -> client.get()
                .uri("/v1/products/{id}", "SKU-42")
                .headers(headers -> headers.setBearerAuth(token))
                .retrieve()
                .bodyToMono(ProductDto.class));
~~~

**getAccessTokenMono()** is an illustrative asynchronous provider API. The key rule: **never call block()** on the Reactor Netty event loop to fetch a token. If the provider internally calls a synchronous library, isolate blocking I/O onto a bounded scheduler/worker with concurrency limits and timeouts; better yet, use a genuinely reactive OAuth client integration when possible.

### 8.1. ExchangeFilterFunction attaching tokens before HTTP exchange

When every request on a dedicated WebClient shares the same security registration, you can build a filter:

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeFilterFunction bearerFilter = (request, next) -> {
    if (!"https".equalsIgnoreCase(request.url().getScheme())
            || !"api.example.com".equalsIgnoreCase(request.url().getHost())
            || request.url().getPort() != -1) {
        return reactor.core.publisher.Mono.error(
                new SecurityException("Untrusted resource origin"));
    }

    return tokenProvider.getAccessTokenMono()
            .flatMap(token -> {
                ClientRequest authenticated =
                        ClientRequest.from(request)
                                .headers(headers ->
                                        headers.setBearerAuth(token))
                                .build();
                return next.exchange(authenticated);
            });
};

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(bearerFilter)
        .build();
~~~

Keep the origin check **before inserting the Bearer header**. However, the filter inspects only the **current request URL**; if the underlying transport automatically follows redirects, it can issue another request to a new origin. Depending on transport/version, **disable automatic redirects or set a safe redirect policy** on the connector rather than checking only the initial request.

### 8.2. Cold Publishers and subscription-time tokens

If you grab a token when constructing a WebClient `Mono` and hold that `Mono` for hours, the token may expire before subscription. With a reactive provider and filter, the token is typically resolved when the pipeline is subscribed/executed.

This matters when:

- The caller creates a publisher and queues it for several minutes.
- **retryWhen** causes resubscription.
- Multiple subscribers share one `Mono`.
- Tokens may be rotated or revoked.

On resubscription, the filter can pull a fresh token from the provider, though that **does not by itself make retries safe** for POSTs or non-replayable request bodies.

### 8.3. Do not store tokens as unprotected Reactor Context values

Reactor Context can carry request metadata, but that does not make it a **secret vault**. Placing raw access tokens into every context and later dumping full contexts or exporting tracing attributes still leaks credentials.

For multi-tenant applications, pass the **tenant/authorized client registration key** so the provider selects the right token, avoiding passing raw tokens through operators that do not need the secret.

## 9. OkHttp: Interceptors, Headers, and Redirect Policies

OkHttp supports interceptors for adding the Authorization header:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.Interceptor;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Interceptor bearerInterceptor = chain -> {
    Request original = chain.request();
    if (!"https".equalsIgnoreCase(original.url().scheme())
            || !"api.example.com".equalsIgnoreCase(original.url().host())
            || original.url().port() != 443) {
        throw new IOException("Untrusted resource origin");
    }

    Request authenticated = original.newBuilder()
            .header("Authorization",
                    "Bearer " + tokenProvider.getAccessToken())
            .build();
    return chain.proceed(authenticated);
};

OkHttpClient client = new OkHttpClient.Builder()
        .addInterceptor(bearerInterceptor)
        .followRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

OkHttp **HttpUrl.port()** returns the effective port (443 for default HTTPS), so the check here differs from JDK/Spring's **URI.getPort() == -1**. These illustrative checks accept a single fixed origin; if multiple origins are genuinely needed, use an allowlist and separate token mappings rather than broadening to “any HTTPS host is safe.”

### 9.1. Which interceptor actually runs on retries/redirects?

OkHttp distinguishes application interceptors from network interceptors; invocation counts differ when the client performs follow-up requests. Do not rely on an interceptor by default to govern every redirect and retry without verifying via integration tests. For sensitive credentials:

- Configure a strict redirect policy or disable redirects.
- Attach tokens per verified resource origin.
- Never copy Bearer headers to a `Location` host without an explicit policy allowing it.
- Separate internal HTTP client retries from business retries.

### 9.2. OkHttp Authenticator is not an infinite-refresh mechanism

OkHttp has `Authenticator` to handle HTTP authentication challenges. An implementation may use it to refresh tokens on 401, **but must never loop endlessly with the same token**. Cap to one reacquisition/replay per policy, identify the token already used, inspect 401/`WWW-Authenticate`, and check body replayability.

If multiple concurrent requests receive 401 due to a revoked token, do not let all of them request new tokens separately. Use a token provider with **single-flight refresh** or conditional invalidation so one thread does not evict a newer token just obtained by another thread.

## 10. Token Providers: Separating Secrets and Token Lifecycles from HTTP Requests

A **TokenProvider** is a centralized component responsible for:

1. Selecting the right **authorization server/registration**.
2. Authenticating the client with the token endpoint using the proper method.
3. Requesting an access token with **audience/scope** matching the operation and tenant.
4. Storing short-lived access tokens in memory or an appropriate secret store.
5. Computing **near-expiry** times to proactively fetch a new token.
6. Synchronizing concurrent callers to prevent hundreds of simultaneous refreshes.
7. Never logging tokens, secrets, refresh tokens, or token response bodies.
8. Handling revocation/`invalid_token` conditionally without infinite retries.

### 10.1. Cache keys must reflect granted permissions

If a client integrates with multiple upstreams, users, or tenants, never cache under a generic key like **"accessToken"**:

~~~text
Reasonable cache key by security context:
  authorization_server / issuer
  client_registration
  grant_type / principal or service identity
  resource / audience
  requested scope set
  tenant / delegation context (if applicable)
~~~

You do not necessarily have to concatenate every field into one string key, but you must preserve **security context isolation**. Using tenant A's token to call tenant B's API can cause 403s or, worse, an authorization breach if upstream is misconfigured.

### 10.2. Token expiry, expires_in, and clock skew

Suppose the token endpoint returns **expires_in = 3600** seconds. Received at 10:00:00, the app estimates expiry at 11:00:00. However, network transit, clock differences between systems, issuance timestamp, and thread scheduling introduce drift. Usually you should **fetch a new token ahead of expiry by a safety margin**, such as 30–60 seconds depending on TTL and policy.

Rule of thumb:

\[
\text{reusable} =
(\text{now} + \text{refresh skew}) < \text{expiresAt}
\]

For example, if a token expires at 11:00 with a 45-second refresh skew, after 10:59:15 it is no longer considered safe for starting a new call; the provider can obtain a fresh one. Never configure a fixed skew longer than nearly the full TTL of short-lived tokens.

### 10.3. Tokens without an exp claim still have a TTL

**Opaque tokens** may lack an `exp` claim readable by the client; the provider can still receive **expires_in** in the token response. Never force the client to decode a JWT before determining lifetime. If no reliable expiry metadata is available or the token comes from a proprietary API, establish a contract-based cache/reauth policy instead of assuming infinite lifetime.

### 10.4. A simple in-JVM anti-stampede cache example

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;

record IssuedAccessToken(String value, Instant expiresAt) {}

final class CachedTokenProvider {
    private final Supplier<IssuedAccessToken> tokenEndpoint;
    private final Clock clock;
    private final Duration skew = Duration.ofSeconds(45);
    private IssuedAccessToken current;

    CachedTokenProvider(
            Supplier<IssuedAccessToken> tokenEndpoint,
            Clock clock) {
        this.tokenEndpoint = Objects.requireNonNull(tokenEndpoint);
        this.clock = Objects.requireNonNull(clock);
    }

    synchronized String getAccessToken() {
        Instant now = clock.instant();
        if (current != null
                && now.plus(skew).isBefore(current.expiresAt())) {
            return current.value();
        }

        IssuedAccessToken fresh =
                Objects.requireNonNull(tokenEndpoint.get());
        if (fresh.value() == null || fresh.value().isBlank()
                || fresh.expiresAt() == null
                || !now.isBefore(fresh.expiresAt())) {
            throw new IllegalStateException("Invalid token response");
        }
        current = fresh;
        return fresh.value();
    }

    synchronized void invalidateIfCurrent(String usedToken) {
        if (current != null
                && Objects.equals(current.value(), usedToken)) {
            current = null;
        }
    }
}
~~~

This is **mechanism-explanatory code** for a **single security registration** within one JVM. **synchronized** prevents concurrent requests on the same provider from fetching simultaneously; other threads wait while the token endpoint is queried. It is **not** a complete OAuth client: it lacks error policy, rate limiting, backoff, cancellation, secret storage, token endpoint authentication, monitoring, and multi-instance coordination. Never share one cache instance across multiple audiences or tenants.

For reactive WebClient, **never call this potentially blocking synchronous method** directly on the event loop; use an asynchronous/single-flight token provider or reactive OAuth2 client integration.

### 10.5. Preventing stale 401s from wiping out a newer token

Suppose two requests A and B use token T1. A receives 401 first, acquires T2, and updates the cache. Later B also receives 401 for **T1**. If B blindly calls **cache.clear()** and fetches T3, the system triggers unnecessary refresh churn.

Use **invalidateIfCurrent(T1)**:

- If the cache still holds T1, evict T1 and reacquire.
- If the cache already holds T2, **do not delete T2** due to an older request's 401.
- Retry only eligible requests up to the configured cap.
- If T2 also fails with 401, investigate audience/scope/issuer/authorization; do not refresh forever.

Never send tokens T1/T2 to logs to debug races. You may log a **generation number**, registration ID, or `lastRefresh` timestamp without logging token bytes.

### 10.6. Token acquisition also needs timeouts and circuit policies

The token endpoint is an HTTP dependency:

~~~text
Business API client
  -> TokenProvider
      -> OAuth token endpoint HTTP client
  -> Resource API HTTP client
~~~

If the token endpoint stops responding:

- The token provider must have **connect/response/overall timeouts**.
- Do not create a client-credentials retry storm.
- Use a dedicated circuit breaker and rate limiter for the token endpoint where appropriate.
- Never fall back automatically to an expired access token.
- If the old token **is still valid** under the security contract, it may continue to be used for its remaining valid window per policy—never past expiry.
- Separate **token_acquisition_failure** from **resource_api_401** in metrics.

Never use the resource API's Bearer-intercepted RestClient/WebClient to call the token endpoint, avoiding recursion and **misdirected credential propagation**.

## 11. Spring Security OAuth2 Client: Managed Tokens Instead of Hand-Rolling Everything

When an application already uses Spring Security OAuth2 Client, prefer **OAuth2AuthorizedClientManager** or **ReactiveOAuth2AuthorizedClientManager** instead of reimplementing every grant, token response parser, refresh, and storage layer.

In Spring Security's model:

| Component | Responsibility |
| --- | --- |
| **ClientRegistration** | Defines client ID, token URI, grant type, scopes, and provider metadata. |
| **ClientRegistrationRepository** | Looks up client registrations by registration ID. |
| **OAuth2AuthorizedClient** | Associates a registration/principal with an access token and optional refresh token. |
| **OAuth2AuthorizedClientService / Repository** | Stores and retrieves authorized clients within a specific security scope. |
| **OAuth2AuthorizedClientManager** | Coordinates authorization/token acquisition/refresh via configured providers. |
| **OAuth2AuthorizedClientProvider** | Supports grants such as `authorization_code`, `refresh_token`, `client_credentials` per policy. |
| **ReactiveOAuth2AuthorizedClientManager** | Reactive counterpart; avoids assuming a synchronous manager is non-blocking. |

### 11.1. ClientRegistration for service-to-service

Java configuration example for **client credentials**; `clientSecret` comes from a secret store/environment injection, never hardcoded in files:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

String clientId = secretConfig.inventoryClientId();
String clientSecret = secretConfig.inventoryClientSecret();

ClientRegistration inventoryRegistration =
        ClientRegistration.withRegistrationId("inventory-client")
                .clientId(clientId)
                .clientSecret(clientSecret)
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.CLIENT_CREDENTIALS)
                .tokenUri("https://auth.example.com/oauth2/token")
                .scope("inventory.read")
                .build();
~~~

**secretConfig** is an application-provided dependency, not a Spring Security class. **CLIENT_SECRET_BASIC** is valid only if the authorization server supports it; if the partner requires mTLS, `private_key_jwt`, or another method, configure accordingly. Never assume every token endpoint accepts the same client authentication method.

### 11.2. AuthorizedClientServiceOAuth2AuthorizedClientManager in a service app

A backend without direct HTTP servlet requests typically uses **AuthorizedClientServiceOAuth2AuthorizedClientManager**:

~~~java
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

OAuth2AuthorizedClientProvider provider =
        OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        clientRegistrationRepository,
        authorizedClientService);
manager.setAuthorizedClientProvider(provider);

OAuth2AuthorizeRequest authorizeRequest =
        OAuth2AuthorizeRequest
                .withClientRegistrationId("inventory-client")
                .principal("inventory-integration-service")
                .build();

OAuth2AuthorizedClient authorizedClient =
        manager.authorize(authorizeRequest);

if (authorizedClient == null
        || authorizedClient.getAccessToken() == null) {
    throw new IllegalStateException(
            "Unable to authorize inventory client");
}

String tokenValue = authorizedClient.getAccessToken().getTokenValue();
~~~

**clientRegistrationRepository** and **authorizedClientService** are separately configured dependencies/beans. This snippet demonstrates how the manager acquires a token by registration + principal, not a full integration layer. In production, replace manual steps with lifecycle-managed beans/services and test token acquisition and security contexts.

**Principal** in the manager is the identifying key for the authorized client. With **client credentials**, use an appropriate stable service identity. Accidentally using each incoming user as the principal for a machine-to-machine grant can spawn unnecessary cache entries/token acquisitions and blur service identity with user delegation.

### 11.3. Servlet WebClient OAuth2 filter and reactive environments

In a **servlet** app with an `OAuth2AuthorizedClientManager`, Spring Security provides **ServletOAuth2AuthorizedClientExchangeFilterFunction** to integrate authorized clients with WebClient. Illustrative setup:

~~~java
import org.springframework.security.oauth2.client.web.reactive.function.client.ServletOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

var oauth2Filter =
        new ServletOAuth2AuthorizedClientExchangeFilterFunction(
                authorizedClientManager);

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .apply(oauth2Filter.oauth2Configuration())
        .build();

Mono<ProductDto> product = inventoryWebClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .attributes(
                ServletOAuth2AuthorizedClientExchangeFilterFunction
                        .clientRegistrationId("inventory-client"))
        .retrieve()
        .bodyToMono(ProductDto.class);
~~~

This example is for **servlet** applications using WebClient. For a full **reactive WebFlux** application, use **ServerOAuth2AuthorizedClientExchangeFilterFunction** and **ReactiveOAuth2AuthorizedClientManager**, never running a blocking manager carelessly on the event loop.

### 11.4. Default authorized clients risk leaking tokens

Some integrations allow setting **defaultClientRegistrationId** or resolving a **defaultOAuth2AuthorizedClient** from the security context. While convenient, if that WebClient calls multiple hosts, tokens can be attached to unintended requests.

For security-sensitive integrations:

1. Build a dedicated WebClient per **allowed upstream/origin group**.
2. Specify **clientRegistrationId** explicitly for operations requiring a token.
3. Never automatically reuse an incoming user's token when the business flow requires a service credential.
4. Validate redirects/hosts before sending credentials.
5. Write integration tests proving requests to other hosts **carry no Authorization header**.

### 11.5. Client credentials is not user delegation

A **client_credentials** token represents the application's own permissions per identity provider policy. If the inventory API requires **per-user permissions** or end-user auditing, use a grant/delegation flow matching the contract. Never attach a service-wide token to every request and assume upstream knows which user performed the action.

For **on-behalf-of/token exchange**, the authorization server may provide a controlled exchange flow; never forward an incoming user token directly to arbitrary downstreams with different audiences. Track the right credential source and tenant in both logs and token selection.

## 12. HTTP 401, 403, and WWW-Authenticate: Classify Before Requesting a New Token

When a resource server rejects a Bearer request, **HTTP status** and **WWW-Authenticate** are the two primary signals. Never conclude “Bearer token expired” from every 401 or “bad token” from every 403.

### 12.1. Missing or unaccepted credentials

The server may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory"
Cache-Control: no-store
~~~

A Bearer challenge without an error parameter often appears when the request **lacks authentication credentials**. Check whether the client actually sent a token, which registration provided it, and whether it called the right endpoint.

### 12.2. Invalid or expired token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
Cache-Control: no-store
~~~

**invalid_token** covers expired, revoked, malformed, or otherwise contract-invalid tokens. Never assume every `invalid_token` can be fixed simply by refreshing. If the token has the wrong audience or issuer, re-requesting with the same broken config causes an infinite 401 loop.

### 12.3. Valid token but insufficient permissions

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory", error="insufficient_scope", scope="inventory.write"
~~~

For example, the client sends an access token holding only **inventory.read** to an endpoint requiring **inventory.write**. The token has not necessarily expired; it lacks permission. The right response is checking **client registration, granted scopes, and authorization policy**—not endlessly retrying with the same token.

### 12.4. Common Bearer errors per RFC 6750

| Situation | Typical status in Bearer protocol | WWW-Authenticate / error | Action |
| --- | --- | --- | --- |
| No credentials supplied | **401** | Bearer challenge, usually without specific error. | Check token attachment/registration. |
| Invalid access token | **401** | **invalid_token**. | Bounded invalidate/reacquire if contract permits. |
| Insufficient scope | **403** | **insufficient_scope**, may name required scope. | Request proper permissions or deny; do not retry same token. |
| Malformed authentication request | **400** where appropriate | **invalid_request**. | Fix how the token/header is sent. |
| Authorization server rejects client | **Token endpoint** error | **invalid_client** or other OAuth endpoint error. | Fix client auth/secret; never send secret to resource API. |
| Invalid grant at token endpoint | Per OAuth token endpoint contract | **invalid_grant**. | Check grant/refresh/code validity and security flow. |

Statuses in the table describe **typical/RFC-specified** behavior, though proprietary APIs may use custom error bodies. Never build a parser relying solely on mutable text messages while ignoring standard status/headers.

### 12.5. 401 and 403 are not automatic refresh mechanisms

Upon receiving 401:

1. Verify the request sent a Bearer token to the intended API, not a redirected host or wrong URL.
2. Inspect the Bearer challenge; if `invalid_token` and the flow supports it, consider acquiring a fresh token.
3. Invalidate **only the token that was used**, without deleting a newer token just refreshed by another request.
4. Obtain a new token via a **dedicated token endpoint**, with timeouts and quotas.
5. Replay the operation only if safe, within deadline, and with a replayable request body.
6. Cap at **at most one reacquisition/replay** per policy on `invalid_token`, then report a structured error if 401 persists.

Upon receiving **403 insufficient_scope**, requesting a new token with the same old scopes is usually futile. Expanding scopes requires an authorization server/consent permission change, **not a normal network retry**.

### 12.6. Not every HTTP 401 is a Bearer challenge

A server might demand **Basic**, **Digest**, or another internal scheme, or return 401 due to a session cookie. Never call the token endpoint merely because a shared WebClient received status 401. Each **resource server origin and security scheme** needs its own configuration.

### 12.7. Never echo raw error_description into public APIs/logs

`WWW-Authenticate` may contain **error_description** or **error_uri**. Treat these as untrusted peer-supplied data when logging, displaying in dashboards, or returning public error responses. Keep status codes, allowlisted error codes, and correlation IDs; never log entire response bodies or headers containing sensitive data.

## 13. Retries, Refreshes, and Idempotency: Avoiding Duplicate Write Requests

**Token refresh/reacquisition** and **API request retry** are two separate operations:

~~~mermaid
flowchart TD
    A["Prepare business request"] --> B["Obtain valid token"]
    B --> C["Send HTTP request with Bearer"]
    C --> D{"Response / error"}
    D -->|2xx| E["Decode and return result"]
    D -->|"401 invalid_token"| F{"Refresh/replay allowed? Deadline remaining?"}
    F -->|Yes| G["Invalidate used token, obtain another token"]
    G --> H["Replay at most once per policy"]
    H --> I["Return final response, no refresh loop"]
    F -->|No| J["Return auth failure"]
    D -->|"403 insufficient_scope"| K["Return authorization failure"]
    D -->|"429 / 503"| L["Separate business retry policy if appropriate"]
    D -->|"Timeout / lost response"| M["Assess operation safety and unknown outcome"]
~~~

### 13.1. Idempotent GETs are easier to replay than POSTs

Suppose an inventory GET receives `401 invalid_token` **before business processing** at the API; obtaining a new token and retrying GET is usually safe within contract bounds. For an order-creation POST, however:

- A 401 might come from a proxy/filter before execution, but an application should never assume every layer strictly honors that contract.
- If the request body is a one-shot stream, replay may be impossible.
- If a response is lost after sending POST, the failure may not be `invalid_token`, and upstream may have committed.
- If POST replay is truly required, use a **server-supported** idempotency key and track outcomes.

**Never retry POST on every 401** or merely because a token appears close to expiration.

### 13.2. When should you acquire a new token before the request?

**Proactive reacquisition** is generally simpler than retrying after 401:

~~~text
now = 10:00:00
token expiresAt = 10:02:00
refresh skew = 45s

GET at 10:00:20 -> use current token.
GET at 10:01:30 -> acquire new token before sending.
~~~

Even when a token has not expired, the server can still reject it due to revocation, scope, audience, or other policy changes. Proactive refresh reduces expiry-driven 401s without eliminating the need for bounded `invalid_token` handling.

### 13.3. Access token rotation and concurrent requests

~~~text
T0: Cache holds T1.
T1: Requests A and B both fetched T1.
T2: A receives 401 invalid_token -> provider obtains T2.
T3: B receives 401 for T1.
T4: Provider sees cache already holds T2, does not delete T2.
T5: B can safely replay with T2 per policy.
~~~

Never hold a global lock across the entire business HTTP call; synchronize only **cache/token acquisition management**. If the provider manages multiple cache keys, synchronize per key so tenant A is never blocked by tenant B's refresh.

### 13.4. Token endpoint rate limits and retry storms

When thousands of requests simultaneously receive 401 on token expiry, letting each call the token endpoint can overload the authorization server into returning 429/503. A well-behaved provider:

- Allows at most one in-flight refresh/acquisition per cache key where appropriate.
- Lets other callers wait on that result with bounded timeouts.
- Applies backoff and jitter on transient token endpoint failures.
- Enforces timeouts and overall deadlines so requests do not hang indefinitely.
- Never retries `400 invalid_client` or bad secrets continuously.
- Never writes token responses into logs even on exceptions.

### 13.5. Retrying 429/503 is not a token refresh

If a resource API returns **429** or **503** with `Retry-After`, back off, honor the hint, and check idempotency; **do not request a new access token by default**. A new token does not eliminate server quotas and can overload the token endpoint as well.

A single request can encounter both **authentication** and **resilience** policies: concurrency caps, retries, bearer token caching, refresh logic, and request deadlines. Policies must clearly distinguish **token_acquisition_error**, **http_401_invalid_token**, **http_403_scope**, **http_429_rate_limited**, and **http_503_transient**.

### 13.6. Budgeting deadlines across both token acquisition and resource calls

Suppose a business operation has a 2-second SLA:

~~~text
T0: start getInventory.
  200ms: wait on token provider cache/refresh.
  100ms: pool acquire/connect.
  700ms: resource HTTP response.
  100ms: decode.
  Total 1,100ms, 900ms deadline remaining.
~~~

If the token endpoint took 1.9 seconds, do not start a 2-second resource GET assuming each leg stayed under its own local timeout. Track **remaining overall deadline** across token acquisition, HTTP requests, retries, and decoding.

### 13.7. Non-Bearer token types require different protocols

If the token response specifies a **token_type** other than Bearer, do not slap on **Authorization: Bearer** anyway and retry repeatedly. Some systems use **DPoP**, mTLS-bound tokens, or proprietary signed headers. Both the token provider and HTTP client must honor the contract; never coerce every token into Bearer simply because `setBearerAuth` is convenient.

## 14. Protecting Tokens Across TLS, Redirects, Proxies, Logging, and Multi-Tenancy

Bearer tokens can leak through many paths unrelated to compromising the authorization server. An HTTP client design must minimize **token exposure** end-to-end:

~~~mermaid
flowchart TD
    A["Secret store / OAuth token endpoint"] --> B["Application TokenProvider"]
    B --> C["HTTP client attaches Authorization to right origin"]
    C --> D["TLS / proxy / service mesh"]
    D --> E["Resource server checks audience/scope"]
    C --> F{"Risk points"}
    F --> G["Redirect to another host"]
    F --> H["Logging raw headers / traces"]
    F --> I["Exception dumps / debug dumps"]
    F --> J["Shared cache wrong tenant"]
    F --> K["Expired or leaked token"]
~~~

### 14.1. Every token has a specific transmission boundary

At the application boundary, enforce:

| Attribute | Rule |
| --- | --- |
| **Resource origin** | Send token only to scheme/host/port permitted by the registration. |
| **Audience** | Access token must target the intended API; never call Payment API with a Profile API token. |
| **Scope** | Request least privilege for the operation; never request admin scopes if only `inventory.read` is needed. |
| **Principal/subject** | Separate user tokens from service-account tokens. |
| **Tenant** | Never serve tenant A's cached token to tenant B. |
| **Expiry** | Never send expired tokens; handle clock skew and revocation. |
| **Redirect/proxy** | Never auto-forward Authorization to non-allowlisted hosts. |

An upstream may operate multiple subdomains within one organization. **Similar-looking domain names are not sufficient to share tokens.** Enforce exact audience and origin contracts rather than matching suffixes with naive string checks.

### 14.2. Redirects and credential forwarding

Example:

~~~http
HTTP/1.1 302 Found
Location: https://download.example-cdn.net/private-file
~~~

If the client initially called **https://api.example.com** with an inventory Bearer token, automatically copying **Authorization** to `download.example-cdn.net` can expose the token to a different origin.

Safe policy:

1. For requests carrying Bearer tokens, **disable automatic redirects** if not required.
2. When redirects must be followed, revalidate **scheme/host/port, TLS, allowlist, DNS/IP, and audience**.
3. Never forward Authorization to a new origin unless the token is explicitly authorized there and the contract requires it.
4. Never automatically copy **Cookie, Proxy-Authorization, or X-API-Key** to another destination.
5. Cap redirect hops; prevent loops and HTTPS-to-HTTP downgrades.
6. For SSRF-sensitive inputs, inspect resolved IPs after DNS lookup as well as proxy connections.

Many HTTP clients strip sensitive headers on cross-origin redirects, **but never rely on unverified defaults**. Library versions, request interceptors, follow-up policies, or custom redirect loops can alter that behavior.

### 14.3. Reverse proxies and TLS termination

An HTTPS connection to a reverse proxy may be decrypted at the proxy and forwarded upstream over another channel. When TLS termination is used, verify:

- Does the token appear in **proxy logs**?
- Does the proxy → resource server hop use TLS/mTLS or appropriate protection?
- Does the proxy strip Authorization before calling services that do not need the token?
- Are operator permissions restricted for reading traces and packet captures?
- Does a service mesh inject or forward identity headers unexpectedly?

**HTTPS on the first leg does not automatically make the entire internal path safe.** Threat-model every hop rather than merely setting `ssl=true`.

### 14.4. Tokens in memory, heap dumps, and crash reports

A Java `String` holding an access token can linger on the heap until GC; there is no guarantee it is wiped as soon as a method returns. Avoid creating unnecessary token copies via logs, `String` concatenation, or request event objects. Restrict access to **heap dumps**, crash reports, and debugging memory snapshots.

Never store access tokens in public config endpoints, actuator environments, metric labels, or serializable exception objects returned to users. For refresh tokens and client secrets, enforce even tighter secret-store, rotation, and access controls.

### 14.5. Header logging must redact at multiple layers

Even if the application logger redacts Authorization, other layers may still log it:

- HTTP wire logs.
- Reverse proxy access/error logs.
- Network gateway/service mesh telemetry.
- APM instrumentation.
- Retry debug logs.
- Exception messages containing request headers.
- Test failure dumps.

Configure redaction **before data is written**, not merely masked later in dashboards. In custom filters, never log **request.headers()** in full.

### 14.6. Avoid passing a client secret as Bearer

Integrations that confuse client ID/secret with tokens might send:

~~~http
GET /v1/inventory HTTP/1.1
Host: api.example.com
Authorization: Bearer real-client-secret-wrong
~~~

This sends the **wrong credential to the wrong endpoint**. The resource API may return 401, but the bigger hazard is that the client secret left the token-endpoint boundary and may now sit in the resource server's logs. Treat this as a **security incident**: assess secret exposure, revoke/rotate the secret, and fix the code.

### 14.7. Proxy-Authorization is not Authorization

**Proxy-Authorization** authenticates to an HTTP proxy; **Authorization** targets the origin server/request. Never use a resource server access token to authenticate to a proxy, or send proxy credentials in `Authorization` to a resource API.

When using a corporate proxy, configure separate proxy auth, TLS/CONNECT, and log redaction. If the proxy terminates TLS or intercepts certificates, ensure trust policies meet organizational security requirements.

## 15. Sender-Constrained Tokens: When Plain Bearer Is Not Enough

Bearer tokens are typically **replayable**: if a valid token is stolen, another party can attempt to use it. Mechanisms exist to bind token usage to **proof of key possession**, reducing the impact of token theft alone.

### 15.1. OAuth mTLS certificate-bound access tokens

With RFC 8705 certificate-bound access tokens, a token can be bound to the identity of a **client certificate**. The resource server checks that the caller actually presents the matching private key/certificate indicated by the binding. Copying the token string alone to a machine without the private key is insufficient.

Requirements:

- Client certificates/private keys are protected and rotated per policy.
- Proper TLS handshake and certificate validation.
- Both token endpoint and resource server understand certificate binding.
- Never equate “HTTPS is enabled” with “tokens are sender-constrained.”

**Some mTLS-bound access tokens are still sent via Authorization using the Bearer scheme** while the resource server additionally checks the TLS binding. Thus seeing “Bearer” in the header does not by itself tell you whether a sender constraint is enforced.

### 15.2. DPoP: proof-of-possession at the HTTP layer

**DPoP (Demonstrating Proof of Possession)** per RFC 9449 uses a signed proof bound to the HTTP request and client key. A DPoP-bound request may carry:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP example-access-token-not-real
DPoP: example-signed-proof-not-real
~~~

This structure is illustrative, **not a valid proof**. Real DPoP proofs require RFC-defined claims and signatures binding the HTTP method, URI, timestamp, token hash, and server-issued nonce when required. Never hand-assemble DPoP JWTs via string concatenation. Use supported libraries and enforce replay windows, key binding, and rotation.

### 15.3. DPoP/mTLS do not fix every security flaw

Sender constraints do not automatically protect against:

- Compromising both the token and the private key together.
- SSRF causing a legitimate HTTP client to send requests to the wrong destination.
- Overly broad scopes granted to a user/service.
- Resource server logic bypassing authorization policies.
- Application logs leaking PII or tokens inappropriately.
- Duplicate side effects from retrying a POST without idempotency.

Thus you still need **scope minimization, audience validation, TTLs, secure token storage, redirect policies, safe logging, and idempotency**.

### 15.4. When to consider sender-constrained tokens?

| Context | Consideration |
| --- | --- |
| Low-sensitivity API, short-lived token, well-protected network | Bearer over HTTPS may suffice per threat model. |
| High-privilege/financial API, elevated token-replay risk | Evaluate mTLS-bound or DPoP if both sides support it. |
| Architecture with proxy termination and multiple hops | Verify whether proof bindings are validated at the final resource server. |
| Mobile/public client | DPoP can mitigate certain token thefts, though key storage and threat modeling remain critical. |
| Legacy partner supporting Bearer only | Mitigate via TLS, least privilege, short TTLs, redaction, rotation, and anomaly monitoring. |

Never enable DPoP on the client when the server understands only Bearer; conversely, never downgrade a DPoP/mTLS-bound token to plain Bearer just to “make the API work.”

## 16. Practical Integration Scenarios

Suppose an ordering application integrates with three upstreams:

~~~text
Auth Service:
  https://auth.example.com
  Token endpoint /oauth2/token

Inventory Service:
  https://inventory.example.com
  GET /v1/inventory/{sku}
  Scope: inventory.read

Billing Service:
  https://billing.example.com
  POST /v1/charges
  Scope: billing.charge
~~~

### 16.1. Never share one token across all APIs

| Component | Token registration | Required audience/scope |
| --- | --- | --- |
| Inventory gateway | inventory-client | inventory-api / inventory.read |
| Billing gateway | billing-client | billing-api / billing.charge |
| Token acquisition client | Authenticates at auth server per grant | Never use a resource access token as a client secret |

If the authorization server explicitly supports a well-designed **multi-audience** scheme, a token may span multiple APIs. Never assume from two APIs sharing an issuer that an **inventory access token automatically works for billing**. Check specific audience, scope, and contracts.

### 16.2. Inventory GET gets 401 after token rotation

Suppose hundreds of concurrent requests fetched old token T1 and called inventory. One receives **401 invalid_token** because T1 was revoked:

1. Gateway classifies the 401 and Bearer challenge.
2. Provider checks whether the rejected token is still the currently cached token.
3. One call acquires new token T2; concurrent callers share that result where appropriate.
4. Safely retry the GET at most once if deadline permits.
5. If T2 is also rejected, do not re-enter a refresh loop.
6. Metrics separate **token_refresh_count** from **resource_401_count**.

If the provider issues T2 with the wrong audience again, the bug is in **registration/permissions**, not retry count.

### 16.3. Billing POST loses response after commit

~~~mermaid
sequenceDiagram
    participant App as Billing HTTP client
    participant API as Billing resource server
    App->>API: POST /v1/charges + Bearer + Idempotency-Key
    API->>API: Authenticate, authorize, commit charge
    API--xApp: Response lost due to reset/timeout
    App->>App: Record UNKNOWN state
    App->>API: Query charge status by key/id
    API-->>App: Confirmed result
~~~

A timeout or lost response **does not prove the server did not execute the transaction**. Even with valid tokens and retry policies, financial operations require a **server-supported idempotency key**, persistence of unknown outcomes, and reconciliation.

### 16.4. Worker mistakenly uses an ID token as Authorization Bearer

Suppose an app logs in a user and receives an ID token whose audience is `web-client`. A developer sends that ID token to the Inventory API, which returns 401:

- Never disable audience validation on the Inventory API to make the request pass.
- Never manually inject scopes into a JWT payload by editing JSON.
- Request an **access token with the right audience** for Inventory API through a valid grant/delegation flow.
- If the API requires user context, use a delegated access token rather than borrowing a service credential arbitrarily.

### 16.5. Token endpoint returns 503 while resource token is near expiry

A tricky scenario:

~~~text
10:00:00 token T1 has 90 seconds remaining.
10:00:15 token provider starts proactive refresh.
10:00:16 authorization server returns 503.
10:00:17 business request needs to call inventory.
~~~

Policy may allow continuing to use T1 **if its remaining lifetime covers the request** per contract, while reporting the refresh failure and performing bounded retries for token acquisition. Do not treat T1 as already expired merely because a proactive refresh failed; conversely, **never use T1 past expiry** to mask an authorization server outage.

For a request with a 1-second overall deadline whose token expires immediately after, do not block the main thread on a 30-second refresh attempt. Enforce timeouts/budgets and fail cleanly when no valid token is available in time.

### 16.6. Partner switches from JWT to opaque tokens

If the client merely **forwards the token string untouched** and uses `expires_in` from the token response, changing formats usually requires no gateway changes. If the client **decodes JWTs itself to extract scope/aud and make authorization decisions**, switching to opaque tokens breaks it. That signals business logic was placed in the wrong component.

The resource server must still validate tokens per the authorization server's contract. Never switch from JWT validation to “trust any opaque string” just to keep a client working.

## 17. Testing Bearer Headers and Token Lifecycles

A unit test mocking `TokenProvider` **does not prove the Bearer header is actually sent properly**. To inspect HTTP request structure, use a socket-based mock server such as **OkHttp MockWebServer** or **WireMock**. To test full OAuth token acquisition, add a stub token endpoint, realistic flow provider, and 401/403/429/503 failure cases.

### 17.1. JUnit 5 + MockWebServer verifying Authorization

Example using **MockWebServer 4.x**, plain HTTP over loopback for testing only:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class BearerHeaderIntegrationTest {
    private MockWebServer server;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void sendsBearerTokenOnlyAsAuthorizationHeader()
            throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("{\"stock\":3}")
                .addHeader("Content-Type", "application/json"));

        String syntheticToken = "synthetic-test-token";
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url("/v1/inventory/SKU-42").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Authorization", "Bearer " + syntheticToken)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        RecordedRequest received =
                server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(received);
        assertEquals("Bearer synthetic-test-token",
                received.getHeader("Authorization"));
        assertFalse(received.getPath().contains("access_token"));
        assertEquals("GET", received.getMethod());
        assertEquals(200, response.statusCode());
        assertEquals(1, server.getRequestCount());
    }
}
~~~

**This uses a synthetic credential** for testing only. Embedding dummy strings in tests differs completely from hardcoding production access tokens. Never use “partially masked” real tokens in recorded requests or fixtures: raw CI artifacts can still store them.

**This test proves header formatting, not token validity** against a real authorization server. Resource server JWT/opaque validation requires its own tests for issuer, audience, scope, expiry, and key validation.

### 17.2. Testing redirects do not leak Bearer to another host

Put an origin-protection test at the client level. Example verifying **JDK redirect policy NEVER**:

~~~java
@Test
void doesNotFollowCrossOriginRedirect() throws Exception {
    MockWebServer destination = new MockWebServer();
    destination.start();

    try {
        server.enqueue(new MockResponse()
                .setResponseCode(302)
                .addHeader("Location",
                        destination.url("/private").toString()));

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url("/redirect").uri())
                .header("Authorization", "Bearer synthetic-test-token")
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        assertEquals(302, response.statusCode());
        assertEquals(1, server.getRequestCount());
        assertEquals(0, destination.getRequestCount());
    } finally {
        destination.shutdown();
    }
}
~~~

Place this test method in **BearerHeaderIntegrationTest** above, since it reuses the `server` field initialized in `@BeforeEach`. The test proves **redirects are not followed**.

### 17.3. Unit testing token cache against concurrent refreshes

Based on **CachedTokenProvider** and **IssuedAccessToken** from section 10:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void concurrentCallsReuseOneFreshToken() throws Exception {
    Clock fixed = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    AtomicInteger tokenRequests = new AtomicInteger();

    CachedTokenProvider provider = new CachedTokenProvider(
            () -> {
                tokenRequests.incrementAndGet();
                return new IssuedAccessToken(
                        "synthetic-token",
                        fixed.instant().plusSeconds(3600));
            },
            fixed);

    ExecutorService executor = Executors.newFixedThreadPool(8);
    try {
        List<Future<String>> futures = new ArrayList<>();
        for (int i = 0; i < 32; i++) {
            futures.add(executor.submit(provider::getAccessToken));
        }

        for (Future<String> future : futures) {
            assertEquals("synthetic-token",
                    future.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, tokenRequests.get());
    } finally {
        executor.shutdownNow();
    }
}
~~~

This tests **one cache key inside one JVM**. With multiple application instances, each holds its own cache, so total token requests can exceed one. Distributed single-flight requires separate coordination and careful protection of refresh tokens/secrets in shared storage.

### 17.4. Testing invalid_token vs. insufficient_scope separately

A token-aware gateway should be tested against both responses:

~~~java
MockResponse invalidToken = new MockResponse()
        .setResponseCode(401)
        .addHeader("WWW-Authenticate",
                "Bearer realm=\"inventory\", error=\"invalid_token\"");

MockResponse insufficientScope = new MockResponse()
        .setResponseCode(403)
        .addHeader("WWW-Authenticate",
                "Bearer realm=\"inventory\", "
                        + "error=\"insufficient_scope\", "
                        + "scope=\"inventory.write\"");
~~~

Business tests should assert:

| Case | TokenProvider | HTTP attempts | Result |
| --- | --- | --- | --- |
| GET gets `401 invalid_token`, new token succeeds | Invalidates used token, reacquires once. | Max 2 per policy. | Returns GET result if replay is safe. |
| GET gets second 401 | No refresh loop. | Never exceeds 2. | Classified auth error. |
| Non-replayable POST gets 401 | Never blindly retries. | Per contract, usually 1. | Auth failure or unknown outcome if already sent. |
| `403 insufficient_scope` | Never endlessly reacquires same scopes. | 1. | Authorization failure. |
| `429 quota exceeded` | Never treats as expired token. | Retry only per `Retry-After`/deadline. | Rate-limited outcome. |
| `503 service unavailable` | Never fetches new token by default. | Backoff/attempts per business policy. | Transient upstream error. |

**Never rely on substring checks for `invalid_token`** as your sole production `WWW-Authenticate` parser: headers can contain multiple challenges/parameters, quoting, and escaping. Use an RFC-compliant parser/library or security integration that handles challenges properly.

### 17.5. Resource server tests differ from client header tests

A test can prove the HTTP client sends **Bearer synthetic-token** properly, yet that token is not necessarily valid. Resource servers need dedicated tests:

1. Missing token → 401 Bearer challenge.
2. Bad signature or unsupported algorithm → 401.
3. Expired `exp` or not-yet-valid `nbf` → rejected.
4. Untrusted **issuer** → rejected.
5. **Audience** targeting a different API → rejected.
6. ID token with an OIDC client audience → rejected as an API access token.
7. Valid access token missing scope → 403.
8. Token with right scope but wrong tenant/resource ownership → 403 or contract-defined response.
9. JWT key rotation/introspection failure → fail-closed or approved policy.
10. mTLS/DPoP-bound token lacking proper proof/binding → rejected.

These checks belong to **resource server/auth integration** and are not guaranteed by client-side `setBearerAuth` code.

### 17.6. Testing the token acquisition endpoint

A stub token endpoint should support testing:

- **200** with Bearer token and sufficiently long `expires_in`.
- **200** missing `access_token` or unsupported `token_type`.
- **400 invalid_client** or client authentication failure.
- **429 Retry-After** proving the provider does not retry immediately.
- **503** followed by recovery with bounded backoff.
- Slow headers; truncated body or connection reset.
- Clock skew and expiry shorter than a business call duration.
- Concurrent requests acquiring a token for the same registration.
- Stale 401 not deleting a newer token after rotation.
- Response body/token absent from logs and exceptions.

Run the mock token endpoint **separately from the mock resource server**. If both share one mock host and interceptor, tests can miss the token endpoint accidentally receiving the resource API's `Authorization`. Use **two servers/ports** or distinct stub origins to verify boundaries.

## 18. Bearer and Credential Isolation Test Matrix

| # | Scenario | What must be proven |
| --- | --- | --- |
| 1 | GET with valid Bearer access token | Proper Authorization header; response body consumed. |
| 2 | Client ID sent instead of access token | API rejects it; client ID never treated as a token. |
| 3 | Client secret sent instead of access token | API rejects it; test uses no real secret. |
| 4 | Refresh token attached to resource API | Rejected per contract; refresh tokens never used as access tokens. |
| 5 | ID token used instead of access token | Rejected due to token purpose/audience. |
| 6 | Opaque access token | Client does not force JWT parsing; header works. |
| 7 | JWT wrong issuer | Resource server rejects. |
| 8 | JWT wrong audience | Resource server rejects even with valid signature. |
| 9 | Expired JWT | Resource server rejects; provider refreshes beforehand when possible. |
| 10 | Read-only scoped token calling write | `403 insufficient_scope`; never retries same token infinitely. |
| 11 | Missing Authorization | 401 Bearer challenge when API requires token. |
| 12 | First `401 invalid_token` | Conditional reacquisition, one replay if safe. |
| 13 | 401 persists after reacquisition | Stops refresh loop; reports classified error. |
| 14 | 429 + Retry-After | Not treated as auth failure; rate and deadline respected. |
| 15 | 503 from resource API | Separate retry/backoff; no default token refresh. |
| 16 | Token endpoint 503 | Token provider backoff/timeout, no refresh storm. |
| 17 | Concurrent callers on nearly expired token | Single-flight refresh/cache per key. |
| 18 | Stale T1 request gets 401 after cache holds T2 | Never deletes T2. |
| 19 | Multi-tenant A/B | Never uses tenant A's token in B's request. |
| 20 | Cross-origin redirect | Token never reaches disallowed redirect target. |
| 21 | HTTPS → HTTP redirect | Never downgrades credentials to plaintext HTTP. |
| 22 | Absolute URI overriding baseUrl | Origin check stops sending token to unfamiliar host. |
| 23 | SSRF via redirected host/DNS | Policy inspects resolved destination and allowlist. |
| 24 | HTTP wire debug logging enabled | Authorization redacted before logging. |
| 25 | Failed request exception | Contains no token, secret, or sensitive raw response. |
| 26 | Proxy demanding Proxy-Authorization | Never confuses proxy credentials with resource Bearer. |
| 27 | Request to token endpoint | Resource Bearer interceptor never attaches token to it. |
| 28 | mTLS-bound token missing matching client cert | Resource server rejects per binding. |
| 29 | DPoP token missing proof/wrong HTTP URI | Resource server rejects. |
| 30 | Caller cancels during token acquisition | No subsequent business request past deadline; resources cleaned up. |
| 31 | POST loses response after commit | No duplicate side effects; status reconciled. |
| 32 | Token refresh with ultra-short `expires_in` | Provider avoids continuous looping and handles TTL/skew sensibly. |

### 18.1. You do not need all 32 cases in a single unit test

Split them across:

- **Unit tests:** cache keys, expiry, races, header construction, retry decisions.
- **Integration tests:** JDK/RestClient/WebClient/OkHttp over sockets, redirects, status challenges, and stub token endpoints.
- **Security tests:** resource server JWT/opaque validation, scope/tenant isolation, sender constraints.
- **Load tests:** concurrent refresh, 401 storms, token endpoint 429/503, pool saturation.
- **Operational tests:** redaction in logs/tracing/metrics, secret rotation, and certificate renewal.

Mocking a single 200 response does not prove a real access token will be issued with the right scope by the authorization server; asserting 401 alone does not distinguish **invalid token** from **insufficient scope**.

## 19. Observability: Measuring Authentication Without Leaking Credentials

Integration applications usually have two independent network channels:

1. **Token acquisition** to the authorization server.
2. **Business API calls** to the resource server.

Reporting both as generic “HTTP 401” without distinguishing sources can cause operators to refresh access tokens when **client credentials expired**, or rotate a client secret when the real problem is **missing scope at the resource API**.

### 19.1. Recommended metrics

| Metric | Scope | Purpose |
| --- | --- | --- |
| **token_acquire_success / failure** | Authorization server. | Track token endpoint and client authentication health. |
| **token_acquire_latency** | Authorization server. | Detect slow token endpoints. |
| **token_cache_hit / miss** | Token provider. | Distinguish cache issues from request rate to token endpoint. |
| **token_refresh_count** | Token provider. | Spot stampedes or overly short expiry config. |
| **token_refresh_failure** | Token provider. | Alert when the authentication dependency is failing. |
| **resource_http_401** | Resource server. | Detect invalid/missing Bearer or other challenges. |
| **resource_http_403** | Resource server. | Detect scope or authorization policy errors. |
| **resource_http_429 / 503** | Resource server. | Distinguish quota/overload from token expiry. |
| **replay_after_invalid_token** | Gateway. | Count safe replays after token reacquisition. |
| **replay_exhausted** | Gateway. | Detect persistent 401 loops. |
| **local_origin_rejection** | HTTP client. | Verify credentials are blocked from unfamiliar hosts. |
| **token_redaction_violation** | Security test/audit. | Alert if raw credentials appear in logs/tests. |

**Never place access tokens, client secrets, refresh tokens, ID tokens, raw user IDs, or unassessed token hashes** into metric labels. Token hashes can correlate activity across events and remain sensitive depending on the threat model.

### 19.2. A semantically sound request trace

~~~text
operation = inventory.getSku
upstream = inventory
oauth_registration = inventory-client
auth_scheme = Bearer
token_cache = HIT
token_expiry_bucket = 5m_to_15m
http_status = 200
attempt_count = 1
total_latency = 180ms
credential_value = REDACTED
~~~

When the token endpoint fails:

~~~text
operation = inventory.getSku
oauth_registration = inventory-client
token_cache = MISS
token_acquire_outcome = TIMEOUT
resource_request_sent = false
http_status = absent
failure_kind = token_acquisition_timeout
credential_value = REDACTED
~~~

These are two distinct cases. If the resource request **was never sent**, never label it “inventory HTTP 503” just because the token endpoint returned 503. Tracing should record separate spans/timings for token acquisition and the business HTTP call.

### 19.3. Sample debug runbook when 401s spike

1. Check whether **401 originates from the resource API or the token endpoint**.
2. Confirm whether requests actually attached Authorization Bearer **without printing the token value**.
3. Verify **expected client registration, tenant, audience, and scope**.
4. Inspect **WWW-Authenticate** for `invalid_token` or another challenge.
5. Check token expiry, clock skew, issuer, and key rotation on the resource server.
6. Compare token cache hit/miss ratios against token endpoint issuance counts.
7. Check whether any redirect/host override prevented the token from reaching the right destination.
8. With concurrent 401s, inspect for stale-token invalidation races.
9. If 401 persists after refresh, break the loop and investigate registration/authorization policies.
10. Never paste real tokens into tickets, Slack/chat, or email; use trace IDs and sanitized metadata.

### 19.4. When 403s spike, investigate permissions rather than expiry

A 403 usually stems from missing scope or business authorization:

- Did the operation change from **inventory.read** to requiring **inventory.write**?
- Was the client registration granted the new scope?
- Does the resource server validate tenant/owner properly?
- Is the API denying due to a policy/role/certificate binding beyond scope?
- Was the token actually minted for a different audience and mapped differently by the resource server?

Never upgrade scopes to **admin** just to make 403 disappear. Granted permissions must be governed at the authorization server and reviewed under least privilege.

### 19.5. When a client secret leaks

If a secret credential is accidentally sent to a resource API or written into logs:

1. Log the incident and leaked data type without copying the secret into the report.
2. Scope affected logs, CI artifacts, traces, heap dumps, and storage systems.
3. Revoke/rotate the secret or token per organizational policy; assess impact on active services.
4. Fix request header/origin policies and redaction.
5. Audit everywhere the credential may have been copied and notify per policy.
6. Add a regression test so it cannot recur.

**Deleting a log line from a dashboard does not purge all copies of the secret.** Logs and traces are often replicated across multiple storage backends.

## 20. Common Misconceptions and Anti-Patterns

| Misconception | Risk | Fix |
| --- | --- | --- |
| **An access token isn't a credential because it isn't a password.** | Leaking it still lets anyone use its permissions. | Protect Bearer tokens like short-lived secrets. |
| **Client ID equals client secret.** | Confuses public identifiers with secrets. | Separate registration metadata from authentication secrets. |
| **Putting client secret in the API's Bearer header.** | Exposes secret to the wrong endpoint. | Use client secrets only at the token endpoint per contract. |
| **Sending refresh tokens to resource APIs.** | Leaks long-lived credentials and fails requests. | Use refresh tokens only at the token endpoint. |
| **Sending ID tokens to call APIs because both are JWTs.** | Wrong audience/token purpose. | Use an access token intended for the resource API. |
| **Successful JWT decode means valid signature.** | Accepts forged or tampered tokens. | Resource server verifies signature/issuer/audience/type. |
| **Every access token is a JWT.** | Client breaks when provider issues opaque tokens. | Treat token strings as opaque; use expiry metadata. |
| **Same issuer implies same audience.** | Token for API A gets sent to API B. | Request tokens with exact `aud`/scope. |
| **Read scope grants access to every tenant.** | Cross-tenant data exposure. | Enforce resource-level authorization alongside scopes. |
| **Embedding real tokens in public source/configs.** | Exposes credentials via repos/CI. | Secret stores and token providers. |
| **Capturing a token at client init without updating.** | Token expires during long-running processes. | Expiry/skew-aware provider fetched at send time. |
| **Every 401 requires endless refreshing.** | Token endpoint storms, prolonged failure loops. | Inspect challenge, cap at one reacquisition/replay. |
| **403 means expired token.** | Futile retries, hides authorization defects. | Check `insufficient_scope` and business policy. |
| **429/503 means request a new token.** | Overloads token endpoint without clearing quotas. | Status-appropriate retry/backoff/rate limiting. |
| **Stale 401 wipes cached new token.** | Refresh stampedes, race conditions. | `invalidateIfCurrent(usedToken)`. |
| **Caching one token across all tenants.** | Cross-tenant credential leakage. | Cache by registration/audience/principal/tenant. |
| **WebClient filter calling `block()` on event loop.** | Stalls reactive I/O processing. | Use reactive providers or isolate blocking properly. |
| **Interceptor calling token endpoint through itself.** | Recursion or sending Bearer to wrong host. | Separate token client and credentials. |
| **Default OAuth client attaches token to every request.** | Leaks tokens to unrelated hosts. | Per-upstream client, explicit registration, origin checks. |
| **Bearer query parameter for debugging convenience.** | Query leaks into logs/history/referrers. | Use Authorization header over HTTPS. |
| **Assuming redirects always strip Authorization.** | Unwanted credential forwarding. | Disable/control redirects; test two origins. |
| **HTTPS at the client means every hop is protected.** | Proxy termination/logs can expose secrets. | Threat-model hops, redact, and secure internal TLS. |
| **Enabling trust-all certs to fix 401.** | Drops TLS security without fixing tokens. | Fix certificates/trust properly. |
| **Retrying POST after timeout means no side effect.** | Duplicate payments/orders. | Idempotency contract and reconciliation. |
| **Token lives until `exp`, so no expiry skew needed.** | Clock/latency races spike 401s. | Refresh proactively based on TTL. |
| **A 401 proves the token was revoked.** | Could be wrong issuer/aud/scheme/URL. | Inspect challenge and configuration. |
| **Unit test mocking header proves OAuth security.** | Resource server may lack signature/permission checks. | Add security/integration tests. |
| **Plain Bearer has proof-of-possession.** | Stolen tokens can be replayed. | Evaluate mTLS/DPoP sender constraints if needed. |

## 21. Implementation Checklist for Bearer-Authenticated HTTP Clients

1. **Identify the exact security scheme** of the API: OAuth 2.0 Bearer, API key, Basic, mTLS, DPoP, or proprietary.
2. **Distinguish client ID, client secret, password, access token, refresh token, and ID token** in data models and logs.
3. **Choose the right OAuth grant for the context**: client credentials for service identity or authorization code + PKCE for appropriate user delegation.
4. **Never use the password grant in new designs**; if a legacy system mandates it, assess risks and plan replacement.
5. **Send client secrets only to the authorization server/token endpoint** per the agreed client authentication method.
6. **Send access tokens only to the right resource server origin and audience**; validate absolute URL overrides and redirect targets.
7. **Use HTTPS with hostname/certificate validation**; never trust-all in production.
8. **Keep access tokens out of query strings, logs, traces, metrics, broadly readable heap dumps, and source code**.
9. **Request least-privilege scopes**, separating tokens per operation and multi-tenant principal.
10. **Choose a token provider with proper lifecycle and cache keys**; never use one global cache for multiple audiences.
11. **Use `expires_in`/expiry metadata and clock skew** to proactively reacquire tokens before expiry.
12. **Use single-flight acquisition under concurrent callers**; prevent token endpoint stampedes.
13. **Invalidate tokens conditionally** so stale 401s never evict newly rotated tokens.
14. **Separate the token-endpoint HTTP client from the resource HTTP client** to prevent interceptor recursion and credential leaks.
15. **Distinguish `401 invalid_token` from `403 insufficient_scope`** and parse `WWW-Authenticate` appropriately.
16. **Never refresh on every 401**; cap reacquisition/replays and stop if the new token is still rejected.
17. **Never confuse 429/503 with expired tokens**; honor `Retry-After`, backoff, jitter, and overall deadlines.
18. **Never retry POSTs lacking idempotency**; if outcome is unknown, query/reconcile per contract.
19. **Never block the Netty event loop** in reactive token providers/authorized client flows.
20. **Monitor token acquisition latency/cache/refreshes and resource 401/403 separately**, without raw token values.
21. **Test over real sockets** for Authorization headers, redirects, response bodies, 401 challenges, and token endpoints.
22. **Test the resource server** for issuer/aud/exp/scope, opaque/JWT, key rotation, and any bindings.
23. **Set timeouts and quotas for the token endpoint** as well as the resource API; never let a broken auth dependency hang the entire service.
24. **Evaluate mTLS-bound/DPoP** when token replay risk is high and both client and server support it.
25. **Design secret rotation/revocation and incident response** before going to production.

### Self-Check Questions

1. Is an access token a credential? How does it differ from a password or client secret?
2. Why shouldn't you use a client secret as a Bearer token when calling a resource API?
3. If an OAuth response includes a `refresh_token`, why shouldn't you send it to the inventory API?
4. Both an ID token and a JWT access token have three encoded parts; why aren't they interchangeable?
5. How must a resource server validate **audience** differently from **scope**?
6. Does successfully decoding a JWT mean its signature has been verified?
7. If a provider switches from JWT to opaque tokens, what should the HTTP client need to change?
8. With client credentials, how is the secret used at the token endpoint?
9. When should you use authorization code + PKCE instead of client credentials?
10. Is a WebClient filter attaching Bearer to every HTTPS host safe? Why or why not?
11. If an access token has `expires_in` of 60 seconds, how does a 45-second refresh skew affect cache hit rate and token acquisition rate?
12. Two callers with token T1 receive 401, and caller A already refreshed to T2; what should caller B do?
13. How do `HTTP 401 invalid_token` and `403 insufficient_scope` differ in policy?
14. When the inventory API returns HTTP 429 with `Retry-After`, should you immediately request a new access token?
15. Why can a redirect from the inventory API to a CDN on another host leak a Bearer token?
16. Does HTTPS guarantee tokens never appear in reverse proxy logs?
17. What do DPoP or mTLS certificate-bound tokens add over plain Bearer tokens?
18. A POST loses its response after sending a valid Bearer token: can you assume the transaction did not commit?
19. Is a MockWebServer test verifying the `Authorization` header enough to prove the token is valid?
20. Which metrics tell you whether a 401 storm stems from the token cache, bad registration, or resource authorization policy?

**Conclusion:** **Access tokens** differ from **usernames/passwords, client secrets, refresh tokens, and ID tokens** in purpose and destination, yet a **Bearer access token remains a sensitive credential** because anyone holding it can exercise its granted rights while valid. A reliable HTTP client design acquires tokens via the proper grant, caches and rotates them cleanly, sends tokens only to the right **origin/audience**, handles **401/403** semantically, avoids retrying side-effecting writes without idempotency, redacts tokens from logs, and tests both **authentication** and **authorization** over real HTTP traffic.

### References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — Bearer scheme, Authorization header, WWW-Authenticate, and security considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — OAuth roles, grants, access/refresh tokens, and token endpoints.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — modern OAuth security guidance and practices.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636) — PKCE and authorization code flows.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414) — token endpoints and provider metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) — JWT access tokens and profile requirements.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — JWT validation, algorithms, issuer/audience, and avoiding token confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — checking opaque/token state per contract.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) — token revocation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705) — mTLS-bound tokens and client authentication.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) — HTTP-layer proof-of-possession.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — ID tokens, authentication, and OIDC roles.
- [Spring Security — OAuth 2.0 Client (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html) — client registrations, authorized clients, and OAuth2AuthorizedClientManager.
- [Spring Security — OAuth 2.0 Client (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html) — reactive OAuth2 authorized client support.
- [Spring Security — OAuth 2.0 Resource Server (JWT)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) — issuer/JWT validation at resource servers.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient and HTTP request configuration.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive request/response and filters.
- [Java SE 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request headers, URI, and timeouts.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptor behavior.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — socket-based HTTP integration testing.
