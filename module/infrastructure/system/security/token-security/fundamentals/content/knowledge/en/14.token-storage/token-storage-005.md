# Refresh Token Rotation in Browsers

## 1. Scenario: Two Tabs Refreshing a Session Simultaneously

A web application running in a browser uses **OAuth 2.0 Authorization Code + PKCE** to obtain an access token (AT) to call the Orders API. The authorization server (AS) also grants the application a **refresh token (RT)** to maintain the session without prompting the user to interact too frequently.

The user has **two tabs** of the application open. When the access token is about to expire:

1. Tab A sends refresh token `RT0` to the token endpoint.
2. The AS accepts `RT0`, issues `AT1 + RT1`, and **invalidates RT0** under *refresh token rotation*.
3. Tab B, unaware that Tab A already refreshed, also sends `RT0`.
4. The AS detects **a previously used refresh token appearing again**. Per security policy, the AS may revoke the entire **token family**, rendering the `RT1` Tab A just received unusable as well.

```mermaid
sequenceDiagram
    participant A as Browser Tab A
    participant B as Browser Tab B
    participant AS as Authorization Server
    A->>AS: Refresh using RT0
    AS->>AS: RT0 CONSUMED; RT1 ACTIVE
    AS-->>A: AT1 and RT1
    B->>AS: Refresh using old RT0
    AS->>AS: Detect RT0 reuse
    AS->>AS: May revoke entire family
    AS-->>B: invalid_grant
    Note over A,B: Both tabs may have to sign in again
```

A similar failure happens when JavaScript retries on error, a Service Worker and the UI refresh concurrently, or the user reloads the page before the new token response is durably persisted.

**Refresh token rotation in the browser** is therefore not merely "trading an old token for a new one." The design must address **secret storage, XSS prevention, multi-tab coordination, token family state at the AS, revocation, and failure recovery** all at once.

> **Core thesis:** Rotation helps the AS detect potential token copying by allowing **at most one successful use per refresh token value**. Yet in a browser, if legitimate flows fail to coordinate, they themselves can produce signals identical to a replay attack.

This lesson belongs to the **Token storage** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. Its scope covers access/refresh tokens, JWT/opaque tokens, OAuth 2.0/OIDC, scopes, audiences, lifetimes, storage, revocation, and mitigating stolen or replayed tokens.

## 2. Learning Objectives

After this lesson, you should be able to:

- Explain why a browser-based OAuth client is treated as a **public client** and cannot keep a client secret in JavaScript as a trusted secret.
- Describe the `RT0 → RT1 → RT2` lifecycle, token families, and **reuse detection**.
- Compare three architectures: **BFF holding tokens server-side**, **token-mediating backend**, and **SPA managing tokens in the browser**.
- Analyze the pros/cons of **memory, Web Workers, sessionStorage, localStorage, IndexedDB, and HttpOnly cookies**.
- Organize **single-flight refresh** across async tasks, multiple tabs, and backend instances.
- Handle `invalid_grant`, lost responses after AS rotation, and revocation events.
- Design security tests covering XSS, CSRF, token theft, replay, race conditions, and revoked permissions.

## 3. Distinguishing the Two Token Types Before Choosing Storage

| Attribute | Access Token | Refresh Token |
| --- | --- | --- |
| Where used | Resource server/API with matching audience | Authorization server, typically at the token endpoint |
| Purpose | Access resources per granted scope/permissions | Obtain new access tokens within grant bounds |
| Lifecycle | Usually short | May be longer; may use rotation and/or sender-constraining |
| If compromised | Holder of bearer token can try calling APIs | Holder of bearer RT can try sustaining access by minting new ATs |
| Key checks | Signature/introspection, issuer, audience, exp, scope, key binding if used | Client/grant binding, family state, TTL, sender binding, and rotation/reuse |
| Sent to Orders API? | Yes, if token is intended for Orders API | **No** |

**A refresh token is not a long-lived access token.** The resource server must reject a refresh token if someone submits it in `Authorization: Bearer` to a business API.

JWT vs. opaque describes token **format**, not where a token may safely live. A readable JWT payload can leak claims despite a valid signature; an unreadable opaque token remains a critical secret if anyone holding the string can present it. Storage strategies must follow **usage and sensitivity**, not whether a token contains dots or looks like a random string.

### 3.1. Browsers Are Public Clients

When an OAuth client runs entirely in JavaScript/HTML downloaded to a user's machine, **a client secret embedded in source code cannot be treated as confidential**. Users, extensions, or code running in the same environment can inspect and extract it.

For user-present flows, browser-based apps typically use **Authorization Code + PKCE**. PKCE protects authorization code exchange against certain code-interception attacks; it **does not protect refresh tokens after issuance**.

An application with a secure backend (BFF) can act as a **confidential OAuth client** with client authentication held server-side. In that setup, the browser never directly holds OAuth refresh tokens.

## 4. How Does Rotation Work?

Suppose after a valid OAuth flow, the AS issues:

```text
Access token:  AT0, expires in 600 s
Refresh token: RT0, status ACTIVE
Token family:  F-901
```

When AT0 nears expiration, the client sends:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<form_encoded_RT0>
```

In a public client, never hardcode a client secret in JavaScript and pretend confidential client authentication occurred. The AS enforces client/grant bindings and profile security checks. All form values must be properly encoded; a token containing `+` must never be concatenated unencoded into the body because `+` means space in form encoding.

If valid, the AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<AT1>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<RT1>",
  "scope": "orders:read"
}
```

And updates state:

```text
F-901:
  RT0: CONSUMED
  RT1: ACTIVE   <-- sole current token
```

On the next refresh:

```text
RT1 -> RT2, RT1 becomes CONSUMED
RT2 -> RT3, RT2 becomes CONSUMED
...
```

**The client must replace the old RT with the new RT after each successful refresh.** Never keep both `RT0` and `RT1` as interchangeable credentials.

### 4.1. Reuse Detection Differs from Ordinary Refresh Failures

If `RT0` has already been used and someone presents `RT0` again, the AS has evidence that **a credential was used more than once**. This differs from:

- A token sent with broken encoding.
- A completely non-existent token string.
- A token that expired before first use.
- Client authentication failure.
- A token family revoked due to logout.
- Temporary unavailability of the token endpoint.

These errors may all map to `invalid_grant` or other OAuth errors, yet **not every `invalid_grant` is proof of theft**.

### 4.2. Token Families and Revoking Descendants

A family tracks successive refresh tokens within one grant/session:

```text
Family F-901
  RT0 (CONSUMED) ---> RT1 (CONSUMED) ---> RT2 (ACTIVE)
       ^
       |
  RT0 reappears -> reuse signal
```

Upon credible reuse detection, the AS can **revoke RT2 and the entire family** to stop anyone from refreshing further. Reason: the AS normally cannot tell whether the first or second caller presenting the old RT was the attacker.

**Limitation:** Reuse detection cannot stop an attacker from using a token **the first time** if the attacker steals an active RT and wins the race. The attacker can obtain a new access token before the family is revoked. Least privilege, short access token TTLs, sender binding, and access token revocation remain essential.

## 5. Browser-Specific Threat Model

Before choosing storage, identify who the attacker is and what they can do:

| Threat | What Can the Attacker Do? | How Does Rotation Help? |
| --- | --- | --- |
| **XSS** in app origin | Read JS-accessible storage; issue requests/abuse APIs in user context | Can detect copied tokens if reused, **does not stop XSS from using the active token immediately** |
| Malicious extension or compromised device | Observe/modify browser environment per permissions | Bounds token generation issuance; not absolute protection |
| Token leaked via logs, telemetry, URLs | Attacker obtains RT/AT strings | Reuse can signal compromise, yet token may still be used first |
| **Two tabs/workers refreshing concurrently** | Two legitimate requests present the same RT | Can trigger **false positives** without coordination |
| Lost HTTP response | AS consumed RT0 but browser failed to persist RT1 | Retrying RT0 may be treated as reuse |
| **CSRF** on cookie-based endpoints | Browser automatically attaches cookies on forged requests | Rotation does not replace CSRF protection |
| Non-atomic token family locking at AS | Two requests both consume RT0 successfully | Rotation/reuse detection can be defeated by race conditions |
| User permissions revoked post-issuance | Old claims remain in AT | Rotation does not automatically update permissions or invalidate old ATs |

**No storage mechanism fully protects against arbitrary malicious code executing inside the application's origin.** Preventing XSS, enforcing least privilege, and separating permissions are foundational, not optional extras.

## 6. Three Architectural Models to Distinguish

### 6.1. BFF: OAuth Tokens on Server, Browser Holds Session Cookie

A **Backend-for-Frontend (BFF)** acts as a server-side OAuth client. The browser signs in via redirect to the AS and receives a **BFF session cookie**; the BFF stores access/refresh tokens in a secure server-side vault.

```mermaid
flowchart LR
    B["Browser"] -->|"Session cookie"| F["BFF / Backend"]
    F -->|"OAuth authorization code + PKCE"| AS["Authorization Server"]
    AS -->|"Access token + refresh token"| F
    F -->|"Access token, audience=Orders"| API["Orders API"]
    F -->|"Store, lock, and rotate RT"| S["Token vault / session store"]
```

Benefits:

- Browser JavaScript **never directly receives OAuth refresh token strings**.
- Token rotation can be managed server-side with transactions/locking and access controls.
- Session revocation and per-device separation are easier to organize in many apps.
- Fits applications with a trusted backend capable of operating session/token storage.

Trade-offs:

- The BFF must be protected against token leaks, SSRF, injection, and privilege abuse.
- Session cookies require `Secure`, `HttpOnly`, context-appropriate `SameSite`, and **CSRF** defense.
- XSS can still send actions to the BFF using the active session, even though it cannot read the refresh token.
- Multiple BFF instances must coordinate refreshes properly; this moves concurrency to the server rather than eliminating it.

### 6.2. Token-Mediating Backend

Some architectures let the frontend call APIs directly with an access token while a backend runs the OAuth flow or holds/mediates refresh tokens. The aim is to keep long-lived credentials out of JavaScript.

However, if the backend **returns access tokens to the browser**, XSS can still steal the AT or call APIs during its lifetime. If the backend exposes an endpoint issuing fresh ATs based on a session cookie, that endpoint must be **protected as an authorization-issuing capability** with authentication, CSRF, Origin checks, rate limiting, and least privilege.

Do not equate a token-mediating backend with a full BFF: where access tokens live, where API requests originate, and what JS can observe are **different**.

### 6.3. Pure Browser SPA Holding and Rotating Refresh Tokens

In a browser-only model, the AS issues an RT to the browser-based public client; JavaScript or a component within the browser origin stores and uses the RT to call the token endpoint.

Pros:

- No backend required to hold per-user tokens.
- Can call APIs directly with access tokens.
- Simpler frontend-only deployment in some environments.

Risks:

- JS has access to the RT or the ability to **trigger the component using the RT**.
- XSS, extensions, and third-party library bugs expand the attack surface.
- Multiple tabs, Web Workers/Service Workers, reloads, and offline states create synchronization problems.
- New tokens can be lost while updating storage.
- The AS and frontend must handle expiration, reuse, logout, and account recovery consistently.

The browser-only model is **not forbidden by default**, but must comply with AS/standards policies and weigh the risks. When a suitable backend exists, a BFF is often strongly worth considering because it reduces OAuth refresh token exposure through JavaScript.

### 6.4. Architecture Matrix by Credential Custody

| Model | Where RT Lives | Can Browser Read OAuth RT? | Refresh Coordination | Key Areas Requiring Special Attention |
| --- | --- | --- | --- | --- |
| **BFF** | Server token store | No, if implemented properly | Server-side lock/transaction at BFF/AS | Session cookies, CSRF, BFF security |
| **Token-mediating backend** | Server | Usually no, though browser may receive AT | Backend | Endpoint issuing ATs from session, XSS, and CSRF |
| **Browser-only SPA** | Memory/worker/browser storage per design | Usually JS or in-origin code can use RT | In-tab + cross-tab + AS | XSS, storage, races, crash/retry |
| **Browser using RT in HttpOnly cookie via app endpoint** | Cookie auto-sent to matching endpoint | JS cannot read cookie directly, yet can trigger requests | Server endpoint must coordinate | CSRF, cookie scope, and architecture is not a universal substitute for OAuth token endpoints |

The last row is **not a recommendation to put raw OAuth refresh tokens in cookies for every SPA**. Direct token cookies require a dedicated server contract and controls for auto-attached credentials. In a standard BFF, the browser cookie should be a **session credential**, while the OAuth RT stays on the backend.

## 7. Comparing Browser Token Storage Options

### 7.1. In-Memory JavaScript

Keeping the RT in a variable/closure or application memory store:

```javascript
// Structural illustration only, not a production security solution.
let currentRefreshToken = null;

function replaceRefreshToken(nextToken) {
  currentRefreshToken = nextToken;
}
```

**Pros:** never writes the RT to persistent origin storage; when the page closes or reloads, the in-memory value disappears.

**Limitations:** malicious JS in the same origin can find ways to read or invoke token-handling functions depending on architecture; reloads/new tabs lose the RT; multiple tabs do not share values automatically. To sustain sessions across reloads, the app must re-acquire tokens via a valid flow or use another storage mechanism.

### 7.2. Web Worker

The RT can live in the memory of a **Dedicated Web Worker** without handing the raw RT string directly to UI scripts. The Worker accepts valid messages from the page and performs refreshes.

This can **reduce token extraction over some page JavaScript paths**, yet is not an absolute security barrier:

- In-origin XSS can **send requests** to the worker via its existing message interface.
- If the worker exposes an API like "refresh and return the new token," XSS can abuse that interface.
- Worker memory usually does not persist across worker termination, reloads, or tab closure.
- Workers do not automatically solve **cross-tab token sharing**.
- Restrict allowed messages, validate commands, and avoid leaking RT/AT via `postMessage` unnecessarily.

A **Service Worker** has its own lifecycle and can be stopped and restarted by the browser. Never treat a Service Worker as a durable refresh token vault merely because it runs off the main thread.

### 7.3. `sessionStorage`

- Scoped to a tab/top-level browsing context, though duplication/new-context behaviors have browser nuances.
- Can persist across reloads within the tab.
- Readable by same-origin JavaScript, so **XSS can still obtain the RT**.
- Does not inherently provide cross-tab locking or family coordination.

### 7.4. `localStorage` and `IndexedDB`

Both can persist data across reloads and browser sessions depending on environment, yet:

- Same-origin JavaScript can generally access them.
- XSS can read or abuse tokens.
- Every tab can read a **stale snapshot** and refresh simultaneously.
- Storage transactions do not make the entire **HTTP refresh + storage update** flow atomic.
- Browser data clearing or eviction can wipe state, forcing re-login.

**Never promote "putting the RT in IndexedDB" as an encryption/anti-XSS defense by default.** It is a persistence and storage-API choice; security controls still depend on architecture.

### 7.5. `HttpOnly` Cookie

`HttpOnly` cookies prevent JS from reading cookie values via APIs such as `document.cookie`. However:

- Browsers still **send cookies automatically** on matching requests, introducing CSRF protection requirements.
- JS can issue requests with user privileges in many XSS scenarios.
- Cookies must use `Secure` over HTTPS, an appropriate `SameSite` policy, and tight `Domain`/`Path` bounds.
- Cookies do not provide **rotation/reuse detection** on their own; the server must still manage families and refreshes.
- `HttpOnly` cookies usually make more sense carrying a **BFF session ID** rather than directly exposing OAuth RT mechanics to frontend flows.

Never use `HttpOnly` as a guarantee that XSS causes no harm. It limits **cookie reading**, not **performing actions through the session**.

### 7.6. Quick Storage Matrix

| Where Stored? | Persists Across Reload? | Can Same-Origin JS Extract/Use? | Conditions for Safe Use |
| --- | --- | --- | --- |
| JS memory | Usually no | Accessible or abusable by same-origin code | XSS prevention; accept session loss on reload |
| Dedicated Worker memory | Usually no | Not read directly if worker API is restricted; can be commanded via messages | Tight worker protocol design |
| `sessionStorage` | Usually yes within tab | Yes | XSS prevention; do not treat as a secure secret store |
| `localStorage` | Usually yes | Yes | Threat model accepts risk; cross-tab coordination |
| `IndexedDB` | Usually yes | Yes | Threat model, storage transactions, refresh coordination |
| `HttpOnly` session cookie + BFF | Yes per cookie/session lifetime | Cookie unreadable by JS; can send requests via session | CSRF, XSS, session controls, server token vault |

**No column independently answers "is it completely safe?"** Page content controls, dependencies, CSP, cookies, the AS, and APIs are all part of the solution.

## 8. Browser Rotation Must Rely on an Authorization Server State Machine

### 8.1. Why Can't the Client Decide Which Token Is Active?

The AS is the issuer and authority for the token family. The browser only knows what it received/stored; it has no authority to mark `CONSUMED` or mint replacement refresh tokens.

Minimum AS states:

| State | Meaning | Refresh Accepted? |
| --- | --- | --- |
| `ACTIVE` | Current unconsumed RT | Yes, if grant/client/binding are valid |
| `CONSUMED` | RT already used to issue next RT | No; re-presentation may indicate reuse |
| `REVOKED` | RT or family actively invalidated | No |
| `EXPIRED` | Beyond validity limit | No |
| `COMPROMISED` (family) | Family shows signs of copying/reuse | Issue no further tokens in family |

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue RT0
    ACTIVE --> CONSUMED: Valid refresh, issue RT1
    ACTIVE --> REVOKED: Logout or policy
    ACTIVE --> EXPIRED: TTL ends
    CONSUMED --> COMPROMISED: RT0 re-presented
    COMPROMISED --> [*]: Revoke family
    REVOKED --> [*]
    EXPIRED --> [*]
```

In real systems, `COMPROMISED` may be a family-level state rather than an individual RT state; the diagram illustrates the related transitions.

### 8.2. Never Let Two Requests Succeed from RT0

Two browser tabs can send RT0 to **two different AS nodes**. If each node reads RT0 as active from a cache or lagging replica and both issue new tokens, rotation is broken:

```text
AS Node A: RT0 ACTIVE -> issues RT1
AS Node B: RT0 ACTIVE -> issues RT2
                  ^ two valid branches must never exist
```

The AS must preserve this invariant:

> **Each refresh token may be successfully consumed only once, and a linear family must never have two active valid descendants minted from the same token.**

Implementations can use transactions + record/family locks, versioned compare-and-swap, unique constraints, or appropriate distributed consistency mechanisms. Never rely on a single-process mutex when multiple AS nodes exist.

### 8.3. Retain Consumed State Long Enough to Detect Reuse

If the AS deletes the RT0 record immediately upon issuing RT1, RT0 will later look like a "non-existent string." To distinguish a token that was **previously issued and consumed** from a random fake string, the AS must retain metadata or an equivalent verifiable record for the policy-required window.

A logical model:

```text
family_id = F-901
client_id = orders-spa
grant_id  = G-77
status    = ACTIVE
current_refresh_record = R1

Refresh record R0:
  digest = HMAC(server_key, RT0)
  status = CONSUMED
  consumed_at = T1

Refresh record R1:
  digest = HMAC(server_key, RT1)
  status = ACTIVE
  parent = R0
```

Never store raw refresh tokens in logs to detect reuse. Maintain **token digests or protected internal identifiers** with an appropriate retention policy. HMAC is a technical example, not a mandatory format for every AS.

## 9. Single-Flight Refresh Within **One Tab**

Even within a single tab, multiple API calls can receive `401` almost simultaneously or observe an expiring AT at the same time. If every HTTP interceptor triggers a refresh, they share RT0 and can self-inflict family revocation.

You need **single-flight**: at any moment at most one refresh is in progress; other callers await **the exact same promise**.

```javascript
// Conceptual example: coordinates within ONE JS context only.
// tokenStore and exchangeRefreshToken require their own secure implementations.
let refreshPromise = null;

async function getAccessToken() {
  const accessToken = tokenStore.currentAccessToken();

  if (accessToken && !tokenStore.isExpiringSoon(accessToken)) {
    return accessToken;
  }

  if (refreshPromise !== null) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    const oldRefreshToken = tokenStore.currentRefreshToken();
    if (!oldRefreshToken) throw new Error("reauthorization_required");

    const response = await exchangeRefreshToken(oldRefreshToken);

    // Must update latest AT and RT together per storage contract.
    await tokenStore.replaceTokensAtomically({
      accessToken: response.access_token,
      refreshToken: response.refresh_token
    });

    return response.access_token;
  })();

  try {
    return await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}
```

**Do not use this snippet verbatim as a production OAuth client.** It omits parsing, expiry clock skew, security state, cross-tab concurrency, refresh response validation, error handling, timeouts, XSS mitigations, storage choices, and key bindings.

Key mechanics to understand:

- `refreshPromise` is assigned **before** the async operation returns.
- Subsequent callers reuse that promise and **do not resend RT0**.
- On success, RT1 must be saved before any other task starts a new refresh.
- On failure, the promise completes and transitions to error policy—**never loop RT0 infinitely**.

**In-tab single-flight does not solve multiple tabs**, Service Workers, or separate backend nodes.

## 10. Coordinating Refreshes Across Multiple Tabs

### 10.1. Sources of Conflict

Two tabs on the same origin can:

- Both read `RT0` from `localStorage` or `IndexedDB`.
- Both see AT0 nearing expiration.
- Both initiate a refresh request.
- Have one tab write RT1 after the other tab already took a snapshot of RT0.
- Crash/hang after receiving the response but before notifying other tabs.

**Storage events or BroadcastChannel only announce changes; they do not provide mutual exclusion across an entire refresh request.**

### 10.2. Design Direction: A Single Authority Allowed to Refresh

Depending on architecture, choose from:

1. **BFF:** tabs send API requests with a session cookie. The backend holds a per-session/grant lock while refreshing; the browser never handles RTs.
2. **One coordinator in the browser:** tabs use cross-context locking where supported alongside appropriate storage transactions.
3. **One server-side coordination point:** a token-mediating backend manages the RT while tabs receive session status from the backend.
4. **Separate grants/families:** each tab/session holds its own grant if AS and UX permit; do not blindly assume all tabs share one RT.

Option one is usually easier to control if a backend already exists. For browser-only SPAs, the solution must have a **safe fallback when browser APIs are unavailable** and never silently fall back to "every tab refreshes."

### 10.3. Example Coordination Flow with the Web Locks API

```text
Tab A and Tab B both want to refresh

A -> requests lock "oauth-refresh:<session-key>"
B -> waits on same lock

A acquires lock:
  - re-reads token from shared secure storage AFTER acquiring lock
  - if AT/RT was already updated by another tab: do not refresh
  - if still needed: send exactly one refresh request
  - write new AT + new RT with version/transaction
  - complete and release lock
  - broadcast "token-state-updated" (no raw RT)

B acquires lock:
  - re-reads updated storage
  - sees RT1/AT1 already present: does not use RT0
```

The **Web Locks API** (`navigator.locks`) can help coordinate across eligible contexts when supported by the browser. However, the app must evaluate real-world browser support, tab crash lifecycles, service workers, security origins, and token storage. Browser-managed locks **do not create a distributed atomic transaction with the AS token endpoint**.

Never use a `localStorage.refreshing = true` flag as a trusted mutex without atomic claim/expiry/recovery logic. Two tabs can both read `false` before either writes `true`.

### 10.4. BroadcastChannel Should Carry Metadata Only

Example cross-tab message:

```json
{
  "type": "token-state-updated",
  "sessionVersion": 18,
  "reason": "refresh-success"
}
```

Other tabs **re-read state from the chosen source**. Avoid broadcasting raw RTs, client secrets, or Authorization headers over `BroadcastChannel` just for sync convenience; same-origin channels are not isolated from same-origin XSS.

Do not trust entire messages as authorization commands. Verify source/context where possible, restrict message types, and never let messages set `isAdmin`, `scope`, or force API privileges.

### 10.5. Is One RT per Tab Better?

If the AS issues **a separate refresh-token family per tab** under independent sessions/grants, two tabs will not collide on the same RT0. However, this increases active session counts, login/consent prompts, and RT storage surfaces.

Never copy RT0 into "tab A's RT and tab B's RT": that is still the **same credential**, and the AS still treats it as one token family unless a separate valid grant exists.

## 11. Hard Edge Case: AS Rotates Successfully, Response Is Lost

In browsers, network failures can occur **after the AS commits**:

```mermaid
sequenceDiagram
    participant B as Browser
    participant AS as Authorization Server
    B->>AS: Refresh RT0
    AS->>AS: RT0 CONSUMED; RT1 ACTIVE
    AS--xB: AT1 + RT1 response lost
    Note over B: Browser still has only RT0
    B->>AS: Retry RT0?
    AS->>AS: RT0 already CONSUMED
    AS-->>B: invalid_grant, may revoke family
```

This is a boundary **that localStorage transactions alone cannot solve**. The browser has no certain way to know whether the AS committed when the response is lost.

Deliberate options:

- **Fail closed / reauthorize:** do not blindly retry RT0; end refresh capability and send the user through a valid authorization flow.
- **AS-side idempotency design:** only if the AS supports deduplication tightly bound to client/grant/request without opening a path to fetch RT1 using a copied RT0.
- **Very limited grace period:** only after threat modeling; accepting old RTs too permissively undermines reuse detection.
- **BFF:** the backend can manage transaction/state and recovery more centrally, though it still cannot make an HTTP response atomic with the browser.

Never default to **"retry RT0 until it succeeds."** A single retry can wipe out the whole session if RT0 was already consumed.

### 11.1. Error Timing Determines Retry Safety

| Case | What Does the Browser Know for Certain? | Behavior |
| --- | --- | --- |
| Request not yet sent due to local pre-network error | Request never reached AS, if truly verifiable | Can retry under controlled logic |
| Timeout/connection drop while request is in flight | **Unknown** whether AS consumed RT | Do not auto-retry old RT in a loop; apply recovery policy |
| AS returns AT1/RT1 successfully | New response received | Persist new tokens before any subsequent refresh |
| AS returns `invalid_grant` | RT is no longer accepted per contract | Stop using RT; reauthorize when appropriate |
| AS returns infrastructure `5xx` | Must not assume RT is still active or consumed | Check contract/idempotency; avoid blind retries |
| Client gets `401` from business API | Access token rejected | Allow at most one refresh flow; never launch parallel refreshes |

Some HTTP libraries **auto-retry POSTs** by configuration. Never apply generic retries to OAuth refresh requests without accounting for the possibility that the AS already processed the request.

## 12. Browser Storage and Write Ordering After Refresh

In an SPA, token replacement must be treated as updating **one session state record** containing at least the new AT, new RT, expiry metadata, and a generation/version.

```text
State before:
  accessToken = AT0
  refreshToken = RT0
  generation = 12

AS response:
  accessToken = AT1
  refreshToken = RT1

State after:
  accessToken = AT1
  refreshToken = RT1
  generation = 13
```

**Principles:**

- Never save RT1 while another tab keeps sending RT0 from a stale cache.
- Never allow two writers to overwrite state **last-writer-wins** where an older writer clobbers a newer RT.
- If storage supports versions/transactions, use **compare-and-swap** or appropriate locking within that storage boundary.
- When a response omits a new RT even though AS policy requires rotation, **do not assume** RT0 remains valid; follow the AS contract.
- Client-side RT replacement must ensure **no second refresh request runs concurrently** during the update.

### 12.1. Why Saving Access Token and Refresh Token as Two Separate Steps Is Error-Prone

If only AT1 is saved first, the app may work normally for several minutes while still holding RT0, then later try refreshing the already-consumed RT0.

If only RT1 is saved first and the app crashes, the client may need to fetch a new AT using RT1; this may be recoverable if designed for, yet races must still be prevented. Thus state updates with **generation numbers and transaction rules** reduce inconsistent states.

For a BFF, the backend can use **one transaction/lock per grant**. For browser storage, atomicity across the **AS HTTP refresh** cannot be guaranteed; accept that some failures require re-login rather than unsafe recovery heuristics.

## 13. BFF Architecture: Practical Implementation Pattern

### 13.1. Login and Refresh Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    B->>F: Start login
    F-->>B: Redirect to AS
    B->>AS: Authorization request + PKCE
    AS-->>B: Redirect to BFF with authorization code
    B->>F: Callback + code/state
    F->>AS: Exchange valid code for AT0/RT0
    AS-->>F: AT0 + RT0
    F->>F: Store tokens server-side, create session
    F-->>B: HttpOnly Secure session cookie
    B->>F: GET /api/orders + session cookie
    F->>F: Check session; AT nearing expiry
    F->>AS: Refresh RT0 under session/grant lock
    AS-->>F: AT1 + RT1
    F->>F: Persist AT1/RT1, retire RT0
    F->>API: GET /orders with AT1
    API-->>F: Data if valid
    F-->>B: JSON response
```

**Important details:**

- The BFF is a trusted OAuth client; redirect URI, `state`, PKCE, and client authentication (if used) must be handled accurately.
- Never return raw OAuth RTs in HTML, JavaScript, API responses, or browser cookies.
- Cookies carry only a **session identifier** with adequate entropy, never OAuth access/refresh tokens.
- Set `Secure`, `HttpOnly`, appropriate `SameSite`, and tight `Domain`/`Path` and lifetimes on cookies.
- The BFF must defend against CSRF on side-effecting requests; SameSite is one layer, not the sole solution for all deployments.
- The BFF must lock/coordinate when multiple requests share a server-side RT.
- Access tokens presented by the BFF to APIs must still match issuer/audience/scope; APIs must enforce resource permissions.

### 13.2. Example Session Cookie

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque_random_session_id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated": true}
```

`__Host-` is a cookie prefix enforcing constraints such as `Secure`, `Path=/`, and **no Domain attribute**. Supporting browsers enforce these constraints. `SameSite=Lax` is only an example, not a mandate for every app; if cross-site flows are needed, choose an appropriate policy and add CSRF defenses.

### 13.3. Browser Calling a BFF API

```javascript
// Illustrates calling a same-origin BFF API; BFF handles OAuth tokens.
async function loadOrders() {
  const response = await fetch("/api/orders", {
    method: "GET",
    credentials: "same-origin",
    headers: { "Accept": "application/json" }
  });

  if (!response.ok) throw new Error("Orders request failed");
  return response.json();
}

// For POST/PATCH/DELETE, use the application/BFF's CSRF mechanism.
// Never pass OAuth refresh tokens in this JavaScript request.
```

The snippet above only issues a GET and passes no CSRF token. A real implementation must enforce **CSRF tokens/headers on state-changing operations**, verify Origin/Referer where appropriate, and never assume every GET is safe if the backend performs side effects.

### 13.4. Server-Side Refreshes Must Lock per Family

When multiple BFF requests hit the same session:

```text
Request A sees AT0 nearing expiry
Request B also sees AT0 nearing expiry

A acquires family F lock
  -> re-reads RT0 state
  -> calls AS, receives AT1/RT1
  -> writes generation-1 tokens to session store
  -> releases lock

B acquires family F lock
  -> re-reads AT1/RT1 state
  -> AT1 is still valid so DOES NOT refresh RT0
```

The lock must span the **entire BFF cluster** if multiple pods share sessions, not just a single Node/JVM process mutex.

## 14. Pure Browser SPA: What Can It Do and What Risks Must It Accept?

If the AS issues RTs to a browser-based public client per policy, the SPA can use:

- Authorization Code + PKCE.
- Short-lived access tokens with matching audience and narrow scope.
- Refresh token rotation and reuse detection at the AS **or** sender-constraining per policy and standards.
- Token storage matching a documented threat model; never put credentials in URLs/logs.
- In-tab single-flight **and** cross-tab/worker coordination.
- Safe recovery when a new token is lost or the session is revoked.

### 14.1. Do Not Count on "Silent Login" via Iframe to Protect RTs

Some legacy apps use hidden iframes relying on the AS session cookie to request new tokens without interaction. **Third-party cookie blocking**, iframe restrictions, and browser anti-tracking measures make this unreliable; it also fails to solve scope, CSRF, XSS, or token theft on its own.

Choose an OAuth flow supported by the AS and viable under modern browser policies. **Do not recommend long-lived RT storage just to avoid every login step** without weighing security and UX.

### 14.2. CORS for the Token Endpoint

An SPA calling the token endpoint directly from the browser only works if the AS supports **CORS** matching the client's origin. However:

- CORS **is not client authentication**; `client_id` in a public client is not a secret.
- Never configure `Access-Control-Allow-Origin: *` loosely with credentials or treat CORS as a token-protection barrier.
- The AS must verify grants, client registration, PKCE, redirect URIs, scopes/resources, refresh bindings, and protocol-compliant rate limits.
- Avoid leaking token responses via logs, publicly shared dev tools, or third-party telemetry.
- If using cookies at the token endpoint, understand the exact cookie/credential/CORS/CSRF contract; never arbitrarily mix them with form-based bearer refresh token examples.

### 14.3. Tokens in URLs Are an Anti-Pattern

Never pass access tokens/refresh tokens in query parameters to "sync tabs":

```text
Wrong:
  https://app.example.com/?refresh_token=<RT0>

Right:
  Pass the OAuth authorization code via redirect per spec;
  exchange the code at the right client/BFF;
  store RT per threat model;
  broadcast only session-change signals between tabs.
```

URLs appear in browser history, access logs, analytics, screenshots, and intermediaries. Percent-encoding/Base64url **does not make a token confidential**.

## 15. XSS and CSRF: Two Separate Boundaries to Protect

### 15.1. XSS and Exfiltration

If an SPA keeps an RT in `localStorage`, same-origin XSS scripts can usually read it. Even if the RT sits in a worker or an unreadable cookie, XSS can still:

- Issue requests with the user's session privileges.
- Invoke exposed worker message interfaces.
- Trigger backend endpoints that mint access tokens if current permissions allow.
- Tamper with client logic to abuse the session.

Foundational measures therefore include:

- Never insert untrusted HTML via script-executing sinks.
- Context-aware output escaping/encoding; sanitize HTML only when truly needed.
- Apply an appropriate **Content Security Policy (CSP)**; reduce inline scripts and restrict script origins.
- Control dependencies, extension integrations, and third-party scripts.
- Consider Trusted Types where supported.
- Never put tokens in the DOM, data attributes, console, or analytics.
- Limit scopes/audiences and AT TTLs; retain revocation capability on suspected compromise.

**CSP does not guarantee zero XSS.** When properly designed alongside secure coding practices, it reduces risk.

### 15.2. CSRF and Session Cookies

With BFF cookie-based authentication, browsers automatically attach cookies when conditions match. Malicious websites can try triggering state-changing requests.

Mitigations:

- `SameSite=Lax` or `Strict` where context permits; `None` requires `Secure` and careful cross-site evaluation.
- Unpredictable CSRF tokens properly bound to the session/request per design.
- `Origin`/`Referer` validation where appropriate, never as the sole layer.
- Never let GET perform state changes contrary to contract.
- Use `Content-Type`/custom headers and proper endpoint CORS rules, keeping in mind CORS does not solve all CSRF.
- Protect logout, privilege-change, and AT-issuance routes against CSRF if they cause side effects or expand attack reach.

**Rotation does not solve CSRF.** A cookie-authenticated refresh endpoint without a proper CSRF boundary can be abused even if the cookie is `HttpOnly`.

## 16. Sender-Constrained Refresh Tokens in Browsers

RFC 9700 (OAuth 2.0 Security BCP) requires **public clients** issued refresh tokens to have proper replay protection, naming **refresh token rotation or sender-constraining** as the two approaches.

### 16.1. DPoP

**Demonstrating Proof of Possession (DPoP, RFC 9449)** binds tokens to a public key; the client proves possession of the private key via a per-request signed JWT proof.

In the browser:

- **Web Crypto API** can generate a key pair and restrict exporting the private key (e.g., `extractable: false` where appropriate).
- The AS must bind tokens to the key at issuance and verify the binding on refresh per profile.
- A private key non-exportable through standard APIs reduces **key copying**, yet same-origin XSS can still try **requesting signatures** or invoking key-using functions if it controls execution.
- DPoP does not eliminate expiry, logout, grant/revocation, scope/audience, or HTTP proof replay handling where applicable.
- A DPoP proof is not an access token; for APIs, the RS must validate the proof, `htm`, `htu`, `ath`, freshness/nonce, and `cnf.jkt` binding per profile.

DPoP can complement rotation if supported by both AS and client. Never label any random WebCrypto key "DPoP-protected" if the AS/RS do not enforce binding and verification.

### 16.2. mTLS and Browser Environment Limits

**mTLS certificate-bound tokens** are another sender-constraining mechanism (RFC 8705), better suited to certain confidential clients and service-to-service calls. Managing client certificates in browsers for pure SPAs can be impractical or inconsistently supported across components.

Never propose mTLS for browsers simply because "it is stronger in every case." Decisions must reflect **client, AS, RS, and gateway capabilities plus the threat model**.

### 16.3. What If Both RT and Key Are Lost/Compromised?

If an attacker controls the origin or device enough to use the bound key itself or extract both token and exportable key, sender-constraining may not block abuse. You still need:

- AS and client anomaly detection.
- Bounded session/refresh lifetimes.
- Grant/token family revocation.
- Minimal scopes/audiences.
- Device policies, risk assessment, and step-up authentication when needed.

## 17. Refresh Token Lifetimes and Grant Bindings

An AS should never let a refresh token family live forever merely because it rotates. A realistic policy distinguishes:

| Limit Type | Meaning | Illustrative Example |
| --- | --- | --- |
| **Absolute lifetime** | Final expiration of the entire family/grant regardless of regular refreshes | 30 days from authorization |
| **Idle lifetime** | Revoke if unrefreshed within the allowed window | 7 days of inactivity |
| **Session lifetime** | Bounded by user session or consent | Require re-authorization after session ends |
| **Scope/resource binding** | Refresh cannot escalate privileges or switch audience outside grant | `orders:read` only for Orders API |
| **Client binding** | Refresh valid only for the issued client/grant | `orders-spa` cannot use another client's RT |
| **Sender binding** | If applied, requires matching proof/key | DPoP key binding |

These TTLs are **policy examples only**, not mandatory OAuth 2.0 limits. Choose based on risk, security requirements, UX, and revocation capability.

### 17.1. Refresh Must Not Escalate Scope

Initial grant:

```text
resource = https://orders-api.example.com
scopes   = orders:read
```

The client must not use RT0 to request:

```text
resource = https://payments-api.example.com
scopes   = payments:refund
```

unless permitted by the grant and policy. The AS must bind the refresh token to granted scopes/resources and current policy, never blindly honoring parameters submitted by JavaScript.

### 17.2. Claims Can Become Stale

A freshly refreshed access token **is not guaranteed to hold up-to-date permissions** if the AS reads metadata from a cached or lagging entitlement source. APIs must check live user/tenant state and record permissions when endpoint sensitivity warrants it.

Rotation protects the **credential lifecycle**; it does not replace the authorization system.

## 18. Logout, Reuse Detection, and True Revocation

### 18.1. Normal Logout

In a BFF:

1. Browser calls a valid logout endpoint with CSRF protection as needed.
2. BFF destroys server-side session and token state.
3. BFF/AS revokes the refresh token/grant per capability and contract.
4. Browser clears the session cookie using the exact cookie attributes previously set.
5. APIs must still validate unexpired ATs per token validation mechanics; if immediate cutoff is required, enforce an appropriate AT-blocking mechanism.

In a pure SPA:

1. Stop issuing API calls with current tokens.
2. Call the revocation endpoint if supported by the AS and allowed for the client.
3. Clear local/worker token state and synchronize logout across tabs.
4. Never equate "clearing localStorage" with invalidating copies of the RT exfiltrated off-device.

### 18.2. When the AS Detects Reuse

When a `CONSUMED` token is re-presented, the AS can:

- Emit audit event `refresh_token_reuse_detected`.
- Revoke the affected family/grant.
- Require the user to reauthorize/re-login.
- Apply additional risk-policy actions such as step-up auth or incident alerts.
- Inspect access tokens issued near the suspicious event.

**Issued access tokens do not automatically vanish across every resource server** when the RT family is revoked. Especially with locally verified JWTs, they can persist until `exp` without a denylist/introspection/session-version mechanism. Set clear expectations about permission cutoff latency.

### 18.3. Neither Side Can Be Proven the Attacker

If an attacker uses RT0 **first** and obtains RT1, and the legitimate client uses RT0 **second**, the AS sees the second request as identical to an attacker reuse event. From the RT string alone, the AS has no proof which caller is the rightful owner.

Therefore, family revocation is a protective reaction that may **drop a legitimate session**, yet is usually less risky than letting an attacker continue using the fresh RT.

## 19. Handling Errors in the Browser Without Creating Loops

### 19.1. `invalid_grant` at the Token Endpoint

Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

This response can appear when a refresh token is expired, revoked, already consumed, or invalid for the grant/client. **The client must not definitively diagnose "hacked" from the public error code alone.**

Reasonable behavior:

1. Stop using the rejected RT.
2. End or mark the session as needing re-authorization.
3. Sync "session expired/relogin required" across tabs without broadcasting raw tokens.
4. Never retry the same RT0 infinitely.
5. Never automatically switch from a failed refresh to another grant with broader scopes.
6. Display a concise message without exposing internal family mechanics.

### 19.2. `401` from Orders API Differs from Refresh Failure

When the API returns `401 invalid_token` for an access token, the client may try **one controlled refresh** if design allows. However:

- Multiple `401` requests must wait on **one refresh**, not each starting its own refresh.
- If the AS returns `invalid_grant`, transition to re-login; do not loop.
- If the token was rejected for **wrong audience**, refreshing with the same misconfigured resource will not fix it; fix client/AS policy.
- If the API returns `403 insufficient_scope`, do not blindly refresh to "request higher scope"; go through a proper authorization flow.

An interceptor that blindly retries every `401/403` frequently triggers infinite loops and hard-to-debug failures.

### 19.3. When Backend or AS Is Unreachable

Never allow a protected action without a valid access token merely because the AS or policy service is temporarily unavailable. **Fail closed** on security requirements while showing a graceful temporary-unavailability UX.

Network errors after sending a refresh leave RT state **ambiguous**; avoid assuming RT0 is still active. Define clear retry/idempotency rules or prompt re-authorization.

## 20. Monitoring and Auditing for Browser Rotation

### 20.1. Events Worth Observing

- Total refresh successes by `client_id`, browser flow type, and token family.
- `invalid_grant` rates broken down by internal reason (expired, revoked, consumed/reuse, client binding mismatch).
- Clustered reuse events across sessions/tabs/requests.
- Spikes following frontend deployments modifying interceptors or state management.
- Refresh frequency per session over a time window.
- Time from compromise signal to family revocation and rejection across all AS nodes.
- Count of ATs issued from a family after a suspicious timestamp for investigation.
- Storage synchronization errors, session drops, retry loops, and graceful reauthorizations.

### 20.2. Safer Event Payload Instead of Raw Tokens

```json
{
  "event": "refresh_token_reuse_detected",
  "client_id": "orders-spa",
  "family_ref": "F-901",
  "token_record_ref": "R0",
  "result": "family_revoked",
  "request_id": "req-8f3a",
  "detected_at": "2026-11-23T02:00:00Z"
}
```

This is an example of **access-controlled metadata with a retention policy**. Never log `RT0`, `RT1`, ATs, authorization codes, intact DPoP proofs, client secrets, or session cookies.

IPs, user agents, device addresses, and user info can aid investigation yet **are not infallible identity proof** and may constitute sensitive personal data.

### 20.3. Do Not Assume Every Reuse Signal Is an Attack

A post-release spike in reuse can result from:

- An HTTP library starting to retry token-endpoint POSTs.
- Broken multi-tab coordination.
- The app creating two refresh promises simultaneously.
- Slow or failing storage writes for the new RT.
- A Service Worker continuing to use a stale token snapshot.

This does not mean **ignoring reuse signals**. The AS must enforce safe policy while developers fix the client-side bug.

## 21. Case Study: SPA localStorage and Two Tabs

An app stores AT/RT and `generation` in localStorage. Two browser tabs are open, both calling APIs as AT0 nears expiration.

**Flawed design:**

```javascript
// Anti-pattern: both tabs can execute in parallel with RT0.
if (accessTokenExpired()) {
  const response = await refresh(currentRefreshToken());
  localStorage.setItem("refresh_token", response.refresh_token);
}
```

Risks:

- Both tabs can read RT0 before either writes RT1.
- Storage writes do not lock network requests.
- Tab B can refresh RT0 after the AS has consumed it.
- With localStorage, same-origin XSS can read tokens.

**Improved design if still using a direct SPA:**

1. Bound token scope/audience and lifetimes.
2. Enforce single-flight within each tab.
3. Use true cross-tab locking/coordination when supported by the browser; never silently fall back to parallel refreshes.
4. After acquiring the lock, re-read the current generation/RT before deciding to refresh.
5. After response, store AT/RT/version using available transactional storage.
6. Broadcast metadata only; avoid broadcasting raw tokens unnecessarily.
7. On ambiguous errors or `invalid_grant`, stop retrying the old RT and reauthorize per policy.
8. Consider migrating to a BFF to keep RTs out of JS-accessible storage.

**Simply moving the RT from localStorage to IndexedDB is not enough.** XSS remains a primary issue, while race conditions still require dedicated coordination.

## 22. Case Study: BFF with Three Pods Sharing One Session

A BFF runs across three pods sharing a token store and session cookies.

**Flaw:** each pod caches AT/RT in local memory. Two requests for the same session hit two pods as AT nears expiration:

```text
Pod 1: uses RT0 -> receives RT1
Pod 2: uses RT0 -> AS detects reuse, revokes family
Pod 3: still holds cached RT0 -> keeps failing
```

**Improved design:**

- Token state lives in a **shared server-side store** with access control.
- Refresh lock keyed by session/family spans all pods.
- The lock-holding pod **re-reads state after acquiring the lock** to avoid stale caches.
- Rotation results are persisted durably and increment version.
- Pods only use new tokens after state commits.
- Sessions are revoked when the AS reports a compromised family per policy.
- If the lock service/database is unavailable, **never** let every pod fall back to refreshing RT0 independently.

A BFF eliminates JS access to RTs, yet **does not eliminate atomicity requirements**; it moves the problem to a server architecture where it is easier to control.

## 23. Comprehensive Testing Matrix

Assume the AS enforces rotation with **one active RT per family**. A browser-based client `orders-spa` receives tokens with scope `orders:read` and audience Orders API. Tests use **synthetic credentials**, never production RTs.

| Test Case | Expected Result | Property Verified |
| --- | --- | --- |
| Valid first refresh of RT0 | Issues AT1/RT1; RT0 consumed | Normal rotation |
| Subsequent refresh of RT1 | Issues AT2/RT2; RT1 consumed | Generational lifecycle |
| Re-present RT0 after RT1 issued | `invalid_grant`; family marked compromised per policy | Reuse detection |
| Try RT1 after family compromised | Rejected | Family revocation |
| Attacker uses RT0 before client | Later presentation detected; no further refreshes allowed | Makes no assumption about who is attacker |
| Two async calls in same tab need refresh | Only one refresh request sent | Single-flight |
| Two tabs both detect expired AT | Lock/coordinator lets only one request consume RT | Cross-tab coordination |
| Second tab reads RT0 snapshot then gets RT1 signal | Re-reads state, does not use RT0 | Stale-snapshot protection |
| Tab closes mid-request | Does not trigger uncontrolled RT0 retry | Browser lifecycle |
| AS commits rotation but response lost | No infinite loop with old RT; policy recovery | Ambiguous outcome |
| Client writes AT1 without RT1 | Test detects inconsistent state | Atomic storage update |
| Two HTTP interceptors both receive `401` | One refresh; other requests await it | Retry coordination |
| API returns `403 insufficient_scope` | Does not refresh to auto-escalate permissions | Proper authorization |
| Token with wrong `aud` | RS rejects; refresh not used as bypass | Audience validation |
| Refresh token belonging to another client | AS rejects | Client/grant binding |
| Leaked RT without valid DPoP proof | Rejected; no new RT issued | Sender-constraining |
| XSS reads `localStorage` | Risk flagged; storage not treated as confidential | Browser threat model |
| XSS attempts commanding Worker | Worker protocol/policy restricts and abuse paths tested | Worker is not an absolute black box |
| BFF cookie missing `HttpOnly` or `Secure` | Configuration test fails | Session cookie security |
| Cross-site request with side effects | CSRF check rejects without proof | CSRF protection |
| Logout in Tab A while Tab B open | Tab B stops refreshing with stale state | Logout propagation |
| RT hits absolute lifetime despite regular rotation | AS rejects | No infinite extension |
| Refresh requests added `payments:refund` | Cannot expand scope/resource | Least privilege |
| Grant revoked while RT still unexpired | AS rejects | Live policy enforcement |
| AS nodes A and B receive RT0 simultaneously | Cannot produce two active valid descendants | Transaction/consistency |
| AS detects reuse but transaction rolls back | Test detects failure; revocation not reported as successful | Durable commit |
| BFF pods refresh same session concurrently | One refresh; subsequent pods read updated state | Cross-pod locking |
| Logs/tracing after refresh | Zero raw RT/AT/session cookie | Secret minimization |
| API receives RT as access token | Rejected | Token type isolation |
| Family compromised while AT1 JWT unexpired | Matches RS/TTL/revocation contract without claiming instant cutoff | Distinguishing AT vs. RT |

### 23.1. Controlled Multi-Tab Race Testing

An automated test can:

1. Open two browser contexts/tabs sharing a test session.
2. Deliberately let both read token generation `N`.
3. Trigger API calls simultaneously.
4. Count **actual token endpoint refresh calls**: only one request is sent when single-flight/coordination works.
5. Verify all tabs adopt the new generation after update.
6. Inject crash/timeout after the AS consumes RT, verifying the client **does not retry RT0 infinitely**.
7. Verify the AS preserves family invariants and logs contain no RT.
8. Simulate missing lock APIs in a browser environment: the app must use a **safely designed fallback**, not launch parallel refreshes.

For BFFs, run equivalent tests across multiple pods and token store instances. Correctness must never be verified only inside a single process.

## 24. Design Review Checklist

1. **Is issuing refresh tokens to browser clients truly needed?** Could a BFF or safer authorization flow be used?
2. **Client type:** Is the browser client treated as a public client using Authorization Code + PKCE properly?
3. **AS replay protection:** Does the refresh token use rotation or sender-constraining compliant with RFC 9700 and AS policy?
4. **Token family:** Does the AS track consumed state, current token, grant, and full-family revocation?
5. **Atomicity:** Can an RT be successfully used twice due to races across AS nodes/regions?
6. **Storage location:** Does the OAuth RT live in a BFF/server or browser JS? Have XSS, storage persistence, extensions, and device compromise risks been evaluated?
7. **Cookies:** If using a BFF, do session cookies have `Secure`, `HttpOnly`, `SameSite`, and proper CSRF protection?
8. **Single tab:** Do async calls share a single in-flight refresh promise?
9. **Multi-tab/worker:** Is there a true coordinator that re-reads generation after acquiring the lock?
10. **Token update:** Are AT/RT/version updated atomically without stale snapshots overwriting newer generations?
11. **Lost responses:** Does the client avoid retrying an RT that may already be consumed?
12. **OAuth errors:** On `invalid_grant`, does the client stop using the old RT and reauthorize instead of looping?
13. **Scope limits:** Does the RT mint ATs only within granted scopes/resources, with minimal AT audiences/TTLs?
14. **Revocation:** Do logout, lost device, reuse detection, and role changes reflect in sessions/ATs within target timelines?
15. **PoP:** When using DPoP/mTLS, do AS/RS verify actual key bindings rather than treating `client_id` as proof of possession?
16. **XSS/CSRF:** Are script controls, CSP, output encoding, CSRF tokens, Origin checks, and URL/log redaction in place?
17. **Observability:** Are reason codes, family references, and request IDs logged without raw tokens/unnecessary PII?
18. **Testing:** Have double-tab, reload, crash, response loss, AS race, multi-pod BFF, attacker-first reuse, and sender constraints been tested?

## 25. Summary

**Refresh token rotation in the browser** combines **protecting long-lived credentials** with **coordinating asynchronous state**. Rotation prevents an old RT from succeeding a second time and lets the AS detect replay; family revocation cuts off further refreshes when a credential shows signs of duplication. Yet **two legitimate tabs**, workers, retries, or lost responses can also re-submit an old RT, so both client and AS must control concurrency.

When choosing an architecture, start with the question: **Does the browser truly need to hold refresh tokens directly?** A BFF keeping OAuth tokens server-side reduces XSS exposure of RTs and centralizes refresh coordination, in exchange for careful session cookie, CSRF, and backend storage design. If using a direct SPA, account for XSS risk, choose storage deliberately, coordinate across tabs/workers, update tokens accurately, and handle failures via safe reauthorization.

**Rotation does not replace** PKCE, issuer/audience validation, scope limits, short access token TTLs, XSS/CSRF defenses, sender-constraining, or live API permission checks. A secure system combines all these layers along its trust boundaries.

## Standards for Further Reading

- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh-token replay protection, rotation, and sender-constraining for public clients.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `refresh_token` grant, token responses, scope, client/grant binding, and `invalid_grant`.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization code exchange for public clients.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWTs and sender-constraining.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens at the authorization server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** token state and revocation checks at resource servers.
- **RFC 8252 — OAuth 2.0 for Native Apps:** public client context and OAuth flows on native platforms.
- **OpenID Connect Core:** `offline_access` and OIDC requirements related to offline access.
- **OWASP Cross Site Scripting Prevention Cheat Sheet / CSRF Prevention Cheat Sheet:** reducing XSS and CSRF risk in web applications.
