# `id_token_hint`, `state`, and Post-Logout Redirect URI

In OpenID Connect (OIDC), RP-Initiated Logout allows an application (Relying Party, RP) to request that an OpenID Provider (OP) terminate the user's SSO login session. The RP typically redirects the browser to the `end_session_endpoint` published by the OP. Three key parameters that help the OP identify the session and help the RP process the outcome are `id_token_hint`, `state`, and `post_logout_redirect_uri`.

These three parameters serve distinct roles: `id_token_hint` helps the OP identify the session/subject associated with the RP; `post_logout_redirect_uri` specifies where the OP is permitted to send the browser back after logout; `state` correlates the logout response with the request initiated by the RP. They do not replace local session termination, token revocation, or API access checks. A secure logout flow must handle both the RP session and the OP session according to each party's responsibilities.

## 1. RP-Initiated Logout and the Sessions to Terminate

In OIDC, the OP authenticates the user and may maintain an SSO session via OP-side cookies. The RP also typically creates its own local session after verifying the ID token. A user may log into multiple RPs through the same OP; logging out of one RP does not automatically mean sessions at other RPs have ended.

Distinguishing the components:

| Component | Managed By Whom? | What Does Logout Mean? |
|---|---|---|
| Application/RP session | The RP's application or backend | Invalidating the local session ID/cookie and login state. |
| SSO/OP session | OpenID Provider | Requesting the OP to terminate the corresponding SSO login session. |
| Access token | Authorization server and resource server per policy | The token may remain valid until `exp` or until the resource server detects revocation. |
| Refresh token/grant | Authorization server | May need separate revocation to prevent issuing new access tokens. |
| Sessions at other RPs | Each respective RP | Requires a cross-channel logout mechanism like Front-Channel Logout or Back-Channel Logout if supported by the system. |

RP-Initiated Logout is a request redirecting the browser to the OP to end the OP session. It does not automatically guarantee all issued access tokens immediately become invalid, nor does it automatically clear the RP's local session. The RP must terminate its own session, while revoking tokens/grants and notifying other RPs are separate operations.

## 2. Locating the Right `end_session_endpoint`

The RP must use the logout endpoint published by the OP, typically via OpenID Provider Configuration (Discovery metadata) at the `end_session_endpoint` property. This property may be absent if the OP does not support RP-Initiated Logout.

Abbreviated metadata example:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "jwks_uri": "https://id.example.com/jwks",
  "end_session_endpoint": "https://id.example.com/logout"
}
```

The URLs are illustrative only. The RP must retrieve metadata from a configured and trusted issuer, verify that the issuer matches the configuration exactly, use HTTPS, and avoid guessing endpoints via URL string concatenation. Never accept `end_session_endpoint` from query parameters, web pages, or unverified tokens.

If the OP does not publish this endpoint, the RP must still perform local logout. The application can inform the user that the session at the application has ended, but it cannot request OP logout via the standardized RP-Initiated Logout mechanism.

## 3. `id_token_hint`: Hinting Session and Subject at the OP

`id_token_hint` is an ID token previously issued by the OP to the RP. The RP sends this token in the logout request so the OP has additional information to identify the client, subject, and login session to terminate. Per OIDC RP-Initiated Logout, sending `id_token_hint` is recommended.

Abbreviated ID token example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "orders-web-client",
  "iat": 1796396400,
  "exp": 1796400000
}
```

The OP can use verified information in the ID token to identify the RP and the associated OP session. The RP must send an ID token issued by the right OP specifically for its own client; never send an access token, an ID token from another issuer, or an arbitrary JWT instead.

### An ID Token Hint May Be Expired

A common scenario is that the ID token has already expired when the user clicks logout. OIDC RP-Initiated Logout recommends that the OP accept an expired ID token as `id_token_hint` if the token remains valid under all other verification rules. The reason is that the token serves as a hint to identify an existing session, not to grant API access or prove the user just authenticated.

That does not mean the OP skips all checks. The OP still needs to verify that the token belongs to its issuer, the audience relates to the RP, and other necessary conditions hold. If the hint is missing, has the wrong issuer, cannot identify the client, or does not match a session, the OP may request additional confirmation or handle it per its logout policy.

### Do Not Use `id_token_hint` as an Access Token

An ID token is meant for the RP to verify an authentication result. An access token is meant for a resource server to access APIs. Sending an ID token to an API or using it as a bearer credential is a misuse. `id_token_hint` is sent only to the OP's logout endpoint per protocol; never use it to call UserInfo or business APIs.

### Protecting the ID Token Hint

Logout requests often redirect the browser to the OP and may carry `id_token_hint` in the URL query. Therefore:

- Send only over HTTPS to the OP's exact `end_session_endpoint`.
- Do not write full logout URLs or ID tokens into logs, analytics, crash reports, or telemetry.
- Do not pass URLs containing the hint through intermediary pages or third-party domains.
- Limit how long and where ID tokens are stored on the RP; remove them from memory/storage when no longer needed.
- If the OP supports another transmission method, use it strictly per the OP's documentation and metadata; do not assume the endpoint accepts POST.

## 4. `post_logout_redirect_uri`: Where to Return After Logout

`post_logout_redirect_uri` is the URI to which the OP may redirect the browser back after completing logout. This URI must be pre-registered with the OP in the client configuration, typically under the `post_logout_redirect_uris` list.

Example of a registered URI:

```text
https://app.example.com/oidc/logged-out
```

The logout request can include this URI so the OP knows where to direct the browser after terminating the session. The OP must verify that the URI is registered for the respective client; the RP should also require exact matching against the registered configuration. Never allow an arbitrary URI passed by a user in a query parameter.

### Preventing Open Redirect

If the RP allows a user to specify `post_logout_redirect_uri` or an arbitrary `next` parameter, an attacker can exploit the logout flow to redirect the user to a phishing site after logging out.

Protection principles:

- Use only URIs registered in the client registration.
- Do not use broad wildcards or allow all subdomains without an explicit requirement.
- Never append host/path segments from user-supplied data.
- Validate scheme, host, port, and path per registration policy.
- Never forward an arbitrary `returnUrl` through the logout callback.
- For native apps, register exact redirect URIs; prefer domain-verified Universal Links/App Links where supported by the platform, and evaluate the risk of custom schemes being hijacked by another app.

If the RP does not send `post_logout_redirect_uri`, the OP may display a default logout page or follow its own experience. The RP should not assume a callback to the application will always occur.

## 5. `state`: Correlating the Response with the Logout Request

`state` is an opaque value generated by the RP when initiating logout. The OP does not need to understand its contents; when the OP redirects back to `post_logout_redirect_uri`, the OP must return the `state` value if the RP sent it.

The RP should generate a random, unpredictable value for each logout transaction and store a correlation record server-side or in an equivalent secure mechanism:

```text
logout_transaction
------------------
state_hash
rp_session_reference
created_at
expires_at
used_at
```

When the callback returns, the RP needs to:

1. Read the `state` received from the callback.
2. Look up the corresponding pending logout transaction.
3. Match it exactly against the generated value and check expiration.
4. Mark the transaction as used to prevent replay.
5. Only display the result / update the UI after validation passes.

Do not use `state` to store personal information, access tokens, refresh tokens, or arbitrary navigation data. A random identifier can be used to look up server-side stored state. `state` is not an ID token, does not authenticate user identity, and does not replace clearing the local session.

### `state` and CSRF Defense

A logout callback must not be considered trustworthy merely because the browser returned from the OP. If the RP does not verify `state`, an attacker can craft or replay a callback unrelated to an RP-initiated logout transaction, resulting in an inaccurate UI state or unintended behavior.

The `state` value needs high entropy, binding to a specific browser/session or transaction, a short lifetime, and single-use semantics. Never accept a missing, mismatched, or already-used `state` when the flow requires one. If the callback is invalid, the RP retains the already-executed local logout state and displays an appropriate message; never restore a session simply because the callback failed.

`state` protects callback correlation, but it does not stop an attacker from forcing a browser to initiate logout. The RP's logout endpoint still requires appropriate CSRF defenses: initiate only from intentional user actions, use POST with a CSRF token or equivalent mechanism, configure appropriate `SameSite` cookies, and avoid auto-logging out solely on a GET request from an external site.

## 6. Building the RP-Initiated Logout Request

The flow typically starts when the user selects logout in the application:

1. The RP identifies the current local session and the ID token bound to that session.
2. The RP generates a random `state` and stores a time-bounded logout transaction.
3. The RP terminates the local session: invalidates the session ID server-side, deletes cookies, and clears tokens from storage per policy.
4. If the OP has an `end_session_endpoint`, the RP redirects the user-agent to that endpoint with `id_token_hint`, the registered `post_logout_redirect_uri`, and `state`.
5. The OP verifies the request, identifies the OP session, and terminates the session per policy.
6. If a valid redirect URI is present, the OP redirects the browser back to the RP and returns `state`.
7. The RP checks `state`, marks the transaction completed, and displays the logged-out status.

Illustrative URL example:

```text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_PREVIOUSLY_ISSUED&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Flogged-out&
  state=RANDOM_ONE_TIME_STATE
```

In real implementations, parameters must be properly URL-encoded and the endpoint must come from trusted metadata. Never construct the URL from a user-supplied host. The example above illustrates structure only, not a real endpoint.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    U->>RP: Select Logout
    RP->>RP: Generate state and store logout transaction
    RP->>RP: Invalidate local session/cookie
    RP-->>U: Redirect to end_session_endpoint
    U->>OP: Logout request (id_token_hint, post_logout_redirect_uri, state)
    OP->>OP: Verify hint and end OP session per policy
    OP-->>U: Redirect to registered URI, return state
    U->>RP: Callback with state
    RP->>RP: Verify state and mark transaction used
    RP-->>U: Display logged out
```

The RP should terminate the local session before redirecting to the OP. If the OP is unavailable, the browser is closed mid-flow, or the callback never returns, the user must still be logged out of the current RP.

## 7. How Does the OP Handle Hints, Redirects, and Responses?

The OP needs to identify the RP and associated session using `id_token_hint` and/or client information provided per OP support. The OP verifies the hint according to its rules, checks that `post_logout_redirect_uri` belongs to the corresponding client, and applies its session-termination policy.

Possible outcomes:

- **Valid hint and redirect:** The OP terminates the SSO session and redirects the browser to the registered URI, including `state` if sent.
- **Missing hint or unidentifiable session:** The OP may prompt the user for confirmation, require client info per policy, or display a logout page.
- **Unregistered redirect URI:** The OP must reject the invalid redirect; never redirect the user to an arbitrary URI.
- **No `post_logout_redirect_uri`:** The OP may display a default result page; the RP should not wait for a callback.
- **OP cannot complete logout:** The error experience depends on the OP; the RP keeps the local logged-out state and does not automatically restore the session.

Some OPs additionally support `client_id` when client identification is needed, especially when `id_token_hint` is not sent. The RP must follow the OP's documentation and requirements rather than assuming every provider handles parameters identically.

The OP can end its own SSO session without necessarily revoking all issued access tokens or refresh tokens. If the application needs to revoke tokens, the RP must use the token revocation endpoint per RFC 7009 or an AS-supported custom mechanism.

## 8. Logout Callback and RP-Side State Handling

The callback at `post_logout_redirect_uri` is not an authorization callback and does not carry an authorization code. It is simply a return point after a logout request. The RP must not create a new login session based on this callback.

When the callback is received:

- Verify `state` if the RP sent `state`.
- Confirm the logout transaction has not expired and has not been used.
- Do not accept the callback to switch the current account if no matching logout transaction exists.
- Display a clear logout status without leaking whether the OP still holds sessions at other RPs.
- Keep the local session invalidated; do not recreate cookies from an old ID token.
- Delete the transaction record after completion or expiration.

If the callback is missing or `state` is invalid, the RP can display a generic logout page without treating the callback as verified success. Crucially, the local session was already ended beforehand; the callback merely completes the user experience and transaction correlation.

## 9. Logout Is Not Equivalent to Token Revocation or Logging Out All RPs

These actions are often confused:

| Action | Effect | Related Mechanism |
|---|---|---|
| RP local logout | Ends the session in the current application. | Invalidating session/cookies at the RP. |
| OP SSO logout | Requests the OP to end the SSO login session. | RP-Initiated Logout and `end_session_endpoint`. |
| Token/grant revocation | Prevents token usage or issuing new tokens per policy. | OAuth Token Revocation endpoint, e.g., RFC 7009. |
| Logout across multiple RPs | Notifies other RPs to end related sessions. | Front-Channel Logout or Back-Channel Logout if supported by OP/RP. |

For example, the RP may delete local cookies while the refresh token remains valid at the AS. A background process holding that token can continue requesting access tokens if the grant has not been revoked. Conversely, revoking a refresh token does not necessarily cause already-issued JWT access tokens to be immediately rejected by every RS if the RS only verifies signatures and `exp`.

If logout must terminate API access as well, short token lifetimes, revocation/introspection, grant status, or revocation events must be designed. If logout must sign out all applications logged in via the OP, cross-channel logout must be supported and logout tokens/events must be processed at each RP. Do not assume RP-Initiated Logout performs all of these automatically.

## 10. Common Pitfalls and Implementation Checklist

Pitfalls to avoid:

- Omitting `id_token_hint` when the OP needs it to identify the session, leading to logging out the wrong session or prompting extra confirmation.
- Sending an access token instead of an ID token hint.
- Using an ID token from another issuer/client or taking a hint from an unverified source.
- Treating an expired ID token hint as always invalid, even though OIDC allows OPs to accept expired hints if other checks pass.
- Using a user-supplied `post_logout_redirect_uri` or allowing wildcards that cause open redirects.
- Failing to pre-register the URI with the OP or matching redirects too loosely.
- Skipping `state`, accepting callbacks unbound to a logout transaction, or allowing replay.
- Only logging out at the OP without clearing the local session; or only clearing the local session while claiming all tokens are revoked.
- Using `state` to hold tokens or sensitive data.
- Restoring the local session when a logout callback fails.

Before deployment, verify:

1. The RP retrieves `end_session_endpoint` from trusted issuer metadata and handles the case where the endpoint is not published.
2. `id_token_hint` is an ID token issued by the right OP for the right RP; never use an access token or arbitrary JWT.
3. The OP is allowed to handle expired hints per OIDC if remaining validation conditions pass.
4. `post_logout_redirect_uri` is registered with the OP, validated strictly, and cannot be replaced by a user-controlled URI.
5. `state` is random, time-bounded, bound to the logout transaction, and verified once on callback.
6. The local session is invalidated before redirecting to the OP.
7. If no redirect URI is used or the callback does not return, the RP remains in the logged-out state.
8. OP logout, local logout, token revocation, and cross-channel logout are modeled as separate actions.
9. ID token hints and logout URLs do not appear in logs, analytics, intermediary URLs, or unnecessary telemetry.
10. Tests cover invalid/replayed `state`, unregistered redirect URIs, wrong issuer/audience hints, unavailable OP, and tokens still valid after logout.

`id_token_hint` helps the OP identify the relevant session/subject, `post_logout_redirect_uri` restricts where the browser can return, and `state` helps the RP verify the callback belongs to a transaction it initiated. When these three parameters are used correctly and the local session is terminated independently, the RP can coordinate logout with the OP without creating open redirects, forged callbacks, or the misconception that logout has automatically revoked all tokens and sessions in other systems.
