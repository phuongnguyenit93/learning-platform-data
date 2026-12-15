# What is Logout?

## Learning Objectives

A user may sign in to an application on a shared computer, a personal phone, and multiple browsers. When they choose Logout, they expect that others cannot continue using their session. However, simply deleting cookies on the current page does not necessarily invalidate the session on the server, the refresh token at the authorization server, or the SSO session at the Identity Provider (IdP).

**Logout (sign-out)** is the process of terminating or revoking the authentication state that allows a client or user to continue accessing resources. Depending on the architecture, this process may include invalidating the server-side session, deleting client-side cookies, revoking refresh tokens, ending the session at the IdP, notifying other relying parties (RPs), and instructing resource servers to stop accepting revoked credentials.

Logout is an action in the session and credential lifecycle. It does not mean deleting the account, deleting user data, locking the account, or revoking every credential across every device. The scope must be clearly defined: signing out of the current application, the current device, a specific session, or all sessions of the account.

This lesson belongs to the **Sign-out** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Logout terminates the usability of issued sessions and tokens, while coordinating system components to reduce the risk of continued access after the user leaves.

After this lesson, you will be able to:

- Distinguish between logout, session expiration, revocation, account suspension, and account deletion.
- Describe the states that must be terminated at the browser, application server, authorization server, and IdP.
- Design logout for cookie sessions, access tokens, and refresh tokens.
- Explain the revocation limitations of self-contained JWT access tokens.
- Distinguish between local logout, logout all devices, OIDC RP-Initiated Logout, front-channel/back-channel logout, and SAML Single Logout.
- Prevent logout CSRF, session fixation, token leakage, and logout race conditions.
- Design error handling, retries, auditing, notifications, and the user experience on shared devices.
- Test logout, token revocation, session invalidation, and logout synchronization across multiple applications.

## 1. What Problem Does Logout Solve?

After successful authentication, an application creates one or more session credentials. A browser may hold a session cookie; a mobile app may hold a refresh token; a backend may store a session record; an IdP may hold an SSO session. These credentials allow continued access without re-entering a password on every request.

When a user no longer wants to use a session, or when a security incident occurs, the system needs to terminate access. If it only redirects to the login page without invalidating server-side state, old credentials can continue to work.

Examples:

- A user clicks Logout on a library computer. The cookie must be deleted and the server session must be revoked.
- An employee loses their phone. An admin needs to revoke the session on that device without necessarily signing out other devices.
- A user chooses Logout everywhere after suspecting account compromise. All related sessions and refresh-token families must be invalidated according to policy.
- A user signs out of an SSO application. The RP needs to determine whether to terminate the IdP session or notify other RPs.
- An account is suspended. Active sessions must not continue just because a cookie or access token has not expired yet.

### Logout Has Multiple Scopes

| Scope | Meaning | Example |
| --- | --- | --- |
| **Local logout** | Terminates the session within the current application | Signing out of the HR portal |
| **Current-device logout** | Terminates the session or credentials of the current device | Signing out of the phone currently in use |
| **Session-specific revocation** | Revokes a specific session in the device list | Revoking the session of a lost laptop |
| **Logout all devices** | Revokes all sessions/token families belonging to the account per policy | User selects "Sign out everywhere" |
| **IdP logout** | Terminates the SSO session at the identity provider | Ending the login session at the IdP |
| **Federated logout** | Coordinates logout between the IdP and RPs/SPs | OIDC logout or SAML SLO |

UI button labels must accurately reflect their scope. A Logout button in one application should not promise that the user has been signed out of all services if the system only clears the local session.

## 2. Distinguishing Logout, Expiration, Revocation, and Suspension

These actions may all cause a user to lose access, but their causes and scopes differ.

| Concept | Meaning | Common Actor |
| --- | --- | --- |
| **Logout** | The user or client proactively terminates the session | User clicks Sign out |
| **Session expiration** | The session expires based on idle timeout or absolute lifetime | System checks expiration |
| **Revocation** | The server proactively makes a session/token no longer accepted | User, admin, or security policy |
| **Account suspension** | Temporarily suspends an account and blocks related sessions/permissions | Admin, fraud/security process |
| **Credential revocation** | Invalidates an authenticator or credential | Lost passkey, compromised certificate key |
| **Account deletion** | Deletes or closes an account according to data and legal processes | User or organization |

Logout is typically a request to terminate a specific session scope. Revocation is the technical mechanism by which the server stops accepting a credential. A secure logout system typically invokes the appropriate revocation operations and then deletes client-side credentials.

Session expiration does not require the user to click Logout. When the idle timeout or absolute lifetime reaches its limit, the server rejects the session even if the browser still has the cookie.

Account suspension may require revoking multiple sessions, refresh tokens, API keys, or credentials. Deleting cookies in one browser is not enough to suspend an account.

## 3. States That Must Be Terminated on Logout

A logout flow needs to know where credentials are stored and which component has the authority to decide whether they are still valid.

### Browser and Client

- Delete the session cookie using a cookie with the same name, domain, and path that were issued.
- Delete tokens in secure storage or memory according to the client architecture.
- Clear sensitive data from UI state, application caches, and screens that might be visible to the next user.
- Navigate to a public page or a signed-out confirmation screen.
- Do not place tokens or session IDs in URLs, referrers, or logs.

Deleting a cookie only makes the browser stop sending that cookie. It does not prove that the server-side session has been revoked.

### Application Server

- Mark the session record as REVOKED or delete the record according to the retention policy.
- Reject all subsequent requests using the old session ID.
- Increment the session version/authentication epoch if the design uses this mechanism.
- Revoke child credentials bound to the session when needed.
- Record an audit event with the subject, session reference, timestamp, reason, and request source.
- Do not write cookies, raw session IDs, access tokens, or refresh tokens to logs.

Server-side session state is the source of authority for cookie sessions. A cookie expiring in the browser while the server keeps the session ACTIVE is an inconsistent state; a cookie being deleted while the server still accepts a copied session ID is also a security flaw.

### Authorization Server

If the application uses OAuth/OIDC:

- Revoke the refresh token or token family according to policy.
- Delete tokens from client-side secure storage.
- Optionally revoke related grants or tokens if the user chooses logout/revoke authorization.
- Define how currently valid access tokens will be handled.
- Do not assume revoking a refresh token immediately invalidates all issued JWT access tokens at every resource server.

### Identity Provider

In SSO, the IdP may have its own session. A local logout at an RP does not automatically terminate the IdP session. If the user requests an IdP logout, the RP needs to redirect to the end-session endpoint or use the appropriate federation mechanism. Logging out at the IdP also does not automatically terminate every RP session without front-channel/back-channel logout or a session-checking mechanism.

## 4. Logout for Server-Side Sessions and Cookies

For a web application using session cookies, the server stores session state and the browser holds a random session identifier.

### Local Logout Flow

1. The browser sends a logout request over HTTPS, typically via POST with CSRF protection.
2. The server authenticates the current session and identifies the principal from the verified session.
3. The server marks the session REVOKED or deletes the record using an atomic operation.
4. The server invalidates the old session ID so that all subsequent requests are rejected.
5. The server returns `Set-Cookie` with the same name, path, and domain to delete the cookie.
6. The browser clears sensitive data in the UI and navigates to a public page.
7. The server writes an audit event without logging raw credentials.

### Deleting Cookies with the Exact Scope

For the browser to delete the right cookie, the response must set a cookie with the same name and domain/path scope used when creating the cookie, with an expired timestamp or `Max-Age` set to 0. If the application previously issued multiple cookies with the same name but different paths/domains, each corresponding cookie must be deleted.

Cookie flags must still be configured securely:

- `Secure`: only sent over HTTPS.
- `HttpOnly`: JavaScript cannot read the session cookie directly.
- `SameSite`: chosen according to application and SSO flows; CSRF must still be evaluated.
- `Path` and `Domain`: restricted to the necessary scope.
- `__Host-` prefix when the cookie satisfies the prefix requirements.

Do not rely solely on cookie `Max-Age` to conclude that logout succeeded. The server must reject the old session.

### Logout CSRF

If a logout endpoint accepts unprotected GET requests, an external page can force the browser to automatically send a sign-out request. This is typically an availability and user-experience issue, but it can also be abused to cause disruption or break authentication flows.

Appropriate controls:

- Use POST for state-changing operations.
- Apply CSRF tokens or equivalent framework protection.
- Validate `Origin`/`Referer` per policy when appropriate.
- Configure `SameSite` cookies appropriately, but do not treat it as the sole control.
- Do not use GET to perform logout simply for a convenient link.
- If a logout link must be supported, display a confirmation page and require a POST action.

### Logout and the Back Button

After logout, the browser may display a previous page from the back-forward cache or HTTP cache. The fact that the old page is still visible does not necessarily mean the session is still valid, but sensitive data could be exposed to the next user on a shared machine.

For pages containing sensitive data, consider appropriate `Cache-Control` headers such as `no-store` and clear UI data on logout. Every request to a protected resource must still verify the session server-side; do not rely solely on hiding buttons or redirecting via JavaScript.

## 5. Logout for Access Tokens and Refresh Tokens

In OAuth 2.0/OIDC, access tokens and refresh tokens have separate lifecycles.

### Role of Each Token

| Credential | Role | On Logout |
| --- | --- | --- |
| Access token | Calls resource servers within granted audience/scope | Delete on client; handle unexpired tokens according to resource-server policy |
| Refresh token | Requests new access tokens from the authorization server | Revoke token/family per policy and remove from secure storage |
| ID token | Assertion of the authentication result for an OIDC client | Used as a logout hint when supported by the profile; not an access token |
| Session cookie | Maintains browser session with the application | Revoke server-side session and delete cookie |
| Client secret | Authenticates a confidential client | Not a user credential; do not delete on user logout |

### OAuth Token Revocation

The OAuth Token Revocation endpoint per RFC 7009 allows a client to ask the authorization server to revoke a token. The client sends the token and an optional type hint if supported over HTTPS; the authorization server identifies the token and applies revocation rules.

Key points to remember:

- The endpoint must be authenticated and protected according to the client profile.
- The client must not send tokens in URLs or query strings.
- The authorization server may revoke related tokens or grants according to policy.
- A successful response does not necessarily inform the client whether the token existed or had already been revoked.
- The client should delete local tokens even if the revocation request fails or the network is unavailable.
- Do not log request bodies containing tokens.

Revoking a refresh token prevents the client from requesting new access tokens with that token. However, already-issued access tokens may continue to be accepted by resource servers until expiration if those resource servers only check the signature and `exp`.

### JWT Access Tokens and Revocation Limitations

JWT access tokens are typically self-contained with claims and verified offline by resource servers. This reduces round-trips but makes immediate logout/revocation harder.

Several strategies:

- Short-lived access tokens to limit the usability window.
- Resource servers checking introspection or token status when appropriate.
- Using a denylist/`jti` registry for tokens requiring fast revocation, at the cost of a state lookup.
- Using a session version or account authentication epoch in claims and comparing against current state.
- For privileged actions, checking server-side state rather than relying only on an unexpired JWT.
- Designing sender-constrained tokens such as mTLS or DPoP if supported by the profile/client, to reduce the ability to reuse the token from elsewhere.

No single mechanism fits every system. Choose trade-offs based on revocation requirements, system load, and the impact if a token is abused after logout.

### Refresh Token Rotation and Token Families

If the system rotates refresh tokens, token families must be managed. When logging out of one session, the authorization server can revoke the token family bound to that session. For logout all devices, policy may revoke all families belonging to the subject.

Do not confuse revoking a single refresh token with revoking every credential of the account. The scope must be based on the token-family/session/account relationships stored on the server.

## 6. Local Logout, Logout All Devices, and Session Registry Management

A user can have multiple valid sessions. Applications should distinguish between logging out the current session and logging out all devices.

### Session Registry

A registry may store:

| Field | Purpose |
| --- | --- |
| session reference | Internal ID or hash used to manage the session |
| subject ID | The subject that owns the session |
| device/session label | Device label inferred by the application or set by the user |
| createdAt | Time when the session was created |
| lastActivityAt | Most recent qualifying activity |
| absoluteExpiresAt | Absolute lifetime limit |
| status | ACTIVE, REVOKED, EXPIRED, or SUSPENDED |
| token family reference | Link to the refresh-token family, if any |
| revokedAt / revokeReason | Timestamp and reason for revocation |

Do not treat user-agent, IP, or device label as proof of identity. These fields assist management and investigation, and can change or be spoofed.

### Current Logout

- Revoke the current session.
- Revoke the token family attached to the session if policy requires.
- Delete client-side cookies/tokens.
- Do not necessarily affect other sessions of the same account.
- Clearly indicate that the user may still be signed in on other devices.

### Logout All Devices

- Verify the logout all devices request according to policy.
- Revoke all ACTIVE sessions of the subject.
- Revoke refresh-token families and related session credentials.
- Increment the authentication epoch/session version if used by the system.
- Publish events so nodes/caches and integrated applications update state.
- Notify via a verified contact channel if appropriate.
- Require reauthentication on the user's next access.

For high-risk actions, reauthentication may be required before logging out all devices or revoking other devices. However, if an account is compromised and the user is using a trusted session to urgently revoke other sessions, the incident response process may need a more suitable path.

## 7. SSO Logout: IdP and Multiple Relying Parties

In SSO, the IdP and each RP typically maintain independent sessions. Logout must distinguish between ending a local session and ending a federated session.

### Local RP Logout

The RP deletes its own application session. The IdP session may remain active. If the user opens another RP, the IdP may sign them in automatically without prompting for credentials again.

This is not necessarily a bug; it is expected SSO behavior. However, the UI must clearly state the logout scope, and policy may provide a "Sign out everywhere" button if needed.

### OIDC RP-Initiated Logout

OIDC RP-Initiated Logout allows an RP to redirect the browser to the OpenID Provider's (OP) end-session endpoint. Depending on the profile and configuration, the request may include:

- `id_token_hint` so the OP can identify the relevant session.
- A registered `post_logout_redirect_uri`.
- `state` to correlate the returning response with the logout transaction.
- `client_id` if required or supported by the profile/OP.

The RP must use an endpoint obtained from trusted metadata/registration, never accepting an arbitrary logout URL from user input. `post_logout_redirect_uri` must be registered and exact-matched. After local logout, the RP can redirect to the OP to terminate the IdP session.

A redirect back to the RP page does not by itself prove that all other RPs have been logged out.

### OIDC Front-Channel Logout

Front-channel logout uses the browser to notify RPs, typically via iframes or redirects according to the profile mechanism. It depends on the browser, cookie policies, and the ability to load third-party content. `SameSite` cookies and browser anti-tracking protections can affect completion.

The RP must process the logout notification according to the profile and revoke only the relevant session. Do not use an unauthenticated GET URL as a command to delete all sessions of any subject.

### OIDC Back-Channel Logout

Back-channel logout allows the OP to send a Logout Token directly to the RP's endpoint over a server-to-server channel. The RP must verify the Logout Token per the OIDC Back-Channel Logout specification:

- Valid signature from the configured issuer.
- `iss` and `aud` match the OP/client.
- Contains the logout `events` claim per specification.
- Contains `sid` or `sub` matching the session to terminate, per profile rules.
- `jti` has not been processed previously; replay protection.
- No `nonce` in the Logout Token as required by the specification.
- Validate timestamps and other token conditions per profile.

The RP revokes the session identified by `sid` or sessions associated with `sub` according to configured semantics. The back-channel endpoint must enforce request size limits, timeouts, retries, and audit logging. Do not treat an internal request as trusted simply because it originates from a private network.

### SAML Single Logout (SLO)

SAML SLO allows an IdP and SPs to exchange `LogoutRequest`/`LogoutResponse` messages according to the configured binding and profile. The SP must verify the signature, issuer, destination, session index, correlation, and replay state.

SAML SLO is not uniformly supported across all products. A logout may fail or be delayed at one SP; timeouts, retries, and behavior when a participant does not respond must be defined. Do not claim federation-wide logout succeeded if some participants have not confirmed.

### Federated Logout Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant RP as RP Application
    participant OP as IdP / OpenID Provider
    participant RP2 as Other RP
    U->>RP: Select Sign out
    RP->>RP: Revoke local session and clear cookie
    RP-->>U: Redirect to end-session endpoint
    U->>OP: Logout request
    OP->>OP: Terminate IdP session
    OP-->>U: Redirect / logout completion
    OP->>RP2: Back-channel Logout Token
    RP2->>RP2: Verify token and revoke matching session
    RP2-->>OP: HTTP response
```

This diagram is a conceptual model. Ordering, callbacks, and participants depend on the protocol; back-channel logout does not require browser involvement in the request from the OP to the RP.

## 8. Logout in Mobile and Desktop Applications

Mobile and desktop apps may store tokens in secure storage, keychains, keystores, or credential stores. Logout must delete credentials and synchronize server-side revocation.

### Mobile App

- Delete access/refresh tokens from secure storage after sending the appropriate revocation request.
- Clear account data from caches and screens.
- Stop background refresh, push actions, and jobs bound to the session.
- Clear cookies in webviews if the app manages separate webview sessions.
- Do not delete shared data or offline data belonging to other accounts on the device.
- Handle offline logout: mark locally logged-out, delete credentials, and send revocation once connectivity returns if tokens are still held securely for retry per policy.

If the client deletes the refresh token before sending revocation and retains no protected copy for retries, the server may never receive the revocation request. A stateful logout transaction can be designed, but never store raw tokens in logs or insecure locations just for retries.

### Desktop App

- Delete tokens and session cookies from application-managed profiles/credential stores.
- Stop background processes that might continue using tokens.
- Cancel authenticated subscriptions or connections bound to the session if needed.
- Clear caches containing sensitive data per policy.
- If the app uses external browser SSO, local logout does not necessarily clear the browser IdP session.

### Shared Devices

On kiosks or public computers, logout must appropriately clear UI/cache data, close or lock application windows, delete session cookies, and ensure the server has revoked the session. Do not store "remember me" options or refresh tokens on untrusted devices.

## 9. Logout, WebSockets, Background Jobs, and API Sessions

A session may be used outside standard HTTP requests. Logout must account for active authenticated connections and tasks.

### WebSockets and Streaming

An authenticated WebSocket connection can persist after the session is revoked. The server must associate connections with a subject/session reference and close or reject subsequent messages upon receiving a revoke event. In multi-node systems, events must be broadcast to the node holding the connection.

### Background Jobs

A background job created before logout may continue running. You must determine:

- Does the job run under its own service identity or on behalf of the user?
- Should the job be canceled when the user logs out or allowed to complete?
- Does the job re-check authorization at execution time?
- Are delegated tokens revoked along with the session?
- Is there auditing to trace actions initiated prior to logout?

Do not use user session cookies as long-lived credentials for workers. Use service/workload identities and least privilege, with separate lifecycle policies.

### API Keys and Long-Lived Credentials

Logout typically does not automatically revoke issued API keys or client certificates. If a user wishes to revoke these credentials, a separate credential management action or an explicit logout-all/recovery policy is needed.

## 10. Consistency, Caching, and Distributed Failures

In multi-node systems, logout may update the session store while another node still holds a cached ACTIVE session. If caches are not invalidated, subsequent requests may still be accepted.

### Designing Revocation Propagation

- Use an authoritative session store.
- Publish revoke events over a message bus or appropriate invalidation mechanism.
- Bound cache TTLs to reduce stale windows.
- Use session version/auth epoch where appropriate.
- Define revocation SLAs for normal and sensitive operations.
- For high-impact actions, check session/account state at the authoritative source.
- When revocation status cannot be verified, fail closed for high-risk actions per policy.

### Logout on Network Failure

If the browser cannot reach the server:

- Clear local credentials so the device stops automatically sending requests.
- Display that server-side session termination could not be confirmed if the system received no acknowledgment.
- When connectivity returns, execute revocation via a safe retry mechanism if the required information remains available.
- Provide a session management page on another device or support workflows to revoke sessions remotely.

Do not report "signed out everywhere" if the system only deleted local cookies and has not confirmed revocation of other sessions.

### Retries and Idempotency

Logout should generally be idempotent: sending the same request multiple times should not cause fatal errors or restore the session. Revoking an already REVOKED session can return success per API semantics. For federated logout, use correlation IDs, deduplication, and bounded retries to avoid loops or duplicate processing.

## 11. Java/Spring Security: Local Logout for Session Cookies

The following example illustrates a Spring Security configuration for a session-based web app. Syntax may vary across Spring Security versions; verify against the application's dependencies before deployment.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.CookieClearingLogoutHandler;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;

@Configuration
class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .addLogoutHandler(new SecurityContextLogoutHandler())
                .addLogoutHandler(new CookieClearingLogoutHandler("JSESSIONID"))
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessUrl("/?signedOut")
                .permitAll()
            );

        return http.build();
    }
}
```

Spring Security protects logout with CSRF by default when CSRF protection is enabled; logout forms should submit POST with a CSRF token. Do not disable CSRF just to make a GET logout link work. `SecurityContextLogoutHandler` and `invalidateHttpSession` help terminate the server-side session; cookie clearing deletes the cookie in the browser.

This is a local logout. The configuration above does not automatically revoke OAuth refresh-token families, does not end an IdP session, and does not implement OIDC back-channel logout or SAML SLO. If the application uses OAuth2/OIDC, token revocation and federation logout must be added according to the architecture.

### Safe Session Revocation Pseudocode

```java
// PSEUDOCODE: update session state using transaction/CAS.
LogoutResult logout(
        VerifiedPrincipal principal,
        SessionReference currentSession,
        Instant now) {

    if (principal == null || currentSession == null) {
        return LogoutResult.NOT_AUTHENTICATED;
    }

    int changed = sessionStore.revokeIfActive(
            principal.subjectId(),
            currentSession.id(),
            now,
            "USER_LOGOUT"
    );

    tokenFamilyStore.revokeForSession(
            principal.subjectId(),
            currentSession.id(),
            now
    );

    eventPublisher.publish(
            new SessionRevoked(
                    principal.subjectId(),
                    currentSession.reference(),
                    now
            )
    );

    return changed == 1
            ? LogoutResult.REVOKED
            : LogoutResult.ALREADY_INACTIVE;
}
```

The pseudocode illustrates the concept; in production, session revocation and token-family revocation require transactions/outbox or consistent retry mechanisms. Do not mask token family revocation errors while the UI claims logout all devices has completed. Local logout may succeed while external revocation is pending; status and scope must be clearly represented.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only redirecting to the login page | Old session remains valid | Revoke session server-side |
| Only deleting browser cookies | Copied cookies still work | Invalidate session ID on the server |
| Logout endpoint uses GET without CSRF | External websites can force browser logout | POST and CSRF protection |
| Deleting cookie with wrong path/domain | Browser keeps the old cookie | Delete with exact cookie name and scope |
| Not revoking refresh tokens | Client or attacker keeps obtaining access tokens | Revoke token/family per scope |
| Assuming revoking refresh token immediately revokes JWT access tokens | Resource server still accepts unexpired tokens | Short TTL, introspection/denylist/version as needed |
| Not distinguishing local and global logout | Users misunderstand sign-out scope | UI and API explicitly state scope |
| Not revoking sessions on other nodes | Requests still accepted from stale cache | Invalidation, versioning, and bounded TTL |
| Back-channel logout does not verify token | Attackers can forge logout events | Verify issuer, audience, event, `sid`/`sub`, and replay |
| SAML SLO trusts unverified responses | Wrong sessions logged out or forged | Verify signature, issuer, destination, and correlation |
| Clearing session while ignoring WebSockets | Old connections keep receiving messages | Bind connections to session and handle revoke events |
| Background jobs use long-lived user sessions | Jobs continue unexpectedly after logout | Separate service identities and lifecycles |
| Logout reports success before revocation finishes | Users have false expectations | Clear completed/pending status |
| Retries produce duplicate events or errors | Unstable distributed logout | Idempotency, deduplication, and correlation IDs |
| Logging tokens/cookies during logout | Credential leakage in log systems | Redaction and minimal audit metadata |
| Logout revokes API keys without clear policy | Breaks legitimate integrations | Separate session logout from credential management |
| Not notifying about suspicious session changes | Users fail to detect revoked sessions | Notification via verified channels per policy |

## 13. Logout Testing Matrix

| Case | Action/Data | Expected Result |
| --- | --- | --- |
| Successful local logout | User POSTs logout with valid CSRF | Server session revoked and cookie deleted |
| Reusing old cookie after logout | Send protected request with old session ID | Server rejects |
| Repeated logout | Resend request for an already revoked session | Idempotent; does not create a new session |
| Logout CSRF | External site tries to force logout request | CSRF protection rejects |
| GET logout | Send GET to state-changing endpoint | Does not perform logout if policy requires POST |
| Wrong cookie path/domain | Delete cookie with scope different from original | Test detects cookie still persists |
| Session expired before logout | Logout with an EXPIRED session | Does not resurrect session; returns appropriate result |
| Logout current device | Revoke current session | Other sessions remain active per policy |
| Logout all devices | Revoke all ACTIVE sessions | Old sessions rejected across all nodes |
| Refresh token revoked | Use old refresh token after logout | Authorization server rejects |
| Unexpired Access JWT | Call API after refresh-token revocation | Behavior matches TTL/introspection/version policy |
| OIDC end-session | RP sends request to configured OP | IdP session terminates per profile |
| Unregistered OIDC post-logout URI | Attempt redirect to unknown URI | OP rejects redirect |
| Valid back-channel logout | OP sends valid Logout Token | RP revokes matching `sid`/`sub` session |
| Invalid Logout Token signature | Modify payload/signature | RP rejects |
| Logout Token replay | Resend already-processed `jti` | RP rejects or deduplicates |
| Logout Token wrong audience | Token intended for another client | RP rejects |
| Valid SAML LogoutRequest | Request with valid issuer/signature/session index | SP ends corresponding session |
| SAML LogoutRequest wrong issuer | Sent from untrusted source | SP rejects |
| SLO participant timeout | One RP fails to respond | Record partial/failure status, do not report all complete |
| Stale cache | Request hits node that has not received revoke event | Blocked per SLA and version/TTL mechanisms |
| WebSocket after logout | Send message on old connection | Connection closed or message rejected |
| Background job | Logout while job is running | Job follows defined lifecycle/service policy |
| Offline logout | Client cannot reach server | Delete local credentials; do not claim server revocation confirmed |
| Audit redaction | Inspect logout logs | No cookies, raw session IDs, tokens, or secrets |
| Shared device | Logout then press Back | Sensitive data not exposed and protected APIs reject |

Beyond unit tests, integration tests are needed across multiple browsers, mobile storage, multiple nodes, cache invalidation, token endpoints, IdP/SP test environments, callback retries, clock skew, WebSockets, and background workers. Use mock tokens in tests; never write production credentials into fixtures or logs.

## 14. Logout Design Checklist

Before shipping, answer:

1. **Scope:** Current logout, current device, single session, or all devices?
2. **State:** Where are sessions/cookies/tokens stored across clients, application servers, authorization servers, and IdPs?
3. **Server invalidation:** Does the server reject old credentials immediately after logout per SLA?
4. **Cookie:** Deleted with exact name, domain, path; appropriate `Secure`, `HttpOnly`, `SameSite`?
5. **CSRF:** Does the logout endpoint use POST and CSRF protection?
6. **Token revocation:** Which refresh tokens/token families/grants need revocation?
7. **Access token:** Are unexpired JWTs handled via TTL, introspection, denylist, or session version?
8. **Federation:** Is OIDC RP-Initiated Logout, front/back-channel logout, or SAML SLO present?
9. **Validation:** Do logout notifications verify issuer, audience, signature, `sid`/`sub`, event, and replay?
10. **Distributed state:** How quickly do caches, WebSockets, and other nodes receive revoke events?
11. **Failure:** If the network/IdP/token endpoint fails, how does the UI describe logout status?
12. **Idempotency:** Are retries safe and free from duplicate execution?
13. **Privacy/audit:** Do logs avoid tokens/cookies and retain only necessary metadata?
14. **User experience:** Do users understand that local logout differs from logout everywhere?
15. **Recovery:** If account compromise is suspected, do users have a way to revoke sessions from another device?

## 15. Practical Exercise

An enterprise uses OIDC SSO for three applications: HR, finance, and source-control. Each application creates its own session cookie. The mobile app stores refresh tokens in secure storage; access tokens are JWTs with a 20-minute lifetime. The current Logout button only deletes the open application's cookie and redirects to the login page. The IdP still retains the SSO session. Some APIs use a cache to verify session versions with a 15-minute TTL. WebSocket connections do not close when sessions are revoked.

**Requirements:**

1. List the credentials/sessions that remain active after the user clicks Logout in HR.
2. Design local logout for HR and describe what must be handled in the browser, HR server, and authorization server.
3. Propose logout all devices, including the session registry, refresh-token family, session version, and node notifications.
4. Describe OIDC RP-Initiated Logout and back-channel logout to end IdP/RP sessions; state limitations if an RP does not respond.
5. Explain how 20-minute unexpired access JWTs are handled after refresh-token revocation.
6. Design a mechanism to close WebSockets and handle background jobs after session revocation.
7. Propose how to display status if local logout succeeds while federation/token revocation is still pending.
8. Write tests for old cookies, logout CSRF, token reuse, stale cache, logout token replay, and participant timeout.

**Self-assessment hints:** Deleting cookies does not revoke server sessions; local RP logout does not automatically terminate the IdP session; revoking refresh tokens does not always immediately invalidate JWT access tokens; caches and WebSockets must receive revocation events; the UI must accurately report completed scope.

---

**Key Takeaway:** Secure logout is the process of **invalidating server-side credentials within the exact intended scope, deleting client-side credentials, and coordinating related sessions/tokens**. For cookie sessions, revoke sessions server-side; for OAuth/OIDC, manage refresh-token families and the limits of unexpired access tokens; for SSO, use federated logout mechanisms and message verification. A UI that redirects back to the login page is only part of logout, not proof that all sessions have ended.
