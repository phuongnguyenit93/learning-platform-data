# Issued-at, Expiration, and Not-Before

## 1. Three Timestamps Answering Three Different Questions

In the **Claims** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, three common JSON Web Token (JWT) time claims are:

| Claim | Full Name | Question It Answers | Primary Purpose |
|---|---|---|---|
| `iat` | **Issued At** | When was the token issued? | Records issuance time; can support limiting token age and detecting anomalous timestamps |
| `nbf` | **Not Before** | From what time is the token **allowed** to be used? | Prevents a token from being accepted before its validity start time |
| `exp` | **Expiration Time** | From what time is the token **no longer allowed** to be used? | Bounds how long a token is accepted |

These three claims combine to describe the token's usage window, yet they are **not synonymous**:

- A token having **been issued** does not mean it has **become valid yet**.
- A token **not having expired** does not mean it is **allowed to be used immediately**.
- A token **currently within its valid time window** is still not automatically **authorized to access an API**, because the API must also verify signature/provenance, issuer, audience, token type, scope, and resource permissions.

For instance, an Authorization Server might issue a token at 10:00 (`iat`), configure it to be usable only from 10:05 (`nbf`), and expire at 10:15 (`exp`). From 10:00 until just before 10:05, the token exists but **cannot yet be used**.

**Lesson objectives:** accurately read these three claims, determine boundary conditions, handle clock skew, apply them in OAuth 2.0/OIDC, and recognize why token expiration, revocation, and replay are related yet **distinct** concerns.

## 2. NumericDate: Standard Unit and Epoch

According to [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), `iat`, `nbf`, and `exp` use the **`NumericDate`** type: the number of seconds from **1970-01-01T00:00:00Z (UTC)** under POSIX time conventions, ignoring leap seconds in this representation.

Key characteristics to remember:

1. The standard unit of NumericDate is **seconds**, not milliseconds.
2. The value is a JSON **number**; the RFC allows **non-integer** values, though many systems use integer seconds.
3. Timestamps represent absolute instants in UTC; local time zones only affect **display**.
4. Time values inside the payload are **untrusted** until the JWT has been verified against the proper issuer, signature, and related rules.

Example:

~~~json
{
  "iat": 1893492000,
  "nbf": 1893492000,
  "exp": 1893492900
}
~~~

These instants correspond to:

| Claim | NumericDate | UTC |
|---|---|---|
| `iat` | `1893492000` | 2030-01-01 10:00:00Z |
| `nbf` | `1893492000` | 2030-01-01 10:00:00Z |
| `exp` | `1893492900` | 2030-01-01 10:15:00Z |

The token has an issued lifetime of `exp - iat = 900` seconds, or **15 minutes**. This is only an example; an appropriate lifetime depends on system policy and risk level.

### 2.1. Wrong Unit: A Very Common Bug

~~~javascript
// JavaScript illustration: Date.now() returns milliseconds.
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

// NumericDate is in seconds.
const isExpired = nowSeconds >= payload.exp;
~~~

Comparing `Date.now()` directly against `exp` in seconds will evaluate the access token as **immediately expired**. Conversely, if a system writes a millisecond timestamp into the standard `exp` claim, the token could be treated as valid for an extraordinarily long time.

Do not fix this by guessing units from string/digit length when validating untrusted tokens. The right approach is to **issue and validate proper NumericDate per contract**, constrain input format, and reject anomalous values.

### 2.2. Relative Duration vs. Absolute Timestamp

The following values are distinct:

~~~text
iat        = 1893492000      # absolute UTC instant, in seconds
exp        = 1893492900      # absolute UTC instant, in seconds
expires_in = 900             # relative duration, in seconds
~~~

In an OAuth 2.0 token response, `expires_in` typically tells the client how long the access token remains valid from the moment the response was generated. It is **not a JWT `exp` claim**, even though the Authorization Server may use both to represent the same lifetime policy. The resource server must rely on its configured token validation mechanism, never trusting an `expires_in` sent by the client.

## 3. `iat`: When Was the Token Issued?

**Issued At (`iat`)** identifies the time at which the JWT was issued. RFC 7519 allows recipients to use this claim to determine **token age**.

For example, the Authorization Server issues a token at 10:00:

~~~json
{
  "iat": 1893492000
}
~~~

At 10:08, if timestamps have been properly validated, the token was issued roughly **8 minutes** earlier.

### 3.1. `iat` Does Not Create Validity by Itself

Common points of confusion:

- `iat=10:00` **does not mean** the token is usable starting at 10:00; `nbf` could be 10:05.
- `iat=10:00` **does not tell** you when the token expires; `exp` or another defined expiration policy is needed.
- `iat` **is not** when the user entered their password or completed authentication. In OIDC, `auth_time` has its own dedicated meaning for user authentication time when issued.
- `iat` **does not by itself prove** the token is still active, unrevoked, or authorized for a specific resource.

### 3.2. Should Tokens with a Future `iat` Be Rejected?

RFC 7519 does not mandate a strict time comparison for `iat` as it does for `exp` and `nbf`. However, a system can **add a policy**: if `iat` is ahead of the current time beyond the allowed clock skew, the token has suspicious timing data and should be rejected.

Example:

~~~text
now = 10:00:00
iat = 11:00:00
clockSkewAllowed = 30 seconds

=> DENY per policy because iat is 1 hour ahead of current time.
~~~

If two servers only drift by a few seconds, allowing a small configured tolerance avoids false rejections. **Never raise the allowed clock skew to many minutes or hours just to mask clock synchronization issues**.

### 3.3. `iat` Helps Enforce Maximum Token Age

A sensitive API can enforce a **maximum token age** policy—for example, rejecting access tokens issued too long before the request time. When both `iat` and `exp` are present, the API can also check the **granted lifetime**:

~~~text
maxAllowedLifetime = 15 minutes
issuedAt           = 10:00
expiresAt          = 12:00

=> DENY per policy: issuer granted a 2-hour token,
   exceeding the lifetime this API allows for this token type.
~~~

Checking only `exp` could allow an overly long-lived JWT to remain accepted. However, lifetime policies must align with the issuer, audience, and grant type; **not every token type needs the same TTL**.

## 4. `exp`: When Does the Token Expire?

**Expiration Time (`exp`)** specifies the time on or after which the JWT **must not be accepted for processing**.

Under the standard rule without clock skew:

~~~text
If now < exp  => not expired.
If now >= exp => expired, must reject.
~~~

**The boundary is a strict comparison.** At the exact instant `exp`, the token is already expired—it is not still valid during that second.

Example with `exp=10:15:00`:

| Request Receipt Time (UTC) | `exp` Check Without Leeway | Expiration Outcome |
|---|---|---|
| 10:14:59 | `now < exp` | Not expired |
| 10:15:00 | `now == exp` | **Expired** |
| 10:15:01 | `now > exp` | **Expired** |

Not being expired is **insufficient** to allow a request: a token may still be rejected due to wrong issuer, wrong audience, missing scope, `nbf` not yet reached, revocation, or insufficient business permissions.

### 4.1. Do Not Manually Edit `exp` in a JWT

With a signed JWT, changing `exp` in the payload and reassembling the segments renders **the signature invalid**. A client cannot extend a signed access token simply by editing the number or decoding and re-encoding the payload.

To continue access, the client must obtain a new token via a **valid token issuance flow**, such as refreshing at the Authorization Server with a valid refresh token or repeating the authorization flow when necessary.

### 4.2. `exp` Is Not Equivalent to Revocation

`exp` provides a **time bound**. A token may need to be revoked **before that timestamp** when a user logs out, an account is locked, permissions change, or a credential is suspected compromised.

For JWT access tokens verified **offline** by a resource server, the issuer might revoke a refresh token while already-issued JWT access tokens continue to be accepted until `exp` if the resource server **has no** additional state-checking mechanism.

For opaque access tokens verified via **introspection**, state changes can become visible sooner, depending on cache duration and the contract between the Authorization Server and resource server.

**Expiration is a time condition; revocation is a state change.** Design both when business requirements demand it.

## 5. `nbf`: Before Which Time Must the Token Not Be Used?

**Not Before (`nbf`)** specifies the time before which the JWT **must not be accepted for processing**.

Under the standard rule without clock skew:

~~~text
If now < nbf  => not yet valid, must reject.
If now >= nbf => validity start time reached.
~~~

Example:

~~~json
{
  "iat": 1893492000,
  "nbf": 1893492300,
  "exp": 1893492900
}
~~~

The Authorization Server **issued** the token at 10:00, yet the token only **becomes usable** at 10:05 and **expires** at 10:15.

| Time | `nbf` Result (No Leeway) | `exp` Result | Time Conclusion |
|---|---|---|---|
| 10:04:59 | Before `nbf` | Not expired | **DENY** |
| 10:05:00 | At `nbf` | Not expired | May pass time checks |
| 10:14:59 | Past `nbf` | Not expired | May pass time checks |
| 10:15:00 | Past `nbf` | Expired | **DENY** |

Use cases for `nbf` can include tokens prepared to take effect at a scheduled time, tokens handed to jobs meant to run only after a specific moment, or cases needing a distinction between issuance and activation. **Do not use `nbf` as a substitute for a job scheduler or business authorization system**: a time-valid token must still undergo action/resource checks.

### 5.1. `nbf` Does Not Have to Equal `iat`

- `iat < nbf`: the token was issued before it is allowed to be used; valid depending on policy.
- `iat = nbf`: the token can be used immediately upon issuance.
- `iat > nbf`: may occur depending on issuer definitions or clock errors; check policy and sanity. Do not assume one mandatory ordering for every JWT unless the token contract specifies it.

**The case `nbf >= exp`** leaves no normal validity window without clock skew and should be rejected by policy due to contradictory bounds.

## 6. Viewing All Three Claims on a Single Timeline

~~~mermaid
flowchart LR
    A["10:00:00<br/>iat: issued"] --> B["10:05:00<br/>nbf: validity starts"]
    B --> C["10:15:00<br/>exp: expired"]
    A -. "Not yet usable" .-> B
    B -. "Usable if other checks pass" .-> C
    C --> D["After 10:15:00<br/>Not accepted"]
~~~

*Illustrative timeline, all times in UTC and without leeway.*

To evaluate the valid time interval when both `nbf` and `exp` are present:

~~~text
timeAllowed = (now >= nbf) AND (now < exp)
~~~

When only `exp` is present, omitting `nbf` means **there is no not-before constraint from that claim**, not that the token is exempt from issuer, signature, or other policy checks. When `iat` is present, it describes issuance time and **does not automatically replace** `nbf`.

### 6.1. Why "The Token Still Has 5 Minutes Left" Can Mislead

A client inspects `exp` and sees the token has not expired. Yet the token could:

1. Not have reached `nbf` yet.
2. Have been revoked by the issuer/resource server.
3. Have an audience intended for a different API.
4. Lack the scope required for the action.
5. No longer hold permission on the object because membership/ownership changed.

Therefore, a UI may display estimated remaining token time, yet **the API must independently verify** tokens and authorization. Never trust a countdown calculated by a browser.

## 7. Clock Skew and Leeway

In distributed systems, clocks on the Authorization Server, API Gateway, resource servers, and clients **can drift apart** by a few seconds. Even when using NTP or other time-synchronization services, minor inaccuracies, network latency, and processing timing differences exist.

RFC 7519 allows verifiers to apply a **small leeway** to account for clock skew, typically **no more than a few minutes**, depending on the environment. This is a **configuration option**, not a requirement to ignore expiration errors.

Suppose a system allows leeway `L = 30 seconds`. You can conceptualize the time checks as:

~~~text
Accept not-before condition if:
    now + L >= nbf

Accept expiration condition if:
    now - L < exp
~~~

With real NumericDates, enforce proper numeric types and boundary handling per your library; the expressions above illustrate the tolerance window. **Leeway also widens the acceptance window**: it allows a token to be used up to 30 seconds before `nbf` or up to 30 seconds after `exp`.

| Case | No Leeway | 30-Second Leeway |
|---|---|---|
| 20 seconds before `nbf` | DENY | May PASS `nbf` check |
| 20 seconds past `exp` | DENY | May PASS `exp` check |
| 2 minutes before `nbf` | DENY | DENY |
| 2 minutes past `exp` | DENY | DENY |

**Keep leeway bounded** per your threat model, synchronize server clocks, and monitor clock drift. Never set leeway to hours just to accommodate broken application handling. For business flows requiring hard cutoffs, configure tighter tolerances and explicit handling policies.

### 7.1. Clock Drift and Network Latency

Suppose a token has `nbf=10:00:00`. The issuer issued it accurately, yet the API's clock runs 12 seconds slow. When the request arrives, the API thinks it is `09:59:48` and could reject a fresh token under strict checking. A small leeway prevents failures from negligible drift.

Conversely, if the API clock runs 20 seconds fast, it may reject tokens nearing `exp` prematurely. Clients proactively refreshing tokens **before** expiry improves UX, though it never replaces resource-server token validation.

### 7.2. Never Let the Client Decide Trusted Time

A browser or mobile clock can be altered by the user and sits outside the resource server's trust boundary. The client uses its clock to **estimate when to refresh**, whereas **credential acceptance decisions** must be made by the resource server using its own trusted system clock.

## 8. Time Validation in the JWT Verification Pipeline

Never write logic like "Base64-decode, read `exp` and check it, and trust if unexpired." A JWT payload can be read without a signing key; an attacker can set `exp` far into the future.

A resource server must perform the following check groups per profile and issuer contract:

1. **Token authentication:** for signed JWTs, restrict allowed signing algorithms and verify the signature with trusted configured issuer keys; for opaque tokens, use a trusted validation/introspection mechanism.
2. **Context verification:** `iss` must match an allowed issuer; `aud` must name the current API; token must be the right type (never accept an OIDC ID token as an access token).
3. **Time verification:** `exp` not passed, `nbf` reached; `iat` and lifetime fit policy/profile.
4. **Authorization checks:** scope, client/principal type, tenant, roles/permissions, and permissions on the **specific resource/action**.
5. **State handling:** check revocation/active status, session, or dynamic permission policies when the architecture requires it.

Libraries may integrate these steps into one pipeline; the listing order emphasizes **never using unauthenticated claims as grounds for granting access**. `kid` in the header only helps pick a key within the trusted key set, not as an independent trust anchor.

### 8.1. Not Every JWT Requires All Three Claims

**RFC 7519** defines `iat`, `nbf`, and `exp` as registered claims, yet **does not require all JWTs to carry all three**. Which claims are mandatory depends on **the token profile, use case, and issuer/resource-server contract**.

Examples:

| Token / Profile | Time Rules to Note |
|---|---|
| **General JWT (RFC 7519)** | `exp`, `nbf`, `iat` are optional per the base JWT spec; applications may mandate stricter rules |
| **OAuth 2.0 JWT access token per RFC 9068** | Profile requires claims such as `exp` and `iat` among other mandatory claims; `nbf` is not mandatory |
| **OIDC ID token** | Requires claims such as `exp` and `iat` per OIDC; client validates OIDC rules and never uses ID tokens to call resource servers |
| **Opaque access token** | Resource server does not read JWT NumericDates; checks lifetime/status via introspection or issuer contract |
| **Refresh token** | Typically an opaque secret not meant to be decoded; validity/revocation is managed by the Authorization Server; do not assume readable `iat/nbf/exp` JSON claims |

If a resource server requires JWT access tokens under RFC 9068, missing `exp` or `iat` cannot be ignored simply because a generic JWT library treats them as optional. **Validate against the exact profile**, not just the default checks of an arbitrary parser.

### 8.2. Invariants Worth Enforcing by Policy

For a JWT access token carrying all three claims, useful constraints include:

~~~text
exp is present and has a valid NumericDate type
iat is present if required by the token profile
now < exp (with small configured leeway if applicable)
now >= nbf if nbf is present (with small configured leeway if applicable)
iat <= now + allowedFutureSkew  (if required by policy)
exp > iat                     (if profile uses iat to check TTL)
nbf < exp                     (if nbf is present)
exp - iat <= maximumTokenTTL  (if policy caps lifetime)
~~~

**Distinguish standard rules from optional policies:** the `exp` and `nbf` time conditions stem from JWT semantics; constraints like future `iat`, `exp > iat`, or maximum TTL are **additional application/profile rules**. When mandatory claims are missing, types are wrong, or timestamps are nonsensical, the resource server should reject per contract.

## 9. Java Example: Reading NumericDate and Checking Policy

### 9.1. Converting NumericDate to `Instant`

~~~java
import java.time.Instant;

long issuedAtSeconds = 1893492000L;
Instant issuedAt = Instant.ofEpochSecond(issuedAtSeconds);

System.out.println(issuedAt); // 2030-01-01T10:00:00Z
~~~

`Instant` represents an absolute point in time and is independent of display timezones. Be careful with `System.currentTimeMillis()`, as it returns **milliseconds**; when comparing against second-based claims, convert units or use `Instant.now()` directly.

### 9.2. Conceptual Time Validator Example

~~~java
import java.time.Duration;
import java.time.Instant;

// Pseudocode: VerifiedClaims only exists AFTER verifying
// signature, issuer, audience, and the proper token profile.
boolean timePolicyAllows(VerifiedClaims claims, Instant now) {
    Instant exp = claims.expiration();
    Instant nbf = claims.notBefore(); // may be null if profile allows
    Instant iat = claims.issuedAt();  // this profile requires iat
    Duration skew = Duration.ofSeconds(30);
    Duration maxTtl = Duration.ofMinutes(15);

    if (exp == null || iat == null) return false;
    if (!now.minus(skew).isBefore(exp)) return false;
    if (nbf != null && now.plus(skew).isBefore(nbf)) return false;

    // The checks below are additional policy rules.
    if (iat.isAfter(now.plus(skew))) return false;
    if (!exp.isAfter(iat)) return false;
    if (nbf != null && !nbf.isBefore(exp)) return false;
    if (Duration.between(iat, exp).compareTo(maxTtl) > 0) return false;

    return true;
}
~~~

**This is educational pseudocode, not a complete production JWT validator**. The function assumes claims were already verified by a library, time data types were validated, and policy mandates `iat` plus a 15-minute TTL. Production systems should use maintained JWT/OAuth libraries rather than rolling custom parser/signature/clock logic.

Different profiles or code paths will apply `iat`, TTL, clock skew, null handling, and metadata differently. Never accept a token merely by running this function on a client-decoded payload.

### 9.3. Spring Security Resource Server Checking `exp` and `nbf`

Spring Security provides **`JwtTimestampValidator`** to validate JWT timestamps and configure clock skew. Conceptual example:

~~~java
import java.time.Duration;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

// Validator plugged into the resource server's JwtDecoder validation chain.
JwtTimestampValidator timestampValidator =
    new JwtTimestampValidator(Duration.ofSeconds(30));
~~~

For a complete setup, combine the timestamp validator with issuer, audience, token type, and profile-required claim checks. **Never replace the entire existing validator chain with only a timestamp validator.** When configuring `issuer-uri`, verify that your version and configuration actually validate the **API's audience**; a valid issuer and timestamps do not guarantee a valid audience.

Conceptual configuration model:

~~~text
TrustedIssuer:
    https://login.example.com/realms/shop
ExpectedAudience:
    https://orders.example.com
AcceptedTokenProfile:
    OAuth2 JWT access token (e.g., RFC 9068)
ClockSkewTolerance:
    30 seconds
MaximumAccessTokenTTL:
    per Orders API policy
~~~

After authenticating the token, an endpoint must still enforce resource-level authorization:

~~~java
// Illustrative pseudocode; verifiedJwt has already passed JwtDecoder/validators.
Order getOrder(VerifiedJwt verifiedJwt, String orderId) {
    requireScope(verifiedJwt, "orders:read");
    Order order = orderRepository.findById(orderId);
    requireOwnershipOrDelegatedAccess(verifiedJwt.principal(), order);
    return order;
}
~~~

**`exp`/`nbf` govern credential validity windows, not ownership.**

## 10. Token Expiration, Revocation, and Replay: Three Distinct Mechanisms

### 10.1. Expiration

A token expires because **the current time reaches or passes `exp`**, or because its lifetime in the introspection store has ended. This condition is normally checked on every request.

### 10.2. Revocation

A token is revoked because the issuer or operations system changes its state before expiration—for example, a user is locked or an incident response action is taken.

For signed JWTs validated offline, the resource server needs an additional state mechanism such as checking session/token version, a `jti` denylist, or an introspection-backed design if immediate revocation is needed. For opaque access tokens, introspection can return `active=false`, subject to caching.

`iat` can support policies such as **rejecting tokens issued before a password-change timestamp or session-invalidation timestamp**, provided session and subject data are reliably checked; however, **`iat` alone does not automatically provide revocation**.

### 10.3. Replay

An attacker obtains a valid, unexpired bearer access token and replays it within its allowed window. Perfectly valid `iat`, `nbf`, and `exp` claims **cannot distinguish** whether the sender is the legitimate credential holder.

Risk mitigations:

- Enforce HTTPS/TLS, never log access/refresh tokens or place them in URLs or analytics.
- Bound audience, scope, and TTL to reduce abuse scope and window.
- Protect refresh tokens, enforce lifetime/rotation, and detect reuse where policy applies.
- When appropriate, use **sender-constrained access tokens**, such as **DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)**, reducing the usability of stolen tokens by parties lacking the matching key/certificate.
- For sensitive operations, use nonces, `jti`, or dedicated anti-replay mechanisms per protocol and threat model. **Simply having `jti` does not prevent replay**; corresponding state/usage checks are required.

**JWT signatures** protect integrity and issuer provenance under trusted keys; they do **not encrypt** payloads by default, nor do they prove the holder of a bearer token is the original user.

## 11. Edge Cases in Distributed Systems

### 11.1. Request Arriving Right at Expiration

A token is valid when the client sends a request, yet by the time the API validates it, `exp` has been reached. Without leeway, the API must reject. Clients should proactively refresh tokens **with a safety buffer before expiry**; the resource server retains final authority.

Do not extend expiry manually on the frontend or apply inconsistent, uncontrolled leeways across services. If a request runs long after authentication, define an explicit policy for **in-flight permission validity** and downstream calls rather than assuming every long-running task should reuse an expired access token.

### 11.2. API Gateways and Multiple Microservices

A gateway may verify a token at ingress and forward the request to the Orders API. If the Orders API blindly trusts caller-sent headers or unverified forwarding context across services, trust boundary vulnerabilities can arise.

Teams must align on:

- Issuer and audience accepted by each resource server.
- Clock skew and trusted time sources.
- How internal identity context is propagated with integrity and source authentication.
- Per-hop token/authorization re-validation policies where required.
- TTLs for introspection, session, and authorization caches.

If the Orders API calls the Billing API, the Orders API's token **does not automatically fit the Billing API's audience**. A downstream token with the proper recipient and policy is needed—e.g., via client credentials or token exchange/on-behalf-of where supported.

### 11.3. Queues and Scheduled Jobs

Never enqueue a short-lived bearer token expecting it to remain valid when a worker runs hours later. A job should persist protected request context, identity, and appropriate authorization metadata, then re-evaluate necessary checks at execution time.

`nbf` can restrict when a credential becomes valid, yet it **does not replace a scheduler's execution schedule**. A job scheduled for 10:05 does not automatically gain permission to read arbitrary documents after 10:05.

### 11.4. Caching and Dynamic Permission Data

Caching "token active" or "principal allowed" decisions can cause the system to keep honoring revoked permissions. Caches must use TTLs and keys scoped appropriately to token/principal/resource/action/tenant, alongside invalidation strategies when permissions change.

Caches must never **ignore the `exp` timestamp**. If introspection results are cached, the cache lifetime must not keep an expired token marked active beyond policy limits.

## 12. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Treating `iat` as validity start time | Token may have a later `nbf` | Check `nbf` independently |
| Accepting tokens when `now == exp` | Violates strict expiration boundary | Enforce `now < exp`, with explicitly configured leeway if needed |
| Treating future `exp` as sufficient | Token could have wrong issuer/audience/scope or be before `nbf` | Validate full token profile and business permissions |
| Comparing milliseconds to NumericDate seconds | False expiration or excessively long lifetime | Use UTC seconds or `Instant` consistently |
| Base64-decoding JWT and reading timestamps directly | Payload can be forged | Verify signature and issuer before trusting claims |
| Setting clock skew to hours | Widens window for premature/expired token use | Use NTP, drift alerts, and small leeway |
| Accepting JWTs without `exp` when profile requires it | Tokens may lack bounded lifetime | Enforce profile-required claims |
| Using `iat` as proof of fresh login | `iat` is token issuance time, not `auth_time` | Use appropriate OIDC/authentication policy |
| Assuming revoking a refresh token revokes offline JWT access tokens | Existing access tokens can work until `exp` | Design status checks, TTLs, and revocation strategy |
| Thinking `jti` prevents replay | Unexpired bearer tokens can be reused | Implement proper anti-replay / sender-constrained mechanisms |
| Extending lifetime by editing `exp` in a JWT | Breaks the token signature | Obtain a fresh token from the Authorization Server |
| Checking expiration only on the frontend | Client controls its clock and request data | Resource server enforces checks at the trust boundary |

## 13. Boundary Condition Testing Matrix

Assume policy requires `iat` and `exp`, `nbf` is optional, and clock skew is **0** to clearly observe boundaries. For rows with `nbf`, apply `now >= nbf && now < exp`. Other conditions (signature, issuer, audience, scope) are assumed satisfied.

| `iat` | `nbf` | `exp` | `now` | Expected Outcome |
|---|---|---|---|---|
| 10:00 | 10:00 | 10:15 | 10:00:00 | **PASS** time check |
| 10:00 | 10:05 | 10:15 | 10:04:59 | **DENY** before `nbf` |
| 10:00 | 10:05 | 10:15 | 10:05:00 | **PASS** time check |
| 10:00 | 10:00 | 10:15 | 10:14:59 | **PASS** time check |
| 10:00 | 10:00 | 10:15 | 10:15:00 | **DENY** at `exp` |
| 10:00 | Absent | 10:15 | 10:05:00 | **PASS** if profile allows omitting `nbf` |
| 10:00 | 10:20 | 10:15 | 10:10:00 | **DENY** `nbf` after `exp` (contradictory bounds) |
| 11:00 | 10:00 | 10:15 | 10:05:00 | **DENY** per future-`iat` policy |
| Absent | 10:00 | 10:15 | 10:05:00 | **DENY** if profile requires `iat` |
| 10:00 | 10:00 | Absent | 10:05:00 | **DENY** if profile requires `exp` |

Add **30-second leeway** tests:

- Request **20 seconds** before `nbf`: may be accepted per tolerance policy.
- Request **40 seconds** before `nbf`: must be rejected under 30-second tolerance.
- Request **20 seconds** after `exp`: may be accepted per tolerance policy.
- Request **40 seconds** after `exp`: must be rejected.

Also include tests for tokens issued with **milliseconds instead of seconds**, wrong-type string timestamps, huge/nonsensical numbers, missing fields, different display timezones, multiple issuers, and future `iat` values.

For OAuth Bearer tokens, expired or not-yet-valid tokens typically yield **401 Unauthorized** with `invalid_token` where appropriate; authenticated tokens missing scope or resource permissions typically yield **403 Forbidden**. Exact error codes depend on the API contract, and time errors must never fall back to granting access by default.

## 14. Reasoning Scenarios

### Scenario 1: Issued Earlier, Usable Later

A JWT has `iat=10:00`, `nbf=10:10`, `exp=11:00`. At 10:03, the signature is valid and the user has permission on the data.

**Should the request be allowed?** No, unless a huge leeway exists (and you should never configure a 7-minute leeway just to bypass the rule). The token's validity window has not begun.

### Scenario 2: Expiring at the Exact Second

A JWT has `exp=10:15:00`. The API checks at `10:15:00`.

**Is the token still valid?** No under standard JWT rules, because at `exp` the token has expired. If the system configures a small leeway, evaluate per specific configuration and limits.

### Scenario 3: `iat` in the Future

An API receives a token whose `iat` is 6 hours ahead of system time, while `nbf` and `exp` bracket the current time.

**What should be done?** Do not blindly trust it just because `nbf`/`exp` fit. If profile/policy validates `iat` sanity, reject future values beyond allowed skew and investigate clock drift or misconfigured token issuance.

### Scenario 4: User Just Changed Password

A JWT access token was issued before a password change, with 5 minutes left until `exp`. The issuer revoked the refresh token.

**Is the old access token automatically rejected?** Not necessarily. A resource server validating JWTs offline can continue accepting the token until `exp` unless an additional revocation or session-version check exists.

### Scenario 5: Stolen Token

An attacker steals a bearer access token with a valid signature, `nbf` already passed, and `exp` not yet reached.

**Are these three time claims alone enough to prevent unauthorized access?** No. They bound the validity window, yet do not prove who holds the bearer token. Prevent token leakage, restrict permissions, and consider anti-replay or sender-constrained mechanisms where appropriate.

### Scenario 6: API Checks `exp` but Ignores `aud`

A JWT has a future `exp` and `scope=orders:read`, yet `aud` is the Payments API.

**Can the Orders API accept the token?** No. An unexpired `exp` does not authorize using a token at a resource server with the wrong audience.

### Scenario 7: Same NumericDate Across Two Timezones

An API in Vietnam displays `2030-01-01T10:00:00Z` as `17:00` on the same day in UTC+7.

**Should the claim be changed to local-time epoch seconds?** No. NumericDate represents **an absolute instant**; timezones are strictly for display, and you must never add 7 hours to the epoch number.

## 15. Key Takeaways

Separate the three questions:

1. **`iat` — When was the token issued?** Used to determine token age and enforce additional policies; does not itself define start of validity or expiration.
2. **`nbf` — From when can it be used?** Before `nbf`, the token is not yet time-valid; at or after `nbf`, the start condition is satisfied.
3. **`exp` — By when must acceptance stop?** At or after `exp`, the token is expired under standard validation.

When a token has both `nbf` and `exp`, the time condition without leeway is **`nbf <= now < exp`**. When leeway is enabled, the acceptance window widens slightly in a controlled manner.

In OAuth 2.0/OIDC, remember that **JWT/opaque** is how a token is represented and validated, whereas **access/ID/refresh tokens** are credential types with distinct purposes. The three time claims are only **one protective layer** in a chain checking issuer, signature or active state, audience, token type, scope, resource permissions, revocation, and theft/replay resistance.

## References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519): NumericDate, expiration (`exp`), not-before (`nbf`), and issued-at (`iat`).
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): required claims and validation rules for JWT access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `exp`, `iat`, `auth_time`, and client ID token validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token lifecycle, `expires_in`, refresh tokens, and Authorization Server role.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer access tokens and invalid token error reporting.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state and token attributes published by the Authorization Server.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification practices.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens and bounding lifetimes.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens to reduce replay risk.
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): resource server configuration and JWT validation.
