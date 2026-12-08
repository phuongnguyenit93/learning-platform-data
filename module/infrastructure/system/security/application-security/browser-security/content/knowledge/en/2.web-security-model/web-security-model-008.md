# Browser Security Policy — The Browser's Security Policy Model

> **Chapter:** Web Security Model  
> **Objectives:** Understand how the browser decides what documents, scripts, requests, cookies, and embedded resources are allowed to do; identify which policies are enforced by the browser by default and which are declared by applications; know how to configure and verify common protective mechanisms.

## 1. What Does "Browser Security Policy" Mean?

A web page can download JavaScript code from the network, call APIs, embed iframes, read data stored in the browser, and request device permissions. If every page could do everything, one website could read login credentials of another website or manipulate computer resources without the user's consent.

**Browser security policy** is not the name of a single header or a single setting. It is the **set of rules enforced by the browser** to decide whether an action is allowed: may code from origin A read data from origin B? May an API response be accessed by JavaScript? May a document be embedded in an iframe? May a script execute or write dynamic HTML? Which cookies are attached to a request?

This model consists of multiple coordinating policy sources:

1. **Foundational browser rules:** Same-Origin Policy (SOP), privilege separation between the web and operating system, secure contexts, and user activation requirements for certain APIs.
2. **Policies declared by the server via response headers:** CSP, CORS, COOP, COEP, CORP, Permissions Policy, HSTS, Referrer Policy, and other headers.
3. **Policies of embedded documents and embedding configuration:** the `iframe sandbox` attribute, `allow`, and restrictions when documents are cross-origin.
4. **User permissions and state:** login sessions, camera/microphone/location permissions, and choices in browser settings.
5. **Server-side application checks:** authentication, authorization, CSRF tokens, input validation, and business constraints. These checks are independent and necessary even when browser policies work properly.

For example, the browser may allow a page to send an API request while blocking JavaScript from reading the response if the API does not permit CORS. That same request may still be rejected by the server due to missing access permissions. The two mechanisms protect **two different boundaries**.

## 2. Identifying the "Actor", Resource, and Boundary

To know which policy applies, identify four factors:

| Question | Example | Security significance |
| --- | --- | --- |
| **Who is acting?** | Script in `https://app.example.com` | Origin and execution environment of the actor |
| **What does it want to access?** | Iframe DOM, API, cookies, camera, files | Resource and sensitivity |
| **Which operation?** | Send request, read response, write DOM, navigate, request permission | "Sending" and "reading" are two distinct actions |
| **Who governs it?** | Browser, server response, parent page, user, business server | Pinpoints where to fix and test |

The browser takes many inputs to make a decision: URL and origin, request type, response headers, HTML attributes, cookie state, API permissions, and operation context. No single header solves everything.

```mermaid
flowchart TD
    A["A document or script wants to perform an action"] --> B{"What is the action?"}
    B -->|Read cross-origin DOM/data| C["SOP and origin boundaries"]
    B -->|Fetch and read response| D["SOP / CORS + resource policies"]
    B -->|Load or run code/resources| E["CSP, MIME, sandbox, and embedding policies"]
    B -->|Use cookies or sensitive APIs| F["Cookie policy, Permissions Policy, user permissions"]
    C --> G["Browser allows or blocks"]
    D --> G
    E --> G
    F --> G
    G --> H["Server continues authentication, authorization, and business validation"]
```

This diagram is a reasoning model, not an exact engine-level sequence of every event. For example, a request may have already been sent and processed before the browser blocks reading the response due to CORS.

## 3. Origin, Site, and Same-Origin Policy

The **origin** of a typical URL is determined by the tuple **scheme + host + port**. For URL `https://shop.example.com:443/cart`, the origin is `https://shop.example.com` (HTTPS uses port 443 by default).

| URL compared to `https://shop.example.com/cart` | Same origin? | Why? |
| --- | --- | --- |
| `https://shop.example.com/account` | Yes | Scheme, host, and effective port match |
| `http://shop.example.com/` | No | Different scheme |
| `https://api.example.com/` | No | Different host |
| `https://shop.example.com:8443/` | No | Different port |

**Site** differs from **origin**. In the *schemeful same-site* model, `https://shop.example.com` and `https://api.example.com` can be same-site because they share the same scheme and registrable domain (`example.com`), yet remain cross-origin. This distinction matters for `SameSite` cookies, Fetch Metadata, and isolation mechanisms.

Some documents have an **opaque origin** (such as a sandboxed iframe without `allow-same-origin`). An opaque origin cannot be treated as same-origin with the original website in the ordinary way, even if its initial content came from the same host.

### What Does SOP Actually Control?

SOP restricts how scripts from one origin interact with protected data belonging to another origin. For instance, a news site cannot use JavaScript to arbitrarily read the DOM of a cross-origin banking iframe.

However, SOP **does not mean** every cross-origin request is forbidden. The browser can still load images, stylesheets, iframes, or issue certain cross-origin requests under specific rules. Sending a request, embedding a resource, and **reading returned content via JavaScript** are permissions that must be evaluated separately.

If two cross-origin documents need to send data to each other, `window.postMessage` can be used. The sender chooses a specific `targetOrigin`; the receiver verifies `event.origin`, `event.source`, and message structure. `postMessage` is a controlled communication mechanism, not a way to disable SOP.

## 4. CORS: A Policy Allowing Scripts to Read Cross-Origin Responses

Suppose the frontend at `https://shop.example.com` calls API `https://api.example.com/products`:

```js
fetch("https://api.example.com/products")
  .then((response) => response.json())
  .then((products) => console.log(products))
  .catch((error) => console.error("Could not read response:", error));
```

This is a **cross-origin** request. For the browser to permit scripts to read the response, the API can return:

```http
Access-Control-Allow-Origin: https://shop.example.com
Vary: Origin
```

`Vary: Origin` is appropriate when the server varies the `Access-Control-Allow-Origin` value by request origin, helping caches distinguish response variants. For public endpoints not using credentials, the server may decide to use `Access-Control-Allow-Origin: *` if its data-sharing policy permits.

### Simple Requests, Preflight, and Credentials

For certain methods or headers, the browser sends an `OPTIONS` **preflight** request to ask whether the server permits the intended request. For example, an API allowing `POST` with `Content-Type: application/json` may need to return:

```http
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
```

If a request uses credentials, such as `fetch(..., { credentials: "include" })`, separate rules must be met: the allowed origin must be explicitly specified (no `*`), the server must declare `Access-Control-Allow-Credentials: true`, and cookies must also satisfy their own rules such as `SameSite`, `Secure`, or browser cookie-blocking policies. Those requirements **do not mean** the server has authenticated the user.

**CORS is not an API firewall.** Non-browser programs are generally not blocked by the browser's CORS mechanism; some requests whose responses JavaScript is refused from reading may still have hit the server. Server-side authentication and authorization checks are always mandatory.

## 5. CSP: Restricting Content Sources and Dangerous Execution Paths

**Content Security Policy (CSP)** is a policy primarily declared by the server so the browser restricts loaded resource sources, script execution modes, and certain sensitive behaviors. CSP helps **reduce the impact of XSS** when designed and deployed properly; it does not replace output encoding and handling untrusted data.

A starting CSP for a simple application might be:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

| Directive | Typical meaning |
| --- | --- |
| `default-src` | Default source for many resource types if no dedicated directive exists |
| `script-src` | Controls JavaScript sources and execution modes |
| `style-src`, `img-src`, `connect-src` | Policies for CSS, images, and connections such as `fetch`/WebSocket |
| `object-src 'none'` | Prevents loading unnecessary plugin/object content |
| `base-uri` | Restricts sources usable with the `<base>` element |
| `form-action` | Restricts form submission targets |
| `frame-src` | Restricts iframe sources that **this page embeds** |
| `frame-ancestors` | Restricts **who may embed this page**; must be sent via response header |

The two most easily confused directives are `frame-src` and `frame-ancestors`. For example, a website can allow embedding a partner widget with `frame-src https://widgets.example.net` while simultaneously preventing other websites from embedding itself with `frame-ancestors 'none'`.

### Nonces, Inline Scripts, and Trusted Types

For applications needing inline scripts, one CSP deployment approach uses a **unique random nonce per response**:

```http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'
```

```html
<script nonce="RANDOM_PER_RESPONSE">
  initializePage();
</script>
```

`RANDOM_PER_RESPONSE` is only an illustrative token: the server must generate an unpredictable, distinct nonce on every response and place the **exact same value** in both the header and permitted scripts. Never use a fixed string in production. Mind HTML caching and how frameworks inject scripts to avoid mistakenly reusing nonces.

**Trusted Types** can help control writes into dangerous DOM sinks in supported browsers. For example:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

When the policy is enforced and the environment supports it, pushing arbitrary strings into certain DOM sinks such as `innerHTML` can be rejected unless processed through Trusted Types. Even so, **creating a Trusted Types policy that allows any unsanitized HTML can still create XSS**. In practice, prefer `textContent` for plain text and use a vetted HTML sanitizer when dynamic HTML truly must be displayed.

Strict policies must be tested against all legitimate scripts, frameworks, utilities, and resources of the application. Never add `'unsafe-inline'` or open wildcards just to silence errors without understanding why those errors occurred.

### Enforcement and Report-Only

You can observe impact before blocking using:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'
```

`Content-Security-Policy-Report-Only` **does not enforce blocking**, allowing you to monitor violations via DevTools and configured reporting mechanisms. Once legitimate violations are addressed, deploy the enforced policy with `Content-Security-Policy`. When multiple enforced CSP policies apply together, their restrictions generally intersect (accumulate); another policy cannot "open" permissions blocked by a stricter policy.

## 6. Embedding Policies and Cross-Origin Isolation

When a website embeds external resources, distinguish *embedding a resource*, *accessing data inside*, and *isolating processes/browsing contexts*.

### `iframe sandbox`

The parent page can place capability restrictions on an iframe:

```html
<iframe
  src="https://widget.example.net/reviews"
  title="Product reviews"
  sandbox="allow-scripts"
></iframe>
```

By default when `sandbox` is present, a set of behaviors such as scripts, forms, popups, top-level navigation, and retaining origin are restricted. The `allow-scripts` token re-enables script execution **without automatically unlocking** the remaining privileges. Without `allow-same-origin`, the iframe typically gets an opaque origin.

Exercise particular caution when combining `allow-scripts` and `allow-same-origin` for a document **same-origin with the parent page**: the document can manipulate the iframe element and defeat the sandbox's restrictions upon reload.

### What Do CORP, COEP, and COOP Solve?

| Header | Primary control | Example |
| --- | --- | --- |
| `Cross-Origin-Resource-Policy` (**CORP**) | Resource server specifies who may embed the resource under `no-cors` | `Cross-Origin-Resource-Policy: same-origin` |
| `Cross-Origin-Embedder-Policy` (**COEP**) | Document requires embedded cross-origin resources to satisfy CORS/CORP conditions (depending on mode) | `Cross-Origin-Embedder-Policy: require-corp` |
| `Cross-Origin-Opener-Policy` (**COOP**) | Controls browsing context relationships between top-level windows and other windows | `Cross-Origin-Opener-Policy: same-origin` |

For example, when deploying **cross-origin isolation** for a feature that requires it, an application can configure:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Then inspect `window.crossOriginIsolated` in a secure context and target browsers. This configuration may prevent third-party scripts, images, iframes, or resources from loading if they do not satisfy embedding policies. Audit all resources and choose appropriate modes/headers rather than enabling broadly just to "increase security".

**Do not confuse:** CORP/COEP/COOP do not replace CORS; CORS governs script permission to read cross-origin responses. CORP restricts certain resource-embedding patterns, COEP sets requirements for resources embedded by a page, and COOP controls relationships with other windows.

### Anti-Clickjacking from the Embedded Page's Side

To prevent other websites from embedding a login or checkout page:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

CSP's `frame-ancestors` is the more flexible control; `X-Frame-Options` is a traditional mechanism supporting additional legacy environments. This policy is **returned by the embedded page**, unlike `sandbox` which the parent page places on its iframe.

## 7. Cookies and API Permissions: Separate Boundaries Involving User Factors

SOP does not independently determine whether cookies are sent on every request. Cookies are selected by host/domain scope, path, security conditions, expiration, SameSite, and browser policies.

Session cookie example:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Names starting with `__Host-` require conditions including `Secure`, `Path=/`, and no `Domain` attribute in browsers supporting cookie prefixes. `HttpOnly` prevents JavaScript from reading the cookie value via `document.cookie`; `Secure` restricts sending cookies to secure connections; `SameSite` reduces sending cookies in certain cross-site contexts. Cookie prefixes and attributes must be tested on target browsers.

`SameSite=Lax` **does not replace CSRF tokens** in every scenario: same-site differs from same-origin, top-level navigation behavior has exceptions, and risks from same-site sibling applications still require evaluation. The server must independently verify the user, operation permissions, and state-changing requests.

Sensitive APIs such as camera, microphone, and geolocation also depend on **secure context**, user permissions, and Permissions Policy. The server can restrict features with the header:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

The example above intentionally denies these features for the document within scope. When delegating a feature to an iframe, check the parent page's Permissions Policy, the iframe's `allow` attribute, origin, and user permission. Granting `allow="camera"` on an iframe does not mean the camera is automatically turned on.

For many sensitive APIs and intrusive navigation behaviors, browsers also require **user activation**, such as a direct click. This is a behavioral boundary, distinct from origin checks.

## 8. Common Security Headers and Their Actual Scope

| Mechanism/Header | Example | Primary scope | Limitations to know |
| --- | --- | --- | --- |
| `Strict-Transport-Security` (HSTS) | `max-age=31536000` | Requires HTTPS for the host after the browser receives the policy over HTTPS | Only appropriate when HTTPS infrastructure is ready; `includeSubDomains` affects subdomains |
| `X-Content-Type-Options` | `nosniff` | Prevents certain unsafe MIME sniffing cases | The server must still declare the accurate `Content-Type` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Controls URL information sent in the `Referer` header | Has no response-read blocking or authentication function |
| `Content-Security-Policy` | `object-src 'none'; base-uri 'self'` | Restricts configured resources/execution/behaviors | Does not replace fixing XSS vulnerabilities at the source |
| `Permissions-Policy` | `geolocation=()` | Limits features permitted in documents/iframes | Not a mechanism to grant permissions on the user's behalf |
| `X-Frame-Options` | `DENY` | Restricts other websites from embedding the page | Less flexible than CSP `frame-ancestors` |
| `Cross-Origin-Resource-Policy` | `same-origin` | Restricts certain `no-cors` embedding contexts | Not used as API authorization |

Some policies can be declared via `<meta http-equiv>` tags, yet **not every directive is supported that way**. For example, CSP `frame-ancestors` and CSP Report-Only mode are not enforced via meta tags the way response headers are; HSTS is also a response header. For critical mechanisms, verify specifications and real browser behavior regarding declaration placement.

## 9. Where Are Policies Applied, and Who Has Authority to Change Them?

In a real system, multiple teams easily influence policy simultaneously: backend emits responses, reverse proxies/CDNs may inject headers, frontend uses `fetch` or creates iframes, identity teams design sessions, browsers enforce policies, and users manage permissions.

Suppose a product review iframe from `https://reviews.partner.example` fails to render inside homepage `https://shop.example.com`. There are at least four distinct causes:

1. **The homepage does not allow embedding that source** via CSP `frame-src`.
2. **The partner page refuses to be embedded** via `frame-ancestors` or `X-Frame-Options`.
3. **The homepage applies an overly strict iframe sandbox**, blocking scripts, forms, or behaviors the widget needs.
4. **Isolation/resource policies**, such as COEP, prevent dependent resources from loading.

The fix depends on the cause. You cannot fix a partner's `frame-ancestors` by editing your own `frame-src`; you cannot fix a CORS response-read error by expanding `sandbox` permissions; you cannot fix a server authorization rejection by loosening CORS.

### Checking Order and Enforcement Precedence

- **Browsers have default policies:** applications cannot arbitrarily disable SOP for users. CORS is a sharing mechanism defined within this model, not a global SOP off-switch.
- **Servers declare restrictions/delegations:** a resource's response generally determines CORS, CORP, CSP, and security headers belonging to that document itself.
- **Parent pages can add restrictions:** iframe sandbox and Permissions Policy can further narrow a child document's privileges.
- **User permissions and browser policies can block further:** even if an iframe is permitted to request the camera, the user can still deny it.
- **Business servers decide data access:** browser-level permission to read a response does not equate to permission to view orders, transfer money, or delete accounts.

Policies should be designed as **conditions that must hold simultaneously** at every relevant boundary. One component granting permission does not automatically override restrictive conditions of another component.

## 10. Verifying Real Behavior with DevTools

Do not rely solely on written configuration; inspect the **final response reaching the browser** and the resulting behavior.

### Experiment A — CORS Is Not an Authorization Check

1. On two different origins you control, open the frontend page and use Console to `fetch` the API.
2. In the **Network** tab, inspect the request's `Origin` header (when present) and the response's `Access-Control-Allow-Origin`; observe any `OPTIONS` preflight.
3. Remove CORS headers on the API and retry. Console may report a CORS error even though Network shows the request was sent and the server returned a response.
4. Call the API with a non-browser HTTP client and verify the server must still enforce application permissions itself; the HTTP client is not proof that browser policy failed.

**Expected conclusion:** CORS governs response reading by scripts in the browser; authentication and authorization are enforced separately by the server.

### Experiment B — CSP Blocks Policy-Violating Scripts

On a test application, configure:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Next, test an inline script in the page and watch the Console. Without a nonce/hash or another allowance mechanism, the browser blocks the inline script per CSP. Then switch the policy to `Content-Security-Policy-Report-Only` to observe the difference between **reporting violations** and **blocking execution**.

**Note:** if another enforced CSP exists at a proxy/CDN or inside the application, it can still block execution. Report-Only does not disable an existing enforced policy.

### Experiment C — Distinguishing `frame-src` and `frame-ancestors`

Use two test applications across two origins. On the parent page, set CSP `frame-src` to allow only the iframe's origin. On the child document, return in turn:

```http
Content-Security-Policy: frame-ancestors 'none'
```

and a `frame-ancestors` configuration allowing the parent page appropriately. Observe the rejected and allowed embedding cases respectively. Then keep embedding allowed while adding `sandbox` on the iframe to see a **separate boundary** restricting the child document's behavior.

### Sample Test Observation Log

| Field to record | Example observation |
| --- | --- |
| Parent and target document/API origins | `https://shop.example.com` → `https://api.example.com` |
| Action | `fetch`, DOM access, script load, iframe embed, permission request |
| Relevant headers/attributes | CSP, CORS, COEP, `sandbox`, `allow`, cookies |
| Network result | Was the request sent? status? response headers? |
| Console/JS result | Did the script run or get blocked? Could JavaScript read the response? |
| Server decision | Did authentication/authorization accept or reject? |

Run experiments in environments you control, over HTTPS when mechanisms require a secure context. Error messages can vary across engines and versions. **`curl` only inspects HTTP**, and does not enforce SOP, CSP, CORS, iframe sandboxing, or API permissions like a browser, so it cannot replace browser testing.

## 11. A Process for Designing an Application's Browser Security Policy

Consider an e-commerce website with frontend at `shop.example.com`, API at `api.example.com`, a checkout page, and a partner review widget:

1. **Map origins, sites, and sensitive data.** Identify where session cookies live, payment endpoints, third-party scripts, and iframe sources.
2. **Keep permission checks on the server.** Authentication, resource-level authorization, CSRF protection for state-changing operations, and input/output validation must be designed independently of browser policies.
3. **Restrict loaded content.** Design CSP from real requirements; prefer controlled scripts, avoid dangerous inline execution, evaluate Trusted Types, and restrict connection/form/iframe targets.
4. **Declare CORS intentionally.** APIs should share only with needed origins, handling preflight and credentials accurately; test both request behavior and response-reading rights.
5. **Control embedding and isolation.** Use `frame-ancestors` for sensitive pages and `sandbox` for appropriate widgets; consider COOP/COEP/CORP only when you understand their impact on required resources.
6. **Limit browser permissions and cookies.** Choose `Secure`, `HttpOnly`, and `SameSite` to fit requirements; use Permissions Policy to restrict unused APIs.
7. **Roll out and verify in stages.** Inspect real policies via Network/Console; test Report-Only where suitable, test on target browsers, and monitor violations after release.

Instead of asking "have we turned on enough security headers?", ask: **where are the paths through which data or privileges can cross a boundary, and which policy protects each path?** A good configuration is intentional, works on the live system, and is tested against both valid behavior and behaviors that must be prevented.

## 12. Common Pitfalls to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "CORS blocks all requests from unfamiliar websites." | CORS primarily controls JavaScript permission to read cross-origin responses in the browser; the server still handles request security. |
| "SOP forbids embedding external resources." | Several types of cross-origin embedding/requests remain allowed; reading and interacting with content have separate limits. |
| "CSP fixes XSS by itself." | CSP is a mitigation layer; context-aware encoding, sanitization, and avoiding dangerous DOM sinks remain essential. |
| "`frame-src` stops unfamiliar websites from embedding my page." | `frame-ancestors` (and corresponding X-Frame-Options) controls who may embed the page. |
| "`allow-scripts` grants full privileges to an iframe." | The token only lifts the script restriction of iframe sandboxing; other restrictions remain. |
| "`SameSite` replaces CSRF tokens." | Same-site differs from same-origin, and attack paths still exist that require server-side evaluation and checks. |
| "With COOP/COEP enabled, all cross-origin resources will load." | COEP can block third-party resources if appropriate permission signals are absent. |
| "A header appearing in server config means the browser applied it." | Inspect the final response, right context, browser support, and runtime enforcement results. |

## 13. Key Takeaways

The browser security model comprises **multiple simultaneous boundaries**: origin and SOP restrict data access between documents; CORS governs response sharing; CSP and Trusted Types control dangerous loading/execution paths; sandboxing, CORP/COEP/COOP, and `frame-ancestors` manage different aspects of embedding and isolation; cookies and Permissions Policy regulate sessions and API permissions.

An effective browser security policy must consistently answer three questions: **which actor is allowed to perform which action, on which resource, and which policy enforces it?** Finally, verify with DevTools and server-side testing, because a security policy is only valuable when actual runtime behavior matches the design.
