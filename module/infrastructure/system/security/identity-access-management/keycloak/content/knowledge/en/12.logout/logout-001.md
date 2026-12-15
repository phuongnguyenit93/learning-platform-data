# Application Logout Differs from Keycloak Logout

A user clicks **Sign Out** in the learning portal, reopens the page, and immediately sees themselves logged in. This behavior does not necessarily mean the logout button is broken. The application may have terminated its own session while the single sign-on (SSO) session at Keycloak still exists. When the application sends a new login request, Keycloak recognizes that session and issues an authentication result without asking for the password again.

To design logout properly, two separate questions must be answered: **which state needs to be destroyed** and **which component holds that state**. In a centralized identity system, no single cookie or token deletion operation by itself represents the entire logout process.

This lesson belongs to the Keycloak Logout chapter and focuses on the boundary between applications and the identity management platform. The examples use protocol and session concepts applicable to web applications, SPAs, mobile applications, and services across multiple programming languages.

## 1. One Login Creates Multiple State Layers

Suppose an organization has two applications using the same `academy` realm:

- `learning-portal`: learners view courses.
- `exam-console`: learners take exams.
- Keycloak is the shared identity provider for both clients.

After a learner signs in, the system may simultaneously hold the following states:

| State Layer | Managed Where | Role | Who Is Responsible for Terminating? |
|---|---|---|---|
| Application session | Application backend or application session store | Binds browser requests to the authenticated user | The application itself |
| Application cookie | Browser, scoped to the application's domain and path | Carries the application session identifier | The application sends an expired cookie with matching attributes |
| SSO session at Keycloak | Keycloak | Allows the user to access clients without re-authenticating per policy | Keycloak |
| Keycloak login cookie | Browser, on Keycloak's origin | Helps Keycloak identify the browser session | Keycloak through its responses |
| Client session attached to SSO session | Keycloak | Tracks each client's participation in the session | Keycloak, according to the logout operation and scope |
| Access token and refresh token | Application, browser, or device depending on architecture | Calls APIs and requests new tokens | The client manages its copy; the server decides validity |
| Session at an external IdP | Identity provider federated with Keycloak | Allows authentication via another provider | That provider, if a logout flow is integrated |

In a backend-for-frontend architecture, the browser typically holds only the application session cookie; the backend holds the tokens. An SPA may hold tokens in memory. A mobile application may store credentials in the device's secure storage. Regardless of how they are stored, these layers have separate lifecycles.

An application cannot arbitrarily delete cookies on Keycloak's origin using JavaScript. Conversely, Keycloak cannot directly modify an application's private session store unless the application provides a mechanism to receive and process logout notifications.

```mermaid
flowchart LR
    Browser[Browser]
    AppA[Application A\nOwn session A]
    AppB[Application B\nOwn session B]
    KC[Keycloak\nSSO session and client sessions]
    API[API\nValidates access token]
    IdP[External IdP\nOwn session]
    Browser --> AppA
    Browser --> AppB
    AppA --> KC
    AppB --> KC
    AppA --> API
    KC --> IdP
```

The connecting lines represent integration relationships; they do not mean that terminating state at one node automatically removes all state at the remaining nodes.

## 2. Application Logout: Ending Local Session Usage Rights

**Local logout** is the operation in which an application stops recognizing the user's current session within that application. An implementation with server-side sessions typically performs the following actions:

1. Invalidate the session record in the session store so the old cookie can no longer be used.
2. Send a response deleting the session cookie with the exact name, domain, and path used when creating it.
3. Remove tokens and user information stored by the application for that session.
4. Stop automatic token refresh tasks, connections, or background jobs associated with the user session.
5. Return the UI to an unauthenticated state and avoid displaying private data remaining in UI state.

For an SPA without server-side sessions, clearing authentication state on the client still needs to be paired with a token-handling policy at the API layer. Hiding action buttons or navigating to the home page is only a UI change.

Local logout **does not inherently terminate the SSO session at Keycloak**. Without additional actions, the following situations can occur:

- Application B continues operating using its own session B.
- Accessing a protected area of application A again triggers a new login request.
- Keycloak uses the still-valid SSO session to authenticate that request.
- A creates a new application session; the user does not have to re-enter their password or perform MFA again unless policy requires it.

This is appropriate behavior when the product offers a "Sign out of this application" option. It is misleading if the UI promises "Sign out of all applications".

One distinction to make: deleting a client-side copy of a refresh token is not the same as revoking the refresh token on the server. If another copy has been stolen, clearing the application's memory does not affect that copy. To revoke credentials, the appropriate server-side mechanism must be used with a clearly defined scope of impact.

## 3. Keycloak Logout: Terminating the Central Identity Session

**Logging out of the SSO session at Keycloak** causes Keycloak to terminate the targeted session. In a typical browser flow, that is the user's SSO session in the current realm on that browser. Applications that participated in the session may be notified to terminate their local sessions.

Three boundaries must be kept in mind:

- **One session does not mean all devices.** A session on a classroom computer and a session on a phone may be two separate sessions.
- **One realm does not mean all realms.** Having accounts or federated links for the same person across multiple realms does not merge them into a single session.
- **Ending SSO does not mean all applications have finished processing.** Applications need proper logout integration; communication or processing errors can leave local sessions alive longer.

Administrators can perform session management operations with scopes different from a standard user logout flow. Therefore, when describing a "sign out all" action, it must be clearly stated whether it means all clients in the current session, all sessions of an account in a realm, or another supported and tested scope.

### Comparison by Expected Outcome

| Criterion | Log Out of Application A Only | Log Out of SSO Session at Keycloak |
|---|---|---|
| Application A's own session | A must actively destroy it | A must still actively destroy it or handle notification |
| Associated SSO session | May remain valid | Terminated according to the operation scope |
| Application B's own session | Usually preserved | Requires a logout notification or detection mechanism to terminate |
| New login via the same SSO session | Can complete immediately | Can no longer use the terminated SSO session |
| Already-issued access tokens | Do not vanish from places holding copies | Does not guarantee APIs validating JWTs locally will immediately reject them |
| Sessions on other devices | Unaffected by A's local logout | Must not be assumed to have been terminated |
| External IdP session | Usually preserved | Depends on capability and configuration to propagate logout to the IdP |

This table describes responsibility boundaries. To determine the outcome in a specific system, both Keycloak's configuration and how each client manages sessions must be examined.

## 4. Two Typical Flows

### 4.1. Local Logout Followed by Re-login Flow

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application A
    participant K as Keycloak
    U->>A: Log out of A
    A->>A: Destroy session A and clear authentication state
    A-->>U: Logged-out page
    Note over K: SSO session still exists
    U->>A: Reopen feature requiring login
    A-->>U: Redirect to login request
    U->>K: Authentication request with SSO cookie
    K-->>U: Authentication result based on SSO session
    U->>A: Return to login callback
    A->>A: Create new session A
```

The user sees themselves "immediately logged back in" because A created a new session after logout. The two possibilities can be distinguished via logs or session identifiers: the old session still being accepted is a session-destruction bug; a new session created via SSO may be intentional design behavior.

### 4.2. Application Requests Keycloak to Log Out

In OIDC, the application acts as a relying party, abbreviated as RP. RP-Initiated Logout is the flow where the RP sends the browser to the identity provider's logout endpoint. The endpoint can be obtained from the `end_session_endpoint` field in the discovery document. Common parameters include `id_token_hint`, a registered `post_logout_redirect_uri`, and `state` to bind the return trip to the initiating request. [RP-Initiated Logout Specification](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application A
    participant K as Keycloak
    participant B as Application B
    U->>A: Request SSO logout
    A->>A: Prepare logout info, destroy session A
    A-->>U: Redirect browser to end_session_endpoint
    U->>K: Logout request
    K->>K: Identify and terminate SSO session
    K->>B: Logout notification if configured
    B->>B: Invalidate matching session B
    K-->>U: Confirmation page or redirect to registered URL
    U->>A: Public post-logout page
```

The diagram shows the expected outcome when component B supports and successfully processes the notification. Receiving the callback at A should not be treated as proof that all applications have completed session destruction.

## 5. Framework-Agnostic OIDC Implementation Example

In Keycloak, the OIDC logout endpoint has the form `/realms/{realm-name}/protocol/openid-connect/logout`. The URL should be retrieved from the trusted issuer's discovery document to avoid assumptions about context paths or reverse proxy paths. For redirecting back to the application, the `Valid Post Logout Redirect URIs` configuration must allow the target URL; Keycloak also identifies the client from an appropriate parameter such as `id_token_hint` or `client_id`. [Keycloak Endpoints Documentation](https://www.keycloak.org/securing-apps/oidc-layers), [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Example simulated configuration data for a test environment:

```text
Issuer: https://sso.example.test/realms/academy
Client ID: learning-portal
Post-logout page: https://learn.example.test/signed-out
```

The following code only illustrates URL construction and does not include session management, storing `state`, or handling the callback:

```javascript
function buildLogoutUrl(endSessionEndpoint, idToken, logoutState) {
  const url = new URL(endSessionEndpoint);
  url.searchParams.set("client_id", "learning-portal");
  url.searchParams.set("id_token_hint", idToken);
  url.searchParams.set(
    "post_logout_redirect_uri",
    "https://learn.example.test/signed-out"
  );
  url.searchParams.set("state", logoutState);
  return url.toString();
}
```

`idToken` here is the ID token previously issued to the client, not an access token and not a refresh token. Do not put the client secret in the URL or in browser code. Do not write full URLs containing tokens into application logs, analytics logs, or frontend monitoring tools.

A server-side design may use the following sequence:

```text
POST /logout
  verify the request truly comes from a valid user, apply CSRF protection
  read the information needed to build the logout request from the current session
  generate a random, short-lived, single-use state
  store the logout transaction in a mechanism that remains available after destroying the login session
  build the logout URL from trusted metadata and fixed configuration
  invalidate the application session in the session store
  delete session cookies, tokens, and related state
  redirect the browser to Keycloak

GET /signed-out
  if a callback state is present, validate it against the corresponding logout transaction
  consume the transaction, disallowing replay
  display the public signed-out page
```

The mechanism holding the logout transaction should not depend solely on the session record that was just deleted. If `state` lives inside the destroyed login session, the callback has no data left to verify against. A short-lived transaction store or a separate appropriately protected cookie can be used; the choice depends on the application architecture.

The `/signed-out` page needs to be accessible while unauthenticated. If that page immediately redirects into the login flow, users may see a confusing loop or be immediately logged back in by an external IdP. Provide a clear sign-in button so users can intentionally start a new session.

If Keycloak is unreachable after A has destroyed its session, A must still keep the local logged-out state and accurately report that the central SSO termination step has not been confirmed. Do not restore session A just to hide a central logout error.

## 6. Why Might Application B Still Keep Working?

Application B may use its own cookie and a separate session store. After Keycloak terminates SSO, if B only checks B's cookie, it has no reason to know the session changed in another system.

Two common notification delivery methods are:

| Mechanism | Transport Path | Key Conditions |
|---|---|---|
| Front-channel logout | Through the user's browser | Depends on browser behavior, iframes, cookie policy, and CSP |
| Back-channel logout | Keycloak directly calls the application's endpoint | Application must receive, verify the notification, and destroy the right session |

Keycloak describes back-channel as a mechanism that communicates directly with the client, suitable even when session termination is initiated from administration. Front-channel depends on the browser of the relevant session and can be interrupted if the user closes the page before all requests are sent. [Keycloak OIDC Logout Guide](https://www.keycloak.org/docs/26.8.0/server_admin/).

With OIDC back-channel, the application must verify the Logout Token before destroying the session: signature, issuer, audience, issued-at time, logout event, and session or user identifier. The notification must contain `sid` or `sub`; `sid` is interpreted within the issuer scope. When only `sub` is present, the processing scope differs from a notification targeting a single `sid`. There must be protection against re-processing causing unintended side effects. [Back-Channel Logout Specification](https://openid.net/specs/openid-connect-backchannel-1_0-final.html).

In terms of application design, a mapping from the identity session to local sessions must be maintained. If A or B runs multiple instances, a notification arriving at the first instance must invalidate the session across all remaining instances. Deleting only an in-memory record of a single process does not meet this requirement.

Repeated valid notifications should produce a safe outcome when the session is already gone. An endpoint returning success should not merely mean "HTTP request received"; the system must be able to observe both notification verification and actual session destruction.

## 7. Tokens After Logout: Distinguishing Stop Issuing New vs. Stop Accepting

An access token is already-issued data. Terminating a session cannot retrieve every copy of that data. An API that only validates a JWT by signature, issuer, audience, and expiration can continue accepting the token until it expires if no additional revocation information is present.

Example raised by an operations team:

```text
10:00:00  Keycloak issues access token, exp = 10:05:00
10:01:00  User logs out of SSO
10:01:10  A copy of the old access token is sent to the API
10:05:00  Access token expires per exp
```

If the API only validates tokens locally, logging out at 10:01 does not automatically cause signature verification at 10:01:10 to fail. When evaluating a requirement that "logout must block immediately", you must specify the mechanism the API uses to learn of the new state: application session checks, introspection with an appropriate caching policy, a revocation list, or another deployed coordination mechanism.

Token revocation is a separate operation in OAuth. The scope of impact across refresh tokens, access tokens, and grants depends on the server's mechanism; propagating revocation state may also involve latency. [RFC 7009 on Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009).

A logout policy should separate three questions:

1. Does the client stop using and delete the session's credentials?
2. Does Keycloak refuse to continue the session or issue new tokens using the associated credentials?
3. Does the API reject already-issued access tokens within the timeframe required by the business?

Do not use refresh failure as the sole proof that all access tokens are invalid. Conversely, seeing an API still accept a JWT for a short window is not enough to conclude the SSO session was not terminated.

Offline tokens also require a separate policy. The purpose of offline access is to allow operation independent of an open browser session. Therefore, do not build an offline access revocation procedure on the assumption that standard browser logout will revoke all offline credentials; the supported revocation mechanism in the deployment must be identified and tested.

## 8. External Identity Providers and SAML

When Keycloak is federated with an external IdP, the user has an additional session layer. Keycloak may have ended its session while the IdP still holds a session. A new login request may send the user to the IdP and then return to Keycloak without prompting for credentials again.

Therefore, a user being logged back in quickly may stem from:

- The Keycloak SSO session has not ended.
- The Keycloak session has ended, but the external IdP session still exists.
- The application did not properly destroy its local session.
- The application itself initiates a new login flow after logout.

These causes require different remedies. Do not attempt to fix this by wiping all cookies in the user's browser.

With SAML, the session layers still exist, but logout coordination uses SAML Single Logout mechanisms, such as exchanging LogoutRequest and LogoutResponse over a supported binding. Deleting application cookies does not automatically trigger SAML Single Logout; calling the OIDC logout endpoint also does not replace the SAML configuration of a service provider. When a realm integrates both OIDC and SAML, each client's scope and behavior must be tested according to the protocol it uses.

Logout also differs from deleting an account, removing a role, leaving a group, or disabling a user. Those operations alter identity or permissions. Logout primarily changes session lifecycle; the impact of permission changes on existing tokens requires a separate policy.

## 9. Choosing Behavior That Fits the Product

### Internal Applications with Multiple Tools

Users want to leave one tool while continuing to use other tools. You can provide "Sign out of this application", perform local logout, and explain that the next visit may reuse SSO.

### Shared Classroom Computers

Users expect the next person not to be able to access their data. The end-session button should perform local logout and request termination of the associated SSO session. If an external IdP is present, IdP behavior and account switching must also be defined. Test criteria must include reopening the application and accessing application B in the same browser.

### Lost Device or Suspected Credential Compromise

A logout button on the current tab does not adequately describe incident response operations. The procedure may need to terminate identified sessions, revoke appropriate credentials, and audit API access paths. The operations team must use actual administrative scopes rather than inferring behavior from a button labeled "Sign Out".

### Multi-Tenant Systems

Before taking action, identify which realm, which client, and which session the tenant is in. When mapping sessions by `sid` or `sub`, bind them to the appropriate issuer so identity contexts are never mixed. Do not take a session identifier from one tenant to look up and destroy a session belonging to another tenant.

## 10. Testing via Observable Behavior

Prepare A and B both logged in through one realm, two browser tabs, plus another session on a different device or browser profile. Record application session identifiers and identity sessions using protected observability mechanisms; do not log raw tokens.

| Scenario | Outcome to Observe |
|---|---|
| Local logout of A | A's old cookie or session identifier cannot access private resources |
| Reopen A after local logout | If SSO remains, a new session A may be created; distinguish this from the old session still being valid |
| Use B after local logout of A | B continues or terminates according to the published product policy |
| SSO logout from A | Keycloak can no longer use the terminated SSO session |
| Use B after SSO logout | B destroys its session via the integrated mechanism or within the committed time limit |
| Resend old access token | Result matches the API's token validation and revocation policy |
| Attempt refresh after SSO logout | Confirm the associated token and session cannot continue within the chosen scope |
| Use session on another device | Result matches the published single-session or multi-session scope |
| Keycloak or B's endpoint temporarily fails | A still performs local logout; the incomplete state is clearly observed |
| Close tab mid front-channel logout | Do not assume all applications received the notification |
| Replay a valid logout notification | Causes no error and does not mistakenly destroy a new session |
| Login via external IdP | Distinguish a still-valid IdP session from an old Keycloak session |

Beyond the UI, observe three sides: Keycloak's logout events, session invalidation results in the applications, and token acceptance decisions at the API. Each side answers a different part of the requirement.

When testing the Back button after logout, old pages may appear from the browser cache. The actual security criterion is that new requests to protected resources must be handled properly; sensitive data in the UI also needs an appropriate caching and state-cleanup policy. Checking only that the URL changed or the page disappeared is insufficient.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only clearing user info in the UI | Server session remains usable | Invalidate the session wherever authentication decisions are made |
| Only deleting the cookie while leaving the session record valid | An old copy of the cookie can still be used | Destroy the server-side session and handle the cookie in sync |
| Only redirecting to Keycloak without handling A's session | A may retain local state | Explicitly design A's session-destruction responsibility |
| Calling logout via a background request and assuming the SSO cookie is handled | Not equivalent to the expected browser navigation flow | Use the standard flow appropriate for the client type |
| Accepting an arbitrary post-logout URL from the request | Can create unwanted redirects | Use registered URLs and trusted configuration |
| Post-logout page automatically forces login | Users see themselves logged back in immediately | Use a public page with an explicit login action |
| Equating logout with revoking all JWTs | APIs may still accept old tokens | Define the invalidation mechanism and window at the API |
| Mapping logout by username only | Can destroy the wrong session or too broadly | Use protocol identifiers and the proper issuer scope |
| Destroying the session on only one application instance | Other instances continue accepting the session | Use a shared session store or an appropriate synchronization mechanism |

An evaluable logout design must explicitly state: which application sessions are destroyed, which SSO session terminates, how related applications receive notifications, how long old tokens remain accepted, and how sessions on other devices or IdPs are affected. When these boundaries are clear, the Sign Out button has a consistent meaning for both users and operations teams.