# Logout Endpoint

Logging out is the operation of ending or terminating the right to use an authenticated session. A "Log out" button in the UI is only the starting point; the system must handle the server-side session, cookies, access tokens, refresh tokens, and related sessions according to the authentication model in use. If information is only deleted in the browser while credentials remain valid, someone else can continue using the left-behind session or token.

A **logout endpoint** is an endpoint or protocol flow called by a client to terminate a login session, revoke credentials, or request an identity provider to end a federated session. It is an important interaction point within the **session and token attack surface** of module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**. This endpoint must be inventoried as a security function impacting identity, session state, and access rights.

A good logout design clearly specifies which session is terminated, which credentials are invalidated, whether the logout scope is the current application or the entire federated login system, and what state the client receives upon completion. Behavior must be consistent across web, mobile, APIs, identity providers, and distributed services.

## 1. What is a Logout Endpoint?

A logout endpoint receives a request from a logged-in client and performs the steps needed to terminate the session or revoke credentials. Depending on the architecture, the endpoint may:

- Invalidate the session ID in the server-side session store.
- Clear or expire cookies containing the session identifier.
- Revoke the refresh token or token family.
- Mark the access token as revoked if the system supports token state checking.
- Delete authentication credentials stored on the device or inside the client application.
- End the login session at the identity provider or federated login service.
- Record the logout event and return the result to the client.

Logout may be an internal application endpoint, a token revocation API, an OpenID Connect Provider end-session endpoint, or a coordinated sequence across multiple components. Do not assume that every application has a single logout URL or that calling it automatically ends every session across every service.

### Distinguishing Logout Scopes

| Scope | Meaning | Example |
|---|---|---|
| Local application logout | Ends the session at the current application | Clearing the session of an e-commerce site |
| Device/session logout | Ends a specific session or device | Logging out a session on a lost laptop |
| All-sessions logout | Ends all sessions of an account in an application or tenant | User selects "Log out from all devices" |
| Token revocation | Revokes a refresh token, token family, or credential | Revoking refresh tokens after a user logs out |
| Identity-provider logout | Ends the SSO session at the identity provider | Logging out of a federated login session |

The scope must be made clear in the UI, API contracts, and logs. "Log out of this application" does not necessarily mean "log out of the SSO account across all applications."

## 2. Why is Logout Part of the Attack Surface?

Logout is an authentication state transition point. If handled improperly, a session may persist after the user believes they have logged out. Several risk scenarios:

- Client deletes local cookies only while the server-side session ID remains valid.
- Refresh tokens remain accepted and can mint new access tokens.
- Bearer access tokens remain valid until expiration with no revocation checking mechanism.
- Logout endpoint terminates only the current session while the UI claims all devices were logged out.
- A forged logout request can force a user to be logged out unintentionally (logout CSRF).
- Endpoint accepts an arbitrary session ID or user ID to revoke someone else's session.
- Callback or post-logout redirect sends the user to an uncontrolled URL.
- Application fails to record or propagate the logout event to related services.
- Caches or browsers still display private data after logout.

Logout is not a substitute for handling exposed credentials. If an access token has already been copied and remains valid, deleting cookies in the original browser does not render that token ineffective. Credential types, lifetimes, and corresponding revocation mechanisms must be identified.

## 3. Session and Credential Models to Understand Before Designing Logout

Logout behavior depends on how the application manages login state.

### 3.1. Server-Side Session

In a server-side session model, the client holds a session identifier, typically in a cookie. The server uses the identifier to look up session state, user, and related details.

Upon logout, the server must invalidate the session record or mark the session invalid, then send a response clearing the cookie on the client. Deleting the cookie without invalidating the session record is insufficient because a copied session ID could still be used.

### 3.2. Self-Contained Access Token

JWT-formatted access tokens can be verified by signature and claims without querying a session store on every request. Consequently, client-side logout does not automatically invalidate a JWT. The token generally continues to be accepted until it expires, unless the system has an additional revocation or state-checking mechanism.

Common options:

- Use short-lived access tokens and revoke refresh tokens to prevent issuing new tokens.
- Use a denylist or revocation state for tokens needing early invalidation.
- Check session/version or token family at the authentication service.
- Use introspection or a state-verification mechanism with the authorization server where appropriate.

Each option carries costs in latency, scalability, availability, and synchronization complexity. Do not claim "immediate logout" if resource servers still accept old access tokens without checking state.

### 3.3. Refresh Tokens and Token Families

Refresh tokens typically outlive access tokens and can be used to mint new access tokens. If a refresh token is not revoked, a holder can continue creating access sessions after the user logs out.

With refresh token rotation, each token use can issue a new token and invalidate the old one. Logout must revoke the current token or the entire token family per policy. If reuse of an already-rotated token is detected, the system may need to revoke the entire family and require re-authentication.

### 3.4. Cookies and Browser Sessions

Session cookies typically contain identifiers or credentials. On logout, the response should clear the cookie using the matching name, path, and domain of the created cookie, while setting an expired lifetime. `Secure`, `HttpOnly`, and `SameSite` attributes must be configured according to the application model.

Deleting cookies on the client does not replace server-side session invalidation. Conversely, invalidating the session server-side without deleting the cookie can cause the browser to keep sending a stale identifier, causing errors or confusing users.

## 4. Designing the Logout Endpoint Contract

A logout endpoint needs a clear contract for HTTP method, authentication, scope, inputs, and outcomes.

Example for an application using cookie sessions:

~~~~http
POST /api/v1/session/logout HTTP/1.1
Host: app.example.test
Cookie: session_id=<session-cookie>
Origin: https://app.example.test
Content-Type: application/json

{}
~~~~

This example illustrates a logout request for the current session. The server identifies the session from the authenticated cookie; the client must not send an arbitrary session ID in the body to select someone else's session.

An API contract may specify:

| Attribute | Details to Define |
|---|---|
| Endpoint ID | Stable identifier in the inventory |
| Method/path | For example, `POST /api/v1/session/logout` |
| Authentication | Session cookie, bearer token, or other mechanism |
| CSRF protection | CSRF token, `Origin`/`Referer` validation, or appropriate control |
| Scope | Current session, single device, all sessions, or token family |
| Input | Typically minimal; avoid accepting arbitrary session IDs |
| Server action | Invalidate session, revoke refresh token, update status |
| Client action | Delete local cookie/token and transition to unauthenticated state |
| Response | Status, cookie expiry, redirect, or confirmation payload |
| Dependencies | Session store, token service, identity provider, audit service |
| Owner | Responsible application team and identity team |
| Evidence | API spec, cookie configuration, logs, and test results |

### Why Use POST?

Logout alters authentication state and may revoke credentials. Using `POST` makes clear that this is a state-changing operation, avoiding placing logout behind a `GET` URL that crawlers, prefetchers, or automated links could trigger. `GET` is defined as safe; `GET` should not be used to perform business or session state changes.

`POST` does not automatically prevent CSRF. For applications using cookies automatically sent with requests, appropriate CSRF defenses such as synchronizer tokens, properly implemented double-submit cookies, `Origin`/`Referer` checks per design, and `SameSite` cookies are required. Do not rely solely on the endpoint using `POST`.

## 5. Server-Side Logout Processing

A server-side logout flow typically consists of these steps:

1. Authenticate the request using the current session or token.
2. Identify the identity and session from the verified credential.
3. Verify the request is valid and protected against CSRF if required.
4. Determine the logout scope per the endpoint contract.
5. Invalidate the session or revoke the corresponding refresh token/token family.
6. Emit events to related components if the system requires state synchronization.
7. Log an audit event with necessary details, without logging raw credentials.
8. Send a response clearing the cookie or confirming that the client should delete local tokens.

Operations must be designed so that failure in one component does not create a misleading state. For example, if the server cannot revoke the refresh token, it should not return a message claiming all credentials were revoked. It may terminate the local session, report an appropriate status, and generate an alert or background task for the remaining cleanup.

### Invalidating the Session

With a centralized session store, mark the session revoked or delete the record using the appropriate mechanism. If the system uses multi-tier caching, ensure nodes do not continue accepting sessions from stale caches after logout.

Session IDs should be regenerated after login or authentication-level changes to mitigate session fixation risks. Upon logout, the old session must become invalid; never reuse the same ID for a subsequent login session.

### Revoking Refresh Tokens

Revoke tokens at the authorization server or token store by verified identifier. If refresh token rotation is supported, determine whether to revoke the current token or the entire token family. Revocation APIs must validate client and credential per protocol, preventing one client from revoking tokens it does not control.

### Still-Valid Access Tokens

If access tokens are self-contained JWTs, the system must clearly state how long tokens may still be accepted after logout. For fast revocation requirements, short-lived tokens, denylists, token introspection, or session state checks at resource servers can be used. Evaluate availability impacts if the state-checking service goes down.

## 6. Clearing Cookies and Client-Side Credentials

After server-side logout processing, the client must delete local credentials according to its storage mechanism.

### Cookies

The response can send `Set-Cookie` with the matching cookie name and scope, setting `Max-Age=0` or `Expires` in the past. `Path` and `Domain` must match so the browser clears the correct cookie. If cookies were created across multiple paths or domains, handle each cookie accordingly.

Important attributes:

- **Secure:** send cookie only over HTTPS.
- **HttpOnly:** prevent ordinary JavaScript from reading the cookie; does not replace XSS protection.
- **SameSite:** controls how cookies are sent in certain cross-site contexts; choose appropriately for SSO and CSRF flows.
- **Path/Domain:** defines cookie scope and must be handled consistently when clearing.
- **Max-Age/Expires:** controls cookie lifetime; logout must expire the cookie in the browser.

Example cookie-clearing response:

~~~~http
HTTP/1.1 204 No Content
Set-Cookie: session_id=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
~~~~

This is an illustrative example. `Path`, `Domain`, and `SameSite` must match the actual cookie configuration and application flow. If the original cookie specified a `Domain`, the clearing response must handle that exact `Domain`.

### Tokens in Mobile Apps or SPAs

The client must delete access tokens, refresh tokens, and session data from their respective storage locations. For mobile apps, prefer OS secure storage and avoid writing tokens to logs, clipboards, or regular files. For SPAs, avoid storing long-lived credentials where JavaScript can read them if the architecture offers safer alternatives.

Clearing local tokens does not revoke copies of tokens captured earlier. Therefore, server-side revocation or short lifetimes must still be considered.

## 7. Logout in SSO and OpenID Connect Systems

In an SSO environment, an application (relying party/client) may maintain its own session while the identity provider still maintains a shared login session. Logging out at the application may only terminate the local session; a user visiting another application will still be logged in via the identity provider.

OpenID Connect provides an RP-Initiated Logout mechanism for applications to request the OpenID Provider to end the session. This flow can use the end-session endpoint published in discovery metadata, with parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state` depending on the specification and provider support.

Points to check:

- Use only the provider logout endpoint identified via metadata or trusted configuration.
- Validate `post_logout_redirect_uri` against a registered URI allowlist; do not permit arbitrary redirects.
- Use `state` to bind responses to the initiating request and reduce request/response swapping risks.
- Do not send or log ID tokens, access tokens, or refresh tokens beyond protocol requirements.
- Clearly define whether local logout completes before or after redirecting to the provider.
- Define fallback behavior if the provider is unresponsive or the SSO session persists.
- Clarify to the user whether logout applies only to the current application or to the SSO session as well.

Front-channel logout and back-channel logout are mechanisms to coordinate logout between an OpenID Provider and relying parties in certain implementations. Front-channel typically relies on browser navigation or loading logout resources; back-channel uses direct messaging from the provider to the application. Both must verify message origin, correlate the right session, and handle requests idempotently so duplicate events do not cause errors.

Do not assume that logging out of one application automatically terminates every session in every application. Actual scope depends on the protocol, provider, client configuration, and whether relying parties participate in federated logout mechanisms.

## 8. Logout CSRF and Endpoint Protection

Logout CSRF occurs when an external page or source causes a user's browser to send a logout request to an application without the user's intent. Impacts typically include disrupting sessions, causing annoyance, or enabling certain phishing and workflow-confusion scenarios.

For cookie-based endpoints:

- Do not perform logout via `GET`.
- Require a CSRF token or an appropriate request-origin verification mechanism.
- Configure `SameSite` cookies according to application requirements and SSO flows.
- Check `Origin`/`Referer` when appropriate and handle missing headers per explicit policy.
- Do not trust client-sent `user ID` or `session ID` parameters to identify the victim.
- Do not redirect after logout to arbitrary URLs.

For endpoints using bearer tokens in the `Authorization` header, browsers typically do not attach tokens automatically like cookies; however, CORS, client origin, and risks of token exposure via XSS or insecure storage must still be checked. CORS is not an authentication mechanism and does not replace authorization checks.

### Identifying the Session to Revoke

A "logout current session" endpoint should derive the session from the authenticated credential. If functionality is provided to log out another device or all sessions, the request must undergo additional authentication and authorization; the server must determine the account from the current session, verify session management rights, and not trust an arbitrary list of session IDs from the client.

## 9. Post-Logout Redirects and Responses

After logout, an application may return `204`, `200` with status, redirect to the login page, or forward to an identity provider. Avoid creating open redirects or leaking session details.

Principles:

- Redirect only to internal URLs or registered/allowlisted URIs.
- Do not put access tokens, refresh tokens, session IDs, or sensitive data into query strings.
- Use `state` or correlation IDs if required by the protocol flow.
- Set appropriate `Cache-Control`, typically `no-store` for session-related responses.
- Do not return session metadata or details of other sessions.
- The response must accurately reflect the completed scope; if only local logout occurred, state that clearly.

Logout should generally be idempotent in outcome: repeating the call for an already-invalidated session must not revive the session or produce unintended side effects. Repeated requests can receive `204` or an equivalent contract status, without revealing whether an arbitrary session ID ever existed.

## 10. Logout in Distributed Systems

Applications can run multiple instances and use multiple authentication services. Logout must synchronize state across the components that actually validate sessions or tokens.

### Session Store and Caching

If sessions are stored in Redis or a shared store, revocation must take effect across all application nodes. Local caches may retain stale sessions; invalidation mechanisms, short TTLs, or central store checks are needed to bound the persistence window.

### Multiple Resource Servers

Access tokens may be accepted across multiple APIs. If one API knows a token is revoked while another only verifies the signature, logout state becomes inconsistent. The design must specify how resource servers learn about revoked tokens/sessions and the maximum acceptable synchronization delay.

### Event-Driven Logout

A logout event may be published to the session service, token service, audit pipeline, and linked applications. The event should carry a safe session identifier or token family ID, timestamp, issuer, and correlation ID. Consumers must handle duplicate, delayed, or out-of-order events.

### Partial Failures

If the local session is invalidated but the SSO provider does not respond, the application may still finish local logout and inform the user that the external SSO session may persist. If token revocation fails, log the status, raise an alert, and handle cleanup; never claim credentials were completely revoked.

## 11. Managing Multiple Sessions and All-Device Logout

Users often need to view and terminate sessions on other devices. This functionality requires an account-bound session inventory and a properly authorized session management endpoint.

Displayed information may include:

- Device name or client type sufficient for recognition.
- Session creation time and last activity time.
- Approximate location if policy and data allow; avoid asserting exact location when inferred solely from IP.
- Application or client that created the session.
- Current session status.
- Current session distinctly marked so the user is not confused.

Do not display tokens, session IDs, full IP addresses, or unnecessary sensitive metadata. When a user chooses to terminate another session, the server must verify the current account has permission to manage that session and revoke it server-side.

"Logout all sessions" may require elevated authentication (step-up), such as re-authentication or MFA, because it has broad impact on the account. Afterward, revoke refresh tokens/token families, invalidate server-side sessions, and update related services per policy.

## 12. Logout Endpoint Inventory

Document logout as a distinct security endpoint in the API/session inventory:

| Field | Details to Store |
|---|---|
| Endpoint ID | Logout endpoint identifier |
| Application/client | Owning application or client |
| Host/path/method | Hostname, path, and HTTP method |
| Logout scope | Local, current session, device, all sessions, or federated |
| Authentication | Session cookie, bearer token, or other mechanism |
| CSRF control | Token, Origin validation, SameSite, or applied mechanism |
| Server-side action | Session invalidation, refresh token revocation, token family handling |
| Client-side action | Cookie/token clearing and navigation |
| Provider/dependency | Identity provider, session store, token service, event bus |
| Redirect policy | Allowed URIs and state/correlation handling |
| Failure behavior | Handling when a logout component is unavailable |
| Logging | Audit event, correlation ID, and permitted log data |
| Owner | Application, IAM/identity, and operations teams |
| Evidence | API spec, cookie config, test record, and timestamp |

Distinguish the application logout endpoint from the authorization server's revocation endpoint and the identity provider's end-session endpoint. They have different purposes, permissions, and contracts, even when appearing together in a single logout experience.

## 13. Controlled Logout Testing

Testing should use provisioned test environments, accounts, and sessions. Do not collect or use other people's sessions/tokens. Do not attempt to revoke production sessions or SSO sessions of real users without explicit scope and approval.

### Verification Steps

1. Log in with a test account and identify the generated session/token.
2. Record configured cookie attributes, token lifetimes, and session storage mechanism.
3. Call the logout endpoint per its published contract.
4. Verify the response and client-side cookie expiration.
5. Retry a benign read request using the old session in the test environment; confirm the server rejects it.
6. For refresh tokens, verify the revoked token cannot issue a new access token.
7. For self-contained access tokens, verify behavior matches design: denylist/introspection or documented remaining validity window.
8. If SSO is present, test local logout and provider logout separately.
9. Test logout CSRF protection and redirect allowlists using safe test cases.
10. Inspect logs and events to confirm no raw credentials are recorded.
11. Retry the logout request and confirm the outcome does not restore the session.
12. Document scope, timestamps, evidence, and limitations of results.

### Specific Cases to Test

| Case | Expected Outcome |
|---|---|
| Logout current session | Server-side session invalidated; client deletes cookie/token |
| Reuse old session cookie | Server rejects and does not create a new session |
| Old refresh token after logout | Authorization server rejects per revocation policy |
| Still-valid access token | Behavior matches design; do not claim instant revocation if resource servers still accept it |
| Logout all devices | In-scope sessions revoked; out-of-scope sessions unaffected |
| Federated SSO logout | Local and provider session states accurately described |
| Forged logout request | CSRF control rejects or mitigates unintended request |
| Redirect outside allowlist | Rejected or redirected to a safe default destination |
| Repeated logout calls | Does not restore session and produces no information-disclosing errors |
| Token revocation service failure | Partial state handled and reported truthfully |

Do not use a `200` or `204` response as sole proof that logout completed. Verify whether the session store, token service, and resource servers actually reject old credentials.

## 14. Common Design Flaws and Risk Mitigations

| Scenario | Risk | Mitigation |
|---|---|---|
| Deleting cookie only in browser | Copied session ID remains valid server-side | Invalidate session record and delete cookie |
| Not revoking refresh token | New access tokens can be minted after logout | Revoke refresh token or token family |
| JWT access token still accepted | Copied token stays valid until expiry | Short-lived tokens or appropriate revocation status checking |
| Logout via GET | Crawlers, prefetchers, or external sources can trigger it | Use POST and CSRF protection |
| Trusting session ID in request body | Caller can target another user's session | Derive session from verified credential and check authorization |
| Clearing cookie with wrong Path/Domain | Browser keeps sending old cookie | Clear using scope attributes matching the created cookie |
| Redirecting to arbitrary URL | Open redirect or phishing | Allowlist redirect URIs and verify state |
| Local logout described as SSO logout | User believes all applications are logged out | Clearly state scope and status of each layer |
| Cache retains private responses | Data may appear after logout on shared devices | Proper Cache-Control, clear client data, and back-button controls |
| Unsynchronized sessions across nodes | One node continues accepting stale session | Shared session store, invalidation, or suitable TTL |
| Missing audit events | Difficult to investigate and verify logout events | Protected logging without raw tokens |
| Revocation fails but response claims full success | Credential state misunderstood | Report partial status, alert, and execute compensating cleanup |

## 15. Protecting Data After Logout

After logging out, a browser may still display previously loaded pages when the user clicks Back. This does not necessarily mean the session is still valid, but it can expose information on shared devices.

Measures:

- Use appropriate `Cache-Control` for responses containing private data, typically including `no-store` per security requirements.
- Do not rely on JavaScript redirects to protect resources; the server must validate the session on every request.
- Clear sensitive data from client state and storage upon logout.
- Restrict storing private responses in service workers or application caches without an explicit policy.
- When a user navigates back to an old page, the server requires re-authentication before providing new data.
- Never allow APIs to return data merely because a page was previously opened.

Logout cannot erase screenshots, downloads, or data the user previously saved. Distinguish ending session access rights from erasing data legitimately copied earlier.

## 16. Monitoring and Operating Logout

Useful operational signals:

- Logout request counts by application, client, and scope.
- Rates of successful, failed, and partially failed logouts.
- Number of sessions or refresh tokens revoked.
- Latency from logout until resource servers reject old credentials.
- Count of session store sync or token revocation errors.
- Count of redirects rejected for falling outside the allowlist.
- Count of logout-all-sessions requests and step-up authentication prompts.
- Count of failed SSO logout events or invalid callbacks.
- Count of continued attempts to use old credentials after logout.

Audit logs should capture identity ID, protected session reference, logout scope, client, timestamp, outcome, and correlation ID. Do not log raw cookies, bearer tokens, refresh tokens, or secrets. Log read access must be restricted with suitable retention.

Set alerts for spikes in revocation failures, old sessions still being accepted, incomplete SSO logout events, or an account performing unusual logout-all-sessions requests. These signals can indicate integration bugs, misconfigurations, or security activity requiring investigation.

## 17. Applied Example: Logout for a Web App Using SSO

An order management portal uses internal session cookies and OpenID Connect to log in via an identity provider. Users can choose "Log out of this portal" or "Log out of all sessions."

The team designs these flows:

| Flow | Action | Outcome to Verify |
|---|---|---|
| Logout current portal | POST to local logout; invalidate session store; clear cookie | Cookie deleted and old session can no longer access resources |
| SSO logout | End local session, then redirect to registered end-session endpoint | Provider handles SSO session per config and redirects back to valid URI |
| Logout all sessions | Re-authenticate/step-up; revoke sessions and refresh tokens within account scope | Listed sessions invalidated across all application nodes |

During testing, the team notices the cookie is deleted but one API node still accepts the old session due to a local cache. They add an invalidation mechanism and shorten cache duration, then retest across multiple nodes. They also verify revoked refresh tokens cannot issue new access tokens; old JWT access tokens remain accepted for a short window under the current design, so the UI avoids claiming all tokens are invalidated immediately.

Finally, the team adds CSRF protection for local logout, an allowlist for post-logout redirects, audit events, and alerts when the revocation service fails. The inventory explicitly distinguishes local logout and SSO logout as separate scopes, complete with owners and test evidence.

## 18. Self-Check List

Before considering a logout endpoint managed, check:

1. Does the endpoint clearly specify whether it logs out the current session, a device, all sessions, or federated sessions?
2. Does the request authenticate and identify the session from verified credentials?
3. Does logout invalidate the session server-side rather than only deleting client cookies?
4. Are refresh tokens or token families revoked per policy?
5. Is the behavior of still-valid access tokens after logout described truthfully?
6. Is the cookie cleared with matching `Path`/`Domain` and protective attributes?
7. Does the endpoint use an appropriate method and CSRF protection when using cookies?
8. Are client-sent session IDs or user IDs ever trusted to select sessions to revoke?
9. Do post-logout redirects have an allowlist and proper `state` handling?
10. Are local logout and identity-provider logout scopes clearly distinguished?
11. Do the session store, caches, and resource servers synchronize revocation state?
12. Are private responses and client data handled appropriately after logout?
13. Do audit logs contain sufficient detail without recording raw tokens/cookies?
14. Does testing verify old credentials are actually rejected across relevant nodes?
15. Do exceptions or partial failures have owners, alerts, and handling procedures?

If any question cannot be answered, document the session/token type, endpoint, dependencies, and responsible owner for verification. A reliable logout endpoint must terminate the exact declared session scope, invalidate credentials by design, behave consistently between client and server, and provide evidence confirming prior access is no longer accepted.
