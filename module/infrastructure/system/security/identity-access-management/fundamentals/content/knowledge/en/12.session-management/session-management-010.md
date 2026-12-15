# Logout — Signing Out and Terminating Session Access

## 1. What Outcome Must Logout Achieve?

**Logout** is the process of terminating continued access based on a defined session or set of credentials. For applications using server-side sessions, logout typically includes invalidating the session and clearing corresponding authentication artifacts on the client. With OAuth or SSO, tokens and sessions at other components must also be considered according to the chosen scope.

For example, a user logs out of an administrative portal. The UI navigates back to the login page and removes the username from the navigation bar. If the old cookie is still accepted by the backend, that action only changed the UI; session privileges have not actually ended.

The outcome must be described specifically: can the old session identifier still access APIs, can refresh tokens still issue new tokens, does the IdP session still allow SSO, and are other devices affected?

In IAM, logout is part of the session lifecycle, coordinating with authentication, MFA, recovery, token management, and auditing. It does not automatically delete the account, revoke all assigned permissions, or destroy every credential of that identity.

After this lesson, learners can:

- Define the scope of different types of logout.
- Design backend session termination and client state cleanup.
- Distinguish logout from token revocation and SSO session termination.
- Handle logout concurrent with refresh or in-flight requests.
- Verify effectiveness by re-testing old credentials.

## 2. Define Scope Before Implementing

| Scope | What Needs to End | What Is Not Necessarily Affected |
| --- | --- | --- |
| Current local session | Session of the application currently in use | Sessions on other devices and IdP session |
| Sessions of a selected device | Sessions or credentials belonging to the identified device group | Other devices |
| All sessions of an account | All sessions within account scope per policy | Unintegrated API keys, grants, or external sessions |
| Logout at IdP | Authentication session managed by identity provider | Local sessions of applications without a coordination mechanism |
| Revoking a token or grant | Token and related tokens per authority's policy | Every type of session cookie in the system |
| Disabling account | Identity's access capability per admin decision | Needs enforcement mechanisms for sessions and services to recognize promptly |

Labels in the UI must accurately reflect the outcome. "Log out of this app" and "Log out of all devices" must not point to the same endpoint that only deletes the current cookie while displaying two different messages.

A routine logout operation does not need to remove the user's RBAC roles. When the user logs in legitimately next time, current permissions are still evaluated per policy. Permission revocation or offboarding are separate identity lifecycle decisions, though they may need to be paired with session termination.

## 3. State Layers to Inventory

An application may simultaneously have:

```text
Browser or client application
  - Session cookie
  - In-memory account data
  - Tokens or locally stored data, if used by architecture
  - Caches and open connections

Application backend
  - Session record
  - Security context
  - Remember-me credentials
  - Long-lived connection sessions or subscription groups

Authorization Server / Identity Provider
  - Refresh tokens or token families
  - Authorization grants
  - SSO sessions

Other Resource Servers
  - Token or permission state caches
  - Pre-authorized connections
```

Not every application has all components in this model. The goal is to find every place retaining access capability. Clearing a frontend variable does not affect a server session record; deleting a cookie in one browser does not erase a token copy stolen elsewhere.

With a backend-for-frontend keeping tokens on the server, the browser may only know about a cookie. Upon logout, the backend must still handle the tokens it holds per policy. With mobile apps, credential storage and revocation mechanisms can differ from browsers.

## 4. Local Logout Flow Using Session Cookies

### 4.1. Basic Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant API as App Backend
    participant S as Session Store
    U->>C: Choose log out current session
    C->>API: Send valid logout request
    API->>API: Validate scope and request protections
    API->>S: Invalidate target session
    S-->>API: Confirm session state
    API->>API: Clear security context and related credentials
    API-->>C: Delete cookie and return result
    C->>C: Clear appropriate account state and connections
    C->>API: Request protected resource with old credential
    API-->>C: Do not grant access from terminated session
```

In distributed applications, returning a result must tie to the clear meaning of the invalidation step. Do not merely dispatch an untracked task and assert everywhere has ended the session.

OWASP emphasizes server-side session invalidation upon session termination, alongside client-side session ID handling. See [OWASP Session Management — Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

### 4.2. Cookies Must Be Deleted with the Exact Scope

The protocol example below assumes the cookie was named `JSESSIONID`, with path `/` and no `Domain` attribute when issued:

```http
POST /logout HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
X-CSRF-TOKEN: <csrf-token>
```

An API-appropriate response could be:

```http
HTTP/1.1 204 No Content
Set-Cookie: JSESSIONID=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Values inside angle brackets are placeholders only. Real cookies must be deleted with matching name, domain, and path. If a cookie was issued for path `/portal`, deleting only path `/` can leave the old cookie behind.

`HttpOnly` does not prevent the server from deleting the cookie via a response, yet JavaScript cannot read or manage that cookie like normal cookies. Therefore, a frontend function calling `document.cookie` cannot replace backend logout. See [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies#removal_defining_the_lifetime_of_a_cookie).

When needing to terminate a cookie with `Domain`, deletion configuration must match the issued scope. With multiple applications sharing a host or domain, avoid blindly deleting all cookies and causing unintended side effects outside scope.

### 4.3. Logout Is a State Change

For endpoints using automatically attached cookies, logout requests must be protected against CSRF per the application's mechanism. A link or image from another page should not arbitrarily end a user's session.

POST is usually appropriate for this action, though using POST alone is insufficient against CSRF. The backend still needs to verify tokens or equivalent measures. An endpoint using bearer tokens does not automatically share the same CSRF model as cookies; evaluate how credentials are actually sent.

## 5. Java and Spring Security Examples

### 5.1. Using the Framework's Logout Flow

Spring Security provides a logout endpoint and state-cleanup components. Under the default CSRF-protected flow, GET `/logout` shows confirmation while a valid POST executes logout. Handlers clean up HTTP sessions, security contexts, remember-me, and CSRF state accordingly. See [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html).

Example explicitly showing several choices inside `HttpSecurity` configuration:

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .logoutSuccessUrl("/login?logout")
        .permitAll());
```

This is an illustrative configuration snippet, not a full `SecurityFilterChain`. It uses redirects for web flows; APIs can use an appropriate success handler to return responses like `204 No Content` instead of HTML or redirects.

Do not disable CSRF just to make the logout button work. Send requests according to the exact protocol required by the security configuration.

### 5.2. Custom Cases

If the application has additional cookies, a custom remember-me store, or tokens stored on the backend, integrate operations to clear the right data. Do not assume one DSL snippet automatically knows about every custom credential created by the application.

A controller calling only `SecurityContextHolder.clearContext()` may only clear the current request's context. If a repository or session still stores authentication, the next request can restore the logged-in state.

Similarly, calling only `session.invalidate()` does not cover all effects on refresh tokens, remember-me credentials, and SSO sessions. Prefer framework-supported logout components, then supplement with architecture-specific responsibilities.

Do not place critical revocation logic on a success page that only executes when the browser navigates there. Users may close the tab, skip redirects, or encounter network errors before the next step.

## 6. OAuth Tokens and JWTs After Logout

### 6.1. Deleting Client Tokens and Revoking Tokens Are Two Different Things

If the frontend removes an access token from memory, that client stops using the deleted copy. However, a copy elsewhere may still be accepted by resource servers if unexpired or unrevoked per applicable mechanisms.

A refresh token can continue minting new access tokens while valid. Thus, the design must state whether logout revokes the current session's refresh token, the entire token family, or a specific authorization grant.

RFC 7009 defines the token revocation endpoint. The scope of revoking related tokens depends on token type and authorization server policy; a success response does not prove all SSO sessions or all tokens of an account were revoked. See [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html).

### 6.2. Locally Verified JWTs Need Corresponding Enforcement

A JWT with a valid signature and remaining lifetime can still be accepted by an API that only checks signature and required claims, if the API lacks revocation information.

Architectural options may include:

- Short-lived tokens, with acceptable exposure windows explicitly described.
- Introspection or session-state checks under a trust contract.
- Revocation lists or security versions actually checked by resource servers.
- Revocation events paired with appropriate caching and synchronization mechanisms.

Every option requires verifying latency and enforcement scope. Adding a `revoked=true` field to a database does not make another API aware of it if it does not read or receive that change.

### 6.3. Refresh Token Revocation and Concurrent Requests

Suppose a logout request revokes a token family while a refresh request is simultaneously minting a new token. If the refresh path only trusts state read earlier, it could create a new credential after logout was recorded.

Token family or session state must be coordinated via a consistent mechanism. For example, generation or revoked status is checked at commit time, not just at request start. New tokens must not accidentally revive a revoked family.

Do not use password changes as a presumed substitute for token revocation: actual effects must be enforced by the authority and relevant resource servers.

## 7. Logout in SSO and OIDC

### 7.1. Application Sessions and IdP Sessions

A user logs out locally from application A yet still has a session at the IdP. Next time they click log in, the IdP may perform SSO authentication without prompting for credentials again, depending on policy. This does not by itself prove local logout failed; check the scope the user requested.

Conversely, ending a session at the IdP does not necessarily clear local sessions in application B if B does not receive and execute logout notifications.

### 7.2. RP-Initiated Logout

OpenID Connect RP-Initiated Logout allows an application to request the OpenID Provider to log out the user. Integration can use the provider's published logout endpoint, `id_token_hint`, registered post-logout redirect address, and `state` to correlate the flow. See [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Return addresses must be controlled; do not take an arbitrary URL from the request and redirect after logout. In practice, securely preserve data needed for the IdP request before clearing the local session, without delaying local invalidation if the external flow fails.

Do not equate an OIDC logout request with revoking all authorization grants. SSO sessions, tokens, and delegated permissions are different types of state.

### 7.3. Coordinating Multiple Applications

Back-Channel Logout sends logout notifications directly from the provider to applications, rather than relying solely on the browser. Applications must verify messages per specification and map them accurately to local sessions needing termination. See [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Notification endpoints must not treat any request containing a subject ID as a trusted logout command. Source, validity, scope, and replay protection must be checked per the applicable protocol.

If browser-based logout mechanisms exist, users closing tabs or browsers before completing steps can affect outcomes. The system needs to know which applications were notified, which executed, and where guarantee limits lie, rather than relying on a "logged out" page.

## 8. Clearing Client State, Caches, and Connections

### 8.1. UI Data and Multiple Tabs

After logout is processed, the client needs to clear sensitive account data in memory and local storage within applicable scope. Tabs of the same application should synchronize state so an account does not remain displayed as logged in.

Cross-tab notifications aid UX; the backend remains the authority deciding whether credentials are still usable. A tab that missed a notification must still be unable to call APIs using the invalidated session.

Logout does not mean deleting all content the user previously downloaded. Data that has left the system must be viewed under separate data governance policies, without promising revocation via a single session action.

### 8.2. Caches and the Back Button

Sensitive responses need appropriate cache policies, such as `Cache-Control: no-store` where response caching must be avoided. Frontends should also consider query-library caches, service workers, or application memory if used.

Browsers may redisplay a previously rendered UI state. Therefore, pressing Back and seeing old content versus APIs accepting the old session must be tested separately. Do not use a post-logout redirect as proof that data no longer exists in every cache layer.

### 8.3. WebSockets and Long-Lived Connections

A connection authenticated at open time may continue receiving data if the application does not re-check permissions or terminate the connection when the session is revoked.

The design needs to map sessions to related connections or have mechanisms to check validity during use. Upon logout, handle connections within the selected scope while preventing automatic reconnects with old credentials.

Do not merely close the socket on the frontend and treat it as revocation: another client with old credentials can still try reopening the connection if the server has not enforced the decision.

## 9. Logging Out All Devices and Incident Handling

### 9.1. Account-Wide Scope

Logging out of all devices requires the ability to locate or invalidate every session within the account's scope. Session inventories, token family state, account security versions, or equivalent mechanisms actually checked by components can be used.

A user-agent string is insufficient to reliably identify a device. The UI can display labels to help users distinguish sessions, yet the backend needs clear internal identifiers and authorization checks when terminating a chosen session.

If policy requires reauthentication before ending all sessions, design it so a user suspecting compromise still has a valid incident-handling path. Do not create a condition where only the person holding a lost device can revoke it.

### 9.2. Logout Does Not Complete All Remediation Steps

When signs of account compromise appear, passwords, registered authenticators, recovery methods, grants, and privilege-granting activities may all need review. An attacker still holding a valid login credential can mint new sessions after old sessions are terminated.

For offboarding, disabled accounts or revoked permissions must be enforced alongside the session lifecycle. A "logout all" button does not replace those identity governance decisions.

API keys or workload credentials also do not fall under browser logout scope by default. They must be inventoried and revoked per separate lifecycles if incidents or governance requirements cover them.

## 10. Failures, Retries, and Consistency

### 10.1. Repeated Logout

In terms of security effect, repeating a request to end the same session should not revive the session or grant extra privileges. However, HTTP responses may differ depending on authentication and CSRF state; every retry does not have to return the same status code.

After clearing an old session, a framework may create a new anonymous session to render the login page or issue a CSRF token. The appearance of a new cookie does not by itself prove the user is still authenticated. Actual principal and privileges must be checked.

### 10.2. External Component Has Not Finished Revoking

For example, the local session was invalidated, yet the authorization server temporarily fails to accept a refresh token revocation request. The system should not restore the local session merely because the external step failed.

The design can persist pending work state and retry via appropriate infrastructure, protecting credential data if the operation needs them. Do not write tokens into uncontrolled logs or operational payloads.

Results must be communicated accurately within scope: local ended, one revocation step pending. Do not confirm "all tokens across all services are invalidated" without evidence supporting that conclusion.

### 10.3. Requests Started Before Logout

A request may have already passed authentication checks before logout was processed. Undoing an already-committed operation is not a default effect of session termination.

For sensitive actions, re-checking state or permissions at data-write boundaries may be needed. Meanwhile, define within what timeframe new requests after logout are rejected and how to measure latency across nodes.

Shared session stores, caches, and revocation events must be verified in integration environments. Testing only the single node receiving logout does not prove other nodes have stopped accepting the credential.

## 11. Auditing and Verification Scenarios

### 11.1. Recording Scope and Results

Example audit event:

```text
event_type: SESSION_TERMINATION
actor_id: internal-subject-id
subject_id: target-account-id
scope: CURRENT_APPLICATION_SESSION
session_audit_reference: opaque-session-reference
reason: USER_REQUESTED_LOGOUT
local_invalidation: SUCCESS
token_revocation: NOT_APPLICABLE
federated_logout: NOT_REQUESTED
correlation_id: opaque-request-reference
```

Values are an illustrative model. The audit reference is not a cookie or session ID sufficient for access. For admin- or policy-triggered logouts, distinguish the actor from the subject whose session was terminated.

Only record outcomes actually known. Having emitted a redirect does not mean the IdP and all other applications completed logout. Do not put access tokens, refresh tokens, cookies, or credentials into events and traces.

### 11.2. Verifying Effectiveness

This table states implementation criteria, not test-run results from a single application:

| Scenario | Condition to Verify |
| --- | --- |
| Using old cookie after logout | Cannot access authenticated state |
| Cookie issued with custom path or domain | Exact cookie deleted, leaving no unintended old copies |
| Backend keeps session while frontend cleared username | Verification test must detect remaining privileges |
| Logout request lacks valid CSRF in protected cookie flow | Other sites cannot arbitrarily log user out |
| Remember-me remains valid | Does not auto-restore session contrary to committed logout scope |
| Session's refresh token was revoked | Cannot continue minting new tokens from that credential |
| Old JWT sent directly to resource server | Behavior matches published revocation mechanism and lifetime limits |
| Refresh and logout run concurrently | No credential issued that revives a revoked family |
| Request using old session hits another node | Invalidation decision enforced within designed limits |
| Local logout while IdP retains SSO session | Re-login behavior matches local scope |
| SSO logout request has unapproved redirect | Does not create an open redirect |
| Spoofed or replayed back-channel notification | Not treated as trusted revocation command |
| Open WebSocket connection | Terminated or stripped of privileges within scope |
| Multiple tabs and Back button | Test displayed data and API call capability separately |
| Logout all devices | Revocation scope covers committed sessions |
| Repeated logout or lost response | Retry does not revive session |

A critical verification step is saving a copy of test credentials before logout and re-using them afterward in an independent context. Do not rely solely on a cookie jar having deleted the token, as that fails to test whether the server actually rejects the old credential.

## 12. Design Exercise

An HR portal uses backend cookie sessions, server-held OAuth refresh tokens, and SSO via an IdP. After clicking logout, the UI clears data yet another tab keeps receiving data over WebSocket. The user clicks log in and is immediately returned by the IdP without entering a password. An old token also continues to be accepted by another API for several minutes.

Analyze these three phenomena according to their respective state scopes and redesign:

1. Which components must local logout invalidate?
2. When must logout be requested at the IdP, and what UI messaging accurately reflects scope?
3. How are refresh tokens and already-issued access tokens handled?
4. What mechanisms inform long-lived connections and other nodes that the session has ended?
5. What checks are needed when refresh occurs concurrently with logout?
6. How do you prove the old session can no longer access resources rather than merely observing the UI?
7. What audit data reflects completed parts versus pending parts?

A satisfactory design must clearly identify which secret or state grants access, which component is responsible for ending it, and how effectiveness is verified. Complete logout is a decision enforced across the system, paired with a client experience that accurately reflects that outcome.
