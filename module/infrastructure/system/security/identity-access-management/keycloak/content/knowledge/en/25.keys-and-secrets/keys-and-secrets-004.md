# JWKS and Key Caching in Applications

An API receiving an access token issued by Keycloak needs to answer two separate questions: whether the token was genuinely signed by a realm the API trusts, and whether that token is authorized for the requested operation. JWKS helps applications obtain public keys to solve the signature verification part. Key caching prevents verification from depending on a call to Keycloak for every request.

Within the **Keys and Secrets** chapter of the Keycloak centralized identity management platform, this article focuses on the key-consuming application side: endpoint discovery, key selection, cache design, and maintaining correct verification during key rotation or endpoint failures. The principles apply to API gateways, backend services, and applications in many languages, independent of any specific framework.

## 1. Objectives and Scope

After this lesson, learners can:

- Distinguish JWK, JWKS, realm signing keys, TLS certificates, and client secrets.
- Bind a key set to the right issuer rather than looking up solely by `kid`.
- Design bounded cache loading, refreshing, and expiration.
- Handle new keys without generating excessive requests to Keycloak.
- Explain why deleting a key from Keycloak does not guarantee every API immediately rejects old tokens.
- Diagnose verification errors after key rotation or realm configuration changes.

The primary scope is asymmetrically signed JWTs, commonly encountered when APIs verify access tokens from Keycloak. ID token verification belongs to the party performing login and includes additional OIDC flow checks. For SAML, metadata and signing certificates must be handled per the SAML protocol; do not take the JWKS process in this article as a direct replacement for SAML assertion verification.

## 2. What Information Do JWK and JWKS Carry?

**JWK — JSON Web Key** is a JSON representation of a key. **JWKS — JSON Web Key Set** is an object containing a `keys` array. From the public endpoint used for signature verification, an application receives the public portion of asymmetric keys. Fields such as `kty`, `kid`, `use`, `key_ops`, and `alg` describe the key type, identifier, and intended use; many fields are optional under the JWK format. [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517.html).

Example structure of a JWKS containing an RSA key:

```json
{
  "keys": [
    {
      "kid": "realm-signing-rsa-2026-b",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-encoded-modulus>",
      "e": "AQAB"
    }
  ]
}
```

`n` in the example is a placeholder, not a valid key for live testing. `n` and `e` are the public components of RSA; the example contains no private key material.

| Field | Role during verification |
|---|---|
| `keys` | List of JWKs within a single document |
| `kid` | Identifier hint to match the key with the token header |
| `kty` | Key type, such as RSA or EC |
| `use` | General intended use, such as `sig` for signatures |
| `key_ops` | Permitted operations if supplied by the issuer |
| `alg` | Intended algorithm for use with the key if present |
| `n`, `e` | RSA public key material |
| `x5c` | X.509 certificate chain if provided |

Applications must distinguish four types of operational data:

| Data | Who typically holds it? | Purpose |
|---|---|---|
| Realm token signing private key | Keycloak or an integrated key management system | Creates signatures |
| Public keys via JWKS | Published by Keycloak; fetched and cached by applications | Verifies signatures |
| Client secret | Keycloak and the corresponding confidential client | Authenticates the client in flows using secrets |
| Hostname TLS certificate | HTTPS endpoint and certificate management system | Protects network connections |

Renewing an HTTPS certificate does not automatically mean rotating the JWT signing key. Similarly, changing a client secret does not automatically alter the public keys in JWKS. Confusing these lifecycles often leads to fixing the wrong component when token verification fails.

## 3. Fetching the Right JWKS from the Right Realm

Suppose an application is configured to trust the issuer:

```text
https://sso.example.net/realms/learning
```

Keycloak serves the discovery document at:

```text
https://sso.example.net/realms/learning/.well-known/openid-configuration
```

This document includes `issuer` and `jwks_uri`. The key endpoint commonly takes the form:

```text
https://sso.example.net/realms/learning/protocol/openid-connect/certs
```

The `certs` endpoint publishes enabled public keys in the realm. A realm may publish multiple keys to support token verification. Prefer reading `jwks_uri` from verified discovery, since the public base path can change depending on deployment configuration. [Keycloak — Securing applications and services with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

An appropriate trust chain is:

```text
Administered issuer configuration
    → discovery of that issuer over HTTPS
    → check issuer in discovery matches exactly
    → accept jwks_uri per endpoint policy
    → fetch JWKS over HTTPS
    → select key and verify token
```

Discovery requires validating issuer consistency; HTTPS protects metadata retrieval. `jwks_uri` can reside on a different hostname from the issuer under a provider's model, so endpoint allowlists should be configured intentionally. Do not automatically treat any URL supplied by an input string as trustworthy. [OpenID Connect Discovery 1.0 — Provider Configuration Validation](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfigurationValidation).

### Manual Inspection Without Sending Tokens

The following commands are for a shell with `curl` and `jq`; hostnames are illustrative:

```bash
curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, jwks_uri}'

curl --fail --silent --show-error --include \
  'https://sso.example.net/realms/learning/protocol/openid-connect/certs'

curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/protocol/openid-connect/certs' \
  | jq '.keys[] | {kid, kty, use, alg}'
```

When investigating, inspect HTTP status, cache headers, and the key list. A proxy might return `200` with an HTML login or error page body. Seeing an HTTPS connection succeed does not prove a valid JWKS was obtained.

No bearer token or client secret is needed just to read a public key endpoint. Also never paste production tokens into online JWT decoders to find `kid`; headers can be read using local tools, while remembering that decoding only inspects data.

## 4. `kid` Is an Index, Not Proof of Trust

A JWS header may look like:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "realm-signing-rsa-2026-b"
}
```

Before signature verification, these fields are supplied by the token sender. `kid` helps locate a candidate in the key set bound to a trusted issuer. Finding a key with a matching `kid` does not prove the token is valid.

Applications should store keys keyed by the full trust domain, for example:

```text
configured issuer + approved jwks_uri + verification policy
    → JWKS snapshot
        → candidate key set by kid, key type, and algorithm
```

Do not use a single global map of `kid → public key` across all realms. Two different realms can have colliding `kid` values. Especially in multi-tenant systems, a token from tenant A must not be allowed to select tenant B's key simply because identifiers match.

The selection process must also handle anomalous inputs:

- If `use` is present, the key must match signature usage.
- If `key_ops` is present, the verify operation must be permitted.
- If `alg` is present, its value must be compatible with the configured algorithm policy.
- Key type and public parameters must work with the selected algorithm.
- If multiple candidates are ambiguous under the same policy, fail and report an error instead of picking the first element.

For Keycloak flows where the application requires `kid`, missing `kid` is an error to reject per the integration contract. Do not automatically infer "JWKS has only one entry so use it anyway" unless the library and policy explicitly specify that behavior. When rotating keys, using a new identifier helps verifiers recognize the new key cleanly; reusing the same `kid` for different key material makes safe cache handling difficult.

Applications must lock down accepted algorithms, bind keys to issuers, validate audiences, and protect lookups derived from token data. In particular, never automatically fetch URLs from `jku` or `x5u` headers in untrusted tokens; doing so can create an SSRF attack vector. [RFC 8725 — JWT Best Current Practices, Sections 3.1, 3.8–3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

## 5. Signature Verification Is Only One Step

After selecting a key, the library must actually verify the signature over the raw JWS content. Base64url-decoding the payload and trusting fields inside it does not replace this step.

For an API access token, application policy must specify at least:

| Check | Expected example |
|---|---|
| Issuer | Matches realm `https://sso.example.net/realms/learning` |
| Audience | Includes target API, such as `learning-api` |
| Time | Not past `exp`; satisfies `nbf` if present |
| Token type | Matches the purpose accepted by the API |
| Algorithm | Within the preconfigured allowlist |
| Authorization | Required scopes, roles, or business conditions |

The meanings of `iss`, `aud`, `exp`, and `nbf` are defined in JWT. Allowing a small clock skew may be needed for time checks, but that skew must be configured and monitored; it is not a way to extend token lifetimes arbitrarily. [RFC 7519 — Registered Claim Names](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Do not use `azp` as a default substitute for an API's audience. If a token lacks the needed audience, check token issuance configuration and audience mappers in Keycloak, then test with a fresh token. Also never use an ID token as an API bearer token merely because both token types are signed by the same realm.

A JWKS cache stores key information, not a decision that "this user is always allowed". A token verified with a cached key must still undergo expiration, audience, and permission checks on every use as appropriate for the application architecture.

## 6. Why Cache and Why Must Caches Be Bounded?

Suppose an API receives 8,000 requests per second. If every request fetches JWKS, that API alone could generate thousands of key-read connections per second, even though the key set does not change for hours. That network cost does not improve signature verification.

Conversely, fetching once and keeping forever creates two problems:

1. Tokens using a new key may be rejected after a valid key rotation.
2. Keys removed from the trust source may continue to be accepted by the application for too long.

Thus, caching must satisfy three goals simultaneously: fast local verification, timely recognition of key changes, and bounding how long an unconfirmed snapshot is trusted.

### What Should a Cache Snapshot Contain?

An application-designed data model might include:

```text
trustedIssuer
approvedJwksUri
parsedVerificationKeys
fetchedAt
lastSuccessfulRevalidationAt
refreshAt
hardDeadline
etag / lastModified, if supplied by server
generation
refreshInFlight
nextRefreshAllowedAt
```

`refreshAt` is when revalidation should run to pick up changes. `hardDeadline` is the final limit the application policy still permits using the snapshot if revalidation fails. These are lesson design terms, not standard parameter names in Keycloak or every JWT library.

Do not use the most recent request time as the indicator that "the cache is still fresh". If every cache hit extends key age, a frequently used key could persist indefinitely without ever being revalidated against the source.

### HTTP Caching and Key Object Caching

Headers such as `Cache-Control`, `Age`, `ETag`, and `Last-Modified` inform HTTP caches. `no-cache` requires revalidation before reuse; it differs from `no-store`, which forbids storage under HTTP semantics. If server-supplied validators are used, a `304 Not Modified` response can revalidate the held representation. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).

In real deployments, HTTP caching and a library's parsed-key cache can be two separate layers. You must know whether the library honors headers or uses its own TTL, whether proxies cache responses, and where security boundaries apply. Do not assume Keycloak always returns a fixed `max-age` or that every library handles `304` identically.

If revalidation or non-storage is required, the design must honor that requirement; do not use a "minimum TTL" to silently extend reuse time. If the endpoint provides no useful cache directives, configure an explicit local policy and document it operationally.

## 7. Three Moments to Consider Reloading Keys

### 7.1. Startup Without a Snapshot

The application should fetch discovery and JWKS from configured sources, validate the documents, and only then become ready for paths requiring token verification. Caches can be proactively warmed before receiving traffic.

If keys cannot be loaded and no permitted snapshot exists, the application cannot yet prove signatures valid. Verification must never be bypassed to achieve readiness. Readiness can reflect not being ready to authenticate, while keeping liveness separate to avoid restart loops worsening a network incident.

### 7.2. Reaching the Revalidation Schedule

A refresh schedule with slight random jitter across instances prevents the entire cluster from fetching JWKS at the exact same second. This schedule must remain within permitted freshness limits.

A cache that is warmed at startup without a refresh schedule still risks failing when the first token using a new key arrives. Therefore, inspect the library's auto-refresh capability rather than just checking that the library "has a cache".

### 7.3. Token Carrying an Unknown `kid`

A new `kid` can signal a normal key rotation. OIDC describes verifiers re-fetching JWKS upon seeing an unknown key ID and keeping old keys during the transition period. [OpenID Connect Core — Rotation of Asymmetric Signing Keys](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

However, an attacker can also craft tokens with millions of different `kid` values. A rule of "fetch JWKS immediately on every unknown `kid`" turns the public endpoint into an API-driven load-amplification target.

Application design should include:

- **One in-flight refresh per issuer:** concurrent requests wait on a single task, often called single-flight.
- **Per-issuer rate limiting:** varying `kid` does not bypass the limit.
- **Short timeouts and finite retries:** verification requests do not wait indefinitely.
- **Short-term remembering of not-found results:** if using a negative cache, bound both duration and capacity.
- **Proactive refresh:** reduces the risk of an unknown-`kid` flood consuming refresh capacity right during a real rotation.

Negative-caching per `kid` alone is insufficient against attack because senders can always generate fresh values. Also never label metrics verbatim with arbitrary `kid` strings: high cardinality can overload the monitoring system.

## 8. Key Selection and Cache Update Flow

The flow below is pseudocode expressing policy, not a specific library's API:

```text
verify_request(token, trusted_route):
    policy = configured_policy_for(trusted_route)
    enforce_token_size_limit(token)
    header = parse_untrusted_header_with_limits(token)

    require header.alg in policy.allowed_algorithms
    require acceptable_kid(header.kid)

    snapshot = cache.snapshot(policy.trust_domain)
    refreshed_this_request = false

    if snapshot is absent or snapshot.requires_revalidation(now):
        result = refresh_single_flight_with_timeout(policy)
        refreshed_this_request = true
        snapshot = select_usable_snapshot(result, policy, now)
        require snapshot is usable

    key = select_unambiguous_key(snapshot, header, policy)

    if key is absent and not refreshed_this_request:
        if issuer_refresh_budget_allows(policy):
            result = refresh_single_flight_with_timeout(policy)
            snapshot = select_usable_snapshot(result, policy, now)
            key = select_unambiguous_key(snapshot, header, policy)

    require key exists
    verify_signature(token, key, policy.allowed_algorithms)
    validate_claims_for_access_token(token, policy)
    authorize_operation(token, trusted_route)
```

`trusted_route` represents the configured context of the API or tenant. If an architecture reads an unverified `iss` to select a configuration, it may use it only to look up in a governed issuer registry; after verification, issuer match must still be validated. Never use an arbitrary `iss` string to construct URLs and make network calls.

A request that already refreshed successfully and still lacks the key need not reload immediately a second time. If a key is found but the signature fails, reject the token; do not default to repeatedly fetching JWKS for every bad signature. A rotation model using new `kid` values helps cleanly separate legitimate updates from forged data.

### Publishing New Snapshots Atomically

A refresh task should execute sequentially:

1. Fetch into a temporary buffer, with bounds on timeout, body size, and key count.
2. Validate HTTP status, JSON, and JWKS structure.
3. Parse compatible verification keys, handling ambiguity per policy.
4. Recompute revalidation time and usage deadline.
5. Replace the active snapshot with the new snapshot in an atomic publication step.

Do not clear the cache immediately when starting the network call and only then parse the response. A JSON error or timeout should not instantly wipe out a snapshot that is still permitted for use.

Also do not merge every key ever seen into a list that never shrinks. After a successful fetch, keys no longer published by the source must be handled per the new snapshot and defined policy; retaining removed keys forever defeats upstream revocation.

Documents lacking matching keys must be handled explicitly. For a configured RSA verification path, a valid JWKS containing only EC keys supplies no key for that path. Do not automatically switch algorithms to "use whatever is available", and do not silently extend the old cache after a response confirms the source no longer provides matching keys.

## 9. Choosing TTL Policies and Handling Keycloak Failures

No single TTL fits every API. Cache duration depends on key rotation schedules, refresh-on-new-`kid` capability, instance count, endpoint availability, and the maximum time the system tolerates trusting an unconfirmed key.

The following example is an **illustrative policy for one system**, not a Keycloak default configuration:

| Design parameter | Illustrative value | Meaning |
|---|---|---|
| Proactive refresh interval | About 5 minutes, with jitter | Pick up changes even before tokens use a new key |
| JWKS fetch timeout | 2 seconds | Bound network wait time |
| Cache-miss refresh cooldown | 10 seconds per issuer | Limit load generated by random `kid` values |
| Snapshot hard deadline | 15 minutes from last successful revalidation | Policy limit when the source is unreachable |
| Negative cache | 10 seconds, fixed capacity | Avoid repeating identical misses |

Values apply only if compatible with endpoint cache directives and the chosen library. For systems requiring rapid key revocation, a 15-minute limit may be too long. For endpoints that are frequently unreachable, improve key-serving availability or change the verification architecture rather than implicitly allowing caches to live forever.

### Policies for Stale Snapshots Must Be Explicit

Two approaches can be weighed for known keys when revalidation fails:

| Policy | When new JWKS cannot be fetched | Trade-off |
|---|---|---|
| Must revalidate on schedule | Stop using snapshot when hard deadline is reached | Faster change detection; higher source dependency |
| Bounded stale snapshot allowed | Continue verifying with known keys within approved limit | Better service continuity; extends window where a removed key may still be trusted |

The second option is appropriate only when protocol requirements, cache directives, and security policy permit it. Either way, tokens must still have valid signatures, right issuer, audience, and unexpired timestamps. If a `kid` has never been successfully fetched, stale cache provides no evidence to accept that token.

Once the hard deadline expires, do not auto-renew because the endpoint is still failing. When returning infrastructure dependency errors to clients, HTTP status codes and retry strategies must be defined at the API. Do not report generically that every user sent bad tokens when the cause is the system failing to load keys.

### Key TTL and Token Expiration Differ

A 5-minute token lifetime does not mean the key cache must also live 5 minutes. A single key can sign many new tokens over days. Conversely, a cache may need revalidation every few minutes even when the token under inspection remains valid longer.

Do not skip `exp` checks just because the signature is valid. Nor assume a token stays valid until `exp` in every situation when key source policy changes or additional revocation mechanisms exist.

## 10. How Does Caching Interact with Key Rotation?

Consider two signing keys `K1` and `K2` with distinct `kid` values:

```text
T0: JWKS publishes K1; current tokens use K1.
T1: JWKS contains K1 and K2; K2 is staged for the transition phase.
T2: Keycloak starts signing new tokens with K2; K1 remains for verifying old tokens.
T3: After an appropriate transition window, K1 is removed from published keys.
```

Separating T1 from T2 is desirable deployment organization when configuration procedures allow pre-publishing the upcoming key. It gives applications time to fetch K2 proactively. In practice, observe JWKS and token issuance behavior to confirm each milestone rather than guessing from key names.

Keycloak supports keys currently used for signing and keys retained to verify prior signatures. Providers, priorities, enabled state, and active state affect key selection. During rotation, retain the old key long enough for artifacts still depending on it. [Keycloak Server Administration Guide — Configuring realm keys](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

From the API perspective:

- At T2, the first request using K2 may trigger a refresh if an instance has not yet learned of this key.
- Tokens using K1 continue verifying as long as K1 remains trusted and tokens remain valid.
- After T3, each instance notices K1 removal when updating or having its snapshot evicted.
- A proxy or CDN caching old JWKS can delay recognition even when the application makes network calls.

For a set of APIs handling only access tokens, a reference milestone for keeping the old key is:

```text
time K1 signing stopped
  + maximum K1 access token lifetime accepted by those APIs
  + approved clock skew
  + operational margin
```

This calculates only for the identified token set. When deciding to remove a realm key, administrators must also inventory ID tokens, refresh/offline tokens, cookies, or other relevant integrations. Do not take one API's access token TTL as the safe time to delete a key across the entire platform.

### Routine Rotation and Key Compromise Require Different Policies

In routine rotation, keeping an overlap phase reduces disruption. When a private key is compromised, prolonging trust in the old key can let an attacker forge tokens.

Locally verifying applications do not automatically know a key was compromised merely because an administrator deleted it in Keycloak. Reaction time also depends on caches across APIs, proxies, sidecars, and update mechanisms. Therefore, incident plans need ways to force reloads or block affected keys/issuers, bound change propagation time, and re-verify using controlled test tokens.

Do not assume user logout or not-before policy changes in Keycloak are immediately known by independent JWT libraries. If online token state checks are required, design that mechanism separately; JWKS itself is not a per-user token revocation list.

## 11. Multiple Instances and Multiple Tenants

### Per-Instance Local Cache

The advantage is that verification does not depend on an external cache store on every request. In exchange, each instance needs consistent refresh scheduling, cache-age metrics, and cache eviction behavior. Adding hundreds of instances at once can create a simultaneous fetch spike, requiring controlled warmup and jitter.

### Shared Cache

A shared store can reduce JWKS fetches from Keycloak, but becomes a component affecting the entire authentication path. Public keys are not secret, yet **integrity of key data is critical**: anyone able to alter the trusted key set can alter which keys APIs verify against.

If using a shared cache, restrict write permissions, bind entries with issuer and policy version, protect transport channels, and define behavior when the shared store fails. Never treat arbitrary entries in a cache shared with application data as trusted configuration by default.

### Dynamic Tenants

If each tenant has a realm, add issuers to the registry only through an authenticated administrative workflow. Bound the number of issuers, JWKS size, and stored key counts. A token with an unregistered issuer must be rejected without triggering arbitrary discovery.

If multiple tenants share one realm, JWKS can be shared per the realm's trust domain, yet tenant decisions and resource authorization still require independent checks. Sharing a signing key does not grant permission to read another tenant's data.

## 12. Observability and Troubleshooting

Useful metrics include:

| Metric | What to observe |
|---|---|
| Cache hit rate | Are requests finding keys locally? |
| Age since last successful revalidation | Which snapshots are approaching the hard deadline? |
| Successful/failed refresh counts | Is the key source stable? |
| JWKS fetch latency | Are timeouts appropriate for the network? |
| Requests encountering unknown `kid` | Key rotation, wrong realm, or anomalous traffic |
| Signature, issuer, audience, time errors | Avoid lumping all errors into one cause |
| Rate-limited refreshes | Is there a miss flood or overly tight configuration? |

Logs should record internal error codes, configured issuer, snapshot version, and necessary refresh details. Do not log full bearer tokens, client secrets, or unnecessary personal data. For client-supplied `kid` values, cap length and sanitize output to prevent log injection or uncontrolled log growth.

| Symptom | Hypothesis to check | First check |
|---|---|---|
| Errors appear right after rotation | Cache lacks new key; miss refresh blocked | Compare token `kid` against live JWKS and refresh schedule |
| Only some instances fail | Divergent snapshots or network connectivity | Compare cache age, generation, and endpoint results per instance |
| Key deleted yet old tokens still pass API | API/proxy retains key; app merges keys unboundedly | Inspect active snapshot, headers, and revalidation timestamps |
| `kid` exists yet signature fails | Wrong issuer, tampered token, or wrong key material selected | Check trust domain, algorithm, and verification library |
| Signature valid yet API rejects | Audience, time, or permissions fail | Inspect claim validation error codes and token issuance config |
| JWKS traffic spikes | Cache recreated per request; no single-flight; random `kid`s | Compare miss rate, in-flight tasks, and per-issuer limits |
| Endpoint body is HTML | Reverse proxy or misrouting | Check HTTP headers and advertised discovery URLs |

During incidents, use short-lived test tokens from a test realm. Decoding headers and payloads aids investigation; concluding a token is valid must rely on the entire verification chain.

## 13. Pre-Production Verification Practice

Use a test realm and a test API configured with a dedicated audience. Document the caching policy of the library in use rather than inferring it from parameter names.

Execute the following scenarios:

1. **Warmup:** send multiple requests with valid tokens and confirm JWKS is not fetched on every request.
2. **New key:** add a new signing key via the realm procedure, obtain a new token, and confirm the API picks up the new key without restarting the entire cluster.
3. **Overlap:** confirm both old and new tokens verify while both corresponding keys remain trusted and tokens remain unexpired.
4. **Key removal:** under controlled test conditions, remove the old key and measure how long each instance takes to stop using it.
5. **Endpoint failure:** block JWKS connectivity in a controlled way; confirm tokens using known keys are handled strictly per allowed policy and tokens using unknown keys never skip verification.
6. **Snapshot deadline expiry:** maintain the failure long enough in testing and confirm the system does not extend cache indefinitely.
7. **Concurrent misses:** send many tokens with nonexistent `kid`s, verify fetch counts stay bounded and memory does not fill.
8. **Wrong context:** use an unexpired token with wrong audience or wrong realm; verify a valid signature from its issuer does not make the API accept the wrong context.

Results need quantitative evidence: JWKS call counts, time to adopt a new key, maximum cache age, failed requests during transition, and rejection reasons. A test showing only that "the current token can access the endpoint" does not prove the system handles the key lifecycle properly.

## 14. Decisions to Document Clearly in Design

Before finalizing an integration, development and operations teams should agree on:

- Which issuers are trusted and who is authorized to add new issuers.
- How discovery, JWKS endpoints, and allowed algorithms are validated.
- Required audiences, token types, and mandatory claims per API.
- How keys are selected when `kid` is missing, duplicated, or incompatible.
- Refresh timing, miss refresh limits, and snapshot hard deadlines.
- Conditions permitting stale snapshots and behavior when no usable keys remain.
- How caches are warmed, updated, and cleared across all instances.
- How to shorten trust duration for an old key during a key-compromise incident.

Good JWKS design lets applications verify fast locally, adopt new keys in a controlled manner, and know when there is no longer enough proof to accept a token. The cache is part of the trust boundary: even public data must have verified origin, finite lifetime, and observable update mechanisms.
