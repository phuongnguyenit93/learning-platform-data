# Web Storage and XSS Risks

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we examine the trust model and token lifecycle in OAuth 2.0/OIDC: JWTs, opaque tokens, access tokens, refresh tokens, claims such as `iss`, `aud`, `scope`, expiration, revocation, and theft or replay risks. The **Token storage** topic raises a practical question: **after a client receives tokens, where should credentials be kept to reduce the risk of access by untrusted JavaScript?**

This lesson focuses on **Web Storage** (`localStorage`, `sessionStorage`), the **Cross-Site Scripting (XSS)** threat, and architectural options for protecting tokens in web applications.

After this lesson, you will be able to:

- Distinguish the persistence scope and accessibility of `localStorage`, `sessionStorage`, IndexedDB, JavaScript memory, and cookies.
- Explain why **XSS running in the application's origin** can read access/refresh tokens from Web Storage, regardless of whether tokens are signed JWTs or opaque.
- Distinguish **stealing raw token strings** from **abusing an active logged-in session**; understand the protective limits of `HttpOnly`, `SameSite`, and sender-constraining mechanisms.
- Compare browser-only apps storing tokens in memory against a **Backend for Frontend (BFF)** keeping access/refresh tokens server-side.
- Describe the roles of CSP, Trusted Types, output encoding, HTML sanitization, CSRF protection, OAuth Authorization Code + PKCE, and token rotation.
- Build a checklist, test scenarios, and an incident response procedure when browser tokens are suspected compromised.

## 1. The Core Problem: Bearer Tokens Are Credentials

A **bearer token** operates on the principle that whoever presents a valid token can claim the permissions it represents, unless additional constraints are enforced. For access tokens, the Resource Server validates issuer, audience, expiration, scope, and resource permissions before granting access. For refresh tokens, the Authorization Server checks client/grant/status to issue new access tokens.

Suppose an order-management app stores tokens like this:

```javascript
// Example to illustrate risk, NOT a recommended implementation pattern.
localStorage.setItem("access_token", accessToken);
localStorage.setItem("refresh_token", refreshToken);
```

Any JavaScript executing **with that origin's privileges** and access to the same Web Storage area can use the same APIs to read those two strings. If the application has an XSS flaw, attacker-controlled code can run in the origin, leading to credential theft or requests executed under the active session context.

**Signed JWTs do not protect against copying.** A signature lets the Resource Server detect tampered claims, not prevent someone else from reusing the **exact valid JWT string**. Opaque tokens carry the same risk: unreadable claims do not mean the credential cannot be used.

### Three Questions That Must Stay Separate

| Question | Example | Primary Mechanism |
| --- | --- | --- |
| Is the token **valid**? | Valid JWT signature, matching `iss` and `aud`, unexpired? | JWT verification or opaque introspection, checking claims/status. |
| What **permissions** does the token carry? | `orders:read` or `orders:admin`; access to a specific order? | Scope, tenant/owner/ACL, RBAC/ABAC/ReBAC, API-side policy. |
| Is the token **stored safely** on the client? | Can an XSS script read the refresh token from localStorage? | Storage architecture, limiting JS contact with credentials, XSS/CSRF prevention. |

**Strong token validation does not replace protecting tokens where they are stored.** A properly signed token leaked from the browser can still cause damage within its granted permissions and validity window.

## 2. How Does Web Storage Work?

The **Web Storage API** provides key–value storage in the browser. The two commonly used objects are `window.localStorage` and `window.sessionStorage`. Both are manipulated by the application via JavaScript; thus both are exposed to XSS capable of running in the page context.

| Property | `localStorage` | `sessionStorage` |
| --- | --- | --- |
| Access method | `window.localStorage.getItem(...)` | `window.sessionStorage.getItem(...)` |
| Primary scope | Per origin under browser storage model. | Per origin **and tab/page session context**. |
| After page reload | Usually persists. | Usually persists within the same page session. |
| After closing tab/browser | Usually continues persisting until cleared by app, browser policy, or user. | Usually cleared when the page session ends; browser/tab-restore exceptions exist in detail. |
| Shared across tabs of same origin | Typically shares the same data store. | Typically isolated per tab; tabs opened from another tab may start with a copied snapshot in some cases. |
| Readable by same-origin JavaScript? | **Yes.** | **Yes**, in authorized page contexts. |
| `HttpOnly` cookie flag? | **Not applicable.** | **Not applicable.** |
| Risk under XSS | Reads/modifies stored data, including older valid tokens. | Reads/modifies tokens of the XSS-compromised tab/session. |

Storage details can vary with private browsing, partitioning, anti-tracking policies, and browser implementations. However, **for a threat model where XSS runs inside the application itself, the decisive point remains: Web Storage is a JavaScript-callable API**.

### 2.1. Why Does "Same-Origin" Not Stop XSS?

The **Same-Origin Policy** prevents a page at `https://evil.example` from freely reading `localStorage` of `https://app.example.com`. This is a useful boundary between origins.

However, XSS is when malicious code **executes inside the application's own origin**—for example, when untrusted data is rendered as HTML/script. At that point, the injected code can hold the same Web Storage read permissions as legitimate application code. **Same-Origin Policy does not automatically distinguish "developer-written script" from "XSS-injected script."**

For instance, the following operations do not require a JWT private key:

```javascript
// Demonstrates Web Storage read access for code running in the same origin.
const tokenA = window.localStorage.getItem("access_token");
const tokenB = window.sessionStorage.getItem("access_token");

// Never log, transmit, or process these tokens in production apps like this.
```

If bearer credentials live there, simply **accessing the token string** is already a compromise. No JWT decryption, signature forgery, or user password is needed to replay a valid bearer access token against an API with the matching audience.

### 2.2. IndexedDB, Cache Storage, and "Encrypted" Data

IndexedDB can store structured data, large objects, and long-lived data. It is **not a secret vault isolated from same-origin JavaScript**. XSS code in the application can call allowed IndexedDB APIs just like application code.

Moving tokens into a cache, an IndexedDB object store, or renaming a key from `access_token` to an obscure string **does not eliminate** the risk. Service Worker storage and Cache Storage also do not create an absolute security boundary against same-origin malicious code.

Consider encrypting a token before storing it:

```text
encrypted_token = Encrypt(token, key)

localStorage:
  encrypted_token = ...
  encryption_key  = ...
```

If **the decryption key is also accessible from the same JavaScript environment**, XSS can access the key or invoke whatever decryption capability the app holds. With Web Crypto and a **non-extractable CryptoKey**, an attacker might not export raw key bytes, yet active code can still **call encrypt/decrypt operations or issue requests** if the app permits. Therefore, encrypting `localStorage` with a key living in the same origin **is not a complete XSS solution**.

## 3. How Can XSS Steal Tokens?

**Cross-Site Scripting (XSS)** occurs when an application lets untrusted content be interpreted by the browser as executable code/script in the application context. Common forms:

- **Stored XSS:** user-supplied content is stored in the database and later rendered to users as executable script, such as in product descriptions or comments.
- **Reflected XSS:** request data is reflected back into HTML/JavaScript without context-appropriate handling.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into a *dangerous sink* like `innerHTML` in a way that creates executable content.
- **Supply-chain/third-party script compromise:** libraries/analytics/CDN scripts granted execution in the page can access the same APIs as first-party app scripts; this is a same-context malicious code vector even without traditional script injection bugs.

### 3.1. Typical Event Sequence

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant W as Web App / Browser
    participant S as Web Storage
    participant X as XSS Script
    participant API as Resource Server
    U->>W: Log in via OAuth/OIDC
    W->>S: Save bearer token in localStorage
    U->>W: Open page with untrusted content
    W->>X: Render bug allows XSS code to run
    X->>S: Read token in same origin
    S-->>X: Bearer token string
    Note over X: Risk of credential copying/abuse
    X->>API: Can issue requests within current permission context
    API->>API: Must still verify token and permissions
```

This diagram illustrates the **risk mechanism**, not an exfiltration endpoint or exploit payload.

**Two consequences to distinguish:**

1. **Token exfiltration:** the attacker obtains the raw access/refresh token **string** and can attempt to use it outside the application whenever bearer/key and policy conditions allow.
2. **Session riding / in-origin actions:** even without extracting a token, an XSS script can execute requests permitted to the current app/session; if responses are readable by JavaScript, user data can be abused further.

Protecting tokens from being read by JavaScript helps **reduce raw token theft**, though it cannot by itself eliminate all harm from active XSS running in the browser.

### 3.2. Error-Prone DOM Pattern

```javascript
// UNSAFE if textFromUser is untrusted:
const container = document.querySelector("#order-note");
container.innerHTML = textFromUser;
```

When content is **plain text**, insert it into a text node:

```javascript
const container = document.querySelector("#order-note");
container.textContent = textFromUser;
```

If the product truly must display user-authored HTML, use a **trusted, up-to-date HTML sanitizer** with a strict tag/attribute allowlist and proper context handling. Simple `<script>` string stripping cannot substitute for this; XSS has many syntaxes, contexts, and execution paths.

**Output encoding must match context**: HTML text, HTML attributes, URLs, JavaScript strings, and CSS each have distinct rules. Prefer framework/template auto-escaping by default and avoid raw HTML string concatenation.

## 4. JWTs, Opaque, Access, and Refresh Tokens in Web Storage

Storage risk depends first on **how the token can be used as a credential**, not whether its payload is human-readable.

| Token | What If JS/XSS Obtains the String? | Notes |
| --- | --- | --- |
| **JWT access token (JWS)** | Can be replayed during its validity window within its audience/scope/permissions. | Signature does not prevent copying; payload is typically Base64url-readable. |
| **Opaque access token** | Can be used as a bearer token even if the attacker cannot parse its contents. | AS/RS verifies via introspection or equivalent contract. |
| **Refresh token** | May allow requesting new access tokens at the AS if constraints permit. | Risk of prolonged session access; needs strict storage and rotation/sender-constraining. |
| **OIDC ID Token** | Can expose user/session info; abuse risk depends on recipient and profile. | Not a Resource Server access token; client must validate per OIDC. |
| **DPoP-bound access token** | Copying the token string alone may not suffice when the RS requires key proof. | Active XSS can still call requests/sign using capabilities available in the app. |

Storing refresh tokens in `localStorage` is especially risky because they can **sustain the ability to mint new access tokens** if an attacker can use them. **Refresh token rotation** limits each token version and can detect reuse, yet **cannot guarantee stopping the first use of a newly stolen token**. Rotation alone without XSS prevention and storage protection is insufficient.

Do not assume a token without dots or JSON structure is "safe to store"; an opaque bearer token can be even more sensitive than plain metadata strings.

## 5. Comparing Token Storage Locations in Web Applications

| Option | Can Page JS Read Raw Token? | After Reload | Strengths | Limitations/Risks |
| --- | --- | --- | --- | --- |
| `localStorage` | **Yes.** | Usually persists. | Easy to implement, multi-tab access. | Same-origin XSS can read long-lived credentials; no `HttpOnly`. |
| `sessionStorage` | **Yes.** | Usually persists within tab. | Partially bounds tab scope and lifetime. | XSS in the tab can still read it; not an XSS shield. |
| IndexedDB | **Yes**, when same-origin code is allowed. | Usually persists. | Flexible structure, handles large data. | Creates no secret boundary against XSS. |
| **JavaScript memory** | Appropriately scoped JS code can still access/use during session. | Usually lost on full reload. | Reduces lifetime and risk of reading stale credentials from persistent storage. | Active XSS can still interfere; harder to persist across reloads/tabs. |
| **Cookie containing token**, `HttpOnly` | JS cannot directly read the `HttpOnly` cookie value. | Depends on `Max-Age`/`Expires`. | Reduces direct JS reading of the token. | Cookie auto-sent per browser rules; needs CSRF defenses, server design; XSS can still send requests. |
| **BFF + server-side token store** | **No need to send access/refresh tokens to page JavaScript.** | Session can persist per policy. | Token boundary on backend; supports controlled refresh/revocation/logging. | Must protect session cookie, prevent CSRF/XSS, manage server token vault. |

**"In-memory storage" does not mean "XSS is neutralized."** An attacker with script execution can invoke code holding the token, hook fetch/APIs, or issue requests while the user remains signed in. Memory reduces credential *persistence*, **not isolation from malicious code in the same runtime**.

### 5.1. Do Web Workers and Service Workers Help?

Some architectures keep tokens in a Web Worker to limit **direct** access from DOM scripts. When carefully implemented, this can narrow the token exposure interface, though it is not an absolute XSS defense:

- Malicious code in the page can post messages to the worker or abuse APIs the worker exposes to request actions.
- If the worker returns raw tokens to the page or exposes overly broad message endpoints, isolation benefits disappear.
- Worker lifetime, error handling, and access from other scripts must be evaluated under the specific execution model.
- A Service Worker can intercept requests within its scope and has a special lifecycle; **never treat it as an unbreachable secret vault**.

Therefore, a worker can serve as **one exposure-reduction layer** in a well-modeled architecture, whereas a **BFF keeping tokens server-side** remains strongly worth considering for web applications with sensitive privileges.

## 6. The BFF Pattern: Browser Holds Session, Server Holds Tokens

A **Backend for Frontend (BFF)** is a backend directly serving the web application. Instead of letting JavaScript receive access/refresh tokens and store them in Web Storage, the BFF:

1. Runs the appropriate OAuth/OIDC flow with the Authorization Server, such as Authorization Code flow as a confidential client, checking `state`/OIDC `nonce` where applicable.
2. Stores **access tokens, refresh tokens, and grant details** in a protected server-side vault.
3. Issues a random **session cookie**, containing no raw access/refresh tokens, to the browser.
4. Receives browser requests with the session cookie; validates session and checks CSRF/policies before calling Resource Servers.
5. Attaches the access token to **server-to-server** requests to the right-audience API; handles refresh/rotation on the backend as needed.
6. Returns only data the browser/user is authorized to receive; **never includes access/refresh tokens in responses to JavaScript**.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF
    participant AS as Authorization Server
    participant V as Server Token Vault
    participant API as Orders API
    U->>B: GET /login
    B-->>U: Redirect to AS + state/PKCE
    U->>AS: Login and consent per flow
    AS-->>U: Redirect callback with authorization code
    U->>B: GET /callback?code=...&state=...
    B->>B: Verify state and PKCE binding
    B->>AS: Token request, exchange code server-side
    AS-->>B: AT + RT if grant permits
    B->>V: Store AT/RT and grant metadata
    B-->>U: Set-Cookie session id (HttpOnly)
    U->>B: GET /bff/orders + session cookie
    B->>B: Validate session and policy
    B->>V: Retrieve valid access token
    B->>API: Authorization: Bearer AT (server-to-server)
    API->>API: Verify iss/aud/scope/object permission
    API-->>B: Authorized data
    B-->>U: Permission-scoped JSON without AT/RT
```

**Key benefit:** frontend XSS cannot simply call `localStorage.getItem("refresh_token")` to grab the server-side refresh token because the browser **never holds that string**.

**Key limitation:** XSS can still send requests to the BFF using the active session and read responses allowed to same-origin pages. A BFF reduces **credential exfiltration** risk, rather than **replacing XSS prevention or API authorization**.

### 6.1. Illustrative BFF Cookie

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: text/html; charset=UTF-8
```

Attributes to understand:

| Attribute | Effect | Considerations |
| --- | --- | --- |
| `HttpOnly` | Prevents `document.cookie`/page JS from directly reading the cookie value. | Browser still attaches cookie on matching requests; XSS can use session to call APIs. |
| `Secure` | Sends cookie only over secure channels per browser rules. | Requires proper end-to-end HTTPS. |
| `SameSite=Lax` | Reduces cookie sending on many cross-site requests; often balances UX and security. | Does not block all CSRF; OAuth/redirect flows and same-site relationships need review. |
| `SameSite=Strict` | Restricts cookie sending in more cross-site cases. | May affect navigation/login UX; must test real flows. |
| `Path=/` | Cookie applies to root and matching paths. | `Path` is not a security boundary separating apps on the same origin. |
| `__Host-` prefix | Supporting browsers require `Secure`, `Path=/`, and **no `Domain`**. | Helps scope cookie to host, avoiding unintended wide domain configs. |
| `Max-Age`/`Expires` | Controls browser cookie lifetime. | Should not exceed session policy; server still needs real expiry/revocation. |

`SameSite` describes a **site** relationship, not strictly **origin**. A compromised subdomain can be *same-site* with the application under certain conditions. Thus `SameSite` alone cannot protect every state-changing request.

### 6.2. Java Pseudocode for a BFF

```java
// Pseudocode: class/method names illustrate responsibility boundaries only.
OrderList readOrders(HttpRequest request) {
    // Cookie holds only a random session id; tokens reside in server-side vault.
    Session session = sessionStore.requireValid(
        request.cookie("__Host-session")
    );

    requireAllowedUserSession(session);
    ServerSideTokens tokens = tokenVault.forSession(session.id());
    AccessToken access = refreshIfNeededOnServer(tokens);

    // Never return the access token to the browser.
    return ordersApiClient.getAuthorizedOrders(
        access, session.userReference()
    );
}

void updateOrder(HttpRequest request, UpdateCommand command) {
    Session session = sessionStore.requireValid(
        request.cookie("__Host-session")
    );
    requireValidCsrfDefense(request, session);
    requireAllowedOriginPolicy(request);
    requireBusinessPermission(session, command.orderId());

    AccessToken access = refreshIfNeededOnServer(
        tokenVault.forSession(session.id())
    );
    ordersApiClient.updateAuthorizedOrder(access, command);
}
```

**This is not production code**: a real implementation must handle session fixation, session ID rotation on login/privilege change, timeouts/revocation, token vault protection, controlled retries, transactional refresh token rotation, and re-checking permissions at the Resource Server.

A frontend can call the BFF:

```javascript
// Neither read nor embed bearer tokens in JavaScript.
const response = await fetch("/bff/orders", {
  method: "GET",
  credentials: "same-origin"
});
if (!response.ok) {
  throw new Error("Request failed");
}
const orders = await response.json();
```

The client does not hold `Authorization: Bearer <token>`. The BFF returns only resources the session is permitted to access, without returning tokens, credentials, or unnecessary sensitive claims.

## 7. Cookies Help Prevent Token Reading, Yet Require CSRF and XSS Defenses

**An `HttpOnly` cookie is not a complete solution for XSS.** Even if XSS code cannot directly read the cookie value, the browser can attach the cookie automatically when malicious code calls same-origin endpoints. If an endpoint modifies data, an attacker can issue requests within the user's session.

Additionally, **CSRF (Cross-Site Request Forgery)** occurs when an external page tricks the browser into sending a cookie-bearing request to the target site. These two issues are related yet distinct:

| Mechanism | What Does the Attacker Need? | Defensive Point |
| --- | --- | --- |
| **XSS** | Ability to execute scripts in the application origin. | Output encoding, safe DOM handling, CSP/Trusted Types, dependency review, shielding tokens from JS. |
| **CSRF** | Ability to make the browser send cross-site requests with matching cookies; does not need to read cookies. | Anti-CSRF tokens, `Origin`/`Referer` checks where appropriate, `SameSite`, disallow GET side effects. |
| **Token exfiltration from Web Storage** | Script execution in the same origin or access to stored data. | Avoid long-lived bearer credentials in JS-accessible storage; BFF/memory and XSS defenses. |

### 7.1. CSRF Prevention Principles for BFFs

1. **Never use GET for state-changing actions.** Links or images from external sites can trigger GET requests in many contexts.
2. For sensitive POST/PUT/PATCH/DELETE calls, use **CSRF tokens** or equivalent framework-supported CSRF mechanisms, bound to the session and verified server-side.
3. Validate **`Origin`** (or `Referer` when warranted) on protected endpoints; explicitly handle missing headers and proxies per clear policy.
4. Choose `SameSite` aligned with OAuth flows and UX; do not rely solely on SameSite due to same-site vs. cross-site distinctions.
5. For genuinely required credentialed cross-origin AJAX calls, configure a **specific CORS allowlist**; never broaden credential sharing arbitrarily.
6. Enforce per-request authorization at both the BFF and API; a valid session does not mean permission to modify arbitrary objects.

**Anti-CSRF tokens do not stop same-origin XSS.** XSS code can read/manipulate data accessible to the legitimate app, including CSRF tokens present in the DOM; thus **both XSS and CSRF must be mitigated**.

### 7.2. Is a Cookie Holding a Token Directly a BFF?

**No.** Storing an access token directly in an `HttpOnly` cookie differs from storing only a **session reference** in the cookie while keeping access/refresh tokens on the server. Both reduce the risk of JavaScript reading token values via `document.cookie`, yet:

- Token-bearing cookies are auto-sent by the browser to endpoints matching domain/path; CSRF, cookie scope, logging, and credential forwarding must be controlled.
- With a BFF, the browser holds only a session identifier while tokens are managed/rotated/revoked server-side and forwarded only to right-audience APIs.
- Session identifiers are still **sensitive credentials**. If a cookie/session is stolen via another channel, the backend must be able to invalidate and monitor it.

Never label every `HttpOnly` system "immune to XSS"; **token custody strategy, request boundaries, and authorization** determine real protection.

## 8. If a Browser-Only OAuth Client Is Unavoidable

Not every application has a BFF. An SPA acting as a **public client** can use the **Authorization Code flow with PKCE** to request access tokens directly per AS policy.

**PKCE** protects the authorization code against certain interception/injection attacks during the authorization flow; it **does not make `localStorage` a safe token store** and does not prevent XSS from using access tokens after issuance.

### Risk-Reduction Principles

- Prefer **short-lived access tokens with narrow audiences/scopes**; avoid requesting admin privileges or multiple APIs in one token by default.
- Consider **keeping access tokens in memory** and obtaining new ones via appropriate authorization mechanisms when needed; weigh reload/tab trade-offs or choose a BFF if persistent sessions are needed.
- Avoid issuing **refresh tokens to the browser** when architecture does not truly require it. If the AS allows refresh tokens for public clients, enforce OAuth Security Best Current Practice protections such as **refresh token rotation or sender-constraining** per profile.
- When refresh token rotation is enabled, the client must replace the token after every successful refresh and **never reuse a consumed token**; serialize concurrent refreshes with single-flight to reduce accidental reuse.
- Never store tokens in URL fragments/queries, console logs, analytics, crash reports, HTML attributes, Redux devtools/state snapshots, or uncontrolled cross-tab storage.
- When syncing session state across tabs, send **session/state signals** rather than broadcasting raw tokens via `BroadcastChannel` or `postMessage`.
- When using `postMessage` for OAuth popups/iframes or workers, verify **target origin, event origin, source, and message schema**; never send tokens to `*` arbitrarily.
- Audit OIDC `state`, `nonce`, and client validation rules per profile; never use an ID Token instead of an API access token.

### Caution with Refresh Tokens in SPAs

Suppose an SPA holds `R0` in `localStorage`. XSS can steal `R0`; if the attacker uses it first, they receive `R1`. When the legitimate client later presents `R0`, the AS may detect **reuse** and revoke the family, yet before that moment the attacker may already have minted a new access token. Rotation is a **damage-limiting and detection mechanism**, not a replacement for XSS prevention or refresh token protection.

If a public client has **DPoP**-bound tokens with a non-extractable private key, copying the token string alone may not suffice to replay it elsewhere. However, active XSS can call APIs/sign proofs through the app's capabilities, so **sender-constraining does not make an XSS-compromised browser environment completely safe**.

## 9. Multi-Layered XSS Defense

No single HTTP header, sanitizer, or storage mechanism covers all cases. Combine the following layers per your threat model:

| Defense Layer | Technical Action | Limitations |
| --- | --- | --- |
| **Context-aware escaping** | Use safe text rendering, template auto-escaping; avoid raw HTML. | Must match HTML/attribute/URL/JS/CSS context. |
| **Sanitization when HTML is needed** | Use reputable, updated HTML sanitizer libraries with strict allowlists. | Misconfiguration or library bugs can still cause XSS. |
| **Reduce dangerous sinks** | Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `eval` on untrusted data. | Some apps still need special sinks; inputs must be controlled. |
| **Content Security Policy (CSP)** | Use script nonces/hashes; restrict script sources and embedding behavior. | CSP is defense-in-depth, not a replacement for output encoding. |
| **Trusted Types** | Enforce passing data into DOM injection sinks via controlled policies in supported browsers. | Browser support and app policies vary; does not replace sanitizers. |
| **Control third-party scripts** | Minimize third-party code, pin/audit dependencies, use SRI where suitable. | Third-party scripts in the origin still wield broad privileges. |
| **Keep tokens out of JS** | Use BFF/server-side token stores when appropriate. | XSS can still send requests through the active session. |
| **Token constraints** | Short TTLs, minimal audience/scope, refresh rotation, revocation. | Limits blast radius; does not prevent XSS execution itself. |
| **Observability and response** | CSP reporting, log redaction, anomaly alerts. | Must filter carefully to avoid data leaks or false alarms. |

### 9.1. Illustrative CSP

A response may include:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<unique-per-response>'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

`<unique-per-response>` is a **placeholder** that must be generated server-side with high-entropy randomness **fresh for every response**, never as a static string. This example must be tailored to script/style sources and app compatibility; many projects deploy `Content-Security-Policy-Report-Only` first before enforcing.

CSP can restrict many execution and data-exfiltration paths, yet **is not proof that tokens in `localStorage` are safe**. A valid script compromised in the supply chain, or application logic permitting dangerous behavior, can still abuse same-origin privileges.

### 9.2. Trusted Types and DOM Safety

In supporting browsers, the CSP directive:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

helps restrict passing raw strings into relevant DOM sinks. Applications must design controlled policies and route HTML through a trusted sanitizer when needed.

**Do not write a Trusted Types policy that "permits every string"** just to silence compatibility errors, as that defeats most of its protective value. Context-aware encoding/sanitization and dependency control remain necessary.

### 9.3. CORS Does Not Stop Same-Origin XSS

CORS governs certain browser **cross-origin response-reading** behaviors. It does not stop JavaScript already running inside the **application's own origin** from reading that origin's Web Storage. `SameSite` cookies also cannot separate legitimate scripts from same-origin XSS scripts. Therefore, never cite CORS or SameSite to justify storing long-lived refresh tokens in `localStorage`.

## 10. Limiting Damage If a Token Leaks

Assume an access token is copied. Authorization Server and Resource Server design can bound the impact:

- **Trusted issuer:** `iss` must match the authorized AS; APIs must not trust tokens self-signed with an attacker's key.
- **Explicit audience:** `aud=api://orders` is accepted only by the Orders API, preventing reuse at the Billing API.
- **Minimal scope:** `orders:read` does not grant `orders:write` or `orders:admin`; the AS restricts scopes on issuance.
- **Object-level authorization:** APIs always check tenant/owner/ACL; read scope does not grant access to every order.
- **Short access token TTL:** shrinks the window during which a leaked token works, though it cannot block use inside that window.
- **Refresh rotation/sender-constraining:** reduces refresh token replay at the token endpoint; requires proper state and reuse handling.
- **mTLS/DPoP:** limits reuse of copied access tokens when the receiver verifies proof of key possession; still requires checking issuer/audience/scope.
- **Revocation and session controls:** revoke refresh token/family to stop new issuances; consider state/denylist/introspection or short TTLs for already-issued access tokens.

### Example: Same Token Leak, Different Consequences

| Leaked Token | System Protections | Expected Consequence |
| --- | --- | --- |
| Access token `aud=api://orders`, `scope=orders:read`, 2 minutes left. | API validates claims and object policy. | Risk of reading **authorized orders** during validity window; cannot self-approve/delete or call Billing. |
| Access token `scope=orders:admin`, long TTL, API lacks tenant checks. | Weak controls. | Potentially severe API-wide impact, including cross-tenant exposure if policy fails. |
| Active SPA refresh token, no rotation/binding, very long TTL. | Stored in `localStorage`, AS lacks protections. | Risk of minting new access tokens repeatedly for a long time. |
| Refresh token with rotation and family reuse detection. | AS tracks consumed tokens and revokes on reuse. | Can cap continued access once reuse is detected, though **does not guarantee stopping the first use**. |
| DPoP-bound access token copied without the private key. | RS requires valid per-request proof. | Copying the token string alone may be insufficient off-device; active XSS remains a risk. |

## 11. Lifecycle, Logout, and Suspected XSS Response

### 11.1. At Login / Token Issuance

- Use OAuth Authorization Code + PKCE for public browser clients when appropriate; for BFFs, use server-side flows and registered client authentication.
- Validate `state` and `nonce`/OIDC ID Tokens per protocol; never confuse ID Tokens with API access tokens.
- The AS enforces `aud`, scope, lifetime, and client/subject binding; never grant refresh tokens merely because a client requests them.
- Decide token storage **before building the UI**; do not add `localStorage` later just to avoid losing sessions on reload.

### 11.2. While the Session Is Active

- Never let access/refresh tokens leak into URLs, browser history, error stacks, analytics events, proxy network logs, or crash reporters.
- Refresh token rotation requires **atomic** state updates at the AS and safe storage updates on the client/BFF; handle concurrent refreshes and lost responses.
- BFFs must protect the server token vault, session timeouts, CSRF, and object policies; never return tokens in API responses to the browser.
- Monitor signals such as `invalid_grant`, refresh reuse, wrong audience/issuer, and unusual `401/403` spikes without logging raw tokens.

### 11.3. Logout and Suspected Compromised Tokens

**Clearing `localStorage` is not enough to revoke copied tokens.** On user logout or signs of XSS/credential leakage:

1. Remediate the XSS source, disable offending content/third-party scripts, and determine the affected time window.
2. Delete client credentials **and** revoke the refresh token/family or session at the AS via the appropriate mechanism (e.g., OAuth Token Revocation RFC 7009).
3. With a BFF, destroy the **server-side session**, revoke or invalidate associated tokens per policy, and clear the session cookie (`Max-Age=0` or matching expiry scope).
4. Evaluate active access tokens: self-contained JWTs may still be accepted by RSs until `exp` without extra state; consider denylists, dynamic policies, or revocation/introspection mechanisms.
5. Audit access logs by correlation ID, client/user reference, resource, and timestamp **without pulling raw credentials into logs**.
6. Notify/re-authenticate users based on incident severity and organizational procedures; rotate secrets/keys upon compromise evidence, yet **do not assume rotating a client secret revokes all existing tokens**.

**Caution:** even after an application wipes Web Storage on logout, an attacker holding a valid copied bearer token can continue using it until expiration or explicit invalidation. Response must include **the AS and Resource Server**, not just the UI.

## 12. Scenarios for Choosing a Storage Architecture

Assume a system with `sales-portal` (web frontend), Orders API, and an Authorization Server.

| Context | Option to Consider | Why |
| --- | --- | --- |
| Internal portal with backend, needing refresh tokens and sensitive admin actions. | **BFF + `HttpOnly` session cookie + server-side token vault**. | Significantly reduces JS contact with access/refresh tokens and centralizes server-side refresh/revocation. |
| Low-sensitivity read-only SPA with no backend. | Authorization Code + PKCE, short-lived tokens in memory, narrow scopes; assess re-login UX. | Reduces token persistence while still requiring XSS defenses while active. |
| Mobile/native app. | Platform secure storage and suitable OAuth client, with rotation/sender-constraining where supported. | Web Storage is not native app storage; risks differ from browsers. |
| SPA needing long/offline sessions without a BFF. | Dedicated threat model for public-client refresh tokens; rotation/sender-constraining, storage bounds, race handling. | No browser-only solution completely removes XSS and token-theft risk. |
| Third-party analytics/scripts running portal-wide. | Minimize script privileges and load scope, enforce CSP, SRI where suitable; avoid JS-accessible tokens. | A compromised script executes with full page privileges. |

Never choose an option purely for "fewer lines of code." Compare **token privileges, leak impact, session duration, backend operational capacity, XSS/CSRF threat models, and UX needs**. For high-privilege tokens or long-lived refresh tokens, a stronger storage boundary than Web Storage is usually needed.

### Common Misconceptions to Correct

| Misconception | Reality |
| --- | --- |
| "Signed JWTs are safe to store in localStorage." | Signing does not encrypt or prevent token copying. |
| "`sessionStorage` stops XSS because tokens live in one tab." | XSS in that tab can still read the token. |
| "Opaque tokens can't be decoded so they're less risky." | Opaque bearer tokens still work as credentials. |
| "Encrypting tokens with a key in `localStorage` is enough." | XSS can grab the key or invoke the app's decryption path. |
| "`HttpOnly` stops all XSS behavior." | It prevents JS from reading cookies directly, yet XSS can still issue session requests. |
| "`SameSite` replaces CSRF tokens." | It mitigates some CSRF cases but does not cover all cases/same-site attackers. |
| "CORS stops XSS scripts from reading localStorage." | Same-origin XSS is not blocked by CORS from reading same-origin data. |
| "PKCE protects tokens after storage." | PKCE protects the authorization code exchange, not JS-accessible bearer tokens post-issuance. |
| "DPoP prevents all XSS." | DPoP can block copied tokens lacking the key, but active XSS can abuse signing/request capabilities. |
| "Logging out via `localStorage.clear()` revokes tokens." | Copied tokens may remain valid; AS/session revocation and RS policies are required. |

## 13. Security Testing Scenarios

Test the cases below using **synthetic tokens or test environments**; never send production bearer tokens into external analysis tools or logs:

| Test | Expected Result |
| --- | --- |
| App stores access token in `localStorage` and renders untrusted input via `innerHTML`. | Review/test flags XSS risk and JS-readable token; replace sink and storage architecture. |
| Token moved to `sessionStorage` while DOM XSS remains. | Still assessed as **at risk of in-tab token theft**, not treated as fixed. |
| Validly signed JWT access token copied to another client. | RS still checks `iss`, `aud`, scope, expiration, and policy; if bearer, replay risk exists. |
| Opaque access token copied. | Not treated as safe merely due to unreadable payload; RS checks introspection and permissions. |
| Using BFF: browser inspects `localStorage`, `sessionStorage`, and API responses. | No raw access/refresh tokens emitted by BFF to JS. |
| BFF session cookie configuration. | Proper `HttpOnly`, `Secure`, `SameSite`/`Path`; contains no AT/RT; server-side session has expiry/revocation. |
| JavaScript calls `document.cookie` on BFF page. | Cannot read `HttpOnly` cookie value; still test XSS session abuse via requests. |
| Cross-site site sends state-changing POST to BFF. | Blocked without valid CSRF proof/Origin policy; do not rely solely on auto-attached cookies. |
| User enters HTML/JS in order name. | UI renders safely per context without script execution; sanitizer applied where rich text is allowed. |
| CSP encounters inline script lacking valid nonce/hash. | Script blocked per active enforcement policy; reports/logs contain no sensitive data. |
| Browser lacks Trusted Types support. | App remains safe via encoding/sanitization and remaining layers; does not depend on a single browser. |
| Refresh token rotation during concurrent SPA/BFF refreshes. | Does not mint multiple active tokens in a family; handles single-flight, reuse, and races per policy. |
| Logout after token has been copied. | AS/session revocation handled; verify old access token expiry or blocking per required revocation SLA. |
| System logs requests/errors/analytics. | No raw bearer tokens, session cookies, refresh tokens, codes, secrets, DPoP proofs, or sensitive JWT payloads exposed. |
| Orders access token sent to Billing API. | Billing rejects wrong audience despite valid signature; prevents token substitution. |

### Self-Check Questions

**Question 1.** Why does `sessionStorage` have a shorter lifetime than `localStorage` yet still fail to stop in-tab XSS?

**Question 2.** Can a JWT signed by the AS private key be stolen via Web Storage? Why doesn't the signature stop copying?

**Question 3.** What is the core difference between an `HttpOnly` cookie holding a bearer token and a BFF using a cookie holding a session ID?

**Question 4.** Why can't a BFF guarantee application safety if XSS still runs in the browser?

**Question 5.** Why should CSP, Trusted Types, and output encoding be used together rather than picking just one?

**Question 6.** What are the benefits and limits of storing tokens in memory?

**Question 7.** Which part of the flow does OAuth Authorization Code + PKCE protect? Does it prevent XSS from reading a refresh token from localStorage?

**Question 8.** When a refresh token in `localStorage` is copied, does rotation guarantee the attacker cannot use it the first time?

**Question 9.** Why are `SameSite=Lax` and CORS insufficient to eliminate all CSRF/XSS risks?

**Question 10.** If a user logs out and clears `localStorage`, why might an API still accept the old access token?

**Answer hints:**

1. Both are same-origin JavaScript APIs; XSS inside the tab can call `sessionStorage.getItem(...)`.
2. Yes. Signatures prevent tampering with claims, not copying and replaying the intact bearer token.
3. With a BFF, access/refresh tokens **stay on the server** and the browser holds only a session reference; a bearer-token cookie still transmits the token on browser requests.
4. XSS can issue requests through the session and read responses accessible to page JS, even without extracting server-side tokens.
5. Output encoding/sanitization stops XSS at the source while CSP/Trusted Types reduce exploitation vectors; each layer has limits and browser differences.
6. Memory reduces persistence across reloads and exposure of stale tokens, but active XSS can abuse/hook runtime and users may lose sessions on reload.
7. PKCE protects the code exchange flow; it does not turn localStorage into an XSS-proof secret vault.
8. No. Rotation aids reuse detection and can revoke the family, yet the first use of a stolen token remains a risk.
9. SameSite/CORS operate on different site/origin boundaries and do not block same-origin scripts; CSRF also needs request/state controls.
10. Self-contained JWT access tokens may still be unexpired and lack revocation state at the RS; client-side deletion does not invalidate external copies.

## 14. Implementation Checklist

- [ ] Identify which tokens are truly needed in the browser; avoid issuing refresh tokens without a clear need and appropriate protections.
- [ ] Do not pick `localStorage`, `sessionStorage`, or IndexedDB as credential stores merely for coding convenience; evaluate XSS and persistence windows.
- [ ] For sensitive web apps with backends, consider a **BFF** storing AT/RT **server-side**, with the browser holding only a session reference.
- [ ] When using cookies, enforce `Secure`, `HttpOnly`, `SameSite`, host/path scoping, session expiry, and proper server-side revocation.
- [ ] Establish CSRF protection for state-changing requests; never rely solely on `SameSite`, CORS, or `HttpOnly`.
- [ ] Use context-aware output encoding, `textContent` for text, and sanitizers for controlled HTML; avoid dangerous DOM sinks.
- [ ] Deploy effective CSP with nonces/hashes and limit third-party scripts; consider Trusted Types in supporting browsers.
- [ ] Audit dependencies/CDN/analytics and restrict scripts capable of accessing the application runtime.
- [ ] For browser-only SPAs, apply Authorization Code + PKCE, short-lived tokens, narrow scopes/audiences, and evaluate memory-only storage.
- [ ] If a public client receives refresh tokens, use rotation or sender-constraining per policy and RFC 9700; handle retries/races.
- [ ] Do not treat DPoP/mTLS, Web Workers, or Web Crypto encryption as substitutes for XSS prevention.
- [ ] Restrict `iss`, `aud`, `scope`, `exp`, and tenant/object permissions; prevent cross-API token substitution.
- [ ] Never allow raw tokens/refresh tokens in URLs, logs, tracing, analytics, error reporting, the DOM, or cross-tab messages.
- [ ] Design logout/incident response covering client cleanup, AS/session revocation, assessment of unexpired access tokens, and protected auditing.
- [ ] Test XSS, CSRF, token loss on reload, storage leaks, refresh rotation, cross-tenant authorization, and rejection of wrong-audience tokens.

## Foundational References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, clients, and authorization grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer credential semantics, risks, and access token usage.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting the authorization code flow.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection requirements, replay detection, rotation/sender-constraining, and OAuth risk mitigation.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens upon logout or suspected credential exposure.
- **RFC 8705 / RFC 9449:** mTLS and DPoP to restrict reuse of copied tokens.
- **RFC 7519 / RFC 9068:** JWT and JWT access token profile, validating issuer/audience/scope/expiry.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** output encoding, DOM XSS, sanitization, and layered XSS defenses.
- **OWASP HTML5 Security Cheat Sheet:** risks of storing sensitive information in Web Storage.
- **OWASP CSRF Prevention Cheat Sheet:** CSRF defenses in cookie/session-based applications.
- **IETF Browser-Based Apps (OAuth 2.0 for Browser-Based Applications, architectural guidance as applicable):** evaluating BFF, token-mediating backends, and browser-only clients; verify the revision adopted by your organization.

**Remember:** **Web Storage is convenient yet readable by JavaScript**, so same-origin XSS can steal bearer tokens stored there. `sessionStorage` only narrows scope/lifetime slightly and does not stop XSS. **A BFF holding access/refresh tokens server-side with an `HttpOnly` session cookie** reduces raw token exposure, yet still requires **XSS prevention, CSRF defense, authorization, and session management**. Protect tokens from issuance through storage, API calls, refresh/revocation, and incident response.
