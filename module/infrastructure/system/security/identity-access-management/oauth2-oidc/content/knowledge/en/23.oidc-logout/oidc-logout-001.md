# Application Logout and Provider Logout

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and explore authorization code, PKCE, scope, access token, ID token, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson explains the difference between **logging out of an application (Relying Party - RP)** and **logging out of an OpenID Provider (OP)**. Logging out of an application does not automatically terminate the login session at the OP. Conversely, terminating the session at the OP does not guarantee that every application has cleared the user's local session.

To handle this properly, the following states must be separated:

- Local session of the RP application.
- Login session at the OP.
- Issued access tokens and refresh tokens.
- Sessions of other RPs using the same OP.
- Login states in other tabs, devices, or browsers.

OIDC provides RP-Initiated Logout, Front-Channel Logout, and Back-Channel Logout mechanisms to coordinate logout between the RP and the OP. These mechanisms have different goals and limitations; one should not assume a single logout notification will automatically delete every token or terminate every session across all devices.

After this lesson, learners can:

- Distinguish between local logout, OP logout, and single logout.
- Design a secure local logout workflow.
- Initiate RP-Initiated Logout using appropriate OIDC metadata and parameters.
- Understand the roles of `id_token_hint`, `post_logout_redirect_uri`, and `state`.
- Distinguish Front-Channel Logout from Back-Channel Logout.
- Verify a Logout Token and map logout notifications to the correct session.
- Coordinate session invalidation, token revocation, and cookie deletion.
- Defend against logout CSRF, replay, session mix-up, and post-logout redirect vulnerabilities.

The scope covers general protocol and security architecture for web apps, SPAs, BFFs, mobile/native apps, and services. Java-, Spring-, or Spring Security-specific guidance is excluded.

## 2. Which Sessions Exist?

After an OIDC login, multiple independent session states may exist:

| State | Where Managed | Example |
|---|---|---|
| RP session | Third-party application | Session cookie of shop.example.com |
| OP session | OpenID Provider | Login cookie at login.example.com |
| API authorization | Authorization server and resource server | Access token, refresh token, consent state |
| Sessions at other RPs | Each independent application | Mail, CRM, and portal all logged in via one OP |
| Sessions on other devices | Browser/app on that device | Laptop and phone logged into the same account |

Example: Alice logs into the portal using the company's OP. The portal verifies the ID token and creates its own RP session. Alice then opens mail and CRM; each application creates its own session. If Alice only logs out of the portal, the portal's session cookie may be deleted while the OP, mail, and CRM sessions still exist.

If Alice logs out of the OP, the OP terminates its session according to policy. Other RPs only know about this event if they are configured with a coordinated logout mechanism and receive a valid notification. One RP cannot delete cookies belonging to another RP's domain or the OP's domain.

## 3. Local Logout: Logging Out of the RP Application

Local logout terminates the session of the current application. This is the operation the application can control directly.

A server-side local logout flow typically consists of:

1. Identify the current session from the supported session cookie or credential.
2. Validate the logout request against CSRF and session binding policies.
3. Mark the RP session as revoked/terminated in the session store.
4. Delete or invalidate token records bound to the session according to policy.
5. Revoke the refresh token or related tokens if the application has permission and policy requires it.
6. Send `Set-Cookie` to delete the session cookie with the matching name, `Path`, `Domain`, and corresponding attributes.
7. Redirect the user to a logout confirmation page or a public page.
8. Write an audit event that does not contain the session ID or tokens.

### 3.1. Server-Side Invalidation Before Deleting the Cookie

Deleting the cookie only in the browser is not sufficient. A stolen copy of the cookie can still be sent from another device if the server still accepts the corresponding session record.

The server must invalidate the session ID in the session store. For distributed sessions, the revocation state must be shared across instances. If caching is used, cache invalidation must be fast enough for the application's risk level.

### 3.2. Deleting Cookies Properly

A cookie is only deleted by the browser when the response sets the cookie again with the same name and matching `Domain`/`Path` scope, with an expired date or `Max-Age` set to 0.

Example:

    Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax

The attributes in the example must match the created cookie. With the `__Host-` prefix, the cookie must have `Secure`, `Path=/`, and no `Domain`. If the original cookie used a different `Path` or `Domain`, the cookie deletion response must target that exact scope.

### 3.3. Logout Must Prevent CSRF

An external website may try to force the user's browser to send a logout request to the application. This is logout CSRF: the victim is logged out unintentionally, which can cause disruption or enable certain subsequent wrong-account login scenarios.

Countermeasures:

- Use `POST` for state-changing logout operations.
- Apply a CSRF token or an appropriate anti-request-forgery mechanism.
- Validate `Origin`/`Referer` according to policy when feasible.
- Configure `SameSite` for the session cookie as an additional layer.
- Do not perform logout via an uncontrolled `GET` request alone.

Do not rely solely on `SameSite` or CORS to protect the logout endpoint.

## 4. How Do RP Logout and OP Logout Differ?

| Action | Ends Current RP Session? | Ends OP Session? | Impact on Other RPs? |
|---|---|---|---|
| Local logout | Yes, if the server invalidates the session | Not necessarily | Not directly |
| RP-Initiated Logout | RP should end or mark the session per its workflow while redirecting to the OP | OP is requested to end the session | Can coordinate via front/back-channel if configured |
| Direct OP logout | Not automatically if the RP does not receive a notification | Yes | Logout-integrated RPs may receive a notification |
| Back-Channel Logout | RP receives a server-to-server notification and invalidates matching sessions | Usually part of the OP logout workflow | Can affect multiple registered RPs |
| Front-Channel Logout | RP is redirected/embedded in the browser to perform logout | Usually initiated by the OP | Depends on browser and cookie policy |

Logging out of the RP is critical for protecting local data. Logging out of the OP is a separate operation that may require redirecting the browser to the OP's endpoint. Both must be coordinated according to the application's design.

## 5. RP-Initiated Logout

RP-Initiated Logout allows the application to request the OP to terminate the login session. The OP publishes the logout endpoint in the OpenID Provider Configuration, typically via the metadata field named `end_session_endpoint`.

High-level workflow:

1. The RP determines that the user requested logout from a valid session.
2. The RP stores the necessary information for the logout transaction, including a random `state` if returning to the application is needed.
3. The RP may terminate the local session before redirecting, or mark the session as logout-pending by design to prevent continued resource access.
4. The RP redirects the browser to the OP's `end_session_endpoint`.
5. The RP sends supported parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state`.
6. The OP processes the request, potentially prompting the user for confirmation or executing logout according to policy.
7. The OP redirects the browser back to the registered `post_logout_redirect_uri` if the request and policy are valid.
8. The RP verifies the returned `state`, then displays the result or a public page.

The RP must retrieve `end_session_endpoint` from the metadata of a trusted issuer. Never accept an arbitrary logout URL from a query parameter, user input, or an unverified token.

### 5.1. `id_token_hint`

`id_token_hint` is an ID token previously issued by the OP, sent by the RP as a hint about the session/user to log out. It helps the OP identify the session context the RP is requesting to terminate.

Notes:

- Only send an ID token belonging to the verified issuer and client.
- Do not use an access token in place of `id_token_hint`.
- Do not expose the ID token in unprotected URL logs or analytics.
- Do not treat `id_token_hint` as sole proof that the person currently using the browser is the subject of the token.
- The OP may have its own policy regarding accepting an expired ID token as a hint; the RP must follow the specification and the OP's documentation.

The ID token hint is sensitive data. Avoid storing or transmitting it more broadly than necessary.

### 5.2. `post_logout_redirect_uri`

`post_logout_redirect_uri` is the address the OP is requested to redirect the browser back to after logout. To prevent open redirects, this URI must be pre-registered with the OP for the corresponding client and must match according to the OP's registration rules.

Do not:

- Accept an arbitrary URI from the user and pass it directly to the OP.
- Use broad wildcards for domains or paths without a secure policy.
- Allow URLs outside the registered list.
- Rely on a URL using HTTPS as a reason to skip registration checks.

If no valid redirect URI is present, the OP may display a default logout page or reject the redirect according to policy.

### 5.3. `state`

`state` is a random value generated by the RP before redirecting to the OP. If the OP returns `state` along with the logout result, the RP matches it against the pending transaction to bind the response to the initial request.

`state` should be:

- Sufficiently random and unpredictable.
- Bound to the initiated browser/session transaction.
- Short-lived and single-use.
- Free of access tokens, refresh tokens, session IDs, or sensitive data.
- Verified before processing the callback content.

Do not use `state` as an arbitrary URL or as a place to store unencrypted user information.

### 5.4. Example Logout Request

Illustrative redirect request:

    GET https://login.example.com/oidc/logout
        ?id_token_hint=ID_TOKEN
        &post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Flogged-out
        &state=RANDOM_LOGOUT_STATE

Actual endpoints and parameters must be obtained from the OP's metadata and configuration. This example only illustrates the general format; do not hardcode another provider's endpoint across all environments.

## 6. Handling the Post-Logout Callback

When the OP redirects the browser back to the RP:

1. The RP receives the callback at the registered URI.
2. The RP looks up the logout transaction by `state`.
3. The RP verifies that `state` matches, is unexpired, belongs to the right browser/session context, and has not been used.
4. The RP marks the transaction as completed.
5. The RP displays the logged-out page or a public page.

Do not recreate a login session just because the callback succeeded. Do not treat the callback as proof that all other RPs or all tokens have been revoked.

If `state` is missing or mismatched, do not process the response as a valid logout transaction. The RP may display a locally completed logout status if it already invalidated the local session before redirecting, but must not trust an invalid callback to perform other security actions.

## 7. Front-Channel Logout

Front-Channel Logout allows the OP to request that an RP perform logout via the user's browser, typically by navigating to or loading an RP URL inside an iframe on the OP's logout page.

The OP and RP must register the appropriate front-channel endpoint. Per the Front-Channel Logout specification, the OP sends the `iss` parameter and, when specific session identification is needed, `sid` to the registered endpoint via the browser. The `frontchannel_logout_session_required` configuration indicates whether the RP requires the OP to provide `sid`. If `sid` is absent, the RP must apply a broader logout scope per the registration contract, scoped to sessions associated with that issuer; do not delete sessions belonging to other issuers.

### 7.1. How It Works

1. The user logs out at the OP.
2. The OP identifies the RPs that participated in the session and support front-channel logout.
3. The OP loads each RP's logout endpoint in the browser, usually via an iframe.
4. The RP receives the notification and attempts to identify the related session.
5. The RP invalidates the matching session and cleans up browser-side state if possible.

### 7.2. Limitations of Front-Channel

Front-channel depends on the browser and cookie policies:

- Third-party cookie blocking may prevent the RP from reading the session cookie inside the iframe.
- Tracking prevention or extensions may block iframes/requests.
- The browser may close the tab or disconnect before all RPs finish.
- An RP may be unresponsive or its endpoint may fail.
- A notification reaching only the current browser does not automatically delete sessions on other devices.

Therefore, front-channel is useful for coordinating browser-side state, but should not be the sole mechanism if the application requires reliable logout across multiple servers/instances.

### 7.3. Source Verification and Impact Scoping

Do not wipe the entire session store just because a `GET` request hit the front-channel endpoint. The RP must check the issuer and session identifier per the specification, and scope the operation to the corresponding session.

If the exact session cannot be identified, handle it according to a pre-designed safe policy; do not use unverified `sid` or `sub` parameters as a condition to delete accounts or business data.

## 8. Back-Channel Logout

Back-Channel Logout allows the OP to send logout notifications directly from server to the RP's server, independent of an open browser. This is the more suitable mechanism for server-side session invalidation when a user logs out of the OP or when the OP terminates a session per policy.

The OP sends an HTTP `POST` to the RP's registered `backchannel_logout_uri`, with the Logout Token in the `logout_token` form parameter per the specification. A Logout Token is a JWT defined by the Back-Channel Logout specification, not an access token, and must not be sent to resource APIs.

### 8.1. Key Claims of the Logout Token

The Logout Token must be validated against the profile, including:

| Claim | Role |
|---|---|
| `iss` | Issuer must be an OP trusted by the RP |
| `aud` | Must include the RP's client ID |
| `iat` | Issued-at time; RP checks freshness per policy |
| `jti` | Unique identifier for replay protection |
| `events` | Must contain the event with URI name **http://schemas.openid.net/event/backchannel-logout** |
| `sid` | Session ID at the OP to identify a specific session if present |
| `sub` | Subject to identify the user's sessions if used per profile |

The Logout Token must contain `sid` or `sub` per specification rules; if both are present, the RP can use them to determine the exact session scope. The Logout Token must not contain `nonce`. The RP must reject tokens containing `nonce` because `nonce` does not belong to the logout token profile.

The `typ` header must carry the value **logout+jwt** per the Back-Channel Logout specification. The signature must be verified against the trusted OP's key set. Do not use an access token validator to verify a Logout Token.

### 8.2. Verifying the Logout Token

The RP must:

1. Accept Logout Tokens only at the registered back-channel endpoint.
2. Verify the signature using keys from the configured OP's JWKS.
3. Verify `iss` matches the OP.
4. Verify `aud` contains the RP's client ID.
5. Check `iat` and limit token age per policy.
6. Check that `jti` has not been processed previously to prevent replay.
7. Check that `events` contains the key **http://schemas.openid.net/event/backchannel-logout** with an event object value per specification.
8. Verify that `sid` or `sub` is present and `nonce` is absent.
9. Find the matching RP sessions and invalidate the exact scope.
10. Record the processed `jti` atomically.

Do not use `sid` or `sub` to take action if the token has not been verified. Do not accept a Logout Token solely because its signature is valid while skipping issuer/audience/events checks.

### 8.3. Mapping `sid` and `sub` to RP Sessions

When creating an RP session after OIDC login, the RP should store an appropriate mapping:

    RP session:
      local_session_id
      issuer
      subject
      op_sid
      client_id
      created_at
      status

When receiving a Logout Token:

- If `sid` is present, find RP sessions belonging to that issuer and OP session ID.
- If only `sub` is present, process the scope of the subject's sessions per Back-Channel Logout rules and application policy.
- Always scope by issuer and client registration.
- Do not look up solely by `sub` globally because subject is only unique within an issuer.
- Do not delete sessions of another issuer that happen to share the same `sub` string.

The mapping must be created from a verified ID token and a valid login transaction. Never trust `sid`/`sub` sent by the browser.

## 9. Replay Protection for Logout Notifications

A replayed valid Logout Token can cause the RP to repeat logout operations or generate load. The RP should store processed `jti` values for an appropriate duration matching token age and anti-replay policy.

Design:

- Key the replay cache by issuer + client ID + `jti`.
- Perform `jti` checking and recording atomically.
- Retain records long enough so the token cannot be accepted again within its validity window.
- Rate-limit the endpoint and restrict request size.
- Do not write raw Logout Tokens to logs.

Logout is an operation that can be made idempotent: if a session has already ended, receiving the valid logout notification again should not restore the session or cause cascading errors. Nevertheless, replay detection remains necessary to protect the endpoint and distinguish new requests from replayed tokens.

## 10. Local Logout, OP Logout, and Token Revocation

Logout and token revocation are related but not synonymous:

| Operation | What Is Changed? | What Does Not Happen Automatically? |
|---|---|---|
| RP local logout | Current application session is invalidated | OP session and tokens may still remain |
| RP-Initiated Logout | RP requests the OP to end the session | Issued tokens are not necessarily revoked |
| OP logout | Login session at the OP ends per policy | RP sessions do not automatically disappear without a logout notification |
| Refresh token revocation | Revoked refresh token cannot be used to obtain new tokens | Issued JWT access tokens may remain valid until `exp` |
| Access token revocation | Token is rejected if the resource server has an appropriate state-check mechanism | Any API not checking state will not immediately know |
| Back-Channel Logout | RP receives notification and invalidates matching sessions | Does not automatically replace token revocation at the authorization server |

### 10.1. Why Must the Local Session Be Invalidated Independently?

An RP may have created a session cookie and session record after login. If it only redirects to OP logout without invalidating the local session, the user can return to the RP with the old cookie and remain logged in.

Therefore, the RP should have a clear local logout workflow, independent of whether the OP is available. A minimal logout transaction can be kept to complete the redirect/callback, but access to resources must be blocked as soon as the local session has been terminated.

### 10.2. Why Is Revoking the Refresh Token Not Enough?

Refresh token revocation prevents the client from obtaining new access tokens with that refresh token. An already-issued JWT access token may continue to be accepted by resource servers until expiration if the servers only check the signature and time claims.

If fast access token revocation is required:

- Use opaque tokens with introspection if the architecture supports it.
- Use a denylist or appropriately synchronized revocation state.
- Use short-lived access tokens to reduce the risk window.
- Consider sender-constrained tokens based on authorization server/resource server capabilities.

Do not claim that logout has revoked all access tokens if the system lacks a mechanism to enforce that.

## 11. Multi-Device and Multi-Session Logout

Users may be logged in across multiple devices, browser profiles, or applications. Logging out at one RP usually terminates only the current session. The OP may support terminating one session or all sessions, depending on the OP's features and policies.

A sound session management design should:

- Allow users to view active sessions/devices if supported by the product.
- Allow terminating the current session or all sessions according to permissions and policy.
- Bind RP sessions to `issuer`, `subject`, and `sid` when available.
- Handle Back-Channel Logout to update the session store.
- Provide a mechanism to revoke the corresponding refresh token/token family.
- Never use `sub` alone as a global key across issuers.
- Send security notifications to users upon unusual logout/revocation events if appropriate.

If the OP does not support federated logout, the application must still terminate its local session and provide revocation/re-authentication capabilities within the scope it controls.

## 12. Web Apps, SPAs, and BFFs

### 12.1. Web App / BFF

With a BFF, the backend holds the RP session and tokens. When the user logs out:

1. The backend validates the logout request and checks CSRF.
2. The backend invalidates the local session.
3. The backend deletes the session cookie using an appropriate `Set-Cookie`.
4. The backend handles refresh token revocation per policy.
5. If the user chooses to log out of the OP, the backend redirects the browser to `end_session_endpoint` with registered parameters.
6. The backend verifies `state` when the browser returns.

A BFF can receive Back-Channel Logout directly and invalidate session records without needing a browser. This reduces reliance on third-party cookies and iframes.

### 12.2. SPA

An SPA can use an OIDC client library to perform RP-Initiated Logout and redirect the browser to the OP. The SPA must still clear local state, but if refresh tokens or session state reside in a backend/BFF, session termination must be confirmed by the backend.

Do not merely delete data in `localStorage` and claim the OP session has ended. The browser may still retain the login cookie at the OP, and the next login could happen silently.

If the SPA holds tokens in the browser, it must handle clearing tokens from memory/storage, revoking refresh tokens where possible, and protecting logout requests against CSRF or open redirects.

### 12.3. Mobile / Native

Native apps can open the system browser to perform OP logout. OP cookies belong to the browser/user-agent and do not necessarily reside in the app's private cookie jar.

The application needs to:

- Clear the local app session and credentials in secure storage per policy.
- Perform OP logout via a trusted endpoint if the user chooses to log out of the provider.
- Not assume clearing app data deletes the OP's browser session.
- Handle callbacks using registered redirect URIs/deep links and transaction-bound `state`.
- Support session or refresh token revocation when possible.

Closing the browser or app is not proof that logout has completed.

## 13. Protecting Post-Logout Redirects and Navigation

Logout often involves cross-domain redirects, making open redirect a significant risk.

Countermeasures:

- Only use `end_session_endpoint` from trusted OP metadata.
- Only use `post_logout_redirect_uri` values registered for the client.
- Verify `state` on callback.
- Never accept target URLs from uncontrolled query parameters.
- Never place tokens or session IDs in callback URLs.
- Never display private data on the logged-out page.
- Use HTTPS for endpoints and redirect URIs.

If the OP does not return a callback or the user closes the browser, local logout must still complete. Do not keep the old session alive just waiting for an OP response.

## 14. Error Handling and Asynchronous States

Logout involves multiple systems, so partial failures can occur:

| Scenario | Handling |
|---|---|
| RP local session invalidated, but OP endpoint fails | Keep local logout complete; notify that OP logout is unconfirmed if needed |
| OP logout succeeds, but callback is lost | Do not restore RP session; prompt user to continue from a public page |
| RP back-channel endpoint temporarily fails | OP may retry per policy; RP needs an idempotent handler and telemetry |
| Front-channel iframe blocked by browser | Do not rely on front-channel as the sole mechanism; use back-channel if available |
| Refresh token revoked successfully, but access token still valid | API enforces access-token validation/revocation policy |
| Logout Token replayed | Reject already-processed `jti` and log the event |
| `sid` not found in RP session store | Handle idempotently, log reference, and do not delete other sessions |
| Invalid or expired callback `state` | Do not trust callback; keep completed local logout intact |

Never automatically log the user back in after logout simply because a background request was still in flight. Pending requests must receive the session-terminated status and stop processing.

## 15. Data Model and Event Processing

A conceptual model:

    rp_session:
      local_session_id
      issuer
      subject
      op_sid
      client_id
      status
      created_at
      terminated_at

    logout_transaction:
      transaction_id
      browser_session_reference
      state_hash
      issuer
      created_at
      expires_at
      status

    processed_logout_token:
      issuer
      client_id
      jti
      iat
      processed_at

Constraints:

- RP session mapping is created from a verified ID token.
- Subject is always interpreted within the issuer scope.
- Logout transactions are time-bounded and single-use.
- Logout Token `jti` is stored per issuer/client for replay protection.
- Logout handling is idempotent.
- A terminated session must not revert to active due to stale callbacks or requests.
- Do not store raw ID tokens, Logout Tokens, or access tokens in audit records.

Conceptual pseudocode for Back-Channel Logout:

    function handleBackChannelLogout(jwt):
        claims = verifyLogoutToken(
            jwt,
            trustedIssuer = configuredIssuer,
            expectedAudience = registeredClientId
        )

        require claims.events contains backchannelLogoutEvent
        require claims.iat is within accepted time window
        require claims.jti exists
        require claims.nonce is absent
        require claims.sid exists OR claims.sub exists

        atomically:
            if jtiAlreadyProcessed(claims.iss, clientId, claims.jti):
                return ALREADY_PROCESSED

            markJtiProcessed(claims.iss, clientId, claims.jti)

            sessions = findSessions(
                issuer = claims.iss,
                sid = claims.sid,
                sub = claims.sub,
                clientId = clientId
            )

            invalidateMatchingSessions(sessions)

        return ACCEPTED

The pseudocode illustrates logic only. Signature, claim, event URI, and token condition verification must use a trusted OIDC/JOSE library and comply with the Back-Channel Logout specification.

## 16. Common Implementation Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Only deleting the browser cookie | Stolen session ID may still be accepted by the server | Invalidate the session record server-side |
| Treating local logout as OP logout | User still has an active OP session and can silently log back in | Clearly separate both actions and UI flows |
| Assuming OP logout clears all RP sessions | Other apps may retain sessions if they receive no notification | Use front/back-channel logout and local session handling |
| Treating refresh token revocation as instant access token revocation | JWT access tokens may remain valid until `exp` | Use introspection/denylist or appropriate token lifetimes |
| Using user-supplied redirect URIs | Open redirect or post-logout phishing | Only use registered URIs |
| Skipping `state` verification | Logout callbacks can be forged or mismatched to transactions | Random, session-bound, single-use `state` |
| Using an access token as `id_token_hint` | Wrong credential type and potential token exposure | Use a valid ID token belonging to the exact RP |
| Accepting Logout Token based solely on signature | Tokens from wrong issuer/audience or wrong event can terminate sessions | Validate the full Logout Token profile |
| No `jti` replay protection | Logout notifications can be replayed | Store processed `jti` per issuer/client |
| Deleting all sessions by `sub` alone | May delete sessions of another issuer or client | Scope by issuer, client, and `sid`/`sub` |
| Relying exclusively on front-channel iframes | Browsers may block cookies or iframes | Use back-channel and local invalidation |
| GET logout without CSRF defense | External sites can force users to log out | Use POST, CSRF tokens, Origin checks, and appropriate `SameSite` |

## 17. Logout Implementation Checklist

- [ ] Distinguish local RP logout from OP logout in both UX and server-side handling.
- [ ] Local logout invalidates the session record before deleting the cookie.
- [ ] Cookies are deleted with the exact name, `Domain`/`Path`, and attributes.
- [ ] Logout endpoint has CSRF protection; do not mutate state on arbitrary `GET` requests.
- [ ] OP `end_session_endpoint` is obtained from trusted issuer metadata.
- [ ] `id_token_hint` is an ID token from the right issuer/client, not an access token.
- [ ] `post_logout_redirect_uri` is pre-registered and matches OP policy.
- [ ] `state` is random, bound to the browser transaction, expiring, and single-use.
- [ ] Callbacks do not restore already-terminated local sessions.
- [ ] Front-Channel Logout checks issuer/session and accounts for third-party cookie restrictions.
- [ ] Back-Channel Logout verifies `typ=logout+jwt`, signature, `iss`, `aud`, `iat`, `jti`, event URI, `sid`/`sub`, and absence of `nonce`.
- [ ] `jti` has replay protection via atomic storage.
- [ ] RP session mapping is bound to verified issuer, client, and `sid`/`sub`.
- [ ] Logout handling is idempotent and does not delete unrelated sessions.
- [ ] Token revocation is separated from session invalidation.
- [ ] There is a plan to handle still-valid access tokens after refresh token revocation.
- [ ] Multi-device/session scenarios are managed per clear policy.
- [ ] Logs/audits do not contain raw cookies, session IDs, ID tokens, Logout Tokens, or access tokens.
- [ ] Telemetry and tests cover partial failures, replay, state mismatch, and browser cookie restrictions.

## 18. Practice Exercises

1. Alice logs out of the portal but can still open mail without re-entering her password. Explain which states have terminated and which still exist.
2. An application only deletes the cookie without invalidating the session store. Analyze the risk if the cookie was stolen beforehand.
3. Design an RP-Initiated Logout request with `id_token_hint`, `post_logout_redirect_uri`, and `state`. State the trusted sources for the endpoint and redirect URI.
4. The OP sends a Back-Channel Logout Token containing `sid` but no `sub`. Which sessions must the RP locate and invalidate?
5. A Logout Token has a valid signature, but `aud` does not contain the RP's client ID. Explain why it must be rejected.
6. A browser blocks third-party cookies, preventing the front-channel iframe from reading the session cookie. Propose supplementary mechanisms.
7. The refresh token has been revoked, but the JWT access token has not expired. Describe ways the resource server can reduce the token usage window.
8. Two Back-Channel Logout requests with the same `jti` arrive concurrently. Design a replay cache and session invalidation flow to process them atomically.

## 19. Key Terminology

| Term | Meaning |
|---|---|
| RP | Relying Party, an application using OIDC |
| OP | OpenID Provider, the party that authenticates users and issues ID tokens |
| Local logout | Terminating the local session at the RP |
| RP-Initiated Logout | RP requesting the OP to terminate a session |
| Front-Channel Logout | OP coordinating logout via the browser |
| Back-Channel Logout | OP sending a Logout Token directly to the RP's server endpoint |
| `end_session_endpoint` | Logout endpoint published by the OP in metadata |
| `id_token_hint` | ID token sent as a hint for the session to log out |
| `post_logout_redirect_uri` | Registered URI for the OP to redirect the browser after logout |
| `state` | Value binding the logout response to the initial transaction |
| Logout Token | JWT announcing logout per the Back-Channel Logout specification |
| `sid` | Session identifier managed by the OP |
| `jti` | JWT ID, supporting replay protection |
| Session invalidation | Invalidating a session on the server side |
| Token revocation | Revoking tokens via mechanisms supported by the authorization server |
| Logout CSRF | Attack forcing a browser to send an unintended logout request |

OIDC logout is a coordinated process across the RP's local session, the login session at the OP, and issued credentials. Local logout must invalidate the application's session even if the OP does not respond. RP-Initiated Logout requests the OP to terminate its session; Front-Channel and Back-Channel Logout notify other RPs. Token revocation remains a separate operation. Properly distinguishing these states and verifying all callbacks/logout notifications prevents retaining stale sessions, deleting the wrong sessions, or claiming broader logout than the system actually completed.
