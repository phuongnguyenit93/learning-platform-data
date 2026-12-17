# Practicing Logout and Verifying Revocation Limits

Logout and token revocation are two related operations, yet they are not synonymous. Logout terminates one or more login sessions; revocation asks the authorization server (AS) to invalidate a token or grant within the provider's capabilities. An application may have deleted its local session while the OP still holds an active SSO session; a refresh token may have been revoked while an already-issued access token continues to be accepted by a resource server until it expires or online status checking occurs.

This practice sets up a small OAuth 2.0/OpenID Connect (OIDC) environment consisting of an OpenID Provider/AS, a relying party (RP) application, and an API resource server (RS). Learners perform local logout, RP-Initiated Logout, inspect Front-Channel/Back-Channel Logout if supported by the provider, revoke refresh/access tokens, and observe the difference between offline-verified JWTs and introspected opaque tokens. The goal is to pinpoint exactly what was terminated, which component received the event, and which tokens remain accepted.

## 1. Lab Objectives and Principles

After this practice, learners can:

- Distinguish RP local session, OP SSO session, access token, refresh token, and authorization grant.
- Execute local logout and RP-Initiated Logout per OIDC.
- Verify Front-Channel Logout or Back-Channel Logout mechanisms if supported by the provider.
- Call the revocation endpoint per RFC 7009 and verify the refresh token can no longer obtain new tokens.
- Measure access token revocation limits between an RS performing offline JWT verification and an RS introspecting opaque tokens.
- Examine the effects of caching, token lifetimes, and refresh-token rotation/reuse detection.
- Record test evidence without storing tokens or credentials in logs.

Perform this in a test tenant/client with accounts containing no real data. Never use production tokens or revoke grants used by real users.

## 2. Practice Environment Model

The lab has these components:

| Component | Role in Lab | State to Observe |
|---|---|---|
| OpenID Provider / AS | Authenticates users, maintains SSO sessions, issues and revokes tokens, supports logout if available. | OP session, grant, refresh token family, logout/revocation event. |
| RP / Web app or BFF | Initiates OIDC login, creates local session, invokes logout, and stores tokens per policy. | RP session, cookie, token cache, callback and logout state. |
| Resource server | Protects APIs using access tokens. | JWT signature/claims or introspection result, cache, and access decision. |
| Browser | Maintains RP/OP cookies and executes redirects/front-channel calls. | Cookie attributes, redirects, third-party cookie behavior. |
| Test operator | Sends requests, records timings and outcomes. | Correlation ID, status code, detection/revocation time. |

Flow diagram:

~~~mermaid
sequenceDiagram
    participant U as User/Browser
    participant RP as Relying Party
    participant OP as OP / Authorization Server
    participant RS as Resource Server
    U->>RP: Login
    RP->>OP: Authorization Code + PKCE
    OP-->>RP: Code, then ID/access/refresh tokens
    RP->>RP: Create local session
    RP->>RS: API request with access token
    RS-->>RP: Protected response
    U->>RP: Logout
    RP->>RP: End local session
    RP->>OP: Optional RP-Initiated Logout / revocation
    OP-->>RP: Logout/revocation response
    OP-->>RP: Optional front/back-channel logout event
~~~

The diagram is conceptual: local logout, OP logout, and token revocation are independent steps. Not every provider supports every logout channel or every type of token revocation.

## 3. Preparing Clients, Tokens, and Baseline Observations

Create a test OIDC client with:

- Authorization Code Flow and PKCE S256.
- Exact, registered redirect URI and post-logout redirect URI.
- Minimum scopes, e.g., `openid profile` and a test API scope like `records.read`.
- Refresh token only if the lab needs to test refresh/revocation; enable rotation if supported by the provider.
- Short-lived access tokens so behavior is easy to observe in a test environment.
- An RP local session using `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.

Prepare two RS types if possible:

1. **JWT/offline validation:** the RS verifies signatures via JWKS and checks issuer, audience, expiry, scope, and required claims; it does not call the AS on every request.
2. **Opaque/introspection:** the RS sends the token to the introspection endpoint and uses `active` plus metadata per policy; if cached, record the TTL.

Record the OP/AS's published metadata capabilities: `end_session_endpoint`, `revocation_endpoint`, `introspection_endpoint`, `frontchannel_logout_supported`, `frontchannel_logout_session_supported`, `backchannel_logout_supported`, and `backchannel_logout_session_supported` if advertised. Do not infer provider support merely because an endpoint appears to exist.

After a successful login, confirm:

- The RP has an active local session.
- The OP has an active SSO session.
- The RP has an access token and, if issued, a refresh token.
- The RS accepts the access token with the right audience/scope.
- Record the issuance time and `exp` of the access token; do not copy raw token values into the report.

Create safe reference IDs for each token, such as `AT-A`, `RT-A`, `SESSION-A`, to record results without recording real credentials.

## 4. Experiment A — Local Logout at the RP

**Purpose:** confirm the application terminates the local session without assuming the OP SSO session or tokens are automatically revoked.

Procedure:

1. Log into the RP and verify the RP session works.
2. Trigger the application's own logout feature. If the logout endpoint relies on cookies, send the request using the HTTP method and CSRF protection required by the app.
3. Verify the RP invalidates the session ID server-side, clears the session cookie in the browser, and clears the RP's token cache per policy.
4. Call an endpoint requiring login again from the current browser.
5. Navigate to the OP authorization endpoint to start a new login; observe whether the OP prompts for credentials or reuses the remaining SSO session.

Expected outcome:

- The old cookie/local session can no longer access RP resources.
- The OP SSO session may still remain valid.
- If the OP session remains valid, a new login may complete without re-entering credentials, depending on `prompt`, policy, and OP state.
- Already-issued access tokens may still be accepted by the RS until expiration or until a status-checking/revocation mechanism takes effect.

Explicitly record which session local logout ended. Merely deleting the browser cookie while keeping the server-side session valid is not a complete logout.

## 5. Experiment B — RP-Initiated Logout at the OP

**Purpose:** ask the OP to end the SSO session per OIDC RP-Initiated Logout.

Before testing, verify OP Discovery advertises `end_session_endpoint` and the client has registered a matching `post_logout_redirect_uri`.

General flow:

1. The RP identifies the local session to end and retrieves `id_token_hint` if available, per requirement/provider profile.
2. The RP generates a random `state` for the logout transaction and stores it bound to the browser/session.
3. The RP redirects the browser to `end_session_endpoint` with OP-supported parameters, typically `id_token_hint`, `post_logout_redirect_uri`, and `state`.
4. The OP processes the request to terminate the OP session per policy.
5. The OP redirects to the registered post-logout URI; the RP verifies `state` before displaying the result.
6. The RP ensures the local session is terminated, even if OP logout fails or the browser never returns.

Illustrative URL example:

~~~text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_HINT&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Flogged-out&
  state=RANDOM_LOGOUT_STATE
~~~

Do not use this illustrative URL as an actual endpoint; fetch the endpoint from the OP's metadata. Do not write the ID token or sensitive state into public logs.

Results to verify:

- Did the OP terminate the SSO session?
- Was `post_logout_redirect_uri` accepted strictly per registration?
- Did the RP check `state` and prevent callback replay?
- If the OP does not support RP-Initiated Logout or logout fails, is the local session still terminated per RP policy?
- After OP logout, does a new login require re-authentication, or is an upstream IdP/other session still active?

OP logout does not mean all access tokens and refresh tokens are revoked. Continue testing revocation in the next steps.

## 6. Experiment C — Front-Channel and Back-Channel Logout

**Purpose:** test how the OP notifies RPs of logout and how reliably local sessions terminate.

### Front-Channel Logout

Front-Channel Logout uses the browser for the OP to navigate or load RPs' logout endpoints. When supported by the provider, verify:

- Has the client registered the exact front-channel logout URI?
- Does the RP match the session identifier such as `sid` if used by the profile/provider?
- Does the browser block iframes or third-party cookies, preventing logout from completing?
- Does the RP handle duplicate events safely without accidentally deleting another user's session?

Front-channel relies on browser and cookie policies. What the browser displays is not sole proof that every RP session was closed.

### Back-Channel Logout

Back-Channel Logout sends a Logout Token from the OP to the RP endpoint server-to-server. If supported by the provider, verify the RP:

- Verifies the Logout Token signature using the trusted issuer's key.
- Checks `iss`, `aud`, `iat`, `jti`, and the `events` claim per OIDC Back-Channel Logout.
- Checks `sid` or `sub` to determine which session/account to terminate.
- Rejects Logout Tokens containing `nonce`.
- Prevents replay by storing/marking processed `jti` values for an appropriate window.
- Handles delivery idempotently: receiving the same logout event multiple times causes no errors or unintended effects on other sessions.

Expected outcome:

- Valid events end the matching RP session.
- Tokens with invalid signatures, wrong issuer/audience, missing `events` claim, or containing `nonce` are rejected.
- Duplicate events cause no unintended side effects.
- If the RP endpoint misses the event, the session may remain active until timeout or another cleanup mechanism; measure and document the delay.

Back-channel depends less on browsers than front-channel, yet still requires retries, delivery monitoring, token verification, and session correlation.

## 7. Experiment D — Refresh Token Revocation per RFC 7009

**Purpose:** confirm a refresh token can no longer obtain new access tokens after the AS accepts a revocation request.

Call the revocation endpoint per AS metadata. The client authenticates with its registered method if required:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token
~~~

This is an illustrative request. Do not put real credentials in documentation or logs.

After receiving a successful response:

1. Attempt to use the newly revoked refresh token at the token endpoint.
2. Record the HTTP status and OAuth error code; the token must not issue new access tokens.
3. If refresh token rotation is enabled, try replaying an older previously used token in a separate test transaction to observe reuse detection per provider policy.
4. Confirm the RP deletes the refresh token from cache/secure storage and stops sending the old token.

RFC 7009 specifies that the revocation endpoint may return success even if the submitted token was already invalid. Therefore, HTTP 200 does not prove the token was previously active; it indicates the AS processed the request per endpoint semantics. Verify by attempting a refresh or introspecting as supported by the provider.

The AS may revoke related tokens within the same grant, yet do not assume every provider revokes the exact same scope. Document whether the provider revoked only the refresh token, the token family, or the entire grant based on docs and observed results.

## 8. Experiment E — Measuring Access Token Revocation Limits

**Purpose:** compare how the RS handles tokens after the AS accepts revocation.

### E1. Offline-Verified JWT Access Token

1. Issue a JWT access token `AT-JWT-A`.
2. Send the token to the RS and confirm the request succeeds.
3. Call the revocation endpoint for the token if the AS supports revoking this token type.
4. Resend the same token to the RS immediately after revocation.
5. Resend the token after a short interval, still before `exp`.
6. Resend the token after `exp`.

If the RS verifies only signature and claims offline, the token may continue to be accepted until expiration because the RS has no knowledge that the AS recorded revocation. Self-contained tokens do not vanish when logging out or when the AS accepts a revocation request.

To achieve earlier revocation enforcement, the architecture needs an additional mechanism such as a denylist/status cache, introspection, token version/grant status lookup, or short access token lifetimes. Each mechanism trades off latency, availability, and network overhead.

### E2. Opaque Access Token and Introspection

1. Issue an opaque access token `AT-OPAQUE-A`.
2. Send the token to the RS; the RS introspects and receives `active=true`.
3. Revoke the token via the revocation endpoint.
4. Introspect the token again and record the `active` value.
5. If the RS caches introspection results, test requests during the cache TTL and after cache expiration.

The RS can react rapidly to revocation only if introspection reflects the new state and caches are invalidated/expired appropriately. Long caches can allow revoked tokens to remain accepted during that window.

### E3. Results Table to Complete

| Token/RS Type | Immediately After Revocation | Before `exp` or Before Cache Expiry | After `exp`/Cache Expiry | Conclusion |
|---|---|---|---|---|
| JWT, offline validation | Record HTTP status | Record HTTP status | Record HTTP status | Is the token accepted until `exp`? |
| Opaque, uncached introspection | Record `active`/HTTP status | Record `active`/HTTP status | Record `active`/HTTP status | How fast does AS reflect revocation? |
| Opaque, cached introspection | Record `active`/HTTP status | Record status before cache expiry | Record status after cache expiry | How wide is the cache acceptance window? |
| JWT with denylist/status lookup | Record status check result | Record status check result | Record status check result | What latency does denylist distribution have? |

Do not conclude "revocation is broken" merely because an offline JWT remains accepted. Identify whether the RS has a status-checking mechanism and which model the token is designed around.

## 9. Experiment F — Refresh Rotation, Logout, and Session Lifetime

**Purpose:** determine how refresh tokens and local sessions have independent lifecycles.

If the provider supports refresh token rotation:

1. Use `RT-A` to obtain a new access token and successor refresh token `RT-B`.
2. Verify the RP saves `RT-B` and removes `RT-A` from the token store.
3. Try reusing `RT-A` in a separate test transaction.
4. Observe the AS rejecting the old token, detecting reuse, or revoking the token family per policy.
5. Verify the RP does not keep using the old refresh token after rotation succeeds.

Session checks:

- Does hitting the RP idle timeout end the local session even if the refresh token is still valid?
- Does hitting the absolute timeout require re-login?
- Does a remaining OP SSO session allow a new login to complete without credential entry?
- Does revoking the refresh token end the local session, or must the RP receive an event/perform its own state check?
- Does local logout clear the token cache and invalidate the server-side session?

A refresh token is used to request new access tokens; it does not prove the user recently interacted or re-authenticated. Never reset the idle timeout merely because a background refresh succeeded.

## 10. Analyzing Outcomes and Handling Discrepancies

Record results per operation rather than collapsing everything into "logout succeeded":

| Operation | Directly Responsible Component | Minimum Evidence |
|---|---|---|
| RP local logout | RP/session store | Old session rejected, cookie cleared, token cache purged. |
| RP-Initiated Logout | OP via browser redirect | OP handles logout, valid `state`, SSO behavior on next login. |
| Front-Channel Logout | OP and browser/RP | RP receives notification, matching session ended, cookie/iframe limits noted. |
| Back-Channel Logout | OP and RP backend | Valid Logout Token, matching session ended, replay blocked. |
| Refresh token revocation | AS/token endpoint | Old refresh token cannot mint new tokens; response semantics noted. |
| Access token revocation | AS and RS verification mechanism | RS rejects immediately, after introspection/cache expiry, or only after `exp`. |

If results differ from expectations, check:

- Did the client use the right issuer, client ID, endpoints, and token type?
- Did the RP delete the local session on the server or only clear the browser cookie?
- Does the OP genuinely support the logout/revocation capability being tested?
- Does the RS validate JWTs offline or call introspection? Is caching active?
- Which audience was the token issued for and which RS is receiving the request?
- Are multiple OP sessions, RP sessions, browser profiles, or devices active?
- Does the refresh token use rotation and a token family policy?
- Was the back-channel event delivered, verified, handled idempotently, and logged?

## 11. Recording Evidence and Lab Report

The lab report should include:

- Issuer alias, test client ID, advertised capabilities, and execution timestamps.
- Token types and token references (`AT-JWT-A`, `RT-A`), without token values.
- Access token `iat`/`exp`, audience, scope, and RS type.
- Local session state before/after logout.
- OP SSO behavior before/after RP-Initiated Logout.
- Front-channel/back-channel capability and event delivery results.
- Revocation endpoint HTTP status/error code and subsequent refresh/introspection results.
- Time until RS starts rejecting the token and cache TTL if any.
- Observed errors, correlation IDs, and relevant configurations.

Do not include access tokens, refresh tokens, ID tokens, authorization codes, cookies, client secrets, PKCE verifiers, or Logout Tokens in the report. If request/response evidence is needed, replace credential values with placeholders before saving.

Sample timeline table:

| Time | Action | RP Session | OP Session | Refresh Token | Access Token at RS |
|---|---|---|---|---|---|
| T0 | Login completed | Active | Active | Active | Accepted |
| T1 | RP local logout | Revoked | Unchanged | Unchanged | Checked separately |
| T2 | OP logout | Ended if supported | Ended per result | Checked separately | Checked separately |
| T3 | Refresh token revoke | Not automatically inferred | Not automatically inferred | Unusable if revoke took effect | May still be accepted |
| T4 | RS check after revoke | Not directly related | Not directly related | Revoked | Depends on introspection/cache/denylist/`exp` |

## 12. Lab Completion and Cleanup Checklist

- [ ] Local logout ended the RP session server-side and cleared session cookies.
- [ ] Observed whether the OP SSO session persisted or ended, without guessing from local logout.
- [ ] RP-Initiated Logout used registered endpoints/URIs and verified `state`.
- [ ] Confirmed whether the provider supports Front-Channel/Back-Channel Logout.
- [ ] Logout Token fully verified, checking `sid`/`sub`, `events` claim, time, and replay.
- [ ] Refresh token revocation tested by attempting a fresh refresh.
- [ ] Recorded revocation response semantics, not treating HTTP 200 as proof the token was previously active.
- [ ] Compared offline JWT validation against opaque introspection and caching.
- [ ] Measured how long an access token remains accepted by the RS after revocation.
- [ ] Tested refresh rotation/reuse detection if supported by the provider.
- [ ] Local session timeout is not extended merely by background token refreshes.
- [ ] Report contains no tokens, cookies, verifiers, secrets, or private keys.

After the lab, remove test clients, test users, and test grants per policy; revoke remaining refresh tokens, end local/OP sessions, clear token caches, and delete test data. Never leave test credentials in shell history, browser storage, logs, or shared documents.

The core takeaway is that logout and revocation have different scopes. RP local logout closes the application's session; OP logout handles the SSO session; front/back-channel logout propagates session-termination notifications to RPs; revocation affects tokens/grants within AS capabilities; and when an RS stops accepting an access token depends on how the RS checks status, caches results, and enforces token lifetimes. Only by testing each layer independently will operations teams know the exact revocation boundaries and remaining exposure window.
