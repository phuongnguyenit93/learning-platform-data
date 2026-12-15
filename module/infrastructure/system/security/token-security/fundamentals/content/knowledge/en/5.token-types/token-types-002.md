# Refresh tokens and the purpose of exchanging for access tokens

## Learning objectives

After this lesson, you will be able to:

- Explain that a **refresh token** is used to request new access tokens, and why a refresh token is not proof for accessing business APIs.
- Distinguish the lifetime of an **access token**, the lifetime/usage conditions of a **refresh token**, and the state of a login session or authorization grant.
- Describe the OAuth 2.0 flow with **`grant_type=refresh_token`**, including checks at the Authorization Server, issuing new tokens, and error handling.
- Explain how **refresh token rotation**, sender-constrained tokens, revocation, and time limits reduce risk when a token is exposed.
- Propose storage strategies, refresh request synchronization, and handling for logout, permission changes, expired tokens, or token reuse.

## 1. Two token types, two different jobs

An OAuth 2.0 system typically has three components:

- **Client**: the web, mobile, or backend application that wants to call an API.
- **Authorization Server (AS)**: the server that issues tokens after checking authorization.
- **Resource Server (RS)**: the API protecting data, validating access tokens and enforcing authorization for each request.

An **access token** is the credential that a client presents to a Resource Server to be considered for access. This token is tied to permission boundaries (scope), intended recipients (audience), validity conditions, and may be bound to a subject. An access token can be a **JWT** or an **opaque token**; these are two different representation formats and do not determine the token's purpose.

A **refresh token** is the credential that a client presents **to the Authorization Server, at the token endpoint**, to request a new access token within a still-valid authorization scope. Refresh tokens should normally not be sent to Resource Servers. It is not a "longer-lived access token," because it has a **different recipient, different purpose, and different processing rules**.

| Criterion | Access token | Refresh token |
| --- | --- | --- |
| What is it used for? | Calling APIs within the granted scope. | Requesting a new access token when policy permits. |
| Recipient | Resource Server, e.g., Orders API. | Authorization Server, typically the token endpoint. |
| Lifecycle duration | Typically relatively short to reduce the abuse window. | May live longer, but subject to limits, revocation, and session policies. |
| Key validations | Issuer, audience, signature/status, time, scope, and resource permissions. | Refresh token status, bound client, expiration, rotation, authorization grant, and renewal policy. |
| When stolen | Can be used to call APIs until rejected or expired. | Can be used to obtain additional access tokens, thus requiring special protection and abuse detection. |
| Usable for business APIs? | Yes, if the token type, audience, scope, and permissions match. | **No**: business APIs must not accept refresh tokens as Bearer access tokens. |

> Key idea: **An access token lets you attempt an API request; a refresh token lets you attempt to renew the ability to call APIs.** Neither creates permanent permissions.

## 2. Why not issue forever-lived access tokens?

Suppose a sales system issues a 15-minute access token to an employee. If the token is copied, an attacker can attempt to send that token to the API for as long as the token remains accepted. If an access token lives for months, the abuse window could also last for months unless a sufficiently effective revocation mechanism is in place.

**Short-lived access tokens** narrow the time during which a copied token can be exploited. However, forcing the user to enter their password every 15 minutes would constantly interrupt the login experience. Refresh tokens allow the client to request a new access token without requiring the user to repeat the full interactive flow upon every expiration.

Example lifecycle:

| Time | Event | Conclusion |
| --- | --- | --- |
| 10:00 | AS issues an access token valid for 15 minutes and a refresh token per policy. | Client can call the API using the access token. |
| 10:14 | Client nears access token expiration and requests a refresh. | Client contacts the AS, not the Orders API, to exchange tokens. |
| 10:14 | AS checks the refresh token, client, and authorization status. | If eligible, the AS issues a new access token. |
| 10:15 | Old access token reaches expiration. | Resource Server must reject the old token after expiration. |
| 11:00 | Administrator revokes the session or authorization grant. | AS can deny subsequent refreshes; old access tokens in circulation need separate revocation/permission-check policies. |

These timestamps and durations are **illustrative examples only**, not mandatory OAuth defaults.

**Refreshing does not mean re-logging in.** A successful token exchange proves the client met the AS's token-exchange conditions; it **does not prove the user just entered a password, completed MFA, or still has permissions on every resource**. High-risk operations may require re-authentication (step-up/re-authentication) under a separate policy.

## 3. How does the refresh token flow work?

In an appropriate flow, the client has already received an access token and a refresh token from the Authorization Server. When a new access token is needed, the client sends the refresh token to the **token endpoint** over a TLS-protected connection.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server

    U->>C: Sign in and consent to permissions via appropriate flow
    C->>AS: Authorization Code + client/PKCE verification per flow
    AS-->>C: Access token + refresh token (if issued)
    C->>API: GET /orders + access token
    API-->>C: Permitted data
    Note over C: Access token nearing expiration
    C->>AS: POST /token, grant_type=refresh_token
    AS->>AS: Verify refresh token, client, expiration, policy
    AS-->>C: New access token (+ new refresh token if rotated)
    C->>API: GET /orders + new access token
    API-->>C: Data or rejection per current permissions
~~~

The flow above depicts an application using Authorization Code. **Whether a refresh token is issued depends on the grant type, client type, and AS policy.** OAuth does not guarantee that every access token issuance includes a refresh token. For instance, the **client credentials** flow can typically request a new access token directly using the client's own authentication credentials without needing a refresh token.

If the access token has expired, the client can attempt a refresh. If the refresh token is also expired or revoked, the client must re-initiate the appropriate authorization/authentication flow with the user or policy, rather than infinitely looping token exchange requests.

## 4. Requests and responses at the token endpoint

Per OAuth 2.0 (RFC 6749, section 6), a refresh request uses **`grant_type=refresh_token`** and the **`refresh_token`** value. The following HTTP example uses dummy data and contains no real credentials:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_REFRESH_TOKEN
~~~

In practice, **confidential clients must authenticate with the AS using their registered method**, such as an appropriate client authentication mechanism. **Public clients** cannot rely on a client secret embedded in the app to prove identity; the AS must protect refresh tokens with an appropriate mechanism such as rotation or sender-constraining per the applicable security profile. The example request above only illustrates the two core parameters and does not show full client authentication/binding of specific implementations.

On success, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "EXAMPLE_NEW_REFRESH_TOKEN",
  "scope": "orders:read"
}
~~~

Points to understand:

- **`access_token`** is the new token for the client to send to the target API.
- **`token_type`** indicates how to use it, e.g., Bearer; in systems using sender-constrained tokens, the proper token type and proof mechanism per profile must be applied.
- **`expires_in`** indicates the number of seconds the access token remains valid from issuance/response per protocol definition. The number 900 is illustrative only.
- A new **`refresh_token`** may be returned, commonly seen with rotation. If present, the client must replace the old token per AS rules; **it must not continue using the old version in parallel**.
- **`scope`**, if returned, indicates the associated scope; **it must not be assumed that the refresh expanded permissions**. The scope requested during refresh (if any) cannot include permissions beyond what was originally granted, and the AS may narrow the scope.
- Responses containing tokens must be treated as sensitive data: **do not publicly cache, do not log raw strings**.

Not every AS issues access tokens in the same format. Clients should not parse a JWT and trust every field to decide permissions; the Resource Server is the component that must verify the access token per the issuer and audience contract.

### When the token endpoint rejects a refresh

A token exchange request may fail because the refresh token has expired, was revoked, belongs to a different client, was already used under single-use rotation, or no longer belongs to a valid authorization grant. A common error is:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

This is an illustrative response. The AS may return other errors, such as **`invalid_client`** for client authentication failures per the applicable HTTP mechanism and profile.

Upon an **`invalid_grant`** error indicating the refresh token is no longer usable, the client must **stop using that refresh token**, delete or invalidate the related data client-side, and restart the authentication/authorization process when needed. For transient network errors, a bounded retry policy is needed; avoid sending multiple concurrent requests using the same refresh token if the AS uses single-use rotation.

## 5. Time boundaries that must be distinguished

A token design must separate at least three states:

**Access token lifetime.** For example, a JWT has an **`exp`** claim; an opaque token has state/TTL managed by the AS. Access token expiration only states that **this token is no longer accepted**; it does not automatically mean the user is logged out of all systems.

**Refresh token lifetime.** Refresh tokens may have an absolute expiration, an inactivity timeout, a lifecycle tied to a session or authorization grant state, and can be revoked early. It does not guarantee tokens can be exchanged forever.

**Login session and authorization grant.** User session, consent, enterprise policy, account status, and re-authentication requirements can have their own lifecycles. An existing refresh token on the client is insufficient if the AS has terminated the session or refused new issuance per policy.

~~~text
Access token:     |------ short validity ------|
Refresh token:    |---------- can request new tokens, if AS accepts ----------|
User session:     |------ session policy / re-authentication requirement ------|

Intervals may not overlap and can be terminated early.
~~~

For example, a user was issued a refresh token, but their account is locked due to a security incident. When the token endpoint receives a refresh request, the AS must enforce the account lock policy rather than only checking that the refresh token has not reached expiration.

On the other hand, **revoking a refresh token does not automatically expire all issued access tokens immediately** in systems using offline JWT verification. If immediate access blocking is required, the Resource Server needs to check current permission status, a revocation list, introspection, or an appropriate synchronization mechanism.

## 6. Refresh token rotation: replacing the renewal key on each exchange

With **refresh token rotation**, the AS issues a new refresh token upon a successful exchange and invalidates the old refresh token. In a simplified model:

~~~text
Initial issuance:      AT-1, RT-1
Valid use of RT-1:     AT-2, RT-2      => RT-1 is invalidated
Valid use of RT-2:     AT-3, RT-3      => RT-2 is invalidated
Reuse of RT-1/RT-2:    Rejected and may trigger suspected token compromise handling
~~~

**AT** is access token, **RT** is refresh token. The strings above are illustrative labels only.

~~~mermaid
flowchart TD
    A["Client sends current RT"] --> B{"AS checks status and bindings"}
    B -->|Valid| C["Issue new AT and new RT"]
    C --> D["Invalidate used RT; record token family relationship"]
    D --> E["Client replaces stored RT with new RT"]
    B -->|Old RT reused or invalid| F["Reject refresh"]
    F --> G["Analyze reuse, apply session/family revocation policy"]
~~~

Some implementations track a **token family** (a chain of tokens inherited from the same session/authorization grant). If abnormal reuse of an old token is detected, the AS can invalidate the entire branch or family to reduce the chance of an attacker retaining the newest refresh token.

The tricky part is that the AS cannot always distinguish a legitimate user from an attacker solely from old token reuse. For example, the user's device received the new token response, but the connection dropped before saving the new RT; the client might accidentally resend the old RT. **Reuse detection** policies must consider flow characteristics, race handling, and sensitivity, without labeling every reuse occurrence as definitive proof of compromise.

### How does rotation differ from extending access token lifetime?

When the AS exchanges RT-1 for RT-2, invalidating RT-1 **does not inherently invalidate AT-1 immediately**. Access tokens have their own expiration and revocation mechanisms. Rotation primarily protects the **ability to continue obtaining access tokens**, rather than automatically erasing the usability of already-issued access tokens.

### Is rotation enough to prevent theft?

Rotation can **detect conflicting usage** of an old token, but it does not completely prevent an attacker from using a stolen RT before the legitimate client does. If the attacker holds the newest token and runs ahead, the legitimate user may encounter an error on the next refresh. Therefore, it must be combined with storage protection, TTL, revocation on risk, and anomaly monitoring.

## 7. Sender-constrained refresh tokens: limiting who can use a copy

A **bearer** refresh token can be used by whoever holds a copy if other conditions are met. **Sender-constraining** mechanisms bind token usage to proof of possession of a client key or certificate.

Two common examples in appropriate contexts:

- **DPoP** (RFC 9449): the client sends a proof signed with a private key, bound to the request; the AS verifies the proof and binds the token. The proof must be verified according to the protocol's properties, timing, and anti-replay rules.
- **mTLS** (RFC 8705): the token can be bound to a client certificate and is only accepted when the client proves possession of the associated key.

These approaches make a copied refresh token **harder to use** if the attacker lacks the corresponding key. They do not eliminate risk on a compromised device, where an attacker can interact with the key or client environment.

According to **OAuth 2.0 Security Best Current Practice (RFC 9700)**, refresh tokens issued to **public clients** must be protected by **rotation or sender-constraining** to detect/limit abuse. Specific configurations depend on the profile and application type; avoid assuming that a client secret embedded in a SPA/mobile app is an actual secret.

## 8. Storing refresh tokens by client type

Refresh tokens can obtain new access tokens, so where they are stored is part of the security model, not merely a developer convenience choice.

| Environment | Appropriate design direction | Risks to address |
| --- | --- | --- |
| **Backend/confidential client** | Store server-side in a secret store or protected data zone with restricted access and appropriate encryption; use client authentication. | Log leaks, backups, databases, client secret exposure, excessive internal access. |
| **Web with intermediary backend (BFF)** | Let the backend manage tokens; the browser holds a securely configured session cookie. | Requires appropriate **`HttpOnly`**, **`Secure`**, **`SameSite`** cookies, CSRF and XSS protection; protect the session store. |
| **Pure browser-based SPA** | Consider limiting issuance/storage of long-lived refresh tokens; if issued, apply protections per BCP and AS policy. | XSS can read tokens if JavaScript has access, even in `localStorage`; refresh token rotation does not inherently eliminate XSS. |
| **Mobile/native app** | Use OS secure storage such as Keychain or Keystore when appropriate; avoid unprotected logs and backups. | Compromised devices, backup leaks, copying tokens across devices, key management. |
| **CLI/desktop app** | Use the OS credential store when possible; restrict file read permissions and delete on logout. | Config files, shell history, crash dumps, or logs containing tokens. |

Do not place refresh tokens in **URL query strings**, error reports, analytics data, or application logs. Send them only to the proper token endpoint over TLS. If using cookies, **`HttpOnly`** prevents JavaScript from directly reading the cookie, but does not block malicious requests sent by the browser; CSRF, XSS, and proper cookie configuration are still required.

Whether to keep refresh tokens in memory only until the tab closes or persist them longer is a policy decision. Device persistence duration must align with logout, re-login requirements, and the application's risk level.

## 9. Synchronizing refreshes when multiple API requests expire together

A common bug in web apps: five API requests receive **401 Unauthorized** almost simultaneously, so all five call the token endpoint with the **same refresh token**. If the AS uses rotation, the first request may succeed and invalidate the old RT, causing the remaining requests to be treated as reuse.

A client should use a **single-flight** mechanism: at any point in time, a session has only **one** refresh request in flight; other requests wait for the result and share the new access token.

Pseudocode:

~~~text
function getValidAccessToken():
    if cachedAccessToken is usableWithSafetyMargin:
        return cachedAccessToken

    if refreshPromise exists:
        return await refreshPromise

    refreshPromise = refreshAtAuthorizationServer(
        currentRefreshToken,
        requiredClientBindingOrAuthentication
    )

    try:
        response = await refreshPromise
        atomicallyStoreTokens(
            response.accessToken,
            response.refreshTokenIfProvided
        )
        return response.accessToken
    finally:
        refreshPromise = null
~~~

**`atomicallyStoreTokens`** here means: when the AS issues a new RT, the application must avoid a state where the **new AT is saved with the old RT** due to a partial update. Across multiple tabs, processes, or backend instances, single-flight within a single process may not suffice; locking/synchronization appropriate to the token's usage scope is needed.

### Should you refresh after every 401 error?

You should only attempt a refresh when there is reason to believe **the access token is expired/time-invalid** and the system still has refresh capability. Not every 401 can be fixed by refreshing; wrong audience, misconfigured issuer, or rejected credentials need to be handled according to their root cause.

- **401** typically relates to missing or unaccepted credentials; a controlled single refresh can help when an access token expires.
- **403 Forbidden** typically means the request was recognized but has **insufficient permissions**. Refreshing is not an automatic solution to "get more scopes" or bypass policy.
- For requests that create or mutate data, **retrying requests after a refresh** must consider idempotency/idempotency keys to avoid duplicate business side effects.
- Limit retries, avoid infinite loops, and clear unusable state/tokens when the AS returns an error terminating refresh rights.

## 10. Expiration, revocation, and incident scenarios

Refresh tokens help maintain a seamless experience, but there must be rules for **termination**.

| Scenario | What AS/Resource Server must consider | Appropriate client behavior |
| --- | --- | --- |
| **Access token expired, RT valid** | AS checks RT, client, bindings, and current policy; issues new AT if permitted. | Perform a single controlled refresh, store new tokens, retry API if safe. |
| **RT expired or revoked** | AS rejects, typically with an `invalid_grant` error. | Stop refreshing with that RT; restart login/authorization if needed. |
| **User explicitly logs out** | Revoke RT/session at AS when supported; handle circulating ATs per policy. | Delete local credentials/tokens, end UI session, do not merely hide the UI. |
| **Account locked or permissions revoked** | AS denies new issuance per policy; API continues checking current resource permissions. | Do not use an unexpired access token to bypass API decisions. |
| **RT stolen and reused** | Track token family, verify sender binding, detect reuse, and revoke per policy. | Clear affected session, require re-authentication, display controlled error notice. |
| **AS temporarily unavailable** | Error handling and availability rules; do not grant access simply because lookup failed. | Bounded retry/backoff, do not log tokens, do not self-invent rotation. |
| **Client needs different scope or audience** | Check new authorization request, policy, and protocol support. | Do not treat refresh as a mechanism to convert any token into broader permissions. |

Logging out from the client by deleting tokens **does not guarantee** that copies exposed elsewhere immediately lose validity. OAuth 2.0 defines **revocation** (RFC 7009), while Resource Servers can use **introspection** (RFC 7662) or other state/revocation solutions depending on token type.

In systems using locally self-verified JWT access tokens, a revoked RT does not cause already-issued ATs to alter their signatures or expire early. For operations requiring near-immediate revocation, the API needs a mechanism to know about permission/session changes, beyond setting short AT lifetimes.

## 11. Refresh tokens in OAuth 2.0 and OpenID Connect (OIDC)

**OAuth 2.0** describes an authorization mechanism. Access tokens are for APIs, while refresh tokens (if issued) give the AS a basis to consider issuing new access tokens. Refresh token issuance is optional depending on grant type, client, and policy.

**OIDC** adds an authentication information layer and an **ID token** intended for the client. When an application needs to maintain API access, it uses an **access token**; an ID token is not a credential for a Resource Server to accept in place of an access token.

Common points of confusion:

- The **`openid`** scope triggers an OIDC request; this scope alone does not grant business API operations.
- **`offline_access`** is an OIDC scope used when requesting access while the user is not present, subject to consent and corresponding policy. Requesting `offline_access` **does not guarantee** the AS will issue a refresh token.
- Refresh tokens in OIDC may be used to request new tokens per token endpoint rules. If the AS returns a new ID token, the client must validate it per OIDC; **a refresh does not inherently prove the user just re-authenticated**.
- If an operation requires recent authentication, the system can use OIDC mechanisms such as **`max_age`**, **`auth_time`**, or an appropriate step-up flow. Do not rely on when an access token was refreshed to infer when the user last entered a password/MFA.

### Refresh is not token exchange

The **refresh token grant** in OAuth 2.0 is a way to request new tokens within an existing authorization framework. **Token exchange** (RFC 8693) is a different mechanism, with its own purpose and parameters for exchanging tokens in AS-supported scenarios. Do not use the refresh token grant as a shortcut to arbitrarily convert a token for API A into a token for API B or elevate scopes without a permitting policy.

In the **client credentials** model, an application can request a new AT directly with the corresponding grant and client authentication mechanism; do not impose the user-session refresh token model onto every service.

## 12. An end-to-end verification scenario

Suppose a dashboard app uses **Authorization Code + PKCE**, and the AS issues:

~~~text
AT-1:
    aud = orders-api
    scope = "orders:read orders:write"
    lifetime = 10 minutes

RT-1:
    bound to the dashboard client per policy
    used only at the AS token endpoint
    invalidated when rotation issues RT-2
~~~

**Scenario 1 — Access token expires, policy unchanged.** Dashboard sends valid RT-1 to the AS; the AS may issue AT-2 and RT-2. Dashboard safely updates the new RT and calls Orders API with AT-2. This is the typical purpose of a refresh token.

**Scenario 2 — User loses order-modification rights.** The RT may still be valid, but the AS or system policy may downscope when issuing a new AT, or the API may reject the update operation based on current permissions. **An AT with `orders:write` does not guarantee permission to edit every order.**

**Scenario 3 — RT-1 is stolen, then reused after rotation.** AS detects that RT-1 was invalidated. Per policy, AS denies the request, flags the reuse signal, and may revoke the token family. To determine the blast radius, the system needs monitoring, session locking, and an appropriate incident response process.

**Scenario 4 — User logs out.** Dashboard clears local login state and, if supported, requests the AS to revoke the refresh token/session. Already-issued access tokens must be handled via their expiration and the Resource Server's revocation/permission-check mechanisms. Do not claim that a single logout automatically invalidates all offline JWTs.

**Scenario 5 — Client sends RT to Orders API.** Orders API must reject it because a refresh token is not an access token intended for a Resource Server. The AS token endpoint is the place to evaluate refresh tokens.

## 13. Mistakes to avoid

**"A refresh token is an access token with a long `exp`."** Wrong about purpose. Refresh tokens belong to the token issuance flow at the AS, not API calling authorization.

**"An expired access token means the user has logged out."** Not necessarily. The client can request a new token while the RT and authorization grant remain valid; user sessions and ATs have different lifecycles.

**"Having a refresh token means you can request tokens infinitely."** No. The AS can enforce absolute expiration, inactivity timeouts, single-use token exchange, client authentication, session state, revocation, and changing policies.

**"Rotation completely prevents RT theft."** Rotation helps limit/detect reuse of old tokens, while the newest RT can still be exploited by an attacker if the environment or keys are compromised.

**"You can use an RT to get any new scope."** No. Refreshing cannot be used to self-expand granted scope; requesting new permissions may require a new authorization flow and corresponding consent.

**"Frontend reports logout, so old JWT access tokens definitely cannot be used."** Not automatically. Appropriate revocation/checking strategies are needed at the AS and RS.

**"Every 401 and 403 must be refreshed and retried."** No. Only refresh when the issue can genuinely be resolved by a new access token; 403 due to missing permissions requires permission adjustments or rejection.

## 14. Checklist for implementing secure refresh

When designing a refresh token mechanism in a real system, clearly define:

1. **RT issuance conditions:** Which clients/grants receive RTs? Is consent, offline access, trusted device, or enterprise policy required?
2. **Token protection:** Where is the RT stored, who can read it, is it logged/backed up, is TLS and proper client binding enforced?
3. **Lifecycle policy:** Does the RT have an absolute expiration, inactivity expiration, or session-bound expiration? What happens when a user is locked, permissions revoked, or logged out?
4. **Rotation or sender binding:** What anti-copying measures do public clients apply? How does the AS store token family state and handle reuse?
5. **Client synchronization:** Is there single-flight refresh, consistent RT updates, handling across tabs/instances, and bounded retries?
6. **API protection:** Does the RS check access tokens for proper issuer, audience, scope, validity, and resource-level permissions; does it reject refresh tokens used in the wrong place?
7. **Incident response:** Is there capability to revoke, monitor anomalous tokens, clear sessions, and require re-authentication?
8. **Testing:** Have you tested expired AT; invalid/expired/revoked RT; old RT reuse; concurrent refresh races; login/logout; wrong client; wrong audience; role/scope changes mid-session; and AS failures?

The best design is one that can answer specifically: **when a token is exposed, an account is locked, or authorization changes, how long does it take before the client can no longer obtain new access tokens and APIs no longer accept old permissions?**

## Conclusion

**A refresh token is an access lifecycle management tool**, allowing clients to request new access tokens at the Authorization Server while authorization conditions are still met. It solves the need to combine **short-lived access tokens** with a continuous user experience, at the cost of protecting a high-value credential over a longer period.

A secure OAuth 2.0/OIDC system must clearly separate the recipient and meaning of access tokens, refresh tokens, and ID tokens; check scope, audience, and current permissions; manage expiration and revocation; and design **rotation or sender-constraining, secure storage, and concurrent refresh handling**. Successfully re-issuing a token does not turn access into permanent rights and does not replace Resource Server authorization decisions.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 6: Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Refresh Token](https://openid.net/specs/openid-connect-core-1_0.html#RefreshTokens)
