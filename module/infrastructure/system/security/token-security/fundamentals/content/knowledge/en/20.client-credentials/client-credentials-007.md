# Token caching for service calls

A **Billing Worker** calls the **Invoice API** thousands of times per minute to sync invoices. On each API call, the worker needs an OAuth 2.0 **access token** issued via the `client_credentials` grant. If the worker calls the Authorization Server (AS) for a new token **before every request** to the Invoice API, the system incurs an extra round trip, higher latency, heavy load on the AS, and risks a **token-issuance storm** when many workers start at once. If the worker caches the token too long, it might send an **expired, revoked, or wrong-audience/scope** token.

**Token caching for service calls** means **reusing a still-valid access token for service-to-service (M2M) calls matching the same client/grant/resource/scope and security conditions**, rather than minting a new token on every call. A cache needs **accurate partitioning keys, conservative validity lifetimes, synchronized token acquisition, expiration/invalidation mechanisms, and safe error-handling strategies**.

Within the **Client credentials** chapter of the **Security Token Security Fundamentals** module, this lesson explains access token caching in Java/Spring, multi-replica, and microservice systems; placing it within the trust model of OAuth 2.0/OIDC, JWT/opaque tokens, issuer, audience, scope, storage, revocation, and risks of stolen/replayed bearer tokens. Key point: **caching is a client-side performance optimization, not a reason for the Resource Server to skip token or API permission verification**.

## 1. The `client_credentials` flow and why caching is needed

In OAuth 2.0 `client_credentials`, **the client uses its own credentials to request an access token for permissions granted by the AS**. This grant is commonly used by autonomous backends/workers/services, **not representing a newly logged-in human user**.

Roles:

| Role | In the example | Responsibility |
|---|---|---|
| **OAuth client** | Billing Worker | Authenticates to AS, obtains and caches access token, calls API |
| **Authorization Server (AS)** | `https://auth.example.test` | Authenticates client and grant policy, issues access tokens |
| **Resource Server (RS)** | Invoice API | Verifies access token and resource permissions |
| **Secret manager / KMS** | Client credential store | Protects client secret/keys; **does not replace the AS** |
| **Token cache** | Worker memory or designed cache layer | Reuses tokens within permitted scope and TTL |

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Billing Worker
    participant Cache as Token Cache
    participant AS as Authorization Server
    participant API as Invoice API
    W->>Cache: Token for client=billing, aud=invoice-api, scope=invoice:read?
    alt Cache miss or near expiration
        Cache-->>W: MISS
        W->>AS: POST /token, grant_type=client_credentials + client authentication
        AS->>AS: Check client, grant, scope, resource
        AS-->>W: access_token, token_type, expires_in
        W->>Cache: Store token with conservative context-bound TTL
    else Cache still valid
        Cache-->>W: HIT: access token for exact context
    end
    W->>API: Authorization: Bearer access token
    API->>API: Check issuer, aud, exp, scope, and object permissions
    API-->>W: Policy-compliant result
~~~

**Distinguish clearly:** the AS decides **which permissions the token receives**; the client cache decides **which unexpired token copy to reuse**; the RS decides **whether the request is permitted**. A valid cache hit does not guarantee the RS will accept the token if it was revoked, the issuer changed, or business policy updated.

### Token endpoint example

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=invoice%3Aread
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-redacted>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "invoice:read"
}
~~~

Here `expires_in=900` is the **remaining token validity duration in seconds** per the OAuth token response, equivalent to **15 minutes** relative to issuance. The client still needs a safety buffer rather than using the token right up to the final second.

**RFC 6749, Section 4.4.3 states that a refresh token should not normally be issued with `client_credentials`.** When a token expires, the confidential client can **re-authenticate with the AS** to obtain another access token. Never design a refresh token loop for M2M by default merely because user-login flows use refresh tokens.

## 2. Which tokens to cache, and what NOT to cache?

| Data | Nature | Recommended management |
|---|---|---|
| **M2M access token** | Bearer/sender-constrained string, typically short TTL | Cache by client + audience + scope + binding with explicit expiry |
| **Client secret** | Confidential client credential, potentially longer-lived than access tokens | Secret manager / workload identity; bounded caching and policy-driven rotation |
| **Private key for `private_key_jwt` or mTLS** | Client cryptographic credential | KMS/HSM/keystore or appropriate signer handle; prefer non-exportable keys |
| **Refresh token** | Typically used in user-involved grants, if issued by AS | Protect rotation/reuse detection/transactions; **do not assume it exists in `client_credentials`** |
| **OIDC ID token** | Authenticates user to relying party/client | Never use as a bearer access token to call business APIs |
| **AS JWT signing key** | Issuer key used to mint tokens | Managed by AS; M2M clients have no business fetching this key |
| **JWKS public key** | Public key for RS to verify JWTs | RS may cache per rotation rules/policies, **separate from client access token cache** |
| **Opaque introspection `active`** | Token status queried from AS by RS | **RS-side** cache, can introduce revocation propagation lag; not a client API-call token cache |

The **client-side** token cache holds access tokens used to call the RS. An **opaque token** is equally cacheable even though the client cannot parse its claims. A **JWT access token** is cacheable too, yet **never rely on decoding an unverified JWT yourself to decide permissions or extend TTL**.

### What in the token endpoint response can the client trust?

The client must verify the response arrives from the **configured AS authenticated over TLS**, with required fields and a supported token type. The `expires_in`/expiration value is used by the trusted OAuth library to govern caching; for JWTs, `exp` can provide an additional conservative bound when parsed and verified properly. **Never assume every token is a JWT** or that every token includes a `refresh_token`.

## 3. Cache keys must represent the exact token-issuance context

A dangerous bug is caching globally under the `client_id` string and reusing that token across all APIs:

~~~text
BAD:
  tokenCache["billing-worker"] = token_for_invoice_api

Later:
  billing-worker calls payment-api
  -> mistakenly forwards invoice-api token to payment-api
~~~

**A cache hit is safe only when the request needs the exact same access-token context.** Key dimensions:

| Key dimension | Why distinguish? |
|---|---|
| **Issuer/AS** | The same client ID on two issuers does not represent the same registration/trust domain |
| **Client registration/verified client identity** | Never share tokens between clients with differing permissions |
| **Grant type** | `client_credentials` differs from user-delegated tokens or token exchange |
| **Resource/audience** | Tokens meant for Invoice API must not be mistakenly sent to Payment API |
| **Scope set** | `invoice:read` differs from `invoice:approve`; never mix permissions |
| **Tenant / policy context** | If the AS issues distinct tokens per verified tenant/context, partition accordingly |
| **Token binding/sender key** | DPoP-bound or mTLS-bound tokens must match the sender's key/certificate |
| **Credential/policy version (if applicable)** | When client credentials or grants change, invalidation may be needed to drop out-of-policy tokens |

Illustrative cache key:

~~~text
TokenCacheKey {
  trustedIssuer:     "https://auth.example.test"
  clientRegistration:"billing-prod"
  grantType:         "client_credentials"
  resource:          "https://api.example.test/invoices"
  scopes:            ["invoice:read"]
  tenantContext:     "tenant-a"       // only when grant truly separates tenants
  senderBindingKey:  "cert-thumbprint-or-key-id-if-bound"
}
~~~

Values above illustrate the model; cache keys should never contain **plaintext access tokens, client secrets, or private keys**. Sort/canonicalize the **scope set** consistently and use resource identifiers matching AS configuration; do not treat `scope=read write` and `scope=write read` as two separate token acquisitions if they carry identical semantics, unless the profile specifies otherwise.

**Never use the cache to alter audience implicitly.** If the AS issued a token with `aud=invoice-api`, a gateway rewriting host/path does not change the `aud` claim. Payment API RS must reject tokens not meant for it; the client must request a distinct access token with the permitted resource/audience.

### When does a cache key NOT need a tenant?

If a client credentials token is issued **for a shared service identity**, while tenant/owner checks are enforced separately at the API, do not blindly treat a caller-supplied tenant as a "trusted factor" in the grant. Include tenant in the cache key only when the AS **genuinely issues distinct tenant-scoped tokens** and the app has verified permission to select that tenant. **Never take a self-asserted `tenant_id` query parameter to pick another tenant's cached token**.

## 4. TTL: use `expires_in`, yet expire earlier

A token with `expires_in=900` does not mean the client should fire requests at second 899. Multiple latency sources exist:

- Network latency from client to RS and time until the RS starts validating the token.
- Clock skew between AS, client, and RS.
- Queuing/retries/backpressure in workers and gateways.
- Token minting occurred before the client finished receiving the token response.
- Tokens may be revoked early per policy.

**Principle:** Never initiate a new request with an expired or **nearly expired** token. Compute cache expiry **conservatively**.

### Simple formula

Suppose when the client receives the token response, the AS reports duration `expires_in = T`. Set `safety_margin = Δ` (e.g., 60 seconds; illustrative value depending on the system). Cache the token for at most:

\[
TTL_{\text{cache}} = \max(0,\; T - \Delta)
\]

With a 900-second token and a 60-second margin:

~~~text
Token response:             expires_in = 900 s
Safety margin:              60 s
Local cache usable window:  up to ~840 s
When <= 60 s remain:        request a new token before the next call
~~~

Implementations should account for when the token was issued, time elapsed before receiving the response, and the library's clock behavior. A conservative approach computes from the **start time of the token request**, adds `expires_in`, and subtracts the margin; alternatively, use `expiresAt` from a trusted OAuth library minus a margin. If the response reports a TTL shorter than the margin, caching may be **unusable** and the client needs a different policy — never set negative TTLs or exceed AS limits.

### Cache TTL vs `exp`, `Cache-Control`, and `max-age`

| Value | What does it govern? |
|---|---|
| OAuth `expires_in` | Duration the AS announces the access token remains valid |
| JWT `exp` | Timestamp after which the token **must not be accepted by the RS** per standards and clock-skew rules |
| Local cache deadline | When **the client stops using this token** for new requests, usually earlier than expiry |
| HTTP `Cache-Control: no-store` at token endpoint | Prevents generic HTTP intermediaries/clients from unsafely caching token responses |
| CORS `Access-Control-Max-Age` | Caches **CORS preflight**, unrelated to token lifetimes |
| RS introspection cache TTL | Duration an RS may reuse a token-status check result; affects revocation lag |

**Never use a CDN's HTTP response cache to store access tokens returned by `/token`.** "Token cache" here means **controlled in-memory/credential storage inside the OAuth client**, not public HTTP caching.

### Early refresh and jitter

If 200 pods all obtain tokens at 12:00, all 200 could expire at 12:15 and refresh simultaneously at 12:14. To avoid herds:

- Give each pod a **small jitter** around the refresh point (within the safe window).
- When multiple requests inside **one process** see a nearly expired token concurrently, use **single-flight** so only one request calls the AS.
- When cross-replica synchronization is needed, use distributed coordination with TTL/fencing commensurate with risk; do not rely solely on per-pod Java `synchronized`.
- Apply rate limits/backoff toward the token endpoint and alert on abnormal issuance spikes.

**Jitter must never push a token past expiry.** Any randomized refresh time must stay **before the safe deadline**, never allowing expired tokens to be used.

## 5. Cache hit, miss, near-expiry, and invalidation

A simple yet sound token cache needs an explicit state model:

~~~text
EMPTY        No token yet for this context
VALID        Token is usable within safety margin
REFRESHING   One task is acquiring a new token
STALE        Token passed usable window; do not initiate new requests
INVALIDATED  Token evicted due to revocation, invalid_token, or credential/policy change
~~~

~~~mermaid
flowchart TD
    R["Service needs to call Resource Server"] --> K["Look up cache by full context"]
    K --> V{"Token still usable?"}
    V -- "Yes" --> U["Use cached token; call API"]
    V -- "No" --> L{"Fetch already in flight for this key?"}
    L -- "Yes" --> W["Await same single-flight result"]
    L -- "No" --> F["One requester fetches access token from AS"]
    F --> A{"AS issues valid token?"}
    A -- "Yes" --> S["Store token + conservative deadline"]
    S --> U
    A -- "No" --> E["Do not call API with expired token; handle AS error"]
    W --> T{"Result usable?"}
    T -- "Yes" --> U
    T -- "No" --> E
~~~

### When to invalidate?

1. **Local cache deadline reached** or token expired: discard old copy, acquire a new one.
2. **RS returns `401` with bearer challenge `invalid_token`**: invalidate **that exact cache entry/token** and acquire a new token within retry bounds.
3. **Client credential/grant revoked or rotated**: evict cache per policy; do not assume already-issued tokens automatically invalidated merely because a secret changed.
4. **Issuer, resource/audience, scope, DPoP key, or mTLS cert changed**: the old token no longer matches the new context.
5. **Token leak investigation**: stop using the suspected token client-side and coordinate revocation at the AS/RS when supported.

**Never invalidate the entire cache just because an API returned `403`.** `403 insufficient_scope` or object-level authorization denials normally indicate **the token lacks permissions**, not that it expired. Requesting a new token with the same grant/scope usually just loops, increasing load or masking authorization bugs.

## 6. Which HTTP errors should and should not trigger fetching a new token?

| Response from RS | Likely cause | Client behavior |
|---|---|---|
| **`200/201/204`** | API succeeded | Keep token per TTL and context |
| **`401` + `WWW-Authenticate: Bearer error="invalid_token"`** | Token expired/revoked/invalid | Invalidate **that exact entry**, optionally fetch new token and retry **boundedly** |
| **`401` due to wrong issuer/audience/token profile** | Misconfigured AS/RS/resource | Do not loop infinitely; detect misconfiguration and alert |
| **`403` + `insufficient_scope`** | Grant lacks required scope | Do not self-escalate scope; update policy/registration with approval |
| **`403` object/tenant permission** | Client disallowed on specific data | Reject per business logic; do not refresh to bypass permissions |
| **`429`** | RS quota/rate limit | Respect `Retry-After`, backoff/jitter; do not fetch new token by default |
| **`500/502/503/504`** | App/network/downstream error | Retry request per idempotency policy; do not assume token is bad |
| **TLS/DNS error** | Connectivity/endpoint trust failure | Never skip TLS checks or redirect token to arbitrary hosts |

**Retries are not safe for every HTTP method.** For idempotent `GET`s, retrying once with a fresh token is usually safe. For `POST`s creating transactions or payments, you must know **whether the server already processed the operation**, whether an **idempotency key** exists, and at which phase the error occurred. Never double-submit side-effecting POSTs just because a token refreshed.

### What if the token endpoint returns an error?

| OAuth/token endpoint error | Common meaning | Response |
|---|---|---|
| `invalid_client` | Invalid credential/client authentication | Alert, check secret/key/cert/registration; **never hot-retry** |
| `unauthorized_client` | Client disallowed from grant | Fix permissions/config, never drop client auth |
| `invalid_scope` | Invalid or over-privileged scope | Fix config/consent/policy; never guess broader scopes |
| `invalid_request` | Malformed form/body/grant | Fix protocol; never keep retrying identical broken requests |
| **HTTP 429** | Rate limit at AS/edge | Backoff with jitter and honor `Retry-After` if present |
| **HTTP 503/timeout** | AS temporarily unavailable or response lost | Use **still-valid** cached token if policy permits; otherwise fail safely with bounded retries |

## 7. Single-flight: preventing 100 threads from hitting `/token` together

Suppose Billing Worker handles 100 concurrent requests. An expired cache entry causes all 100 threads to see a miss; if all call the AS, the system fires 100 token requests just to obtain **the exact same kind of access token**.

### Unsafe model

~~~text
T0: token cache key=K expires
T1: threads 1..100 all read MISS
T2: all POST /token
T3: AS signs 100 tokens, potentially triggering rate limits
T4: whichever thread finishes last overwrites the token cache
~~~

### Single-flight model

~~~text
T0: token K nears expiration
T1: thread 1 wins right to fetch K
T2: threads 2..100 await the same Future/Promise for K
T3: thread 1 receives new token, caches with conservative TTL
T4: remaining threads share the new token while usable
~~~

**Single-flight must be scoped per cache key**, not lock the entire token service. If the worker calls both Invoice API and Payment API with distinct resources, the two token acquisitions can proceed independently. A global mutex throttles throughput and causes unnecessary head-of-line blocking.

### What if the AS issues different tokens to different instances?

Given the same client credentials grant, each instance may hold its **own token** for the same client and resource. That is completely valid. **Not every pod needs to share the exact same token string**. Per-process caching avoids centralizing secrets, simplifies ownership, and suffices for moderate replica counts.

Under heavy multi-region/auto-scaling loads, issuance counts can climb; then consider a protected distributed cache/lease or startup jitter. However, sharing bearer tokens across workloads **expands where tokens are exposed** and can break sender-binding, so weigh risks before optimizing.

## 8. Local cache, shared cache, or no cache?

| Strategy | Pros | Limitations and conditions |
|---|---|---|
| **No cache** | Simple logic flow, no long-lived client token retention | Wastes AS capacity, high latency, risks quota/issuance storms; avoid by default for busy APIs |
| **Per-process memory cache** | Fast, minimal dependencies, minimal secret sharing | Each pod fetches its own token, lost on restart; needs single-flight |
| **Protected distributed cache** | Can cut token issuances across replicas | Stores bearer tokens out-of-process; IAM/TLS/encryption/TTL and context partitioning must be strict |
| **Internal token broker/sidecar** | Centralizes token/credential issuance and policy, reduces code duplication | Broker becomes a critical trust boundary needing identity, isolation, and rate limiting |
| **OAuth framework token cache** | Less custom code, leverages built-in refresh/expiry logic | Must understand the framework's cache keys/principals, storage, concurrency, and error semantics |

**A sensible default** for modest-scale M2M services is **per-process memory caching + safety margin + single-flight + backoff**. Expand to shared caches/brokers only when real throughput/availability needs and the threat model justify it.

### Shared caches can leak tokens across tenants/pods

If using Redis/a distributed cache:

- Every key must distinguish issuer/client/resource/scope/tenant and sender binding.
- Redis/transport requires TLS/ACLs, encryption at rest/backups where applicable, retention policies, and blocking dumps/debug access.
- Never let one Redis role read tokens for all tenants when workloads require tenant isolation.
- Redis TTL must be **less than or equal to the usable deadline**, never a long default TTL.
- Never log/copy tokens to message buses or metric labels.
- When using DPoP/mTLS, share tokens only with instances **capable of producing matching proofs with the same key/cert**; otherwise sharing is useless or broken.

### Consistency when using distributed locks

Locks/leases need timeouts, fencing/versioning, and crash handling. A pod crashing after fetching a token but before writing to cache must not wedge the cluster forever. An expired lock must not overwrite newer results when versioned. Never accept a token from a cache entry lacking reliable expiry or context metadata simply because "Redis returned a value."

## 9. Java/Spring Security: using OAuth2 Authorized Client Manager

With Spring Security 6.x, caching **client credentials** tokens does not require building an OAuth token client from scratch. You can use **`OAuth2AuthorizedClientManager`**, `OAuth2AuthorizedClientService`, and the `clientCredentials()` provider. These components manage an **authorized client** per client registration/principal and acquire access tokens when needed.

### 9.1. Registering the M2M client

**Illustrative** configuration example for Billing Worker:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          billing-as:
            token-uri: "https://auth.example.test/oauth2/token"
        registration:
          invoice-m2m:
            provider: billing-as
            client-id: "billing-worker"
            client-secret: "<inject-at-runtime-from-secret-manager>"
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - invoice:read
~~~

**Never commit real client secrets to YAML/Git.** Placeholders are replaced at runtime by externally managed credentials, workload identity/KMS/secret managers. If the AS supports stronger methods (e.g., `private_key_jwt` or mTLS), configuration and client providers will differ.

`token-uri` must come from a **trusted AS**, using HTTPS and certificate validation. Requested `scope` must stay within permissions granted to the client. To send `resource` per **RFC 8707**, ensure the AS supports it and the **OAuth client library transmits the parameter**; configuring `scope` does not automatically add a resource indicator.

### 9.2. `AuthorizedClientServiceOAuth2AuthorizedClientManager`

In services running outside user HTTP requests (scheduled jobs, message consumers), `AuthorizedClientServiceOAuth2AuthorizedClientManager` is generally more suitable than a request/`HttpSession`-bound manager.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class ServiceOAuth2Config {
    @Bean
    OAuth2AuthorizedClientManager serviceAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
~~~

Invoke the manager with a **stable principal** representing the **workload** (not a random user per job):

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.core.OAuth2AccessToken;

final class InvoiceAccessTokenSupplier {
    private final OAuth2AuthorizedClientManager manager;

    InvoiceAccessTokenSupplier(OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    String accessToken() {
        OAuth2AuthorizeRequest request =
            OAuth2AuthorizeRequest
                .withClientRegistrationId("invoice-m2m")
                .principal("billing-worker")
                .build();

        OAuth2AuthorizedClient client = manager.authorize(request);
        if (client == null || client.getAccessToken() == null) {
            throw new IllegalStateException(
                "No authorized OAuth client for invoice-m2m");
        }

        OAuth2AccessToken token = client.getAccessToken();
        return token.getTokenValue();
    }
}
~~~

**Illustrative example, not a standalone runnable app:** Requires Spring OAuth2 Client dependencies, `ClientRegistrationRepository`, and an appropriate `OAuth2AuthorizedClientService`. Boot may auto-configure some beans; avoid creating conflicting duplicate beans if the app already defines them. `OAuth2AuthorizedClientService` may use **in-memory** storage per process or custom persistence, and cache entries are typically keyed by client registration + principal.

Important limitations:

- The manager/provider handles authorized-client lifecycle/expiration, yet **does not guarantee single-flight across concurrent requests in every process/setup**. Check the concurrency semantics of your exact version and add coordination when needed.
- `principal("billing-worker")` is a **logical key managing the authorized client**, not a logged-in user's identity. If the app needs separate tokens per tenant/resource, **partition accordingly**, never letting one shared principal cause distinct contexts to overwrite each other.
- Returning a `String` access token puts the credential in memory; never log/trace the value or pass it in URLs.
- When a Resource Server requires a **specific token audience/resource**, verify the AS issues tokens with that audience. Default registration `scope` does not automatically satisfy every resource policy.
- `ClientRegistration` typically represents one set of client authentication credentials; when rotating secrets/keys, design manager/token cache invalidation and reload per policy.
- With DPoP or mTLS token binding, the request pipeline must supply the matching proof/key/cert. **This Bearer example does not automatically support sender-constrained tokens.**

### 9.3. When should you build a custom `TokenProvider` wrapper?

If your system uses specialized token endpoint features (resource indicators, custom client assertions, token exchange, token brokers) or needs strict single-flight per cache key, wrap a trusted OAuth SDK in a thin adapter layer.

**Never reimplement the entire OAuth protocol** just to add caching: leverage libraries for token requests, client authentication, parsing, error handling, TLS, and credential rotation; add only the missing **cache policy and concurrency** controls.

## 10. Pseudocode for a context-keyed single-flight token cache

The design below separates **selecting context, fetching tokens, storing with a deadline, and handling invalidation**. It illustrates invariants without replacing a production implementation:

~~~text
function getToken(context):
    key = trustedCacheKey(
        issuer=context.trustedIssuer,
        client=context.verifiedClientRegistration,
        grant="client_credentials",
        audience=context.permittedResource,
        scopes=sortedAndCanonicalized(context.approvedScopes),
        tenant=context.verifiedTenantIfApplicable,
        senderKey=context.actualSenderBinding
    )

    entry = cache.get(key)
    if entry exists and entry.usableBefore > monotonicNow():
        return entry.accessToken

    future = inFlight.computeIfAbsent(key, () => {
        // Only one caller executes the grant request per key
        tokenResponse = oauthClient.requestClientCredentials(
            trustedEndpointFor(key.issuer),
            credentialFor(key.client),
            key.audience,
            key.scopes
        )

        if tokenResponse.invalid or tokenResponse.expiresIn <= 0:
            fail without storing token

        deadline = conservativeDeadline(
            tokenResponse.expiresIn,
            localRequestStartTime,
            safetyMargin,
            clockAndNetworkBudget
        )

        cache.put(key, tokenResponse.accessToken, deadline)
        return tokenResponse.accessToken
    })

    try:
        return future.awaitWithinBoundedTimeout()
    finally:
        inFlight.removeIfSame(key, future)
~~~

A production implementation must:

- Prevent **double fetches** when threads miss concurrently and ensure exceptions do not leave hung futures.
- Use a **monotonic clock** for in-process durations; handle `expiresAt`/epoch timestamps from SDKs properly when computing limits.
- Bound `await` timeouts and perform cancellation/cleanup when the AS is unresponsive; never hold per-key locks indefinitely.
- Never keep cached tokens outside verified contexts, and never use a newly fetched token whose response type/scope violates contract.
- When 401 invalidation happens concurrently with a new token refresh, avoid deleting the **new** token merely because a late failure arrived for the **old** token.

### Conditional invalidation by token identity

~~~text
Cache K currently holds A1.
Request R1 uses A1 and is awaiting the API.

Meanwhile:
  another thread refreshes -> cache K now holds A2.

R1 receives 401 invalid_token (for A1).

WRONG:   cache.delete(K)               // accidentally deletes A2
RIGHT:   cache.deleteIfValueIs(K, A1)  // invalidates only the failed entry
~~~

In production, use an **internal version/token ID** or compare-and-set instead of logging/comparing plaintext tokens unnecessarily. This is a common race condition even when normal refreshes are single-flighted.

### Is stale-while-revalidate safe?

In web content caching, `stale-while-revalidate` tolerates slightly stale data. For **access tokens**, never interpret "stale" as **sending an already-expired token to the API while refreshing**. If a token is still within the AS/RS acceptance window yet past the **early-refresh threshold**, the client may keep using it temporarily **only if policy allows**, accounting for request latency and confirming no revocation/invalidation flag is set.

Once a token has expired or is known revoked, **never** keep sending it to the API merely for uptime. Security outweighs skipping validity checks.

## 11. JWT, opaque tokens, and revocation with caching

An M2M access token can be a **JWT**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "billing-worker",
  "aud": "invoice-api",
  "client_id": "billing-worker",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "token-illustration-001"
}
~~~

This is an **illustrative payload only**, unsigned; exact presence of `sub` or `client_id` depends on the token profile/AS. In `client_credentials`, the subject is not necessarily a human user; do not infer a nonexistent user context from claim names.

Invoice API must verify signature/trusted keys, issuer, audience, token type/profile, expiry, and scope, then check business permissions. If using an **opaque access token**, the RS can call introspection per **RFC 7662** to obtain `active` and relevant context. **Client token caching never causes the RS to implicitly trust tokens**.

### Revoking tokens while the cache holds an old copy

Suppose Billing Worker cached A1 with 5 minutes left. The Security Team disables the grant/client credential on the AS. There are three distinct points:

~~~text
T0: AS issues A1, client caches token until T0+14 minutes.
T1: AS revokes grant/client credential.
T2: Worker still holds A1 in memory.
T3: RS may or may not accept A1 depending on how RS checks revocation.
~~~

**Revoking a client credential or clearing the client cache does not mean every RS immediately stops accepting already-issued access tokens.** With offline-verified JWTs, A1 can remain valid until `exp` unless the RS checks a denylist/grant version/equivalent state. With opaque tokens via introspection, revocation enforcement depends on RS status caching.

Client-side caches should support **invalidation mechanisms** after credential rotation/revocation or security incidents, yet that is a **supplementary control**. The AS and RS must enforce required revocation policies themselves.

### What if a JWT has `exp` shorter than `expires_in`?

The client must never pick the later timestamp. If a trusted library reports both `expiresAt` and `expires_in`, use the **earliest verified boundary** plus a safety margin. Never parse an unverified JWT payload from an untrusted source to self-compute a "guaranteed" TTL, as the client is not the RS's policy authority.

## 12. Caching sender-constrained access tokens

In bearer mode, possessing the access token string suffices to call the API while valid. With **sender-constrained** tokens, requests must also present matching key/certificate proof.

| Token type | On reuse from cache | When shared to another pod |
|---|---|---|
| **Bearer access token** | Uses token string matching audience/scope/TTL | Another pod with the token string can also use it if accepted by RS; **increases exposure** |
| **DPoP-bound token** | Every request needs a DPoP proof signed with the **private key** matching the token binding | A pod lacking that key **cannot use it**; never copy keys recklessly just to share a cache |
| **mTLS certificate-bound token** | Requests must use the certificate/private key matching RS binding | A pod with a different certificate is rejected; determine mTLS termination and binding check points |

With **DPoP (RFC 9449)**, the cache key must include the **public-key thumbprint or key identity** and AS policy. Each call to the RS requires a fresh proof matching method, URI, and access token (fields such as `htm`, `htu`, `iat`, `jti`, `ath`), plus nonce/replay controls when applicable. **Never cache a DPoP proof JWT for reuse across all requests like an access token**, because proofs are typically bound to specific requests with tight time/anti-replay windows.

With **mTLS certificate-bound access tokens (RFC 8705)**, client/certificate binding is part of token authorization. If a gateway terminates mTLS and forwards the token to a backend using a different cert, proper binding verification and trust contracts are needed so the downstream hop's cert is not mistaken for the original caller's cert.

**PKCE is not required for the `client_credentials` grant** because there is no browser-mediated authorization code to protect; DPoP/mTLS client authentication/token binding serve different purposes. Never add `code_verifier` to an M2M token request thinking it makes the token safer.

## 13. Client credential rotation and cache partitioning

For an M2M client, credentials may be a **client secret**, private-key JWT, or certificate. When rotating credentials:

1. Generate/register the new credential with the AS using supported methods.
2. Distribute the new credential to the exact workload via secret manager/KMS/keystore.
3. Update the token-acquisition client and verify the AS issues new tokens with right scope/audience.
4. Invalidate cache entries per policy and ensure new requests use matching credentials/bindings.
5. Disable the old credential on the AS once cutover is safe; verify remaining instances.
6. Assess **previously issued access tokens**: they may still be valid at the RS if unrevoked and before `exp`.

### Do not blindly tie all tokens to credential versions

A bearer access token issued before a **client secret** rotation may stay valid for its remaining lifetime. However, when a credential is **suspected compromised**, policy may require revoking related tokens/grants. With DPoP/mTLS, changing the private key/cert can make **old tokens bound to the old key/cert** unusable under the new runtime.

Therefore, caching must separate:

- **Credential used to acquire new tokens**: which version/key authenticates to the AS?
- **Token binding**: which key/cert is the issued token bound to?
- **Grant/issuer policy**: was the old credential revoked, and do AS/RS block already-issued tokens?

A service restart must never fall back to a hardcoded `client_secret` in the container if the secret manager fails. You can rely on a still-valid cached token **within safe bounds**, yet never stretch `exp` or disable TLS/RS checks just to prevent downtime.

## 14. Outages, backoff, and graceful degradation

In microservices, the AS, secret manager, and RS can all fail independently. Caching decouples the AS from **every** single API call, without bypassing security boundaries.

| Incident | Cache has a usable token | Cache empty/expired |
|---|---|---|
| **AS temporarily unavailable** | May keep calling RS with valid token per policy | Never send stale expired tokens; backoff/fail safely |
| **Secret manager outage** | Use already-issued token while valid per policy | Never fall back to hardcoded backup secret; surface dependency error |
| **RS returns 401 `invalid_token`** | Invalidate that specific token; optionally fetch new token **once** | Do not loop token issuance indefinitely |
| **RS returns 403 `insufficient_scope`** | Token lacks required permission; respect policy | Never self-escalate scope or try another client |
| **RS returns 503** | Token may still be valid; bounded business retry | Do not treat 503 as a reason to mint new tokens every time |
| **Redis shared cache outage** | May fall back to **valid per-process cache** if architecture allows and isolation holds | Never accept cache entries lacking clear expiry/keys |
| **Client auth error `invalid_client`** | Do not assume cached tokens stay accepted forever; check incident policy | Stop hot issuance, alert, and fix credential |
| **Token leak incident** | Evict suspected cache entry and coordinate AS/RS revocation | Never treat clearing cache as completing revocation |

### Circuit breakers protect the AS, not skip authorization

A circuit breaker can pause new token requests when the AS repeatedly errors, preventing every call from creating a storm. However:

- If **no valid token exists**, calls requiring a token must fail safely.
- Never self-mint a fake token on the client to replace the AS.
- Never use a token known to be revoked/expired.
- When the circuit closes again, use backoff/jitter and single-flight to avoid suddenly pushing thousands of token requests.

### Preventing cache poisoning and privilege escalation

If a service reads a token response from a spoofed endpoint via DNS/proxy/URL injection, the cache can hold untrusted credentials. Therefore:

- Token endpoint is **fixed from trusted client registration**, never read from user-supplied queries/headers.
- TLS hostname/certificate verification is mandatory; never disable checks on error.
- Tokens returned by the AS must match expected type/profile and scope/resource per contract.
- Never let a self-declared `client_id` in an HTTP request select a higher-privilege client registration.

## 15. Monitoring token caches and log privacy

Token caches need metrics to show whether they improve performance or cause failures, yet **must never turn observability into a credential leak**.

| Metric / audit event | Meaning | Notes |
|---|---|---|
| `token_cache_hit_total` / `miss_total` | Cache effectiveness by registration/resource | Low-cardinality labels; never put token strings in labels |
| `token_acquisition_duration` | Latency fetching tokens from AS | Distinguish success, timeout, OAuth error |
| `token_acquisition_inflight` | Concurrent requests fetching tokens | Detect stampedes |
| `token_cache_entry_age` / `usable_seconds_remaining` | Age and remaining usable lifetime | Measure calls cutting too close to expiry |
| `token_acquisition_429_total` | AS quota pressure | Apply backoff/jitter, throttle client instead of flooding |
| `api_401_invalid_token_total` | Token may be revoked/expired/misconfigured | Tag by issuer/resource, never log bearer |
| `api_403_insufficient_scope_total` | Grant permissions insufficient | Never auto-refresh to bypass permissions |
| `cache_invalidation_total` | Frequency of invalidations from expiry, 401, rotation, incident | Avoid placing token IDs in metric labels |
| `secret_read_failure_total` | Secret manager/IAM issues | Never log client secret |

### Fields that must NEVER be logged

~~~text
NEVER LOG:
  Authorization: Bearer <raw-token>
  Authorization: Basic <raw-client-authentication>
  access_token=<raw-token>
  client_secret=<raw-secret>
  private_key=<key-material>
  DPoP: <signed-proof-jwt>
  refresh_token=<raw-token>

SAFE(r):
  event=oauth_token_cache_miss
  client_registration=billing-prod
  target_resource=invoice-api
  scope_class=invoice-read
  result=success
  request_id=<correlation-id>
~~~

Labels like `tenant_id`, `principal_id`, or secret names can also be sensitive or high-cardinality. Record them only in access-controlled audit stores when truly required, with proper retention; never put `jti` or token hashes in public metric labels. The fact that a token is a signed JWT **does not make its payload safe to log**.

### Warning signs

- Cache miss rate jumps from a few times every 15 minutes to thousands per minute.
- All pods request tokens on an exact round boundary and the AS returns 429.
- 401 `invalid_token` spikes right after credential/certificate rotation.
- A single cache key is reused across multiple resources/tenants despite policies requiring partitioning.
- In-flight token fetches rise without dropping after timeouts.
- Cache TTL exceeds `expires_in`, or tokens are used right up against `exp`.

Do not force a "90% cache hit" SLO on every application: for rarely executed batch workers, low cache efficiency is normal. Set SLOs based on API call rate, TTL, replica count, and actual risk.

## 16. Practice scenario: 120 Billing Worker pods

A system runs:

~~~text
Authorization Server:
  issuer = https://auth.example.test
  POST /oauth2/token
  grant = client_credentials

Billing Worker:
  120 pods
  client_id = billing-worker
  resource = invoice-api
  scope = invoice:read
  average API calls = 40 requests/s per pod

Access token:
  type = Bearer
  expires_in = 900 s (15 minutes)
~~~

### 16.1. If requesting an access token before every API call

Average token issuance could approach the request rate:

\[
120\ \text{pods} \times 40\ \text{requests/s}
 = 4\,800\ \text{token requests/s}
\]

Beyond extra latency, 4,800 token requests/s can exceed the AS's quotas/token-signing throughput. Continuous JWT issuance also generates huge log/audit volume and unnecessary HSM/KMS pressure.

### 16.2. If each pod caches one token and renews roughly every 14 minutes

With 120 pods, each requesting roughly one token every **840 seconds**, the ideal average token issuance rate is approximately:

\[
\frac{120}{840}\approx 0.143\ \text{token requests/s}
\]

This is an **ideal average estimate**, assuming one token serves all requests sharing the **same context** per pod, with stable pods and zero errors. Reality includes startups, autoscaling, token rejections, and multiple resources/scopes; instantaneous peaks can be much higher.

### 16.3. What about a "thundering herd" at 12:14?

If all 120 pods start at 12:00 and refresh at second 840, the AS may receive **120 requests within a couple of seconds**. Apply **refresh jitter before the deadline, startup jitter, and per-pod single-flight**. If AS quotas are very tight, evaluate a **protected** distributed broker/cache; never share bearer tokens across all tenants just to cut request volume.

### 16.4. One pod receives 401 `invalid_token`

The pod can invalidate **its own stale token copy**, request one new token, and retry the request **only if retrying is safe**. Never blindly wipe caches on the other 119 pods, and never turn audience-mismatch 401s into a token-request loop.

If 401s hit **all pods** after an AS key rotation, check RS JWKS/issuer, token audience, AS/RS config, and cache invalidation; increasing token acquisitions will not fix a trust-boundary mismatch.

### 16.5. If a token is stolen from logs

The token is Bearer, so an attacker can use the string within its scope/audience and lifetime if accepted by the RS. Caching provides no sender proof. Response requires:

1. Stop token logging and secure the leak source.
2. Identify token/issuer/client/resource/scope and remaining validity.
3. Revoke token/grant/credential per AS and RS capabilities.
4. Inspect Invoice API access audits for abnormal behavior.
5. Reduce TTL/scope/audience and consider DPoP/mTLS if sender constraining is needed.

**Never delete the cache entry and claim the token is revoked**: the copy in the attacker's hands does not vanish when the worker evicts its cache.

## 17. Token caching test matrix for service calls

| Test case | Setup/input | Expected result |
|---|---|---|
| **Initial cache miss** | No token yet for key K | One valid token request; cache token with conservative deadline |
| **Cache hit** | Same issuer/client/resource/scope, usable token | No AS call; sends right token to RS |
| **Near expiry** | Token has 30 s left, safety margin 60 s | Does not initiate API call with old token; acquires new token |
| **Expired token** | Past `exp`/`expires_in` | Never reuses old token |
| **Two resources** | Invoice API and Payment API require different audiences | Two separate cache entries, no cross-`aud` forwarding |
| **Different scopes** | `invoice:read` and `invoice:approve` | Never mixes out-of-policy tokens |
| **Different issuers** | Two ASs share the same client ID string | Cache partitioned by trusted issuer |
| **Different tenants** | AS issues per-tenant tokens | Cache keyed by verified tenant, no cross-tenant leak |
| **Different clients** | Two client registrations call the same API | Never shares tokens by generic service name |
| **100 threads miss same key** | Concurrent calls in one process | Single-flight: only one actual issuance per key, others wait |
| **100 threads across multiple keys** | Different resources/scopes | Keys acquire tokens independently, no overly broad global lock |
| **120 pods refresh concurrently** | Usable window expires simultaneously | Jitter/rate limits; avoids out-of-policy issuance storm |
| **Token response error `invalid_client`** | Wrong AS credential | Never caches fake tokens; no hot retry |
| **Token response error `invalid_scope`** | Scope not permitted | Never self-escalates or probes broader scopes |
| **Token endpoint 429** | AS rate limit | Backoff/jitter, respects `Retry-After` if present |
| **Token endpoint 503/timeout** | Usable cached token exists | Can continue calling RS with valid token per policy |
| **AS errors, cache empty** | No valid credential available | Fails safely, never drops token validation |
| **API returns 401 `invalid_token`** | Cached token A1 rejected | Invalidates A1 for key, one controlled acquire/retry |
| **API returns 403 `insufficient_scope`** | Grant lacks scope | No infinite refresh, no self-escalation |
| **API returns 429 or 503** | Quota/server issue | Does not assume bad token; business retry per policy |
| **Late 401 for token A1** | Cache already moved to A2 | Does not delete A2; conditional invalidation |
| **Credential rotation** | Client secret/cert/key changes | Reloads/invalidates per policy, never mixes old binding with new token |
| **DPoP-bound cache** | Another pod lacks private key | Never shares unusable tokens; RS checks proof per request |
| **mTLS-bound cache** | Pod has different certificate | Never treats token bound to cert A as valid on cert B |
| **JWT revoked yet unexpired** | Offline-only RS vs denylist-checking RS | Confirms revocation propagation SLA, never mistakes cache deletion for revocation |
| **Opaque introspection cache** | AS returns `active=false` post-revoke | RS handles per policy; verifies introspection staleness window |
| **Non-idempotent POST retry** | API received request before network error | Does not duplicate transaction when refreshing token/retrying |
| **Tokens in logs/cache dumps** | Inspect APM, tracing, crash reports, Redis backups | Zero raw tokens/client secrets outside policy-governed stores |
| **Host/endpoint injection** | Caller alters token URL or issuer in query | Client uses trusted registration, never sends credentials to unknown host |

## 18. Pre-production implementation checklist

1. **Right grant and role:** Is this `client_credentials` for service identity, not a token representing an end-user?
2. **Credentials in the right place:** Does the confidential client authenticate to the AS via secret manager/KMS/private key/mTLS, never hardcoded in Git/images?
3. **Trusted token endpoint:** HTTPS/TLS with valid hostname, fixed issuer/registration, OAuth-compliant error handling?
4. **Fully partitioned cache key:** Issuer, verified client, grant, audience/resource, scopes, tenant context (if any), sender-binding?
5. **Conservative TTL:** Based on `expires_in`/trusted expiry, with network/clock/queue margin, never using expired tokens?
6. **Per-key single-flight:** Does not fire 100 token requests when 100 threads miss together; exceptions release waiters?
7. **Multi-replica strategy:** Is per-process caching enough; are startup jitter, rate limiting, and strict token-sharing controls in place?
8. **No format confusion:** Both JWT and opaque tokens can be cached; the Resource Server still verifies tokens without relying on client caching?
9. **Proper 401/403 handling:** `invalid_token` invalidates old tokens with bounded retries; `insufficient_scope` never self-escalates?
10. **Safe retries:** Do POSTs or non-idempotent tasks guard against duplicate processing on timeouts/401s?
11. **Revocation has an SLA:** Does AS revocation genuinely reach the RS via introspection/denylist/grant checks before required deadlines?
12. **No default refresh tokens:** `client_credentials` typically does not issue refresh tokens; does the client fetch new tokens using its credentials?
13. **Sender-bound tokens match keys:** Are DPoP/mTLS proofs supplied on every API call; is caching tied to keys/certs without unsafe sharing?
14. **Never use stale tokens against policy:** AS outages do not stretch `exp` or fail-open TLS/authentication/authorization?
15. **Planned credential rotation:** Secret/key/cert changes update AS, workloads, and caches; old tokens handled per policy?
16. **Safe observability:** Hit/miss, issuance latency, 401/403/429, in-flight, expiry; logs contain zero raw tokens, secrets, or private keys?
17. **RS authorization checks:** `iss`, signature/introspection, `aud`, `exp`, `scope`, role/tenant/object checked independently of caching?
18. **Negative scenarios tested:** Cache mixing audiences, revoked tokens, late 401s, thread/pod races, secret rotation, Redis outages, and stolen bearer tokens?

**Key takeaway:** **Token caching for service calls keeps M2M access tokens just long enough for reuse, always bounded by issuer, client, resource, scope, binding, and expiry**. Good caching reduces latency, AS load, and token-issuance storms; bad caching can send wrong tokens across APIs/tenants, hold expired credentials, or leak bearer tokens across too many processes. With `client_credentials`, clients typically **request new access tokens via client credentials** rather than relying on refresh tokens. Ultimately, **the Authorization Server decides token issuance, the Resource Server decides token acceptance and data permissions, and the cache decides only which valid token copy the client reuses**.

### Standards and references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `client_credentials`, client authentication, `expires_in`, token endpoint, and why refresh tokens are normally omitted in this grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens via `Authorization`, `invalid_token`/`insufficient_scope` errors, and bearer token security.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth credentials, access tokens, refresh tokens, and reducing token theft risks.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting tokens scoped to intended resources.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** format/claims and resource server validation rules for JWT access tokens.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, and JWT claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking status and context of opaque/reference tokens at the RS.
- **RFC 7009 — OAuth 2.0 Token Revocation:** AS token/grant revocation, distinct from clearing client token caches.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and access token binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding access tokens to sender keys with per-request proofs.
- **Spring Security Reference — OAuth2 Client / Authorized Client Manager:** `OAuth2AuthorizedClientManager`, `AuthorizedClientServiceOAuth2AuthorizedClientManager`, and the `clientCredentials()` provider.
