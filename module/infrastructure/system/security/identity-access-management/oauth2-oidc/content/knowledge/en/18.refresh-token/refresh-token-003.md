# Absolute TTL, Inactivity Lifetime, and Provider Policies

A refresh token allows a client to obtain a new access token without requiring the user to repeat the entire sign-in flow. Because a refresh token can maintain access longer than an access token, Authorization Servers typically apply dedicated lifecycle policies. Two key limits are **absolute TTL** (absolute lifetime) and **inactivity lifetime** (idle timeout). Absolute TTL bounds the total lifespan of a grant or refresh-token family; inactivity lifetime bounds how long a refresh token can go unused. A provider may enforce both, alongside rotation, usage count limits, sender constraints, and revocation conditions.

OAuth 2.0 does not mandate a uniform refresh token lifetime across all providers. RFC 6749 permits an Authorization Server to issue a refresh token and requires the client to protect it and bind it to the client; lifetimes, idle policies, rotation, and many operational conditions depend on Authorization Server policy. Consequently, clients must not infer that a refresh token is still valid solely from an access token's `expires_in` or because the token is still stored locally.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses for web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Refresh Tokens and the Access Token Lifecycle

Access tokens are typically short-lived and sent to a Resource Server to access APIs. When an access token expires, the client can use a refresh token at the token endpoint to request a new access token, provided the grant remains active and the Authorization Server still permits it.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Authorization Code + PKCE
    AS-->>C: Access token + Refresh token
    C->>API: API request with access token
    API-->>C: Success or token expired
    C->>AS: Refresh token grant
    AS->>AS: Check TTL, idle, rotation, client, and grant
    AS-->>C: New access token (+ new refresh token if rotated)
    C->>API: API request with new access token
```

Refresh tokens should only be sent to the Authorization Server, never to APIs. They are high-value credentials: anyone holding a refresh token can request new access tokens within the grant's scope until the token expires, is revoked, or no longer satisfies policy. Clients must store refresh tokens securely and never write them to logs, URLs, analytics, or send them to Resource Servers.

## 2. Absolute TTL (Absolute Lifetime)

Absolute TTL is the maximum lifespan measured from a provider-defined starting point, typically when the grant or refresh-token family is issued. Once this limit is reached, the refresh token is no longer accepted, even if the client used it recently.

Illustrative example: a provider sets an absolute lifetime of 30 days from when the user gives consent and the grant is created. The user refreshes the token every day, yet on day 30, the client must still perform a new authorization flow per policy. A successful refresh does not extend the absolute expiration deadline.

Characteristics:

- Limits the total duration a grant/refresh-token family can exist.
- Typically is not extended merely by using the token.
- Can apply per grant, session, token family, or provider-specific policy.
- Can force periodic user re-authentication/re-consent, reducing how long a stolen credential can maintain access.
- May vary by client, user type, risk level, device, or data classification.

Do not confuse a refresh token's absolute lifetime with an access token's `exp`. An access token might expire after a few minutes while the refresh token remains usable for many days; conversely, a refresh token can hit its absolute expiration even while a recently issued access token is still valid.

## 3. Inactivity Lifetime (Idle Timeout)

Inactivity lifetime is the maximum duration a refresh token or grant can go unused. If the client does not refresh within the idle window, the provider can reject the refresh token. Upon a successful refresh, the last-activity timestamp can be updated, sliding the idle window forward. Hence, this policy is sometimes called sliding expiration.

Example: a provider sets an inactivity lifetime of 7 days from the last refresh token usage. If the client refreshes successfully on day 6, the idle window can be recalculated from the new usage. If the client does not use the refresh token for 7 days, the next refresh attempt can fail and the user must sign in again.

Characteristics:

- Limits how long a token/grant is allowed to remain idle.
- Can be renewed when the refresh token is validly used.
- Helps clean up stale grants no longer used by clients.
- Useful for limiting the lifetime of permissions issued to devices or applications that have stopped running.
- Does not necessarily equal the idle timeout of a browser session or OP session.

An application should not send periodic refresh requests solely to keep a grant alive when there is no actual access need. Doing so defeats the purpose of an inactivity timeout, increases traffic, and can extend access beyond the user's expectations.

## 4. Combining Absolute Lifetime and Inactivity Lifetime

Providers can enforce both limits simultaneously. In that case, a refresh token remains accepted only if it has not exceeded the absolute lifetime, has not exceeded the inactivity lifetime, and still satisfies other conditions such as an active grant, valid client, intact consent, and unrevoked token state.

Example:

- Absolute lifetime: 30 days from grant creation.
- Inactivity lifetime: 7 days from the last successful refresh.
- Rotation: each successful refresh issues a new refresh token and invalidates the old one.

| Time | Activity | Idle Window | Absolute Deadline | Outcome |
|---|---|---|---|---|
| Day 0 | Grant created | Starts 7-day window | Day 30 | Initial refresh token issued. |
| Day 5 | Successful refresh | Reset from Day 5 | Still Day 30 | New token issued if rotation is enabled. |
| Day 11 | No refresh since Day 5 | Exceeded 7 days | Before Day 30 | Provider may reject due to idle expiry. |
| Day 12 | User signs in again, new grant | Restarts per new grant | New deadline | New tokens issued under new policy. |

In another scenario, the client refreshes regularly every few days. The idle window keeps resetting, yet the absolute deadline remains Day 30. After Day 30, the refresh token is no longer valid despite recent activity.

Conceptual condition:

```text
refresh_allowed =
    grant_is_active
    AND client_is_valid
    AND token_not_revoked
    AND now < absolute_deadline
    AND now < last_activity + inactivity_window
    AND provider_policy_allows_refresh
```

This is a conceptual model. Reference timestamps, how last activity is updated, and whether checks apply per token or per token family are determined by the provider.

## 5. Sliding Expiration Does Not Mean Infinite Token Life

A common misconception is that every successful refresh pushes all deadlines forward. That only applies to the inactivity window if the provider designs it that way. Absolute lifetime can still remain fixed.

| Policy | Extended on Refresh? | Remaining Limit |
|---|---|---|
| Absolute lifetime | Usually no | Fixed expiration timestamp from original issuance. |
| Inactivity lifetime | Potentially, if provider updates last activity | Idle period must not exceed the idle window. |
| Access token lifetime | Each newly issued token has a new `exp` | Old access token still expires at its own `exp`. |
| OP session lifetime | Per OP session policy | Not automatically aligned with refresh-token lifetime. |
| RP session lifetime | Per RP application | Not automatically extended or ended alongside the refresh token. |

If a provider only publishes a single refresh-token lifetime value without specifying whether it is absolute or inactivity-based, clients and administrators must consult specific documentation or configurations. Never interpret a single number as both limits.

## 6. Provider Policies Can Vary

OAuth 2.0 does not define a universal protocol field for clients to inspect both absolute lifetime and inactivity lifetime across all refresh tokens. RFC 6749 specifies that the token endpoint returns `expires_in` for the access token if issued; this field does not inherently describe the refresh token's lifetime. Refresh tokens may be opaque, so clients must not decode the token string to guess an expiration date.

Providers may expose policy details through:

- Client registration configuration or application settings.
- Tenant, organization, user session, or risk policies.
- Provider-specific metadata or API documentation.
- Provider-specific extension fields in token endpoint responses, if published.
- Administration portals and audit logs.
- Token introspection or dedicated admin APIs, if supported; introspection does not guarantee returning all lifetime deadlines.

Common variations:

| Aspect | Provider Variations Supported |
|---|---|
| Absolute lifetime | Per grant, refresh token, token family, client, tenant, or user group. |
| Inactivity lifetime | Measured from last successful refresh, last token use, or other defined activity. |
| Rotation | Always enabled, optional, or mandatory only for public clients. |
| Reuse detection | Revokes old token, entire token family, or only logs an event depending on policy. |
| Concurrent refresh | Allows a short grace period, rejects concurrent refreshes, or applies custom rules. |
| Revocation | Revokes single token, grant, family, or all user sessions. |
| User/session events | Revokes on password change, account lock, consent withdrawal, or risk signals. |

Clients should store provider configurations per environment and test actual behavior. Do not rely on one provider's defaults when integrating with another.

## 7. Refresh Token Rotation and Token Families

With rotation, each successful refresh causes the Authorization Server to issue a new refresh token and invalidate the token just used. The client must replace the old token with the new one atomically to avoid continuing to send an invalidated token.

A token family is a chain of consecutive tokens generated from the same grant or authorization session. The provider can track this relationship to detect reuse of a previously replaced refresh token.

Example:

```text
RT-1 --refresh--> RT-2 --refresh--> RT-3
  |                  |
  +-- revoked        +-- revoked
```

If an attacker obtains `RT-1` and tries to use it again after the client has rotated to `RT-2`, the provider can detect reuse. Some providers will revoke the entire token family because they cannot tell which party holds the legitimate token. This protects against replay but may force the client to sign in again.

The client must:

- Persist the new refresh token before allowing subsequent requests to use it.
- Avoid two concurrent refresh flows on the same token if the provider does not support concurrency.
- Use a lock or single-flight mechanism scoped to the session to coalesce refresh requests.
- If a refresh response is lost due to a network error, do not blindly resend the old token indefinitely; handle it per the provider's grace/reuse policy.
- Never log old or new tokens when handling rotation errors.

## 8. Combining TTLs with Rotation and Reuse Detection

Absolute lifetime, inactivity lifetime, and rotation address different risks:

- Absolute lifetime caps the total lifespan of granted permissions.
- Inactivity lifetime cleans up grants that are no longer used.
- Rotation reduces the value of a used token and helps detect replay.
- Reuse detection identifies when an old token reappears after being replaced.
- Revocation allows invalidating tokens/grants on user or administrator request, or during an incident.

No single mechanism completely replaces the others. For instance, rotation does not stop a token from being used before the next legitimate refresh; absolute lifetime does not detect copied tokens; inactivity lifetime does not stop an attacker from using a token regularly to keep it active.

## 9. When a Refresh Fails

When the token endpoint rejects a refresh request, the client must distinguish credential/grant errors from transient errors.

| Error or Scenario | Possible Meaning | Appropriate Behavior |
|---|---|---|
| `invalid_grant` | Refresh token expired, revoked, already used, mismatched client/grant, or otherwise invalid | Stop retrying with that token; clear local credentials per policy and request a new authorization when needed. |
| `invalid_client` | Client authentication failed or client registration is invalid | Stop refreshing, handle configuration/credential error; do not repeat requests indefinitely. |
| `unauthorized_client` | Client is not permitted to use that grant or endpoint | Check registration and provider policy. |
| `temporarily_unavailable` or network error | Provider or network temporarily experiencing issues | Bounded retry with exponential backoff and jitter; do not delete valid tokens merely for transient errors. |
| `access_denied` or policy-specific error | User/organization policy denies continuation | Stop refreshing and require handling per user/admin state. |

Not all providers return the same error code for absolute expiry and idle expiry. Clients should not try to distinguish detailed causes if the provider does not publish them; behaviorally, when a refresh token is no longer accepted, a new authorization must be performed per policy.

## 10. Provider-Agnostic Client Design

A client integrating with multiple Authorization Servers should separate standard concepts from provider extensions:

1. Store `access_token`, `refresh_token`, `expires_in`/access token expiration timestamp, and necessary client metadata.
2. Do not assume fields like `refresh_token_expires_in` or `refresh_token_exp` exist; only use them if the provider explicitly documents those extensions.
3. Document absolute/idle/rotation policies in verified operational configurations rather than inferring them from token names.
4. Handle `invalid_grant` with the same safe rule regardless of whether the token expired due to absolute TTL, idle TTL, or revocation.
5. Do not auto-renew permissions via continuous background refreshes if the user is not using the application.
6. Provide a clear path for users to sign in again when a grant expires.
7. Test token rotation, mid-refresh network failures, concurrent refreshes, and reuse detection against each provider.
8. Monitor provider policy changes, as limits may differ across development, staging, and production environments.

### Do Not Infer Lifetimes from JWTs

Some access tokens are JWTs containing an `exp` claim. Refresh tokens are typically opaque, yet even if a refresh token resembles a JWT, the client should not treat self-decoded payloads as the authoritative policy source. Only the Authorization Server has authority to accept or reject a refresh token. Clients must not extend lifetimes by adjusting clocks, fabricating `exp`, or trusting unverified claims outside the provider contract.

## 11. Managing Lifetimes by Application Type

| Client Type | Refresh Token Storage | Behavior on Idle/Absolute Expiry |
|---|---|---|
| Web backend/BFF | Server-side session store or access-controlled secret store | When refresh fails due to grant expiry, end/mark session for re-login; never let the browser read refresh tokens directly. |
| Browser-based SPA | Minimize long-term storage; consider BFF; apply rotation/sender constraints as supported | When the token expires, perform an interactive authorization flow; do not store tokens indefinitely in local storage. |
| Mobile native | OS secure storage; protect based on device trust level | On idle/absolute expiry, require sign-in again; delete tokens on logout or device unlink. |
| CLI | OS credential store or secret store; avoid plaintext config files | On expiry, restart Device Flow or an appropriate sign-in flow; do not ask users to re-enter workload secrets. |
| Machine-to-machine | Secret manager, HSM/KMS, or workload identity; typically no refresh token needed with Client Credentials | Obtain new access tokens via client authentication; apply workload credential rotation/expiry. |

The Client Credentials Grant per RFC 6749 does not use refresh tokens in token responses. Workloads typically re-authenticate with the Authorization Server to get a new access token. Do not mechanically apply user-delegated refresh token policies to machine-to-machine workloads.

## 12. Revocation Policies and Account Events

A refresh token can lose validity before hitting its TTL if the grant is revoked or security conditions change. Depending on the provider, events that can trigger revocation include:

- User revokes consent or disconnects the application.
- Administrator revokes an app/user grant.
- Account is locked, deleted, or flagged for risk.
- Password or authentication method changes and policy requires session termination.
- Device is lost or removed from trusted devices.
- Client registration is disabled or client credentials are revoked.
- Refresh token reuse is detected.
- Provider changes risk policy or requires re-authentication.

Not every provider revokes all refresh tokens when a password changes or when a user logs out of one application. Read actual provider policies and do not assume local logout automatically revokes grants at the OP. When an application provides a disconnect feature, call the revocation endpoint per RFC 7009 if supported by the provider, then delete local tokens and end the RP session.

## 13. Administrator Decision Table

| Policy Question | Choice to Determine | Impact |
|---|---|---|
| Maximum grant lifetime? | Absolute lifetime per client/tenant/risk | Forces re-authorization after a fixed deadline. |
| Maximum grant inactivity? | Inactivity lifetime | Cleans up unused grants. |
| Does refresh issue a new token? | Rotation enabled/disabled and grace period | Affects concurrency handling and token reuse. |
| What happens if an old token is reused? | Reuse detection and revocation scope | Can revoke entire token family and force re-login. |
| Which events revoke a grant? | Logout, consent withdrawal, account disable, risk event, credential compromise | Determines response severity and user expectations. |
| Where does the client store tokens? | BFF, secure OS storage, secret manager | Determines blast radius if a device/server is compromised. |
| What does the user see on expiry? | Re-authentication, re-consent, or admin notice | Prevents refresh loops and unclear UX errors. |

Policies should be based on data type, sensitivity, task duration, device risk, and user support capacity. Overly long TTLs increase how long a stolen credential can maintain access; overly short TTLs cause frequent re-logins and increase help desk load. Balance security and usability with operational data rather than picking one default number for every application.

## 14. Testing Matrix

| Test Case | Expected Result |
|---|---|
| Refresh before absolute deadline and within idle window | Provider accepts if grant, client, and token remain valid. |
| Refresh after absolute deadline | Rejected; client initiates new authorization per policy. |
| Refresh after idle window | Rejected if provider enforces inactivity expiry. |
| Frequent refreshes reaching absolute deadline | Still rejected; sliding idle does not bypass absolute TTL. |
| Successful refresh with rotation | Client saves new refresh token and stops using old token. |
| Old token reused after rotation | Provider enforces reuse policy; client handles re-authentication if family is revoked. |
| Two concurrent refresh requests | Does not lose new refresh token; client synchronizes or handles provider grace policy. |
| Refresh response lost in transit | Client does not blindly retry old token; handles per rotation/reuse policy. |
| `invalid_grant` | Stop using refresh token; no infinite retries; require new authorization when needed. |
| Transient network error | Bounded retry with backoff/jitter; do not delete valid tokens solely for network errors. |
| User revokes consent | Grant/token handled per provider policy; app clears local state accordingly. |
| Provider omits refresh expiry field | Client does not infer it from access token `expires_in` or decode opaque tokens. |
| Client Credentials grant | Do not expect refresh tokens; workload re-authenticates to get new access tokens. |

## 15. Summary Takeaways

Absolute lifetime limits the total lifespan of a grant/refresh-token family and is typically not extended by refreshes. Inactivity lifetime limits periods of non-use; a successful refresh can renew the idle window. When a provider enforces both, a token is accepted only if it has exceeded neither the absolute deadline nor the idle deadline and still satisfies grant, client, consent, rotation, and revocation conditions. Rotation issues a new refresh token, while reuse detection can revoke a token family when an old token is reused. OAuth 2.0 does not define a uniform refresh token lifetime or universal expiry field across all providers; `expires_in` typically describes the access token. Clients must rely on provider documentation/configuration, never decode tokens to guess TTLs, avoid background refreshes solely to keep grants alive, and handle `invalid_grant` by stopping use of the old token and requesting new authorization when needed. Client Credentials does not issue refresh tokens per RFC 6749.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 1.5 Refresh Token and Section 6 Refreshing an Access Token.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, refresh token protection, rotation, and sender-constrained tokens.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 6819 — *OAuth 2.0 Threat Model and Security Considerations*.
