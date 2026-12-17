# Max_age, Auth_time, and Re-authentication Policies

## Context and objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Login and Sessions** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

An active login session does not mean the most recent authentication event is recent enough for every action. A user may have logged in hours earlier, left the application open for a long time, or merely received new tokens via a refresh token without re-entering credentials. When performing sensitive operations such as changing a password, updating recovery methods, viewing sensitive data, or approving transactions, a Relying Party (RP) may need to require re-authentication.

OpenID Connect (OIDC) provides two key components for enforcing this policy:

- **`max_age`** is a parameter in the authorization request specifying the maximum allowable number of seconds since the End-User actively authenticated at the OpenID Provider (OP). If the authentication timestamp is older than the limit, the OP must require re-authentication.
- **`auth_time`** is a claim in the ID Token indicating when the user was actually authenticated. The RP uses this claim to verify authentication freshness.

Together, these two values allow the RP to verify the actual authentication timestamp rather than inferring it from token issuance time or application session age. However, freshness and authentication strength are two distinct dimensions: `max_age`/`auth_time` measure elapsed time, whereas enforcing multi-factor authentication or high assurance requires additional policies such as `acr` and `amr`.

After this lesson, learners can:

- Explain how `max_age` instructs the OP to guarantee sufficiently recent authentication.
- Read and validate the `auth_time` claim in an ID Token.
- Distinguish `auth_time` from `iat`, `exp`, RP session creation time, and access token expiry.
- Design risk-based re-authentication policies and handle `max_age=0`.
- Handle cases where silent authentication cannot satisfy freshness requirements.
- Combine freshness with `acr`/`amr` when stronger authentication is needed.

## `max_age` requires sufficiently recent authentication

The RP sends `max_age` in the OIDC authorization request. Its value is the maximum number of seconds since user authentication at the OP. For example, `max_age=300` requires the OP to ensure the most recent authentication is no older than 5 minutes.

Example authorization request using Authorization Code Flow:

```http
GET /authorize?
  response_type=code&
  client_id=project-web-client&
  redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&
  scope=openid%20profile&
  max_age=300&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={pkce-challenge}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

When the OP receives a request with `max_age`, the OP must inspect the user session's authentication timestamp. If the most recent authentication exceeds the limit, the OP must prompt the user to re-authenticate. When `max_age` is present in the request, the returned ID Token must include the `auth_time` claim so the RP can verify it independently.

### `max_age=0`

`max_age=0` requires the OP to perform re-authentication immediately for the current request, regardless of any existing SSO session. This is the choice for actions requiring the user to confirm identity right at the moment of execution.

For example, before a user changes a recovery email address, the RP can send an authorization request with `max_age=0`. The OP will prompt for re-authentication per its capabilities and policy, then return an ID Token with the corresponding `auth_time`.

`max_age=0` does not mean the access token has a lifetime of 0, nor is it a token revocation parameter. It strictly governs the freshness of user authentication at the OP.

### Difference between `max_age` and `prompt=login`

`prompt=login` instructs the OP to display or run a re-login workflow. `max_age` specifies a verifiable time threshold. Both can trigger re-authentication, yet they express different intents:

| Mechanism | Meaning | When appropriate |
|---|---|---|
| `max_age=300` | Authentication must be no older than 300 seconds | RP enforces a concrete freshness policy. |
| `max_age=0` | Requires immediate re-authentication | Sensitive operations needing authentication right at execution time. |
| `prompt=login` | Instructs the OP to run interactive login | RP wants the user to log in again per policy without specifying an exact age threshold. |
| Neither `max_age` nor special prompt | OP may reuse an existing SSO session without forcing new authentication | Standard login when freshness is not a separate requirement. |

Never send `prompt=none` alongside an interactive requirement like `prompt=login`. If an RP requests silent authentication while the OP must re-authenticate to satisfy `max_age`, the OP cannot show UI; the OP will return an authorization error, typically `login_required`. The RP must then transition to an interactive flow.

## `auth_time` indicates the actual authentication timestamp

`auth_time` is an OIDC claim formatted as a NumericDate, representing the time when the End-User was authenticated at the OP. Its value is typically seconds since the Unix epoch.

Example ID Token:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-web-client",
  "iat": 1893452700,
  "exp": 1893456300,
  "auth_time": 1893452400,
  "nonce": "n-82f..."
}
```

In this example, `iat` is when the ID Token was issued, whereas `auth_time` is when the user actually authenticated. The two values can differ because the OP can issue a fresh ID Token based on an already-existing SSO session.

### Do not use `iat` in place of `auth_time`

Time-related claims serve different purposes:

| Claim/value | Meaning | Which question does it answer? |
|---|---|---|
| `auth_time` | Time the user authenticated at the OP | Is the authentication fresh enough? |
| `iat` | Time the ID Token was issued | When was this token minted? |
| `exp` | Time the ID Token expires | Is the token still within its validity period? |
| RP session creation time | Time the application created the local session | How long has the application session existed? |
| Access token expiry | Time the access token expires | Can the token still be used to call APIs? |

An access token may have just been refreshed and a new ID Token may carry a new `iat`, while `auth_time` still reflects the last time the user entered credentials. If an RP uses `iat` to measure freshness, the application can mistake minting a new token for the user having just re-authenticated.

## How does the RP validate `auth_time`?

When an RP sends an authorization request with `max_age`, the RP must check that the returned ID Token contains `auth_time`. Omitting this claim when `max_age` was requested is an OIDC validation failure; the RP must not ignore it and assume the authentication is fresh.

Validation procedure:

1. Verify the ID Token per OIDC before trusting any claim: signature, issuer, audience, expiration, nonce, and other mandatory checks.
2. Read `auth_time` and confirm it is a valid NumericDate.
3. Verify `auth_time` is not excessively in the future relative to current time and allowed clock skew.
4. Compute elapsed time since authentication: `now - auth_time`.
5. Compare against the `max_age` stored in the transaction of that exact authorization request.
6. If elapsed time exceeds the limit after accounting for policy clock skew, reject the result for the freshness-sensitive action and require re-authentication.
7. Proceed with the sensitive action only when both token verification and freshness validation pass.

Illustrative pseudocode:

```text
function validateAuthenticationFreshness(idToken, transaction, now):
    verifyIdTokenSignatureAndClaims(idToken)

    if transaction.max_age is absent:
        return applyLocalFreshnessPolicyIfAny(idToken.auth_time)

    if idToken.auth_time is absent:
        reject("missing_auth_time")

    if not isValidNumericDate(idToken.auth_time):
        reject("invalid_auth_time")

    if idToken.auth_time > now + allowedClockSkew:
        reject("auth_time_in_future")

    elapsed = now - idToken.auth_time
    if elapsed > transaction.max_age + allowedClockSkew:
        reject("authentication_too_old")

    return accept()
```

This is illustrative logic. The RP must use synchronized system clocks, consistent clock skew rules, and a vetted OIDC library. Never widen `max_age` excessively to mask clock drift or non-compliant OP behavior.

### Storing `max_age` per transaction

The RP should store the `max_age` value with the transaction before redirecting, alongside `state`, `nonce`, PKCE verifier, issuer, redirect URI, and browser/session reference. When the callback returns, the RP retrieves the threshold from the saved transaction rather than trusting a value sent back by the browser.

Example transaction:

```json
{
  "state": "S1-random",
  "nonce": "N1-random",
  "code_verifier": "V1-secret",
  "issuer": "https://identity.example",
  "redirect_uri": "https://app.example/oidc/callback",
  "max_age": 300,
  "created_at": 1893452700,
  "status": "PENDING"
}
```

Never log verifiers or tokens. The transaction must be bound to the session/browser that initiated the request and consumed only once.

## Freshness vs. session lifetimes

RP sessions and OP sessions have independent lifecycles. An RP session can remain active even though authentication at the OP has grown stale. Conversely, an RP session can expire while the OP still holds a valid SSO session.

| Policy | What does it govern? | Example |
|---|---|---|
| Idle timeout | Inactivity window of the application session | Log out after 20 minutes of inactivity. |
| Absolute session lifetime | Total lifespan of an RP session | Require re-login after 12 hours. |
| Token lifetime | Duration a token is accepted | Access token expires after 10 minutes. |
| Authentication freshness (`max_age`) | Recency of authentication at the OP | Sensitive operation requires authentication within the last 5 minutes. |

These policies complement one another. Extending cookies or refreshing tokens does not refresh `auth_time`. Ongoing user activity also does not prove the user just re-authenticated.

## Risk-based re-authentication policies

Not every operation needs the same threshold. The RP should evaluate risk and enforce proportionate requirements, avoiding overly frequent re-login prompts while preventing stale sessions from authorizing sensitive actions.

| Action | Suggested freshness policy | Notes |
|---|---|---|
| Viewing regular content | Rely on RP session and general policy | No need to call the OP on every page view. |
| Viewing sensitive personal data | Short `max_age` based on risk level | May trigger re-authentication if the session is old. |
| Changing password or recovery methods | `max_age=0` or very short threshold | Requires re-authentication and change notifications. |
| Adding payment methods or transferring funds | Short freshness and stepped-up authentication per policy | Freshness alone does not prove MFA. |
| Privileged administrative actions | Short freshness, appropriate ACR, and separate authorization checks | Must verify both assurance level and admin permissions. |

Specific thresholds should be grounded in the threat model, regulations, and OP capabilities. There is no single `max_age` value suited for every application.

## Freshness does not equal strong authentication

`max_age` and `auth_time` tell you *when* the last authentication occurred. They do not tell you whether the user used a password, passkey, OTP, security key, or multiple factors.

OIDC includes mechanisms related to authentication strength:

- **`acr` (Authentication Context Class Reference)**: indicates the authentication class/context the OP asserts was achieved.
- **`amr` (Authentication Methods References)**: can list authentication methods used, such as `pwd`, `otp`, or `mfa` per registry/provider.
- **`acr_values`**: authorization request parameter for the RP to request one or more authentication levels/contexts.

Example requesting an assurance level agreed upon between the system and OP:

```text
acr_values=urn:example:loa:2
max_age=300
```

The RP must verify that the returned `acr` belongs to a policy-accepted level. If using `amr`, the RP must know the exact semantics the OP guarantees for each value. Never assume a string like `mfa` carries identical assurance across all providers.

If the OP cannot satisfy the required `acr`, the RP must deny the sensitive operation or require another policy-approved authentication method. Never downgrade assurance requirements merely to let login succeed.

## Handling silent authentication and re-authentication errors

An application may send `prompt=none` to try reusing the existing OP session without displaying UI. However, if `max_age` has been exceeded since `auth_time`, the OP needs interaction to re-authenticate and cannot complete silently.

In that case:

1. The OP returns an authorization error, typically `login_required`.
2. The RP validates the callback via `state`, session binding, and issuer just like any other callback.
3. The RP consumes the failed silent transaction.
4. The RP informs the user that re-authentication is needed and initiates a new interactive authorization request with fresh `state`, `nonce`, PKCE verifier, and transaction.
5. The RP keeps the pending action unexecuted; proceed only after the new ID Token satisfies both freshness and assurance policies.

Never loop `prompt=none` continuously after the OP returns `login_required`. Never reuse `state` or PKCE verifiers from the old transaction. If the user cancels or declines, keep the application in a safe state and do not execute the sensitive action.

## Comprehensive example

A project management application allows users to change their recovery email. The RP session is still active, but because this operation impacts account recovery security, the application mandates fresh authentication.

1. The user chooses to change recovery email. The RP determines policy requires immediate re-authentication.
2. The RP creates a new transaction and sends an authorization request with `max_age=0`, `state`, `nonce`, and PKCE challenge.
3. The OP inspects the SSO session. Because `max_age=0`, the OP requires the user to re-authenticate rather than relying on the old session.
4. The OP returns an authorization code. The RP verifies state/session/issuer, exchanges the code using the PKCE verifier, and validates the ID Token.
5. The RP checks that `auth_time` is present, valid, and not in the future; verifies freshness against the transaction. If policy also mandates strong authentication, the RP checks `acr`/`amr` per its OP contract.
6. If all checks pass, the RP allows changing the email and sends notifications to relevant contact channels. If `auth_time` is missing/too old or ACR is unmet, the RP denies the action and requests an appropriate authentication flow.

If the application had only checked `iat`, a newly minted token derived from an old SSO session could be mistaken for a fresh authentication. Inspecting `auth_time` catches this exact scenario.

## Common mistakes and defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Using `iat` instead of `auth_time` | Newly issued tokens can be mistaken for recent user authentication | Measure freshness with `auth_time`; use `iat` for token issuance time. |
| Sending `max_age` without checking `auth_time` | RP fails to independently verify the OP met the freshness threshold | Require `auth_time` whenever `max_age` is sent; compare against the value saved in the transaction. |
| Accepting an ID Token missing `auth_time` when `max_age` was requested | Bypasses an OIDC validation requirement | Reject the response and record a protocol error. |
| Trusting `auth_time` before verifying signature/issuer | Forged claims can bypass freshness policy | Fully verify the ID Token before reading claims. |
| Not checking for future timestamps | Anomalous values can skew freshness math | Validate NumericDate, clock skew, and clock synchronization. |
| Treating `max_age` as proof of MFA | A recent authentication may have used only a weak single factor | Combine with `acr`/`amr` and assurance policies when needed. |
| Looping silent requests after `login_required` | Redirect loops and an uncompletable flow | Switch to interactive login with a fresh transaction. |
| Assuming an active RP session means OP authentication is still fresh | Sensitive actions may rely on stale logins | Enforce separate freshness rules for risky actions. |
| Allowing the action before re-authentication completes | Attackers can exploit the pending state | Keep the action pending; execute only after verification succeeds. |

## Key principles to remember

- `max_age` is the maximum age in seconds since authentication at the OP that the RP accepts; `max_age=0` demands immediate re-authentication.
- When `max_age` is used, the ID Token must contain `auth_time`; the RP verifies signature and standard claims first, then verifies freshness.
- `auth_time` is user authentication time; `iat` is ID Token issuance time. Refresh tokens or SSO can mint new tokens without making the underlying authentication any fresher.
- Store `max_age` in the transaction before redirecting and compare `auth_time` against the requested policy, accounting for reasonable clock skew.
- Freshness differs from idle timeout, absolute session lifetime, and token expiry; manage them independently.
- `max_age` does not prove MFA or assurance level. Use `acr_values`, verify `acr`, and check `amr` semantics when policy demands strong authentication.
- If silent authentication fails freshness requirements, handle the error callback and transition to interactive login; never loop indefinitely or skip checks.
