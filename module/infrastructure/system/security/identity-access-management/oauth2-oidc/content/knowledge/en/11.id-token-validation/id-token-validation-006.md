# `auth_time`, `max_age`, and Authentication Timestamp

## Lesson Objectives

After completing this lesson, learners can explain the `auth_time` claim in an ID token, distinguish the authentication timestamp from the token issuance timestamp, request authentication recency using `max_age`, validate the result against time and clock-skew policies, and apply these values to login sessions and step-up authentication.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses applicable to web, mobile, and service applications. The content is at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## Why Know When the User Authenticated?

An application may maintain a login session for hours or days. An OpenID Provider (OP) may also keep its own SSO session so users sign in once and access multiple applications without re-entering credentials on every navigation.

An active session does not mean the user just authenticated. For example, a user logs into a financial portal in the morning and returns in the afternoon to change a payout bank account. The application may still hold a valid session cookie and the OP may still hold an SSO session, yet the initial authentication is stale relative to the risk level of the new operation.

OIDC provides two related mechanisms:

- **`auth_time`** is a claim in the ID token indicating when the OP authenticated the user.
- **`max_age`** is an authorization request parameter specifying the maximum age in seconds of the authentication that the client will accept.

Combining these two mechanisms lets the client demand recent authentication and verify the outcome rather than relying solely on whether an application session or SSO session remains active.

## What Is `auth_time`?

`auth_time` is the time at which the user was authenticated at the OpenID Provider. Its value is a **NumericDate**: the number of seconds since the Unix Epoch (1970-01-01T00:00:00Z), following JWT/OIDC time conventions.

A decoded ID token example may contain:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-4821",
  "aud": "finance-portal",
  "iat": 1893452400,
  "exp": 1893456000,
  "auth_time": 1893448800
}
```

The timestamps in this example illustrate the structure only. `auth_time` must be interpreted in the context of a verified issuer; never trust this claim before checking the signature, issuer, audience, and ID token validation conditions.

`auth_time` answers the question, "When did the OP authenticate the user?" It does not necessarily indicate when the user last opened the application, when the client received the token, or when the session cookie was created.

## Distinguishing `auth_time`, `iat`, and `exp`

These three claims represent three distinct timestamps:

| Claim | Meaning | Answers |
|---|---|---|
| `auth_time` | Time when the OP authenticated the user. | When was the user most recently authenticated? |
| `iat` | Time when the ID token was issued. | When was this token created? |
| `exp` | Time when the ID token expires. | Until when will this token be accepted? |

For example: the OP authenticates the user at 08:00, maintains an SSO session, and then issues a new ID token at 14:00 without requiring the user to re-authenticate. In that case `iat` may be 14:00 while `auth_time` remains 08:00. A fresh ID token does not prove the user just entered a password or completed a new authentication factor.

Therefore, do not use `iat` in place of `auth_time` to check authentication recency. Nor does `exp` say anything about when authentication occurred; an unexpired token may still carry an authentication event that is too old for a sensitive action.

## What Does `max_age` Request?

`max_age` is an optional parameter in an OIDC authorization request. Its value is the maximum number of seconds since the last authentication that the client accepts.

Example:

```text
scope=openid profile
max_age=300
```

This request tells the OP that the client requires an authentication no older than 300 seconds (5 minutes). If the current SSO session was authenticated within the permitted window, the OP may proceed without prompting the user again. If the authentication is older than the limit, the OP must re-authenticate the user per OIDC requirements.

When an authorization request includes `max_age`, the OP must include the `auth_time` claim in the ID token so the client can verify the authentication timestamp. The client must verify the actual value in the validated token itself; sending `max_age` does not replace this verification step.

### Commonly Used Values

| Value | Practical Meaning | Usage Example |
|---|---|---|
| `max_age=0` | Requires immediate authentication; per OIDC, equivalent to requesting `prompt=login`. | Re-authentication before an especially sensitive action. |
| `max_age=300` | Authentication no older than 5 minutes. | Updating payment details or critical financial data. |
| `max_age=900` | Authentication no older than 15 minutes. | Medium-to-high-risk administrative operations. |
| `max_age=3600` | Authentication no older than 1 hour. | Operations needing recent authentication without requiring immediacy. |

These are example durations, not mandatory thresholds or universal defaults for every system. Organizations must choose limits based on business risk, authentication policy, and provider capabilities.

## Request and Authentication Timestamp Verification Flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant OP as OpenID Provider
    U->>C: Initiate login or sensitive action
    C->>C: Generate state, nonce, and PKCE if using Authorization Code
    C->>OP: Authorization request with scope=openid and max_age
    OP->>OP: Check SSO session authentication timestamp
    alt Authentication still within limit
        OP-->>C: Return authorization response per flow
    else Authentication is stale
        OP->>U: Require re-authentication
        U->>OP: Complete authentication
        OP-->>C: Return authorization response per flow
    end
    C->>OP: Exchange authorization code at token endpoint
    OP-->>C: Return ID token with auth_time
    C->>C: Validate ID token and check auth_time
    C->>C: Proceed only if authentication satisfies max_age
```

Client-side steps:

1. Identify an operation that requires recent authentication and select the `max_age` limit per policy.
2. Construct a fresh OIDC authorization request with `scope=openid` and the appropriate `max_age`. For the Authorization Code Flow, continue using `state`, PKCE, and `nonce` per security requirements.
3. Redirect the user agent to the OP. The OP evaluates the SSO session and prior authentication timestamp; if too old, the OP performs re-authentication.
4. Receive the authorization response, verify `state` and issuer against the pending transaction, and exchange the code for tokens.
5. Validate the ID token: signature, `iss`, `aud`, `exp`, `iat`, `nonce`, and other mandatory conditions.
6. Read `auth_time` from the validated ID token and check authentication age against `max_age`.
7. Allow the operation only if the result satisfies policy. If the claim is missing, the time is too old, or the token is invalid, deny the operation and trigger the appropriate authentication flow.

## Checking the Age of Authentication

After validating the ID token, the client can compute the authentication age:

```text
authentication_age = current_time - auth_time
```

Where:

- `current_time` is the current time from a synchronized system clock.
- `auth_time` is the NumericDate in the validated ID token.
- `max_age` is the limit in seconds sent in the authorization request.

In principle, the client accepts when the authentication is no older than `max_age`. Production systems must specify a small, consistent allowed clock skew:

```text
authentication_age <= max_age + allowed_clock_skew
auth_time <= current_time + allowed_clock_skew
```

`allowed_clock_skew` has no single fixed value suitable for every system. Use a clock synchronized by a trusted time source, set a small drift margin tailored to the environment, and document it in policy. Do not set an overly wide margin because it undermines the meaning of `max_age`.

The client must also reject malformed time values, non-numeric values, or timestamps in the future beyond the allowed skew. If `max_age` was requested but the ID token lacks `auth_time`, the client cannot prove the recency condition; it must deny the dependent operation rather than inferring from `iat`.

Illustrative example:

```text
max_age = 300 seconds
allowed_clock_skew = 30 seconds
current_time = 14:10:00
auth_time = 14:05:20

authentication_age = 280 seconds
validation limit = 330 seconds
result = passes recency condition
```

If `auth_time` were 14:04:00, the authentication age would be 360 seconds, exceeding the example limit, and the operation would have to be denied or re-authentication required.

## How Does `max_age` Differ from `prompt`?

`max_age` and the `prompt` parameter both influence authentication interaction, but they express different requirements.

| Parameter | Requirement to OP | When to Use |
|---|---|---|
| `max_age=300` | Accept a session authenticated within the last 5 minutes; if older, re-authenticate. | When you want to bound authentication staleness while still permitting a sufficiently fresh SSO session. |
| `max_age=0` | Require immediate authentication; equivalent to `prompt=login`. | When a fresh authentication is needed for a sensitive operation. |
| `prompt=login` | Require the OP to perform a new interactive sign-in. | When policy mandates re-login, not merely checking session age. |
| `prompt=none` | Require processing without displaying interactive UI. | Checking whether completion is possible with the existing session; may return an error if re-login is needed. |

`prompt=login` does not give the client a numeric guarantee of authentication age. If the business logic needs to enforce a concrete time limit, `max_age` combined with `auth_time` is the better expression. Conversely, if you need to ensure the user goes through a fresh login interaction per policy, `prompt=login` or `max_age=0` can be used.

Do not confuse requesting a fresh interaction with authentication assurance level. `max_age=0` demands immediate authentication, but does not by itself state that the provider must use MFA, a passkey, or a specific method.

## `auth_time` Does Not Prove the Authentication Method

`auth_time` only states when authentication occurred. It does not indicate whether the user used a password, passkey, OTP, biometrics, or multiple factors. A freshly completed authentication can still fail to satisfy an assurance-level policy.

If an application needs to require a specific method or authentication level, it must combine this with appropriate OIDC mechanisms:

- `acr_values` to request an Authentication Context Class Reference agreed upon with the provider.
- The `acr` claim in the ID token to verify the actual authentication context.
- The `amr` claim if the provider supplies information about the authentication methods used.
- Claims requests to request `auth_time`, `acr`, or `amr` in the ID token when needed.

`acr` and `amr` values must be interpreted according to documentation or the contract with each provider. Do not assume a string such as `mfa` or `otp` means the same thing across every system.

For example, a policy for changing a payout beneficiary may simultaneously require:

1. `auth_time` no older than 5 minutes.
2. `acr` belonging to an assurance level approved by the organization.
3. If needed, `amr` indicating an appropriate authentication method per provider convention.

In that case, the client must verify each condition on the validated ID token. Checking `auth_time` alone is insufficient to conclude that MFA or step-up succeeded.

## Relationship Between `auth_time`, Application Sessions, and Refresh Tokens

Web applications often have their own local session, while the OP has its own SSO session. Access tokens and refresh tokens also have separate lifecycles. These timestamps do not automatically stay synchronized:

| Component | What Does It Represent? | Does It Automatically Refresh `auth_time`? |
|---|---|---|
| Application session | The user holds a session with the client. | No. Renewing a cookie or local session does not prove the user re-authenticated at the OP. |
| SSO session at OP | The user's logged-in state at the provider. | Not necessarily. An active session does not mean a new authentication took place. |
| Access token | Permission to call resource APIs within the granted scope and lifetime. | No. Refreshing or exchanging an access token does not prove a new authentication interaction occurred. |
| Refresh token | Authority to request new access tokens under the granted authorization. | No. A refresh grant is not a new user authentication event. |
| ID token | OIDC proof of authentication and related claims at issuance time. | The `auth_time` claim still describes the authentication time reported by the OP, not `iat`. |

If an application only refreshes an access token upon expiration, it must not update `auth_time` in the local session to the refresh time. When recent authentication is required for a new operation, the application must execute an appropriate authorization request and validate the resulting ID token.

## Storing `auth_time` in the Application Session

After successfully validating the ID token, the application can store `auth_time` alongside the issuer and subject in local session state to enforce policy on subsequent requests. This data is trustworthy only when taken from a validated ID token and bound to the right session, user, and issuer.

Conceptual session state example:

```json
{
  "issuer": "https://identity.example.com",
  "subject": "user-4821",
  "authenticated_at": 1893448800,
  "id_token_issued_at": 1893452400,
  "session_created_at": 1893452405
}
```

The fields have distinct meanings:

- `authenticated_at` is taken from the validated `auth_time`.
- `id_token_issued_at` is taken from `iat`.
- `session_created_at` is when the application created the local session.

Do not collapse these timestamps into an ambiguous `last_login` field if security policies need to distinguish them. When the user successfully re-authenticates, update `authenticated_at` from the newly validated ID token. When merely extending a session or refreshing tokens, do not update this field automatically.

In multi-device or multi-session systems, each session may have its own `auth_time`. Logging out of one device or revoking one session does not necessarily change another session's authentication timestamp; manage state strictly according to session and grant scope.

## Example: Requiring Re-Authentication Before a Sensitive Operation

A financial portal allows users to view balances during a normal session. When a user wants to add a new payout account, policy requires an authentication no older than 5 minutes.

1. The user has a valid session cookie, but the session was created in the morning.
2. The backend inspects the session's `authenticated_at` and sees that more than 5 minutes have elapsed.
3. The backend initiates a new OIDC Authorization Code Flow with `max_age=300`, while generating `state`, a PKCE verifier/challenge, and `nonce`.
4. The OP inspects the SSO session. Since the previous authentication is too old, the OP prompts the user to re-authenticate.
5. The backend receives the code, verifies the callback, exchanges the code, and validates the ID token.
6. The backend reads `auth_time`, computes authentication age, and verifies the 5-minute limit with configured clock skew.
7. If conditions pass, the backend updates the session's authentication timestamp and permits the user to proceed. If not, the backend denies the operation and notifies the user that re-authentication is required.

If the business requirement also demands MFA or a specific assurance level, the backend simultaneously validates `acr`/`amr` against the provider contract. `max_age` ensures authentication recency only, not the method used.

## Common Implementation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using `iat` instead of `auth_time` | A newly issued ID token from an old SSO session is mistaken for a fresh user authentication. | Use `auth_time` to check authentication recency. |
| Sending `max_age` without checking `auth_time` | The client fails to confirm that the OP satisfied the recency requirement. | Require the claim per OIDC and reject if missing or invalid. |
| Trusting `auth_time` before signature verification | Attackers can forge arbitrary time claims. | Verify signature, issuer, audience, and expiration before using claims. |
| Large client clock drift | Miscalculates authentication age, potentially accepting stale sessions or rejecting valid ones. | Synchronize clocks, keep clock skew small, and establish clear rules. |
| Updating `auth_time` on access token refresh | The session is treated as fresh even though the user did not re-authenticate. | Update only from a newly validated ID token reflecting the OP-reported authentication. |
| Treating `max_age=0` as an MFA requirement | The application confuses recency with assurance level. | Use `acr_values`/`acr` and appropriate method policies when assurance is required. |
| Accepting tokens missing `auth_time` when `max_age` was requested | Cannot prove the recency requirement was met. | Deny operations dependent on `max_age` and handle per policy. |
| Setting an overly broad `max_age` for all actions | Fresh authentication requirements do not match risk levels. | Define thresholds per action category and threat model. |

## Authentication Timestamp Verification Checklist

- Does the authorization request include `scope=openid` and `max_age` according to policy?
- Does the transaction have appropriate `state`, PKCE, and `nonce` for the Authorization Code Flow?
- Are `state` and issuer verified on the callback before exchanging the code?
- Is the ID token validated for signature, `iss`, `aud`, `exp`, `iat`, and `nonce`?
- When `max_age` is used, does the ID token contain a valid `auth_time`?
- Is `auth_time` a valid NumericDate and not in the future beyond allowed clock skew?
- Is the authentication age within `max_age` plus permitted clock skew?
- Does the application distinguish `auth_time`, `iat`, and local session creation time?
- Are token refreshes or cookie renewals prevented from being mistaken for fresh authentication?
- If MFA/assurance level is required, does the application check `acr`/`amr` per the provider contract?
- When conditions fail, is the sensitive action denied or re-authentication required?

## Self-Check

1. How does `auth_time` differ from `iat` and `exp`?
2. What does `max_age=300` request from the OpenID Provider?
3. Why must the OP include `auth_time` in the ID token when the authorization request includes `max_age`?
4. How must the client validate `auth_time`, and why must clock skew be considered?
5. How does `max_age=0` relate to `prompt=login`?
6. Why does refreshing an access token or extending a session cookie not refresh `auth_time`?
7. Does `auth_time` prove the user used MFA? Which additional claims need to be checked?
8. Design a recent-authentication policy for changing payment details.

When using OIDC for operations with varying risk levels, set appropriate recency limits using `max_age`, verify `auth_time` from a validated ID token, and keep authentication time distinct from token issuance time or application session creation time. If policy also demands a specific method or assurance level, check `acr`/`amr` as well; never infer authentication strength solely from how recently a login occurred.
