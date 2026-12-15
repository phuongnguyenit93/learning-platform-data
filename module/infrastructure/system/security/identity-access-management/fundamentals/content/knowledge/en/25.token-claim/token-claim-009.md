# Token Expiration

## 1. What Does Token Expiration Mean?

Token expiration is the time limit during which a recipient is still allowed to accept a token. After that limit, the token is no longer a valid basis for continuing to authenticate a new request under the acceptance policy.

For example, an access token is issued for the orders API with a 5-minute lifetime. The token holder can send multiple requests within the allowed window. Once expired, the fact that its signature still verifies does not keep the token valid.

Expiration does not mean the token string automatically vanishes from memory, logs, or devices. Nor is it proof that the account has been locked, the SSO session has ended, or all user permissions have changed. The recipient must enforce time checks for the limit to take effect.

In IAM, expiration bounds the window during which leaked credentials can be used and how long stale claims persist. It is one part of access lifecycle management, alongside re-issuance, revocation, session management, and active permission checks.

## 2. Common Timestamps

In JWTs, the relevant claims include:

| Claim | Role |
| --- | --- |
| `exp` | Expiration timestamp |
| `nbf` | Not-before timestamp |
| `iat` | Issued-at timestamp |

`exp` is an exclusive upper bound: without skew tolerance, when `now >= exp`, the token has expired. NumericDate represents seconds since the Unix epoch; do not accidentally pass milliseconds. Semantics are defined in [RFC 7519, Sections 2 and 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4).

Illustrative payload example:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-204",
  "aud": "orders-api",
  "iat": 1900000000,
  "nbf": 1900000000,
  "exp": 1900000300
}
```

These numbers are chosen for easy arithmetic and do not represent the current time. Under the example contract, the duration from issuance to expiration is:

```text
1900000300 - 1900000000 = 300 seconds = 5 minutes
```

This is only the claim data, not a signed token. The recipient must not trust the payload merely because it can parse the JSON.

### Commonly Misunderstood Cases

`iat` is not automatically the start of acceptance; that role belongs to `nbf` when present. To reject tokens issued too far in the future or older than a maximum age, the application needs a separate policy.

Generic JWT does not require every time claim to appear. Application profiles may impose stricter rules. For instance, JWT access tokens under [RFC 9068, Sections 2 and 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4) require `exp` and mandate that the resource server validate expiration. If an API contract requires this field, missing `exp` must be rejected rather than turned into a non-expiring token.

## 3. Checking the Expiration Boundary Accurately

Suppose a token has `exp = 1900000300` and the policy allows zero clock skew:

| Server time | Result of expiration check alone |
| --- | --- |
| `1900000299` | Not expired |
| `1900000300` | Expired |
| `1900000301` | Expired |

A "not expired" result only means passing one condition. The token can still be rejected for an invalid signature, untrusted issuer, wrong audience, revocation, or missing resource permissions.

A common mistake is checking:

```text
if now > exp:
    reject
```

This condition misses equality at the boundary. Under a zero-tolerance policy, the accurate expression is:

```text
if now >= exp:
    reject
```

Do not replace time validation with "the token verified successfully last time." Every acceptance must verify that the token still meets time conditions at the point that request is checked.

## 4. Clock Skew and the Effective Acceptance Window

Clocks on token-issuing servers and APIs can drift apart. A small tolerance avoids false rejections within operationally controlled limits. RFC 7519 allows leeway for this situation; the specific value is an implementation choice.

An illustrative policy can be expressed as:

```text
Not-expired condition:
    now < exp + allowedSkew

Not-used-too-early condition, if nbf present:
    now + allowedSkew >= nbf
```

This is how this lesson defines policy boundaries, without claiming every library uses identical boundary comparisons down to every time unit. In real configuration, verify the conventions and precision of the library in use.

Example:

```text
exp:          12:05:00Z
allowedSkew:  30 seconds
cutoff:       12:05:30Z
```

Under the policy above, a request at `12:05:29Z` can still pass expiration validation; at `12:05:30Z` it cannot. Tolerance widens the effective acceptance window, so do not pick a large value merely to hide clock bugs.

Operational practices must work together:

- Synchronize clocks on issuers and validation nodes.
- Monitor drift and unexpected shifts in system time.
- Use consistent tolerance settings across the same service domain.
- Avoid stacking tolerances across multiple layers without knowing earlier layers already applied one.

Epoch timestamps do not depend on which time zone a UI displays. Converting a timestamp to Vietnam time for display does not change the actual expiration point.

A clock running backward can cause a node to accept tokens longer than intended; running fast can reject them prematurely. Tolerance does not replace detecting those incidents.

## 5. `exp` and `expires_in` Serve Two Different Perspectives

In OAuth, the token response can provide `expires_in`, the lifetime in seconds from when the response was generated. Defined in [RFC 6749, Section 5.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-5.1).

Example constructed for this lesson:

```json
{
  "access_token": "<token>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

`exp` in a JWT is an absolute timestamp; `expires_in` is a duration. Clients can use this duration to schedule fetching a new token without interpreting the access token's structure themselves.

Do not treat response receipt time plus `expires_in` as the exact server deadline. Network latency and processing time have already consumed part of the lifetime.

A conservative client scheduling approach is:

```text
refreshDeadline =
    monotonicTimeAtTokenRequestStart
    + expires_in
    - safetyMargin
```

For example, the token request starts at monotonic time 100 seconds, `expires_in=300`, safety margin is 20 seconds. The client schedules checking or refreshing near 380 seconds. If the response arrives so slowly that this deadline has already passed, the client should not assume a full 300 seconds remain.

This formula is a design choice for this lesson. Adjust it for latency, app state, request limits, and the issuer's contract.

Monotonic clocks are helpful for measuring local intervals. They do not replace UTC clocks when APIs compare `exp`. Browsers or apps can be suspended, so upon resuming, recheck deadlines instead of trusting only a scheduled timer.

Client-side safety margins make clients fetch new tokens earlier; server-side clock skew can make servers accept later. The two values serve different purposes. Clients must not try to consume the server's "grace window."

## 6. Enforcing Time Checks Server-Side

Clients may show countdown timers, hide buttons, or auto-refresh, yet the resource server is what protects the resource. Changing a client clock or modifying a JavaScript variable must never change the API's decision.

An illustrative processing path:

```text
Receive access token
    -> Identify profile and trusted config
    -> Check cryptographic protection
    -> Check issuer, audience, and required claims
    -> Check time against configured clock and policy
    -> Check additional state if required by system
    -> Decide permission on resource
```

Steps can be bundled by a library, but the application must know which conditions were enforced. Do not write a custom JWT validator just to add one `exp` comparison statement.

The example below illustrates only the expiration comparison after the token and claims have been verified and safely converted:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ExpirationPolicy {

    public static boolean hasExpired(
            Instant expiresAt,
            Clock clock,
            Duration allowedSkew) {

        Objects.requireNonNull(expiresAt, "expiresAt");
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(allowedSkew, "allowedSkew");

        if (allowedSkew.isNegative()) {
            throw new IllegalArgumentException("Negative clock skew");
        }

        Instant acceptanceEnd = expiresAt.plus(allowedSkew);
        Instant now = clock.instant();

        return !now.isBefore(acceptanceEnd);
    }
}
```

Passing `Clock` allows controlling time in test scenarios without waiting in real time. Java provides `Clock.fixed` for this purpose; see [Java Clock documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).

Example test data setup:

```java
Clock atDeadline = Clock.fixed(
        Instant.parse("2030-01-01T12:05:00Z"),
        java.time.ZoneOffset.UTC);

boolean expired = ExpirationPolicy.hasExpired(
        Instant.parse("2030-01-01T12:05:00Z"),
        atDeadline,
        Duration.ZERO);

// expired is true under the example policy.
```

This snippet does not check signature, issuer, audience, `nbf`, revocation, or business permissions. The claim conversion layer must reject invalid data types and out-of-range timestamps. Conversion errors or overflows when computing deadlines must reject the token, never be treated as "not expired."

If using a JWT library that already includes a time validator, prefer configuring that validator to avoid two validators with conflicting boundary conventions.

## 7. On Expiration: Obtaining a New Token Under Control

For Bearer tokens, `invalid_token` errors can cover expiration, revocation, or invalidity for other reasons. RFC 6750 uses a 401 response for this case; see [RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Do not assume every 401 simply needs a refresh. Wrong audience, wrong issuer config, or tampered messages are not solved by infinite refresh loops.

An illustrative client flow:

```mermaid
flowchart TD
    A[Prepare API call] --> B{Token nearing expiration?}
    B -- Yes --> C[Get new token via granted mechanism]
    B -- No --> D[Send request]
    C --> E{Succeeded?}
    E -- Yes --> D
    E -- No --> F[Require re-auth or stop per policy]
    D --> G{Rejected for token?}
    G -- No --> H[Handle result]
    G -- Yes --> I{Allowed to renew and not yet retried?}
    I -- Yes --> J[Get new token and bounded retry]
    I -- No --> F
```

If multiple requests concurrently notice the token nearing expiration, the client can coordinate so only one refresh runs at a time. Other requests wait for the result instead of creating a burst of calls.

With refresh token rotation, multiple threads concurrently using the same refresh token can also collide and be flagged as token reuse. RFC 9700 describes protecting refresh tokens, rotation, and inactivity timeouts in [Section 4.14](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

Retrying mutating requests must consider idempotency. If the client does not know whether the prior request executed, resending after getting a new token can duplicate business actions. Use idempotency mechanisms or status checks per endpoint contract, not merely the fact of having a new token.

Not every client is issued a refresh token. Without an appropriate re-issuance mechanism, the client must initiate a supported flow rather than extending `exp` itself.

## 8. Access Token, Refresh Token, and Session Lifetimes Are Distinct

Multiple lifecycles can coexist in one system:

| Component | Lifetime question |
| --- | --- |
| Access token | Until when does the API still accept this token? |
| Refresh token | May the client still request new access tokens? |
| App session | Does the user still have a working session in the app? |
| SSO session | Does the IdP still recognize the sign-in session? |
| Strong authentication proof | Does the current action require recent re-authentication? |

Access token expiration does not force the user to re-enter a password immediately if a valid renewal mechanism exists. Conversely, an open UI session does not allow an API to accept an expired access token.

Refresh tokens must not be treated as unconditional renewal rights. The issuer must still enforce policies on client, grant, current permissions, revocation, and corresponding lifetime. When necessary, it denies new token issuance and requires re-authentication.

Sliding expiration also requires explicit limits. If each refresh starts a fresh lifetime without an absolute cap or termination condition, a session can persist longer than administrators intended.

Specific session rules are application design; merely adding `exp` to an access token does not provide complete session management.

## 9. Expiration and Revocation Address Two Different Moments

Expiration ends validity on a predetermined schedule. Revocation invalidates earlier upon events like token exposure, account lock, or permission changes.

Suppose a token is issued at 09:00, expires at 09:05, and the account is locked at 09:01. If APIs only verify signatures and local time, the token may remain accepted until the policy time cutoff. APIs need another state source if locks must take effect sooner.

Never claim "the token only lives 5 minutes, so account lock takes effect immediately." Those two guarantees are different.

Short lifetimes can be combined with introspection, revocation lists, or current permission version checks. Each option has its own state propagation and caching challenges.

If using a denylist, revocation entries must be retained until the token can no longer be accepted by any node in the protected scope. Purging right at `exp` while some nodes still allow skew tolerance can create a gap.

When caching introspection results, do not keep an "active" result past token expiration and account for revocation latency. [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) describes caching trade-offs and capping by `exp`.

A conservative caching rule in the example is:

```text
cacheTTL = min(configuredCacheTTL, exp - now)
```

If remaining time is not positive, do not create a new "active" cache entry with the default TTL. Caching valid signatures must also never eliminate the expiration check step.

## 10. Choosing Lifetimes Based on Risk and Usage

No single minute count fits every token type. Lifetimes should reflect resource sensitivity, exposure likelihood, revocation requirements, renewal capability, and operational stability.

Questions before choosing a policy:

1. If a token is copied, how long can the system tolerate additional use?
2. How quickly must permission or account status changes reach APIs?
3. Can the client obtain new tokens safely and reliably?
4. When the token issuer fails, what behavior is required for expired tokens?
5. Do all nodes check time and apply tolerances consistently?

Long lifetimes reduce token renewal frequency but widen the abuse window for old tokens. Short lifetimes narrow that window but increase renewal traffic and can cause more errors if clients fail to coordinate properly.

When the issuing server temporarily fails, do not toggle an "ignore `exp`" mode. If continuity during outages is required, design a separate mechanism with appropriate limits and permissions rather than silently extending all tokens.

For long-running background jobs, do not solve them with infinitely lived user access tokens. Decide explicitly when the task was authorized, which identity the worker uses, and whether permissions must be rechecked at execution time.

Similarly, validating a token at the start of a long-lived connection does not automatically enforce expiration for all subsequent messages. Connections, queues, or multi-step tasks require separate policies on re-authentication and decision timing. Token expiration also does not automatically roll back business work already accepted beforehand.

## 11. Mistakes to Avoid and Scenarios to Verify

| Mistake | Consequence |
| --- | --- |
| Using milliseconds for `exp` defined in seconds | Vastly miscalculates lifetime |
| Comparing only with `now > exp` | Misses equality boundary when tolerance is zero |
| Missing `exp` treated as non-expiring | Expands permissions outside contract |
| Checking only in the client UI | API can still be called directly |
| Setting deadline to `now + TTL` on every request | Accidentally turns fixed expiration into sliding expiration |
| Caching valid status too long | Accepts tokens past the designed cutoff |
| Refreshing on every 401 and retrying infinitely | Masks config errors; causes load and loops |
| Treating logout as deleting all token copies | Misses tokens held elsewhere |
| Increasing skew to hide broken clocks | Widens acceptance window unexpectedly |

The following scenarios are verification goals during implementation, not test results run against a product:

- Before, exactly at, and after `exp`, with zero skew tolerance.
- Before, exactly at, and after the chosen policy's `exp + allowedSkew` cutoff.
- Tokens missing required claims, with wrong types, or out-of-range timestamps.
- Two nodes with clock skew inside and outside the allowed margin.
- Client app suspended and resumed after the token has expired.
- Multiple concurrent requests triggering refresh.
- Token revoked before `exp` while API caches state.
- Token issuer failing when client needs a new token.
- Mutating request needing retry when prior outcome is unknown.

Token expiration protects as designed only when the issuer, client, resource server, and cache layers adhere to one clear time contract. Expiration must be enforced where resources are protected and integrated with the system's access lifecycle.
