# Testing Expired Tokens

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of expiration timestamps in JWTs, opaque access tokens, and refresh tokens.
- Design tests for tokens that are valid, right at the expiration boundary, expired, and accepted within a clock skew window.
- Verify how resource servers, API gateways, and authorization servers respond when receiving an expired token.
- Write deterministic tests using a simulated clock, avoiding reliance on `Thread.sleep()` or real wall-clock time.
- Detect common misconfigurations such as wrong time units, caching beyond token lifetime, or skipping expiration checks.

## 1. Why Test Expired Tokens?

A token is a time-bounded authentication or authorization credential. Once a token expires, the system must stop accepting it according to its declared policy. If a resource server continues allowing expired tokens to access resources, an attacker can keep using a leaked bearer token past the window the system intended to protect.

Conversely, if the system rejects valid tokens due to incorrect time calculations, legitimate users and services will experience sporadic authentication failures. These bugs often appear at time boundaries, when servers have clock drift, when caches retain validation results too long, or when one component uses seconds while another uses milliseconds.

Expiration testing must verify both aspects:

1. **Right timing:** the token is only accepted within the time window permitted by policy.
2. **Right behavior:** when a token is expired, the system denies access, executes no protected business logic, and returns an appropriate response.

## 2. Understanding Token Timestamps

### 2.1 JWT and the exp Claim

In a JWT, the **exp** (Expiration Time) claim represents the expiration instant as a **NumericDate**: the number of seconds since the Unix Epoch `1970-01-01T00:00:00Z`, optionally including fractional seconds. Under RFC 7519, a JWT must not be accepted for processing on or after the `exp` time; the current time must be strictly before `exp`. Libraries may support a small leeway to handle clock skew.

Example payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000,
  "scope": "orders.read"
}
~~~

In this example, `exp` is an absolute timestamp. It is not the number of seconds the token is allowed to live from the moment the resource server receives a request. During validation, the verifier compares the current time against the decoded value after verifying the signature and other trust conditions.

JWT in general does not mandate `exp` for every token type in every context. However, a system's security profile can and usually should require access tokens to have an expiration. For OpenID Connect ID Tokens, the `exp` claim is mandatory. Tests must verify the exact requirements of the token type and profile the system uses; if the policy requires `exp` and the claim is missing, the token must be rejected.

### 2.2 Access Tokens, Refresh Tokens, and ID Tokens

Different token types have different purposes and lifecycles:

| Token Type | What Is It Used For? | What to Test |
| --- | --- | --- |
| Access token | Accessing resource servers | No API access after expiration; check `exp` or active state |
| Refresh token | Obtaining a new access token | Expired or revoked refresh tokens cannot be used to issue new tokens |
| ID Token | Carrying user authentication info for OIDC clients | Client verifies issuer, audience, signature, and `exp` per OIDC |
| Token exchange output | Representing access rights to a target audience | New token must have a valid lifetime per policy; do not extend rights from an unauthorized input token |

Do not infer refresh token lifetime from access token lifetime. A system may issue short-lived access tokens and longer-lived refresh tokens, yet refresh tokens can still expire, be revoked, or be invalidated when rotation detects reuse. Tests must follow the authorization server's exact policy.

### 2.3 Opaque Tokens

Opaque tokens do not let the resource server read an `exp` claim directly from token contents. Resource servers typically verify status via an introspection endpoint or another trusted lookup mechanism. Under RFC 7662, an introspection response includes an `active` field; an expired token must be considered inactive. An `exp` field may also be returned so the client/resource server knows the expiration, depending on the response and deployment profile.

Therefore, an opaque token test suite must test both introspection responses and result caching. If a cache keeps `active=true` longer than expiration, the resource server may accept an expired token even though the authorization server would already return inactive.

## 3. Defining Exact Expiration Boundaries

Suppose a token has expiration `T` and the system configures no clock skew:

| Evaluation Time | Expectation |
| --- | --- |
| `T - 1 second` | Valid |
| Just before `T` | Valid |
| Exactly `T` | Expired |
| `T + 1 second` | Expired |

The core JWT condition is `now < exp`. Therefore, the comparison must preserve the exact boundary: `now == exp` is no longer valid when there is no leeway.

### What Is Clock Skew?

Servers can drift slightly apart despite clock synchronization. Some JWT verifiers allow configuring **clock skew/leeway** to avoid falsely rejecting tokens due to small differences. If policy permits leeway `L`, the verifier may accept tokens until before `exp + L`. Exact behavior depends on the library and configuration; tests must match the exact semantics of the verifier in use.

Clock skew should be small, intentional, and consistent across components. Do not configure a large leeway to mask unsynchronized server clocks. If leeway is 60 seconds, a token can be accepted for nearly 60 seconds past `exp`, making that window part of the risk exposure.

### Distinguishing exp, nbf, and iat

| Claim | Meaning | Bug to Test For |
| --- | --- | --- |
| `exp` | Token must no longer be accepted from expiration onward | Expired token is still accepted |
| `nbf` | Token must not be accepted before its start-of-validity time | Token is used too early |
| `iat` | Timestamp when the token was issued | Misused as a substitute for expiration checks |

`iat` does not replace `exp`. A token with an older `iat` is not necessarily expired if it is still within its policy-allowed lifetime; conversely, a recent `iat` does not make a token valid if `exp` has passed or the signature is invalid.

## 4. Testing Across System Layers

### 4.1 Unit Tests for Time Logic

Injecting the time source via `Clock` lets tests control the current instant. Tests can set the clock right before, at, or after `exp`, run instantaneously, and always yield deterministic results.

Java example:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class TokenExpirationPolicy {
    private final Clock clock;
    private final Duration clockSkew;

    TokenExpirationPolicy(Clock clock, Duration clockSkew) {
        if (clockSkew.isNegative()) {
            throw new IllegalArgumentException("clockSkew must not be negative");
        }
        this.clock = clock;
        this.clockSkew = clockSkew;
    }

    // Example policy requires every access token to carry exp.
    boolean isValid(Instant expiresAt) {
        if (expiresAt == null) {
            return false;
        }
        Instant acceptanceDeadline = expiresAt.plus(clockSkew);
        return clock.instant().isBefore(acceptanceDeadline);
    }
}
~~~

Test with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpirationPolicyTest {
    private static final Instant EXP =
            Instant.parse("2030-01-01T00:00:00Z");

    private TokenExpirationPolicy policyAt(
            Instant now, Duration skew) {
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        return new TokenExpirationPolicy(clock, skew);
    }

    @Test
    void acceptsTokenBeforeExpiration() {
        var policy = policyAt(EXP.minusSeconds(1), Duration.ZERO);
        assertTrue(policy.isValid(EXP));
    }

    @Test
    void rejectsTokenAtExactExpiration() {
        var policy = policyAt(EXP, Duration.ZERO);
        assertFalse(policy.isValid(EXP));
    }

    @Test
    void rejectsTokenAfterExpiration() {
        var policy = policyAt(EXP.plusSeconds(1), Duration.ZERO);
        assertFalse(policy.isValid(EXP));
    }

    @Test
    void appliesConfiguredClockSkew() {
        var policy = policyAt(
                EXP.plusSeconds(30), Duration.ofSeconds(60));
        assertTrue(policy.isValid(EXP));
    }

    @Test
    void rejectsAtEndOfClockSkewWindow() {
        var policy = policyAt(
                EXP.plusSeconds(60), Duration.ofSeconds(60));
        assertFalse(policy.isValid(EXP));
    }

    @Test
    void rejectsMissingExpirationWhenPolicyRequiresIt() {
        var policy = policyAt(EXP.minusSeconds(10), Duration.ZERO);
        assertFalse(policy.isValid(null));
    }
}
~~~

This is an example of a **time policy** to illustrate boundary testing. In a real application, rely on a vetted JWT library to perform signature, algorithm, issuer, audience, and claims verification, configuring clock/skew through the library's API if provided. Do not treat the class above by itself as a complete JWT verifier.

### 4.2 Integration Tests with JWTs

Generate tokens with test keys and fixed timestamps. Do not use production tokens or real secrets in tests. The suite should verify:

1. A token with a valid signature, correct issuer/audience, and unexpired `exp` is accepted.
2. A token with a valid signature but past `exp` is rejected.
3. A token whose `exp` equals the current time is rejected when skew is zero.
4. A token missing `exp` is rejected if the access token profile requires that claim.
5. A token whose `exp` is modified after signing is not accepted; changing the payload without re-signing must fail signature verification.
6. A token with `nbf` in the future is rejected per policy, even if `exp` is still in the future.
7. An expired token does not trigger protected business logic, such as creating an order or updating data.

To isolate failure causes, create separate tests for expired tokens, invalid signatures, wrong issuers, wrong audiences, revoked tokens, and insufficient scopes. Combining everything into one test means a failure does not show whether the expiration validator is working properly.

### 4.3 Integration Tests with Opaque Tokens

Set up a mock introspection server or test authorization server:

- Before expiration: return `active: true` and token metadata per contract.
- After expiration: return `active: false`.
- Resource server receives `active: false`: rejects the protected request.
- Introspection timeout or connection error: handle according to a fail-closed policy appropriate for sensitive data; do not assume the token is still active.
- Cache: positive cache TTL must not exceed the token's remaining lifetime, adjusted per a clearly defined policy. After expiration, the cache must not continue returning `active: true`.

Example cache test: a token has 10 seconds left, while the cache is configured with a 60-second TTL. If the system keeps the active result for the full 60 seconds, there can be 50 seconds of access past expiration. The test must catch this bug.

### 4.4 Testing Expired Refresh Tokens

Call the token endpoint with an expired or invalidated refresh token. The authorization server must not issue a new access token. Under OAuth 2.0, an invalid refresh request may receive `invalid_grant`; the response should not leak sensitive details about account or token state.

If the system implements refresh token rotation, test separately:

- An old refresh token that has already been used and replaced cannot continue to be used per rotation policy.
- An expired refresh token cannot be extended by re-submitting a refresh request.
- A revoked refresh token cannot be exchanged for a new access token.
- A valid refresh token mints a new access token within the previously granted scope/resources.

Do not apply access token lifetimes to refresh tokens or vice versa. Each must be validated against the authorization server's state and policy.

## 5. Checking HTTP Responses for Expired Access Tokens

With Bearer access tokens, a resource server typically returns `401 Unauthorized` when a token is expired or invalid. Under RFC 6750, the `WWW-Authenticate` header may indicate `invalid_token`.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{
  "error": "unauthorized"
}
~~~

Do not return `403 insufficient_scope` for an expired token. `insufficient_scope` describes a valid token lacking required permissions/scopes; an expired token is a credential validity (authentication) issue.

In integration tests, do not assert only the status code. Verify:

- The authentication header matches the contract.
- The response contains no tokens, signatures, sensitive claims, or internal details.
- Controllers/services perform no side effects.
- Logs/metrics can categorize expiration errors without recording the raw bearer token.
- The client does not retry infinitely with the same expired token; the refresh/re-authentication flow follows client design.

## 6. Time and Configuration Bugs to Proactively Hunt

| Bug | Symptom | How to Test/Detect |
| --- | --- | --- |
| Mixing seconds and milliseconds | Token appears immediately expired or lives abnormally long | Check that NumericDate is converted in seconds, e.g., `Instant.ofEpochSecond(exp)` |
| Wrong boundary comparison | Token remains valid at exact `exp` with zero skew | Test `now == exp` |
| Excessive clock skew | Long-expired tokens are still accepted | Test right at the end of the skew window and verify production config |
| Server clock drift | One node accepts and another rejects the same token | Multi-node integration test with controlled clock offsets |
| Overly long cache TTL | Token expired, yet gateway reuses stale validation result | Test cache TTL against remaining token lifetime |
| Checking only at login | Session/API continues using token after expiration | Call API after advancing clock past `exp` |
| Trusting unverified claims | Client modifies `exp` to extend token | Modify payload without re-signing and verify rejection |
| Ignoring missing claim | Token without `exp` is accepted despite profile requiring it | Test missing claim |
| Using `iat` instead of `exp` | Old tokens mishandled or tokens have no age limit | Test each claim independently |
| Unlimited retries | Client repeatedly sends expired token causing heavy load | Test client retry logic and observe request counts |

To test clock drift, you can configure two `Clock` instances in the test environment: an issuer 30 seconds ahead of the resource server and an issuer 30 seconds behind. Verify results against the agreed clock skew. In production, synchronize server clocks using reliable time infrastructure and alert when drift exceeds thresholds.

## 7. Process for Building the Test Suite

A practical test suite can be implemented in the following order:

1. **Define the contract:** token type, issuer, audience, required claims, TTL, clock skew, and refresh/revocation handling.
2. **Create time fixtures:** a fixed UTC instant; generate before-expiry, at-expiry, and after-expiry tokens.
3. **Unit tests:** test expiration policy and boundaries using a simulated clock.
4. **JWT integration tests:** sign tokens with test keys and send them to a real resource server in the test environment.
5. **Opaque integration tests:** mock or run an introspection server and test `active` and caching.
6. **Refresh flow tests:** verify expired/revoked refresh tokens cannot mint new access tokens.
7. **HTTP behavior tests:** verify 401, challenge headers, no side effects, and no data leaks.
8. **Regression tests:** keep tests for previously encountered bugs such as wrong time units, clock drift, and stale cache entries.

There is no need to wait for a token to expire using `Thread.sleep()`. Inject a `Clock`, use deterministic time fixtures, or control time in the test server. Sleeping makes tests slow, prone to flakiness, and unable to test exact `exp` boundaries accurately.

## 8. Real-World Scenario Example

An API Gateway validates a JWT and caches the validation result for 5 minutes. The access token only lives for 2 minutes. A user sends a request 30 seconds after the token is issued; the gateway validates it and caches the result for 5 minutes. At minute 3, the same token could still be accepted if the gateway only reads the cache without checking expiration on every request.

A regression test should:

- Set `exp` at `T + 120 seconds`.
- Send a request at `T + 30 seconds` and verify it is accepted.
- Advance the clock to `T + 121 seconds`, still within the initial cache window.
- Resend the same token and verify the gateway returns 401.
- Verify business logic does not execute on the second request.

The fix can be capping the cache TTL to the token's remaining lifetime, validating expiration on every token use, or both. Caching must never turn a previously valid authentication decision into extended access past expiration.

## 9. Pre-Release Checklist

- [ ] Determined whether `exp` is mandatory for the access token type in use.
- [ ] Tested tokens before expiration, at exact expiration, and after expiration.
- [ ] Tested clock skew on both sides of the boundary.
- [ ] Verified NumericDate uses seconds and UTC.
- [ ] Independently tested tokens missing `exp`, with invalid signatures, wrong issuer, and wrong audience.
- [ ] Tested opaque tokens via introspection and caching.
- [ ] Tested that expired/revoked refresh tokens cannot issue new tokens.
- [ ] Verified the API rejects expired tokens with the appropriate response and performs no side effects.
- [ ] Verified clients do not retry infinitely with expired tokens.
- [ ] Verified logs and metrics aid investigation without containing raw tokens or secrets.

## Key Takeaways

Expiration is a security condition evaluated at **token usage time**. For JWTs, the verifier compares the current time against the verified `exp`; for opaque tokens, the resource server relies on trusted state such as introspection. Thorough testing must cover time boundaries, clock skew, caching, refresh flows, and HTTP responses. Using a simulated clock keeps tests fast, accurate, and deterministic.

### References

- IETF RFC 7519 — *JSON Web Token (JWT)*, especially the NumericDate and `exp` sections: https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 6749 — *The OAuth 2.0 Authorization Framework*, refresh tokens and token endpoint errors: https://www.rfc-editor.org/rfc/rfc6749
- IETF RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*, `invalid_token` and `insufficient_scope`: https://www.rfc-editor.org/rfc/rfc6750
- IETF RFC 7662 — *OAuth 2.0 Token Introspection*, the `active` field: https://www.rfc-editor.org/rfc/rfc7662
- OpenID Connect Core 1.0 — ID Token validation and the `exp` claim: https://openid.net/specs/openid-connect-core-1_0.html
