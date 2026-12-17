# Logout does not terminate all sessions or API access

## 1. Objectives and scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, covering authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson guides diagnosing situations where a user clicks logout yet remains signed in somewhere, can still call APIs, or the application automatically signs them back in. The cause usually stems from the system maintaining multiple independent states: the application (RP) session, the OpenID Provider (OP) SSO session, browser cookies, access tokens, refresh tokens, API sessions, and distributed caches.

Logout is a coordinated multi-component workflow. Clearing cookies, closing the application screen, ending the RP session, ending the OP session, revoking refresh tokens, and causing resource servers to stop accepting access tokens are distinct operations. They do not happen automatically together simply because a user clicked one button.

After this lesson, learners will be able to:

- Distinguish RP sessions, OP SSO sessions, API sessions, access tokens, and refresh tokens.
- Isolate accurately where active login state remains.
- Analyze why cookies were deleted yet the application stays signed in.
- Distinguish local logout from RP-Initiated Logout and cross-application logout.
- Verify token revocation per RFC 7009 and introspection per RFC 7662.
- Explain why JWT access tokens may remain accepted by APIs after logout.
- Detect stale caches, refresh races, broken logout propagation, and mismatched session identifiers.
- Design idempotent logout orchestration with auditing and retry capability.
- Build a runbook and test matrix to verify logout actually takes effect.

The scope covers general security protocols and architecture for web apps, SPAs, BFFs, mobile apps, API gateways, and microservices. It does not use guidance specific to Java, Spring, or Spring Security.

## 2. Start by identifying where the user is "still signed in"

Do not respond to incidents by deleting more cookies or shortening token lifetimes before knowing which state remains active. First, identify the exact symptom.

| Symptom after logout | State to check first |
|---|---|
| Reloading the page still shows the account signed in | RP session and session cookies |
| Reopening the login page automatically returns to a signed-in state | OP SSO session, silent authorization, or session restoration |
| UI reports logged out, yet APIs still return data | Access tokens, API authorization, and caches |
| Access token expires, yet the app obtains a new token | Refresh tokens, token caches, and background refreshes |
| Logging out on one device leaves another device active | Per-device sessions/token families and logout scope |
| Logging out of one app leaves other apps signed in | OP session and independent RP sessions |
| Logout takes effect on one API, yet another API still accepts tokens | Audience, resource servers, introspection caches, and propagation |
| Clicking logout repeatedly or opening another tab restores state | Race between refresh, in-flight requests, and session invalidation |

Record accurately:

1. Which application and device did the user log out from?
2. At what timestamp did the UI report logout success?
3. Does the remaining behavior occur in a browser tab, another application, another device, or an API?
4. Which requests still succeed: page loads, API calls, token refreshes, or re-logins?
5. Is the credential used a cookie, bearer access token, refresh token, or server-side session?
6. Does it happen immediately or only after some interval?

"I'm still signed in" may mean stale UI state, an active RP session, silent OP re-login, or an old access token still accepted by APIs. Each case has a different remediation.

## 3. Map of states that can remain active

An OAuth/OIDC integration typically involves multiple state layers:

| Component | Managed by | What terminates it? |
|---|---|---|
| RP session | Application / BFF | Invalidating the session record and clearing client cookies/credentials |
| OP SSO session | OpenID Provider | OP logout or OP session expiration policy |
| Browser cookie | Browser | Expiry or `Set-Cookie` clearing the exact cookie by name and scope |
| Access token | Client and resource server | Expiration, revocation if supported, inactive introspection, or policy |
| Refresh token / token family | Authorization Server | Revocation, expiration, reuse detection, or grant policy |
| API session / cache | API, gateway, or service | Cache/session invalidation and revocation status updates |
| Mobile credential | Device / app | Clearing secure storage, revoking token family, and handling device session |
| Background job | Application / service | Canceling tasks and blocking further use of logged-out credentials |

There is no default "global session" spanning all components automatically. A user can log out of an RP while keeping an OP session; already-issued access tokens may stay valid; and a service may hold a cached authentication state.

### 3.1. RP session remains active

If the application uses server-side sessions, cookies usually hold only an opaque session identifier. Deleting the browser cookie does not delete the session record in the session store. If the cookie was copied earlier, that copy remains usable until the server invalidates the record or the session expires.

### 3.2. OP session remains active

RP logout may end only one application's session. The OP retains the SSO session so other applications can sign in without re-entering passwords.

When the user returns to the RP and the app initiates an authorization request, the OP may recognize the existing browser session and complete sign-in without showing a login screen. This can be mistaken for broken logout.

### 3.3. Access token remains valid

An access token is a credential for resource servers. Deleting cookies or ending the RP session does not automatically alter already-issued tokens.

If an access token is a self-contained JWT and the resource server checks only signature, issuer, audience, expiration, and scopes, the token continues to be accepted until `exp`. Resource servers need a mechanism to learn that a token/grant was revoked if early termination is required.

### 3.4. Refresh token remains valid

A refresh token lets the client request new access tokens after the old access token expires. If logout clears only the access token on the client while leaving the refresh token in secure storage or a credential store, the application can obtain fresh access tokens.

### 3.5. API or gateway holds cached state

A resource server may cache introspection results, session status, permissions, or user mappings. Until the cache TTL expires or an invalidation event arrives, it may keep accepting requests for a window of time.

## 4. Layered diagnostic workflow

Proceed from closest to the user inward toward policy enforcement:

1. Check UI and client storage.
2. Check cookies and the RP session.
3. Check the OP SSO session and OIDC logout.
4. Check refresh tokens/token families.
5. Check access tokens at the resource server.
6. Check API gateway, introspection cache, and session caches.
7. Check whether logout/revocation events propagated to every component.

Never conclude "logout succeeded" merely because the browser redirected to the login page. Retry a protected request using the old credential and verify the server rejects it.

## 5. Checking browser cookies and RP sessions

### 5.1. Verify cookies are cleared properly

Browsers identify cookies by attributes such as name, domain/host-only, path, and related flags. A cookie deletion command must send `Set-Cookie` with matching name and scope plus an expiration date in the past.

Example session cookie:

    Set-Cookie: __Host-app_session=OPAQUE_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax

To delete it, the server must send a cookie with the matching name and scope, an empty value, and a past expiry. For `__Host-` cookies, it must still satisfy `Secure`, `Path=/`, and omit `Domain`.

Common mistakes:

- Deleting the cookie with a different `Path` than creation.
- Creating a host-only cookie, then trying to delete it with a `Domain` attribute.
- Leaving a duplicate cookie of the same name on another domain/path.
- Application uses multiple subdomains, but logout clears cookies on only one host.
- Cookies are partitioned or subject to special browser policies not handled by logout code.
- Browser has multiple tabs and UI state is cached independently.

Never rely on a cookie-viewer screenshot to conclude the server-side session was invalidated.

### 5.2. Check server-side sessions

For opaque session IDs:

- Look up the session record by hash/reference; never log raw session IDs.
- Check status, expiry, and `revoked_at`.
- Confirm logout invalidated the record.
- Confirm all instances read the same session store or receive invalidations.
- Confirm subsequent requests with the old cookie are rejected.

If the record was deleted yet requests still succeed, check local caches, sticky sessions, or an instance pointing to a different session store.

### 5.3. Distinguish UI state from authentication state

An SPA may retain username, avatar, or UI state in memory/cache after the server session has ended. Conversely, the UI may appear logged out while the browser still sends an active old cookie.

Inspect actual network requests and server responses. Never treat component state or local flags as proof that the session ended.

## 6. Checking OP SSO sessions and RP-Initiated Logout

RP-Initiated Logout allows an RP to request that the OP terminate the user's session at the OP via `end_session_endpoint`, if supported by the OP.

Typical workflow:

1. RP identifies the OP/issuer bound to the current session.
2. RP invalidates the local session per policy.
3. RP redirects the browser to `end_session_endpoint`.
4. RP may include `id_token_hint` so the OP can identify the relevant session.
5. RP may include a registered `post_logout_redirect_uri` for returning after logout.
6. OP processes logout per policy and redirects the browser back to the permitted URI.

Conceptual example:

    GET /logout?
      id_token_hint=ID_TOKEN_HINT
      &post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Fsigned-out
      &state=LOGOUT_STATE

Actual parameters and support depend on OIDC RP-Initiated Logout and OP configuration. `id_token_hint` is a hint helping the OP identify the session, not an access token for calling APIs. `post_logout_redirect_uri` must be permitted by the OP; never use arbitrary user-supplied URLs.

### 6.1. If the OP session remains active

If the RP clears only local cookies without requesting OP logout, the next sign-in attempt can be silently completed by the OP via the active SSO session.

Check:

- Did the RP call the right `end_session_endpoint` for the current issuer?
- Does `post_logout_redirect_uri` match registration?
- Did the browser complete the redirect to the OP?
- Did the OP receive the proper `id_token_hint`/session context?
- Does OP policy preserve SSO sessions or log out only one client?
- Does the application immediately initiate a new authorization request right after logout?

If the product intends to preserve SSO for other applications, local RP logout may be intentional. The UI should clearly distinguish "Sign out of this app" from "Sign out of account/SSO."

### 6.2. Do not confuse OP logout with API token revocation

Ending an OP browser session does not automatically prove all access tokens were revoked. OP sessions, authorization grants, and access tokens are separate states. Handle each layer according to policy and authorization server capabilities.

## 7. Front-Channel Logout and Back-Channel Logout

A user may be signed into multiple RPs through the same OP. When the OP session ends, those RPs may need notification to invalidate their local sessions.

### 7.1. Front-Channel Logout

Front-Channel Logout uses the browser to load each RP's logout URI, typically via iframes or equivalent navigation.

Advantages:

- Involves the browser directly in signaling logout.
- Coordinates multiple RPs without the OP calling each backend directly.

Limitations:

- Depends on browser behavior, tabs, and iframe policies.
- Blocked or partitioned third-party cookies can prevent an RP from identifying the session.
- One unresponsive RP can make completion unpredictable.
- Browser loading an iframe must not be treated as proof that the backend invalidated the session.

### 7.2. Back-Channel Logout

Back-Channel Logout lets the OP send a Logout Token directly to the RP's back-channel logout URI. The RP validates the token and locates matching sessions to invalidate.

A Logout Token is a JWT defined by the OIDC Back-Channel Logout specification. The RP must verify issuer, audience, signature, timing, logout event claim, and spec constraints. The `sid` claim can identify a specific OP session; the `sub` claim can identify sessions for the subject per specification semantics.

The RP should:

- Accept Logout Tokens only from configured trusted issuers.
- Validate the JWT and logout event per specification.
- Match `sid`/`sub` against stored session indexes.
- Invalidate the exact session or session group.
- Handle duplicate requests idempotently.
- Log an audit event without storing the verbatim token.

### 7.3. Do not assume every RP supports logout propagation

If an RP has not registered or implemented front-channel or back-channel logout, the OP may have no standard way to notify the RP to end local sessions. Verify actual OP, RP, and product capabilities.

## 8. Checking refresh tokens

A common root cause is a refresh token remaining active after the UI logs out.

Verification procedure:

1. Identify which client holds the refresh token: BFF, backend, SPA, or native app.
2. Identify the storage location: credential store, secure storage, browser storage, or cache.
3. Verify whether logout deletes client-side credentials.
4. Verify whether logout calls the revocation endpoint or revokes the grant/token family.
5. Confirm the authorization server processed revocation per policy.
6. Test the old refresh token in a safe test environment and confirm rejection.
7. Check whether background jobs or other tabs are still sending refresh requests.

Never put refresh tokens into tickets, logs, or shared debugging tools. When reproducing, use dedicated test credentials and treat them as secrets.

### 8.1. Refresh-token rotation

If the OP/authorization server uses refresh-token rotation, each successful refresh issues a new token and invalidates the old one. Logout must revoke the token family or grant per policy.

When multiple refresh requests run concurrently:

- Request A may exchange the old token and receive a new token.
- Request B reusing the old token may trigger reuse detection.
- An in-flight refresh request may return a new token after logout has begun.

Clients should serialize refreshes per token family, apply atomic updates, and bind token sets to a session generation. On logout, mark the generation ended; discard any late-arriving refresh response and revoke the new token if one was issued.

### 8.2. A refresh token does not prove the RP session is active

An application may still hold a refresh token in a credential store while the RP session has been invalidated. Never automatically recreate an RP session solely because a refresh succeeded. An allowed token refresh never replaces verifying application session state and login policy.

## 9. Checking access tokens at the Resource Server

When the UI reports logged out yet APIs still return data, determine how the API authenticates requests.

### 9.1. Self-contained JWT access tokens

Resource servers can verify JWTs locally using public keys and validate:

- Signature and allowed algorithms.
- Issuer.
- Audience.
- Expiration (`exp`) and related timing claims.
- Permission scopes/claims.
- Token profile and API policy.

Without checking revocation status, a JWT remains valid until `exp`. Clearing browser cookies or revoking a refresh token does not alter the signature or claims of an already-issued JWT.

Mitigations to shrink the window:

- Use short access token lifetimes proportional to risk.
- Use introspection or revocation status checks when early termination is required.
- Use a denylist keyed by `jti`/grant/session reference when architecturally appropriate.
- Propagate logout/revocation events to resource servers.
- Check session/grant version on sensitive operations.

### 9.2. Opaque access tokens

Opaque tokens do not allow resource servers to read claims directly. APIs typically call an introspection endpoint or another agreed-upon state lookup mechanism on the authorization server.

The resource server must check `active` and relevant attributes such as scope, client, subject, audience, and expiration per policy. If introspection responses are cached too long, revoked tokens can remain accepted until cache expiration.

### 9.3. Token audience mismatch

An API should never accept an access token solely because its signature is valid. The token must carry an audience targeting that resource server. If a token for API A works on API B, that is an audience validation flaw enabling confused deputy or token substitution attacks.

### 9.4. Do not use ID tokens to test API permissions

ID tokens are for OIDC clients, not access tokens for resource servers. Calling APIs with an ID token is a credential classification bug; APIs require access tokens with appropriate audience and scopes.

## 10. RFC 7009 Token Revocation

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint where clients ask the authorization server to revoke tokens.

Conceptual request:

    POST /oauth2/revoke HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    token=REFRESH_TOKEN
    &token_type_hint=refresh_token

The client must authenticate using its registered method if required by the endpoint. `token_type_hint` is only a hint about token type; the authorization server still processes per specification and policy.

### 10.1. Revoking refresh tokens and access tokens

Authorization servers must support revoking refresh tokens and are recommended to support revoking access tokens. When revoking a token, the server may revoke related tokens within the same authorization grant per policy.

Never assume revoking a refresh token always invalidates every existing access token immediately. Behavior for related tokens depends on the authorization server, token format, and how resource servers verify status.

### 10.2. Revocation success does not prove all APIs stopped

The revocation endpoint can return success without disclosing whether the token was previously valid. This prevents turning the endpoint into a token-probing oracle.

After receiving success, still verify:

- Old refresh tokens no longer work.
- Related token families/grants are handled per policy.
- Resource servers know the access token was revoked if early cutoff before `exp` is required.
- Introspection and permission caches are invalidated as planned.

### 10.3. Do not send revocation requests to the wrong issuer

Every token belongs to a specific issuer and client context. Using the wrong revocation endpoint, client authentication, or token store can cause the request to miss the intended grant. Obtain the endpoint from trusted metadata/configuration for that issuer rather than inferring it from an unverified token.

## 11. RFC 7662 Token Introspection

Token Introspection (RFC 7662) lets protected resources query the authorization server for token state. The response normally contains `active` and may include scope, client, subject, audience, issuer, expiry, or other metadata per policy.

Workflow:

1. Resource server receives an access token.
2. Resource server sends the token to the introspection endpoint using appropriate client authentication.
3. Authorization server returns status and shareable metadata.
4. Resource server validates `active`, audience, scopes, expiry, and policy.
5. Resource server allows or denies the request.

Introspection keeps APIs closer to the authorization server's live token state than offline JWT checks alone. However, results may be cached. Longer cache TTLs widen the stale acceptance window after revocation.

Do not let public clients call the introspection endpoint in place of the resource server when the endpoint requires resource server credentials. Never log verbatim tokens in introspection requests.

## 12. Logout propagation and cache invalidation

In multi-API systems, logout must propagate state to components holding sessions or caches.

An architecture may combine:

- Back-channel logout from OP to RP.
- Revocation events from the authorization server to gateways/resource servers via a defined mechanism.
- Session invalidation events from the RP across instances.
- Cache invalidation for introspection results and authorization decisions.
- Session/grant versioning so incoming requests detect stale state.

Events should include:

- Unique event ID.
- Issuer/tenant.
- Protected subject reference or session identifier.
- `sid`, grant ID, or token family reference if appropriate.
- Timestamp and action type.
- Correlation ID.

Never put raw access tokens, refresh tokens, or session cookies on an event bus.

### 12.1. Events must be idempotent

Events may be delivered multiple times, out of order, or reprocessed on retry. Consumers must handle duplicate events cleanly without corrupting state.

For example, invalidating an already-invalidated session should not throw errors that stall a queue. Use event ID deduplication, terminal states, and atomic updates.

### 12.2. Outbox and retries

If an application updates its session database and publishes a logout event, the two operations may not succeed together. A transactional outbox or equivalent ensures the event is stored in the same transaction as the state change, then published and retried by a worker.

Do not report logout propagation complete until events are published or critical consumers acknowledge per the system's delivery guarantees. Distinguish "local session ended" from "logout propagated."

### 12.3. Cache TTL and risk windows

Suppose a resource server caches introspection results for 5 minutes. If a token is revoked right after an introspection call, the API may continue accepting the token until cache expiration unless an invalidation event arrives.

Select TTLs based on:

- Resource sensitivity.
- Acceptable time-to-take-effect for revocation.
- Load on the authorization server.
- Event emission capability and cache invalidation reliability.
- Behavior when the authorization server or event bus is unavailable.

## 13. Race conditions between logout and in-flight requests

Logout is a state transition that can race against active API calls or token refreshes.

Example:

1. Browser sends a refresh request.
2. User clicks logout in another tab.
3. Server invalidates the RP session and revokes the refresh token.
4. The in-flight refresh request succeeds or returns late.
5. Client writes the new token into storage, inadvertently reviving the session.

Mitigations:

- Bind token sets to a session generation/version.
- On logout, increment the generation or mark the session terminal before handling late responses.
- Serialize refresh operations per token family.
- Discard token responses if the session is already logged out.
- If a new token was already minted, revoke the new token/token family per policy.
- Never allow a refresh to create a new RP session.
- Stop background tasks and request queues bound to the session.

For in-flight API requests, define semantics explicitly: may a request authorized before logout finish, or must it abort? Sensitive operations should re-check session/grant state near commit time or use appropriate transactional controls.

## 14. Idempotent logout orchestration

A reliable logout workflow should coordinate steps sequentially and track per-step state.

Example state machine:

    ACTIVE
      |
      | user requests logout
      v
    LOGOUT_STARTED
      |
      | invalidate local RP session
      v
    LOCAL_SESSION_ENDED
      |
      | revoke refresh token / grant
      v
    CREDENTIALS_REVOKED
      |
      | OP logout and/or propagation
      v
    PROPAGATION_PENDING
      |
      | resource servers acknowledge or TTL policy applies
      v
    LOGOUT_COMPLETED

Error/retry states can be added per architecture. Never keep a local RP session active simply because the OP or one resource server is temporarily unreachable. End the local session immediately, then retry propagation/revocation steps and surface appropriate status.

### 14.1. Priority order

A generally sensible order:

1. Mark the local session inactive.
2. Clear cookies and client-side session state.
3. Stop refreshes and background work using that token set.
4. Send revocation requests for refresh tokens/token families.
5. Revoke access tokens if supported by the authorization server and required by policy.
6. Initiate OP logout if the user chose SSO logout.
7. Emit logout events to relevant gateways/APIs/RPs.
8. Record audit logs and track retry steps.

Exact order may vary if a protocol or architecture imposes specific requirements. The guiding principle is to invalidate local sessions before depending on remote components.

### 14.2. Idempotency

Users may click logout multiple times, browsers may retry, or events may be redelivered. Every step must be safe to re-run:

- Invalidating an already-expired session still leaves it in a terminal state.
- Revoking an already-revoked token does not restore it.
- Deleting cookies multiple times does not create a new session.
- Duplicate logout events do not invalidate unrelated sessions.
- Retrying OP logout never uses an unregistered redirect URI.

## 15. Symptom-based diagnostic runbooks

### Scenario A: Reloading the page still shows logged in

Check in order:

1. Does the browser still send the session cookie?
2. Does the cookie match name, host/domain, and path?
3. Was the server-side session record invalidated?
4. Do all application instances share the same session store?
5. Is the UI displaying stale cached state?

If the cookie persists: check the `Set-Cookie` deletion header and cookie scope. If the cookie is gone yet the server still treats the session as valid, check for another session identifier, separate bearer token, or auto-login logic.

### Scenario B: After logout, reopening the app auto-signs back in

Check:

1. Has the local RP session ended?
2. Is the OP SSO session still active?
3. Did the app call `end_session_endpoint`?
4. Does the new authorization request use `prompt=none` or silent authentication?
5. Does OP policy keep SSO sessions active for other RPs?

If the local session ended while the OP session stayed active, this may be expected SSO behavior. If users expect full SSO logout, implement the OP logout flow and clearly communicate scope.

### Scenario C: API still returns 200 after logout

Check:

1. Is the API request using the old access token?
2. Is the token still before `exp`?
3. Does the resource server verify JWTs offline or call introspection?
4. If using introspection, what is the current `active` status and cache TTL?
5. Does the API check audience, scopes, and revocation state?
6. Does the API gateway cache authorization decisions?

If the JWT is unexpired and the API checks only signatures/claims, this behavior may match current design. To enforce earlier revocation, introduce introspection, a denylist, event propagation, or shorter access token lifetimes.

### Scenario D: API rejects, then accepts again a few seconds later

Check:

- Was a refresh token used to fetch a new token?
- Does another tab or device hold a separate token set?
- Did an in-flight refresh return a token after logout?
- Did a token cache return the old or new token?
- Did a service create a new session from a refresh response?

Inspect session generation/version and refresh/revocation logs via correlation IDs. Never log real tokens.

### Scenario E: One device logs out, another device still calls APIs

Clarify whether the intent is logging out the current device or all devices. For single-device logout, another device's token family may legitimately remain valid per policy. For all-device logout, look up and revoke all sessions/token families associated with the subject, not just the current cookie.

### Scenario F: Back-channel logout sent, yet RP stays active

Check:

- Did the RP receive the request?
- Does the Logout Token have the right issuer, audience, and signature?
- Is the logout event claim valid?
- Do `sid`/`sub` match the session index stored by the RP?
- Did the consumer hit parsing errors, retries, or dead-letter queues?
- Was the session cache invalidated across every instance?

## 16. Root cause and verification table

| Root cause | Symptom | Evidence to check | Fix |
|---|---|---|---|
| Cleared UI state only | Reload restores session | Post-logout requests still have valid cookie/session | Invalidate server-side session |
| Wrong cookie deletion scope | Browser keeps sending cookie | `Set-Cookie` mismatches `Domain`/`Path`/host-only | Clear with exact name and scope |
| RP session store not invalidated | Old cookie still accepted | Session record remains `ACTIVE` | Invalidate record and sync caches |
| OP SSO session remains | Auto-login via redirect | OP still recognizes browser session | Use RP-Initiated Logout if SSO logout is desired |
| Refresh token unrevoked | New access token issued after logout | Token endpoint refresh succeeds | Revoke token family/grant and block refreshes |
| Unexpired JWT access token | API accepts old token until `exp` | Valid JWT, API skips revocation checks | Short lifetime or online revocation check |
| Stale introspection cache | API keeps using old `active=true` | Cache timestamp/TTL spans revocation time | Invalidate cache or reduce TTL |
| Logout event fails to reach API | Some instances keep accepting tokens | Event lag, consumer errors, dead-letter queue | Retries, outbox, and idempotent consumers |
| Wrong `sid`/`sub` mapping | Valid Logout Token deletes no sessions | Session index mismatches claims | Standardize keying by issuer and subject/session |
| Refresh race | New token appears after logout | Refresh response logged after logout timestamp | Session generation and atomic updates |
| Token cache uses wrong key | Token for another resource reused | Cache key omits audience/scope/tenant | Partition cache by permission context |
| Stale API authorization cache | Valid JWT/opaque token retains old rights | Cached policy decision | Invalidate policy cache/version |

## 17. Designing logout for web, BFF, and SPA

### 17.1. Web app / BFF

The browser holds an opaque session cookie; the BFF stores access tokens and refresh tokens server-side.

Logout must:

- Invalidate the RP session in the session store.
- Clear cookies with exact scope.
- Prevent the BFF from retrieving token sets from ended sessions.
- Revoke refresh tokens/token families per policy.
- Revoke access tokens if supported and required.
- Call OP logout if the user requested ending SSO.
- Emit events to session-dependent services.

Never send server-held tokens down to the browser solely to delete them via JavaScript.

### 17.2. SPA

An SPA may hold access tokens in memory or appropriate storage. Logout must:

- Clear tokens from memory and any storage used by the app.
- Clear UI/session state and block request queues from sending old tokens.
- Send refresh tokens to the revocation endpoint if the SPA is permitted and holds them.
- Notify other tabs via `BroadcastChannel` or equivalent, without treating client-side messages as a substitute for server revocation.
- Redirect to OP logout if required.

If XSS occurred, an attacker may already have copied tokens before logout. Therefore, logout does not replace incident response and revoking exposed credentials.

### 17.3. Multi-tab browser applications

Logging out in one tab does not automatically clear JavaScript memory in other tabs. Use cross-tab notifications to update UI and stop requests, with server-side session invalidation as the authoritative source.

Every tab must handle `401`/invalid session responses and never auto-refresh using revoked credentials.

## 18. Designing logout for native mobile

Native apps may store refresh tokens in secure storage and support multiple accounts or devices.

Logout must:

1. Mark the local account/session as logged out.
2. Stop background tasks, scheduled syncs, and request queues.
3. Delete access/refresh tokens from secure storage.
4. Call the revocation endpoint when online and required by policy.
5. Clear account-bound data/caches per retention policy.
6. If needed, open an external user-agent to the OP logout endpoint.
7. Handle the logout callback and avoid restoring old sessions.

If the device is offline, the app must still end the local session immediately. Record a pending revocation safely if possible, but never keep the app authenticated merely because the OP is unreachable.

When connectivity returns, process pending revocations per policy. If the refresh token was completely wiped before revocation could be sent, the design must consider keeping credentials securely only as needed to complete revocation or using server-side device session management.

## 19. Logout for service-to-service and workloads

Workloads typically lack browser sessions or OP SSO sessions. They may hold:

- Client credentials or workload identities.
- Access token caches.
- Refresh tokens if issued by the authorization server.
- Long-running jobs using tokens.
- Connection pools or downstream sessions.

When revoking workload access:

- Disable the workload identity or client credential per policy.
- Revoke refresh tokens/token families if present.
- Block new token issuance.
- Invalidate token caches.
- Notify resource servers/gateways.
- Stop or constrain running jobs.
- Rotate secrets/keys if credentials were compromised.

Never assume restarting a service revokes already-issued tokens. Resource servers may keep accepting valid tokens unless revocation checks are in place.

## 20. Security when collecting diagnostic evidence

Runbooks require enough data to correlate events without collecting secrets.

Recommended to log:

- Correlation ID/trace ID.
- Client ID and issuer.
- Pseudonymized subject reference where appropriate.
- Hashed session reference or internal non-credential ID.
- Protected `sid`, grant ID, or token family reference.
- Timestamps for logout, revocation request, revocation response, and event delivery.
- Resource server and audience.
- Token expiration timestamp, never the token value.
- Introspection status and cache age.
- Invalidation outcome per instance.

Do not log:

- Authorization codes.
- Verbatim access tokens or refresh tokens.
- Verbatim ID tokens or Logout Tokens.
- Active session cookies or active session identifiers.
- PKCE `code_verifier`.
- Client secrets, private keys, or bearer credentials.

If JWT analysis is required, use test tokens or payloads scrubbed of signatures/credentials and personal data under an approved secure process. Never paste production tokens into tickets, chats, or public decoders.

## 21. Defining criteria for successful logout

Avoid vague criteria like "redirected to the signed-out page." Define criteria by scope:

| Scope | Verification criteria |
|---|---|
| Local RP logout | Cookie cleared and server rejects old RP session |
| OP SSO logout | OP confirms/completes logout per flow and OP session cannot silently sign back in per policy |
| Refresh token revocation | Old refresh token cannot mint new tokens |
| Access token revocation | Resource server rejects old token at or before the policy-defined cutoff |
| Device logout | Device-bound tokens/sessions invalidated and app clears local credentials |
| Global logout | All RPs/devices/sessions/token families within defined scope handled or propagation status reported |

If resource servers accept JWTs until `exp`, access-token logout criteria must state the maximum remaining validity window rather than claiming instant revocation.

## 22. Test matrix for logout

| Scenario | Action | Expected result |
|---|---|---|
| Local RP logout | Log out, then replay old cookie | RP rejects old session |
| Cookie scope mismatch | Create same-named cookie on another path/domain | Verify leftover cookies cannot authenticate |
| OP SSO logout | Perform RP-Initiated Logout, then reopen app | No silent sign-in if policy requires ending OP session |
| Revoke refresh token only | Attempt refresh with old token | Token endpoint rejects |
| Unexpired JWT access token | Call API with old token right after logout | Behavior matches published TTL/revocation policy |
| Introspection token | Revoke, then introspect | `active` reflects status per cache/propagation policy |
| Stale cache | Revoke while cache TTL remains active | Invalidation event or TTL bounds acceptance window |
| Back-channel logout | Send valid Logout Token | RP invalidates matching session by `sid`/`sub` |
| Logout token with wrong issuer/audience | Send invalid token | RP rejects and writes safe audit log |
| Duplicate logout event | Deliver same event multiple times | Consumer handles idempotently |
| Refresh/logout race | Logout while refresh is in flight | Late token response does not restore session |
| Multi-tab | Logout in Tab A, request in Tab B | Tab B observes ended session and stops refreshing |
| Multi-device | Log out one device | Only the selected scope is revoked |
| Global logout | Revoke all sessions for user | All scoped sessions/token families are handled |
| Offline mobile logout | Device offline during logout | Local session ends immediately; pending revoke runs on reconnect |
| Workload revocation | Revoke workload identity | No new tokens issued and resource servers deny per policy |

## 23. Troubleshooting checklist

- [ ] Recorded the exact "still signed in" symptom and which requests still succeed.
- [ ] Identified whether RP session, OP session, access token, refresh token, or API cache remains active.
- [ ] Checked cookies for exact name, host/domain, path, and attributes.
- [ ] Confirmed server-side RP session was invalidated.
- [ ] Confirmed all instances share session state or receive invalidations.
- [ ] Confirmed whether OP logout ran or only local logout ran.
- [ ] Checked refresh tokens/token families and background refreshes.
- [ ] Checked access token type, audience, expiration, and validation mode.
- [ ] If using introspection, checked active state and cache TTL.
- [ ] If using offline JWTs, determined the post-revocation validity window.
- [ ] Checked Front-Channel/Back-Channel Logout and `sid`/`sub` mapping.
- [ ] Checked event delivery, retries, dead-letter queues, and consumer lag.
- [ ] Checked races between refreshes, in-flight requests, and logout.
- [ ] Confirmed logout does not recreate an RP session from late refresh responses.
- [ ] Checked token caches and authorization decision caches.
- [ ] Used correlation IDs and protected references; collected no real tokens.
- [ ] Defined success criteria per logout scope.
- [ ] Tested multi-tab, multi-device, offline mobile, and multi-instance scenarios.

## 24. Practice exercises

1. A user logs out of the RP, yet returning to the app signs them back in automatically. Diagram the RP session, OP session, and authorization request sequence to find the cause.
2. The browser cleared its cookie, yet API requests still succeed using a Bearer token. List the verification steps on the resource server side.
3. An old refresh token still mints new access tokens after logout. Design a revocation workflow and verification tests.
4. An API uses JWT access tokens and verifies only signatures and `exp`. Why are unexpired tokens still accepted after revocation? Propose three ways to shrink this window.
5. The authorization server revokes a token, yet the API gateway caches introspection for 10 minutes. Calculate the maximum acceptance window under this design and propose improvements.
6. The OP sends a valid Back-Channel Logout Token, yet the RP finds no matching session. Which `sid`, `sub`, issuer, or client mapping mismatches should be checked?
7. A refresh request started before logout, but its response arrives afterward. Design session generations to prevent writing new tokens into an ended session.
8. A user selects "Log out of all devices." Identify all sessions, token families, background tasks, and API caches that must be handled.
9. A mobile device is offline when the user logs out. Design safe local logout and pending revocation.
10. Write acceptance criteria distinguishing local logout, OP logout, refresh-token revocation, and access-token revocation.

## 25. Key terms to remember

| Term | Meaning |
|---|---|
| RP session | Login session at the relying party application |
| OP SSO session | Single sign-on session at the OpenID Provider |
| RP-Initiated Logout | RP requests the OP to end the session via `end_session_endpoint` |
| Front-Channel Logout | Logout propagation through the browser/front channel |
| Back-Channel Logout | OP sends a Logout Token directly to the RP |
| Logout Token | JWT announcing logout per OIDC Back-Channel Logout |
| `sid` | Session identifier in OIDC context when used |
| Access token | Credential for calling resource servers |
| Refresh token | Credential for requesting new access tokens per grant/policy |
| Token Revocation | Mechanism for clients to ask the authorization server to revoke tokens per RFC 7009 |
| Token Introspection | Mechanism for resource servers to query token status per RFC 7662 |
| Cache invalidation | Ensuring caches stop serving stale state data |
| Token family | Group of refresh tokens linked across rotation/grant |
| Session generation | State version used to prevent stale responses from restoring logged-out sessions |
| Logout propagation | Communicating logout status to relevant RPs/APIs/services |
| Idempotency | Safe repeated execution of an operation without side-effect corruption |
| Confused deputy | A privileged component tricked into misusing authority on behalf of a caller |

When logout fails to terminate all sessions or API access, locate which state remains alive before applying a fix. RP sessions, OP SSO sessions, refresh tokens, access tokens, and resource server caches each have their own lifecycles. Terminate local sessions first, then coordinate OP logout, token revocation, logout propagation, and cache invalidation per policy. Finally, verify using requests carrying old credentials against clear criteria for each logout scope—never declare success solely because the UI navigated to a signed-out page.
