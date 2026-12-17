# Caching and Refreshing Access Tokens Based on Expiration

In a machine-to-machine (M2M) model, a service typically calls another service's API without direct user interaction. The service obtains an access token from the authorization server using an appropriate grant mechanism, usually the Client Credentials Grant when the workload acts under its own identity. Access tokens have a finite lifetime; the service needs to reuse valid tokens and obtain a new token when the current one is about to expire.

Caching access tokens reduces calls to the token endpoint, lowers latency, and avoids putting unnecessary load on the authorization server. Incorrect caching can cause authentication errors, grant wrong permissions across tenants or services, use expired tokens, or expose bearer credentials. Therefore, the cache must bind tokens to the exact authorization context, lifetime, and workload identity.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson explains how to read token lifetimes, construct cache keys, refresh ahead of expiration, synchronize concurrent requests, and handle errors. The principles apply to services, workers, API gateways, and workloads across platforms; they do not depend on Java or Spring Security.

## Why does M2M need access token caching?

Suppose `order-service` needs to call `inventory-api` to check stock quantities. If every business request demanded a new token, the system would:

- Send repeated requests to the token endpoint even though the existing token is still valid.
- Increase business flow latency due to waiting on the authorization server.
- Create traffic spikes when multiple instances start up or receive concurrent traffic.
- Increase the risk of rate limiting or excessive dependency on authorization server availability.

The service can store the access token in cache until near its expiration time, then fetch a new token. Caching does not alter token permissions: the resource server still verifies the token, audience, scope, and object access permissions on every request.

~~~mermaid
sequenceDiagram
    participant S as Order service
    participant C as Token cache
    participant AS as Authorization server
    participant API as Inventory API
    S->>C: Look up token by resource and scope
    alt Token has enough remaining lifetime
        C-->>S: Return cached access token
    else Token missing or about to expire
        S->>AS: Client Credentials token request
        AS-->>S: access_token and expires_in
        S->>C: Store token with safe TTL
        C-->>S: Confirm stored
    end
    S->>API: Request with Bearer access token
    API-->>S: API result
~~~

## Reading expires_in and determining expiration time

An OAuth 2.0 token response typically includes the **expires_in** field, indicating the access token's lifetime in seconds from the time of issuance. Example:

~~~json
{
  "access_token": "<redacted>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "inventory.read"
}
~~~

The `expires_in` value is 3,600 seconds in this example. The client should rely on token response metadata and the authorization server's contract to determine TTL. Do not default every access token to one hour or guess its lifetime if this field is absent.

Estimated expiration time:

~~~
expires_at = token_received_at + expires_in
usable_until = expires_at - safety_margin
~~~

Here, `safety_margin` is a buffer to compensate for clock skew, network latency, queuing time, and request processing duration. For example, if a token has `expires_in` of 3,600 seconds and the buffer policy is 60 seconds, the cache stops serving that token to new requests after roughly 3,540 seconds. The buffer value must be chosen based on actual system clock drift and latency; do not set it arbitrarily large.

For in-process caches, a monotonic clock can be used to measure elapsed time, avoiding TTL miscalculations if the system clock steps backward or forward. When timestamps must be stored across multiple machines, use synchronized UTC time and apply a consistent safety margin. Always standardize on seconds vs. milliseconds at API boundaries.

Not every access token is a JWT. M2M clients should treat access tokens as opaque strings and use `expires_in` from the token response. Do not decode the token yourself to look for `exp`, do not guess the token structure, and do not rely on claims not specified by the profile/contract. The resource server is the component responsible for verifying access tokens according to its format and policy.

If the authorization server does not return `expires_in`, the client must follow published documentation or a dedicated contract. Without reliable lifetime information, do not assume a long TTL; configure it explicitly with the provider or operations team.

## Cache keys must reflect the token issuance context

Do not use one shared cache entry for all APIs or all workloads. A token is issued for a specific client, a specific resource/audience, and a specific permission set. The cache key must distinguish contexts that can change permissions or token usability.

A cache key may include:

| Component | Reason for separation |
|---|---|
| Issuer or authorization server | Prevents using a token from one issuer on a different trust system |
| Client ID / workload identity | Each workload has its own permissions and credentials |
| Resource or audience | A token for `inventory-api` must not substitute for a token for `billing-api` |
| Granted scopes | A token with `inventory.read` cannot replace a token needing `inventory.write` |
| Tenant or security domain | Prevents using one tenant's token for another tenant |
| Subject/actor if token represents a user or delegation | Separates permissions by user and delegation chain |
| Sender constraint binding | A token bound to a DPoP key or mTLS certificate is only valid in that key/certificate context |
| Credential version or client config when needed | Prevents continuing to use entries tied to a rotated or revoked credential |

For example, `order-service` needs two tokens:

- Token A: audience `https://api.example.test/inventory`, scope `inventory.read`.
- Token B: audience `https://api.example.test/billing`, scope `billing.invoice.read`.

Both tokens must have separate cache entries. Do not store Token A under a generic key like `service-access-token` and return it for every API. If the granted scopes differ from the requested scopes, the cache must store and check the actual granted scopes per the token response/contract; never assume the OP always grants the full requested scope set.

For delegated access or tokens representing users, the cache key must also bind to the subject/actor and grant context. Never use one user's token to handle another user's request. For pure Client Credentials M2M, workload identity and resource/scope are typically the primary components.

## Token acquisition and caching workflow

A basic workflow for a service using Client Credentials:

1. The service identifies the issuer, client registration, target resource/audience, and scopes needed for the operation.
2. The service builds a cache key from the token issuance context.
3. The service looks up the corresponding entry. If the token has enough remaining lifetime and matching permissions, the service reuses it.
4. If no token exists or the token is about to expire, the service calls the token endpoint over TLS using its registered client authentication method.
5. The service inspects the token response, extracting `access_token`, `token_type`, `expires_in`, and `scope` if present.
6. The service computes a safe TTL by subtracting the safety margin, then stores the token under the exact cache key.
7. The service sends the access token to the resource server matching the audience via the `Authorization` header.
8. When the entry reaches the refresh threshold, the service obtains a new token and updates the entry safely.

Conceptual Client Credentials request example:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=inventory.read&resource=https%3A%2F%2Fapi.example.test%2Finventory
~~~

The `resource` parameter is used only when the authorization server supports Resource Indicators or an equivalent mechanism. The client must use the registered endpoint, audience/resource, and authentication method. Do not put client secrets in URLs, and do not log requests containing credentials.

Token requests can use `client_secret_basic`, `private_key_jwt`, mutual TLS, or another method supported by the authorization server. For workloads able to manage keys, authenticating with a private key or certificate often avoids sharing a static secret across many instances. Regardless of method, credentials must be protected and isolated across environments.

## Refresh ahead instead of waiting for expiration

If a service only refreshes after a token has expired, requests arriving right at expiration may fail. If it refreshes too early, the system generates unnecessary tokens. The balanced approach is refresh-ahead: start fetching a new token when remaining time drops below a configured threshold.

Example:

~~~
remaining = usable_until - now

if token_missing or remaining <= refresh_threshold:
    obtain_new_access_token()
else:
    use_cached_access_token()
~~~

The refresh threshold can be based on a percentage of TTL or a minimum duration matching latency. Adding small random jitter prevents multiple instances from refreshing simultaneously. For example, if many instances start together and all receive tokens with a 10-minute TTL, jitter prevents all of them from calling the token endpoint simultaneously at minute 9.

Do not delete a still-valid token merely because refresh has started. If the refresh request fails transiently while the old token still has sufficient remaining lifetime and has not been revoked, the service can continue using the old token per policy. However, never use a token past its safe deadline or when there are signs the token was revoked or invalidated.

## Preventing concurrent requests from refreshing together

When a token nears expiration, multiple requests may detect it at once and call the token endpoint. With 100 concurrent requests, the system could request 100 new tokens for the same cache key. This phenomenon is commonly known as a refresh stampede or thundering herd.

Use a single-flight mechanism or per-cache-key lock:

1. The first request notices the token needs refreshing and acquires the refresh right for that key.
2. Remaining requests wait for the result or continue using the old token if it still has sufficient lifetime and policy permits.
3. The request holding the lock calls the token endpoint and updates the cache.
4. Once updated, waiting requests read the new entry.
5. If refresh fails, release the lock and apply bounded retry/backoff.

Within a single process, a mutex or shared promise/future may suffice. Across multi-replica systems, a distributed lock or equivalent coordination mechanism may be needed. Locks must have timeouts and recovery mechanisms in case the lock-holding instance terminates abruptly. Never hold a lock indefinitely when the token endpoint is slow or unreachable.

~~~mermaid
flowchart TD
    A[Request needs to call API] --> B[Read cache by key]
    B --> C{Token has enough TTL?}
    C -- Yes --> D[Use cached token]
    C -- No --> E[Acquire single-flight lock]
    E --> F{Another instance already refreshed?}
    F -- Yes --> G[Re-read cache]
    F -- No --> H[Call token endpoint]
    H --> I{Token obtained successfully?}
    I -- Yes --> J[Store token and safe TTL]
    I -- No --> K[Backoff and handle error]
    J --> D
    G --> D
~~~

## Client Credentials and refresh tokens are two different mechanisms

In pure M2M using the Client Credentials Grant, the service typically gets a new access token by resending client authentication and requesting a token at the token endpoint. Per OAuth 2.0, the authorization server should not issue a refresh token for the Client Credentials Grant. Therefore, services should not design caches assuming a refresh token will always be present.

Distinction:

| Mechanism | How a new token is obtained | Common context |
|---|---|---|
| Client Credentials | Resend `grant_type=client_credentials` request with client authentication | Workload acting under the service's own identity |
| Refresh Token Grant | Send `grant_type=refresh_token` with a refresh token to the token endpoint | Client holding an eligible grant/authorization, typically tied to a user or refresh-token policy |

If the authorization server returns a refresh token in a specialized M2M scenario, the client uses it strictly per the published contract. Never convert between the two grants or assume refresh tokens work across all clients.

With Client Credentials, token caching avoids calling the token endpoint on every request. When the token nears expiration, the service re-authenticates itself and requests a new access token. This is acquiring a new token via the Client Credentials grant, not refresh token rotation.

## Handling errors from the token endpoint and resource server

Not every API error means the access token expired. Distinguish token validation errors, permission errors, and infrastructure errors:

| Response/situation | Handling approach |
|---|---|
| Token endpoint returns `invalid_client` | Check client authentication, credentials, registration, or certificates; do not retry infinitely |
| Token endpoint returns `invalid_scope` or resource error | Check registered scopes/audiences/resources; do not expand permissions automatically |
| Token endpoint timeout or `5xx` error | Bounded retry with exponential backoff and jitter; keep old token if still safe |
| Resource server returns `401` with `invalid_token` | Evict the corresponding cache entry, obtain a new token, and retry the request at most once if the operation is safe to retry |
| Resource server returns `403` or `insufficient_scope` | Token may be valid but lacks permission; do not continuously refresh tokens—check scopes and policy |
| Resource server returns business error or `5xx` | Handle per API error rules; do not evict tokens based on non-auth errors |

If the server returns `401 invalid_token`, the client can evict the exact cache entry tied to that request, obtain a new token, and retry once. For non-idempotent operations, an idempotency mechanism or request verification is needed before retrying to avoid executing the action twice.

Do not automatically refresh on every `401`/`403` code. A new token cannot fix missing scopes, wrong audiences, wrong tenants, or object-level permissions. Repeatedly refreshing in such cases only creates load and masks the root cause.

## Protecting tokens in the cache

Bearer access tokens are credentials: any party holding the token can use it within its granted permissions and lifetime. Caches must therefore be protected like secret vaults.

- Prefer in-process memory caches if sharing tokens across instances is unnecessary.
- If using a distributed cache, restrict read/write permissions by workload, encrypt data at rest and in transit, enable TTLs, and audit access.
- Never write access tokens to logs, traces, metric labels, exceptions, or dashboards.
- Do not store tokens in URLs, source control, public config files, or container image layers.
- Isolate caches between development, staging, and production.
- Do not share tokens across different client IDs, tenants, audiences, or scopes.
- Evict entries when credentials or client registrations are revoked, when receiving reliable `invalid_token` errors, or when a workload is disabled.
- For sender-constrained tokens like DPoP or mTLS, only use the token within the matching key/certificate context; do not distribute tokens to instances lacking the proof key.

If a token cache is compromised, treat it as a credential incident. Revoke or disable grants/credentials as supported by the authorization server, rotate workload credentials if necessary, and investigate anomalous usage. Clearing a local cache alone does not guarantee copies stolen elsewhere have lost validity.

## Example: multiple instances calling the Inventory API

An `order-service` runs four instances all calling `inventory-api`. All instances use the same registered workload identity and need the `inventory.read` scope for the Inventory API audience.

1. Each instance constructs a cache key containing issuer, client ID, Inventory audience, and granted scopes.
2. At startup, the first instance has no token and calls the token endpoint via Client Credentials.
3. The authorization server returns an access token with `expires_in=900`. The service applies a safety margin and caches the token with a TTL shorter than 900 seconds.
4. Subsequent requests read from cache instead of calling the token endpoint.
5. When the token nears the refresh threshold, one instance acquires a single-flight lock to fetch a new token. Other instances wait or reuse the old token if sufficient lifetime remains.
6. The new token is stored atomically. Subsequent requests use the new token; the old token is not used past its safe deadline.
7. If the Inventory API returns `403 insufficient_scope`, the service inspects registered permissions instead of repeatedly fetching new tokens.
8. When workload credentials are rotated, the system updates authentication configuration and evicts cache entries bound to the old credential version per the transition plan.

If `order-service` also calls `billing-api`, it needs a separate cache key and token for the Billing audience/scope. Do not use the Inventory token for Billing merely because the same service owns both tokens.

## Implementation checklist

- [ ] Read `expires_in` from the token response and standardize time units.
- [ ] Calculate TTL with a safety margin suitable for clock skew and latency.
- [ ] Do not assume access tokens are always JWTs or decode them yourself to extract `exp`.
- [ ] Construct cache keys by issuer, client/workload, audience/resource, scope, and tenant/subject where applicable.
- [ ] Do not share tokens across different APIs or environments.
- [ ] Refresh ahead of expiration with jitter to prevent synchronized token endpoint calls.
- [ ] Use single-flight/locking so only one token fetch runs concurrently per cache key.
- [ ] Perform bounded retries with exponential backoff and jitter on transient token endpoint errors.
- [ ] Evict only the exact-context entry on `401 invalid_token`; do not blindly refresh on `403`.
- [ ] Protect caches like credential stores and never log tokens.
- [ ] With Client Credentials, acquire new tokens by re-requesting the grant; do not assume refresh tokens exist.
- [ ] Have cache-eviction and incident-response procedures when credentials or workloads are revoked.

## Self-check questions

1. What duration does `expires_in` represent, and why should a cache apply a safety margin?
2. Why should the client not assume every access token is a JWT and read the `exp` claim itself?
3. Which factors must a cache key distinguish to avoid misusing tokens across APIs or tenants?
4. Which two problems do refresh-ahead and single-flight solve?
5. In the Client Credentials Grant, how does a service typically obtain a new token? Why should refresh tokens not be assumed?
6. How does handling `401 invalid_token` from a resource server differ from `403 insufficient_scope`?
7. Why can tokens bound to a DPoP key or mTLS certificate not be shared arbitrarily across instances?

Learners master this lesson when they can design context-accurate cache keys, compute safe TTLs from token responses, refresh ahead without causing refresh stampedes, distinguish Client Credentials from Refresh Token Grant, and protect access tokens as credentials throughout their lifecycle.
