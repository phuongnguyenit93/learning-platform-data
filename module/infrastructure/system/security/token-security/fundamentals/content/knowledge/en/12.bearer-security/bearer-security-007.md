# Limiting token lifetimes

## 1. Why must bearer tokens have an expiration?

A **Bearer token** is a credential that any holder can present to a resource server (RS) to exercise the permissions it represents. Unlike tokens bound to a sender's key, ordinary bearer tokens **do not require proving possession of a private key** when calling an API. Consequently, an exposed access token can be copied and replayed until the RS no longer accepts it.

In the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, limiting lifetime is an essential measure to reduce the impact of **token theft**, **token replay**, and overly long-lived access. This lesson in the **Bearer security** chapter focuses on answering:

- What lifetime should an access token have, and why is there no single fixed TTL right for every system?
- What do `exp`, `nbf`, and `iat` mean in a JWT; how does clock skew affect verification?
- How do refresh tokens, login sessions, and access tokens differ in lifetime?
- How do self-verified JWTs and introspection-based opaque tokens differ in early revocation capability?
- How do you configure, test, and monitor TTLs properly in Java/Spring Security applications?

**Running scenario:** The `orders-api` accepts bearer access tokens issued by `https://auth.example.test`, with audience `orders-api` and scope `orders.read`. If this token is accidentally logged, anyone reading the logs can replay it while it remains valid. Reducing TTL from hours to minutes narrows the abuse window, yet does not stop an attacker from using the token **immediately after stealing it**, nor does it replace checks on issuer, audience, scope, or specific order permissions.

> **Principle:** Issue short-lived bearer tokens aligned with actual risk, restricted to the right resource and needed permissions; design renewal and revocation separately. "Token not yet expired" is never enough to grant access.

## 2. Commonly confused lifetime concepts

| Concept | Meaning | Example | Warning |
| --- | --- | --- | --- |
| **Access token TTL** | Period during which an access token is intended to be accepted | 5 minutes from issuance | A time limit, not proof of valid authorization |
| **JWT `exp`** | Timestamp after which the token must be rejected, factoring in clock skew policy | Unix time as NumericDate | Client-claimed values are untrusted if the JWT is unverified |
| **JWT `nbf`** | Timestamp before which the token must not be accepted | Token becomes valid after issuance time | Not an expiration time |
| **JWT `iat`** | Timestamp when the token was issued | AS issues at 10:00 | Does not replace `exp` on its own |
| **Refresh token lifetime** | Period during which a refresh credential can request new access tokens | Hours/days per AS policy | Exposed refresh tokens can enable prolonged access sessions |
| **Idle timeout** | Expires after inactivity, if the system tracks state | Session expires after 30 minutes of inactivity | Self-contained JWTs do not inherently have idle timeouts |
| **Absolute lifetime** | Maximum duration from start, regardless of activity | Maximum 8-hour session | Must not be extended indefinitely via renewals |
| **Client credential lifetime** | Lifetime of secrets, keys, or certificates used for client authentication | Keys rotated on schedule | Does not equal issued access token TTL |
| **Consent/grant lifetime** | How long a user or organization authorization/grant remains valid | Grant persists until withdrawn | Existing consent does not mean the current access token is still valid |

Three state layers usually must be managed independently:

~~~mermaid
flowchart LR
    A["Client credential / user session"] --> B["AS authenticates and evaluates grant"]
    B --> C["Refresh token / grant if issued"]
    B --> D["Short-lived access token"]
    C -->|"Request new access token per policy"| D
    D -->|"Bearer token"| E["Resource server"]
    E --> F{"Signature/introspection + iss + aud + timestamps + scope + ACL?"}
    F -->|"Valid"| G["Allow"]
    F -->|"Invalid"| H["Deny"]
~~~

A client may need to request new access tokens **many times** during a single valid session. Conversely, a still-unexpired access token may be rejected early due to revocation, permission changes, wrong audience, or an untrusted issuer.

### 2.1. Access token TTL differs from refresh token TTL

Access tokens are presented to the RS and may pass through API Gateways, backends, client SDKs, or logs if misconfigured. **Refresh tokens** are normally presented only to the AS's token endpoint and can mint new access tokens. Because an exposed refresh token has lasting impact, it requires strong policies for storage, binding, rotation or sender constraints, and a **separate lifetime limit**.

Specifically, with OAuth 2.0 `client_credentials`, clients typically **do not need refresh tokens**: when an access token expires, the client re-authenticates with the AS. Per RFC 6749, a refresh token **SHOULD NOT** be issued in this grant.

### 2.2. Do not use session lifetime in place of `exp`

A browser still holding a session cookie does not mean its old bearer access token remains usable; conversely, a user logging out client-side does not guarantee a previously copied access token is immediately invalidated at the RS. Tokens, session cookies, grants, and cached tokens have distinct lifecycles requiring explicit linkage policies if early logout enforcement is needed.

## 3. How does limiting lifetime reduce risk?

Suppose a bearer token is issued at 10:00 with a 10-minute TTL, and an attacker steals it at 10:07. If the RS checks only token expiry, **about 3 minutes remain in the abuse window**; if the token lived 24 hours, the risk could last many hours.

For a token with issuance time `t_issued`, expiration `t_exp`, and theft time `t_stolen`, remaining time can be estimated as:

\[
W_{\text{remaining}}=\max(0,\ t_{\text{exp}}-t_{\text{stolen}})
\]

This is a simplified model **omitting allowed clock skew, status caches, revocation delay, proof-of-possession, or custom policies**. If the RS allows leeway past `exp`, the effective acceptance window can slightly exceed the nominal lifetime.

### 3.1. What can a short TTL accomplish?

1. Narrows the window during which a stolen bearer token retains value.
2. Limits how long stale permissions can persist inside a self-verified JWT after a user's roles change.
3. Shortens how long the RS must keep trusting a retired signing key under a properly designed JWKS rotation strategy.
4. Reduces the value of token copies leaked into logs, caches, crash dumps, or third parties.

### 3.2. What can a short TTL NOT accomplish?

1. Does not block a stolen token from **being used immediately**.
2. Does not protect credentials/tokens from XSS, SSRF, log leaks, or compromised clients.
3. Does not make a token with the wrong `aud` or missing `scope` valid.
4. Does not revoke a stolen refresh token.
5. Does not stop unauthorized requests if the RS skips object-level authorization.
6. Does not by itself prevent replay of an unexpired bearer access token.

Therefore combine TTLs with **TLS, secure storage, narrow audience/scope, token validation, revocation, monitoring**, and when needed, **sender-constrained tokens** like DPoP or certificate-bound mTLS.

## 4. JWT timestamps: exp, nbf, iat, and NumericDate

Per RFC 7519, `exp`, `nbf`, and `iat` use the **NumericDate** type: seconds since the Unix epoch (1970-01-01T00:00:00Z), not milliseconds from `System.currentTimeMillis()`. NumericDate may represent fractional values; specific profiles may require integer seconds.

**Illustrative payload example, not a signed JWT**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400300,
  "jti": "token-example-001"
}
~~~

Here, `exp - iat = 300` seconds, a nominal **5-minute** TTL. The timestamps illustrate structure only; verifiers must compare against real time at verification, never treating the example as a usable token.

| Claim | Condition to verify | Typical mistake |
| --- | --- | --- |
| `exp` | Current time must be **before** expiration, allowing controlled leeway | Accepting expired tokens by checking only signature |
| `nbf` | Token must not be used before its valid-from time, allowing leeway | Ignoring `nbf` in the future |
| `iat` | Reasonable issuance time per token profile; if used to compute max TTL, must be present and properly typed | Confusing milliseconds with seconds or accepting arbitrary future `iat` |
| `exp - iat` | Must not exceed maximum TTL per **RS's own policy**, if the profile requires this check | Misconfigured AS issuing overly long-lived JWTs |
| `auth_time` (OIDC, if applicable) | Time end-user authenticated per OIDC profile | Confusing authentication time with access token issuance time |

**Important:** `exp` and `nbf` are optional claims in general JWTs per RFC 7519, but **the OAuth JWT access token profile RFC 9068 requires `exp` and specific claims**. A resource server may require `exp` and `iat` even if the generic JWT format does not mandate them. Never cite "optional in the generic standard" to accept unexpired-less access tokens.

### 4.1. Why not check only `exp`?

Suppose a misconfigured AS or issuer mints a JWT valid for 10 years. If the RS checks only "`exp` is in the future," it will accept an excessively long-lived token. Beyond checking `exp`, the RS can enforce:

~~~text
require iat is present (per access token contract)
require exp is present
require iat <= exp
require exp - iat <= maxAccessTokenTtl
require iat <= now + maxAllowedClockSkew
require nbf <= now + maxAllowedClockSkew (if present)
require now < exp + maxAllowedClockSkew
~~~

These checks are **supplementary policy** to cap TTL; they do not replace verifying signature, issuer, audience, and token profile. If `iat` comes from an unsigned/unverified source, this check is untrustworthy. The RS should use JOSE/JWT libraries and validators with explicit limits rather than Base64url-decoding payloads and trusting claims directly.

### 4.2. Mixing up seconds and milliseconds

In Java:

~~~java
Instant now = Instant.now();
long epochSeconds = now.getEpochSecond(); // Seconds unit
long epochMillis = System.currentTimeMillis(); // Milliseconds unit
~~~

If a system mistakenly assigns `epochMillis` to a NumericDate `exp`, the token appears to expire far in the future. The opposite error makes tokens expire immediately. Use `Instant`/`Duration` in code and library claim converters to avoid unit conversion bugs.

### 4.3. Never infer TTL from the client

The client may receive `expires_in` in the token response:

~~~json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

`expires_in` helps the **client** schedule token renewal; it cannot be sent back by the client to ask the RS to accept a token longer. The RS must verify signed `exp` (JWT) or AS-supplied status/time via introspection (opaque). In JWT systems, clients cannot edit `exp` and expect the signature to remain valid.

## 5. Clock skew and verification time tolerance

The authorization server, resource server, gateway, and client may have minor clock drift. The JWT specification lets verifiers apply a **small leeway** to compensate for drift; libraries commonly provide `clockSkew` or `JwtTimestampValidator` settings.

Example:

~~~text
AS issues at:             10:00:00
JWT exp:                  10:05:00
RS clock fast by 20s:     10:05:20 (same real moment 10:05:00)
RS Leeway:                30 seconds
~~~

Leeway avoids rejecting valid tokens near time boundaries. However, every second of leeway past `exp` also extends the **effective acceptance window**. Keep leeway small and justified; synchronize clocks via NTP/monitor clock drift rather than opening minutes or hours of leeway for convenience.

### 5.1. Two logic errors to avoid

- **Allowing overrun by stacking leeway:** A gateway accepts `exp + 60s`, and the backend adds another 60 seconds based on a newly constructed claim set. Layers must align policies and avoid cumulative drift.
- **Trusting client-supplied time:** The client sends `X-Client-Time` or an unsigned claim and the RS evaluates `exp` against it. The reference clock must belong to the trusted verifying component.

To avoid newly issued tokens being rejected by the RS as "too far in the future," also verify reasonable `iat`, `nbf`, and AS–RS clock offset. Leeway never waives mandatory `exp` requirements of the access token profile.

### 5.2. Boundary scenarios

If `exp = 10:05:00` and leeway is 0, the token must not be accepted at or after 10:05:00 (by the verifier's clock). With a 30-second leeway, the verifier may accept within the tolerance according to library semantics. **Never write hardcoded boundary tests without knowing how the library treats equality (`<`/`<=`)**; tests should use a fixed clock and verify the exact policy.

## 6. Choosing lifetimes based on risk model

No RFC mandates that every OAuth access token must live exactly **5, 10, or 15 minutes**. TTL policy is an architectural choice based on resource sensitivity, client authentication, AS/RS capacity, revocation latency, and user experience.

Questions to answer before configuring:

1. Can the token **read public data, read personal data, or transfer money**?
2. Is the token scoped to **one audience** or valid across many APIs? Is the scope narrow or overly broad?
3. Is the client a backend protecting credentials or a browser/mobile app exposed to device loss/XSS?
4. If the token leaks, can the system **revoke it immediately at the RS** or must it wait for `exp`?
5. Are DPoP/mTLS sender constraints and proper proof replay checks enabled?
6. Can the AS handle frequent token requests? Do clients cache and use single-flight renewal?
7. Are clocks synchronized? Is there enough margin for valid requests in flight?
8. How fast must logout, password changes, demotions, and account locks take effect?

### 6.1. Illustrative decision table

| Context | Starting access token TTL example | Accompanying controls |
| --- | --- | --- |
| Sensitive APIs, high-value transactions | Around 1–5 minutes | Appropriate step-up, narrow audience/scope, anomaly detection, revocation or sender constraints as needed |
| Logged-in business APIs | Around 5–15 minutes | Authorization Code + PKCE/BFF where appropriate, refresh rotation, object-level authorization |
| Backend-to-backend with protected workload identity | Around 5–15 minutes | Client authentication/federation, secure caching, least-privilege service permissions |
| Batch jobs able to reconnect to AS | Minutes to tens of minutes per risk | Client credentials, early renewal, bounded retries, AS rate limits |
| Infrequently connected devices | Requires separate analysis, sometimes longer lifetimes | Very narrow permissions, local key protection, offline policies and revocation limits |

**These are examples for design discussion, not mandatory thresholds or fixed RFC duration recommendations.** For applications requiring instant revocation, dropping TTL to 1 minute may still **miss the SLA** because a leaked token remains usable throughout that minute.

### 6.2. Balancing three costs

Shortening TTL typically yields:

| Aspect | Short TTL | Long TTL |
| --- | --- | --- |
| Replay window for an exposed token | Shorter | Longer |
| Client frequency requesting new tokens | Higher | Lower |
| Dependence on AS availability upon expiry | Usually higher | Usually lower |
| Permission update lag when relying on self-contained claims | Usually shorter | Usually longer |
| Load on token endpoint, JWKS/introspection/caches | May increase depending on mechanism | May decrease depending on mechanism |

An AS can issue tokens efficiently in volume if clients cache sensibly; conversely, a short TTL where every API call fetches a fresh token is poor operational design. **Never optimize TTL on a single metric**, such as setting every token to 30 seconds without considering network latency, AS load, and clock skew.

### 6.3. Scope, audience, and TTL must be considered together

A token with `aud=orders-api`, only `orders.read`, expiring in a few minutes has a smaller blast radius than a token accepted across multiple APIs with `admin` living 24 hours. Yet even a narrow token must still verify permissions on individual orders.

Practices:

- Issue access tokens **specific to the target resource**, avoiding multi-use tokens where unnecessary.
- Grant minimal scopes and only for the duration needed for the task.
- For sensitive permissions, the AS may apply shorter TTLs or require stronger authentication/authorization per policy.
- The RS **never trusts TTL alone**: continue checking signature/introspection, issuer, audience, token type, and business permissions.

## 7. Issuing access tokens with appropriate lifetimes

The authorization server decides token issuance: authenticating client/user, checking consent/grant, narrowing scope and audience, picking TTL, and signing a JWT or creating an opaque token with managed state. Clients **may request** a specific duration if the AS supports an extension, but cannot dictate `exp` merely via a parameter they send.

A logical issuance pipeline:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant P as Issuance policy
    participant RS as orders-api
    C->>AS: Request token for orders-api, scope=orders.read
    AS->>AS: Authenticate client/user and grant
    AS->>P: Compute scope, audience, TTL per risk/policy
    P-->>AS: aud=orders-api; scope=orders.read; TTL=300s
    AS->>AS: Issue JWT (iat, nbf, exp) or opaque + expiry state
    AS-->>C: access_token, token_type, expires_in
    C->>RS: Authorization: Bearer <access-token>
    RS->>RS: Verify and check exp/active + permissions
    RS-->>C: 200 or reject 401/403
~~~

### 7.1. Invariants to uphold during issuance

For JWT access tokens, the AS must ensure:

~~~text
issuer = registered issuer with protected signing key
audience = resource client is authorized to access
scope = permissions approved by policy
issued_at = issuance time from trusted clock
expires_at = issued_at + policy-approved ttl
not_before = validity start if required by profile
token_type/profile = OAuth access token, not ID token
~~~

If the AS supports multiple profiles/token types, avoid issuing an ID token with an API's audience merely for convenience. OIDC ID tokens serve clients authenticating end-users, whereas access tokens serve resource servers. For opaque tokens, the AS tracks `expires_at` in its token store and returns matching metadata via introspection when queried by the RS.

### 7.2. Java: express TTL using Duration, not ambiguous unit arithmetic

~~~java
Duration tokenTtl = Duration.ofMinutes(5);
Instant issuedAt = clock.instant();
Instant expiresAt = issuedAt.plus(tokenTtl);

if (!expiresAt.isAfter(issuedAt)) {
    throw new IllegalArgumentException("Invalid token TTL");
}

// These Instants must be placed into the token/trusted store by the AS
// after issuer, audience, and scope policies have been validated.
~~~

This Java snippet only illustrates computing timestamps; it **does not issue JWTs** or grant permissions. The AS must enforce min/max TTLs, serialize NumericDate accurately, and protect signing keys/opaque token stores per architecture.

### 7.3. Spring Authorization Server: per-client TTL policy

With Spring Authorization Server (versions supporting the illustrated API), a `RegisteredClient` can configure TTL:

~~~java
TokenSettings tokenSettings = TokenSettings.builder()
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .build();

RegisteredClient client = RegisteredClient.withId(
            UUID.randomUUID().toString())
        .clientId("orders-worker")
        .clientSecret(passwordEncoder.encode(clientSecret))
        .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(
                AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("inventory.read")
        .tokenSettings(tokenSettings)
        .build();
~~~

The example assumes `passwordEncoder`/`clientSecret` and imports are configured. **Never hardcode real client secrets**; load secrets from a secret manager. `TokenSettings.accessTokenTimeToLive` sets token lifetime in the authorization server's policy for that client, but does not enforce limits across other clients, replace audience decisions, or force resource servers to validate tokens properly.

For a client using a grant with refresh tokens, `TokenSettings` can separately configure `refreshTokenTimeToLive` and `reuseRefreshTokens` where supported by the Spring Authorization Server version. Never apply refresh token examples to `client_credentials` simply because the setting exists: RFC 6749 recommends against issuing refresh tokens for this grant. Rotation/revocation workflows must be designed and tested for your specific AS.

## 8. Renew before expiry, but not infinitely

When an access token nears expiration, a client can:

- Call the token endpoint with a **refresh token** if the AS issued one per grant/policy.
- Re-run `client_credentials` using the appropriate client secret/private key/workload identity.
- Re-run the authorization flow if the grant expired, the refresh token was revoked, or the AS requires user re-authentication.

**Clients must never "renew" a JWT by editing `exp` in the payload.** Doing so invalidates the signature. Only an authorized AS can issue a new token, or provide a well-defined mechanism to update opaque token state.

### 8.1. Controlled early renewal

For example, with a 300-second access token TTL, a client can proactively request a new token around 30 seconds before `exp`, depending on network and system behavior. This is a **client-side buffer**, not license for the RS to accept expired tokens.

~~~text
access_token_expires_at = 10:05:00
renewal_lead_time       = 00:00:30
client_target_renewal   = 10:04:30
resource_server_expiry  = 10:05:00 (plus small leeway if policy permits)
~~~

When thousands of instances receive tokens with identical expirations, add jitter to prevent a **thundering herd** on the token endpoint. Clients also need caching and single-flight deduplication so concurrent requests do not trigger bursts of token requests.

### 8.2. Refresh-token rotation and race conditions

If refresh tokens rotate in a chain:

~~~text
RT-1 --refresh--> RT-2 --refresh--> RT-3
~~~

Two concurrent requests using `RT-1` can cause the AS to treat the second request as replay depending on reuse detection policy, potentially revoking the token family. Design for:

1. **Single-flight:** a session/grant allows only one refresh operation in flight at a time.
2. **Proper partitioning:** never use Alice's refresh token to renew Bob's session or another tenant's.
3. **Atomic update:** store the new access token and refresh token together as a pair; use versioning/CAS to prevent overwriting with an older RT.
4. **Recovery:** if the response is lost after the AS commits rotation, do not blindly retry with the old RT; follow recovery policy or require re-login when needed.
5. **Revocation:** when token theft is detected, revoke the grant/RT via AS mechanisms and address unexpired access tokens.

Per OAuth Security BCP (RFC 9700), refresh tokens for public clients must be protected with appropriate replay detection such as **refresh token rotation or sender-constrained refresh tokens**. Short-lived access tokens are insufficient if a refresh token can be stolen and used continuously to mint new access tokens.

### 8.3. Sliding sessions and absolute expiration

A session may have an **idle timeout**: while the user is active, the system updates last-activity time and permits continuation within policy. Yet activity-based renewal must never create an immortal session.

Example:

~~~text
Login:               09:00
Session idle limit:  30 minutes of inactivity
Absolute limit:      17:00 same day
Access token TTL:    5 minutes per issuance
~~~

If Alice is still active at 16:59, the system may issue a short-lived access token under active policy, yet must define what happens at the absolute limit: never let refresh operations extend token issuance into the next day merely because a request arrives every 10 minutes. Absolute session lifetime is an **application/AS policy**, not an automatically enforced standard JWT claim.

In OIDC, `auth_time` and `max_age` support end-user authentication freshness requirements: `max_age` is an authorization request parameter; `auth_time` records when the end-user actually authenticated. **Never use a newly refreshed access token's `iat` to infer Alice just logged in or completed MFA again**; a refresh token can mint new access tokens without a new user authentication event.

## 9. JWT and opaque: expiration, revocation, and caching

TTL and revocability are different. With the same 5-minute expiration, offline-verified JWTs and introspected opaque tokens react differently if the AS revokes the token after 1 minute.

| Characteristic | Locally verified JWT access token | Introspection-based opaque access token |
| --- | --- | --- |
| Expiration check | Verifier reads `exp` from signature-verified JWT | AS/RS determines `active` and `exp` from trusted state |
| Contact AS on every request | Not required; JWKS can be cached | Can call introspection or use valid cache |
| Early revocation | Requires denylist, extra state, or other strategy | AS can return `active:false` once revoked |
| Cache impact | JWT remains valid until `exp` despite AS permission changes unless RS checks state | Cached `active:true` can let revoked tokens keep working temporarily |
| When AS/JWKS/introspection fails | Relies on cached keys and policy; never trust unknown issuers/keys | Never fail open without a valid verification result |
| Mandatory checks | `iss`, signature, `aud`, `exp`/profile, scope, object policy | Trusted introspection source, `active`, resource binding, scope, object policy |

### 9.1. Revocation latency example

The AS issues a bearer access token at 10:00, expiring at 10:05. At 10:01 the token leaks and is revoked.

- **Offline JWT:** an RS checking only signature/`exp` may still accept until 10:05 (plus leeway if any) without extra revocation controls.
- **Online Opaque:** an RS calling the AS and receiving `active:false` can reject immediately once revocation state updates.
- **Cached Opaque:** an RS caching `active:true` for 60 seconds may keep accepting while the cache entry remains valid. Cache TTL must be bounded by token expiry and the **revocation SLA**.

Thus a requirement like "revocation must take effect within 5 seconds" cannot be solved simply by "setting access token TTL to 5 minutes." You must design state mechanisms and cache limits accordingly.

### 9.2. Introspection cache must not outlive token expiration

If the RS caches introspection responses, cache TTL in principle must not exceed:

\[
TTL_{\text{cache}} \leq \min(TTL_{\text{policy}},\ t_{\text{exp}}-t_{\text{now}})
\]

When `exp` is omitted or policy forbids caching, the RS must apply an AS/RS-agreed limit; never assume a token lives indefinitely. If the AS has revoked a token, stale `active:true` caches remain an operational concern. Never cache network errors as "active" and never accept tokens when status cannot be verified per policy.

### 9.3. Client credential revocation and logout

Rotating an OAuth client's secret/private key **does not automatically** revoke access tokens already issued using that credential. User logout or clearing browser memory also does not guarantee copies elsewhere stop working. Distinguish:

- Revoking **client credentials** to prevent future token requests.
- Revoking **refresh tokens/grants** to prevent further renewals.
- Revoking existing **access tokens** (introspection/denylist, status APIs, design-level key changes).
- Updating **business permissions** to block operations even while a JWT remains unexpired.

### 9.4. Key rotation and token lifetimes

For asymmetrically signed JWTs, when the AS rotates signing keys, JWTs signed with the older key may still be unexpired. If the RS evicts the old public key from its JWKS cache too early, valid tokens fail; if a signing key was compromised, continuing to trust the old key is dangerous.

Typical strategy:

1. Publish the new key before switching signing to it, matching JWKS cache/refresh capabilities.
2. Have the RS fetch new keys via trusted JWKS, selecting by `kid` within the right issuer's key set.
3. Account for the longest unexpired access token plus clock skew/cache buffers when deciding when to retire the old key **during routine rotation**.
4. For **key compromise**, follow emergency procedures unlike routine rotation: immediately stop trusting the compromised key and revoke or invalidate affected tokens per policy, even if sessions are disrupted.

**Do not confuse "rotating signing keys" with "revoking all JWTs immediately."** TTLs, JWKS caching, and key state must be coordinated; the resource server must fail closed if signatures cannot be verified with trusted keys.

## 10. Storing tokens and reducing risk when TTL cannot be ultra-short

Lifetime limits belong inside **defense in depth**, not a "silver bullet for every risk":

| Where tokens appear | Exposure risk | Appropriate controls |
| --- | --- | --- |
| HTTP between client and API | Eavesdropping, sending to wrong host or proxy | HTTPS/TLS, host validation, `Authorization: Bearer` to exact endpoint |
| Query strings/URLs | URLs logged, browser history, analytics | Never put bearer tokens in URLs |
| Reverse proxies and API Gateways | `Authorization` header written to access logs/tracing | Redact tokens, protect logs and gateway–backend paths |
| Browser JavaScript | XSS/malicious dependencies reading tokens | Limit tokens in JS, consider BFF and appropriate cookies/sessions |
| Session cookies | Session hijacking or CSRF | `HttpOnly`, `Secure`, `SameSite`, and context-appropriate CSRF defenses |
| Backend memory, crash dumps | Core dumps/diagnostics holding tokens | Restrict access, retention, and telemetry contents |
| Secret stores/databases | Refresh tokens or client secrets exposed | Encrypted storage, least privilege, rotation, auditing |
| CI/CD and containers | Tokens/secrets committed to repos or images | Secret scanning, secret managers, avoid printing env dumps |

**Note:** `HttpOnly` cookies reduce direct JavaScript reads yet **do not prevent CSRF** because browsers attach cookies automatically. BFF/cookie designs must handle sessions, CSRF, XSS, and CORS properly. TTLs also remain necessary for bearer session cookies if holding the cookie value alone grants session access.

### 10.1. When replay protection is needed inside the validity window

If a transactional app faces high token-copying risk, even a 1-minute bearer TTL leaves a 1-minute abuse window. Consider:

- **DPoP (RFC 9449):** binds the access token to the client's public key; each request carries a proof signed by the matching private key. The RS must verify binding, method/URI, `iat`/`jti`/`ath`, and nonce/replay policy when applicable.
- **mTLS certificate-bound tokens (RFC 8705):** binds the access token to the client's certificate; the RS verifies the client proves possession of the private key over mTLS and matches token–certificate binding.

Both mechanisms reduce abuse of **copied token strings alone**, without replacing TTL, audience, scope, object-level authorization, or private key protection. If an attacker compromises both the token and the ability to sign proofs, they can still abuse access.

## 11. Java/Spring Security: verifying lifetimes at the resource server

A Java API receiving JWT bearer tokens should use Spring Security Resource Server and a maintained JOSE/JWT library. **Never split the JWT string manually, Base64-decode the payload, and trust `exp`**: attackers can alter payloads when signatures are unverified.

### 11.1. Configuring a trusted issuer

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

`issuer-uri` tells the framework the trusted issuer and usually configures JWKS. However, **valid issuer and signature alone are not enough**: the API must verify `aud`, timestamps, access-token profile, and scope/permissions. If the API requires a shorter maximum TTL than AS policy, add a validator bounding `exp - iat`.

### 11.2. Validator for `exp`, `nbf`, audience, and maximum TTL

Spring Security 6.x example with RS256-signed JWTs, known issuer, audience `orders-api`, 30-second clock skew, and 10-minute maximum TTL:

~~~java
@Configuration
@EnableWebSecurity
class OrdersSecurityConfiguration {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String JWKS_URI =
            "https://auth.example.test/oauth2/jwks";
    private static final Duration MAX_TTL = Duration.ofMinutes(10);
    private static final Duration SKEW = Duration.ofSeconds(30);

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(JWKS_URI)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        JwtTimestampValidator timestampValidator =
                new JwtTimestampValidator(SKEW);

        OAuth2TokenValidator<Jwt> policyValidator = jwt -> {
            Instant issued = jwt.getIssuedAt();
            Instant expiry = jwt.getExpiresAt();

            if (!jwt.getAudience().contains("orders-api")) {
                return invalid("Wrong access token audience");
            }
            if (issued == null || expiry == null
                    || !expiry.isAfter(issued)) {
                return invalid("Missing or inconsistent token times");
            }
            if (Duration.between(issued, expiry).compareTo(MAX_TTL) > 0) {
                return invalid("Access token TTL exceeds policy");
            }
            if (issued.isAfter(Instant.now().plus(SKEW))) {
                return invalid("Issued-at is too far in the future");
            }
            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        new JwtIssuerValidator(ISSUER),
                        timestampValidator,
                        policyValidator));
        return decoder;
    }

    private static OAuth2TokenValidatorResult invalid(String reason) {
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", reason, null));
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll());
        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Meaning and limitations of the example:**

1. `JwtTimestampValidator` applies leeway to `exp`/`nbf` per library behavior.
2. Additional policy **requires both `iat` and `exp`** and caps maximum TTL; this is an **API-specific requirement**. Not all generic JWT profiles mandate `iat`.
3. `JwtIssuerValidator` enforces the trusted issuer; `aud` is an independent check preventing tokens meant for other APIs from being accepted.
4. `MAX_TTL=10 minutes` is an illustrative threshold, not a universal default recommendation.
5. Checking `SCOPE_orders.read` is route-level authorization; the service/domain layer must still verify permissions on **specific orders**.
6. The example does not yet enforce `typ=at+jwt` or all JWT access token profile rules; if the AS uses RFC 9068 or a custom profile, add matching validation.
7. When testing time logic, **inject a fixed `Clock`** into the policy validator and timestamp validator per your Spring Security version's API; avoid relying on wall-clock time in tests.

Classes/imports must be chosen for your Spring Security version. Never copy examples into production without verifying decoder behavior, algorithm selection, JWKS caching, and default validators in your version.

### 11.3. For opaque tokens, the RS must still check TTL and state

Spring Security configuration example using introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: EXTERNAL_SECRET_REFERENCE
~~~

`EXTERNAL_SECRET_REFERENCE` is only a placeholder; real secrets must come from a secure credential mechanism, never hardcoded in repos. For opaque tokens, the resource server trusts only its **configured introspection endpoint** and verified AS metadata. If the introspection response contains:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

the API must still check `active`, resource/audience binding, and scope/authorization. Fields beyond `active` in RFC 7662 may be optional depending on the AS, so **do not assume the example response structure applies to every AS**. If the AS omits `exp`, establish a clear contract for lifetime guarantees and caching; never treat `active:true` as an indefinite license. If introspection cannot run when needed, **fail closed**.

### 11.4. HTTP 401 and 403 on expired tokens

When a bearer token is expired or invalid, the resource server typically returns:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

When the token is valid with the right audience but lacks scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Clients may request a new access token when `invalid_token` stems from expiration and the grant remains valid; never retry infinitely with the old token. For `insufficient_scope`, merely fetching a fresh token with the same permissions does not help; valid scope authorization is required. When the AS/introspection has infrastructure failures, distinguish operational errors from invalid tokens for monitoring, yet **never grant access without valid verification proof**.

## 12. Lifetime and token security test suite

To test `exp`/`nbf` accurately, use a **controllable mock clock** and tokens signed with **test keys** from a test issuer. Never place production access tokens, refresh tokens, or private keys into test cases/logs. For opaque tokens, use a mock AS/introspection with controllable state.

| ID | Case | Expected outcome |
| --- | --- | --- |
| T01 | Properly signed JWT, `exp` in future, right audience/scope | Passes time validation, proceeds to authorization |
| T02 | Clearly expired JWT, outside leeway | Rejects `invalid_token` |
| T03 | JWT right at `exp` boundary with 0 leeway | Obeys `exp` rule and equality policy |
| T04 | JWT near `exp`, clock drift within bounds | Outcome matches configured leeway |
| T05 | JWT expired past leeway by even 1 second | Rejects |
| T06 | `nbf` in future outside leeway | Rejects |
| T07 | `nbf` in future but within leeway | Handles per policy without extending past limits |
| T08 | JWT missing `exp` when API requires it | Rejects |
| T09 | JWT missing `iat` when `exp - iat` limit policy requires it | Rejects |
| T10 | `exp`, `iat` are JSON strings or booleans | Rejects type mismatch per token profile |
| T11 | `exp` is Unix milliseconds placed in NumericDate | Detects TTL exceeding policy and rejects |
| T12 | `exp <= iat` | Rejects inconsistent timestamps |
| T13 | `exp - iat` exceeds MAX_TTL even if unexpired | Rejects |
| T14 | `iat` in future beyond skew policy | Rejects |
| T15 | Valid timestamps, `aud=payments-api` | Rejects for wrong audience |
| T16 | Valid timestamps and audience, missing `orders.read` | Denies authorization (typically 403) |
| T17 | Valid claims, invalid signature | Rejects before authorization |
| T18 | Opaque token `active:false` despite client thinking `expires_in` remains | Rejects |
| T19 | Revoked opaque token while introspection cache still holds `active:true` | Measure revocation delay; cache TTL stays within defined SLA |
| T20 | Introspection timeout with no trusted result | Denies access |
| T21 | Client renews proactively with single-flight | Avoids unnecessary duplicate POST bursts |
| T22 | Two tabs sharing rotated refresh token | Coordinates to avoid resending old RT, stores new tokens atomically |
| T23 | User logs out while access token was copied | Tests real revocation controls, never assuming logout blocks instantly |
| T24 | Long-lived token while signing key rotated normally | Honors old key within valid lifetime and JWKS policy |
| T25 | Signing key compromised | Executes emergency procedure; stops trusting old key even for unexpired tokens |
| T26 | Client holds valid DPoP/mTLS token with wrong proof/binding | Rejects despite valid `exp` |
| T27 | Valid `exp`, object belongs to another tenant | Denies per domain policy |
| T28 | Absolute session lifetime ended, refresh token resent | Refuses to mint new tokens past session/grant policy |

### 12.1. Positive and negative tests must go together

If all tokens are rejected due to a broken JWKS configuration, a "reject expired token" test can **pass falsely**. Create two tokens identical in issuer, signature, audience, scope, and policy, differing only in `exp`/`nbf`; one passes time validation while the other is rejected.

For time boundaries, use a fixed mock timestamp:

~~~text
now = 2026-11-23T10:00:00Z
skew = 30 seconds

case valid:   iat = 09:59:00, exp = 10:04:00
case expired: iat = 09:45:00, exp = 09:58:00
case future:  iat = 10:10:00, nbf = 10:10:00, exp = 10:15:00
~~~

If `MAX_TTL` policy is 10 minutes, the expired example also **violates MAX_TTL** (`09:45 → 09:58 = 13 minutes`); to isolate solely the `exp` failure, pick `iat=09:50:00` and `exp=09:58:00` (8-minute TTL) in implementation tests. A sound test avoids failing multiple conditions simultaneously when proving **one specific validator** works.

### 12.2. Operational testing beyond HTTP status codes

- Measure token endpoint calls per business request; verify caching and renewal jitter.
- Monitor `401 invalid_token` rates near `exp`, AS–RS clock drift, and JWKS refresh errors.
- Verify tokens never appear in URLs, proxy logs, error responses, traces, or metric labels.
- On revocation, measure from AS revocation commit until **every RS stops accepting**, especially RSs caching introspection.
- Verify lifetimes of retired keys and pre-rotation tokens; distinguish routine rotation from key compromise.
- Verify clients never fall back to ID tokens or refresh tokens to call resource APIs when access tokens expire.

## 13. Three design scenarios

### Scenario A: 5-minute access token, but dashboard has XSS

A browser dashboard stores access tokens where JavaScript can read them. XSS steals the token right after issuance; `orders-api` requires only bearer.

**Assessment:** A 5-minute TTL limits the abuse window but does not prevent immediate unauthorized access upon exposure. Fix XSS, reduce token privileges, keep tokens out of logs, consider BFF/secure session cookies, and sender constraints if supported. The API must still verify audience and order permissions.

### Scenario B: Long-lived JWT after user permissions were removed

Alice is removed from the sales group at 10:00. Alice's `orders.read` JWT expires at 15:00; the RS verifies JWTs offline relying solely on scope.

**Assessment:** Stale access persists until expiration without extra state checks. Shortening TTL narrows the window, yet if the organization requires immediate cutoff, enforce permissions at the API or use revocation/denylists/introspection. Never shorten TTL slightly and claim "instant revocation" is achieved.

### Scenario C: 500 Pods simultaneously request tokens every minute

The AS caps access token TTL at 60 seconds for `inventory-api`. Each Pod fetches a new token upon expiration without caching or jitter; AS load spikes sharply.

**Assessment:** A 60-second TTL may not even be necessary for well-protected workloads; assess the threat model first. Use client credentials or workload federation with caching/single-flight, early renewal, and jitter; choose a TTL balancing AS capacity, latency, and risk. Never raise TTL indefinitely just to cut load.

## 14. Pre-production checklist for TTL policies

1. **Token scope:** Are tokens restricted to the right issuer, audience, client, subject/tenant, and scope? Are multi-audience/over-broad tokens avoided?
2. **TTL policy:** Is access token lifetime grounded in risk, revocation SLA, and AS load? Are maximum TTL bounds enforced at the RS if needed?
3. **Claims:** Do JWTs carry proper NumericDate `exp`, contract-compliant `iat`/`nbf`, valid signatures, and matching purpose profiles?
4. **Clocks:** Are AS/RS nodes time-synchronized? Is leeway small, boundary-tested, and non-cumulative?
5. **Client renewal:** Do clients use `expires_in` for early renewal, caching, jitter, and single-flight? Are infinite token-request retries avoided?
6. **Refresh/sessions:** Do refresh tokens have appropriate lifetimes/rotation or binding? Are idle and absolute limits enforced where required?
7. **Revocation:** On role change, logout, account lock, or token/secret leak, how quickly do AS and RS invalidate tokens?
8. **Caching:** Are JWKS and introspection cache TTLs properly bounded by `exp` and revocation SLAs?
9. **Sender protection:** Do high-risk APIs need DPoP/mTLS? Does the RS actually verify proofs/bindings?
10. **Security hygiene:** No tokens in logs/URLs, always TLS, credentials in protected storage, incident-response runbook ready?
11. **Testing/monitoring:** Are `exp`/`nbf`/`iat`, clock skew, cross-audience, key rotation, concurrent refresh, and real revocation times tested and measured?

### Self-check questions

**1. A JWT is properly signed, but `exp` has passed. Can it be accepted because the signature is valid?**

No. Signature verification and time validation are independent conditions. Expiration outside allowed tolerance must be rejected.

**2. Does a 5-minute access token guarantee thieves cannot use the token?**

No. Attackers can replay it immediately during the validity window. TTL only reduces usability after exposure.

**3. Refresh tokens obtain new access tokens, so why also limit refresh token lifetimes?**

Because refresh tokens sustain access sessions. If stolen and usable forever, short-lived access tokens no longer cap long-term risk; apply rotation/binding, expiration, and revocation appropriately.

**4. Will a token revoked at the AS automatically be rejected immediately by an RS performing offline JWT validation?**

No. Without state/denylist lookups, tokens with valid signatures and unexpired `exp` can still be used until expiration.

**5. Should we set a 10-minute clock skew to cut down on 401 errors?**

Not without compelling justification. Large tolerance widens acceptance windows; fix clock synchronization and renewal/latency issues first.

**6. Is `auth_time` in OIDC the same as `iat` on a newly refreshed access token?**

No. `auth_time` is when the user authenticated; `iat` is when that token was issued. A refresh token can mint a new access token without re-authenticating the user.

**7. What if an access token is unexpired, yet `aud` is for a different API?**

The resource server must reject it. Valid TTL never compensates for wrong audience, scope, or token type.

## Reference standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `nbf`, `iat`, NumericDate, and leeway.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token claims and profile, including lifetime, issuer, and audience.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `expires_in`, grant types, access/refresh tokens, and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer risks, transmitting access tokens, and `invalid_token` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens at the authorization server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state and token metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, refresh tokens, and reducing token replay.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession for access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `max_age`, and end-user authentication semantics.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation and resource-server configuration.
- [Spring Authorization Server — Core Model / TokenSettings](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): token issuance and per-client TTL settings.

**Key takeaway:** **Limiting lifetimes** narrows the window during which stolen bearer tokens can be used, without making tokens immune to replay. Secure systems issue **risk-based short-lived access tokens**, verify `exp`/`nbf`/`iat` and exact audience/scope, keep clock skew tight, govern refresh/sessions separately, design practical revocation for JWTs or opaque tokens, protect tokens in transit/storage, and measure real token acceptance windows in operations.
