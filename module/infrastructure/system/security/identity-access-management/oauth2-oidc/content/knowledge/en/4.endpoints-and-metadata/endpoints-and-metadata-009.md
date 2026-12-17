# Metadata caching, configuration changes, and provider failures

In OAuth 2.0 and OpenID Connect (OIDC), applications need to know which endpoints an Authorization Server (AS) exposes, which issuer it uses, and where it publishes signing keys. This information is typically fetched via a metadata document and cached to reduce query frequency, speed up processing, and limit per-request dependency on the provider.

Caching helps the system run efficiently, yet introduces an operational challenge: metadata or keys may change while clients and resource servers still hold stale copies. Providers can also suffer network, DNS, TLS, overload, or unexpected configuration issues. Systems must define what data is cached, for how long, when to refresh, how to transition configurations, and safe behavior when a provider is unavailable.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, these issues tie directly into token verification, Authorization Code + PKCE, access tokens, ID tokens, refresh tokens, session management, and API access. The concepts apply generally to web apps, SPAs, mobile apps, and services; implementation decisions must rest on OAuth/OIDC standards and actual provider capabilities.

## 1. Metadata in OAuth 2.0 and OpenID Connect

Metadata is a document describing how a client or resource server interacts with an authorization server/identity provider. Rather than guessing endpoint URLs, algorithms, or response formats, integrating components read metadata from a trusted, configured issuer.

### OIDC Discovery

OIDC Discovery publishes the OpenID Provider (OP) configuration document, usually accessed at a well-known path corresponding to the issuer. The document typically contains fields such as:

- `issuer`: exact identifier of the OP; this value must match the issuer trusted by the client and the `iss` claim in ID tokens.
- `authorization_endpoint`: where the client redirects the browser to initiate sign-in or authorization.
- `token_endpoint`: where the client sends requests to exchange authorization codes or refresh tokens for tokens.
- `jwks_uri`: where the JSON Web Key Set (JWKS) containing public keys for verifying token signatures is published.
- `response_types_supported`, `grant_types_supported`: response types and grants supported by the provider.
- `subject_types_supported`, `id_token_signing_alg_values_supported`: subject identifier types and advertised ID token signing algorithms.
- `scopes_supported`, `claims_supported`: scopes and claims advertised by the provider; these are generally discovery hints rather than guarantees that every client will be granted them.
- `token_endpoint_auth_methods_supported`: client authentication methods supported at the token endpoint.
- `userinfo_endpoint`, `end_session_endpoint`, `revocation_endpoint`, or other fields may appear depending on provider capabilities and relevant specifications.

Condensed example of a Discovery document structure:

```json
{
  "issuer": "https://id.example.org",
  "authorization_endpoint": "https://id.example.org/authorize",
  "token_endpoint": "https://id.example.org/token",
  "jwks_uri": "https://id.example.org/keys",
  "userinfo_endpoint": "https://id.example.org/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"]
}
```

This is an illustrative example only. Applications must use actual metadata values from an approved issuer, validate the schema, and restrict permitted features.

### OAuth 2.0 Authorization Server Metadata

OAuth 2.0 Authorization Server Metadata is described in RFC 8414. It publishes AS endpoint and capability information, such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, supported grant types, response types, and client authentication methods. OIDC Discovery adds details serving identity authentication such as subjects, claims, and ID token signing algorithms.

Not every OAuth-only authorization server is an OpenID Provider. If a client needs user authentication and ID tokens, it needs a provider supporting OIDC and its corresponding validation rules. OAuth metadata does not turn an access token into proof of sign-in.

### Metadata vs. client configuration

Metadata describes the provider's capabilities and endpoints. Client registration describes a specific application: `client_id`, redirect URIs, client type, authentication method, permitted grants/response types, scopes, and related policies. These two datasets have separate lifecycles.

For example, a provider may support multiple client authentication methods while a specific client is registered to use only `private_key_jwt`. The client must not infer that every advertised method is allowed for its registration.

## 2. Why cache metadata and JWKS?

A client may need metadata at startup or when provider configuration changes. Resource servers need public keys to verify JWTs. Fetching metadata and JWKS on every request increases latency, loads the provider, and adds network dependencies.

Caching offers several benefits:

- Reduces calls to Discovery endpoints and JWKS URIs.
- Lowers latency when verifying ID tokens or JWT access tokens.
- Reduces load on the provider, especially with many instances and high request volume.
- Allows instances to continue using previously fetched trusted data for a period when the provider is temporarily unreachable.

However, caching also carries risks:

- Stale metadata may point to decommissioned endpoints or deprecated algorithms.
- Stale JWKS may lack new keys after provider key rotation.
- Excessive cache lifetimes delay awareness of revoked keys or configuration changes.
- Inconsistent caches across instances cause part of the system to accept a token while another part rejects it.
- Uncontrolled refresh mechanisms can be abused to flood the provider with requests, causing overload or amplifying outages.

Therefore, caches require explicit expiration, refresh rules, error handling, and observability.

## 3. Data commonly cached

| Data | Purpose | Risk if stale |
|---|---|---|
| OIDC Discovery / AS metadata | Endpoints, issuer, algorithms, and provider capabilities | Endpoints or policies changed; client uses outdated configuration |
| JWKS | Public keys for verifying JWT signatures | Unable to verify tokens signed with new keys, or continuing to trust removed keys |
| Client configuration | Client ID, redirect URI, auth method, scopes, and grants | Transactions use outdated configuration or obsolete permissions |
| Introspection results | State and attributes of opaque tokens | Revoked tokens remain treated as active for the cache duration |
| Per-tenant/issuer discovery | Configuration dedicated to each organization or identity domain | Issuer mix-up; using another tenant's endpoints or keys |

Do not lump all data into a single cache with the same TTL. Metadata and JWKS can update on different cadences, while introspection state depends on rapid-revocation requirements. Each category needs its own policy.

## 4. Designing metadata caching

### Cache lifetime and HTTP cache headers

Providers may return HTTP headers such as `Cache-Control`, `max-age`, `ETag`, and `Last-Modified`. Clients should honor endpoint cache policies within configured operational bounds. `max-age` hints how long a response can be reused; `ETag` allows clients to send `If-None-Match` to ask whether the document changed. If unchanged, the provider can return `304 Not Modified` to reduce bandwidth.

If the provider does not advertise an explicit lifetime, the organization must configure a bounded default based on change frequency and security requirements. Never cache indefinitely. Also avoid setting TTLs so short that every instance constantly polls the provider.

Example cache logic:

```text
if cached_metadata is fresh:
    use cached_metadata
else:
    fetch metadata from trusted discovery URL
    validate issuer, schema and allowed endpoints
    if response is valid:
        replace cached metadata atomically
    else if bounded stale use is permitted:
        use last-known-good metadata and emit alert
    else:
        fail the operation safely
```

This illustrates logic, not a blanket fail-open policy. Whether stale metadata may be used during a provider outage depends on operation type, data age, trust level, and system policy.

### On-demand refresh vs. background refresh

Two common patterns exist:

- **On-demand refresh:** the first request after cache expiration queries the provider. This is simple but can add latency to user requests or trigger simultaneous provider calls when multiple instances expire together.
- **Background refresh:** a worker updates metadata ahead of cache expiration or on a schedule. Normal requests use the current cached copy; refresh failures are logged and handled per policy. This minimizes latency impact but requires managing old/new versions.

In multi-instance deployments, prevent the *thundering herd* problem where many instances fetch metadata or JWKS simultaneously upon expiration. Use per-instance single-flight coalescing, distributed locking where appropriate, refresh jitter, and request rate limits.

### Validating metadata before replacing cache

Do not overwrite cache merely because HTTP 200 was returned. The client must verify:

1. The document is valid JSON containing required fields for the active profile.
2. `issuer` matches the configured trusted issuer exactly per standard URL comparison rules; never normalize arbitrarily to ignore differences.
3. Used endpoints lie within trusted scope and use HTTPS per deployment requirements.
4. Advertised signing algorithms and authentication methods fall within the application's allowlist.
5. The document belongs to the exact selected tenant/provider and is never mixed with another issuer's cache.
6. Changes follow configuration management procedures if endpoints, issuer, or security capabilities changed significantly.

Never accept an arbitrary issuer or Discovery URL from user-controlled parameters and automatically fetch it. Doing so can introduce SSRF vulnerabilities allowing the application to probe internal services or malicious endpoints. In multi-tenant systems, enforce issuer registration/allowlists alongside network, DNS, scheme, port, and redirect restrictions when fetching metadata.

## 5. JWKS caching and rotation

JWKS is the set of public keys published by the provider. JWTs usually include a `kid` header indicating the signing key. The resource server fetches JWKS from `jwks_uri`, picks the matching key, and verifies the signature using a trusted configured algorithm.

### Verification flow with JWKS cache

1. Receive JWT from request.
2. Inspect structure and headers as needed; never trust an algorithm merely because the token declares it.
3. Find the key with matching `kid` in the JWKS cache for the exact issuer.
4. If found, verify key type, algorithm, usage, and verify the signature.
5. Proceed to validate issuer, audience, lifetime, token type, and contract permissions.
6. If `kid` is not found, perform a single controlled JWKS refresh and retry.
7. If the key is still missing or invalid, reject the token and record a security event.

### Why refresh on an unknown `kid`?

A provider can rotate signing keys and begin issuing tokens with the new key. A resource server holding stale JWKS will not find that `kid`. Waiting solely for TTL expiration could cause valid new tokens to be rejected for an extended period.

When encountering an unknown `kid`, the resource server can trigger one early JWKS refresh. However, do not let every request with an unfamiliar `kid` trigger a JWKS download. Attackers can send floods of forged JWTs with random `kid` values to force the resource server to hammer the provider. Requirements:

- Coalesce concurrent refresh requests into a single fetch (single-flight).
- Enforce a minimum cooldown interval or rate limit between refreshes.
- Set timeouts and JWKS response size limits.
- Optionally apply a short negative cache for nonexistent `kid` values to avoid repeated queries for the same unknown key.
- After refreshing, if `kid` is still absent or incompatible, reject the token.

Negative caching for unknown `kid` values must be brief and bounded; caching too long can cause the system to miss a newly published provider key. Balance abuse prevention against timely adoption of new keys.

### Safe key rotation

A standard key rotation process includes an overlap phase:

1. The provider generates a new signing key and publishes the new public key in JWKS.
2. The resource server fetches the new JWKS and caches both old and new keys during transition.
3. The provider starts signing tokens with the new key, usually reflected by a new `kid`.
4. The resource server verifies new tokens with the new key; previously issued tokens may still require the old key while unexpired.
5. Once tokens signed with the old key expire or are no longer accepted per policy, the provider removes the old key from JWKS.
6. The resource server refreshes its cache and stops trusting the old key per policy.

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RS as Resource Server
    OP->>OP: Generate new signing key (kid-new)
    OP-->>RS: JWKS with old and new keys
    RS->>RS: Fetch and cache updated JWKS
    OP->>OP: Start signing tokens with kid-new
    OP-->>RS: JWT with kid-new
    RS->>RS: Select new key and verify signature
    Note over OP,RS: Overlap window for unexpired old tokens
    OP->>OP: Remove old key after transition period
    OP-->>RS: Updated JWKS without old key
    RS->>RS: Update cache per policy
```

Do not remove the old public key the moment the provider starts signing with the new key, as older access tokens or ID tokens may still be valid. Conversely, when a private key is compromised, the provider may need emergency revocation and the system must accept rejecting previously valid tokens to stop forgery risk. Routine rotation and compromised-key response serve different goals.

## 6. Provider configuration changes

Providers can change endpoints, TLS certificates, signing keys, algorithms, client authentication policies, scopes, or token behavior. One change can simultaneously affect login, code exchange, refresh tokens, introspection, and API verification.

### Changes to monitor

| Changed component | Potential impact | What to verify |
|---|---|---|
| `issuer` | New tokens carry a different `iss`; existing trust relationships break | Was the new issuer approved? How are accounts and trust migrated? |
| `authorization_endpoint` | Users cannot start login if clients still call the old endpoint | Redirects, TLS, client registration, and test login flow |
| `token_endpoint` | Code exchange or token refresh fails | DNS/TLS, client authentication, request parameters, and responses |
| `jwks_uri` or JWKS keys | Cannot verify new tokens or picks wrong key | Updated metadata, `kid`, algorithms, overlap window, and cache |
| Client authentication method | Token requests fail with `invalid_client` | Client registration, credentials, signing algorithms, or certificates |
| Signing algorithm | Resource servers/clients may reject tokens or accept unwanted algorithms | Allowlist, library support, and migration plan |
| Scopes/claims | Apps lack permissions or receive different data than before | API contracts, consent, claim mapping, and least privilege |
| Introspection/revocation/logout endpoints | Token or session management behavior changes | Revocation behavior, timeouts, endpoint auth, and fallback |

Never infer a new endpoint by appending strings to an old domain. Fetch metadata from a trusted source or provider-published configuration, verify the issuer, and test changes before rollout.

### Versioned configuration management

Store provider configuration with versions or revisions so you know which instance runs which configuration. A configuration record should specify:

- Approved issuer and Discovery source.
- Used endpoints and each endpoint's purpose.
- Accepted signing algorithms and JWKS retrieval method.
- Client authentication method and credential identifier, without storing raw secret values in ordinary config files.
- Allowed scopes, audiences, grants, and redirect URIs.
- Cache TTL, last fetch timestamp, and policy when provider is unavailable.
- Configuration owner, change timestamp, and rollback plan.

When rolling out new configuration, test in staging, canary-deploy to a subset of traffic, monitor error rates, and then expand. Never swap issuers or endpoints system-wide without confirming tokens, keys, client registrations, and account mappings are compatible.

### Issuer migration

An issuer is a security identifier, not merely a display domain. If a provider changes its issuer, ID tokens/access tokens may carry a new `iss` and resource servers must verify against the new trust relationship. Never blindly accept both issuers as a quick workaround without a migration plan.

A migration process may require:

1. Verifying the new issuer via trusted administrative/provider channels.
2. Configuring separate metadata and JWKS for the new issuer.
3. Identifying which applications may use the new issuer and how accounts are linked.
4. Enforcing token verification per issuer without mixing caches or keys between them.
5. Migrating clients and resource servers in phases while monitoring tokens still issued by the old issuer.
6. Retiring trust in the old issuer after migration completes and handling remaining tokens/sessions.

In multi-tenant systems, issuers must bind to registered tenants or identity domains. Never read an issuer from an unverified token's claim and use that same issuer to fetch metadata and verify the token; that creates a flawed circular trust loop.

## 7. Provider failures: detection and classification

Providers can fail at multiple layers. Proper classification selects the right action instead of treating every failure as "cannot sign in."

| Failure category | Examples | Common impact |
|---|---|---|
| DNS/connectivity | Domain resolution failure, connection refused, routing error | Cannot reach Discovery, JWKS, or token endpoints |
| TLS/certificates | Expired certificate, hostname mismatch, untrusted CA chain | Client must reject insecure connection |
| Timeout/overload | Request timeout, HTTP 429, 5xx | Login, code exchange, refresh, or introspection slow/failing |
| Invalid metadata | Malformed JSON, missing required fields, issuer mismatch | Cannot refresh trusted configuration |
| Invalid JWKS | No matching key, unknown `kid`, wrong key type | Cannot verify token signatures |
| Protocol/authorization errors | `invalid_client`, `invalid_grant`, `invalid_scope`, `access_denied` | Request rejected due to credentials, code, permissions, or user decision |
| Local misconfiguration | Wrong redirect URI, wrong client ID, clock skew | Errors occur even though provider is healthy |

HTTP 4xx and OAuth errors usually differ from infrastructure failures. For instance, `invalid_client` can stem from a wrong secret or mismatched authentication method; `invalid_grant` can stem from an expired/used code, mismatched redirect URI, or invalid refresh token. Inspect error codes and context without logging sensitive data.

## 8. Safe behavior during temporary provider unavailability

No single handling strategy fits every endpoint. Decisions depend on cached data, data freshness, token type, and the operation being performed.

### When the Discovery endpoint fails

If cached metadata is still fresh, the client can keep using the verified cached copy. If the cache has expired while the provider is temporarily unreachable, the system may permit bounded **last-known-good** usage during a limited grace window, provided that copy was verified, its age remains within permitted thresholds, and there are no signs of configuration compromise.

If metadata is too old, the issuer changed unverified, or endpoints are no longer trustworthy, do not keep using it indefinitely. Operations depending on fresh configuration must fail safely and raise operational alerts.

### When the JWKS endpoint fails

If the cache holds verified keys and the token uses a `kid` present in cache, the resource server can continue verifying tokens within freshness policy limits. If a token carries a new `kid` while the JWKS endpoint is unreachable, the system cannot verify the signature with an unknown key and must reject that token.

Never skip signature verification or accept tokens just because the provider is experiencing an outage. Old cached keys may continue verifying tokens signed with those keys if still trusted and unrevoked; continuing to trust old keys must be bounded by TTL/grace policies and incident procedures.

### When the token endpoint fails

If the token endpoint is unavailable, the client cannot exchange authorization codes or refresh tokens. Never mint access tokens locally, extend old token lifetimes, or bypass client authentication. Users may need to retry after the provider recovers; the system should show an actionable error and record a correlation ID for support.

In particular, do not blindly retry authorization code exchange requests. Codes are typically single-use. If the AS processed the code but the response was lost in transit, a retry may receive `invalid_grant` because the code was already consumed. Clients must handle uncertain transaction states by design: check whether a token response was securely persisted, avoid logging codes/tokens, and if unrecoverable, start a fresh login transaction once the previous one is confirmed closed.

### When the introspection endpoint fails

For opaque tokens, the resource server may rely on introspection to know whether a token is active. If the introspection endpoint is unavailable and no sufficiently fresh cached result exists, the API cannot confirm the token is valid. For sensitive resources, deny access or return a service-dependency error rather than assuming the token is active.

When caching introspection results, TTL must reflect revocation requirements. Long TTLs reduce load but widen the window in which a revoked token remains accepted. Short TTLs increase freshness at the cost of higher dependency on the provider.

### When revocation or logout endpoints fail

A failed revocation request does not mean the token was revoked. The client must record the outcome, retry with policy controls, and report accurate status to the session management system. If credentials or tokens were compromised, apply alternate containment while waiting for the endpoint to recover—such as disabling the client or blocking access at the API where feasible.

## 9. Retries, timeouts, circuit breakers, and fallback

### Bounded timeouts and retries

Set appropriate connection and read timeouts per endpoint. Retries should apply only to transient recoverable errors, such as select connection errors or 5xx responses; use exponential backoff with jitter to prevent synchronized client retry storms. Respect `Retry-After` when returned by the provider, and cap total duration and attempt count.

Never retry indefinitely or retry all 4xx errors. Errors such as `invalid_client`, `invalid_grant`, or `invalid_scope` generally require fixing configuration or restarting the transaction and will not succeed by repeating the exact request. For one-time operations like exchanging an authorization code, exercise extra caution when it is unknown whether the provider already processed the prior request.

### Circuit breakers

A circuit breaker temporarily halts requests to a continuously failing endpoint to prevent resource exhaustion and cascading failures. After a cooldown period, the system permits limited probe requests; if they succeed, traffic resumes; if they fail, the circuit stays open.

A circuit breaker is not a security bypass. When the token endpoint or introspection endpoint trips open, the system must execute the defined failure behavior for operations relying on that endpoint. Never fail over to accepting unverified tokens or unmanaged backup credentials.

### Failover and multiple providers

If a system requires multiple providers or deployment regions, each provider needs its own issuer, metadata, JWKS, client registration, and cache. Fail over to a backup provider only when a trust relationship and failover procedure have been configured and tested. Never verify provider A's tokens with provider B's keys or issuer.

A backup provider does not automatically share SSO sessions, subjects, or consent. Switching providers may require users to re-authenticate and the application to handle identity linking per policy. Never automatically merge two accounts simply because they share an email address.

## 10. Impact of provider outages on sessions and tokens

A provider outage does not necessarily halt every system function simultaneously. Separate the activities:

| Activity | Which provider dependency? | Can it continue during an outage? |
|---|---|---|
| Opening the login page | Authorization endpoint and IdP session | Generally cannot start new logins if endpoint is unavailable |
| Callback and code exchange | Token endpoint | Cannot complete sign-in if the code cannot be exchanged |
| Verifying an already-received ID token | Public keys in JWKS cache and trust config | Can continue if cache holds the right key, remains trusted, and token is valid |
| Verifying JWT access tokens at API | JWKS cache and local verification policy | Can continue within key freshness and token lifetime bounds |
| Verifying opaque access tokens | Introspection endpoint or cached result | Only if sufficiently fresh cached state exists per policy |
| Refreshing tokens | Token endpoint | Cannot obtain new access tokens while endpoint is unavailable |
| Revoking tokens | Revocation endpoint or other admin controls | Cannot confirm revocation if provider has not acknowledged |
| Existing application sessions | Cookie/session store and application policy | Can continue until timeout if policy allows and permissions remain enforced |

Example: a user has already signed in and holds an active application session. If the IdP becomes temporarily unreachable, the application can continue serving certain operations based on the valid local session. However, operations requiring re-authentication, token refresh, or online token validation may fail. The application must enforce session timeouts, least privilege, and controls on sensitive actions; never extend sessions indefinitely just to mask a provider outage.

## 11. Monitoring and operations

To detect provider failures and cache drift early, track these metrics and events:

- Success/failure rates and latency per endpoint: Discovery, JWKS, authorization, token, introspection, revocation.
- Metadata/JWKS cache age, last refresh timestamp, failed refresh count, and last-known-good fallback count.
- Missing `kid` counts, JWKS refreshes triggered by unknown `kid`, and signature verification failures.
- OAuth errors such as `invalid_client`, `invalid_grant`, `invalid_scope`, `access_denied` broken down by client and provider.
- HTTP 429, 5xx, timeouts, DNS errors, and TLS errors.
- Changes in issuer, endpoints, algorithms, `kid`, client auth methods, and client registration.
- Refresh token failure rate, re-login rate, session expirations, and re-authentication prompts.

Logs should include identified provider/issuer, client ID, logical endpoint, correlation ID, timestamp, HTTP/OAuth status, and configuration version. Never log authorization codes, access tokens, ID tokens, refresh tokens, client secrets, private keys, or full callback URLs containing codes.

Configure alerts based on thresholds and trends. For instance, a single failed JWKS refresh may be a brief blip; however, a cache exceeding grace age, a spike in unknown `kid` events, or many clients hitting `invalid_client` simultaneously can signal provider changes or widespread misconfiguration.

## 12. Practical example: provider rotating keys during live traffic

An organization uses OIDC for sign-in and issues JWT access tokens. Resource servers cache JWKS for a period. The provider prepares to rotate signing keys:

1. The provider publishes a new public key with a new `kid` in JWKS while retaining the old key.
2. Resource servers fetch the updated JWKS on cache expiration or when handling an unknown `kid`, validate the document, and swap the cache atomically.
3. The provider begins signing ID tokens/access tokens with the new key.
4. Resource servers receive JWTs with the new `kid`, find the key in cache, and verify signatures and claims.
5. Tokens signed with the old key continue to verify during the transition period while unexpired and while the old key remains trusted.
6. After old tokens expire or per retirement schedule, the provider removes the old key from JWKS.
7. Resource servers refresh JWKS, drop the old key from cache, and continue verifying with the new key.

If the provider fails at step 2, resource servers cannot verify tokens carrying the new `kid`. The system must reject those tokens and raise an alert; it may still verify older tokens using trusted cached keys within defined limits. Never bypass signatures to preserve availability.

If the old key was compromised rather than routinely rotated, the provider may have to revoke it immediately. Resource servers must apply an emergency trust update and accept rejecting tokens signed with that key, even if some active sessions must re-authenticate.

## 13. Design checklist for provider integration

- Establish issuer and Discovery URL from trusted administrative sources.
- Verify `issuer` in metadata matches the trusted configuration exactly.
- Obtain endpoints from verified metadata; never guess URLs.
- Use HTTPS, verify TLS, and restrict redirects/DNS/network access when fetching metadata.
- Partition caches by issuer/tenant and data type; set explicit TTL, refresh, and stale bounds.
- Support ETag/conditional requests if offered by the provider.
- Implement single-flight, jitter, timeouts, and rate limits for metadata/JWKS refreshes.
- Implement safe unknown `kid` handling resistant to continuous JWKS download abuse.
- Support overlap windows during key rotation; handle key compromise separately.
- Version configurations and test/canary before broad rollout.
- Define failure behavior when Discovery, JWKS, token, introspection, or revocation endpoints fail.
- Never skip signature, issuer, audience, lifetime, or permission checks when the provider is unavailable.
- Monitor cache age, endpoint errors, token issuance, and configuration changes.
- Never log tokens, codes, or credentials.

## 14. Recommended standards

- **OpenID Connect Discovery 1.0:** rules for locating and reading OpenID Provider metadata.
- **OAuth 2.0 Authorization Server Metadata – RFC 8414:** defines metadata documents for authorization servers.
- **JSON Web Key (JWK) – RFC 7517:** key representation and JWK Set format.
- **JSON Web Signature (JWS) – RFC 7515:** signature format used in JWTs and related messages.
- **OAuth 2.0 Token Introspection – RFC 7662:** endpoint for inspecting token status and attributes.
- **OAuth 2.0 Token Revocation – RFC 7009:** mechanism for requesting token revocation.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** security recommendations for modern OAuth deployments.

Cache behavior, TTLs, grace periods, signing keys, and backup endpoints can differ across providers. Verify the provider's documentation and actual contract, test key rotation and outage scenarios in staging, and document explicit stale-data bounds before moving an integration into production.
