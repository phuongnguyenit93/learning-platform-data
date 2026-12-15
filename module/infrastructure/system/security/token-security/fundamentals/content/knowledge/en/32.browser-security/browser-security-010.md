# Service Workers and Token Storage in Browser Security

## 1. Why Are Service Workers Relevant to Token Security?

In web applications using OAuth 2.0/OpenID Connect (OIDC), an **access token** grants the client API access; a **refresh token** obtains new access tokens; an **ID Token** informs the client of the user authentication outcome. When an application runs entirely in the browser, an important question arises: **where should these credentials live to reduce the risk of theft or misuse?**

A **service worker** is JavaScript running in a browser-managed worker context, separate from the web page, capable of intercepting and handling network requests from pages it controls. Because a service worker has no DOM and cannot access `window.localStorage`, it is sometimes proposed as a place to keep access tokens instead of page JavaScript.

However, three distinct goals must be separated:

1. **Preventing page scripts from directly reading tokens**: this can be improved when tokens exist solely in service worker memory and enter the worker via a trusted flow.
2. **Preventing malicious scripts from exercising user permissions**: service workers do not solve this by themselves. XSS can issue legitimate requests, and the worker may automatically attach the token while handling them.
3. **Persisting tokens across reloads or browser restarts**: service worker memory is **not persistent**; storing tokens persistently in IndexedDB or Cache Storage introduces separate risks.

Therefore, a service worker is a **technical boundary with limits**, not an impenetrable secret vault. For web apps with a backend, the **Backend for Frontend (BFF)** pattern—keeping OAuth tokens on the server and issuing a protected session cookie to the browser—typically reduces the amount of OAuth token material reaching the browser.

## 2. How Does a Service Worker Work?

A page can register a same-origin JavaScript file via `navigator.serviceWorker.register(...)`. The browser manages the **install → waiting → activate** lifecycle and assigns an active service worker to control pages within its matching **scope**.

```mermaid
flowchart TD
    P["App pages /app/*"] --> R["Register /app/sw.js"]
    R --> I["install"]
    I --> W["waiting if older worker still controls pages"]
    W --> A["activate"]
    A --> C["Control clients within scope"]
    C --> F["fetch event: observe/intercept client requests"]
    C --> M["message event: exchange messages with clients"]
    F --> N["Call API per application policy"]
    A -. "Browser may terminate idle worker" .-> S["Runtime memory is lost"]
```

Example registration with an explicit scope:

```javascript
// Runs on an HTTPS page under https://app.example.com/app/
if ('serviceWorker' in navigator) {
  const registration = await navigator.serviceWorker.register('/app/sw.js', {
    scope: '/app/'
  });

  // ready indicates an active registration is usable;
  // whether the current page is controlled still requires checking controller.
  await navigator.serviceWorker.ready;
  console.log('Controlled:', Boolean(navigator.serviceWorker.controller));
}
```

Key points to remember:

- Service workers generally require a **secure context** such as HTTPS (localhost has development exceptions). The worker script must obey the same-origin constraints of registration.
- **Scope defines which pages/clients are controlled**, not simply an API URL list. For instance, a worker controlling `/app/dashboard` can still intercept `fetch` calls initiated by that page toward `/api/...` or another origin, subject to APIs and network policies.
- A newly installed service worker **does not necessarily control already-open pages immediately**. `clients.claim()` and `skipWaiting()` alter takeover timing and must be designed safely when multiple versions coexist.
- Service workers are **event-driven**. The browser may pause or terminate an idle worker process; restarting the worker resets all in-memory JavaScript variables.
- Service workers lack `window`, DOM, `localStorage`, and `sessionStorage` as pages have; they do have APIs such as `fetch`, `postMessage`, `IndexedDB`, `Cache Storage`, and `Web Crypto` with corresponding scope/support rules.
- Having a service worker on a page **does not mean every request is protected**. Uncontrolled pages, out-of-scope pages, requests made before worker activation, or requests sent by other software can bypass the worker.

**Security boundary:** a service worker belongs to the application's own origin. If the origin suffers XSS or serves a tampered worker script, an attacker can exploit the origin's privileges. Running inside a worker reduces certain ways of **directly reading token variables** from the page, rather than establishing an independent trust boundary against the entire origin.

## 3. Comparing Browser Credential Storage Locations

| Storage Location | Readable by Page JS? | Usable by Service Worker? | Persists Across Restarts? | Security Trade-offs |
| --- | --- | --- | --- | --- |
| JS variables in `window`/SPA memory | Yes, within code scope and authorized origin | Not directly; requires messaging or network | No | Not written to disk, yet XSS can read/use tokens |
| JS variables **in service worker memory** | Not directly readable from `window` | Yes, within the worker instance lifetime | **Not guaranteed** | Reduces direct token exposure via DOM/page; worker can terminate anytime; XSS can still trigger requests |
| `localStorage` | Yes (same-origin scripts) | **No direct API** inside service worker | Usually yes | Easily read during XSS; should not be treated as a secret vault for refresh tokens |
| `sessionStorage` | Yes within the corresponding tab context | **No direct API** inside service worker | Per tab session, with restore nuances | Still exposed to in-tab XSS; cannot serve as persistent worker memory |
| `IndexedDB` | Yes, by permitted same-origin contexts | Yes | Usually yes, subject to quota/eviction/private mode | Persists data, yet other same-origin scripts can read records; not private to the worker alone |
| `Cache Storage` | Yes via Cache API if origin permits | Yes | Persists until deleted/evicted | Suited to caching public assets; **high risk when caching sensitive responses/tokens** |
| `HttpOnly; Secure` cookie | Not directly readable via `document.cookie` | Not readable via DOM; browser attaches per policy | Per session or `Max-Age`/`Expires` | Reduces direct JS cookie theft, but cookie auth requires CSRF defenses |
| Tokens at **BFF/backend** | Page holds no OAuth tokens; holds only a session cookie | Service worker can send requests with session without seeing OAuth tokens | Per server/session store | Reduces OAuth tokens in the browser; still requires CSRF, XSS, authorization, and session security |

Client-side "persistence" characteristics are never guaranteed long-term storage: users can clear data, browsers enforce quotas/eviction, or operate in private browsing. For tokens, never rely solely on client storage to maintain session continuity.

### 3.1. Does a Non-Extractable `CryptoKey` Solve Token Theft?

Web Crypto can generate asymmetric keys with `extractable: false`. Parties lacking key-object access cannot export raw private-key bytes via `exportKey`. Yet if a same-origin script **can access the CryptoKey or invoke an API that signs on its behalf**, it can still use the key to produce signatures. Storing a `CryptoKey` in IndexedDB accessible to same-origin scripts does not make it a worker-exclusive keystore.

Non-extractable keys are a helpful hardening layer for proof-of-possession such as **DPoP**, but they **do not prove an application cannot be abused under XSS**.

## 4. Different Token Types Must Be Handled Differently

| Token | Where Used? | What to Avoid in the Browser? | Relevant Controls |
| --- | --- | --- | --- |
| **Bearer access token** (JWT/opaque) | `Authorization` header when calling a Resource Server | Minimize readability by page/third-party scripts; never cache in public responses | `aud`, `scope`, `iss`, short lifetime, token validation, sender constraint if applicable |
| **Refresh token** | AS token endpoint | Strictly minimize persistent storage in JS-accessible areas; prefer BFF when backend exists | Rotation and reuse detection or sender constraint per AS policy; revoke on suspected leak |
| **OIDC ID Token** | Client/RP verifies identity post-login | Never use as an API access token; keep claims/tokens out of logs or caches | Signature, `iss`, `aud`, `exp`, `nonce` when required |
| **Authorization code** | Client exchanges for tokens at token endpoint | Do not log or leak via external redirects; single-use | PKCE S256, `state`, exact redirect URI |
| **Session cookie** | Browser ↔ backend/BFF | Keep `HttpOnly; Secure; SameSite` properly scoped | CSRF protection, session fixation prevention, expiry/revocation |

Whether an access token is a **signed JWT** or an **opaque token**, if it is a bearer credential, anyone holding a valid string can try presenting it to the API. Offline JWT verification does not make a token immune to theft. Even when a service worker holds the token, the **Resource Server must independently validate it**: signature or introspection, issuer, audience, lifetime, permissions, and key binding for PoP tokens.

## 5. Architecture A: BFF Keeps OAuth Tokens Server-Side

For web applications with a backend, the BFF runs **Authorization Code Flow + PKCE**, verifies `state` (and OIDC `nonce` when used), receives tokens on the backend, and creates an application session. The browser holds only a cookie containing a random session ID.

```mermaid
sequenceDiagram
    participant U as Browser and service worker
    participant B as BFF / Web Backend
    participant A as Authorization Server / OP
    participant R as Resource Server
    U->>B: /login
    B->>A: /authorize (code + PKCE, state, nonce)
    A-->>B: Callback with code, state (via browser)
    B->>A: /token + code_verifier
    A-->>B: Token response
    B->>B: Verify and store access/refresh tokens server-side
    B-->>U: Set-Cookie session HttpOnly; Secure; SameSite
    U->>B: Call BFF API with cookie + CSRF token
    B->>B: Validate session, CSRF, user permissions
    B->>R: Call API with access token for proper audience
    R-->>B: Result per scope/permission
    B-->>U: Controlled data
```

In this model, the **service worker does not need to store OAuth access tokens or refresh tokens**. The worker can serve public UI assets, offline support, or performance optimizations; account, admin, and payment requests route to the BFF with policy-compliant session and CSRF checks.

Example session cookie response (illustrative values only):

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The server must manage session IDs, expiration, session ID rotation post-login, and invalidation on logout. An `HttpOnly` cookie **does not prevent CSRF**: the browser still automatically sends cookies on policy-matching requests. Use session-bound anti-CSRF tokens, Origin/Fetch Metadata checks where suitable, and ensure GET requests never perform state-changing mutations.

If the BFF calls multiple APIs, each access token must carry the exact matching `aud` and `scope`. Never leak raw OAuth tokens into HTML, browser JSON responses, `Location` headers, or service worker logs.

## 6. Architecture B: Service Worker Holds Tokens in Ephemeral Memory

A **service-worker-mediated** pattern may be considered: the worker manages OAuth tokens itself, the page issues normal requests, and the worker intercepts target requests, attaches the access token, and calls the RS. When tokens **have never been exposed to page JS**, page-level XSS cannot simply read a token variable with `localStorage.getItem()`.

```mermaid
sequenceDiagram
    participant P as SPA Page
    participant W as Service worker (memory)
    participant A as Authorization Server
    participant R as Resource Server
    Note over W: Access token/keys live in worker memory while running
    P->>W: fetch /api/private/profile
    W->>W: Validate origin/path, current token
    W->>R: Request + Authorization per policy
    R->>R: Verify iss, aud, exp, scope, and PoP if applicable
    R-->>W: Response
    W-->>P: API data
    Note over P,W: XSS in P can still call APIs and read data returned to P
    Note over W: Browser may terminate worker; memory/tokens vanish
```

For this pattern to hold up, every question below requires a complete answer:

1. **How does the worker obtain tokens?** If the page receives access/refresh tokens first and forwards them via `postMessage`, the tokens already existed in page JavaScript, weakening the goal of avoiding page exposure. Obtaining tokens **directly inside the worker** or via an intermediary backend must be explicitly engineered, not assumed.
2. **How do PKCE verifier and `state` survive redirects?** The service worker may terminate between navigations; storing them solely in memory can break callback completion. Moving them to IndexedDB requires evaluating readability by same-origin JavaScript.
3. **How are refresh tokens handled?** Memory storage can disappear anytime; IndexedDB improves persistence at the cost of exposure. Concurrent refresh/rotation across multiple tabs without coordination can trigger reuse errors.
4. **What happens before a controller is active?** Pages loaded before worker activation may issue requests bypassing the worker. Fail closed on authenticated routes rather than falling back to exposing tokens to the page.
5. **Who may ask the worker to send authenticated requests?** If XSS controls the page, it can invoke any route to which the worker attaches tokens. Worker request filtering and API authorization remain necessary barriers.
6. **What happens when tokens/keys are revoked or expire?** The worker must handle 401/403, logout, and session state without infinite refresh loops.

Thus, this pattern suits teams able to model the full worker and OAuth lifecycle. **Never build a "token vault" out of a few lines of `postMessage` and IndexedDB.**

## 7. Example Service Worker Attaching Tokens Only for Permitted APIs

The JavaScript below illustrates **request filtering** and the "token in worker memory only" principle. It is not a full OAuth client: token initialization (`accessToken`) must come from a **trusted token-acquisition flow inside the worker**. It intentionally omits any `message` handler accepting raw tokens from the page.

```javascript
// /app/sw.js -- illustrative (NOT sufficient for production OAuth)
const TRUSTED_API_ORIGIN = self.location.origin;
const PRIVATE_API_PREFIX = '/api/private/';
let accessToken = null; // Ephemeral value in worker, lost when terminated.

// A trusted OAuth component inside the worker supplies/refreshes accessToken.
// Never initialize from arbitrary page JS postMessage tokens.
self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Only requests from controlled clients reach the fetch listener.
  // Check EXACT origin and route prefix with slash boundary.
  if (url.origin !== TRUSTED_API_ORIGIN ||
      !url.pathname.startsWith(PRIVATE_API_PREFIX) ||
      request.mode === 'navigate') {
    return; // Do not intercept out-of-scope requests.
  }

  event.respondWith((async () => {
    // Fail closed: no token in worker => do not send request
    // requiring bearer authorization to the API.
    if (!accessToken) {
      return new Response('Authentication required', {
        status: 401,
        headers: { 'Content-Type': 'text/plain; charset=utf-8',
                   'Cache-Control': 'no-store' }
      });
    }

    const headers = new Headers(request.headers);
    headers.set('Authorization', 'Bearer ' + accessToken);

    // New request preserves method/body. Use manual redirect so we do not
    // auto-follow redirects issued by unexpected endpoints/proxies.
    const authorizedRequest = new Request(request, {
      headers,
      credentials: 'omit',  // This API uses bearer only; omit cookies.
      cache: 'no-store',    // Do not store in HTTP cache.
      redirect: 'manual'
    });

    return fetch(authorizedRequest);
  })());
});
```

**Specific limitations of this example:**

- `accessToken` starts as `null`: this enforces blocking until a real OAuth component supplies tokens to the worker. Do not copy this snippet and treat it as a complete login implementation.
- The illustrated API is **same-origin** at `/api/private/`. For cross-origin APIs, configure CORS/credentials explicitly, validate **exact allowed origins**, and never let the worker attach tokens to arbitrary URLs.
- `redirect: 'manual'` requires handling redirects explicitly; never automatically forward token-bearing headers across untrusted redirect chains.
- `cache: 'no-store'` directs the **HTTP cache**; it does not prevent other code from storing responses into **Cache Storage** via the Cache API.
- XSS on a controlled page can still invoke `fetch('/api/private/...')` and read permitted responses. The worker hides direct variable access, **not user-impersonated actions**.
- The worker can lose tokens when the browser terminates its runtime. Handle session re-initialization safely; backends/APIs must reject unauthenticated requests rather than relying on the worker to guard API routes.
- The worker must constrain request shapes, methods, and endpoints per business rules. The snippet demonstrates origin/path filtering only and does not replace server authorization or input validation.

With **DPoP**, the worker can sign per-request proofs using a non-extractable `CryptoKey`. Proofs must bind method/URI, access token (`ath`), timestamp (`iat`), and `jti`/nonce per RFC 9449, and the RS must verify `cnf.jkt`. Never invent custom JWT/DPoP cryptography from this example alone.

## 8. Service Workers and IndexedDB: Persistence vs. Exposure Surface

**IndexedDB** stores structured data accessible from both pages and service workers sharing the same origin. Consequently:

- Storing a refresh token under a key like `refresh-token` in IndexedDB **does not create a secret boundary private to the service worker**. Any privileged same-origin script can open the database and read the record.
- Encrypting tokens before storage helps only if the **decryption key is protected independently** from the origin's JavaScript. If the key also resides in IndexedDB or a decryption API can be freely invoked by malicious scripts, XSS resistance is undermined.
- For non-extractable DPoP keys, distinguish being unable to export private-key bytes from being unable to trigger signing. When an origin is compromised, an attacker can trigger signing or issue API requests.
- IndexedDB transactions must handle quota errors, stale records, multi-tab races, and storage eviction. Tokens in IndexedDB **can linger after logout** if not actively cleared.
- Avoid keeping historical access/refresh tokens, dumping tokens into database debug output, or passing tokens to the worker via unvalidated messages.

**Specifically for PKCE:** if a service worker starts a login transaction and the browser redirects to the OP and back, the worker may terminate mid-flow. Storing `code_verifier` in IndexedDB preserves progress but increases exposure to same-origin JS. A BFF keeping `state`/verifier server-side reduces sensitive browser-side state.

## 9. Cache Storage and Offline-First: Risk of Accidentally Caching Sensitive Responses

**Cache Storage** (`caches.open`, `cache.put`, `caches.match`) excels for static assets such as fonts, CSS, public images, and offline UI shells. Yet **it is not a secure vault** and demands extreme caution with API responses containing personal data or tokens.

Unsafe pattern:

```javascript
// INSECURE for personal/account data:
self.addEventListener('fetch', (event) => {
  event.respondWith((async () => {
    const cache = await caches.open('offline-data');
    const cached = await cache.match(event.request);
    if (cached) return cached;

    const response = await fetch(event.request);
    await cache.put(event.request, response.clone());
    return response;
  })());
});
```

This code tries to cache **every request** intercepted by the worker, including authenticated responses if Cache API conditions pass. User A's data could remain cached when User B uses the device, or same-origin scripts could read cached responses.

**Important:** `Cache-Control: no-store` targets the HTTP cache and **does not automatically stop** JavaScript from explicitly calling `cache.put(...)`. Response cache headers do not replace explicit allow/deny rules inside the service worker.

Safer pattern: cache only public static assets matching exact paths:

```javascript
const STATIC_CACHE = 'public-assets-v1';
const CACHEABLE_PATHS = new Set([
  '/app/assets/app.css',
  '/app/assets/logo.svg',
  '/app/offline.html'
]);

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== 'GET' ||
      url.origin !== self.location.origin ||
      !CACHEABLE_PATHS.has(url.pathname) ||
      request.headers.has('Authorization')) {
    return; // Never cache auth APIs, personal responses, or unlisted URLs.
  }

  event.respondWith((async () => {
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);
    if (cached) return cached;

    const response = await fetch(request);
    if (response.ok && response.type === 'basic') {
      await cache.put(request, response.clone());
    }
    return response;
  })());
});
```

This pattern is educational only. **A production service worker should have a single unified `fetch` router**, combining auth request policy and caching policy so two `respondWith` listeners never race. Assets with variable query strings or versioning require tailored cache-key logic; this example covers only public static files where queries do not alter sensitive content.

The backend should return `Cache-Control: no-store` on sensitive responses and token-issuing endpoints, and the worker must **actively exclude** them from Cache Storage. Never store access/refresh tokens, `Authorization` headers, `Set-Cookie` values, or account JSON snapshots in offline caches.

## 10. Messaging Boundaries: `postMessage` and Confused Deputy

Pages and workers commonly use `navigator.serviceWorker.controller.postMessage(...)` to exchange state. An error-prone handler looks like:

```javascript
// INSECURE: worker leaks the token directly back to the page.
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'GET_ACCESS_TOKEN') {
    event.source.postMessage({ token: accessToken });
  }
});
```

This handler nullifies the benefit of keeping tokens off the page. Same-origin scripts, including injected XSS, can simply request the credential. It is equally dangerous if the worker lets messages specify arbitrary URLs/headers and then attaches bearer tokens to fetch them, turning the worker into a **confused deputy** (performing requests with higher privileges than the caller).

Message API design rules:

1. **No "GET_TOKEN", "GET_REFRESH_TOKEN", or "EXPORT_KEY" commands.** Never return credentials or private keys to the page via messages, URLs, logs, or errors.
2. Accept only a **minimal, strictly schema-validated** command set; validate type, length, payload, and sender client origin boundaries.
3. Verify `event.source`/client ID and client URL per policy; note this only identifies the caller within the origin and **does not create a barrier against same-origin XSS**.
4. If the worker accepts fetch-triggering messages, allow only **specific origins, paths, methods, and business payloads**, never arbitrary target URLs. The Resource Server still validates permissions and inputs.
5. Do not use `BroadcastChannel`, localStorage, Cache Storage, or debug events to broadcast tokens across tabs.
6. Login status surfaced to the UI should be minimal (e.g., "signed in"); avoid exposing claims or tokens to pages that do not need them.

Even when a message handler checks the window origin properly, malicious JavaScript executing **within that valid origin** can still send messages. Pair with **CSP, XSS defenses, and backend authorization**.

## 11. Token Misuse Without Extraction

Consider an app whose worker holds the access token in memory and attaches it to every request under `/api/private/`. An attacker finds an XSS flaw on the dashboard page:

```javascript
// Risk illustration: malicious script can trigger requests
// to which the legitimate service worker attaches the bearer token.
const result = await fetch('/api/private/profile', {
  credentials: 'omit'
});
const profile = await result.json();
// With same-origin XSS, it can read the authorized response.
```

Here, keeping the `accessToken` variable unreadable to XSS **does not stop exploitation of API responses**. Nor does DPoP solve this if the worker signs requests requested by malicious scripts. To limit damage:

- Prevent XSS via contextual encoding/sanitization, CSP, minimal third-party scripts, dependency hygiene, and never inserting untrusted HTML directly into the DOM.
- Design APIs with **least privilege**: narrow scopes, audiences, permissions, and record-level authorization; never treat "came from a logged-in browser" as sufficient.
- Require re-authentication or step-up verification for sensitive operations (e.g., changing payment methods), paired with intent confirmation.
- Use idempotency keys and transaction controls for non-repeatable actions; token proofs do not stop business-level replay.
- Avoid exposing unnecessary sensitive fields in client API responses; control downloads/exports and apply rate limiting.

## 12. Multi-Tab, Refresh Rotation, and Token Lifecycle

A browser may have multiple same-origin tabs simultaneously controlled by one active worker. The worker can also be stopped and restarted; async refresh operations must handle races.

Common scenarios:

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Two tabs detect access token expiry simultaneously | Both refresh with the same old refresh token; AS rotation may flag reuse | Coordinate single-flight refresh while the worker runs and ensure server consistency if needed; do not assume memory locks persist forever |
| Worker terminates while tabs remain open | Memory-only access/refresh tokens are lost | Safe session re-initialization, BFF session, or re-login; never fall back to sending tokens through the DOM |
| New worker version awaits activation | Old and new tabs run differing token policies | Manage versioning, check controller state, transition safely; avoid reckless `skipWaiting()` in auth flows |
| Logout in one tab while others stay open | Other tabs keep sending requests or reading caches | Revoke session/tokens at backend/AS, broadcast minimal logout signal to tabs, clear sensitive caches |
| Refresh token reused | Could indicate a race bug or token theft | AS reuse detection, family invalidation per policy, monitoring, and re-authentication |
| Account switch in the same browser | Stale offline or IndexedDB data from prior account | Avoid caching sensitive data; verify permissions and purge session-bound data on logout |

If a service worker manages tokens, the design must document **what holds the source of truth for the session**, when tokens are revoked, and how all tabs confirm logout. Clearing memory variables in a worker does not revoke stolen access tokens or active server sessions.

## 13. Secure Deployment Configuration for Service Workers

### 13.1. Script Hosting, Scope, and Content Policy

- Serve `sw.js` solely from a trusted origin/infrastructure over HTTPS with the proper JavaScript MIME type; ensure user uploads or arbitrary same-origin scripts can never register as a service worker.
- Restrict `scope` strictly to what is needed. The `Service-Worker-Allowed` header widens scope beyond the worker script's directory; use it only with explicit justification and risk review.
- Apply strict CSP (`script-src`, `worker-src`, `connect-src`, `object-src`, `base-uri`...) and avoid unnecessary inline scripts; CSP reduces injection surfaces without replacing code review.
- Avoid blindly importing external CDN code inside workers. Control dependencies, deployment pipelines, and version updates.
- Plan worker updates/activation carefully and verify requests during controller transitions; never assume one deploy instantaneously replaces workers on every device.
- Namespace caches by purpose and clean up prior versions on activation; never purge data outside application scope.
- Avoid registering a worker on an origin shared by applications of differing trust levels when origin separation is possible. **Origin** is a stronger security boundary than `Path`.

### 13.2. Response Headers for Sensitive APIs

Spring MVC example returning personal data (preventing HTTP caching):

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {
    private final AccountService accountService;

    AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @GetMapping("/api/private/me")
    ResponseEntity<AccountDto> currentAccount() {
        AccountDto dto = accountService.currentAccountForAuthenticatedUser();
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(dto);
    }
}
```

`AccountService`/`AccountDto` here are hypothetical components omitting security-layer authentication and authorization. The example illustrates response caching policy only; the **worker must still explicitly exclude** this endpoint from Cache Storage. Token endpoints, OAuth callbacks, and session endpoints likewise require appropriate logging and caching policies.

### 13.3. Worker HTTP Requests and CORS

Workers **do not bypass the Same-Origin Policy**. If a worker sends a cross-origin request carrying `Authorization`, the browser still enforces CORS; the API must explicitly allow the exact origin, headers, and methods. Never reflect arbitrary `Access-Control-Allow-Origin` values for credentialed requests.

Workers also cannot read `HttpOnly` cookies as variables; the browser attaches cookies per `credentials`/`SameSite` policies. Cookie-authenticated APIs require CSRF tokens/Origin checks; bearer-header APIs require XSS prevention and least privilege. Never mix both authentication modes unintentionally.

## 14. Logout and Responding to Compromised Workers or Tokens

A sound logout flow includes:

1. Revoke or terminate the **server/BFF session**; ask the AS to revoke refresh tokens/grants where applicable. Never treat "clearing browser data" alone as invalidating tokens.
2. Clear in-memory tokens inside active workers; delete any IndexedDB or Cache Storage records used by the app for credentials. Never transmit raw tokens over messages just to "verify deletion."
3. Halt authenticated requests, transition all tabs to logged-out UI, and handle 401/403 responses cleanly.
4. Avoid caching account data offline; if cached, purge controlled cache names/keys and isolate across account switches.
5. Rotate session IDs/refresh tokens per policy on re-login; restore sessions solely through proper OAuth state/PKCE/nonce flows.

**If a malicious service worker is suspected**, treat it as an origin-level code compromise:

- Fix the XSS flaw or `sw.js` supply-chain vector; assess whether attackers still control scripts, CDNs, or asset pipelines.
- Revoke exposed sessions, tokens, and credentials; audit API calls and sensitive data accessed.
- Ship a clean worker/new version, invoke `unregister()`, and clear Cache Storage/IndexedDB systematically if required. Some browsers support `Clear-Site-Data: "storage"` to wipe storage and service workers; because it clears sessions too, test browser support and side effects.
- Do not assume offline users receive the fix immediately before the worker checks for updates. Monitor for stale worker versions continuing activity and prompt users to refresh sessions when necessary.
- Log errors using request IDs and event types; **never log access tokens, refresh tokens, DPoP proofs, private keys, or authentication cookies**.

## 15. Testing Checklist

| Test | Expected Outcome |
| --- | --- |
| Page loads before service worker becomes active/controlling | Protected APIs cannot be called unauthenticated; no fallback leaking tokens to the page |
| Worker terminates and restarts | Lost memory tokens are not reused; re-authentication/recovery proceeds safely |
| Page JS inspects `localStorage`/IndexedDB/Cache Storage | No OAuth tokens found under worker-memory/BFF designs; secrets absent from shared stores |
| Page sends `GET_TOKEN` or arbitrary-URL message | Worker refuses to return tokens and refuses privileged fetches to arbitrary targets |
| Cross-origin script attempts to use worker-attached bearer endpoint | Worker does not attach bearer tokens toward non-allowlisted origins |
| XSS in page invokes legitimate API | Backend still enforces full authorization, scope/audience limits, and sensitive-action protections |
| API returns user data with `no-store` | HTTP cache does not retain it; service worker also skips `cache.put` on sensitive data |
| User A logs out, User B logs in on the same browser | User A's caches/data never appear; User B's permissions verified independently |
| Two tabs refresh simultaneously | No unintended reuse error from unhandled races; refresh follows design policy |
| Old vs. new worker during version rollout | No token attachment under stale policies; controller/scope/update verified |
| Worker script tampered or registered with overly broad scope | Blocked by policy/deployment controls; detectable and remediable |
| API receives validly signed JWT with wrong `aud`/`scope` | RS rejects even when sent via legitimate worker |
| DPoP token copied without private key | RS rejects proof/key mismatch; still verifies `htm`, `htu`, `ath`, `jti`, and nonce |
| Refresh token revoked or rotated | Old token rejected per AS/RS policy |
| Session cookie with cross-site POST missing CSRF | Server rejects operation with no side effect |

Tests must run in a **real browser**, where worker lifecycles, the Fetch API, CORS, Cache API, IndexedDB, and cookie policies interact. Unit testing a URL-filter function alone does not prove end-to-end token safety.

## 16. Common Misconceptions

1. **"A service worker stays alive forever."** False: workers are event-driven and can be terminated anytime, losing memory.
2. **"Passing tokens from the page to the worker via `postMessage` keeps the page from ever seeing them."** False: the token already passed through the page if the page received it first.
3. **"Only the service worker can read IndexedDB."** False: authorized same-origin contexts can read it too.
4. **"Cache Storage automatically obeys `Cache-Control: no-store`."** False: explicit `cache.put` calls require explicit worker policy filtering.
5. **"Because the worker holds the token, XSS cannot use the API."** False: XSS can trigger legitimate requests through the worker and read page responses.
6. **"`HttpOnly` cookies eliminate CSRF."** False: the browser still attaches cookies automatically; CSRF defenses remain required.
7. **"JWT signatures eliminate the need for theft defenses."** False: stolen bearer JWTs remain usable until expiration or revocation.
8. **"DPoP guarantees total safety even when malicious scripts control the origin."** False: scripts can trigger signing/API calls through the legitimate client.
9. **"Scope `/app/` means the worker intercepts only requests sent to `/app/`."** False: scope defines controlled clients; requests from those clients can target other URLs.
10. **"Clearing cache and unregistering the worker finishes logout."** False: server-side sessions and tokens/grants must still be invalidated per policy.

## 17. Key Takeaways

- **Service workers act as intermediaries for controlled clients**, intercepting `fetch` and holding temporary state. They have no DOM/`localStorage`, and browsers can terminate them anytime.
- **Worker memory** limits direct token reads from page scripts, but is neither persistent nor able to stop XSS from triggering authenticated operations.
- **IndexedDB and Cache Storage belong to the origin**, not a worker-only vault. In particular, never cache account responses or tokens merely because an app supports offline mode.
- **BFFs storing OAuth tokens backend-side** with protected session cookies generally shrink browser token exposure; CSRF defenses, XSS prevention, session management, and authorization remain essential.
- Every access token must still be validated for `iss`, `aud`, `exp`, `scope`, and PoP proofs where applicable; refresh tokens need rotation/reuse detection or sender constraints. ID Tokens must never serve as API bearer tokens.
- Security designs must account for **worker lifecycle, multiple tabs, scope, updates, postMessage, CORS, offline caches, logout, and incident response when same-origin scripts are compromised**.

**References:** MDN Web Docs — Service Worker API, ServiceWorkerGlobalScope, Cache API, IndexedDB API, Web Crypto API, Service Worker lifecycle; OAuth 2.0 (RFC 6749); PKCE (RFC 7636); OAuth 2.0 Security Best Current Practice (RFC 9700); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); DPoP (RFC 9449); OAuth 2.0 mTLS (RFC 8705); OpenID Connect Core 1.0; OWASP HTML5 Security Cheat Sheet, Cross-Site Request Forgery Prevention Cheat Sheet, and Session Management Cheat Sheet.
