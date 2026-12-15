# XSS Stealing Tokens

## 1. Why Is XSS Dangerous for Token-Based Systems?

**Cross-Site Scripting (XSS)** is a vulnerability that allows attacker-controlled data to be interpreted by the browser as **JavaScript or other active code** within the security context of a legitimate website. Once malicious code executes inside the application's *origin*, the browser grants it many of the same privileges as the application's own JavaScript: reading data accessible to JavaScript in that origin, sending requests to APIs, manipulating the UI, and observing certain responses.

In the **token security fundamentals** model, this is a major threat because access tokens and refresh tokens are high-value authentication credentials:

- **Access tokens** represent authority to call Resource Servers (APIs), typically bounded by lifetime, `audience`, and `scope`.
- **Refresh tokens** allow clients to request new access tokens; if compromised, impact can outlast a single access token's lifetime.
- **ID tokens** are authentication proofs for the client in OpenID Connect (OIDC); they are not access tokens and should never be accepted by APIs as access tokens.
- **JWTs vs. opaque tokens** differ only in representation and verification mechanics. Both can be abused if an attacker obtains a still-valid **bearer token**.

**Core issue:** A valid JWT signature, `iss`, `aud`, `exp`, and `scope` do not prove *the current token holder* is the party to whom the token was issued. A bearer token copy extracted via XSS can be replayed to APIs throughout its validity window. Even when the app keeps JavaScript from reading tokens directly, XSS can still **perform actions on the user's behalf within the active session**. Both risks must be distinguished when designing defenses.

> **Lesson scope:** Treat XSS as a client-side entry point inside the authentication, authorization, and OAuth 2.0/OIDC ecosystem; trace token paths from the Authorization Server to clients, Resource Servers, and storage, then select corresponding preventive and response controls.

## 2. Trust Model and Points XSS Can Exploit

| Component | Data / Secrets Held | Boundary to Protect |
| --- | --- | --- |
| **Authorization Server (AS)** / OpenID Provider | Issues authorization codes, access tokens, refresh tokens, and ID tokens per flow | Issue tokens only to valid clients and flows; protect token endpoints, codes, and login sessions |
| **Web Application (OAuth client)** | Login state; may hold tokens in browser or backend session | Prevent untrusted data from becoming executable code; minimize credentials accessible to JavaScript |
| **Resource Server (API)** | Receives access tokens and enforces access decisions | Validate tokens, `iss`, `aud`, lifetime, `scope`, and sender constraints if applicable |
| **Browser** | Cookies, Web Storage, JavaScript memory, requests/responses | Same-origin controls, `HttpOnly`, and CSP assist isolation, yet do not fix XSS bugs themselves |
| **Untrusted Data Sources** | Comments, display names, API results, URL parameters, third-party content | Must be handled per *output context* before entering HTML, DOM, URLs, or scripts |

Suppose an SPA signs in via OAuth Authorization Code + PKCE, receives an access token, and stores it in `localStorage`. The app renders a server-returned comment using `innerHTML` without sanitization. If the comment contains executable markup, the browser executes it in the SPA's origin; that script can access origin storage and exfiltrate a copy of the token.

```mermaid
sequenceDiagram
    actor V as User
    participant WEB as Web app / Browser
    participant AS as Authorization Server
    participant API as Resource Server
    actor A as Attacker
    V->>WEB: Open app and sign in
    WEB->>AS: Authorization Code + PKCE
    AS-->>WEB: Access token (bearer)
    Note over WEB: SPA stores token where JavaScript can read it
    A->>API: Submit payload containing untrusted content
    API-->>WEB: Return data when user views page
    Note over WEB: App inserts data into unsafe DOM sink
    WEB->>WEB: XSS code executes in app origin
    Note over WEB: XSS script can read token or call APIs in session
    A->>API: Replay copied bearer token if exfiltrated
    API-->>A: May return data while token remains valid
```

**Diagram note:** Submitting malicious data to an API illustrates just one stored-XSS source; reflected or DOM-based XSS can originate from URL paths, query parameters, or other inputs. Whether a token can be exfiltrated also depends on storage location, network rules, CSP, and other controls. Even without exfiltrating tokens externally, XSS can cause damage within the active session.

## 3. Three Common Forms of XSS

| Type | Root Cause | Example in Authenticated Apps |
| --- | --- | --- |
| **Stored XSS** | Malicious data is persisted and later rendered to others without proper escaping/sanitization | Posts, comments, product names, or profiles injected directly into HTML |
| **Reflected XSS** | Request input is echoed immediately into the response as executable content | Error or search pages concatenating URL parameters into HTML |
| **DOM-based XSS** | Client-side JavaScript passes untrusted data into a dangerous DOM sink | Reading `location.hash` / `searchParams` and assigning to `innerHTML` |

All three can lead to session compromise. The common denominator is not where data is stored, but **untrusted data reaching an executable context**.

*Sinks* requiring particular scrutiny include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`, strings passed into event handlers, unescaped template libraries, and dynamically compiled HTML. Beyond HTML text, **HTML attributes, URLs, CSS, and JavaScript contexts each require context-specific escaping rules**. Plain HTML escaping cannot be applied blindly across all contexts.

## 4. How Tokens Leak and the Role of Storage Locations

| Credential Storage | Directly Readable by Same-Origin JS? | Impact Under XSS | Design Notes |
| --- | --- | --- | --- |
| `localStorage` | **Yes** | XSS can read the token; data persists after closing tabs until cleared or evicted by browser policy | Convenient for SPAs, yet increases exposure when storing bearer tokens |
| `sessionStorage` | **Yes**, within that tab/session context | XSS in the same tab can read the token; narrower lifetime than `localStorage` | Not an anti-XSS control |
| **JS variables / SPA memory** | Implementation-dependent; closures lack a generic read API | XSS can still make API calls, inspect requests/responses, or manipulate app flows | Reduces persistent storage duration, yet shares the same execution origin as page scripts |
| `IndexedDB` and JS web stores | Generally **yes** if script has origin access | Token-bearing records can be queried | Not a secret vault against XSS |
| Cookie **without** `HttpOnly` | **Yes** for cookies without matching restrictive scope | Readable via browser cookie APIs | Avoid placing sensitive tokens in JS-readable cookies unless strictly justified |
| Cookie **with `HttpOnly`** | **No** via `document.cookie` / standard JS APIs | XSS cannot read cookie value directly, yet can send authenticated requests in-session | Pair with `Secure`, `SameSite`, CSRF protection, step-up auth for sensitive actions, and XSS fixes |
| **Backend-for-Frontend (BFF)** holding tokens server-side | **No**, if backend never returns tokens to JS | XSS can invoke BFF endpoints via the browser session, yet cannot extract server-only access/refresh tokens | Reduces off-browser bearer token theft; XSS prevention remains mandatory |

### 4.1. Why `HttpOnly` Helps Yet Is Not Enough

A session cookie header can be configured as:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a **configuration example**, not a real session value. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute, mitigating certain cookie-scoping risks; `HttpOnly` prevents JavaScript from reading the value. `SameSite` helps mitigate certain cross-site CSRF scenarios.

However, if the site has XSS, malicious code runs **inside the legitimate origin**. When it calls same-origin endpoints, the browser attaches the session cookie automatically per policy. Therefore:

- `HttpOnly` **reduces the risk of copying credentials** for external reuse.
- `HttpOnly` **does not block actions within the open session**, such as reading data via APIs or triggering user-permitted operations.
- `SameSite` and CSRF defenses do not replace fixing XSS; same-origin scripts can generally access session state used by legitimate app JavaScript.
- If a backend exposes an endpoint returning access tokens to JavaScript based on an `HttpOnly` refresh cookie, XSS can call that endpoint and **read the access token in the response**. Evaluate **the entire token path**, not only where refresh tokens sit.

### 4.2. Access Tokens and Refresh Tokens Face Different Impacts

When an **access token** is copied, an attacker can use it until expiry or revocation. Short TTLs and minimal `audience`/`scope` shrink the abuse window and scope; they do not stop the first unauthorized call.

When a **refresh token** leaks, an attacker can attempt to prolong access by requesting fresh access tokens. **Refresh token rotation**, *reuse detection*, sender binding, and revoking token families limit damage and aid detection. Still, rotation cannot guarantee stopping an attacker holding a copy from using it before the legitimate client does; handle races and reuse events server-side.

If a token is a **JWT**, signatures and claims do not encrypt the payload or prevent extraction. If a token is **opaque**, the attacker need not parse it—an API accepting the copied bearer string is enough.

## 5. Practical Example: From Unsafe DOM Sink to Remediation

Suppose a search page displays the user's query string. This snippet is **unsafe** because URL-controlled input becomes HTML:

```javascript
const params = new URLSearchParams(window.location.search);
const keyword = params.get("q") ?? "";

// WRONG: keyword from URL is interpreted as HTML.
document.querySelector("#search-label").innerHTML = keyword;
```

The hazard is not `URLSearchParams` itself, but assigning untrusted input to an **HTML sink**. When plain text display suffices:

```javascript
const params = new URLSearchParams(window.location.search);
const keyword = params.get("q") ?? "";

// RIGHT: rendered as text; browser never interprets it as HTML.
document.querySelector("#search-label").textContent = keyword;
```

Similarly, in frameworks like React, normal bindings `<span>{keyword}</span>` escape text, whereas passing untrusted input to `dangerouslySetInnerHTML` reintroduces risk. Other template engines and frameworks offer analogous safe and unsafe APIs.

When a feature **genuinely requires rich text** (e.g., comments allowing limited formatting tags), use a maintained HTML sanitizer such as DOMPurify with a tight allowlist:

```javascript
import DOMPurify from "dompurify";

const userHtml = receiveUntrustedRichText();
const safeHtml = DOMPurify.sanitize(userHtml, {
  ALLOWED_TAGS: ["b", "strong", "i", "em", "p", "br", "ul", "li"],
  ALLOWED_ATTR: [],
});

document.querySelector("#comment").innerHTML = safeHtml;
```

This illustrative snippet assumes `receiveUntrustedRichText()` is an application-provided function and DOMPurify is properly installed and kept up to date. Richer markup (links, images, custom attributes) requires reviewing every tag/attribute, URL schemes, sanitizer options, and library interactions. **Never hand-roll an HTML sanitizer with regexes.**

## 6. Architectural Choices That Reduce Token Theft

### 6.1. SPA Holding Tokens in the Browser

When an SPA directly receives and sends access tokens to Resource Servers, storing tokens in `localStorage` or JS-readable locations lets XSS copy them. Moving tokens to `sessionStorage` or in-memory variables alters **persistence duration** and reduces some exposure, yet is not a complete XSS defense.

Browser clients are **public clients** and cannot keep a real `client_secret` confidential inside JavaScript. OAuth **Authorization Code + PKCE** is essential to mitigate authorization code theft in appropriate flows, yet **PKCE does not stop malicious JavaScript executing inside the app post-login**.

### 6.2. Backend-for-Frontend (BFF) Keeping Tokens Server-Side

For web applications with a backend, having a BFF run the OAuth flow and keep access/refresh tokens server-side while issuing the browser an **`HttpOnly` session cookie** is often preferable:

```mermaid
flowchart LR
    U[Browser] -->|HttpOnly session cookie| BFF[Application BFF]
    BFF -->|Server-stored access token| API[Resource Server]
    BFF <-->|OAuth / OIDC| AS[Authorization Server]
    API -->|Authorized data| BFF
    BFF -->|Application response| U
```

In this architecture:

1. The browser holds only a session-identifier cookie; JavaScript receives neither access tokens nor refresh tokens.
2. The BFF stores tokens server-side, identifies users from sessions, enforces permissions, and proxies API requests.
3. Downstream APIs still validate access tokens for `issuer`, `audience`, lifetime, and `scope`.
4. State-changing operations require CSRF protection, server-side authorization, rate limiting, and re-authentication where appropriate.

**Limitation to recognize:** XSS on the page can still call BFF endpoints using the browser-attached session cookie. A BFF mitigates **stealing tokens for external reuse**, yet cannot replace XSS prevention or API-layer authorization.

### 6.3. Sender-Constrained Tokens: DPoP and mTLS

**DPoP (RFC 9449)** binds access tokens to a cryptographic key. Clients send signed proofs per request, and APIs check key binding, `htm`, `htu`, `ath`, timestamps/nonce, and `jti` anti-replay. If an attacker copies only the token **without access to the key**, using it from another device is prevented.

However, when XSS executes **inside the client itself**, malicious scripts can abuse the app's signing functions or send requests even if private keys are marked **non-extractable**. Thus DPoP curbs external token portability without stopping all in-session XSS abuse. **mTLS-bound tokens (RFC 8705)** require client certificates and fit server-to-server setups better; they likewise do not stop scripts executing inside the browser UI.

## 7. Layered Defenses Against XSS

### 7.1. Prevent Untrusted Data from Becoming Executable Code

- **Context-aware output encoding:** Default to text rendering; distinguish HTML text, attributes, JavaScript, URLs, and CSS. Avoid string-concatenating user input into JavaScript code.
- **Use safe DOM APIs:** Prefer `textContent`, `createElement`, `append`, and auto-escaping bindings; audit `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and framework escape hatches.
- **Sanitize when HTML rendering is mandatory:** Use well-maintained libraries with tight allowlists, controlling URL schemes, embedded elements, and event attributes. Input validation aids data hygiene, yet **never replaces output encoding**.
- **Govern third-party content:** Libraries, widgets, tag managers, ads, or same-origin embeds share the app's execution environment. Trim unnecessary scripts, patch dependencies, and audit data flows.

### 7.2. Browser Policies That Limit Damage

**Content Security Policy (CSP)** restricts allowed script sources, blocks many inline scripts, and constrains outbound exfiltration channels. Strict CSPs typically use unpredictable per-response nonces or hashes for scripts, tighten `script-src`, set `object-src 'none'` and `base-uri 'none'`, and scope `connect-src` to actual requirements; avoid leaning on `'unsafe-inline'` as a security control.

**Trusted Types**, on supporting browsers, force dangerous DOM sinks to accept only typed objects produced by audited policies (e.g., `require-trusted-types-for 'script'`). This supplements code reviews and safe DOM APIs; deploy according to browser support and library compatibility.

Supporting layers include `HttpOnly`/`Secure`/`SameSite` cookies, HTTPS, proper CORS rules, upload/content controls, and minimizing script-execution surfaces. **CORS does not stop same-origin XSS from calling permitted APIs**, and CSP does not make passing unsanitized input into `innerHTML` safe.

### 7.3. Minimize Token Privileges and Lifetimes

- Issue access tokens with exact Resource Server `aud`, minimal `scope`, and appropriately short lifetimes.
- Verify signatures/allowed algorithms, `iss`, `aud`, `exp`, `nbf` (if present), `scope`, and key bindings at Resource Servers.
- Keep refresh tokens in the safest storage your architecture allows; apply rotation/reuse detection or sender constraints appropriate to client type and OAuth policy.
- Support token/session revocation, token-family invalidation upon compromise, and forced re-authentication when needed.
- Never expose bearer tokens in URLs, logs, analytics, error reports, `Referer`, or widely readable traces.

**No single control keeps a page safe once XSS exists.** Combine fixing XSS at the source, reducing token extractability, and limiting unauthorized action impact.

## 8. Detection and Response When XSS Token Theft Is Suspected

Exploitation can finish in seconds before an access token expires. Prepare revocation and investigation procedures in advance.

| Signal | Cautious Interpretation |
| --- | --- |
| CSP reports or Trusted Types violations on authenticated pages | May indicate injection attempts, or compatibility issues / false positives |
| Sudden API call spikes or unusual usage patterns | Worth investigating; never prove XSS solely from an unfamiliar IP or user-agent |
| Reuse of an already-rotated refresh token | Strong reuse signal; check for theft vs. client retries/races |
| Valid token used from anomalous context | Potential replay; correlate issuance time, `aud`, client, and telemetry |
| Unexpected HTML/script markup in input fields or content stores | Indicates an XSS source to patch and check who viewed it |

**Recommended response workflow:**

1. **Contain:** identify affected pages, components, data sources, and exposure window; quarantine malicious content or vulnerable routes as needed.
2. **Fix root cause:** fix DOM sinks/output encoding, sanitize if HTML is mandatory, patch dependencies, and tighten CSP/Trusted Types.
3. **Restrict threatened access:** invalidate sessions, revoke refresh tokens or token families, and revoke access tokens where supported; rely on short lifetimes if JWT access tokens cannot be revoked immediately.
4. **Investigate and notify:** determine which sessions may have rendered malicious content, audit executed API calls, force re-authentication, and notify per incident procedures.
5. **Regression test and monitor:** re-test XSS vectors, API usage patterns, revocation lag, and post-fix alerts.

Investigation logs may include request IDs, session events, token types, or safely anonymized identifiers; **never log raw access tokens, refresh tokens, or session cookies**. Rotating system-wide JWT signing keys is not a default step for every XSS incident: perform it only when evidence or risk implicates signing keys and after assessing system impact.

## 9. Applied Scenarios

**Scenario A — SPA stores access token in `localStorage`:** An unsanitized comment renders via `innerHTML`. Once XSS runs, stored tokens risk extraction and external reuse. **Fix:** patch the rendering flaw, revisit token storage design, constrain `aud`/`scope`/TTL, and prepare revocation on suspected exposure.

**Scenario B — `HttpOnly` session cookie:** XSS cannot read the cookie directly, yet still calls `/api/profile` inside the open session. **Fix:** keep `HttpOnly` to curb credential extraction while patching XSS, enforcing server authorization, and hardening sensitive operations. Switching to cookies alone does not solve XSS.

**Scenario C — Refresh token in `HttpOnly` cookie, access token returned to JS:** XSS calls the session-refresh endpoint and reads the access token from the JSON response. **Fix:** trace the full token lifecycle; consider a BFF keeping both access and refresh tokens server-side while giving the browser only a session cookie.

**Scenario D — SPA uses DPoP with non-extractable private key:** XSS cannot export the private key directly, yet can drive the app to sign and send requests while the page stays open. **Fix:** recognize the limits of sender-constrained tokens, patch XSS, and enforce API authorization and anomaly checks.

### Design and Testing Checklist

- [ ] All user-supplied or third-party data is encoded appropriately for its output context.
- [ ] Untrusted data never enters HTML/JavaScript sinks raw; mandatory HTML rendering uses a tested sanitizer.
- [ ] Stored, reflected, and DOM-based XSS tests cover critical login and content flows.
- [ ] CSP restricts scripts; Trusted Types are enabled where supported and compatible.
- [ ] Exact creation, transit, storage, and destruction locations are mapped for access, refresh, and ID tokens.
- [ ] Risks of JS-readable tokens in Web Storage, IndexedDB, or memory variables are evaluated.
- [ ] Sensitive session cookies set `HttpOnly`, `Secure`, and appropriate `SameSite`; cookie-authenticated endpoints enforce CSRF protection.
- [ ] Resource Servers verify issuer, audience, lifetime, permissions, and sender constraints where present.
- [ ] Token/session revocation, refresh-token reuse handling, and XSS incident response procedures exist.
- [ ] Logs/traces contain zero token secrets; XSS and anomalous token alerts are monitored.

## 10. Key Takeaways

XSS breaks the assumption that all code executing inside a web app is developer-controlled. Whenever tokens sit where JavaScript can read them, XSS turns a rendering bug into **bearer token theft** and **replay**. Keeping credentials in `HttpOnly` cookies or server backends reduces off-browser token copying, yet XSS can still **abuse the active session**.

To protect the token lifecycle from OAuth 2.0/OIDC through APIs, combine **root-cause XSS prevention, minimizing JS-accessible tokens, storage/revocation controls, least-privilege scopes, sender-constrained tokens where needed, and incident monitoring**. PKCE, `HttpOnly`, CSP, and DPoP each serve specific roles; none replaces eliminating XSS.

### References

- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding, HTML sanitization, safe sinks.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html) — Web Storage risks and web app security.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — OAuth security guidance, refresh tokens, and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
