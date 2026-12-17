# Validating `exp`, `iat`, and Time Constraints

An ID token in OpenID Connect (OIDC) is proof of authentication issued by an OpenID Provider (OP) to a client. When validating an ID token, the client must verify the signature and claims per OIDC, where time claims determine whether the token has expired, when it was issued, and whether it satisfies authentication freshness requirements.

Three concepts need to be distinguished:

- `exp` — the time at which the token expires. The client must not accept an ID token after this time, optionally allowing a small clock skew tolerance per policy.
- `iat` — the time at which the token was issued. This claim indicates the age of the token; it is not when the user signed in, nor does it by itself determine whether the token is still valid.
- `auth_time` — the time at which the OP authenticated the user. When an application requests recent authentication via `max_age`, the client must check this claim to determine whether the authentication is fresh enough.

JWT also defines `nbf` (not before). If this claim is present in an ID token, the client must ensure the token is not used prior to the permitted time. All of these time values typically use the NumericDate format: seconds since the Unix epoch at 00:00:00 UTC on January 1, 1970. Do not confuse seconds with milliseconds or interpret them in a local time zone.

## Meaning and Validation Rules for Each Claim

| Claim | Meaning | How Time Is Checked |
|---|---|---|
| `exp` | Expiration time of the ID token | Current time must be before `exp`, optionally adding a small configured clock skew leeway |
| `iat` | Time when the OP issued the ID token | Validate format and ensure it is not too far in the future; apply token age policy if required by the system |
| `nbf` | Time when the token begins to be valid, if present | Current time must be at or after `nbf`, accounting for a small leeway if allowed by policy |
| `auth_time` | Time when the OP authenticated the user | When `max_age` is requested, verify the latest authentication meets the authentication age limit |
| `max_age` | Request parameter limiting elapsed time since user authentication | Client compares against `auth_time` in the ID token; this is a request parameter, not a token claim |

OIDC requires ID tokens to include `iat` and `exp`. `nbf` is an optional JWT time claim; do not assume every ID token contains it. `auth_time` must be returned when the request includes `max_age` per OIDC rules. The client must check claim presence according to the request context and active profile.

## Checking `exp`: Is the Token Still Within Its Validity Window?

`exp` indicates when the ID token ceases to be valid. The client accepts the token only if the current time is before `exp`, after applying a small clock skew leeway if necessary. If the token has expired, a valid signature does not make the token valid again.

Example ID token:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "web-client",
  "iat": 1796400000,
  "exp": 1796403600
}
```

The numbers above only illustrate NumericDate. If the current time is past `exp`, the client must reject the ID token. Never extend a token's validity by modifying its payload, increasing `exp`, or relying solely on the fact that the user still has an active application session.

Leeway (clock skew tolerance) handles minor drift between the client and OP clocks. For instance, if the system permits up to 60 seconds of drift, validation may accept a token within a very brief window around the expiration boundary per agreed policy. Leeway is not a way to arbitrarily extend token lifetimes. Too large a value increases the window during which expired tokens remain accepted and can widen replay opportunities.

## Checking `iat`: When Was the Token Issued?

`iat` is the time when the OP issued the ID token. This claim helps the client gauge whether a token is fresh or old and detect certain time-skew anomalies. `iat` must be a valid NumericDate. If `iat` lies in the future beyond the allowed clock skew leeway, the client should reject the token because the issuance time is unreasonable.

However, `iat` does not mean the moment the user just entered a password or completed MFA. The OP can issue a new ID token for a previously authenticated login session. For example, when using a refresh token, the OP may issue a new ID token with a newer `iat` while `auth_time` still reflects the original user authentication. Therefore, do not use `iat` in place of `auth_time` when checking authentication freshness.

OIDC does not impose a universal maximum age threshold for all ID tokens based solely on `iat`. An application may enforce its own policy, such as requiring a recently issued token for certain sensitive operations. If enforced, that threshold must be explicitly defined, consistent with token lifecycles, and not confused with the mandatory `exp` rule.

Example:

```text
iat = 12:00:00 UTC
exp = 13:00:00 UTC
now = 12:45:00 UTC
```

The token was issued 45 minutes ago and has not expired. `iat` determines token age; `exp` defines the expiration boundary. If a policy requires tokens issued within 10 minutes, the application may reject it under that additional policy even though `exp` is still valid. That is an application policy, not a default OIDC age limit.

## Checking `nbf` When Present

`nbf` means the token must not be accepted before the specified time. If an ID token includes this claim, the client must verify that the current time has reached or passed `nbf`, accounting for a small configured leeway if permitted. A token can have a valid signature and not yet be expired while still not having reached its effective start time.

Example:

```json
{
  "iat": 1796400000,
  "nbf": 1796400300,
  "exp": 1796403600
}
```

If the current time is earlier than `nbf` beyond the allowed leeway, the client must reject the token. If the OP does not emit `nbf`, the client does not invent a substitute value; only check this claim when it is present and applicable under the profile.

## `max_age` and `auth_time`: Is the Authentication Recent Enough?

Certain operations require recent authentication, such as changing an email address, adding an authentication factor, viewing sensitive data, or confirming a high-value transaction. The client can send the `max_age` parameter in the authorization request to require the OP to ensure the user's authentication is no older than the specified duration.

Example:

```text
GET /authorize?
    response_type=code&
    client_id=account-app&
    scope=openid%20profile&
    max_age=300&
    state=<random-state>&
    nonce=<random-nonce>
```

`max_age=300` requires the user authentication to be no older than 300 seconds per OIDC rules. When the request includes `max_age`, the ID token must contain `auth_time`. The client compares the current time against `auth_time` and ensures the authentication age does not exceed `max_age`, accounting for clock skew per policy. If the authentication is too old, the client must require re-authentication or deny the sensitive operation.

`auth_time` differs from `iat`:

| Scenario | `iat` | `auth_time` |
|---|---|---|
| User just logged in | Near the time the OP issued the token | Near the time the OP authenticated the user |
| OP issues a new ID token from a refresh token | Newer | May still be the original authentication timestamp |
| Application requires authentication within the last 5 minutes | Insufficient to conclude | Use `auth_time` to check against `max_age` |

Receiving a new ID token must not be treated as proof that the user just re-authenticated. If a security requirement demands recent authentication, `auth_time` and authentication level requirements such as `acr`/`amr` must be checked when required by policy.

## Clock Skew and Time Synchronization

Clock skew is the time offset between clocks on different components. If the client's clock runs slow, a token already expired according to the OP's clock may be accepted longer by the client. If the client's clock runs fast, valid tokens may be rejected prematurely. Distributed systems must synchronize time and apply leeway consistently.

Principles to apply:

- Synchronize server clocks and capable devices using a trusted time source, such as managed NTP.
- Use UTC and NumericDate in seconds; convert units explicitly at system boundaries.
- Configure a small, consistent leeway across components aligned with measured clock drift.
- Do not increase leeway to large values just to mask clock errors; fix the underlying time synchronization issue.
- Log validation failures with sufficient diagnostic detail without logging full ID tokens or sensitive personal data.
- Alert when clock drift exceeds thresholds or when tokens are repeatedly rejected due to time errors.

## Time Validation Flow Within ID Token Verification

Clients should validate ID tokens in an order appropriate for a vetted OIDC library. Time checks are one part of the complete flow and cannot replace signature, issuer, or audience verification.

1. Receive the ID token from the token response or authorization response per the configured flow.
2. Verify the signature using the issuer's trusted key; if the token is encrypted, perform decryption per OIDC configuration before checking claims.
3. Verify `iss`, `aud`, and `azp` when applicable, ensuring the token was issued by a trusted OP and meant for this client.
4. Check `exp`: current time must be before expiration, applying the configured small leeway.
5. Check `iat`: valid NumericDate and not too far in the future; apply any separate token age policy if configured.
6. If `nbf` is present, ensure current time has reached the effective time.
7. If the request included `max_age`, verify `auth_time` is present and authentication age does not exceed the limit.
8. Verify `nonce` if sent in the OIDC request, along with other claims and flow constraints.
9. Only after all checks succeed should the ID token be used as proof of authentication to create or update the application session.

```mermaid
flowchart TD
    A[Receive ID token] --> B[Verify signature and issuer]
    B --> C[Check audience and azp]
    C --> D[Check exp]
    D --> E[Check iat and nbf if present]
    E --> F{Request had max_age?}
    F -- Yes --> G[Check auth_time]
    F -- No --> H[Check nonce and OIDC constraints]
    G --> H
    H --> I{All checks pass?}
    I -- Yes --> J[Accept authentication result]
    I -- No --> K[Reject ID token]
```

## Example: Token with Valid Signature but Invalid Time Claims

A web application receives an ID token with a valid signature and an `aud` matching its client ID. However, the current time is 2 minutes past `exp`. If the configured leeway is 30 seconds, the token must be rejected. A valid signature only proves the token was signed by the corresponding key; it does not prove the token is still within its validity window.

In another case, a token has `exp` in the future, yet `iat` is 10 minutes ahead of the current time. This value far exceeds allowed clock skew and indicates implausible timing data; the client should reject it rather than accepting the token simply because it has not expired.

In another scenario, the application requests `max_age=300`, and the OP returns a new ID token with a current `iat` but `auth_time` from 2 hours ago. A new token was issued, yet the user's authentication does not satisfy the recency requirement. The client must require the user to re-authenticate before performing the sensitive action.

## Common Implementation Mistakes

- Ignoring `exp` because the ID token signature is valid.
- Comparing `exp` or `iat` in milliseconds when NumericDate is expressed in seconds.
- Accepting `iat` in the future without bounding clock skew.
- Using `iat` instead of `auth_time` to determine whether the user just authenticated.
- Assuming OIDC mandates a universal maximum token age from `iat`; in practice, applications must distinguish custom policies from protocol mandates.
- Using an overly generous leeway that allows expired tokens to be accepted for long periods.
- Failing to check `nbf` when the token includes this claim.
- Sending `max_age` without checking `auth_time` in the ID token.
- Modifying time claims or extending `exp` to work around clock errors.
- Checking only time claims while skipping signature, issuer, audience, nonce, and other OIDC constraints.

## Self-Check

1. How do `exp` and `iat` differ? Why is a valid signature insufficient to accept an expired token?
2. Which unit does NumericDate use, and what should you watch out for when converting to time inside an application?
3. When an ID token contains `nbf`, what must the client verify?
4. Why does a fresh `iat` not prove that the user just logged in?
5. When sending `max_age=300`, which claim must the client check, and how should it respond if the authentication is too old?
6. What does clock skew leeway help with, and why should it not be set too large?

Learners have mastered this lesson when they can accurately explain the meaning of `exp`, `iat`, `nbf`, and `auth_time`, perform time comparisons in NumericDate/UTC with small leeway, and distinguish token age from user authentication recency.
