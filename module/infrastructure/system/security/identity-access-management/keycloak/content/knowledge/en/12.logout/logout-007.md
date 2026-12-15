# Deleting Tokens and Cookies in the Application at the Right Time

A logout flow can call the exact right Keycloak endpoint yet still allow the user to keep acting, or wipe out all tokens too early and lose the data needed to complete the logout request. The issue lies in the processing order and the boundaries between application state, browser state, and the SSO session.

The practical principle is: **block continued session usage as soon as logout begins; prepare the required protocol data before discarding it; then destroy authentication state at the exact place managing it**. Do not wait until the browser returns from Keycloak before beginning to protect the local session.

This lesson belongs to the Keycloak Logout chapter. The examples apply to web applications, SPAs, and backends across multiple languages, independent of any specific security framework.

## 1. Inventorying Data Before Deciding What to Delete

The word "token" is often used as a catch-all name, but the following data items serve different roles:

| Data Item | Purpose | Note During Logout |
|---|---|---|
| Access token | Call protected APIs | Stop sending and delete application-managed copies |
| Refresh token | Request new tokens | Stop refresh tasks, delete copies; revoke if policy requires |
| ID token | Describes the OIDC authentication result | May be needed as `id_token_hint` when preparing the logout request |
| Application session cookie | Carries session identifier to backend | Destroy server session and send expired cookie with exact scope |
| Server-side session record | Decides whether cookie is still accepted | Invalidate at the application's source of truth |
| Keycloak cookie | Helps Keycloak recognize login state | Handled by Keycloak; app cannot delete cross-origin cookies |
| User data in UI | Displays profile, roles, loaded resources | Clear to avoid continuing to display or misusing another account |
| Logout transaction | Binds logout request to callback | Short-lived, separate from the login session just destroyed |

Not every application holds all items in this table. With backend-for-frontend, tokens usually reside on the backend and the browser holds only a session cookie. With an SPA, tokens may reside in the OIDC library's memory.

Keycloak's JavaScript adapter documentation states that access tokens and refresh tokens are kept in memory rather than persisted; it also provides `logout()`, `createLogoutUrl()`, and `clearToken()` for different purposes. Do not create extra copies in `localStorage` just for logout convenience. [Keycloak JavaScript Adapter Documentation](https://www.keycloak.org/securing-apps/javascript-adapter).

Before implementing, map where data actually lives: OIDC library, UI state store, cookies, backend session store, server-side caches, or background tasks. Clearing one `accessToken` field in a component does not affect copies elsewhere.

## 2. Deleting a Copy, Destroying a Session, and Revoking Are Three Separate Operations

**Deleting a copy** causes the application to stop holding credentials at that storage location. For example, setting an in-memory token reference to null and removing the token from a state store.

**Destroying an application session** causes the application's authentication mechanism to stop accepting the current session. If the backend has a session store, the record in that store must be updated or deleted. Deleting only the browser cookie does not invalidate a stolen copy of the cookie on the server.

**Revoking at the identity server** alters credential or session validity through a supported mechanism. Deleting a refresh token from the browser is not equivalent to sending a successful revocation request to the identity provider.

Three key consequences follow:

1. Deleting tokens in the application does not automatically terminate the Keycloak SSO session.
2. Terminating the SSO session does not automatically clean up all UI data and application-specific caches.
3. Deleting every copy the application knows about does not prove that a copy exposed elsewhere has been removed.

JWT access tokens carry an additional limitation: an API checking only signature and expiration may keep accepting an old token until expiry unless additional revocation information exists. When the business requirement is "stop all access immediately", the API's access decision point must also be designed, not just a client-side token-deletion function.

## 3. Processing Order Should Start with a Logout Barrier

A sound flow can be organized into states:

```mermaid
stateDiagram-v2
    [*] --> Authenticated
    Authenticated --> LoggingOut: User requests logout
    LoggingOut --> LocalSignedOut: Destroy session and clear local data
    LocalSignedOut --> SSOLogoutPending: Redirect to Keycloak if needed
    SSOLogoutPending --> SignedOut: Complete or return to public page
    SSOLogoutPending --> LocalOnly: Could not confirm SSO termination
    LocalOnly --> SignedOut: Handle per policy
```

State names are an application design choice. What must be guaranteed is that once `LoggingOut` is entered, old flows cannot continue creating unintended logged-in state.

### Step 1: Prevent Activity That Could Revive the Session

As soon as a valid logout request is received:

- Stop allowing new API requests under the current identity.
- Stop auto-refresh timers and retry mechanisms using credentials.
- Mark asynchronous results belonging to the old session as no longer permitted to update login state.
- Coordinate tabs or workers sharing state per application design.

Do not wait for a network response from Keycloak before doing these. If the network is slow, a user who clicked logout while the system keeps refreshing is having their local session extended against their intent.

### Step 2: Prepare Minimal Data for the Logout Flow

When performing OIDC RP-Initiated Logout, the application may need the ID token to send `id_token_hint`. The logout endpoint comes from `end_session_endpoint` in discovery; `post_logout_redirect_uri` must be registered, and `state` binds the return trip to the logout transaction. [RP-Initiated Logout Specification](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Therefore, prepare the request or library call while the required data is still present. If you delete the ID token first and then invoke a library API that expects the ID token, behavior may differ from expectations—such as losing session-identification context or triggering an extra confirmation step.

Keep only the data needed for the in-progress transaction. Do not retain the entire login session and all tokens simply because "they might be needed again after logout".

### Step 3: Invalidate Application Session and Clear Credentials

On the server side, update the source of truth so the old session is no longer accepted. On the client side, clear application-managed copies and transition the UI to an unauthenticated state.

If policy requires sending a credential revocation request, prepare the data for that operation before forgetting the last copy. Temporarily retaining data to execute a necessary operation must have clear scope, lifetime, and protection. A revocation failure is not a reason to restore the local session.

### Step 4: Navigate to Keycloak If SSO Termination Is Needed

For browser-based flows, navigate the browser through the selected standard logout flow. Background backend requests or `fetch()` calls from an SPA do not automatically produce the same effect as a navigation carrying the relevant cookie context.

The application needs to distinguish "logged out locally" from "SSO logout step confirmed". If Keycloak is temporarily unreachable, keep the local logged-out state and report the outcome accurately as far as is known.

### Step 5: Handle Callback and Clean Up Transaction Data

The callback-receiving page must work when the user is unauthenticated. Validate and consume the logout transaction, clean up temporary data per policy, and display public status.

Do not automatically call login simply because no token remains. A blanket "no token means auto-login" rule across all routes can cause the post-logout page to send the user straight back to SSO immediately.

## 4. Backend-for-Frontend Flow: Destroy Session Before Losing the User

Suppose tokens are kept on the backend and the browser carries an `APP_SESSION` cookie. The user sends a logout request to the application's backend.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Application Backend
    participant S as Session Store
    participant K as Keycloak
    U->>B: Click Sign Out
    B->>A: CSRF-protected POST /logout
    A->>A: Prepare protocol data and logout transaction
    A->>S: Invalidate current session
    A->>A: Clear session-bound tokens and state
    A-->>B: Expired Set-Cookie and 303 to Keycloak
    B->>K: Navigate to logout endpoint
    K->>K: Process Keycloak session and cookies
    K-->>B: Return to public page per logout flow
```

In a single HTTP response, the backend can send both `Set-Cookie` expiring the application cookie and `Location` to redirect. There is no need to keep the application session intact until the callback just to clear the cookie.

Server-side pseudocode:

```text
POST /logout:
    verify valid logout request and CSRF protection
    read required data from current session
    prepare logout request via OIDC library
    create short-lived logout transaction independent of login session

    invalidate session record in shared store
    clear tokens/caches/tasks bound to the session

    send expired session cookie with exact scope
    send Cache-Control: no-store
    redirect to Keycloak logout flow
```

If sessions are cached across multiple instances, the invalidation step must take effect within the system's committed SLA. Deleting the central record while leaving other instances trusting stale session caches for a long time defeats the ordering above.

Another mistake is storing `state` only inside the session record that was just deleted. When the callback returns, the application has no data left to verify against. The fix is a short-lived logout transaction store or a separate appropriately protected mechanism, not keeping the login session ACTIVE.

## 5. Cookie Deletion Must Match Cookie Creation

A cookie is more than just a name. Deletion must target the cookie's exact scope. RFC 6265 describes expiring a cookie using `Set-Cookie`; the name, Domain, and Path must match the cookie being replaced. Cookies with the `HttpOnly` attribute cannot be accessed by JavaScript like ordinary cookies. [RFC 6265 on HTTP State Management](https://www.rfc-editor.org/rfc/rfc6265.html).

### Host-Only Cookie Example

Suppose the application at `https://learn.example.test` sets a cookie:

```http
Set-Cookie: APP_SESSION=session-value; Path=/portal; Secure; HttpOnly; SameSite=Lax
```

This cookie had no `Domain` attribute when created. The logout response from the matching origin can send:

```http
Set-Cookie: APP_SESSION=; Path=/portal; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The detail to watch is `Path=/portal`. If logout sends an expired cookie with the same name but `Path=/`, the old cookie under `/portal` can remain intact.

### Cookie with Domain Example

If the original setup used:

```http
Set-Cookie: APP_SESSION=session-value; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

then the expiration operation must target that matching `Domain` and `Path` scope. Do not add a `Domain` attribute just because applications share a hostname suffix; use the application's actual cookie definition.

A browser can hold multiple cookies with the same name across different scopes. Seeing "APP_SESSION is empty" on one row in DevTools does not prove every cookie with that name was handled. Inspect domain, path, and the cookies actually sent in the subsequent request.

### Things Not to Infer

- `document.cookie` does not list `HttpOnly` cookies, so not seeing one does not mean it does not exist.
- Deleting cookies in the application does not delete Keycloak's login cookie on a different origin.
- Deleting the application cookie does not mean the server-side session record is invalidated.
- Cookies with prefixes or special partitioning mechanisms must be handled according to their configuration and rules; do not strip required attributes when sending the header.

Applications should use a single shared definition of cookie attributes when creating and expiring cookies. Copying name, path, and domain manually across multiple modules makes it easy for the two operations to drift after a configuration change.

## 6. SPA: Prevent Refresh from Completing After Tokens Are Cleared

A common timing bug follows this sequence:

```text
T0  Refresh task starts
T1  User clicks logout
T2  Application clears tokens from state store
T3  Successful refresh response returns
T4  Callback saves new tokens, marking user logged in
```

At T2, deletion actually ran. The bug is that an old result still had permission to write new state at T4.

An authentication generation counter can be used to reject results from an old lifecycle. The example below illustrates the application's orchestration layer; `requestRefresh()` and `installTokens()` are hypothetical functions, not Keycloak APIs:

```javascript
let authGeneration = 0;
let authState = "AUTHENTICATED";

async function refreshForCurrentSession() {
  const generationAtStart = authGeneration;
  const nextTokens = await requestRefresh();

  if (
    authState !== "AUTHENTICATED" ||
    generationAtStart !== authGeneration
  ) {
    return;
  }

  installTokens(nextTokens);
}

function enterLogoutBarrier() {
  if (authState !== "AUTHENTICATED") return false;

  authState = "LOGGING_OUT";
  authGeneration += 1;
  stopRefreshTimer();
  stopAuthenticatedRetries();
  return true;
}
```

After entering the barrier, the application prepares the logout request per supported library flow, then clears state and navigates. A new login must open a new authentication lifecycle under explicit policy.

If an SDK updates its internal token store before resolving the Promise, checking `generation` only outside the Promise does not protect the SDK's internal state. You must coordinate with the SDK's logout, cancellation, or update-control mechanisms, isolate instances by context, or orchestrate at the commit boundary. Do not copy this pseudocode and assume it blocks all side effects inside an SDK.

`AbortController` helps stop waiting on certain requests, but it does not prove the server did not already process that request. A state barrier is still required so stale results never restore UI or sessions.

The same principle applies to data responses: a profile-loading request started before logout must not repopulate name, roles, or private data onto the screen after logout.

## 7. Cleaning UI Data and Memory by Owner

After logout, inspect both authentication data and previously loaded private data. Commonly overlooked locations include:

| Storage Location | What to Review |
|---|---|
| OIDC library memory | Use the library's state-cleanup mechanism |
| UI state store | Remove user info, permissions, and account-bound data |
| Query cache | Cancel pending requests, clear account-specific caches |
| localStorage/sessionStorage | Delete application-owned keys if used |
| IndexedDB | Handle account-bound records or credentials per design |
| Service worker/app cache | Avoid serving private data from an old session to a new session |
| WebSocket or stream connections | Close or re-authenticate per session lifecycle |
| Background jobs | Stop jobs acting on behalf of the logged-out user |

Do not call `localStorage.clear()` indiscriminately if multiple parts of a product share one origin. It can delete settings or data belonging to features outside the session being logged out. Maintain an application-managed key list, namespace, and cleanup mechanism.

Clearing only the client-side API cache is also insufficient if a backend or proxy serves private content from a cache that does not distinguish users. Caching policies for responses containing personal data must align with authentication, alongside logout state cleanup.

Previously rendered data may still appear when using Back or page restoration mechanisms. Page lifecycle and appropriate caching policies must be handled. The resource-protection criterion is that new requests cannot use the old session, while the UI does not continue exposing private data beyond product policy.

Clearing references in JavaScript does not guarantee immediate physical memory overwriting. The practical goal is that the application and libraries no longer use or hold credentials beyond their intended lifecycle, while avoiding writing tokens to persistent storage or logs.

## 8. Multiple Tabs: One Tab Logging Out Does Not Automatically Clean All Tabs

Two tabs on the same origin may share certain storage areas but have separate JavaScript heaps. Clearing a token in tab A's memory does not clear the token sitting in tab B's memory.

A coordination mechanism can broadcast logout events over an appropriate channel such as `BroadcastChannel` or an application-designed state-change notification. Cross-tab notifications only need to carry a signal and minimal coordination info; do not broadcast raw tokens.

```text
Tab A:
  enter logout barrier
  broadcast logout event for current session/generation
  prepare and execute logout flow
  clear A's state

Tab B:
  receive valid signal per application model
  increment local auth generation
  stop refresh and retries
  clear B's state
  transition to unauthenticated UI
```

Sleeping or browser-suspended tabs may process signals late. Therefore, when a tab resumes activity, check session status using the application's mechanism instead of blindly trusting an old `isLoggedIn` flag.

Also avoid having every tab that receives the signal simultaneously start a new SSO logout. One tab can orchestrate the interactive flow while other tabs perform local state cleanup only. Regardless of mechanism, stale notifications must not mistakenly destroy state belonging to a new login outside the intended scope.

Do not rely on directly reading Keycloak's internal cookies for synchronization. That is an implementation detail managed by Keycloak and not part of the application's storage contract.

## 9. Handling Errors Without Unintentionally Restoring Sessions

### Unable to Reach Keycloak

If the local session was destroyed but the SSO step has not completed, the UI must accurately reflect what succeeded. It can show an application-logged-out state and offer an action to retry ending SSO per policy.

Never pull tokens from a backup copy and reinstall them into the auth store just to revert the screen to its previous state. The user already expressed intent to end the session.

### Backend Logout Fails

If the browser cannot reach the backend holding the session, the client may clean up data it owns, but it must not claim the server session was destroyed. In particular, JavaScript has no way to delete `HttpOnly` cookies on its own.

Distinguish this failure from a failure occurring only at the Keycloak step after the backend successfully destroyed its session. Those two states represent different completion levels and require different observability details.

### Callback Never Returns

The user may close the tab right after reaching Keycloak. A good design does not depend on the callback to begin invalidating the application session. Remaining short-lived transaction data should expire on its own or be cleaned up by operational routines.

### Duplicate or Late Callbacks

Repeated callbacks must not create a new session or restore tokens. If the user has already logged in with another account, an old logout callback must also not arbitrarily wipe new state merely because it hits the same URL.

Bind transactions, expiration, consumed state, and session lifecycles. Exact handling depends on the protocol and library, and must be tested under concurrent conditions.

## 10. Sequences to Avoid

| Sequence or Practice | Problem | Better Organization |
|---|---|---|
| Delete all tokens before preparing logout request | Loses needed protocol data | Prepare request or use SDK logout workflow before discarding needed data |
| Call Keycloak logout, wait for callback, then destroy app session | Local session may stay active if flow is interrupted | Destroy local session before or in the response starting navigation |
| Delete tokens while leaving refresh running | Old response may write new tokens back | Use a barrier and async lifecycle controls |
| Delete only browser cookies | Copied cookies may still work at the backend | Invalidate the session on the server |
| Destroy only server session without handling cookies | Browser keeps carrying old ID and UI easily misreads state | Send expired cookies with exact scope |
| Use JavaScript to delete `HttpOnly` cookies | Operation fails to achieve its goal | Have the cookie-owning server send an appropriate `Set-Cookie` |
| Delete Keycloak cookies by guessed names | Wrong origin and relies on internal details | Go through Keycloak's logout mechanism |
| Auto-login whenever token is empty | Post-logout page immediately logs back in | Separate public post-logout route from login-required flows |
| Put tokens into internal URLs or logs for easy retry | Increases places storing credentials | Minimal, protected, short-lived transaction and never log tokens |

A useful practical pattern is placing session destruction and data cleanup into a single component with clear ownership. Screens can call it, rather than each screen writing its own divergent version of token, cookie, and cache deletion.

## 11. Testing the Exact Timing Milestones

A logout test suite must intentionally delay, interrupt, or reorder responses. Testing only on a fast network in a single tab hides many ordering bugs.

| Test Case | What to Observe |
|---|---|
| Click logout with no requests in flight | Tokens, session, cookies, and UI transition to exact expected state |
| Refresh starts before logout, completes after logout | No tokens reinstalled and no login state restored |
| API returns data after logout | Private data is not repopulated into the UI |
| Close tab after navigating to Keycloak | Application session is already invalidated without waiting for callback |
| Keycloak unreachable | Local logout result preserved and unconfirmed step accurately reported |
| Backend unreachable | Do not claim server session was destroyed just because client cleared screen |
| Cookie created with Path other than `/` | Old cookie is actually expired with matching scope |
| Two cookies with same name, different scopes | Do not miss the cookie actually in use |
| Send direct request using old cookie | Backend rejects the destroyed session |
| Tab B has active refresh or background task | Stops or discards results per logout lifecycle |
| Tab B wakes up after sleeping | Does not rely solely on stale in-memory login state |
| Logout then log in with another account | Does not display profile or cached data from the previous account |
| Old logout callback arrives after new login | Does not accidentally restore or destroy the new session |
| Use Back button after logout | New resources are properly protected and UI data follows cache policy |

When verifying, combine DevTools state with server behavior. A cookie disappearing does not prove the session store invalidated the session; an invalidated session store does not prove UI caches are clean; Keycloak logging a logout event does not replace those two checks either.

The right time to delete is when the system has retained just enough data to complete the protocol while already blocking all old flows from continuing to use the identity. A consistent implementation coordinates the logout barrier, request preparation, session invalidation, token cleanup, cookie expiration, and callback handling as steps with clear responsibilities.