# Storing Access Tokens in Memory

When an application receives an **access token** from an authorization server, it needs to keep the token somewhere long enough to call APIs. For web applications running in a browser, one option is to keep the token **only in the memory of running JavaScript** (*in-memory access token storage*), rather than writing it to `localStorage`, `sessionStorage`, `IndexedDB`, or a cookie that can persist across page loads. This is a way to **reduce the lifetime and persistence scope of a bearer credential**, though it does not make the token invulnerable: malicious JavaScript running in the same context can still abuse the active session.

In the **Token storage** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson places in-memory storage within the OAuth 2.0/OpenID Connect (OIDC) lifecycle: issuing access tokens, temporary storage, sending them to the right API, handling expiration/refresh, logout, revocation, and preventing stolen or replayed tokens. We also distinguish between **SPA memory**, **Java server memory**, and the **Backend for Frontend (BFF)** architecture, as these three models have very different trust boundaries.

> **Key takeaway:** Keeping access tokens in memory helps avoid persistent token storage in the browser, but it is **not an XSS mitigation mechanism, does not replace API token validation, and does not inherently prevent replay**.

## 1. Which "Memory" Are We Talking About?

Not every system that says "store tokens in memory" means the same thing:

| Environment | Memory Referred To | Who Can Access It? | Token Persistence |
| --- | --- | --- | --- |
| **SPA in browser** | Variables/closures/modules in the page's JavaScript | JavaScript capable of running in the same context; DevTools; extension/malware risks | Typically lost on reload, tab close, or document destruction |
| **Dedicated Web Worker** | Variables belonging to the dedicated Worker | The Worker directly; the page can send messages asking the Worker to perform actions | Bound to the Worker lifecycle, non-persistent |
| **Service Worker** | Variables of the Service Worker process | Service Worker and supported message/fetch flows | Can be terminated by the browser at any time; not a reliable secret store |
| **Java backend/BFF** | JVM heap, per-session/request cache | Server code with access permissions, heap dumps, operational tools if unprotected | Lost on process restart unless a separate recovery mechanism exists |
| **Redis/In-memory database** | Memory of a separate storage service | Clients with network credentials, administrators, snapshot/replication mechanisms | Can be written to disk or replicated; **not** synonymous with "RAM-only" |

In this lesson, when referring to an **SPA storing access tokens in memory**, we mainly mean **internal variables not written to persistent storage**. On the web, it is essential to understand accurately that:

- Reloading/navigating creates a new document and typically clears the old document's JavaScript variables.
- **Back-forward cache (bfcache)** may preserve document state when the user navigates back; pressing Back should not be relied upon as a guarantee that the token was cleared.
- The browser can suspend a page or terminate a Worker; the application must recover state safely and not assume the token is always present.
- Clearing a reference in JavaScript **does not guarantee token bytes are overwritten in RAM** due to immutable strings, garbage collectors, snapshots, and temporary copies.

### 1.1. An Access Token Is a Credential, Not Profile Data

An access token is intended for a **resource server/API** and is typically sent as:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

It can be a **JWT** or an **opaque token**. A signed JWT allows reading claims such as `sub`, `scope`, `aud`, and `exp`, which does not mean they are encrypted confidentially. An opaque token typically carries no structure that the client needs to interpret. Both can be **Bearer credentials**: a copied token can be reused if the API lacks sender constraints or proper revocation.

An **ID token** in OIDC is used by the client to verify the login event, not as a replacement for an access token at an API. A **refresh token** is used at the token endpoint to request new access tokens and must not be sent to APIs. Choosing to store access tokens in memory **does not automatically determine** where refresh tokens or session cookies are stored.

## 2. Comparison with Other Token Storage Locations

| Storage Method | Survives Reload? | Readable Directly by Page JavaScript? | Notable Risks |
| --- | --- | --- | --- |
| **Variable/closure in SPA** | Usually **no** | Can be abused by malicious code in the same context; not necessarily an easily readable global variable | XSS can send requests or find ways to obtain the token; state lost on reload |
| **`sessionStorage`** | Yes across reloads within the same tab per browser model | **Yes**, for same-origin scripts with appropriate access | Readable by XSS; data may persist for the tab's lifetime |
| **`localStorage`** | **Yes** across reloads and future opens | **Yes**, for same-origin scripts | Long-lived credential exposure if XSS/browser is compromised |
| **`IndexedDB`** | **Yes**, until deleted | **Yes**, within the permitted origin | Persistent; data can be retrieved via compromised scripts |
| **Non-`HttpOnly` cookie containing token** | Depends on `Expires`/`Max-Age` | **Yes** | XSS reads token; cookie is automatically sent within matching scope |
| **`HttpOnly` cookie containing session ID** | Depends on cookie lifetime | **Not directly readable** via `document.cookie` | XSS can still make requests within the session; requires CSRF/session protection |
| **Backend/BFF holding access token** | Depends on server-side session/token store | Browser JavaScript **never receives the token** | Must protect backend, cookies, sessions, token store, and CSRF |

**There is no "absolutely safe" column.** In-memory storage reduces risk when you need to avoid leaving tokens around after a tab closes, or having a script running **after a reload** read them back from persistent storage. However, if an attacker already has JavaScript execution in the active session, keeping the token in memory **is not enough to prevent session abuse**.

In particular, **`sessionStorage` is not synonymous with an "in-memory access token"** in the sense of a volatile JS variable. Browsers can persist session storage across reloads and certain tab-recovery actions, so it has a different risk profile.

## 3. Threat Model: What Does Memory Protect, and What Doesn't It?

### 3.1. What Memory Helps Reduce

1. **Reduces credential persistence:** the token is not intentionally written to Web Storage or a client database waiting for the next page visit.
2. **Reduces reading old tokens after reload:** if the token is only a variable in a destroyed document, a later script cannot simply call `localStorage.getItem("access_token")` to retrieve a persistent copy.
3. **Separates UI flows from sensitive data:** keeping the token in a dedicated closure/module instead of mixing it into state/logs reduces unintended leakage paths.
4. **Supports short lifetimes:** when the document dies or the application actively clears references, the token is no longer actively used by the application.

### 3.2. What Memory Does Not Solve

- **Cross-Site Scripting (XSS):** a malicious script in the origin can call permitted APIs, hook `fetch`, read response data, or exploit application interfaces to perform actions. Closures do not create a security boundary against XSS with the same execution privileges.
- **Malicious third-party scripts:** third-party analytics/widgets/scripts running in the document may be granted excessive privileges if integrated without controls.
- **Browser extensions/malware:** depending on permissions and environment, they can observe or tamper with the application; in-memory storage does not guarantee security on a compromised device.
- **Token replay:** if a copy of the bearer token leaks via requests/logs or another source, the API may accept it again until it expires or is revoked.
- **Improper authorization:** a token with a valid signature and scope does not grant access to another user's or tenant's resources.
- **Data exfiltration while the session is active:** even if the attacker does not extract the raw token bytes directly, they can cause the application to send valid requests and read the data.

~~~mermaid
flowchart LR
    OP["Authorization server"] -->|"Access token"| SPA["SPA: private variable in memory"]
    SPA -->|"Bearer token"| API["Resource server / API"]
    XSS["XSS in document"] -.->|"Call app functions/APIs,\ntamper with fetch or read responses"| SPA
    SPA -->|"Do not write token"| DB["localStorage / IndexedDB"]
    API -->|"Signature/introspection,\niss, aud, exp, scope, ownership"| CHECK["API authorization"]
~~~

Dashed lines represent XSS risks; the arrow to Web Storage in the diagram illustrates a **no-write rule**, not an actual request. Using **Content Security Policy (CSP)**, **Trusted Types** where appropriate, avoiding DOM XSS, controlling dependencies, and validating/encoding input data are necessary measures **alongside** the token storage strategy.

## 4. Where Does the Access Token Enter Memory From?

For an **SPA public client**, the common modern flow is **OAuth 2.0 Authorization Code + PKCE**; if user login information is needed, use **OIDC** with `scope=openid`. Do not choose the implicit flow just to receive an access token in the URL and store it in memory.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / SPA
    participant AS as Authorization server / OP
    participant API as Resource server
    U->>B: Sign in
    B->>B: Generate state, PKCE verifier/challenge
    B->>AS: Authorization request (code + PKCE)
    AS->>U: Authenticate, consent/policy
    U-->>AS: Complete
    AS-->>B: Redirect to callback with code + state
    B->>B: Verify state, retrieve matching code_verifier
    B->>AS: Exchange code with code_verifier
    AS-->>B: Access token (and ID token if OIDC)
    B->>B: Keep access token in memory
    B->>API: Bearer access token to the right API
    API->>API: Validate token + permissions
    API-->>B: Data or 401/403
~~~

### 4.1. Note on PKCE and Memory Loss During Redirects

When the browser navigates to the OP and returns to the callback, **the previous SPA document has usually been destroyed**. This leads to a practical question: where are `code_verifier` and `state` kept so they can be verified across the redirect?

Some OIDC libraries for SPAs use **`sessionStorage` for short-lived authorization request state**, including `state`/PKCE transaction data. This is **different from persistently storing access tokens**. PKCE data is also sensitive while awaiting the callback and must be protected, bound to the exact flow, have a TTL, and be deleted after use. Another option is using a **backend/BFF** to hold the PKCE transaction on the server.

You do not need to claim "every OAuth-related byte is in RAM" to call it **in-memory access token storage**: the main point is that **the access token itself** is not written to persistent storage. However, other secrets (such as refresh tokens and PKCE verifiers) still require separate evaluation.

### 4.2. Checks That Must Not Be Skipped

- `redirect_uri` must match the client registration; do not accept callbacks from arbitrary addresses.
- `state` binds the authorization response to the initiated request, helping mitigate login CSRF and session mix-up.
- `code_verifier` must match the PKCE `code_challenge`; use `S256` per modern policy.
- If using OIDC `nonce`, the client must compare the `nonce` received in the **ID token** after validating the ID token.
- The access token must be intended for the **right API** per audience/resource; do not substitute an ID token as a Bearer credential.
- The client must not trust self-decoded JWT claims to grant internal permissions without proper verification; **the resource server always validates the access token itself**.

## 5. JavaScript Pattern: Keeping the Token in a Private Closure

Do not place tokens on `window.accessToken`, a persisted React Redux store, URLs, or Web Storage. For small SPAs, you can create a **client module** that manages the token in a closure and only exposes specific API operations and a credential-clearing method.

Plain JavaScript example (simplified for learning; the token is data returned from a valid OAuth flow):

~~~javascript
export function createOrdersApiClient() {
  let accessToken = null;
  let expiresAtMillis = 0;

  // Call only from a callback/token handler that executed the OAuth protocol.
  function acceptTokenResponse(tokenResponse) {
    if (
      tokenResponse?.token_type?.toLowerCase() !== "bearer" ||
      typeof tokenResponse.access_token !== "string" ||
      !tokenResponse.access_token ||
      !Number.isFinite(tokenResponse.expires_in) ||
      tokenResponse.expires_in <= 0
    ) {
      throw new Error("Invalid access token response");
    }

    accessToken = tokenResponse.access_token;
    // Reserve 30 seconds to avoid using a token right near expiration.
    expiresAtMillis =
      Date.now() + Math.max(0, tokenResponse.expires_in - 30) * 1000;
  }

  function clear() {
    accessToken = null;
    expiresAtMillis = 0;
  }

  async function listOrders({ signal } = {}) {
    if (!accessToken || Date.now() >= expiresAtMillis) {
      throw new Error("Access token absent or expiring");
    }

    const response = await fetch("https://api.example.com/orders", {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      // Configure CORS on the API for the allowed origin.
      credentials: "omit",
      cache: "no-store",
      signal
    });

    if (response.status === 401) {
      clear();
      throw new Error("Access token rejected; reauthorization required");
    }
    if (response.status === 403) {
      throw new Error("Insufficient permission");
    }
    if (!response.ok) {
      throw new Error("API request failed");
    }
    return response.json();
  }

  return Object.freeze({
    acceptTokenResponse,
    listOrders,
    clear
  });
}
~~~

**Intentional points in this example:**

1. `accessToken` is a closure variable, not exported via `getToken()` or saved in `localStorage`.
2. The API URL is a **trusted constant**, not accepted as arbitrary input to avoid sending `Authorization` to an attacker-controlled host.
3. The client does not self-decode a JWT and trust `exp`/scope; the local duration only supports **UX/refresh scheduling**, while the final decision belongs to the API.
4. `credentials: "omit"` is a choice for an **API using a Bearer header without cookies**. For a BFF using session cookies, **do not copy this configuration**; the browser needs different cookie/CSRF policies.
5. `Object.freeze` only makes the API object harder to mutate accidentally; it is **not a security boundary against malicious scripts in the origin**.
6. Do not automatically retry write requests on 401: that can cause duplicate operations if the server partially executed; separate idempotency and retry policies are required.

### 5.1. Do Not Put Tokens into Serializable State

In React/Vue/Angular, you can place **non-sensitive metadata** such as `isAuthenticated`, expected expiration time, or user display state in UI state. The access token should stay in a dedicated module/vault, avoiding:

- Redux Persist, Zustand persist, Pinia persisted state, saving entire state to `localStorage`, or devtools history.
- Attaching tokens to the DOM, `data-*` attributes, hidden inputs, HTML templates, or URL query/hash.
- `console.log(tokenResponse)`, middleware logging full responses, exceptions containing tokens, or unfiltered Sentry breadcrumbs.
- Query caches storing full `Authorization` headers or credential data.
- Passing tokens into React component props and threading them unnecessarily across many layers.

Storing tokens in `useRef` or React context **is also in memory**, but can easily leak through debug props, devtools, serialization, or application code. Depending on the architecture, a dedicated closure/service can reduce the number of places touching the token compared to putting it in global UI state.

### 5.2. A Memory Vault Is Not an "Unbreakable Key Store"

An XSS script can still call `listOrders()`, read the response, and exfiltrate data even if it is not given a direct getter returning the access token. If a script hooks `fetch` before the module runs or tampers with the runtime environment, hiding closure variables does not guarantee preventing token exposure. Therefore, **do not advertise "tokens cannot be stolen via XSS"** as an absolute property of this implementation.

## 6. Lifecycle: Page Load, Reload, New Tabs, and Navigating Back

| Event | Access Token in JS Memory | What Should the Application Do? |
| --- | --- | --- |
| Route change in SPA without document reload | Usually retained | Use token according to valid lifetime and audience |
| Reload (`F5`) | Usually lost | Transition to unauthenticated/no-token state; have a session re-initialization flow |
| Open a new tab | Independent memory | Do not expect the new tab to automatically have the old tab's token |
| Close tab/document truly destroyed | Variable no longer lives in document | Do not rely on this as a server-side revocation solution |
| Back/Forward navigation with bfcache | Document and memory may be preserved | Re-check expiration, security state, and permissions when the page is restored |
| Browser suspends/kills Worker | Token in Worker may disappear | Re-initialize via an allowed flow; do not rely on a Worker as a persistent store |
| Logout | Application can clear references | Also handle session, refresh token/grant, and token revocation per design |

### 6.1. Re-initializing After Reload

In-memory storage makes the user appear "logged out" after a reload if the application lacks an **independent session mechanism**. There are three common approaches:

1. **Re-login/re-authorize via Authorization Code + PKCE**, which can be assisted by an OP SSO session without prompting for a password if policy allows.
2. **BFF/session cookie:** the browser only holds a session ID while the backend holds API credentials; reloads do not log the user out as long as the cookie remains valid.
3. **Client-side refresh token** in a permitted and appropriately protected design; if the refresh token is also kept only in memory, it is also typically lost on reload. If you decide to store refresh tokens more persistently, you must evaluate higher risk and rotation/sender-constraint requirements.

Do not use the **implicit flow**, tokens in URLs, or `localStorage` as a default shortcut simply because reloads are inconvenient. Also do not rely on silent iframe authentication as a guaranteed recovery mechanism: third-party cookies may be blocked by browsers, and the OP may require user interaction.

### 6.2. Multiple Tabs and BroadcastChannel

Two tabs can have two memory contexts, two access tokens, and separate refresh schedules. If you need to synchronize logout **state** or "token needs update", you can use `BroadcastChannel` or an appropriate internal communication channel, but **do not broadcast raw access/refresh tokens** unless the threat model has been thoroughly evaluated.

~~~javascript
// Sync signals only; DO NOT send access tokens.
const channel = new BroadcastChannel("auth-state");

function announceLogout() {
  channel.postMessage({ type: "LOGOUT" });
}

channel.onmessage = ({ data }) => {
  if (data?.type === "LOGOUT") {
    ordersClient.clear(); // ordersClient is this tab's vault instance
  }
};
~~~

The pattern above only assists UI/client coordination; **it does not replace backend token/session revocation**. For `postMessage` channels between windows/iframes, validate `origin`, `source`, and message structure; never use `targetOrigin="*"` to transmit sensitive credentials.

## 7. Refresh Tokens: Stronger Protection Than Access Tokens

Access tokens usually have a relatively short lifetime and are only used at resource APIs; refresh tokens can obtain **many new access tokens** throughout a grant. Therefore, **storing access tokens in memory does not mean all tokens carry the same risk level**.

| Access Token Recovery Approach | Pros | What Must Be Evaluated |
| --- | --- | --- |
| **Re-run Authorization Code + PKCE when needed** | No need to keep long-lived refresh tokens in the SPA | Redirect UX, state/PKCE, SSO session, and OP policy |
| **Keep refresh token in JS memory too** | Avoids intentionally writing refresh tokens to Web Storage | Lost on reload, XSS can still use/steal it; needs rotation or sender constraint per profile |
| **Persistent refresh token on client** | Can maintain sessions across reloads | Increases credential exposure window; requires environment- and standard-compliant controls |
| **BFF holds refresh token server-side** | Browser never receives OAuth access/refresh tokens | Requires secure sessions, CSRF protection, token store, authorization, and BFF operations |

Under OAuth 2.0 Security Best Current Practice, refresh tokens for **public clients** must be protected against replay using appropriate mechanisms such as **refresh token rotation** or **sender-constrained refresh tokens**. Refresh token usage must respect AS policies, grants, lifetimes, permissions, and revocation capabilities. **PKCE does not automatically protect refresh tokens** after they have been issued.

### 7.1. Single-Flight Refresh to Avoid Race-Induced Reuse

When refresh tokens are rotated, two concurrent API requests detecting an expired access token may both send the current refresh token. The first request succeeds and marks the old token `USED`; the second request may be detected as **reuse**, causing the entire token family to be revoked by policy.

The client solution is **only one in-flight refresh request per grant**, with other requests sharing the same result. Pseudocode:

~~~javascript
let refreshInFlight = null;

async function refreshOnce() {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    // refreshWithApprovedGrant() belongs to the OAuth client library/BFF:
    // it must use the policy-compliant flow, client auth/binding, and token store.
    return refreshWithApprovedGrant();
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
~~~

This is **only a promise synchronization pattern**, not a complete OAuth refresh implementation. Across multiple tabs, multiple workers, or multiple backend instances, appropriate coordination is needed; a mutex inside **one** JS module does not synchronize across tabs or processes. When a refresh request times out or the response is lost, **do not retry infinitely with the old refresh token**.

### 7.2. When the API Returns 401 and 403

- **401 / `invalid_token`**: the token may be expired, invalid, or rejected. The client may attempt to obtain a new credential **under a bounded policy**, rather than assuming a refresh always fixes it.
- **403 / `insufficient_scope`**: the token was accepted in general context but lacks permission; **refreshing the access token does not automatically add scopes**.
- **401 / `insufficient_user_authentication`** with an appropriate step-up challenge: stronger or fresher user authentication is required; a refresh token cannot perform MFA or refresh `auth_time` on its own.

POST/DELETE requests with side effects must be handled **with idempotency/transaction safeguards** on retry. Do not blindly replay every request just because a new token was received.

## 8. Web Workers: Reduce Page-API Token Exposure, Not XSS Risk

A **Dedicated Worker** has its own execution context and no direct DOM access. You can have the Worker hold the access token in a private variable, accept messages describing **permitted API actions**, attach the token itself, and return filtered results to the page:

~~~mermaid
flowchart LR
    UI["SPA UI / main thread"] -->|"Message: loadOrders"| W["Dedicated Worker\naccess token in memory"]
    W -->|"Bearer + request to fixed API"| API["Resource server"]
    API -->|"Result"| W
    W -->|"Filtered data"| UI
    X["XSS script on main thread"] -.->|"Can send messages\nlike the app"| W
~~~

Design considerations:

1. The Worker should not expose an API like `GET_TOKEN` returning the raw token to the main thread.
2. Restrict the **allowed command set** and target endpoints; never accept an arbitrary URL from a message to send an Authorization header to.
3. Validate message structure, origin/source where relevant, and response data; avoid accidentally turning the Worker into an **authenticated open proxy**.
4. Account for Worker termination lifecycle; there is no guarantee of keeping tokens across reloads.
5. Understand that XSS on the main thread **can still ask the Worker to perform whatever actions the Worker allows**. A Worker reduces direct access to raw token bytes in some cases, but does not replace API authorization.

A **Service Worker** can intercept requests/act as a proxy, but the browser may stop it at any time; do not rely on Service Worker global variables as a durable token store. Meanwhile, IndexedDB used by a Service Worker is **persistent storage**, no longer an "in-memory only" access token.

## 9. BFF: Keeping OAuth Access Tokens Out of the Browser

For Java/Spring applications, an architecture worth considering is **Backend for Frontend (BFF)**:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / SPA
    participant F as Java BFF
    participant AS as Authorization server
    participant API as Resource API
    U->>B: Sign in
    B->>F: Request /login
    F->>AS: Authorization Code + PKCE per configuration
    AS-->>F: Callback/code then token exchange
    F->>F: Store tokens server-side; create session
    F-->>B: Secure, HttpOnly, SameSite session cookie
    B->>F: GET /orders with session cookie
    F->>F: Validate session + CSRF/authorization
    F->>API: Bearer access token from server token store
    API->>API: Validate token + resource permissions
    API-->>F: Result
    F-->>B: Necessary data
~~~

In this model, **the browser does not need to receive access tokens or refresh tokens**, avoiding a class of Web Storage exfiltration and many JS leakage vectors. The backend must still protect tokens from logs/heap dumps, session fixation, unauthorized token store access, and over-privileged API calls.

Example session cookie:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
Set-Cookie: __Host-app-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

**An `HttpOnly` cookie does not mean the application is immune to XSS**: a malicious script can still send requests using the active cookie even if it cannot read the cookie value. Because cookies are sent automatically by the browser, the design must include **CSRF protection**, `Origin`/`Referer` checks where appropriate, `SameSite`, per-endpoint authorization, and XSS protection. Choosing `SameSite=Strict` or `Lax` requires evaluating login/redirect flows and product needs.

### 9.1. How Does Spring Security Handle OAuth Clients?

In Spring applications, you can use **Spring Security OAuth2 Client** and `OAuth2AuthorizedClientRepository` or `OAuth2AuthorizedClientService` to store OAuth client credentials per session/principal with an appropriate implementation.

Do not assume the framework always stores tokens **only in process memory**. The storage location can be the HTTP session, a separate service/store, or a configured persistent implementation. In multi-node production, design appropriate persistence, encryption/at-rest controls, caching, and revocation. **Never place every user's access token into a shared `static String` variable.**

### 9.2. When to Choose BFF Instead of Holding Tokens in the SPA?

BFF is worth considering when:

- The application handles financial, HR, administrative data, or dangerous write permissions.
- Login must persist across reloads without placing OAuth refresh tokens in JavaScript.
- A Java backend already exists and can adequately protect sessions, cookies, CSRF, and the token store.
- You want to centralize refresh/revocation logic at one control point instead of per tab.

In return, BFF incurs operational cost, an extra network hop's latency, and capacity/availability requirements. **No architecture eliminates the need for validation at the resource server**.

## 10. Java Backend "Memory": Scoping Properly to the Session

A backend may intentionally cache access tokens in the **JVM heap**, for example so the BFF can call APIs for a short period. However, server-side memory caches carry their own risks:

- If the cache key is only `client_id` while the token actually represents **individual users/tenants**, one user's token could be sent for another user.
- If tokens are logged in exceptions, heap dumps, or APM instrumentation, avoiding a database write **does not prevent token leakage**.
- When a process restarts, tokens are lost; in a multi-node cluster, other nodes do not see this node's cache.
- `ConcurrentHashMap` does not provide automatic TTL eviction; without cleanup, expired tokens continue occupying memory.
- Java strings are immutable; removing a map entry **does not guarantee immediate erasure of bytes from the heap**.

### 10.1. Java Example: Temporarily Caching Tokens by Server Session

Educational Java 17 example, intentionally providing only `put/get/remove` keyed by a **server-generated session key**, never accepting a client-supplied session key as proof of authentication:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class EphemeralAccessTokenStore {
    private final ConcurrentMap<String, Entry> bySession =
        new ConcurrentHashMap<>();
    private final Clock clock;

    public EphemeralAccessTokenStore(Clock clock) {
        this.clock = clock;
    }

    public void put(String trustedSessionKey, String token, Instant expiresAt) {
        if (trustedSessionKey == null || trustedSessionKey.isBlank()
                || token == null || token.isBlank()
                || !expiresAt.isAfter(clock.instant())) {
            throw new IllegalArgumentException("Invalid token cache entry");
        }
        bySession.put(trustedSessionKey, new Entry(token, expiresAt));
    }

    public Optional<String> get(String trustedSessionKey) {
        Entry entry = bySession.get(trustedSessionKey);
        if (entry == null) return Optional.empty();

        // Leave a 30-second buffer to avoid sending credentials close to expiration.
        if (!clock.instant().isBefore(entry.expiresAt().minusSeconds(30))) {
            bySession.remove(trustedSessionKey, entry);
            return Optional.empty();
        }
        return Optional.of(entry.token());
    }

    public void remove(String trustedSessionKey) {
        bySession.remove(trustedSessionKey);
    }

    private record Entry(String token, Instant expiresAt) {}
}
~~~

**Limitations of this example:**

1. `trustedSessionKey` must come from an **authenticated, CSRF/authorization-checked session**, not from a client-asserted `X-Session-Key` header.
2. This store is suitable only for **demonstration or a single process with specific requirements**. Production requires handling memory pressure, eviction, cluster routing, secret protection, and shutdown handling.
3. Local `expiresAt` alone **does not replace API token validation**; `exp`/scope/audience/revocation are still enforced by the API.
4. `get` returns the token string to **trusted backend code**; never expose it as an API returning the token to the browser.
5. Tokens may be further bound to **issuer, audience, client registration, subject, and tenant**. In systems with multiple OAuth grants, one session may need multiple entries; never overwrite API A's token with API B's token.
6. You need **logout** and grant-revocation paths plus periodic cache cleanup: removing an in-memory entry does not automatically revoke the token at the authorization server.

In Spring Security, rather than writing a simplified production token store from scratch, you should generally rely on OAuth2 Authorized Client abstractions and an appropriate session/token store. The example above is meant to analyze **token lifecycle and protection in JVM memory**, not as a recommendation to replace OAuth libraries.

## 11. XSS, CSP, and Token Leakage Paths Outside Storage

When evaluating in-memory storage, look at the token's entire path:

~~~text
Authorization server → token response → OAuth client code
→ memory vault → Authorization request header → gateway → resource server
                         ↘ logs / errors / monitoring?  (MUST REDACT)
~~~

### 11.1. Reducing XSS Risk

1. Do not insert unsanitized/unescaped input into `innerHTML`, `eval`, `new Function`, or dynamic HTML templates.
2. Configure **CSP** deliberately, preferring script nonces/hashes and restricting untrusted scripts; test against real libraries.
3. Use **Trusted Types** in supported environments to restrict certain DOM XSS sinks; do not treat it as a replacement for input/output handling.
4. Control third-party scripts, npm dependencies, and CDN-loaded scripts; apply appropriate supply-chain controls.
5. Avoid storing tokens in global objects, the DOM, URLs, or serialized state to reduce direct reading paths.

**CSP does not prevent all XSS**, and `HttpOnly` does not stop malicious scripts from sending in-session requests. Defense-in-depth must span frontend, BFF, AS, and API.

### 11.2. CORS Does Not Protect Tokens Stored in Memory

CORS controls whether **the browser allows scripts to read cross-origin responses** in certain scenarios; it does not prove who owns an access token, does not prevent requests sent from outside a browser, and does not replace Bearer token validation. APIs must configure allowed origins accurately for clients, yet **never authorize solely based on the `Origin` header**.

A cross-origin `fetch` request with an `Authorization` header typically triggers a CORS preflight; the API must handle `OPTIONS` properly, avoid returning authentication errors on preflights that carry no access token, and never relax CORS to `*` when using cookie credentials.

### 11.3. Logs and HTTP Caching

- Never log `Authorization`, raw token responses, refresh tokens, PKCE verifiers, or session cookies in logs, tracing spans, crash reports, or browser analytics.
- Restrict caching on sensitive data; use `Cache-Control: no-store` when needed to prevent token responses or private content from being cached unintentionally.
- When using proxies/gateways, strip or mask `Authorization` before logging requests; check ingress access logs and APM as well.
- Avoid passing tokens in URL query parameters, fragments, or referrers. A bearer token leaked in a URL remains valid even if the main client has cleared its memory variable.

## 12. Logout, Revocation, and Handling Stolen Tokens

**Clearing a token from memory is a local operation, not a revocation command at the authorization server.** A non-expired JWT access token may still be accepted by APIs after the user closes the tab or logs out if an attacker obtained a copy.

A safe logout flow may include:

1. **Block new requests**, canceling pending operations where appropriate; do not initiate new requests with old credentials.
2. **Clear references** to access/refresh tokens in JS memory or the backend store and clear sensitive UI/data caches.
3. **Invalidate the server-side session** if using a BFF/server-side session; expire cookies appropriately.
4. **Revoke the refresh token/grant** at the AS if revocation is supported and aligns with policy.
5. When immediate access token invalidation is required, use **opaque introspection**, a denylist/token version, or corresponding policy checks; offline JWT validation does not automatically know about every logout event.
6. If a token leak is detected, investigate the leak source (XSS, logs, extensions, server), assess issued tokens, and notify/force reauthentication as needed.

### 12.1. When Tokens Near Expiration

Do not wait until the exact `exp` timestamp to act. The client can apply a **small skew buffer** before expiration based on `expires_in`, without creating continuous refresh loops. If the API still returns `401`, stop and re-run the authorization flow per policy instead of retrying infinitely.

### 12.2. When a Token Is Replayed

A stolen copy of a Bearer access token can be used from another device. In-memory storage only reduces certain exposure paths; it **does not bind the token to the sender**.

Ways to reduce impact:

- Short access token TTLs, minimal scopes/audiences, and per-resource authorization.
- Anomaly monitoring by session/client/grant with credential-free telemetry.
- Token/grant revocation, introspection/denylist based on risk level.
- **DPoP (RFC 9449)** or **mTLS-bound tokens (RFC 8705)** if client, AS, and RS all properly support the binding. DPoP also requires verifying proof `jti`, `htm`, `htu`, `ath`, and key binding; it is not simply "keeping tokens in memory".

## 13. When to Choose Memory vs. BFF?

| Scenario | Typically Suitable Approach | Reason |
| --- | --- | --- |
| Small SPA, short-lived tokens, acceptable to re-authorize on reload | Access token in JS memory + Authorization Code/PKCE | Avoids persistent credential storage in the browser |
| SPA using an access token across routes where reloads are rare | Closure/service vault; avoid Redux Persist/Web Storage | Reduces unnecessary exposure paths and serialization |
| Sensitive transactional web app needing sessions across reloads | **BFF holding OAuth tokens server-side**, browser holds session cookie | Avoids issuing OAuth tokens to JavaScript and centralizes refresh on the backend |
| Frontend needing stronger isolation between UI and token bytes | Dedicated Worker with restricted action API | Reduces some direct access paths, though it does not block all XSS abuse |
| Native mobile app | Short-lived tokens in process memory; refresh credentials in secure OS storage when needed | Different environment and protections from browsers |
| Java service-to-service | Token cache keyed by client/resource/tenant in backend memory or managed store | Avoids mixing user tokens; manages TTL and separate keys |
| Near-real-time revocation needed for critical data | Token introspection/denylist or live permission checks | Client storage location does not determine API revocation speed |

There is no single answer that "memory is always better than cookies." **An `HttpOnly` cookie containing a session ID for a BFF** keeps the browser **from seeing OAuth tokens**, whereas a cookie holding an entire JWT as a bearer credential is a different design with separate CSRF/lifetime requirements. The choice must be based on **who holds the token, application type, backend operational capability, and the threat model**.

## 14. Common Implementation Mistakes

### 14.1. "Access tokens are in memory, so we're safe from XSS"

**False.** XSS can still drive the application, issue in-session API calls, read responses, and sometimes reach tokens via instrumentation. **Correct:** prioritize XSS prevention, minimize token exposure, and enforce authorization at the backend.

### 14.2. "`sessionStorage` is also memory, so there's no difference"

**False.** `sessionStorage` is Web Storage and persists across reloads in the same tab; same-origin scripts can read it. A memory closure is not intentionally persisted to storage.

### 14.3. "Putting the token in Redux and disabling persist is safe"

**Insufficient.** State can appear in devtools, middleware logs, snapshots/error reports, or be accessed by many components. Limit where credentials are handled and avoid serializing tokens.

### 14.4. "Closing the tab revokes the access token"

**False.** The token may remain valid at the AS/RS. Clearing a local reference does not strip permissions from a stolen copy.

### 14.5. "Store refresh tokens in `localStorage` to restore memory quickly"

**High risk.** Refresh tokens can be long-lived and issue new access tokens. If you want persistent sessions, consider a BFF; if a public client is permitted refresh tokens, apply rotation/sender constraints and carefully evaluate storage and the threat model.

### 14.6. "BFF uses `HttpOnly`, so CSRF isn't needed"

**False.** The browser still sends cookies automatically even when JavaScript cannot read their values. A BFF must have proper CSRF policies, `SameSite`, Origin checks, and authorization.

### 14.7. "Store access tokens in a `static` Java field for all users"

**False.** One user's token can be sent mistakenly on behalf of another user/tenant; multi-node sync also fails. Backend token stores must be scoped to the right session, principal, client, resource, and scope, with TTLs.

### 14.8. "CORS blocks bad requests so the API doesn't need scope/audience checks"

**False.** CORS is not an authentication mechanism; non-browser clients are not similarly restricted. APIs must always verify credentials, issuer/audience, timestamps, permissions, and resources.

### 14.9. "ID tokens have user info so send them to APIs instead of access tokens"

**False.** ID tokens are for OIDC clients. Resource APIs require an **access token** with the right audience/profile; where an ID token is stored does not turn it into an access token.

## 15. Test Suite for In-Memory Token Storage

| Case | Expected Behavior |
| --- | --- |
| Receive valid token response | Access token exists only in the designated vault/runtime |
| Inspect `localStorage`, `sessionStorage`, `IndexedDB` | No access token copies written by the application |
| Navigate routes within the same SPA document | Token remains if unexpired |
| Page reload | Old JS memory token is lost; safe re-initialization flow triggers |
| Close/reopen tab | Does not restore access token solely from old memory |
| Restore via bfcache | Re-checks expiration/status; does not assume logged out |
| Tab A logs out while Tab B is open | Per policy: notifies/clears locally; backend revokes session/grant when needed |
| API returns 401 | No infinite retry; clears rejected token and starts appropriate flow |
| API returns 403 | Does not auto-refresh to "ask for more permissions" bypassing authorization |
| Two concurrent API requests need refresh | Single-flight/coordination active; no accidental reuse of old refresh token |
| Refresh request times out after rotation | Does not endlessly resend old credential |
| Controlled XSS script injection in test | Evaluates API abuse/exfiltration; memory is not treated as sufficient protection |
| Token appears in logs/errors | Test fails; must be redacted at client, gateway, and server |
| Bearer token sent to unfamiliar domain | Cannot happen via uncontrolled URL injection/redirect |
| Access token has wrong `aud`/`iss` or expired `exp` | Resource server rejects regardless of client storage |
| JWT has matching scope but belongs to another tenant | API rejects via object authorization |
| Java backend restarts or scales out instances | Session/token strategy works as designed; local cache is not treated as a shared store |
| Logout while JWT is still valid | Local token cleared; immediate revocation requires AS/RS mechanism |
| Worker terminated or tab suspended | Application handles memory loss without granting default access |

### 15.1. Testing Must Not Introduce New Risks

When testing logs, browser storage, and network requests, use **synthetic test tokens, test accounts, and controlled environments**. Never paste real access tokens into bug reports, screenshots, chats, URLs, or Git fixtures. For intentional XSS tests, run only in authorized environments and record summary findings rather than exfiltrating real credentials.

## 16. Production Implementation Checklist

1. **Identify application type:** SPA, Worker, BFF, native, or Java service; "memory" must be defined per specific lifecycle/process.
2. **Acquire tokens with the right flow:** Authorization Code + PKCE for browser public clients, OIDC when login is needed; manage `state`, `nonce`, redirect URI, and PKCE transactions.
3. **Keep access tokens in the narrowest scope:** closure/vault/worker; avoid DOM, URLs, Redux Persist, Web Storage, and logs.
4. **Do not assume memory stops XSS:** prevent injection, enforce CSP, Trusted Types, and third-party script controls; restrict API actions.
5. **Constrain tokens:** short TTLs, minimal audience/scope, and avoid embedding unnecessary private data in JWTs.
6. **Design post-reload recovery:** valid reauthorization/SSO or BFF session; do not blindly use persistent refresh tokens.
7. **Protect refresh tokens separately:** rotation or sender constraint for public clients per applicable standards, token families, revocation, and single-flight refresh.
8. **Prevent sending credentials to wrong destinations:** fixed/allowlisted API origins, HTTPS, proper CORS; never put Bearer tokens in URLs.
9. **Control multi-tab/Worker behavior:** do not broadcast raw tokens; evaluate bfcache, timeouts, process termination, and races.
10. **Build meaningful logout:** clear local tokens/caches, invalidate sessions, and revoke grants and access tokens when policy requires.
11. **Enforce server-side authorization:** validate JWT signature/issuer/audience/`exp`/`nbf` or opaque introspection, scope, principal, and ownership.
12. **For Java backends:** scope token stores by session/client/resource, manage TTL/eviction, protect heap/logs, multi-instance consistency, and session/cookie/CSRF.
13. **Test and observe:** leak tests, refresh races, 401/403, bfcache, restarts, replay, and credential-free event logs.

## 17. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, grants, responses, and distinguishing authorization servers from resource servers.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes via `code_verifier` and `code_challenge`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer semantics, `Authorization`, `invalid_token`, and credential exposure risks.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): guidance on tokens, public clients, refresh token rotation, and replay mitigation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens via per-request proof-of-possession keys.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens and certificate binding.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation at resource servers.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, authorization code flow, nonce, and login.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): risks of storing sensitive data in browser storage.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): preventing XSS alongside token storage design.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): managing OAuth2 authorized clients in Java/Spring backends.

**Remember:** **Storing access tokens in memory** is a strategy to reduce the **persistent existence** of bearer credentials on the client, not a guarantee that tokens cannot be stolen. SPAs must accept that reloads clear tokens, have appropriate PKCE/refresh flows, and prevent XSS. A BFF can keep OAuth tokens on a Java backend so the browser only uses session cookies, though CSRF/session protections remain necessary. Regardless of which memory holds the token, **the resource server must always validate the token's issuer, audience, expiration, scope, and resource permissions; logout/revocation and replay protection must be designed separately**.
