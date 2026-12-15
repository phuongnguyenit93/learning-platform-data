# API Verification of Signature, Issuer, Audience, and Expiration

## 1. A Valid Token Must Match Both Issuing Source and Intended Target

An API receiving a JWT cannot simply decode the payload and read roles. A caller could forge a similarly structured string, present a token from another realm, send an ID token instead of an access token, or send a valid access token intended for a different API.

For an API integrating with Keycloak, access token validation must answer at least four questions:

1. Does the token carry a valid signature from a trusted key?
2. Does `iss` match an accepted authorization server or realm?
3. Does `aud` permit using the token at this API?
4. Is the token within the accepted time window?

All four check groups must go together. A valid signature does not compensate for a wrong audience; a matching audience inside an unverified token carries zero security value.

After token validation, the API must still check permissions on specific actions and data. A valid token does not automatically grant permission to delete all resources.

## 2. JWTs Have Structure, Yet Decoding Is Not Verification

A signed JWT typically has three dot-separated parts:

```text
base64url(header).base64url(payload).base64url(signature)
```

Example header:

```json
{
  "alg": "RS256",
  "kid": "<key-id>",
  "typ": "JWT"
}
```

Example abbreviated payload:

```json
{
  "iss": "https://sso.example.com/realms/company",
  "sub": "<subject-id>",
  "aud": ["invoice-api"],
  "azp": "portal-web",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000300,
  "resource_access": {
    "invoice-api": {
      "roles": ["reader"]
    }
  }
}
```

Timestamps only illustrate the NumericDate structure, not real tokens for live testing. Real tokens must be verified against the server's clock.

Before verification, both header and payload are sender-supplied data. Seeing `alg`, `iss`, or `roles` in JSON does not prove they are trustworthy.

Signatures protect integrity and issuing origin under a trusted-key model. They do not encrypt JWT contents. Never place data that any token holder is forbidden to see inside a JWT solely because the token is signed.

If tokens use another format, such as opaque tokens or encrypted tokens in a supported design, the API must use an agreed processing method. Do not attempt to split every access token into three parts and skip checks when parsing fails.

## 3. Defining Trust Configuration Before Accepting Requests

An API should have an explicit contract, conceptually illustrated as:

```yaml
trustedIssuer: https://sso.example.com/realms/company
expectedAudience: invoice-api
allowedAlgorithms:
  - RS256
requireExpiration: true
clockToleranceSeconds: 30
```

This is an illustrative configuration, not exact parameter names of a specific library. Algorithms and clock tolerance must match the actual deployment. If Keycloak is configured to use another algorithm, align and verify explicitly rather than permitting all algorithms.

Data that must never be taken arbitrarily from requests includes:

- List of trusted issuers.
- Key-fetching URLs.
- Audiences the API will accept.
- List of allowed algorithms.
- Rules bypassing expiration or signature checks.

In multi-realm systems, a configuration from a pre-registered set can be selected based on controlled context. Never use an unverified `iss` claimed by a token to automatically fetch metadata from arbitrary hostnames on the Internet or internal network.

If the same API accepts tokens from multiple issuers, key caches and identity mappings must preserve issuer context. Identical `kid` or `sub` values across two realms do not automatically share the same meaning.

## 4. Signature Verification Using Trusted JWKS

Keycloak publishes OIDC metadata at the appropriate realm path:

```http
GET /realms/company/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
```

Metadata includes `jwks_uri` to fetch the public key set. In typical Keycloak setups, the key endpoint looks like:

```text
https://sso.example.com/realms/company/protocol/openid-connect/certs
```

Hostnames or path prefixes may vary per deployment. Discovery must start from a trusted issuer, and metadata must match that configuration.

High-level workflow:

```mermaid
flowchart LR
    T[Access token] --> H[Read header as untrusted data]
    H --> K[Select key from trusted issuer JWKS]
    K --> A[Verify algorithm and key suitability]
    A --> S[Verify signature via library]
    S --> C[Validate issuer, audience, timing, and token type]
    C --> P[Authenticated principal]
```

### `kid` Is Only a Key-Lookup Hint

`kid` helps locate a key within a trusted key set. It does not authorize fetching an arbitrary key, does not make a key trustworthy merely by matching a name, and must never be used as a file path.

Do not trust a `jku`, `x5u`, or other key address self-declared by a token if outside the trust contract. Do not allow a library to dynamically expand key sources without explicit control.

If no suitable key is found per configuration, do not skip signature verification. The library should handle key selection and compatibility checks across algorithm, key type, and key usage.

### Algorithms Must Be Allowlisted

Do not treat the token's `alg` as the sole determinant of how verification runs. The API must restrict accepted algorithms and enforce matching key types.

Never accept unsigned tokens as valid access tokens in a configuration requiring signatures. Nor fall back to a different key or secret simply so a caller-selected algorithm can execute.

Use an appropriate JWT/OIDC library that handles cryptographic rules and formatting edge cases. Do not compare signature strings manually or reassemble payloads using generic JSON code.

## 5. Key Rotation and JWKS Caching

Local verification typically requires caching keys to avoid calling Keycloak on every request. The cache must support key rotation and have a clear refresh policy.

A typical pattern:

1. Use an acceptable matching key from the cache.
2. Upon encountering an unknown `kid`, refresh from the trusted JWKS within configured limits.
3. Retry verification once per the library's mechanism.
4. If still no suitable key exists or verification fails, reject the token.

Do not fetch JWKS without rate limits for every token bearing a random `kid`. Timeouts, rate limits, or single-flight refresh coordination are needed to prevent unintended load.

During rotation, the authorization server may need to retain old public keys long enough to verify unexpired tokens, depending on deployment policy. Test tokens signed both before and after rotation.

If JWKS is temporarily unreachable, valid cached keys may continue being used per policy. Never turn network errors into accepting unverified tokens, nor retain cached keys indefinitely without lifecycle management.

Emergency removal of an old key may render unexpired tokens unverifiable; this distinguishes routine key rotation from incident response when key compromise is suspected. The API needs verified behavior for both scenarios.

## 6. `iss`: Which Realm Issued the Token?

A realm's issuer may look like:

```text
https://sso.example.com/realms/company
```

The API must validate the issuer strictly per configuration and library rules. Never use substring checks such as:

```text
iss contains "example.com"
```

A hostname containing that string or another realm on the same server does not automatically become a trusted issuing source.

Issuer mismatches can arise when:

- Calling a production API with a development environment token.
- Using another realm on the same Keycloak server.
- Public URL configuration is inconsistent behind a reverse proxy.
- Confusing an internal node URL with the issuer the token actually uses.

Do not disable issuer validation to paper over a misconfigured hostname. Align the published issuer, metadata, and token-receiving component configurations.

With multiple valid issuers, each issuer must have controlled key configurations and mapping rules. Never verify signatures against a shared key pool while ignoring the issuing source.

## 7. `aud`: Which API Is Permitted to Use This Token?

Audience identifies the target for which the token was issued. A valid token for `profile-api` is not automatically valid at `invoice-api`, even with the same issuer and user.

`aud` may be a single string or a list per the token contract. The API must verify the exact accepted audience using exact matching per the library.

```text
Expected API: invoice-api

Token aud = [invoice-api]               -> passes audience check
Token aud = [profile-api, invoice-api]  -> may pass per contract
Token aud = [profile-api]               -> fails
Token missing required aud              -> fails
```

Do not perform prefix or substring matching. `invoice-api-admin` does not equal `invoice-api`.

### `azp` Does Not Replace `aud`

A token might contain:

```json
{
  "azp": "portal-web",
  "aud": ["invoice-api"]
}
```

`azp` identifies the authorized party in this token format; it does not serve the same role as the token's target recipient. An API should not use `azp=portal-web` to waive the absence of its own audience.

If policy further restricts which clients may call the API, that is an additional check per the agreed contract. It does not replace audience validation.

### Configuring Audience in Keycloak

Do not assume the client ID that requested the token automatically appears as the desired API audience. Audience depends on mappers, client scopes, roles, and related configuration.

An audience mapper or equivalent mechanism may be needed so the token carries the `invoice-api` target. If using optional client scopes, verify the scope-request flow and actual resulting tokens.

Do not resolve missing-audience errors by letting the API accept every token in the realm. Nor add a laundry list of unnecessary audiences just so every integration can call every API.

## 8. `exp`, `nbf`, `iat`, and the Server Clock

JWT time claims typically use NumericDate: seconds since the Unix epoch in UTC.

| Claim | Meaning | What the API Must Do |
| --- | --- | --- |
| `exp` | Time when token expires | Reject once past accepted limits; the access token contract should require this claim |
| `nbf` | Time when token becomes usable | If present, reject before this time beyond chosen tolerance |
| `iat` | Time when token was issued | Validate per profile or policy; does not replace `exp` |

JWT specifications generally do not mandate every claim in every case. The API must explicitly enforce requirements of its accepted token profile, such as requiring `exp` and rejecting tokens missing it.

Do not compute `iat + an assumed interval` to substitute for a missing `exp` forbidden by the contract. If a separate maximum token age exists, that is an additional policy that must be configured explicitly.

### Clock Tolerance Must Be Small and Justified

Two servers may experience clock skew. A small tolerance avoids unnecessary boundary failures, while also widening the token acceptance window.

Conceptually, with tolerance `L`:

```text
Token is not expired if current time is still before exp + L
Token is not premature if current time + L reaches nbf
```

Libraries may define exact boundary comparison rules; apply consistently and test. An example 30-second tolerance is neither a mandatory requirement nor suitable for every system.

Do not configure hours of tolerance to mask broken NTP or confuse milliseconds with seconds. Synchronize clocks across API nodes, Keycloak, and related infrastructure.

Never use browser- or caller-device-reported time to decide whether a token has expired. Nor compare local time strings formatted in a UI timezone.

`iat` does not prove the user just entered a password. If business logic requires fresh authentication, use appropriate OIDC mechanisms and data such as verified authentication context or authentication time per the design.

## 9. Preventing Token Type Confusion

The same issuer may mint multiple token types for different purposes. The API must accept strictly the right access token per the integration profile.

| Artifact | Primary Purpose | Usable as API Access Token? |
| --- | --- | --- |
| Authorization code | Exchanged for tokens during login transaction | No |
| ID token | Conveys authentication result to an OIDC client | No |
| Refresh token | Obtains new access tokens per granted authorization | No |
| Matching access token | Accesses a resource server | Yes, after verification and authorization checks |
| Logout token | Protocol logout message | No |

A `typ=JWT` header merely describes the token encoding, not proof that it is an API access token. Type values or classifying claims may depend on version and configuration; do not require a specific value without checking the token profile.

Defenses include separating flows, checking issuer, audience, token type per library and profile, and verifying mandatory claims. Never accept a token solely because its signature is valid and `sub` is present.

If an application acts as both an OIDC client and an API provider, still separate callback ID token processing from business endpoint access token validation.

## 10. Pattern for API Validation Flow

The pseudocode below expresses responsibilities, not a specific library's API:

```text
function authenticateRequest(request):
    bearer = readSingleBearerToken(request)
    require bearer is present and within accepted size limits

    config = selectTrustedApiConfiguration(request.route)

    verified = trustedTokenLibrary.validateAccessToken(
        token = bearer,
        issuer = config.issuer,
        audience = config.apiAudience,
        allowedAlgorithms = config.allowedAlgorithms,
        keySource = config.trustedJwksSource,
        requireExpiration = true,
        clockTolerance = config.clockTolerance,
        tokenProfile = config.acceptedAccessTokenProfile
    )

    require verified subject and required claim structures are valid

    return Identity(
        issuer = verified.issuer,
        subject = verified.subject,
        claims = verified.claims
    )
```

After this step, the endpoint proceeds to authorization:

```text
identity = authenticateRequest(request)
resource = resolveResourceWithinAuthorizedTenant(identity, request.resourceId)
require identity is allowed to perform required action on resource
perform operation
```

Do not build a principal from unverified claims and merely set a flag "verify signature later." Never let an exception branch return a decoded token as a valid identity.

Libraries and middleware must be configured to perform full validation rather than assuming a function named `verify` automatically enables desired issuer and audience checks.

## 11. Token Validation Is Not Real-Time Permission Evaluation

Local JWT verification answers whether the token is valid according to the checked signature, claims, and timestamps. It does not ask Keycloak on every request whether the user was just locked, a role was just removed, or the session was just logged out.

Example:

```text
10:00 -> Access token issued, exp at 10:05
10:01 -> Administrator changes user permissions
10:02 -> API receives the token issued at 10:00 again
```

If the API only validates tokens locally, claims may still reflect 10:00. Effective validity depends on revocation mechanisms, not-before policies, supplementary checks, and the receiver's design.

Define acceptable latency and appropriate measures, such as short token lifetimes, online permission evaluation, introspection, or business-state checks. Do not portray introspection as an automatic guarantee that all business policies are re-evaluated.

At the same time, a valid bearer token can be used by anyone who obtains it. A signature does not prove the request sender is the sole party who ever held the token. HTTPS transport, storage protection, and logging hygiene remain necessary.

## 12. Introspection and Non-Local-JWT Tokens

If the contract uses introspection, the API calls the authorization server's trusted endpoint using configured authentication. Never accept a caller-sent `active=true` JSON payload and treat it as Keycloak's response.

Verify token status and required details per contract, including target usage, expiration, subject, and associated permissions. `active=true` does not automatically grant all scopes, roles, or access across every resource.

If the endpoint or profile lacks information required for a decision, resolve that in the integration design; do not drop audience checks or resource boundaries.

Do not use introspection as an ad-hoc fallback so a JWT with an invalid signature can still pass under looser rules. Each token type and validation path must have an explicit contract.

Network errors when a fresh result is needed must never automatically convert into allowance. If introspection results are cached, cache lifetimes and usage conditions must align with revocation requirements.

## 13. Error Responses and Observability

Missing or invalid authentication credentials typically lead to `401`; a valid identity lacking permissions typically leads to `403`, per the API contract and authentication mechanism in use.

Do not return key details, tokens, or full claims in error responses. Internal reason codes may be logged, such as:

```text
signature_validation_failed
issuer_not_allowed
audience_not_accepted
token_expired
token_not_yet_valid
required_claim_missing
```

Logs should include request correlation IDs and constrained diagnostic context. Do not log raw tokens, Authorization headers, or unnecessary user data.

Values read from an unverified token remain untrusted data, even when logging. Avoid turning them into authenticated identities in reports or enabling arbitrary log injection.

Do not accept tokens in query strings for API convenience unless explicitly designed into the contract. URLs readily appear in browser history, access logs, and monitoring tools. Use proper bearer token transmission over HTTPS.

## 14. Access Token Validation Testing Matrix

| Test Case | Expected Result |
| --- | --- |
| Valid token with right issuer, audience, and timing | Passes validation, proceeds to authorization |
| Modified claim retaining old signature | Rejected |
| Unsigned token or algorithm outside allowlist | Rejected |
| Key from another issuer sharing the same `kid` | Not trusted merely because `kid` matches |
| Unknown `kid`, refreshed JWKS still lacks key | Rejected |
| Routine key rotation | Pre- and post-rotation tokens handled per policy |
| Token from another realm or environment | Rejected if outside trusted configuration |
| Valid signature but audience lists only another API | Rejected |
| Correct `azp` but missing API audience | Rejected |
| List-form audience containing exact API | Handled per chosen contract |
| Expired token, before `nbf`, or missing mandatory `exp` | Rejected per time rules |
| Clock skew near tolerance boundary | Correct and consistent results across nodes |
| ID token, refresh token, or logout token sent to API | Not accepted as an access token |
| Malformed JWT or oversized token | Rejected cleanly |
| JWKS or introspection unavailable | Does not bypass checks; cache used only per policy |
| Valid authenticated token lacking business permission | Disallowed from performing unauthorized actions |

Use appropriate test tokens and keys for cryptographic cases along with a controlled test issuer. Never modify a token and alter production configuration just to make it pass.

Whenever changing Keycloak mappers, client scopes, audiences, signing algorithms, hostnames, or proxy configurations, re-run relevant tests. Such changes can directly impact the contract between issuer and API.

A properly validating API proves more than that a token carries a signature. It proves the token came from a trusted source, was issued for use at that exact API, remains within its permitted time window, and is the exact credential type accepted by the endpoint. Only after that step do claims become trustworthy inputs for authorization.