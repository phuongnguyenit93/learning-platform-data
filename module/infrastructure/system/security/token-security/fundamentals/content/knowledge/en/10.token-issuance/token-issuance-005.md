# Token Validity Start Time

An access token with a valid signature that has not expired **is not necessarily ready for immediate use**. An authorization server may issue a token at 10:00, yet permit its use only starting at 10:00:30. In JWTs, the **`nbf` (*not before*)** claim represents this time threshold. If an API ignores `nbf`, access privileges can be exercised **before the authorized time**. If an API checks the wrong unit or system clocks drift apart, valid tokens may be wrongly rejected.

Within the **Token issuance** chapter, this lesson explains how to determine the **validity start time** in the lifecycle of JWTs and opaque tokens, distinguishes `nbf` from `iat`, `exp`, `auth_time`, and `expires_in`, and applies these concepts to OAuth 2.0/OpenID Connect (OIDC). It also covers verifying issuer, audience, scope, token revocation, and protecting against token theft or replay.

> **Principle:** Timestamps inside a token become a security basis only after being extracted from a **verified token/metadata**. `nbf` does not replace signature verification, audience checks, access permissions, or revocation status.

## 1. What Is Validity Start Time?

A credential may pass through distinct points in time:

1. **User authenticates:** the identity system verifies the user and may establish a login session.
2. **Authorization server grants access:** the system determines principal, client, resource, scope, and allowed lifetime.
3. **Token is issued:** the token is created/signed or written to a token store, carrying an `iat` timestamp if using JWT.
4. **Token becomes acceptable:** the token reaches `nbf` or an active state according to the system.
5. **Token expires or is revoked:** the resource server must no longer accept the token per policy.

These milestones **do not necessarily coincide**. Typically, an access token becomes valid almost immediately upon issuance. Some business workflows, however, require **pre-issuance for later use**, such as access reserved for an operational window starting at an approved time.

Example:

~~~text
10:00:00  User authenticated and AS issues access token
           iat = 10:00:00

10:00:30  Token becomes valid
           nbf = 10:00:30

10:15:30  Token expires
           exp = 10:15:30

Before 10:00:30: deny request even if token has a valid signature.
From 10:00:30:   may accept if all other checks pass.
From 10:15:30:   reject expired token.
~~~

The validity start time **is not a guarantee that a request will succeed**. At or after `nbf`, the API still needs to verify the token, scope, tenant, ownership, and active policies. A token that has been revoked or issued for a different audience must be rejected even after its activation time arrives.

## 2. Distinguishing `nbf`, `iat`, `exp`, and `auth_time`

| Field | Full Name | Meaning | What Must **Not** Be Inferred |
| --- | --- | --- | --- |
| **`nbf`** | Not Before | The JWT **must not be accepted before** this timestamp, except for policy-permitted clock skew | Does not prove the user just logged in or has sufficient permissions |
| **`iat`** | Issued At | Timestamp when the JWT was issued | Does not automatically mean when the token **starts** being valid or when the user last authenticated |
| **`exp`** | Expiration Time | The JWT **must not be accepted from** this timestamp onward, except for allowed leeway | Does not prove the token is unrevoked or carries an appropriate scope |
| **`auth_time`** | Authentication Time (OIDC) | Time when the user actively authenticated, when provided per OIDC | Not the issuance/activation time of an access token |
| **`expires_in`** | OAuth token response field | Lifetime of the access token in seconds per the token endpoint response | Not a JWT claim and does not describe `nbf` |
| **`active`** | Token introspection response field | Token evaluated by the introspection service as active when returning the result | Does not exempt the API from checking audience, scope, and policy |

Per **RFC 7519**, `nbf`, `iat`, and `exp` are *Registered Claim Names*. **`nbf` is optional in general JWTs**; whether it is required depends on the token profile and the contract between issuer and consumer. The absence of the claim **does not mean every JWT must automatically be rejected** or that other mandatory checks can be skipped.

### 2.1. A New `iat` Does Not Mean the User Just Authenticated

Suppose a user logs in at 08:00, and the client uses a refresh token to obtain a new access token at 10:00. The new token may record `iat=10:00`, yet the user authentication event still occurred at 08:00 (`auth_time=08:00`, if included in the token/profile).

For **step-up authentication** requiring authentication within the last 5 minutes, never substitute `iat` or `nbf` for `auth_time`. Likewise, receiving a fresh access token **does not mean** the user recently completed MFA.

### 2.2. `nbf` Differs From a Business Entitlement Start Date

A contract might allow data access starting at 00:00 tomorrow. **If an application relies solely on a JWT's `nbf`**, it must still handle the case where the contract is canceled after the token was issued. A JWT verified offline can remain accepted until `exp` without revocation or live policy checks.

Therefore, `nbf` is a **necessary time condition for the token**, not an automatic guarantee of all business timing rules. Authorization based on contracts, memberships, tenants, or transaction states still requires authoritative sources and appropriate revocation mechanisms.

## 3. NumericDate: How Is Time Calculated in JWTs?

The claims `nbf`, `iat`, and `exp` use the **NumericDate** type per RFC 7519: the number of seconds from **1970-01-01T00:00:00Z (UTC)** counted in a POSIX/Unix-compatible manner, without counting leap seconds as additional units. Values may be non-integers; in many systems, **whole seconds** are used for broad compatibility.

Example JWT payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "nbf": 1800000030,
  "exp": 1800000930
}
~~~

This is an **illustrative payload**, not a signed token. In the example:

- The token is issued at second `1800000000`.
- The token **starts** being valid 30 seconds later, at `1800000030`.
- The token expires 900 seconds after activation, at `1800000930`.

Some clients or APIs confuse **seconds** with **milliseconds**. Java's `System.currentTimeMillis()` returns milliseconds, whereas JWT NumericDate is typically represented by Java libraries via `Instant` or epoch **seconds**. Comparing two numbers in mismatched units can make a token appear immediately expired or never valid.

~~~java
import java.time.Instant;

long issuedAtSeconds = 1_800_000_000L;
Instant issuedAt = Instant.ofEpochSecond(issuedAtSeconds); // CORRECT

// Wrong when interpreting JWT seconds as milliseconds:
Instant incorrect = Instant.ofEpochMilli(issuedAtSeconds);
~~~

Keep in mind:

- **Do not use the user's timezone** to adjust NumericDate. Epoch seconds have the same global meaning; timezones affect only **display**.
- **Do not use a monotonic clock** like `System.nanoTime()` as an epoch timestamp. Monotonic clocks are suited for measuring elapsed durations, not representing UTC wall-clock time.
- **Avoid rounding errors** when tokens use fractional NumericDate values; validators should use library parsers and consistent time policies.
- Check for excessively large, excessively small, wrongly typed, or unrepresentable values; never allow anomalous timestamps to cause overflow or bypass validation.

## 4. Time Acceptance Rules

**Excluding clock skew**, a JWT with `nbf` and `exp` satisfies time conditions only when:

\[
\texttt{now} \geq \texttt{nbf}
\quad \land \quad
\texttt{now} < \texttt{exp}
\]

This means:

- At **`now = nbf`**, the token may be accepted if all other checks pass.
- At **`now = exp`**, the token has expired and must be rejected.
- If `exp <= nbf`, the validity interval is non-positive; in profiles requiring a valid interval, the token should be rejected at issuance or validation.

| `now` (seconds) | Compared to `nbf=1800000030` and `exp=1800000930` | Time Result, Without Leeway |
| ---: | --- | --- |
| 1800000000 | 30 seconds before `nbf` | Not yet valid |
| 1800000029 | 1 second before `nbf` | Not yet valid |
| 1800000030 | Exactly `nbf` | Valid start boundary |
| 1800000600 | Within interval | Time-valid |
| 1800000929 | 1 second before `exp` | Time-valid |
| 1800000930 | Exactly `exp` | Expired |
| 1800001000 | After `exp` | Expired |

~~~mermaid
flowchart LR
    A["Issue JWT<br/>iat"] --> B["Not yet usable<br/>now < nbf"]
    B --> C["Starts validity<br/>now >= nbf"]
    C --> D["Within lifetime<br/>now < exp"]
    D --> E["Expired<br/>now >= exp"]
~~~

**`iat` is not uniformly enforced as `now >= iat` by every JWT library.** It describes issuance time; depending on the profile, a resource server may require `iat` to be present, reasonable, and not too far in the future. Under a specific contract, if a token has `iat > now` beyond allowed clock skew, that indicates an anomalous issuance time and should be rejected.

## 5. Clock Skew and Leeway: Why Might a Token Still Be Rejected Near the Boundary?

An authorization server and a resource server may have clocks differing by a few seconds. A token issued at 10:00:00 at the AS when the API clock reads 09:59:58 can be treated as **prior to `nbf`**, even though both parties are functioning normally.

RFC 7519 allows validators to apply a **small leeway** to compensate for clock skew when evaluating `nbf` and `exp`. With a leeway of \(\delta\) seconds, the check typically takes an equivalent form:

\[
\texttt{now} + \delta \geq \texttt{nbf}
\quad \land \quad
\texttt{now} - \delta < \texttt{exp}
\]

Leeway is usually chosen on the order of **a few seconds or tens of seconds** depending on clock accuracy and security requirements; the standard does not impose a fixed value for all applications. With `nbf=10:00:30` and a 30-second leeway, an API **may accept the token as early as 10:00:00**. This is critical when business rules demand **no usage before an absolute point in time**.

| Setting | Benefit | Cost/Risk |
| --- | --- | --- |
| `leeway = 0` | Exact boundary per the API's clock | Prone to false rejections if two clocks drift |
| Small, controlled leeway | Reduces failures near `nbf`/`exp` | May accept slightly earlier than `nbf` and slightly later than `exp` |
| Excessively large leeway | Appears to reduce time errors | Expands token usability and replay window; masks clock synchronization bugs |

### 5.1. Handling Distributed Clocks

1. Use a reliable time synchronization service for the AS, API gateway, resource servers, and databases where relevant.
2. Measure clock drift across nodes and alert when exceeding thresholds; do not increase leeway indefinitely to hide errors.
3. Configure leeway **consistently** across token verification layers, understanding exactly how the library applies it to `nbf`, `exp`, and whether it checks `iat`.
4. If the business logic has a strict activation hour, validate the **business time at an authoritative source**, optionally combined with server-side activation state; never treat `nbf` with leeway as an absolute boundary.
5. Log **time skew and validation outcomes**, avoiding logging raw tokens or login credentials.

**Clock skew is a bounded permitted exception**, not permission to ignore `nbf` and `exp`.

## 6. When Should a Token Be Issued With a Future `nbf`?

Most login and API flows need access tokens **usable immediately**. Unnecessarily setting a future `nbf` causes clients to receive a token and immediately get `401`, triggering retries or confusing UX.

Future activation times may be considered when:

- An access right **has been pre-approved** and starts only during a specific window, such as scheduled audit data access.
- A scheduled job processing system uses dedicated credentials for a defined **operational window**.
- A token serves a **rollout phase** with an agreed start time between issuer and consumer.

Even in those scenarios, answer these questions:

| Design Question | Why Does It Matter? |
| --- | --- |
| Who decides `notBefore`? | A client self-declaring an activation hour must not become a source of authority |
| Can access be canceled before the start time? | A pre-signed JWT may still work once the time arrives without revocation |
| When will the token expire? | `exp` must be computed from a clearly defined TTL |
| How does the client know the token isn't active yet? | Avoids tight retry loops causing load and information leaks |
| Which APIs accept the token? | `aud` and scope must be restricted, even after `nbf` |
| What is the clock skew bound? | Leeway may allow using the token **before the intended hour** |
| Are policy checks needed at activation time? | Permissions/tenants/memberships may change after the token was issued |

**Do not use pre-issued tokens as irrevocable proof.** If you need to guarantee access activates only after a business decision at that moment, an **opaque token with lookup**, server-side state, or live policy checks is generally easier to revoke and control.

## 7. Issuing JWTs With an Intentional Start Time

An authorization server must construct timestamps from **server policy**, using the **same time source** to avoid inconsistencies:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant AS as Authorization server
    participant P as Grant / policy store
    participant API as Resource server
    C->>AS: Complete grant / token request
    AS->>AS: Authenticate user/client per flow
    AS->>P: Check grant, scope, audience, permissions, and timing
    P-->>AS: Policy permitted, activation time
    AS->>AS: Set iat, nbf, exp; sign JWT with managed key
    AS-->>C: Access token + expires_in (per contract)
    C->>API: Send access token before nbf
    API-->>C: 401, token cannot be accepted yet
    C->>API: Resend after nbf per valid flow
    API->>API: Validate signature, iss, aud, time, scope, policy
    API-->>C: Response per effective permissions
~~~

**`nbf` does not create new permissions.** Before issuing the token, the AS must still check principal, consent/grant, client registration, scope, and audience. If the user is locked, the tenant loses access, or the token is denylisted, the API must reject it even once the clock passes `nbf`.

### 7.1. Calculating TTL: From `iat` or From `nbf`?

Two illustrative contracts:

**Option A — TTL from issuance:** `exp = iat + 900`. If `nbf = iat + 30`, the effective usage window is only **870 seconds**.

**Option B — TTL from start time:** `exp = nbf + 900`. If `nbf = iat + 30`, the token is usable for **900 seconds** after becoming active.

There is no universal rule requiring every organization to choose one over the other. What matters is **agreeing with clients and APIs**, ensuring `exp > nbf`, preventing abnormally long-lived tokens, and keeping `expires_in` in the token response unambiguous.

Per OAuth 2.0, `expires_in` in the token endpoint response is the **lifetime in seconds from the moment the response is generated**. If an AS issues a pre-dated token with a future `nbf`, it must accurately reflect the token's lifespan in `expires_in` per the protocol definition; **do not arbitrarily set `expires_in = exp - nbf`** when the response is generated prior to `nbf`. Clients must distinguish remaining lifespan from the active usage window.

### 7.2. Example Issuing a JWT with Java and Spring Security

The code snippet below illustrates **building claims and signing a JWT at the authorization server**. It does not handle the entire OAuth 2.0 workflow: authorization grant, client authentication, user authentication, consent, and authorization must be verified **before** calling the issuance method.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

public final class ScheduledAccessTokenIssuer {
    private static final String ISSUER = "https://auth.example.com";
    private static final String ORDERS_API =
        "https://api.example.com/orders";

    private final JwtEncoder encoder;
    private final Clock clock;

    public ScheduledAccessTokenIssuer(JwtEncoder encoder, Clock clock) {
        this.encoder = encoder;
        this.clock = clock;
    }

    public String issueForApprovedGrant(String subject) {
        // Call only after the AS has verified grant, audience, scope, and policy.
        Instant issuedAt = clock.instant().truncatedTo(ChronoUnit.SECONDS);
        Instant validFrom = issuedAt.plusSeconds(30);
        Instant expiresAt = validFrom.plusSeconds(15 * 60);

        JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(ISSUER)
            .subject(subject)
            .audience(List.of(ORDERS_API))
            .issuedAt(issuedAt)
            .notBefore(validFrom)
            .expiresAt(expiresAt)
            .claim("scope", "orders.read")
            .build();

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
            .type("at+jwt")
            .build();

        return encoder.encode(
            JwtEncoderParameters.from(header, claims)
        ).getTokenValue();
    }
}
~~~

In this example, `issuedAt` and `validFrom` are calculated from a **server-controlled `Clock`**; `exp` is 15 minutes after `nbf`. Injecting `Clock` makes testing time boundaries deterministic. `JwtEncoder` must be configured with secure signing keys and an appropriate key management/rotation mechanism. The `scope` claim name and `typ=at+jwt` header must match the access token profile accepted by the resource server.

**Do not take `validFrom` directly from a client request and sign it** unless the client is authorized to request that activation schedule. Maximum lifetime, delay window, and audience must be controlled by AS policy.

## 8. How Does a Resource Server Verify Validity Start Time?

A JWT may contain `nbf`, yet **the API must not trust that value before verifying the token**. For JWT access tokens, a trustworthy workflow includes:

1. Extract the token from a supported channel, typically `Authorization: Bearer ...`, over HTTPS.
2. Verify the signature with an allowed key/algorithm of the **configured issuer**; never use an arbitrary JWKS URL from an untrusted token.
3. Verify `iss`, `aud`, token type/profile, and mandatory claims.
4. Verify `nbf`, `exp`, and `iat` per policy and bounded leeway.
5. Check scope, principal type, tenant, and grant/revocation state if required by policy.
6. Check permissions on the actual resource before executing the operation.

For JWTs per **RFC 9068**, the resource server must also adhere to the validation requirements for access tokens in that profile. **Do not accept an OIDC ID token** with a valid `nbf` as an API access token: an ID token normally has the OIDC client as its audience, not the resource server.

### 8.1. Example Timestamp Validation Configuration in Spring Security

The following configuration illustrates a resource server using **Spring Security** and an explicit set of validators. `JwtTimestampValidator` handles `nbf`/`exp` with clock skew; the remaining validators check issuer, audience, and time structure per the API's contract.

~~~java
import java.time.Duration;
import java.time.Instant;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtValidationConfig {
    private static final String ISSUER = "https://auth.example.com";
    private static final String AUDIENCE =
        "https://api.example.com/orders";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://auth.example.com/.well-known/jwks.json")
            .build();

        JwtTimestampValidator timestamps =
            new JwtTimestampValidator(Duration.ofSeconds(30));

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null &&
                    jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Unexpected audience", null)
            );
        };

        // Custom contract example: access token must have iat and exp.
        // nbf is optional in general JWTs, but when present must be < exp.
        OAuth2TokenValidator<Jwt> requiredTimeClaims = jwt -> {
            Instant iat = jwt.getIssuedAt();
            Instant exp = jwt.getExpiresAt();
            Instant nbf = jwt.getNotBefore();

            boolean malformed = iat == null || exp == null
                || !exp.isAfter(iat)
                || (nbf != null && !exp.isAfter(nbf));
            if (malformed) {
                return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Missing or inconsistent time claims", null)
                );
            }
            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtIssuerValidator(ISSUER),
                timestamps,
                audience,
                requiredTimeClaims
            )
        );
        return decoder;
    }
}
~~~

This is an **example of core timestamp checks**, not a complete production resource server configuration. Ensure verification keys, algorithms, the `typ` header, maximum lifetime, scope, and token profile are properly bound. If the contract requires `nbf` to be **mandatory**, add a condition rejecting tokens missing that claim. If the profile requires `iat` **not to lie in the future beyond a limit**, add a dedicated validator with a `Clock` and permitted skew.

**Be careful with a 30-second leeway**: it can cause tokens to be accepted 30 seconds **before** `nbf`, or similarly **after** `exp`. If the activation time carries strict legal/business significance, do not rely solely on a leeway-enabled validator as an exact time lock.

### 8.2. Why Does `iat` Need a Separate Policy Validator?

`JwtTimestampValidator` typically focuses on `nbf` and `exp`. Cases where **a token has an `iat` far in the future** or an overly long `exp - iat` interval must be controlled per profile and specific requirements. For instance, a policy may reject:

- `iat > now + maxClockSkew` (issued in the future beyond clock skew).
- `exp - iat` exceeding the **maximum TTL** allowed by the system for that access token type.
- `nbf` or `exp` having the wrong type or falling outside valid time bounds.

If needed, you can also check that `nbf - iat` does not exceed a **maximum pre-issuance lead time**. These are **product rules**, not a universal axiom applied to all JWTs.

## 9. Opaque Tokens and Server-Side Activation State

With an **opaque access token**, the client holds only an unreadable string. The authorization server or token store maintains the validity start time, expiration, scope, and revocation state:

~~~text
Token store (illustrative; do not log raw tokens)
  token_hash    = <hash-or-reference>
  subject       = user-42
  audience      = orders-api
  scopes        = orders.read
  valid_from    = 10:00:30 UTC
  expires_at    = 10:15:30 UTC
  revoked       = false
~~~

The resource server can use **OAuth 2.0 Token Introspection (RFC 7662)** to determine whether a token is currently active. An illustrative response when the token is accepted per policy:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "nbf": 1800000030,
  "exp": 1800000930
}
~~~

In introspection, `active` is the authorization server's conclusion about token state. **Prior to the permitted usage time**, the service should return `active=false` per contract, or provide `nbf` for the resource server to enforce the corresponding timing policy once the token is eligible and returned. Exact metadata delivery depends on the AS.

**Do not blindly treat `active=true` as permission to read all data**: the API must still check `aud`, `scope`, principal, tenant, and resource permissions. If the API caches introspection results too long, revoked or not-yet-active tokens can cause state discrepancies between the cache and the AS. Cache design must match revocation and activation requirements.

### 9.1. When Are Opaque Tokens More Useful?

If the business requires **instant activation/revocation based on live state**, opaque tokens with centralized lookup can be more convenient than offline-verified JWTs. However:

- Every lookup/introspection requires adequate availability, latency, and load control.
- Caching can prolong stale outcomes; invalidation and TTL must be managed.
- The introspection service must authenticate resource servers per configuration and return only permitted information.
- For pre-issued JWTs, a denylist, token version, or live grant check can provide similar control, at the cost of a lookup.

Choosing JWT vs. opaque must be based on trust model, revocation frequency, latency tolerance, and API requirements, not merely the presence of `nbf`.

## 10. Impact on OAuth 2.0 and OIDC

### 10.1. Authorization Code + PKCE

In the authorization code flow, the client exchanges a code for tokens at the token endpoint. **Authorization code**, **access token**, and **ID token** are objects with distinct roles and lifetimes. Do not take the time the code was issued, the time the browser redirected, or the time the user clicked "Sign in" as the access token's `nbf` unless explicitly contracted that way.

If an access token has a future `nbf`, the client should handle the inactive state cleanly. It must not tamper with the JWT or drop audience requirements, nor continuously refresh the token hoping "changing `iat` will fix `nbf`." The authorization server determines activation time per policy.

### 10.2. ID Token and `auth_time`

An OIDC ID token is sent to the **OIDC client** to confirm the user authentication event. An ID token has mandatory `iat` and `exp` per OIDC Core; if `nbf` is present, the client must interpret the claim per JWT/profile rules. When a client requests fresh authentication via `max_age`, it checks `auth_time`; never substitute `nbf`.

**APIs must not accept an ID token merely because `nbf` has passed.** APIs require an **access token** with the right issuer, audience, type, and scope.

### 10.3. Refresh Token and Grant

A refresh token is used with the authorization server to obtain new access tokens; refreshing **is not** an active user authentication event. The new token gets a fresh `iat` and an `nbf` per AS policy, yet:

- A refresh token must not automatically convert an inactive grant into permissions active ahead of schedule.
- If permissions were revoked or membership ended, the AS must enforce policy when issuing new tokens.
- Refresh tokens/authorization grants have an independent lifecycle from access tokens; do not assume a refresh token is usable just because a JWT access token passed `nbf`.

### 10.4. Scope, Audience, and Tenant Still Determine Privilege Boundaries

`nbf` only answers **"When is the earliest time this token may be accepted?"** It does not answer:

- Which **API** was the token issued for? → check `aud`.
- Which **issuer** issued the token? → check `iss` and trusted keys.
- Which **operations** were granted? → check scope/permissions.
- Does the token represent a **user or a service**? → check principal type/profile.
- Which **orders/tenant** can the token access? → check data and resource policy.

A token with a valid `nbf` but missing `orders.write` is still not allowed to create orders. A token with `orders.read` for tenant Acme cannot read Globex resources unless permissions allow it.

## 11. Distinguishing HTTP Errors and Client Handling

| Case | Typical Result | How Should Client Handle? |
| --- | --- | --- |
| No token at protected API | `401 Unauthorized` | Initiate/restore credential acquisition flow |
| JWT has future `nbf` beyond leeway | `401`, possibly `invalid_token` | Do not retry aggressively; obtain valid token/wait per policy |
| JWT passed `exp` | `401`, usually `invalid_token` | Use valid refresh/authorization flow |
| JWT wrong signature, issuer, audience, or token type | `401` | Do not treat as a clock problem; fix token source/configuration |
| Time-valid token missing scope | `403 Forbidden`, possibly `insufficient_scope` | Request permitted privileges; do not alter token on client |
| Token has enough scope but user does not own resource | `403` or `404` per policy | Reject; do not retry to bypass authorization |
| Token revoked even before `exp` | `401` or reject per design | Handle session/grant; do not assume signed JWT suffices |

Example Bearer challenge when token is not yet valid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"access_token_not_yet_valid"}
~~~

`access_token_not_yet_valid` in the JSON here is an **illustrative application error code**, not a standard error code replacing `invalid_token` from RFC 6750. Never return raw tokens, sensitive claims, or internal clock configuration to untrusted clients.

### 11.1. Do Not Retry Infinitely When Token Is Inactive

Common mistake:

~~~text
API: 401 because nbf not reached
Client: refresh token, retry immediately
API: 401
Client: refresh, retry immediately
... infinite loop
~~~

Clients should handle errors within bounded contract limits: wait until an appropriate time if permitted, use backoff, stop when the token expires, and request a new grant/token when policy changes. **Decoding a JWT on the client to display timestamps does not turn those claims into security proof**; the final decision still belongs to the resource server.

## 12. Security Risks When Determining Validity Start Time

### 12.1. Decoding `nbf` Without Verifying the JWT

Attacker fabricates a payload:

~~~json
{
  "sub": "admin",
  "aud": "orders-api",
  "scope": "orders.write",
  "nbf": 0,
  "exp": 4102444800
}
~~~

If the API decodes Base64url and trusts those claims, the attacker can set `nbf` very early and `exp` far in the future. **Always verify signature, algorithm, issuer, audience, token type, timestamps, and scope before trusting any claim.** Signed JWTs detect tampering, but do not encrypt payloads and do not prevent replay of stolen tokens.

### 12.2. Allowing Excessively Large Leeway

An API uses a 10-minute leeway to avoid clock errors. A token intended to activate 5 minutes later can be used **immediately**, and expired tokens remain usable longer. Reduce leeway, fix clock synchronization, and use server-side activation checks for business flows with strict start times.

### 12.3. Ignoring Revocation Before the Token Takes Effect

A user is removed from an organization at 10:00:20; a JWT signed at 10:00:00 has `nbf=10:00:30`. If the resource server only verifies offline, it may accept the token at 10:00:30 even though membership was revoked.

Appropriate solutions include **live grant status, denylists, opaque introspection, or token versions**, selected according to risk level. `nbf` does not replace revocation.

### 12.4. Setting `nbf` Too Far Out Loses Control

Issuing JWTs usable days later creates a risk of credentials leaking and sitting idle waiting to activate. If permissions change between signing and start time, offline tokens may not reflect the new decision. For scheduled tasks, consider **issuing tokens close to execution time** or using reference tokens with server-managed activation state.

### 12.5. Token Theft or Replay After `nbf`

`nbf` prevents a token from being used too early per the validator's clock, yet **does not bind the token to a device, client, or holder**. A stolen bearer access token can be replayed once its validity starts. TLS, short lifetimes, avoiding tokens in URLs/logs, proper storage, minimal audience/scope, and considering sender-constrained tokens such as **DPoP or mTLS** are required where appropriate.

### 12.6. Caching and Race Conditions Around Activation Time

Multiple APIs/gateways may evaluate tokens or cache introspection results at different times. If `active=false` is cached too long, tokens get rejected **after** activation time; if `active=true` is cached too long, revoked tokens remain usable. Design TTL/cache invalidation carefully and test concurrent requests right at the `nbf`/`exp` boundaries.

## 13. Testing Time Boundaries

Assuming `iat=1800000000`, `nbf=1800000030`, `exp=1800000930`, with no leeway unless stated otherwise:

| Test Case | Expectation |
| --- | --- |
| `now=nbf-1` | Reject as not yet valid |
| `now=nbf` | Pass `nbf` check, proceed to remaining checks |
| `now=nbf+1` | Pass `nbf` check |
| `now=exp-1` | Still time-valid |
| `now=exp` | Reject as expired |
| `now=exp+1` | Reject |
| `iat` in the future beyond policy | Reject per issuer/consumer `iat` rules |
| `nbf >= exp` | Reject due to invalid validity window per profile |
| Missing `nbf` in JWT allowing optional claim | Apply profile policy; do not invent a start time |
| Missing `nbf` in profile requiring the claim | Reject |
| `nbf` encoded in milliseconds instead of seconds | Reject due to invalid schema/anomalous timestamp |
| `nbf` is a string instead of NumericDate | Reject if schema/profile requires NumericDate |
| `now=nbf-20s`, 30s leeway | May pass time check; test early-acceptance risk |
| `now=exp+20s`, 30s leeway | May pass time check; test late-acceptance risk |
| JWT has valid `nbf` but wrong signature | Reject |
| JWT has valid `nbf` but wrong audience | Reject |
| Active token, missing scope or wrong tenant | Reject per authorization |
| JWT reached `nbf` yet revoked | Reject when system requires revocation check |
| Opaque token cached `active=false` past activation hour | Must handle TTL/invalidation to avoid prolonged failures |
| Two resource servers with differing clock skew | Outcome within defined policy, with drift monitoring |

### 13.1. Using `Clock.fixed` in Java Tests

When testing application-specific time logic, use a **replaceable `Clock`** to control boundaries accurately:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Instant before = Instant.ofEpochSecond(1_800_000_029L);
Instant atStart = Instant.ofEpochSecond(1_800_000_030L);
Instant atExpiry = Instant.ofEpochSecond(1_800_000_930L);

Clock clockBefore = Clock.fixed(before, ZoneOffset.UTC);
Clock clockAtStart = Clock.fixed(atStart, ZoneOffset.UTC);
Clock clockAtExpiry = Clock.fixed(atExpiry, ZoneOffset.UTC);

// Test each case using a policy/validator accepting Clock;
// avoid Thread.sleep() and dependency on real machine wall time.
~~~

When testing Spring Security with **mock JWTs**, remember that mocks may **bypass real signature and decoder checks**. Separate **business time policy** tests from **integration tests** of the JWT decoder to ensure signature, issuer, audience, `nbf`, and `exp` are all verified as designed.

## 14. Checklist for Designing Validity Start Time

1. **Identify business needs:** should the token activate immediately or be pre-issued for later use? If it is an absolute restriction, are server-side activation checks needed?
2. **Define consistent meanings for timestamps:** `iat` is issuance time; `nbf` is start threshold; `exp` is expiration threshold; `auth_time` belongs to the user authentication event.
3. **Choose the right unit:** NumericDate is normally in epoch **seconds**, not milliseconds or local timezones.
4. **Construct claims from AS policy:** clients must not dictate `nbf`, scopes, audience, or expiration beyond authority.
5. **Align TTL and `expires_in`:** consider `exp - iat`, `exp - nbf`, and token response creation time.
6. **Verify thoroughly at the API:** signature/introspection, issuer, audience, token type, `nbf`, `exp`, `iat` per profile, and additional constraints.
7. **Control leeway:** synchronize clocks, set small intentional skew tolerances, and understand early-`nbf` and late-`exp` risks.
8. **Maintain authorization boundaries:** check scope, principal, tenant, membership, resource ownership, and grant status after validity starts.
9. **Provide a revocation path:** handle permissions withdrawn before activation time, unexpired JWT access tokens, opaque caches, and refresh tokens.
10. **Do not treat `nbf` as replay prevention:** protect bearer tokens, TLS, logs, storage, and consider sender-constrained tokens.
11. **Test boundaries:** `nbf-1`, `nbf`, `exp-1`, `exp`, skew, missing claims, wrong types, different issuers, and concurrent requests.
12. **Ensure safe operational observability:** log error codes, server timestamps, skew, and filtered token metadata; never log raw credentials.

## 15. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Sections 2, 4.1.4, 4.1.5, and 4.1.6 defining NumericDate, `exp`, `nbf`, `iat`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and issuance/validation requirements for resource servers.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grant scope, token response, and meaning of `expires_in`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `nbf`, `iat`, `exp` state and metadata of opaque tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing bearer tokens, `invalid_token`, and `WWW-Authenticate`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `auth_time`, `max_age`, and distinguishing user authentication from token issuance.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs, algorithms, token types, and avoiding token confusion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, stolen token risks, and permission lifecycle.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT verification in resource servers, `JwtTimestampValidator`, and customizing validation.

**Key takeaway:** `nbf` specifies **the earliest time a token may be accepted**, `iat` specifies **when the token was issued**, and `exp` specifies **when the token must be considered expired**. Clock skew can shift effective boundaries; therefore, choose leeway intentionally. Permit requests only after the token has been **comprehensively verified** and permissions on the actual resource have been checked; passing `nbf` does not turn a token into unconditional access.
