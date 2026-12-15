# Cross-Tab Logout and Multi-Tab Session Management

In a web application, a user may open the same account across multiple tabs: Tab A viewing a profile, Tab B completing a checkout, and Tab C opening an admin screen. When the user clicks **Logout** in Tab A, the security requirement goes beyond switching Tab A's UI to a login screen. The login session must be terminated at the authentication authority, and all remaining tabs must stop using state and data from the old session.

This lesson belongs to **Browser security** within **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**: trust models, token lifecycles, JWT/opaque tokens, access/refresh tokens, claims, scope, audience, token revocation, and preventing token use after session termination. The focus is on how logout behaves when multiple tabs share one session, particularly in apps using session cookies or OAuth 2.0/OpenID Connect (OIDC).

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **clearing in-tab state**, **terminating a backend session**, **revoking tokens**, and **logging out at the Identity Provider (IdP/OP)**.
- Explain why logging out in one tab does not automatically clear JavaScript memory in other tabs.
- Choose a cross-tab notification mechanism and understand its limitations.
- Design a logout flow resilient against in-flight requests, refresh tokens, sleeping tabs, and network failures.
- Verify that the backend rejects requests using a logged-out session even when another tab's UI has not updated yet.

## 2. Why Do Multiple Tabs Create a Distinct Problem?

Each tab is an independent JavaScript execution context. In-memory variables, application state, and cached data in Tab A do not automatically change when Tab B changes. Meanwhile, same-origin tabs typically share the cookie jar and `localStorage` subject to browser storage partitioning policies.

Initial example:

1. Both Tab A and Tab B send the session cookie to the backend and receive data for Alice's account.
2. Tab A calls the logout API; the backend invalidates the session and returns a cookie-deletion header.
3. Even if the cookie disappears from the shared jar, Tab B still holds Alice's name, transaction list, or `isAuthenticated` flag in memory.
4. If Tab B continues issuing API requests, the backend must reject the old session. Tab B must also wipe its UI and caches so sensitive data is no longer displayed.

**Core principle:** cross-tab signaling synchronizes **user experience**; terminating the session and validating tokens on the backend forms the **security boundary**.

### How Far Are Components Shared?

| Component | Typical Scope | Implication at Logout |
|---|---|---|
| JS variables, React/Vue state, in-memory cache | Per tab or per document | Other tabs must clear their own state upon receiving a signal or detecting invalidation. |
| `sessionStorage` | Per tab and origin; has some initial cloning behavior on certain new-tab opens | Cannot be used for reliable cross-tab logout synchronization. |
| `localStorage` | Eligible documents within the same origin and storage partition | Fires `storage` events in other documents; should not hold sensitive access/refresh tokens. |
| `BroadcastChannel` | Permitted contexts within the same origin and storage partition | Delivers logout messages quickly, but sleeping or closed tabs are not guaranteed to receive them. |
| Cookies | Shared cookie jar scoped by domain/path and browser policy | Backend can invalidate the session even while another tab's UI state lingers; `HttpOnly` cookies cannot be read by JavaScript. |
| Backend session or revocation state | Server-side | Authoritative source deciding whether new requests remain authenticated. |

Tabs in **different origins**, different browser profiles, or separate storage partitions do not necessarily observe the same events. Never build security on the assumption that every tab is notified instantaneously.

## 3. Understanding the Four Levels of "Logout"

### 3.1. Local Logout Within a Single Tab

The app clears auth state, cached personal data, and displayed info, then navigates to the login screen. Doing only this leaves valid cookies or refresh tokens intact to restore authentication. **Clearing UI does not equal ending a session.**

### 3.2. Application / Backend Logout

The backend marks the current session invalid (e.g., deleting the session from the session store, setting `revokedAt`, or incrementing a session version), revokes associated refresh tokens when appropriate, and instructs the browser to delete the session cookie. Every subsequent request must be checked against the updated state; if invalid, return HTTP 401.

In a **BFF (Backend for Frontend)** architecture, the browser holds an `HttpOnly`, `Secure`, `SameSite` session cookie while the backend retains OAuth tokens. This avoids storing refresh tokens in JavaScript.

### 3.3. Revoking Access Tokens and Refresh Tokens

Token types behave differently:

- **Opaque access tokens**: resource servers typically rely on introspection or authorization-server state. Revoked tokens can be rejected quickly, subject to introspection cache settings.
- **Self-contained JWT access tokens**: a valid signature, `iss`, `aud`, `exp`, and scope/roles do not guarantee the token has not been revoked. If resource servers check only signatures and `exp`, old JWTs remain usable until expiry. Early invalidation requires session checks, a `jti` denylist, versioning, or another explicit design mechanism.
- **Refresh tokens**: can be revoked at the authorization server; with refresh token rotation, invalidate the current token and handle the entire token family per policy on logout. Prevent another tab from refreshing and recreating the session.

A secure logout design explicitly states its **revocation guarantee**: immediate backend invalidation, or accepting short-lived access tokens remaining valid for a bounded window. Never promise "logout invalidates every JWT instantly" unless revocation checks are actually implemented.

### 3.4. Identity Provider Logout (OIDC)

An application (Relying Party, RP) may end its own session while the Single Sign-On session at the OpenID Provider (OP/IdP) stays active. When the user returns, the OP can log them back in without prompting for a password. If requirements call for ending the SSO session as well, the RP must invoke a supported OP logout flow such as **RP-Initiated Logout**, in addition to clearing the local session.

OIDC also defines **Front-Channel Logout** and **Back-Channel Logout** for the OP to notify connected RPs. Front-channel depends on the browser and can be constrained by third-party cookies or tabs/iframes; back-channel uses server-to-server notifications where the RP must validate the logout token thoroughly. Never treat an internal `BroadcastChannel` as a global SSO logout mechanism across origins.

## 4. How Should Multi-Tab Logout Proceed?

Assume a system uses a **__Host-session** cookie (`Secure`, `HttpOnly`, `Path=/`, no `Domain`) and a POST logout API.

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Tab A
    participant S as Backend
    participant B as Tab B
    U->>A: Clicks Logout
    A->>S: POST /api/session/logout (cookie + CSRF)
    S->>S: Invalidate session, revoke relevant refresh tokens
    S-->>A: 204 + expired Set-Cookie
    A->>A: Clear auth state, caches, abort in-flight requests
    A-->>B: BroadcastChannel / storage: LOGOUT
    B->>B: Clear state, caches, abort requests
    B->>B: Navigate to login screen
    B->>S: Late or post-logout request
    S-->>B: 401 because session is invalid
~~~

At the design level, the order of responsibilities is:

1. **The backend finalizes logout.** The endpoint accepts POST, validates permission over the session, and enforces CSRF defense for cookie auth; session invalidation should be idempotent so retries behave consistently.
2. **The initiating tab awaits backend confirmation.** Once the backend confirms success, the tab clears state/caches, halts old-session operations, and broadcasts the logout event. On network failures or unconfirmed responses, the UI indicates an uncertain state and offers retry rather than pretending the server session ended.
3. **Other tabs clean up immediately upon notification.** Sleeping tabs or tabs that missed the event must revalidate the session on wake/focus, upon receiving 401, or before sensitive operations.
4. **The backend rejects late requests.** Browser events cannot recall packets already on the wire; server authorization rules and revocation timestamps decide which requests succeed.

### Why Not Simply Call `localStorage.clear()`?

It affects only `localStorage` for that origin without invalidating `HttpOnly` cookies, backend sessions, or copied tokens, and can wipe unrelated preferences. Instead, delete **explicit auth keys** and sensitive data caches while performing server-side logout.

### Why Is CSRF Protection Required?

Because browsers auto-send cookies on matching requests, a state-changing endpoint like logout needs proper CSRF protection: session-bound CSRF tokens, valid `Origin`/`Referer` checks, and appropriate `SameSite` settings. `SameSite` helps, yet should not be the sole control in every architecture. Never implement logout as a side-effecting GET endpoint.

## 5. Synchronizing Logout in the Browser: BroadcastChannel, Storage, and Revalidation

A practical architecture combines three complementary layers:

| Mechanism | When Used | Limitations |
|---|---|---|
| **BroadcastChannel** | Near-instant `LOGOUT` notification across eligible tabs. | Retains no history; tabs opened later, closed, or storage-partitioned may miss it. |
| **storage event** | Fallback: write a non-sensitive marker to `localStorage`; other tabs receive the event. | Does not fire on the writing tab itself; subject to storage access and shared partitioning. |
| **Session revalidation** | On page load, tab focus, return from background, 401 receipt, or before high-risk actions. | Adds latency and network cost; requires handling race conditions and server responses. |

Never broadcast access tokens, refresh tokens, ID tokens, or account data over cross-tab channels. A minimal message like **{ type: "LOGOUT", version: 1 }** suffices to instruct tabs to clear state. A `localStorage` marker is never authentication proof and must never substitute for backend sessions.

### Frontend TypeScript Example

This example illustrates coordination for a **cookie-session / BFF application**. State/cache cleanup and routing functions are adapters wired to your app framework. Call `onLogoutConfirmed` only after the server API confirms logout succeeded.

~~~ts
type SessionEvent = {
  type: "LOGOUT";
  version: 1;
  id: string;
};

const CHANNEL_NAME = "app-session-events-v1";
const LOGOUT_MARKER = "app-session-last-logout-v1";

const channel =
  typeof BroadcastChannel !== "undefined"
    ? new BroadcastChannel(CHANNEL_NAME)
    : null;

let signedOut = false;
const inFlightControllers = new Set<AbortController>();

// App adapters: clear auth state, personal data, and old-session caches.
declare function clearAuthStateAndPrivateCaches(): void;
declare function showLoginScreen(): void;
declare function getCsrfToken(): string;
declare function showLogoutError(message: string): void;

function registerProtectedRequest(controller: AbortController): () => void {
  inFlightControllers.add(controller);
  return () => inFlightControllers.delete(controller);
}

function applySignedOutState(): void {
  if (signedOut) return;
  signedOut = true;

  for (const controller of inFlightControllers) controller.abort();
  inFlightControllers.clear();
  clearAuthStateAndPrivateCaches();
  showLoginScreen();
}

function onLogoutConfirmed(): void {
  const event: SessionEvent = {
    type: "LOGOUT",
    version: 1,
    id: crypto.randomUUID(),
  };

  // Both channels are best-effort; backend already invalidated the session.
  try {
    channel?.postMessage(event);
  } catch {
    // Other tabs must still revalidate session when reactivated.
  }
  try {
    localStorage.setItem(LOGOUT_MARKER, event.id);
  } catch {
    // May be blocked by privacy/storage settings.
  }
  applySignedOutState();
}

channel?.addEventListener("message", (message: MessageEvent<SessionEvent>) => {
  if (message.data?.type === "LOGOUT" && message.data.version === 1) {
    applySignedOutState();
  }
});

window.addEventListener("storage", (event: StorageEvent) => {
  if (event.key === LOGOUT_MARKER && event.newValue !== null) {
    applySignedOutState();
  }
});

async function logout(): Promise<void> {
  try {
    const response = await fetch("/api/session/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRF-Token": getCsrfToken() },
      cache: "no-store",
    });
    if (!response.ok) throw new Error("Server has not confirmed logout");
    onLogoutConfirmed();
  } catch {
    showLogoutError("Unable to confirm logout. Please try again.");
  }
}
~~~

**Scope of this example:** `registerProtectedRequest` is effective only when every sensitive request registers its `AbortController` and unregisters on completion. Browser aborting does not guarantee the server has not already received or processed the request. Real systems also need a logging-out state locking new mutations, guards against late callbacks, preventing stale-session cache writes, and closing `BroadcastChannel` on context teardown.

`getCsrfToken` represents the app's existing CSRF integration; never place session secrets into `localStorage`. The API uses CSRF tokens per backend contract or an equivalent anti-CSRF mechanism.

### Restoring Consistency When Tabs Miss Events

On every app initialization, query a session-check endpoint (e.g., `GET /api/session/me`) before treating the user as authenticated. When a tab regains focus or returns from background, revalidate with debouncing to avoid excess traffic. If the server returns 401, clear state as on `LOGOUT`; if a different identity is returned, replace caches and state for the new principal.

Note that **401 does not always mean global logout**: an access token may simply have expired while the session can still validly refresh. Emit session-ended events only once refresh/session verification confirms continuation is impossible. HTTP 403 usually indicates missing resource permissions rather than an expired session.

A `localStorage` marker is merely a hint, never the sole source of truth for restoring state. A newly opened tab post-logout must rely on server authentication checks.

## 6. Backend Contract and Commonly Missed Details

A cookie-based logout endpoint contract might look like:

~~~http
POST /api/session/logout HTTP/1.1
Cookie: __Host-session=...
X-CSRF-Token: ...

HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

On the server, the typical sequence is:

1. Identify the session from the cookie and verify the logout request against CSRF policy.
2. Invalidate the session in shared state; ensure other API nodes observe revocation within the committed consistency model.
3. Revoke associated refresh tokens or OAuth grants when it is the application's responsibility; handle concurrent refreshes safely.
4. Send an expired `Set-Cookie` **matching the exact name, Path, and Domain** used at creation. For `__Host-` cookies, omit Domain and set `Path=/`.
5. Return an idempotent response; prevent unintended caching of session-sensitive responses.

**Deleting the cookie does not destroy the server session.** If the session ID remains valid on the backend, a stolen cookie copy still grants access. Conversely, if the backend revoked the session while a browser retained the cookie due to a failed delete, the server must still reject that cookie.

**Server-side race conditions to handle:** Tab A logs out while Tab B refreshes a token or submits a write. Establish a linearization point for session/token revocation so refreshes after that point fail; for critical writes, validate session and authorization at processing/commit time. Frontend UI locks and `AbortController` only curb extra client requests—they do not replace server checks.

**Post-logout caches:** Clear personal data cached in SPA state, IndexedDB, service workers, or offline stores per session scope. Sensitive HTTP responses should carry appropriate `Cache-Control` (typically `no-store`); never assume route changes clear cached payloads. If using `Clear-Site-Data`, test browser support and deletion scope since directives can wipe broader state than intended.

## 7. When the Application Uses OAuth 2.0 / OIDC

### Access Tokens in the Browser

If the frontend holds access tokens directly, multiple tabs can hold **different copies**. Logging out in one tab must request server/authorization-server revocation per the chosen model and notify other tabs to drop local tokens. Never send tokens across tabs via `BroadcastChannel` to "sync" logins. With JWTs, resource servers verifying offline may continue accepting unexpired tokens; mitigate the window via short TTLs and revocation checks matching system requirements.

### Refresh Token Rotation Across Tabs

If multiple tabs share one refresh token and refresh concurrently, the second request can reuse an already-rotated token, causing errors or triggering replay detection. Implement **single-flight or coordinated refresh** alongside explicit rotation rules. In-browser coordination is only an optimization: the authorization server must still detect and handle reuse/replay itself. In BFF architectures, keeping refresh tokens server-side simplifies concurrency and keeps tokens out of JavaScript.

On logout, pending refresh tasks must be canceled or prevented from writing fresh login state after termination. A `LOGOUT` event must take precedence over a late refresh response.

### OIDC Logout Differs from Tab Synchronization

With **RP-Initiated Logout**, the RP redirects the user to the OP's published `end_session_endpoint` when supported, passing `id_token_hint`, `post_logout_redirect_uri`, and `state` per OP rules. When the browser returns to the app, ensure the local session is terminated.

With **Back-Channel Logout**, the RP receives server-to-server logout messages and thoroughly validates signature, issuer, audience, logout event, timestamps, and session/subject identifiers (`sid` or `sub` as specified), then revokes matching sessions. Across distinct origins, each application manages its own sessions; one origin's `BroadcastChannel` does not span them.

Logging out "this device only," "all tabs in this browser," "all devices," and "entire SSO" are **different scopes**. UI and APIs must communicate scope clearly while the server revokes accordingly (by session ID, token family, account, or OP session). Never infer scope from how many tabs happen to be open.

## 8. Race Scenarios and How to Handle Them

| Scenario | Desired Behavior | Verification Point |
|---|---|---|
| Tab A logs out, Tab B stays open | B clears caches, resets UI; old API calls return 401 once session invalidates. | `BroadcastChannel`/`storage` and backend check. |
| Tab B is sleeping during A's logout | When B wakes, stale state is discarded. | Revalidate on focus/visibility or upon 401. |
| Tab B has an in-flight request during A's logout | No unauthorized mutation succeeds once revocation takes effect. | Server-side session/authorization check; inspect commit boundary. |
| Tab A loses network during logout click | Do not claim server session ended without confirmation. | Show error, allow retry, protect UI while outcome unknown. |
| Tab B receives a late refresh response | Must not resurrect the session A just logged out. | Check session generation/epoch before saving auth state. |
| User logs into Account B after logging out Account A | A's caches and responses never appear in B's session. | Scope caches/requests by session or user; discard stale responses. |
| Two tabs click logout nearly simultaneously | Endpoint responds consistently; final state is logged out. | Idempotency and event-synchronization logic. |
| User logs out of app while IdP session persists | Re-login may occur via SSO. | Distinguish local logout vs. OP logout in product requirements. |
| User holds a JWT copied prior to logout | JWT is not accepted beyond committed revocation window/mechanism. | Replay token against resource server, not just UI check. |

### Refresh Token Race Example

~~~text
T0: Tabs A and B both hold session S1.
T1: Tab B starts a refresh; request is in flight to server.
T2: Tab A logs out; server marks S1 = REVOKED.
T3: Tab B's refresh response arrives late.
T4: B must NOT store the new access token or switch UI to "signed in".
T5: Requests using S1 must still be rejected by the server per revocation policy.
~~~

One frontend pattern uses a **session generation** counter or terminal flag for the active session. Every async request captures the generation when started; logout increments the generation and marks the session ended. Callbacks commit auth state only if the generation still matches and the session has not ended. This blocks late responses from reviving stale UI; true token validity remains enforced by the server.

## 9. Misconceptions That Introduce Vulnerabilities

**"We deleted the token from `localStorage`, so it can no longer be used."** False: previously copied tokens remain intact. Client-side deletion cannot revoke copies; revocation/introspection or waiting for `exp` is required.

**"We broadcast `LOGOUT`, so every tab is logged out."** Uncertain: tabs may sleep, be offline, belong to another origin or partition, or open afterward. The backend must always verify sessions and browsers must revalidate.

**"`HttpOnly` cookies automatically sync logout across the UI."** `HttpOnly` prevents JS from reading cookies, not needing to reset auth state and caches in open tabs. UI sync remains necessary.

**"Once the access token expires, logout is complete."** A valid refresh token can mint new access tokens. Consider the entire token and session lifecycle.

**"On receiving 403, broadcast `LOGOUT` to all tabs."** 403 can simply mean insufficient scope or resource permissions. Do not automatically turn authorization denials into logout.

**"Checking JWT `exp` and signature proves the session wasn't logged out."** False if the system supports early revocation. Add revocation state checks or an explicit model accepting JWTs until TTL.

**"`BroadcastChannel` is a trusted channel for passing tokens."** Any same-origin script can join the channel; under XSS, messages lose confidentiality. Send minimal signals only and mitigate XSS via CSP, encoding, dependency hygiene, and related controls.

## 10. Design and Testing Checklist

A sound multi-tab logout design should answer these questions:

- **Scope:** logging out one tab, one browser session, all devices, or full SSO? Is this communicated accurately to users?
- **Server:** which sessions and refresh tokens are invalidated; how long can access tokens remain valid; how are concurrent requests handled?
- **Browser:** are state, caches, and in-flight requests cleared; are tabs notified; does revalidation trigger on reopen/focus/401?
- **Storage:** could tokens leak via `localStorage`, URLs, logs, `BroadcastChannel`, or caches? Are cookies configured with correct `HttpOnly`, `Secure`, `SameSite`, and `Path`/`Domain`?
- **Defenses:** does logout POST enforce CSRF protection; are private responses served with proper cache policies; are tokens checked for issuer, audience, expiry, scope, and revocation per contract?
- **Resilience:** under network drops, missed notifications, sleeping tabs, late refreshes, or concurrent logouts, does the system guarantee terminated sessions are never resurrected?

Run a real two-tab integration test: open a private data page in both A and B; log out in A; verify B clears its UI, requests carrying old cookies/tokens are rejected by the backend, refresh cannot re-establish access, and a newly opened tab does not restore the old session. Repeat with B backgrounded, slow networks, concurrent requests, and switching to a different account.

## 11. Knowledge Check

1. Tab A receives HTTP 204 after logout, yet Tab B still shows the user's name in the navbar. Is this a UX bug or a security bug? What conditions turn it into a real risk?
2. Why are `storage` events and `BroadcastChannel` insufficient to guarantee logout across all tabs and all devices?
3. If an access token is a self-contained JWT with 10 minutes remaining, what mechanisms allow rejecting stolen tokens immediately on logout?
4. What issues can refresh token rotation encounter when two tabs refresh concurrently, or when logout interleaves?
5. An OIDC application terminates its local session, yet clicking Login automatically signs the user back in via SSO. Which logout flow must be distinguished or added?

**Key takeaway:** tab synchronization ensures UI consistency, whereas server-side session/token invalidation determines whether old credentials remain accepted. Complete logout requires both, alongside state revalidation when tabs miss notifications.
