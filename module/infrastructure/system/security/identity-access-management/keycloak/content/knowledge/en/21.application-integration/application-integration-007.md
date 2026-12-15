# Discovery, JWKS, and Signing Key Rotation

Applications integrating with Keycloak need to know the OIDC endpoints and how to retrieve public keys to verify tokens. When Keycloak rotates signing keys, applications must pick up the new key while still handling older tokens that remain valid per policy.

Three related mechanisms are **Discovery**, which provides issuer metadata; **JWKS**, which publishes the public key set; and **key rotation**, which shifts signing to a new key with a plan to maintain or revoke trust in the old key.

This lesson uses the `platform-prod` realm at `https://identity.example.org` and the `learning-api` API. The content applies across multiple languages and platforms, independent of Java or Spring.

## 1. The Trust Chain Starts from a Configured Issuer

A safe approach is to predefine the issuer the application trusts:

```text
https://identity.example.org/realms/platform-prod
```

From this issuer, the application fetches metadata, checks the `issuer` field, and then uses the corresponding `jwks_uri` to fetch the key set. Afterward, the application verifies tokens according to its security contract.

```mermaid
flowchart LR
    C[Pre-configured trusted issuer] --> D[Discovery metadata]
    D --> I[Verify issuer and endpoints]
    I --> J[JWKS from accepted jwks_uri]
    J --> K[Select key matching kid, alg, and usage]
    K --> V[Verify signature and claims]
    V --> P[Enforce permissions at API]
```

Do not invert this chain into: reading `iss` from an unverified token, accessing whatever address it points to, and trusting the returned key. If a service supports multiple issuers, an allowlist or controlled tenant onboarding mechanism is required to map tokens to their corresponding trusted configuration.

An unverified `iss` can act as a routing hint within an allowed issuer set. It is not proof that the token was genuinely issued by that issuer.

## 2. Discovery Provides Endpoints and Protocol Capabilities

For the example realm, the Keycloak endpoint is:

```text
https://identity.example.org/realms/platform-prod/.well-known/openid-configuration
```

Public metadata can be read with a request requiring no bearer token:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/.well-known/openid-configuration'
```

An illustrative excerpt of the response:

```json
{
  "issuer": "https://identity.example.org/realms/platform-prod",
  "authorization_endpoint": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/auth",
  "token_endpoint": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/token",
  "jwks_uri": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/certs"
}
```

This snippet illustrates the structure; real metadata also contains other protocol capabilities. Discovery allows libraries to locate endpoints from the issuer configuration instead of assembling every path manually. Keycloak documents these endpoints in the [OpenID Connect guide](https://www.keycloak.org/securing-apps/oidc-layers).

### 2.1. Exact Issuer Matching

The received metadata must have an `issuer` matching the issuer the application trusts; tokens must also be validated against that issuer. Matching rules are specified in [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfig).

Differences in scheme, hostname, port, path, or trailing slash can cause matching to fail. Never rewrite the issuer string ad hoc to make tokens pass without understanding the root cause.

A real-world case is Keycloak running behind a reverse proxy where metadata advertises an internal hostname while tokens carry the public hostname. Fix the hostname/proxy configuration and access path so the system is consistent, rather than disabling issuer verification.

### 2.2. Discovery Does Not Grant Arbitrary Additional Trust

The application needs policies for endpoints retrieved from metadata: HTTPS, certificate verification, redirect limits, and permitted target networks. Never use a caller-supplied endpoint directly as a target to send client credentials, codes, or tokens.

`jwks_uri` does not necessarily follow a single fixed path across all OIDC providers. However, it must come from the metadata of an already-verified issuer and satisfy integration policy; a multi-tenant setup must never allow arbitrary access to internal addresses or infrastructure metadata services.

## 3. JWKS Is a Set of Public Keys, Not a Single Key

A **JSON Web Key (JWK)** represents a key in JSON format. A **JSON Web Key Set (JWKS)** contains a `keys` array. In Keycloak, the `certs` endpoint publishes the realm's enabled public keys per configuration.

Example request:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/certs'
```

An illustrative JWKS during a key transition phase:

```json
{
  "keys": [
    {
      "kid": "signing-key-old",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS_OLD>",
      "e": "AQAB"
    },
    {
      "kid": "signing-key-new",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS_NEW>",
      "e": "AQAB"
    }
  ]
}
```

Values in `<...>` are placeholders, not keys usable to verify tokens.

| Field | Meaning |
|---|---|
| `kid` | Key ID hint for the verifier to pick a suitable candidate |
| `kty` | Key type, such as RSA or EC |
| `use` | Intended usage when declared, e.g. `sig` for signatures |
| `key_ops` | Allowed operations for the key when declared |
| `alg` | Algorithm associated with the key when declared |
| `n`, `e` | Public parameters of an RSA key |

Some metadata fields are optional depending on the specification and key type; handle them with an appropriate JOSE library rather than forcing every JWK into the same shape. The format is defined in [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html).

Public JWKS does not contain private keys used to sign tokens. For public RSA keys, private parameters such as `d`, `p`, and `q` are not data to distribute to verifying APIs.

Never pick `keys[0]` assuming it is always the current key. The set may contain multiple signing keys, multiple algorithms, or keys with different purposes; array order is not a trust policy.

## 4. `kid` Selects a Candidate; the Signature Proves Integrity

An illustrative JWS protected header:

```json
{
  "alg": "RS256",
  "kid": "signing-key-new",
  "typ": "JWT"
}
```

Before the signature is verified, values read from the token are insufficient to trust the payload. `kid` helps find a candidate within the trusted key set; it does not make a token valid on its own.

The verifier must:

1. Select the issuer configuration from trusted sources.
2. Enforce the integration's algorithm allowlist rather than accepting whatever `alg` the token presents.
3. Select a key matching `kid`, key type, algorithm, and intended usage per contract.
4. Verify the signature using a JOSE library.
5. Verify remaining claims and token-type conditions.

Never use an RSA public key as an HMAC secret just because the token declares `HS256`. Never accept `alg=none` in an API requiring signed tokens. Algorithm and key validation principles are stated in [JWT Best Current Practices — RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.1).

Do not fetch URLs from `jku`, `x5u`, or trust embedded keys provided by a caller in a token unless the integration has a dedicated authorization and verification mechanism. A header pointing to the token creator's own key cannot replace the trusted issuer's JWKS.

Nor should `kid` be interpolated into file paths or queries without treating it as untrusted input. In standard designs, it is used solely for bounded lookup in a key set retrieved from a valid source.

## 5. Signature Verification Is Not Full Token Validation

A token with a valid signature can still be unsuitable for the current request:

- Issued for a different API.
- Expired or not yet valid.
- Belonging to an issuer outside the service's configuration.
- A different token type, such as an ID Token mistakenly sent in place of an access token.
- Carrying a valid identity but lacking permission on the business object.

`learning-api` must validate issuer, audience, expiration, token type, and issuance-contract requirements, and only then apply authorization by resource, action, and tenant.

A realm can issue tokens for many applications. Sharing realm keys does not make every application's tokens acceptable by every API. Therefore, a valid JWKS and valid signature do not replace audience validation.

When supporting multiple issuers, the key cache must be partitioned by issuer or by an issuer-bound JWKS source. The same `kid` can appear across two issuers; `kid` is not a globally unique key across all systems.

## 6. Caching JWKS to Balance Latency and Freshness

It is unnecessary to re-fetch full metadata and JWKS on every API request. Yet hardcoding a public key into a bundle or config without an update mechanism makes the next rotation likely to cause an outage.

A cache design should include:

| Component | Requirement |
|---|---|
| Partitioning | By trusted issuer/JWKS source |
| Refresh interval | Bounded, aligned with HTTP caching and system policy |
| Timeouts and size limits | Prevent verification requests from hanging indefinitely or downloading oversized payloads |
| Unknown `kid` | Controlled refresh mechanism with bounded retries |
| Endpoint errors | Clear behavior defined for known keys vs. absent keys |
| Observability | Visibility into last successful fetch, cache age, and failed refresh counts |

If the endpoint supports `ETag`, `Last-Modified`, or appropriate cache directives, clients can use conditional requests per library and policy. Do not assume every proxy or Keycloak version returns the same set of headers.

### 6.1. An Unknown `kid` Does Not Mean Trusting the Token

When a token presents a `kid` absent from the cache, Keycloak may have just rotated keys. The client re-fetches JWKS from the trusted source, locates the key, and retries verification. If still no matching key exists, the token is rejected.

Do not refresh infinitely per request. An attacker sending many tokens with random `kid` values can trigger a JWKS fetch storm if every miss triggers an independent network request. Per-issuer rate limits, single-flight coalescing of concurrent refreshes, cooldowns, or brief negative caching are needed per design.

Excessively long negative caching can also cause valid new keys to be rejected long after rotation. Bounds must be chosen alongside the new key publication plan.

If `kid` exists yet the signature fails, the token must default to unverified. Some libraries may perform bounded refreshes to handle key changes; this behavior must be known and controlled, never turning signature errors into a reason to skip checks.

### 6.2. When the JWKS Endpoint Is Temporarily Unreachable

If the application already holds a public key still permitted by policy, it can continue verifying corresponding tokens under the designed cache contract. Tokens must still pass all checks, including expiration.

If the needed key is absent, tokens cannot be accepted merely because Keycloak lost connectivity. That case must fail safely and be classified as an inability to verify or a dependency error depending on the implementation.

Allowing expired-cache usage requires deliberate trade-offs: it improves availability but can prolong trust in a recently revoked key. Never run an unbounded stale cache without a key incident response plan.

## 7. Scheduled Key Rotation: Overlap Between New Signing and Old Verification

In Keycloak, key providers have statuses and priorities affecting signing key selection per algorithm configuration. A passive key can continue serving verification of prior signatures; this differs from disabling or deleting the provider. The [managing realm keys](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_realm_keys) documentation describes Active, Passive, and rotation workflows.

A key transition plan should be described in concrete states:

| Phase | Key Signing New Tokens | Public Keys Serving Verification |
|---|---|---|
| Before rotation | `K-old` | `K-old` |
| Preparation, if deployment supports pre-publication | Still `K-old` | `K-old` and `K-new` |
| After key switch | `K-new` | Both during the overlap window |
| End of overlap | `K-new` | `K-new`, once conditions to stop trusting the old key are met |

The goal is for APIs to verify new tokens while valid older tokens are not unintentionally broken. Pre-publishing the new key must be verified against the real JWKS endpoint and library cache behavior, not just by seeing the provider in the Admin Console.

Never reuse the same `kid` for a different key pair just to keep configuration "neat." Clients may keep using the old cached key under that identifier, causing failures hard to distinguish from forged tokens.

### 7.1. Choosing the Overlap Window from Real Data

Suppose we consider only access tokens accepted by `learning-api`:

```text
Last moment a token was issued with K-old: 10:00:00
Maximum lifetime of those tokens: 10 minutes
Allowed clock skew tolerance: 1 minute
```

Under just these assumptions, the API may still need the old key until roughly 10:11:00. Add appropriate buffer time and operational conditions for propagation, caching, and actual traffic; never treat illustrative numbers as a production key-deletion schedule.

When calculating when to remove a provider from Keycloak, also account for other artifacts that might still require that key: ID Tokens per integration, cookies, refresh/offline tokens, or other functional tokens. One API's access token lifetime does not represent the entire key lifecycle in the realm.

Record the exact time old-key signing actually stopped across all relevant issuance paths. If one path kept issuing old tokens later than expected, the overlap deadline must be recalculated.

### 7.2. Do Not Change Algorithms Unintentionally

Rotating to a new RSA key using the same algorithm differs from switching from RSA to EC or changing algorithm policy. Changing algorithms requires verifying support across all libraries, allowlists, and key selection configs.

If the allowlist accepts only `RS256`, new tokens using `ES256` will be rejected even though JWKS publishes the EC key. That may be correct behavior per configuration, not a reason to allow every algorithm as a quick workaround.

## 8. Scheduled Rotation Differs from Compromised Key Response

During routine rotation, an overlap window prevents disruption. When a private key may be compromised, continuing to trust the old key means continuing to accept signatures an attacker holding the key can forge.

An incident response plan must cover:

1. Stop issuing with the affected key and switch to a new key.
2. Remove the compromised key from trust scope via an emergency procedure.
3. Refresh or invalidate corresponding caches across all relevant resource servers and gateways.
4. Review session states, tokens, and supplementary architectural containment measures.
5. Confirm every enforcement point actively rejects tokens signed by the affected key.

Removing a key from JWKS does not push commands to every library holding a copy. For an already-known `kid`, an API may have no reason to reload immediately; a "refresh on unknown kid" mechanism alone is insufficient for revoking a cached old key.

Similarly, a not-before policy or product push mechanism only works in components that actually support and enforce it. Never assume every cross-platform JWT library automatically picks up Keycloak's revocation settings.

Accept that emergency remediation may cause active tokens to be rejected and force re-authentication. The goal is to bound trust in the compromised key within a defined scope, rather than extending an overlap window like a routine rotation.

## 9. Verifiable Rotation Execution Process

A reference operational workflow:

1. **Inventory verifiers.** Include APIs, gateways, jobs, integration partners, and environments that may receive relevant tokens.
2. **Record current configuration.** Issuer, allowed algorithms, currently signing `kid`, token lifetimes, and JWKS cache policy per client group.
3. **Prepare the new key.** Keep the private key within appropriate management boundaries; confirm the public key appears as planned.
4. **Verify update capability.** Cover warm cache, cold cache, unknown-kid limits, and any proxies/CDNs.
5. **Switch signing key.** Confirm new tokens carry the expected `kid` and algorithm on all required token-issuance flows.
6. **Monitor the overlap window.** Verify both valid old tokens and new tokens succeed while monitoring signature errors.
7. **Retire the old key once eligible.** Base this on actual artifacts and revocation plans, not merely a fixed calendar day count.
8. **Verify post-change state.** All replicas use the desired trust state; no verifier still depends on an old hardcoded key.

Never include private keys or intact tokens in rotation reports. Public identifiers like issuer, `kid`, algorithm, timestamps, and check results are typically sufficient for technical tracking.

## 10. Diagnosing Failures at the Right Layer

| Symptom | Potential Causes to Check |
|---|---|
| Discovery returns mismatched issuer | Wrong realm, public hostname, proxy, or configured issuer |
| JWKS reachable but `kid` missing | Stale/forged token, stale cache/proxy, wrong issuer, key removed or not yet published |
| `kid` present yet signature fails | Tampered token, wrong key, reused `kid`, algorithm or JOSE handling mismatch |
| Only some replicas fail after rotation | Different local cache ages, differing egress/DNS, inconsistent libraries or configs |
| Valid signature yet API still rejects | Audience, expiration, token type, tenant, or permissions mismatch |
| Keycloak unhealthy under burst of unknown tokens | Unbounded JWKS refresh or lack of concurrent request coalescing |
| Key deleted yet tokens still accepted | Verifiers still cache the key and have not enforced corresponding revocation |

Logs should distinguish untrusted issuer, key not found, invalid signature, and invalid claims. Avoid returning excessive internal details to callers while keeping appropriate diagnostic data in observability systems.

Useful metrics include cache age, last successful refresh timestamp, metadata/JWKS fetch failures, unknown `kid` counts, and verification failures grouped by reason. Never use tokens or unbounded caller inputs as high-cardinality metric labels.

## 11. Key Verification Scenarios

- Both unexpired old tokens and post-switch new tokens verify during the planned overlap window.
- New token arrives while API holds only old cache: refresh finds the right key without infinite retries.
- Tokens with unlisted issuers, wrong audiences, disallowed algorithms, or tampered signatures are rejected.
- Bursts of tokens with random `kid` values do not cause unbounded JWKS requests.
- Keycloak or JWKS temporarily unreachable: behavior for known vs. unknown keys adheres to contract.
- A revoked key is no longer accepted by any replica after emergency invalidation.
- No code path fetches keys from arbitrary `jku`/`x5u` headers or discovers unauthorized issuers.

Discovery and JWKS help automate integration details, yet trust sources must still be explicitly configured and verified. Rotation succeeds when the new key is used properly, the old key remains trusted only within its intended window, and every verification point enforces the system's expiration, issuer, audience, and algorithm policies.