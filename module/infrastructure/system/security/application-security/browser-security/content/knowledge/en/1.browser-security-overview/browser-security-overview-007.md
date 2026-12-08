# Limitations of Browser Security

> **Chapter:** The Big Picture  
> **Scope:** Application Security — Browser Security

Modern browsers have many built-in protections: **Same-Origin Policy (SOP)**, **CORS**, cookie attributes, iframe sandboxing, **Content Security Policy (CSP)**, **Trusted Types**, security headers, and process isolation mechanisms. However, these mechanisms protect only **specific defined boundaries**. They cannot by themselves guarantee that an API enforces authorization properly, that returned data is safe to disclose, that the application's own JavaScript is safe, or that users cannot be deceived.

Understanding the limitations of browser security helps us place defenses in the right layer when handling **XSS, CSRF, clickjacking**, and risks arising from origins, cookies, and third-party content.

## 1. After This Lesson, What Should You Be Able to Distinguish?

- The browser can control **how web content interacts with other content**; the server must control **who may do what with data**.
- **Cross-origin** differs from **cross-site**; SOP, CORS, and SameSite solve different problems.
- A request whose response JavaScript is blocked from reading may still have been **sent to the server**.
- **CSP, Trusted Types, HttpOnly, SameSite, and `frame-ancestors`** are risk-mitigation layers with bounded scope, not proof that an application is vulnerability-free.
- Protections must be verified by observing actual behavior across the **browser, network, and API**, rather than looking solely at the UI or the presence of security headers.

## 2. Trust Boundaries: What Does the Browser Manage vs. the Server?

The browser is the client-side execution environment. It can enforce policies on documents, scripts, the DOM, cookies, page framing, and resource read access across origins. However, **users control their devices and the requests originating from them**: they can modify JavaScript, open DevTools, call APIs directly with `curl`, write custom clients, or disable JavaScript.

```mermaid
flowchart LR
    A["Web page and JavaScript"] -->|"HTTP request"| C["API / Server"]
    B["curl / custom client"] -->|"HTTP request"| C
    D["Browser: SOP, CORS, CSP, cookies, iframes"] -.->|"Enforces policies on browser content"| A
    E["Server: authN, authZ, input validation"] -.->|"Decides if request is valid"| C
    C --> F["Data and business operations"]
```

Example: an application hides the **Delete account** button when `currentUser.role !== "admin"`. Hiding the button only alters the UI. If the `DELETE /api/users/42` API does not check permissions on the server, a user can still call the endpoint directly. **The server must verify identity, per-resource permissions, and operation validity on every request.**

A server-side check flow can be described as follows (pseudocode):

```text
DELETE /api/users/{id}
  → authenticate session / access token
  → verify caller has permission to delete user {id}
  → check business constraints
  → apply change or return 403/404
```

**Key takeaway:** **no browser-side security header replaces this authorization check.**

## 3. Origin Is Not Synonymous With Site

An **origin** is defined by the triple `scheme + host + port`. Two URLs are same-origin only when all three components match; protocol default ports are resolved to their standard values.

| URL compared to `https://app.example.com` | Same origin? | Why? |
| --- | --- | --- |
| `https://app.example.com/profile` | Yes | Same protocol, host, port |
| `https://api.example.com` | No | Different host |
| `http://app.example.com` | No | Different scheme |
| `https://app.example.com:8443` | No | Different port |

The concept of **site** is typically based on scheme and *registrable domain* (e.g., `example.com`). Thus `https://app.example.com` and `https://blog.example.com` are **cross-origin** yet normally **same-site**. This matters especially for `SameSite` cookies: another subdomain can be a same-site request source even though it remains cross-origin.

Do not use "same domain," "same site," and "same origin" interchangeably. Each policy relies on a different boundary.

## 4. SOP and CORS: Protecting Response Reads, Not an API Firewall

**Same-Origin Policy** restricts a script at origin A from reading data belonging to origin B, such as the DOM of a cross-origin iframe or responses from unauthorized requests. **CORS** is a mechanism for the server to declare which origins are allowed to read certain cross-origin responses from browser JavaScript.

For example, a page at `https://shop.example` calls:

```js
fetch("https://api.example.test/orders", {
  credentials: "include"
});
```

If the API does not return matching CORS headers, JavaScript typically **cannot read the response**. Yet that does not prove the API never received the request. For requests qualifying as *simple requests*, the browser may send the request and only afterward prevent JavaScript from accessing the result. For many non-simple requests, the browser checks an **`OPTIONS` preflight** before sending the actual request; outcomes depend on request type and response policy.

| Mechanism | What does it actually do? | What does it not guarantee? |
| --- | --- | --- |
| SOP | Isolates DOM/data read access across origins per browser rules | Does not authenticate API callers; does not block all cross-origin requests |
| CORS | Allows or denies **browser JavaScript from reading** cross-origin responses | Not an API authorization mechanism; does not constrain `curl`, other backends, mobile apps |
| CORS preflight | Browser checks permission to issue certain cross-origin requests before the main request | Does not replace authentication, authorization, or CSRF defense |

The server may return `Access-Control-Allow-Origin: https://app.example` and `Access-Control-Allow-Credentials: true` when intentionally letting that origin read credentialed responses. However, the allowed origins list is **not** a list of users authorized to access data. Furthermore, `Access-Control-Allow-Origin: *` does not allow JavaScript to read credentialed responses. If the `Access-Control-Allow-Origin` response varies per request, consider `Vary: Origin` so caches do not mix policies.

**Common mistake:** “The API configured CORS only for the frontend, so nobody can call the API from elsewhere.” In reality, any HTTP client can send requests to a network-reachable endpoint; **the server must still verify sessions/tokens and permissions on every resource**.

## 5. The Browser Cannot Protect Secrets and Business Rules Placed in the Frontend

JavaScript code, configuration JSON, publicly published source maps, and data residing in the DOM or browser memory can all be viewed or altered by the user. Therefore:

- Never put **API secrets, private keys, or service passwords** into frontend bundles or environment variables compiled into the frontend.
- Never trust prices, discounts, `userId`, `role`, payment status, or `isAdmin` flags merely because they were sent by a legitimate UI.
- Never treat hiding menus, disabling buttons, blocking client routes, or JavaScript form validation as data protection controls.
- For requests reading/modifying data, the server must check **object-level authorization**: is user A allowed to read user B's order?

Example server-side check (pseudocode):

```js
if (!request.user) return response.sendStatus(401);
const order = await orders.findById(request.params.orderId);
if (!order || order.ownerId !== request.user.id) {
  return response.sendStatus(404); // Or 403 per API policy
}
return response.json(order);
```

The frontend can only improve user experience; **access control is a server decision**.

## 6. XSS: The Same Origin Can Harbor Malicious Code

SOP protects one origin from another, yet does not inherently distinguish **legitimate scripts** from **malicious scripts running inside the same origin**. If an application feeds untrusted data into the DOM or JavaScript in an unsafe way, an attacker can make their code execute inside the application's origin context. This is the essence of **Cross-Site Scripting (XSS)**.

Example of a *DOM XSS sink*:

```js
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#search-result").innerHTML = query; // Dangerous
```

If only plain text is to be shown, fix it to:

```js
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#search-result").textContent = query;
```

When user-supplied HTML must be rendered, use a **context-appropriate sanitizer**, paired with safe DOM construction and control over code-executing sinks. Never use hand-rolled regular expressions as a general HTML filter.

Supporting mechanisms:

- **CSP** restricts script sources, script execution styles, and many resource-loading behaviors. Strict CSP can reduce exploitability, yet an already-trusted script or overly broad policy can still cause harm. CSP does not fix HTML construction flaws in the application.
- **Trusted Types** requires certain dangerous DOM sinks to accept values from declared Trusted Types policies, helping block many paths that turn raw strings directly into HTML/script. It **does not sanitize data by itself**, does not cover every sink, and browser support varies.
- **`HttpOnly` cookies** prevent JavaScript from reading cookies via `document.cookie`, yet XSS can still **perform actions using the victim's active session** or read data accessible to the page.

Therefore, the primary strategy remains **context-aware output encoding, safe DOM/APIs, avoiding dangerous sinks, and controlling untrusted content**, followed by layering CSP and Trusted Types for defense in depth.

## 7. CSRF: The Browser Can Automatically Attach Credentials to Requests

With cookie-based authentication, the browser can automatically send cookies when requests to a server satisfy domain/path, `Secure`, and `SameSite` rules. A page controlled by an attacker can try to make a logged-in user's browser **send a state-changing request** to the target application. This is **Cross-Site Request Forgery (CSRF)**.

SOP or CORS may stop the attack page's script from **reading the response**, yet does not guarantee the browser will not **send** the request. For instance, browsers allow cross-origin HTML form submissions; whether cookies attach depends on context and cookie policy.

Cookies help mitigate risk:

```http
Set-Cookie: session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

Meaning and limitations:

- `Secure`: sends the cookie only over appropriate secure connections; does not prevent malicious scripts or server authorization flaws.
- `HttpOnly`: prevents JavaScript from directly reading the cookie; does not prevent the browser from using the cookie in valid requests.
- `SameSite=Lax`: reduces sending cookies in many cross-site contexts, though certain top-level navigations can still attach cookies. Not designed to distinguish **same-site** subdomains.
- `SameSite=Strict`: tighter restriction on cross-site navigation, yet can disrupt legitimate login/redirect flows.
- `SameSite=None`: permits cookies in many cross-site contexts when paired with `Secure`, so CSRF protections must be designed especially carefully.

State-changing endpoints must use **appropriate HTTP methods** (never delete or transfer funds via GET) and enforce **CSRF tokens** or suitable anti-forgery mechanisms, optionally combined with `Origin`/`Referer` checks, content-type enforcement, and authentication/authorization. Never rely on `SameSite` or CORS as the sole defense; pay special attention to other origins within the **same site**.

## 8. Clickjacking: Limits of Anti-Framing Controls

Clickjacking occurs when an attacker embeds a legitimate page in an iframe and arranges UI overlays so users accidentally click elements of that page. The primary defense is **CSP `frame-ancestors`**, optionally supplemented by `X-Frame-Options` for legacy browser support:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors 'none'` blocks other pages from framing the protected document. If the product requires controlled embedding, use an explicit allowlist of permitted ancestors and test embedding flows. This is a **policy declared by the embedded page's response**, distinct from the `frame-src` directive controlling which frames a page **is allowed to load**.

Limitation: anti-framing does not prevent users from directly opening a spoofed website, being tricked into clicking on an attack page, or confirming a dangerous business operation. Sensitive actions still require permission checks, appropriate confirmation, and careful UI design.

## 9. Other Browser Protection Layers Also Have Boundaries

| Mechanism | Helps defend against | Limitations to remember |
| --- | --- | --- |
| **HTTPS/TLS** | Eavesdropping and tampering in transit between client and trusted TLS termination | Does not stop server bugs, XSS, phishing, or compromised third-party code |
| **HSTS** | Requires browser to use HTTPS for subsequent visits per remembered policy | Does not protect the very first visit if browser lacks policy/preload; requires proper HTTPS setup |
| **Cookie `Secure`, `HttpOnly`, `SameSite`** | Limits certain cookie exposure paths and unintended cookie sending | Does not replace session management, CSRF defense, or authorization |
| **CSP** | Restricts content sources and certain code execution/framing patterns | Overly broad policies lose effectiveness; permitted scripts can still have flaws |
| **Trusted Types** | Reduces XSS through DOM sinks within enforcement scope | Does not clean HTML on its own; does not cover every browser/sink |
| **Iframe `sandbox`** | Restricts privileges of iframe content | Granting tokens can significantly loosen the sandbox; evaluate by origin and function |
| **SRI (`integrity`)** | Detects subresource content mismatching declared hashes | Does not guarantee the original library is safe or cover dynamic updates |
| **COOP / COEP / CORP** | Reinforces boundaries between browsing contexts and resource sharing/loading | Does not grant data access; can affect iframes, popups, and external integrations |
| **`X-Content-Type-Options: nosniff`** | Limits certain unwanted MIME type sniffing behaviors | Does not compensate for wrong MIME types, malicious file uploads, or unsafe server data handling |

Some problems lie **beyond what the web platform can completely solve**: overly privileged browser extensions, compromised devices, tampered JavaScript supply chains, user phishing, browser implementation bugs, or hardware side channels. Sandboxing and site isolation reduce risk, yet should never be treated as a guarantee that no code can cross boundaries.

In particular, using `sandbox` on iframes requires choosing minimal tokens. For **same-origin** iframe content, combining `allow-scripts` and `allow-same-origin` can largely nullify isolation because code inside the iframe can remove the `sandbox` attribute and reload itself. When untrusted content needs isolation, consider a **separate origin** and a tested sandbox policy.

## 10. Security Headers Are Policies, Not Safety Certifications

Example common headers on a web application (must be tailored to the real product):

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
Strict-Transport-Security: max-age=31536000
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

Here `{RANDOM_PER_RESPONSE}` is a **placeholder**: the server must generate a sufficiently random nonce unique to each response and place the matching nonce on allowed scripts. Never copy placeholders literally into production. Sites that need to embed or load third-party scripts must define matching policies; adding `'unsafe-inline'` or overly broad wildcards can erode protection.

If the application already uses safe DOM construction and targets supporting browsers, you can additionally evaluate:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

The Trusted Types directive requires designing and registering `app-policy` properly in JavaScript and verifying browser and library compatibility before turning on enforcing mode. No single identical header bundle suits every application. Specifically, COOP/COEP/CORP must be checked for impacts on login popups, embedded iframes, and cross-origin assets before rollout.

More important than header syntax is the question: **“If a client sends an HTTP-valid request without authorization, what will the server do?”** Headers cannot answer for the server.

## 11. Choosing the Right Controls by Risk Type

| Scenario | Browser protection layer | What application/server must still do |
| --- | --- | --- |
| Foreign page JS tries to read API | SOP, CORS | Authenticate and authorize every request/resource; do not return excess data |
| XSS via search, comments, dynamic HTML | CSP, Trusted Types where supported | Context-aware encoding/sanitization, safe DOM APIs, library governance |
| Malicious form triggers state change with session cookie | SameSite and cookie policies | CSRF token/origin checks, no state changes via GET, permission verification |
| Another page iframes the checkout page | `frame-ancestors`, `X-Frame-Options` | Verify sensitive actions, restrict privileges and business flows |
| User alters `price` or `role` in request | No reliable browser mechanism for this | Calculate prices and enforce permissions on server; log sensitive actions |
| Vendor script runs on app origin | CSP, SRI where appropriate, sandbox if possible | Govern dependencies, vet vendors, minimize privileges, manage updates |
| Token stored in `localStorage` | SOP limits other origins from direct reads | Understand same-origin JS/XSS can read it; choose suitable session storage, scope, and lifetime |

A useful design principle is **defense in depth**: shrink attack surface with browser policies, fix flaws where data enters or where authorization decisions occur, and monitor behavior on the backend. Never use one control to mask a remaining risk at another layer.

## 12. Hands-On Boundary Verification

The following observations can be run in a **local/lab environment where you have testing permission**. Each test answers a question about protective scope, not exploiting external systems.

### Test A — Does a CORS-Blocked Response Mean the Request Never Reached the Server?

1. Create a page at `http://localhost:4000` calling `fetch("http://localhost:3000/api/demo")`; the endpoint returns JSON **without** enabling CORS for `:4000`.
2. Open **DevTools → Console** to observe the CORS error and **Network** to inspect the request/response; cross-check server `:3000` logs.
3. Call the same endpoint with `curl -i http://localhost:3000/api/demo`.

**Expected outcome:** Cross-origin JavaScript cannot read the JSON; an ordinary GET can still reach the server, and `curl` is not bound by browser CORS policies. Also test an endpoint requiring login to verify the API itself returns `401` when credentials are missing. If sensitive data is still returned to an unprivileged client, the flaw lies in server access control regardless of whether CORS blocks reading in the browser.

### Test B — Cross-Origin Yet Same-Site

Compare `https://app.example.com` and `https://blog.example.com` against the model learned. This pair is cross-origin yet usually same-site; therefore you **cannot** infer that `SameSite=Lax` rules out all requests between them. Inspect cookies in the Network tab when testing on a lab domain you control.

### Test C — XSS Sinks and Mitigations

Create a lab page taking a query string and rendering via `innerHTML`, then replace with `textContent`. Try entering strings with HTML characters and observe whether the browser parses them as elements or displays plain text. Try enabling CSP in an appropriate mode and watch violation reports in Console. **Expected outcome:** fixing the DOM sink addresses the root cause; CSP adds a layer blocking certain unwanted execution patterns.

### Test D — UI-Independent Authorization

In the lab app, hide an admin button from normal users, then send the same API request directly. **Expected outcome:** the server rejects with `403`/`404` when unauthorized. Repeat with two users owning two different resources to test object-level authorization. This test is essential even when the application already has proper SOP, CORS, and CSP.

### Test E — Clickjacking and CSRF Defense

In the lab environment, try embedding a page protected by `frame-ancestors 'none'` inside an iframe from another origin; watch the browser refuse embedding. For a state-changing POST endpoint, verify that requests from another page **do not** succeed when missing the designed CSRF token/origin checks; do not judge based on whether JavaScript could read the response.

## 13. Self-Check Questions

1. Why can an API not use CORS as a substitute for authentication and authorization?
2. Can two subdomains be cross-origin yet same-site? How does that impact CSRF defense?
3. What actions do `HttpOnly` cookies prevent, and what actions can XSS still carry out?
4. Why does `frame-ancestors` differ from `frame-src`? Does anti-clickjacking solve phishing?
5. If DevTools reports a CORS error, what evidence must be checked before concluding the API never received the request?
6. If a user can alter `role` in a payload, which layer must decide whether the action is allowed?

**Remember:** Browser security protects specific boundaries inside the browser environment. **Web application security** is complete only when those layers operate alongside input controls, session management, access control, business logic, and verification on the server.
