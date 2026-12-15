# In-Memory Tokens and Limitations Against Malicious Code Running in the Application

## 1. Why Does Where You Store a Token Matter?

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, a token is an authentication credential that can allow its holder to perform actions on behalf of a user. Therefore, how tokens are stored directly affects an attacker's ability to steal or use them.

For applications running in a browser, common options include:

- **Application memory (in-memory):** keeping the token in variables, closures, or data structures that exist only while the application is running.
- **Web Storage:** storing in `localStorage` or `sessionStorage`.
- **IndexedDB:** storing persistent data per origin.
- **Cookies:** managed and automatically sent by the browser according to domain/path/SameSite rules.
- **Backend-for-Frontend (BFF):** the browser holds a session cookie; the backend stores and uses the access token instead of browser-side JavaScript.

No option eliminates all risk. Keeping tokens in memory reduces how long tokens sit in persistent storage and reduces the chance of recovering tokens after a browser restart. However, if malicious code executes within the same application or same origin, it can exercise the application's privileges while the token remains valid.

**Memory-only is a storage-risk mitigation, not a security boundary against XSS.** It must be combined with injection prevention, script controls, token privilege limits, short lifetimes, and proper session design.

## 2. What Is an In-Memory Token?

An in-memory token is a token kept in the application's runtime memory rather than written to persistent storage such as `localStorage`, `sessionStorage`, or `IndexedDB`.

Conceptual example:

```text
application starts
    -> authenticate user
    -> receive access token
    -> keep token in application memory
    -> attach token to API request
    -> clear token when session ends or application context is discarded
```

In a browser application, memory may take the form of:

- A variable in a module or application state.
- A closure holding a reference to the token.
- A session management service in the JavaScript runtime.
- Dedicated memory of a Web Worker, if the application delegates token holding to a worker.

These options differ in how accessible they are from other parts of the application, but **they do not automatically create an isolated trust boundary against all same-origin JavaScript**. Malicious code running with the application's privileges can still invoke legitimate functions, intercept requests, or abuse the UI to act on the user's behalf.

### 2.1. Comparing Memory and Browser Storage Mechanisms

| Storage Location | Survives Reload? | Directly Readable by Same-Origin JavaScript? | Primary Risk |
| --- | --- | --- | --- |
| Variable/closure in memory | Normally no | Accessible if a reference exists or runtime is tampered with | XSS can use the token while the app is running |
| Web Worker memory | No, lost when worker terminates | Cannot read worker heap directly, but can call messages/APIs exposed by worker | Malicious script can abuse worker interfaces or requests |
| localStorage | Yes | Yes | XSS can read and extract the token; data persists long-term |
| sessionStorage | Across reloads within the same tab | Yes | XSS in the tab can read it; typically lost when tab/session ends |
| IndexedDB | Yes | Yes | XSS can query data under origin permissions |
| HttpOnly Cookie | Yes per expiry/session | Not readable via normal JavaScript | Browser sends automatically; requires CSRF controls and cookie config |
| BFF with session cookie | Session managed server-side | HttpOnly cookie not directly readable | Must protect session cookie, CSRF, and backend sessions |

Do not treat `sessionStorage` as memory-only: data still persists across reloads and is stored in the browser's store. Likewise, the absence of a token in `localStorage` does not mean the token cannot be stolen at runtime.

## 3. Lifecycle of an In-Memory Token

A memory-only design must clearly define when tokens are created, used, replaced, and cleared.

### 3.1. On Login

1. The application authenticates the user via the chosen protocol.
2. The issuer returns an access token and optionally a refresh token/session credential per design.
3. The application receives the access token over a TLS-protected channel.
4. The access token is kept in memory and supplied only to components needing to call APIs.
5. Every API request sends the token in the `Authorization` header per profile, such as a Bearer token.

Do not place tokens in URLs, query strings, or fragments unless required by the protocol. URLs can be saved in history, logs, analytics, proxies, or sent via `Referer` depending on browser policy.

### 3.2. On Reload or Opening a New Tab

In-memory tokens are typically lost when the document/runtime is destroyed, such as during a page reload, tab closure, or navigation that unloads the app. This reduces the risk of recovering access tokens from persistent storage after the runtime ends.

In return, the application must have a way to restore the session:

- The user logs in again.
- The application calls a BFF to check the session cookie and retrieve session state.
- The application uses a securely designed refresh mechanism, such as a refresh token in an `HttpOnly` cookie or a re-authentication workflow.

Do not automatically fall back to storing access tokens in `localStorage` just for convenience across reloads without reassessing the risk.

### 3.3. On Token Expiration or Refresh

Access tokens should have lifetimes suited to risk and usage duration. On expiration:

1. Stop using the old access token for new requests.
2. Perform a refresh or re-authentication according to the protocol.
3. Only replace the token in memory after the refresh succeeds.
4. Avoid multiple concurrent requests triggering simultaneous refreshes and causing race conditions.
5. If refresh fails or the session is revoked, clear local auth state and require re-login.

If multiple concurrent requests receive an expiration error, coalesce the refresh into a single shared operation within the application. Other requests wait for the result instead of firing multiple refresh requests.

### 3.4. On Logout

On logout:

- Remove the access token from application state/memory.
- Cancel or invalidate pending timers, callbacks, and refresh tasks.
- Clear related session data from memory.
- Call the session termination/revocation endpoint if supported by the protocol.
- If using session cookies, instruct the server to expire or revoke the session and clear the cookie with matching attributes.

Clearing a JavaScript reference does not guarantee immediate overwriting of token bytes in RAM. The garbage collector and runtime decide when memory is reclaimed; temporary copies may still exist. Therefore, reliable zeroization of token strings cannot be guaranteed in standard JavaScript environments.

## 4. What Can Malicious Code Running in the Application Do?

In a browser, JavaScript running in the same origin typically has permission to interact with data and APIs the application is allowed to use. If an attacker executes a script on the page, such as via XSS or a compromised script dependency, it can:

- Read the token from variables/state if it finds an access path.
- Invoke legitimate application functions to fetch data or perform actions.
- Call APIs using the existing token, even without extracting the token string.
- Monkey-patch or intercept `fetch`, `XMLHttpRequest`, or API wrappers to observe requests/responses.
- Read DOM content the user is authorized to view and exfiltrate it.
- Alter the UI to trick the user into confirming actions.
- Wait for the token to be refreshed and continue abusing the session.

The key point is that **an attacker does not necessarily need to steal the token to abuse the session**. If a malicious script can invoke APIs through the application, it can perform actions with the user's privileges for as long as the malicious code runs.

### 4.1. Why Doesn't Memory-Only Stop XSS?

Suppose the access token resides solely inside a closure:

```text
const api = createApiClient(accessToken);

function loadProfile() {
  return api.get("/profile");
}
```

Another script might not directly read the `accessToken` variable. Yet if it can call `loadProfile`, invoke other actions, or manipulate the DOM, it can still obtain returned data or perform actions under the user's session.

A closure reduces direct access to the token string when well designed, but it does not turn the entire application into a security sandbox against same-origin scripts.

### 4.2. Third-Party Scripts and Compromised Dependencies

An application may load analytics, ads, chat widgets, tag managers, or third-party libraries. Scripts executing directly in the page typically share permissions close to the application's own scripts.

If a dependency is hijacked or publishes a malicious release, it can:

- Observe data passed through its APIs by the application.
- Read the DOM or displayed data.
- Call endpoints using the page's privileges.
- Extract tokens if it has an access path to state or storage.

Never assume a third-party script is harmless merely because it comes from a popular vendor. Limit the number of scripts, load sources, and data access permissions.

## 5. Protection Levels of In-Memory Token Techniques

### 5.1. Module Scope and Closures

Keeping tokens inside a module or closure instead of attaching them to `window` avoids exposing the token via an easily guessable global variable. This reduces the direct access surface.

Limitations:

- Same-origin malicious code can call the module's public API.
- The runtime can be hooked or instrumented.
- Tokens can appear in request interceptors, error objects, or logs if carelessly designed.
- Response data readable by the malicious script can still be exfiltrated.

### 5.2. Web Workers

Tokens can be held inside a worker, letting the worker issue requests on behalf of the page. A worker has its own global scope and cannot access the DOM directly; the worker's heap is separate from the window's heap.

However, a worker is not an absolute boundary against XSS:

- Malicious scripts on the page can post messages to the worker if they know its interface.
- The worker can become a confused deputy if it accepts arbitrary URLs, methods, headers, or bodies.
- If the worker returns sensitive data to the page, malicious code can read that data.
- If the worker exposes overly broad signing or API-calling functions, malicious code can abuse them.

If using a worker, design a narrow API: restrict allowed endpoints, methods, data types, and operations; do not accept arbitrary URLs or arbitrary signing requests. Workers help isolate where the token lives, but they do not stop malicious code from driving the actions the worker permits.

### 5.3. Non-Extractable Keys and Proof-of-Possession

Some designs use cryptographic keys that cannot be exported from Web Crypto to generate proof-of-possession signatures or DPoP proofs instead of sending a plain bearer token.

This can make copying the raw private key difficult. However:

- Malicious code running with application privileges can invoke signing APIs if the application exposes them.
- Non-extractable does not mean unusable.
- DPoP requires verifying proofs, binding tokens to keys, and checking fields such as method, URI, timestamp, and proof identifier per profile.
- Replay protection and key issuance/registration flows must be secured.

Thus, sender-constrained tokens can reduce the risk of a stolen token being used from another device, yet they do not by themselves stop malicious scripts from making requests inside an already compromised session.

## 6. Choosing Storage: Memory, Cookies, or BFF?

### 6.1. Memory-Only Access Tokens

Suitable when an SPA needs to call APIs directly and accepts re-authentication/session recovery on reload via another mechanism.

Advantages:

- The access token is not written to persistent storage readable by JavaScript.
- Reduces the chance of tokens lingering after closing a tab or terminating the runtime.
- Direct access scope can be narrowed via modules/closures or workers.

Limitations:

- Active XSS can still abuse the session while the app is running.
- Reloads/new tabs discard the access token.
- Requires careful design of refresh/session recovery.
- Does not protect the token if it is written to logs, telemetry, or request traces.

### 6.2. HttpOnly Cookies

Cookies have key attributes:

- **HttpOnly:** JavaScript cannot read the cookie via `document.cookie`.
- **Secure:** cookie is sent only over HTTPS connections.
- **SameSite:** controls when cookies are sent in certain cross-site contexts.
- **Path** and **Domain:** restrict where cookies are sent; narrow as needed.
- **Max-Age** or **Expires:** limit lifetime.

`HttpOnly` reduces the ability of scripts to read and extract the cookie value. However, if XSS runs in the application origin, the script can still send same-origin requests and the browser may attach the cookie automatically. `HttpOnly` **reduces cookie theft risk**, but does not prevent malicious code from using the session via requests.

Because browsers send cookies automatically, CSRF must be evaluated. `SameSite` is useful, yet does not fully replace `Origin`/`Referer` checks, CSRF tokens, or measures tailored to the application model.

### 6.3. Backend-for-Frontend (BFF)

With a BFF, the browser holds a session cookie; access tokens and refresh tokens are stored server-side. The browser sends requests to the BFF, and the BFF calls backend APIs using the tokens.

Advantages:

- JavaScript does not need to read access tokens or refresh tokens.
- OAuth/JWT tokens are never exposed directly to browser storage.
- The BFF can centralize refresh, revocation, audience management, and API authorization.

Limitations:

- XSS can still call BFF endpoints and read data the user is permitted to view.
- Session cookies are sent automatically, requiring CSRF defenses.
- The BFF becomes an additional component to secure, scale, and operate safely.
- Requires controls for session fixation, timeouts, logout, and per-endpoint authorization.

### 6.4. Option Comparison Table

| Criterion | Memory-Only Access Token | HttpOnly Session/Token Cookie | BFF |
| --- | --- | --- | --- |
| JavaScript reads token | Possible, depending on where held | Cannot read HttpOnly cookie | No exposure to access token |
| Persistent token in browser | No, if memory-only | Cookie persists per expiry/session | Only session cookie in browser |
| XSS steals token directly | Possible if runtime/state accessible | Hard to read cookie value | Cannot extract access token from browser |
| XSS performs actions | Possible via API client/requests | Possible via same-origin requests | Possible by calling BFF endpoints |
| CSRF | Usually lower with JS-attached bearer headers | Must evaluate because cookies auto-send | Must protect BFF |
| Survives reload | Requires session recovery | Yes per cookie | Yes per session cookie |
| Complexity | Medium | Medium | Higher, requires backend |

No storage choice replaces preventing malicious code execution inside the origin.

## 7. Reducing the Likelihood of Malicious Code Running in the Application

Because memory-only does not stop active malicious code, a critical defense layer is lowering the probability of malicious script execution and limiting script privileges.

### 7.1. Prevent XSS with Context-Appropriate Data Handling

- Escape/encode output appropriately for HTML, attribute, URL, or JavaScript contexts.
- Prefer safe text-updating APIs instead of passing untrusted data into HTML.
- Avoid `eval`, `Function`, inline scripts, and string-executing APIs unless strictly necessary.
- Sanitize HTML if business requirements mandate user-supplied HTML; use a maintained and properly configured sanitizer.
- Input validation is helpful but does not replace output encoding.

### 7.2. Content Security Policy (CSP)

CSP helps restrict script sources and dangerous behaviors. Recommendations:

- Use nonces or hashes for permitted scripts rather than broadly allowlisting inline scripts.
- Avoid `unsafe-eval` unless strictly justified.
- Restrict `script-src` to minimal sources.
- Use `object-src 'none'`, `base-uri 'self'`, and directives suited to the app.
- Deploy in report-only mode to evaluate violations before enforcement.
- Monitor and triage CSP reports; avoid leaking sensitive data in reports.

CSP is an additional defense layer. Misconfigurations, overly broad allowlists, or compromised legitimate scripts can still lead to XSS.

### 7.3. Trusted Types

Trusted Types can help govern passing strings into DOM injection sinks like `innerHTML` in supporting browsers. Trusted Types policies should center on functions producing sanitized content and avoid overly permissive default policies.

Trusted Types mitigate common DOM XSS paths, but do not replace script controls, dependency checks, or context-aware data handling.

### 7.4. Manage Dependencies and Third-Party Scripts

- Minimize third-party scripts and retain only genuinely needed components.
- Pin dependency versions, monitor advisories, and apply patches.
- Use lockfiles and a review process for dependency updates.
- Use Subresource Integrity (SRI) for external static assets when appropriate.
- Control tag managers, analytics, and script publishing permissions.
- Do not pass sensitive data or tokens to third-party SDKs unnecessarily.
- Isolate untrusted content onto a separate origin when architecture permits.

SRI detects assets that fail to match the declared hash; it does not protect against malicious code legitimately published in a version the app already trusts.

### 7.5. Isolate Untrusted Content

If user-controlled or external content must be displayed:

- Prefer rendering as plain text.
- Use a sandboxed `iframe` with minimal permissions if complex HTML display is required.
- Consider hosting content on a separate origin that shares no cookies/sessions with the main app.
- Do not grant both `allow-same-origin` and `allow-scripts` together to an untrusted iframe unless you fully understand the consequences.
- Do not expose wide-privileged bridges/APIs to untrusted content.

## 8. Limiting Privileges and Impact If a Token Is Abused

Assuming a token can be used while the application is running helps design proper limits:

- **Short-lived access tokens:** shrink the window for abuse after exposure, though they do not replace revocation or session controls.
- **Narrow audience:** issue tokens only for required APIs.
- **Minimal scopes:** grant only permissions required for the task.
- **Purpose-separated tokens:** do not reuse one general-purpose token across unrelated APIs/contexts.
- **Refresh token rotation:** detect reuse of old refresh tokens per authorization server policy.
- **Revocation/session termination:** maintain procedures to terminate sessions and revoke credentials upon detecting compromise.
- **Step-up authentication:** require additional authentication for high-risk actions.
- **Rate limiting and anomaly detection:** detect abnormal API behavior per account, session, and device.

Short-lived access tokens reduce the replay window of a stolen token, but if malicious code stays active in the app and can trigger refreshes, it can continue abusing the session. Both refresh/session credentials and the refresh flow must be protected.

## 9. Common Mistakes

### 9.1. Assuming Memory-Only Prevents XSS

Malicious code does not need to read the token; it can call APIs or abuse application functionality.

**How to address:** treat memory-only as a persistence mitigation; focus on preventing malicious scripts and limiting session privileges.

### 9.2. Placing Tokens in Global Variables for Convenience

A global variable is easily accessed by other scripts on the same page and directly exposes the token.

**How to address:** limit the scope of token references; avoid exposing tokens via globals, the DOM, debug interfaces, or unnecessary events.

### 9.3. Writing Tokens to Logs or Telemetry

Tokens can leak via console logs, error reports, analytics, crash reports, request tracing, or support screenshots.

**How to address:** redact the `Authorization` header, never log tokens/refresh tokens, and control telemetry payloads and log access permissions.

### 9.4. Thinking Web Workers Completely Solve XSS

A worker isolates its heap and has no DOM access, yet the page can still send messages and abuse functions exposed by the worker.

**How to address:** design a narrow worker interface, validate messages, and restrict URLs/methods/operations; XSS prevention is still mandatory.

### 9.5. Only Deleting Client-Side Tokens on Logout

Clearing an in-memory token does not revoke copies stolen earlier and does not end the server-side session.

**How to address:** combine local state clearing with server-side revocation/session termination where supported; limit token lifetime and privileges.

### 9.6. Moving Tokens to localStorage to Keep Users Logged In

This increases persistence while also making tokens easily readable by any same-origin script.

**How to address:** consider a BFF or `HttpOnly` session cookies; if browser storage is still used, explicitly accept the threat model and strengthen XSS defenses.

### 9.7. Treating HttpOnly as Protection Against All XSS Impacts

`HttpOnly` stops JavaScript from reading cookie values, yet browsers still send cookies on matching requests. XSS can invoke APIs under the active session.

**How to address:** combine `HttpOnly`/`Secure`/`SameSite` with CSRF protection, CSP, output encoding, and least privilege.

## 10. Selection Model by Threat Model

| Context | Approach to Consider | Remaining Risk |
| --- | --- | --- |
| SPA calling APIs directly, avoiding persistent access token storage | Short-lived access token in memory | Active XSS can still abuse requests |
| App needing session persistence across reloads without JS reading tokens | `HttpOnly` cookie or BFF | CSRF and XSS-driven requests still require controls |
| App with many third-party scripts | Reduce scripts, CSP, SRI, separate origins; consider BFF | Trusted script that becomes compromised can still impact app |
| User content may contain HTML | Plain text rendering, sanitizer, Trusted Types, sandboxed iframe/separate origin | Sanitizer bugs or sandbox misconfigurations still carry risk |
| Need to reduce token reuse from another device | Sender-constrained token/DPoP per profile | Same-app malicious script may still request proof generation |
| High-impact operations | Step-up authentication, server-side confirmation, narrow scopes | XSS can trick users or invoke granted functions |

Do not choose storage based solely on frontend convenience. Identify where attackers could run scripts, what permissions tokens hold, how long sessions last, and how the system revokes credentials.

## 11. Workflow for Implementing Memory-Only Access Tokens

Reference workflow:

1. Define explicitly which APIs the access token applies to and set a short lifetime aligned with risk.
2. Receive tokens over TLS and validate authentication results per protocol.
3. Store the token in private module/state; never attach to `window`, DOM, URLs, or logs.
4. Expose only a narrow API client; do not expose getters returning the raw token to arbitrary components.
5. Attach the token to the `Authorization` header immediately before requests to authorized target APIs.
6. Never forward tokens to domains outside the allowlist.
7. Coalesce concurrent refresh requests; update the new token atomically.
8. If refresh fails, the session expires, or it is revoked, clear state and require re-authentication.
9. On logout, clear state, stop pending tasks, and terminate/revoke the server session if available.
10. Combine CSP, Trusted Types, output encoding, dependency controls, and third-party script controls.
11. Audit logs, telemetry, and error reporting to confirm tokens are never recorded.
12. Test XSS scenarios per threat model: attempt to access state, call the API client, message the worker, and read responses.

### 11.1. Pseudocode for Managing In-Memory Tokens

```text
createSessionManager():
    private accessToken = null
    private refreshInFlight = null
    private sessionActive = false

    function setAccessToken(token):
        require token is valid response data
        accessToken = token
        sessionActive = true

    function authorizedRequest(allowedApi, request):
        require sessionActive
        require request.url belongs to allowedApi

        if accessToken is expired or near expiry:
            await refreshOnce()

        return sendRequest(
            request,
            Authorization = "Bearer " + accessToken
        )

    function refreshOnce():
        if refreshInFlight exists:
            return await refreshInFlight

        refreshInFlight = performConfiguredRefresh()
        try:
            newToken = await refreshInFlight
            accessToken = newToken
        catch error:
            clearSession()
            throw error
        finally:
            refreshInFlight = null

    function clearSession():
        accessToken = null
        sessionActive = false
        cancelPendingSessionWork()

    return only {
        authorizedRequest,
        clearSession
    }
```

This pseudocode illustrates principles, not a complete library. A production implementation must handle network errors, refresh token rotation, multi-tab synchronization, request cancellation, race conditions, token response validation, and session termination. Keeping the token inside a closure reduces direct access, but does not prevent malicious scripts from calling `authorizedRequest` if they can reach the exposed object.

## 12. Security Checklist

- [ ] Clearly defined which tokens stay in memory and which are stored server-side/in cookies.
- [ ] Access tokens are not written to `localStorage`/`IndexedDB` when the goal is memory-only.
- [ ] Tokens do not appear in URLs, the DOM, logs, telemetry, or error reports.
- [ ] Tokens are exposed only via narrow APIs, not placed in easily accessible global state.
- [ ] Requests send tokens only to authorized APIs/domains.
- [ ] Access tokens have minimal lifetime and scope.
- [ ] Refreshes are coalesced to avoid concurrent calls; refresh tokens are protected and rotation is handled.
- [ ] Logout clears local state and terminates/revokes server sessions when supported.
- [ ] XSS is defended against using output encoding, proper sanitizers, and avoiding dangerous DOM injection sinks.
- [ ] CSP defines strict policies without broad script allowlists; Trusted Types are used where appropriate.
- [ ] Dependencies and third-party scripts are minimized, reviewed, version-pinned, and source-controlled.
- [ ] Web Workers (if used) expose narrow messages/APIs and do not act as a confused deputy.
- [ ] `HttpOnly` cookies (if used) have `Secure`, `SameSite`, appropriate `Path`/`Domain`, and CSRF protection.
- [ ] Incident procedures exist for compromised sessions, token revocation, and step-up auth for high-risk actions.
- [ ] Tested scenarios where same-origin malicious code calls APIs even without reading the token.

## 13. Self-Check Questions

**Question 1.** Do in-memory tokens survive page reloads?

**Answer:** Normally no. When the document/runtime is destroyed, in-memory state is lost; the app needs a separate session recovery mechanism.

**Question 2.** Why doesn't memory-only prevent XSS?

**Answer:** Same-origin malicious scripts can abuse APIs or data accessible to the application, even without reading the token string directly.

**Question 3.** Is a Web Worker an absolute sandbox against XSS?

**Answer:** No. A worker isolates its global scope/heap, yet page scripts can still post messages and abuse functions exposed by the worker.

**Question 4.** What does an `HttpOnly` cookie prevent and what does it not prevent?

**Answer:** It prevents normal JavaScript from reading the cookie value; it does not stop XSS from sending same-origin requests to which the browser automatically attaches the cookie.

**Question 5.** Why do cookies require CSRF protection?

**Answer:** Because browsers automatically send cookies in matching contexts; another site can induce the browser to send session-bearing requests if the server fails to verify request origin and intent.

**Question 6.** Does clearing a token variable on logout revoke tokens copied earlier?

**Answer:** No. Server-side revocation/session termination is needed when supported; copied tokens remain usable until expiration or invalidation.

**Question 7.** Does a non-extractable Web Crypto key stop malicious code from using the key?

**Answer:** Not completely. It restricts exporting key material, yet scripts able to call signing APIs can still ask the key to perform operations.

**Question 8.** What layer of defense should memory-only be considered?

**Answer:** A control that reduces persistence and post-runtime token recovery from storage; it must be paired with XSS prevention, script controls, narrow scopes, and short lifetimes.

## 14. References

- [OWASP Cheat Sheet Series — Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): managing session identifiers, session lifecycles, and session protection.
- [OWASP Cheat Sheet Series — HTML5 Security](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser-side storage and HTML5 security considerations.
- [OWASP Cheat Sheet Series — Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS prevention and output encoding.
- [OWASP Cheat Sheet Series — Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): implementing CSP.
- [OWASP Cheat Sheet Series — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting requests using cookies/sessions.
- [W3C — Content Security Policy](https://www.w3.org/TR/CSP3/): Content Security Policy specification.
- [W3C — Trusted Types](https://www.w3.org/TR/trusted-types/): controlling data passed to DOM injection sinks.
- [W3C — Web Cryptography API](https://www.w3.org/TR/WebCryptoAPI/): browser cryptography API and `CryptoKey` management.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and security considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security practices, tokens, and authorization flow protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding access tokens to keys and proof-of-possession.

**Key takeaway:** Keeping access tokens in memory reduces persistence in browser storage, yet does not stop malicious scripts running in the same origin from using the session. Web Workers and closures reduce direct access without creating an absolute boundary. Prevent XSS, minimize third-party scripts, restrict tokens by lifetime/audience/scope, protect refresh/session credentials, and combine with CSRF protection when using cookies.
