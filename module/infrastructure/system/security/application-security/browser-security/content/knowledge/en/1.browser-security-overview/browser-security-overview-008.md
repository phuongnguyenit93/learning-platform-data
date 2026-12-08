# Browser Security Learning Roadmap

## 1. Why Follow a Roadmap Instead of Studying Individual Vulnerabilities in Isolation?

A web application is not merely code running on a server. The browser receives HTML, CSS, and JavaScript from multiple sources; stores cookies and client-side data; sends HTTP requests; displays pages inside iframes; and applies rules deciding which code may read or interact with which data. Therefore, **browser security** is a problem of *trust boundaries*: between origins, between sites, between JavaScript code and untrusted data, and between the browser and the application server.

Picture a system with three components:

- A frontend page at `https://app.example.com`, where users log in and interact.
- An API at `https://api.example.com`, which handles requests and modifies data.
- An external page that can place links, forms, iframes, or its own JavaScript.

Questions you need to answer include: can JavaScript on the external page *read* API data? Can it make the browser *send* a request to the API? Which cookies are sent along? Can user data inserted into the DOM turn into executable code? Who is allowed to embed the login page inside an iframe? Which browser behaviors can server headers restrict?

The roadmap below progresses from **browser model → access policies → attack types → layered defenses → empirical verification**. This is the study map for the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, focusing on Same-Origin Policy (SOP), CORS, cookies, XSS, CSRF, clickjacking, Content Security Policy (CSP), Trusted Types, security headers, and isolation mechanisms.

### Learning Outcomes

Upon completion, learners should be able to:

1. Accurately distinguish **origin**, **site**, and the applicable scopes of SOP, cookies, and CORS.
2. Use DevTools to explain why a cross-origin request was sent yet JavaScript cannot read the response, or why a preflight failed.
3. Identify pathways leading to XSS, CSRF, and clickjacking; choose defenses matching each threat class.
4. Design and interpret CSP, Trusted Types, cookie flags, anti-framing headers, and isolation header configurations.
5. Write tests with **expected outcomes and observable evidence**, rather than merely asserting that an application "has security enabled."

## 2. Prerequisites to Master

| Knowledge | What to understand before learning browser security | How to self-check |
| --- | --- | --- |
| HTTP/HTTPS | Request/response, methods, statuses, headers, redirects, TLS | Open the Network tab and explain a login flow |
| JavaScript/DOM | Events, DOM nodes, `textContent`, `innerHTML`, `fetch`, Promises | Write code that updates page content safely |
| Cookies and login sessions | `Set-Cookie`, `Cookie`, session IDs, cookie-based login | Inspect requests and identify which cookies are sent |
| Client/server concepts | Which code runs in the browser, which code checks permissions on the server | Pinpoint where authentication and authorization must be enforced |
| Tools | DevTools: Network, Application/Storage, Console, Elements | Capture request headers, response headers, and Console errors |

Prepare a test environment under your own control: one page at `http://localhost:3000`, one API at `http://localhost:4000`, and when testing *cross-site* flows, use an additional hostname (such as `127.0.0.1`) or local test domains. **Two different ports create two different origins yet may still be same-site**. Tests involving `Secure` cookies, secure contexts, or advanced isolation mechanisms require an appropriate HTTPS environment. Avoid assuming all observations on HTTP localhost match production behavior.

Use test data and test accounts. During hands-on exercises, record browser name, version, and third-party cookie blocking settings, as privacy policies can affect outcomes.

## 3. Map of Security Boundaries

```mermaid
flowchart TD
    U["User"] --> B["Browser"]
    B --> P["Page app.example.com"]
    B --> X["External Page"]
    P --> DOM["DOM, JavaScript, Storage"]
    P --> API["API / Server"]
    X -->|"Can trigger certain requests"| API
    X -.->|"SOP restricts cross-origin data reads"| DOM
    API -->|"CORS decides if JS reads response"| P
    B -->|"Cookies: Domain, Path, SameSite, Secure"| API
    API -->|"CSP, framing, isolation headers"| B
```

The diagram illustrates primary flows only; it does not imply any header replaces server-side authentication or authorization checks.

**Origin** is defined by the triple `scheme + host + port`. For example:

| Address compared to `https://app.example.com` | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/profile` | Yes | Path does not change origin |
| `https://app.example.com:8443` | No | Different port |
| `http://app.example.com` | No | Different scheme |
| `https://api.example.com` | No | Different hostname |

**Site** is used to evaluate *same-site/cross-site* relationships; in the modern **schemeful same-site** model, site considers scheme together with registrable domain (also called eTLD+1), with special rules for localhost, IP addresses, and public suffixes. For example, `https://app.example.com` and `https://api.example.com` are typically **cross-origin yet same-site**. Never infer that "cross-origin" means "cross-site."

From those two concepts, distinguish four mechanisms:

| Mechanism | Primary question | Scope |
| --- | --- | --- |
| Same-Origin Policy | Can code from origin A directly read/access sensitive resources of origin B? | Browser-mediated access, especially DOM and response data |
| CORS | Does server B permit JavaScript from origin A to read cross-origin responses? | HTTP responses, enforced by the browser |
| Cookie scope and SameSite | Which cookies are stored and sent in each context? | Domain, Path, Secure, SameSite, browser cookie policies |
| CSP, Trusted Types, framing/isolation | Which code and resources execute, where may pages be embedded, how are browsing contexts isolated? | Policies applied to documents and resources |

This is the "map" to use when analyzing any future scenario: **who initiates the action, on which origin/site, what does the browser allow, and what does the server verify**.

## 4. Recommended 9-Stage Roadmap

You can dedicate roughly 8–12 study sessions of 60–120 minutes each. Durations are for planning only; advance to the next stage only after meeting observable criteria. Stages are ordered by knowledge dependencies:

| Stage | Core focus | Deliverable to complete |
| --- | --- | --- |
| **0. Foundations** | HTTP, DOM, DevTools, login sessions | Diagram of the path of a cookie-bearing request |
| **1. Origin and SOP** | Origin/site, DOM access, storage, iframes | Test table for same-origin and cross-origin cases |
| **2. CORS** | Simple requests, preflight, credentials, response headers | CORS matrix: readable cases / blocked cases |
| **3. Cookies and CSRF** | Cookie flags, SameSite, CSRF tokens, Origin/Fetch Metadata | A state-changing endpoint with CSRF protection |
| **4. XSS and DOM** | Reflected/stored/DOM XSS, encoding, safe sinks | Fix an unsafe untrusted-data rendering snippet |
| **5. CSP and Trusted Types** | CSP nonces/hashes, Report-Only, Trusted Types | Policy reducing unintended script execution |
| **6. Clickjacking and Isolation** | `frame-ancestors`, X-Frame-Options, sandbox, postMessage, COOP/COEP/CORP | Test iframe embedding and document outcomes |
| **7. Security Headers** | HSTS, nosniff, Referrer-Policy, Permissions-Policy, caching | Header inventory per response type |
| **8. Integration and Assessment** | Threat modeling, verification, misconfigurations, regressions | Evidence-backed browser security report |

### Stage 0 — Reading Browser Behavior

**Study:** the lifecycle of a request, differences among navigation, form submission, and `fetch`; request/response headers; redirects; when cookies attach to requests; which document JavaScript executes within.

**Practice:** log into a test application, open DevTools → **Network**, select an API request, identify `Origin` (if present), `Cookie`, `Set-Cookie`, status code, and security-controlling headers. In **Application/Storage**, inspect cookie attributes. Check **Console** to distinguish JavaScript errors, network errors, and browser policy errors.

**Done when:** you can explain a chain of "user clicks button → JS sends request → server responds → UI updates," clearly stating what both browser and server are responsible for checking.

### Stage 1 — Origin, Site, and Same-Origin Policy

**Study:** how origins are computed, what same-origin/cross-origin and same-site/cross-site mean; how SOP protects DOM reading, data, and many browser interfaces; conditionally permitted cross-origin interactions (navigation, image/script loading, form submission...), along with their respective restrictions.

**Practice:** open one page at `localhost:3000` and a second at `localhost:4000`, compare permission to read `window.parent.document` inside same-origin vs. cross-origin iframes; test `fetch` and watch Network. Note: a request can appear on the wire even when JavaScript is barred from reading the response.

**Done when:** you distinguish "**sending a request**" from "**reading a response**" and do not confuse origin with site. Avoid concluding that SOP blocks all cross-origin HTTP requests.

### Stage 2 — CORS: Controlled Exception to Response Read Access

**Study:** the browser sends `Origin`; the server returns `Access-Control-Allow-Origin`; conditions for `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` in preflight; `Access-Control-Allow-Credentials`; and the meaning of `Vary: Origin` when responses vary by Origin. Grasp that CORS is a **browser-enforced** policy, not an API authentication or authorization mechanism.

Example where a server lets only a trusted frontend read credentialed responses:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

On the client side, cross-origin calls need `credentials: 'include'` if the browser should include credentials in the request flow and accept credentialed exchanges per policy; whether cookies are actually sent still depends on `SameSite`, `Secure`, cookie scope, and browser settings:

```js
fetch("https://api.example.com/me", {
  credentials: "include"
});
```

**Never combine** `Access-Control-Allow-Origin: *` with responses read via credentialed CORS: the browser will refuse JavaScript access. For preflight, observe **OPTIONS** before the main request when the request does not meet "simple" conditions; a rejected preflight can prevent the main request from being sent. Not every cross-origin request triggers a preflight.

**Practice:** build a result matrix for simple `GET`, `POST` with `Content-Type: application/json`, `fetch` with and without credentials, and server with and without CORS headers. Cross-reference **Network** (which requests reached the server?) with **Console** (could JS read the response?). When fixing CORS errors, inspect API config and actual origin; never "fix" errors by opening `*` to all sources.

**Done when:** you accurately explain why a request can return HTTP 200 in Network yet `fetch` is blocked by CORS, and why CORS does not stop CSRF.

### Stage 3 — Cookies, Login Sessions, and CSRF

**Study:** cookies are set by the server and the browser determines sending scope based on `Domain`, `Path`, `Secure`, `SameSite`, and browser context; `HttpOnly` blocks JavaScript from reading cookies via `document.cookie` yet does not stop JavaScript from issuing requests using the logged-in session. `SameSite=Strict` is stricter than `Lax`; `SameSite=None` requires `Secure` in modern browsers, though third-party cookies may still be blocked. The `__Host-` cookie prefix requires `Secure`, `Path=/`, and no `Domain`, helping prevent accidental cookie scope expansion.

An *illustrative* session cookie configuration:

```http
Set-Cookie: __Host-session=<session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

**CSRF** occurs when another site causes a logged-in user's browser to send a state-changing request to the application while the server relies on automatically sent credentials (such as cookies) without verifying valid intent. A cross-origin request can still cause side effects without needing to read the response. Therefore **CORS is not a CSRF defense layer**.

**Defenses:** use an unpredictable CSRF token bound to the session or a strictly server-verified token mechanism; check `Origin` (and `Referer` under an appropriate fallback policy), consider Fetch Metadata headers such as `Sec-Fetch-Site`, use `SameSite` appropriately, and never allow HTTP `GET` to mutate state. Endpoints must continue enforcing authentication and authorization.

**Practice:** create a test action modifying a value via `POST`. Try submitting a form from another page locally; observe whether cookies attach and whether the server processes it. Next, add server-side token validation and confirm missing/wrong token requests are rejected. Test a **same-site yet cross-origin** case (two subdomains) to understand `SameSite`'s limits.

**Done when:** you can explain automatic credential attachment, conditions for successful CSRF, the difference between a *CSRF token* and an *access token*, and why server-side checks are essential.

### Stage 4 — XSS: From Untrusted Data to Executable Code

**Study:** three common XSS categories:

- **Reflected XSS:** request data is reflected into the response without context-appropriate handling.
- **Stored XSS:** data is persisted first and later displayed to other users with unsafe handling.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into a DOM sink capable of interpreting it as code/HTML.

Input can come from query strings, forms, API data, fragments, messages, or content entered by others. Defense depends on **output context**: text inside HTML, HTML attributes, URLs, CSS, and JavaScript each have different rules. Prefer templates/frameworks with context-aware auto-escaping; use safe DOM APIs; use a trusted sanitizer only if rendering user-supplied HTML is truly necessary.

Example rendering query content as plain text:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";
const output = document.querySelector("#message");
output.textContent = message; // Data is treated as text, not HTML.
```

If changed to `output.innerHTML = message`, the application feeds untrusted data into an HTML sink and must address XSS risk. `HttpOnly` helps restrict reading session cookies yet **does not eliminate XSS**: scripts already running in a trusted origin can interact with the DOM and send requests with the user's privileges.

**Practice:** prepare test inputs including plain text and strings containing HTML characters; compare rendering via `textContent` and `innerHTML` locally. Audit where code feeds data into `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, or APIs executing strings as code. Fix one flow using safe APIs or a product-appropriate sanitizer.

**Done when:** you can identify *source* and dangerous *sink*, the cause of XSS, how to fix it at the rendering layer, and why filtering a few fixed characters is not a general solution.

### Stage 5 — CSP and Trusted Types: Supplementary Barriers Against Unintended Execution

**Study CSP:** the server can declare resource origins and restrict document behaviors using the `Content-Security-Policy` header. Directives to learn first include `default-src`, `script-src`, `style-src`, `connect-src`, `img-src`, `object-src`, `base-uri`, `frame-ancestors`, and `form-action`.

Illustrative policy focused on restricting scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<random-per-response>'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

This is a **template to customize**, not a configuration to copy verbatim. The nonce value must be an unpredictable random value generated **fresh for every response**, matching the `nonce` attribute of allowed scripts; never hardcode nonces. If the app depends on inline scripts, libraries, or external services, design the policy accordingly and measure impact before enforcing. Policies using nonces/hashes are generally stronger than maintaining host allowlists alone for scripts. CSP does not replace output encoding and fixing XSS at the root.

**Study Trusted Types:** in supporting browsers, this mechanism requires sensitive DOM sinks to accept objects created through a controlled *policy*, reducing arbitrary string assignments into sinks. Example deployment header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

The application must define an appropriate `app-policy` and audit all sink usages; a policy producing `TrustedHTML` must never simply return raw untrusted input. If dynamic HTML is needed, apply a trusted sanitizer inside the policy. **Trusted Types support varies across browsers**, so safe rendering code remains the foundation.

**Practice:** start with `Content-Security-Policy-Report-Only` to observe violations without breaking behavior; read warnings in Console, identify which scripts violate, and refine the policy. Next, test enforcing mode `Content-Security-Policy` in a test environment. Try passing a raw string into a Trusted Types-controlled sink to verify supporting browsers reject it; route the flow through a safe policy.

**Done when:** you can explain that CSP governs *loading/execution*, Trusted Types governs *paths into sinks*, and how each mechanism is deployed and tested.

### Stage 6 — Clickjacking, Iframes, `postMessage`, and Browser Isolation

**Study clickjacking:** attackers try to place a sensitive page inside an iframe and trick users into clicking disguised or overlaid elements. The primary defense is restricting **who is allowed to embed the page**, emitted by the response of the protected page itself:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors 'none'` blocks embedding from all ancestors; if the product needs legitimate embedding, define an explicit list of permitted origins. `X-Frame-Options` is an older mechanism usable alongside for compatibility requirements. Do not confuse `frame-ancestors` (who may embed *this page*) with `frame-src` (where this page may load iframes from).

**Study isolation and communication:** iframes can carry the `sandbox` attribute to restrict privileges; `postMessage` supports cross-origin messaging between windows, yet the receiver must verify `event.origin` and validate data, while the sender should specify `targetOrigin` instead of defaulting to `*` for sensitive data. Granting both `allow-scripts` and `allow-same-origin` to a same-origin iframe must be evaluated carefully as it can defeat much of the sandbox.

Additional isolation headers to recognize:

| Header | Core role | Deployment note |
| --- | --- | --- |
| `Cross-Origin-Opener-Policy` (COOP) | Restricts relationships between top-level browsing contexts across different origins | Can affect popups and login flows |
| `Cross-Origin-Embedder-Policy` (COEP) | Enforces compatibility conditions when embedding cross-origin resources | Can break assets lacking appropriate CORS/CORP |
| `Cross-Origin-Resource-Policy` (CORP) | Resource declares which callers may load it based on origin/site relationship | Set on resource responses and test against consuming pages |

COOP, COEP, and CORP address document/resource isolation, **not replacing CORS, CSRF tokens, or anti-XSS policies**. Enable strict policies only when you understand embedding flows, popups, and product needs.

**Practice:** create a test page using an iframe to embed a sample login page; observe before/after `frame-ancestors`. Use two windows to test `postMessage` with valid and invalid origins. If deploying COOP/COEP, inventory cross-origin resources and test each popup, image, and script flow before rollout.

**Done when:** you can distinguish UI manipulation attacks from direct data access, and pick the appropriate anti-framing or isolation mechanism.

### Stage 7 — Security Headers and Operational Configuration

**Study:** a practical header set goes beyond CSP. Understand the purpose, placement, and side effects of each header:

| Header/setting | Purpose | What to avoid |
| --- | --- | --- |
| `Strict-Transport-Security` | Instructs browser to use HTTPS for the host during max-age | Enabling `includeSubDomains` or preload before the entire domain is ready |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing in applicable contexts | Returning wrong `Content-Type` for scripts/styles |
| `Referrer-Policy` | Limits source URL information sent via `Referer` | Leaking paths or sensitive parameters unnecessarily |
| `Permissions-Policy` | Restricts browser APIs/features for documents and iframes | Accidentally locking out needed camera, microphone, or geolocation features |
| `Cache-Control` | Controls caching for sensitive responses | Caching account content or tokens inappropriately |
| `Content-Security-Policy` | Limits resource sources, scripts, framing, and certain behaviors | Overly loose policies, or overly strict policies breaking the application |
| Cookie `Secure`, `HttpOnly`, `SameSite` | Limits transport, JS access, and contextual cookie sending | Using cookie flags as the sole protection for endpoints |

Inventory headers by **response type**: login HTML, application HTML, JSON APIs, static assets, file downloads, embedded content. Never apply an identical header set to every response without considering intent; for instance, `frame-ancestors` matters when protecting embedded documents, while `Cache-Control` for private content differs from fingerprinted static assets.

**Practice:** in DevTools → Network, capture response headers for at least three endpoint types. Use `curl -I` where appropriate to compare raw server headers; remember that `HEAD` is sometimes handled differently from `GET`, so verify the actual response received by the browser. For `Strict-Transport-Security`, evaluate over HTTPS and do not test long max-age settings on production domains without a rollout plan.

**Done when:** you can explain *why* each header exists, what it protects, what it does **not** solve, and its impact on functionality.

### Stage 8 — Integrating Into an Analysis and Verification Workflow

**Study:** threat modeling based on assets (sessions, personal data, state-changing actions), entry points (URLs, forms, APIs, iframes, messages), origin/site boundaries, and authoritative decision-makers. Every risk must have a **primary defense**, **supplementary mitigation layers**, and **pass/fail tests**.

**Practice:** build a sample application with cookie login, a profile page, a data-update API, user-submitted display content, and an iframe or popup flow. Produce a report with Network/Console/Storage evidence for both the initial configuration and the hardened configuration.

**Done when:** you can articulate the limits of each protection layer, uncover at least one misconfiguration through repeatable testing, and propose fixes at the proper client/server layer.

## 5. End-to-End Lab Suite

Perform these on a self-built app with dummy data. Each lab should record **input → config state → expected outcome → actual outcome → evidence**.

| ID | Test scenario | Outcome to observe | Conclusion to draw |
| --- | --- | --- | --- |
| LAB-01 | Page on port 3000 calls API on port 4000, API lacks CORS | Request may appear yet JS cannot read response | SOP/CORS govern response read access |
| LAB-02 | Configure CORS for a specific origin; test `*` and credentials | Only valid header/credential combinations are accepted by JS | CORS is not "network opening" or authentication |
| LAB-03 | Send `POST application/json` with custom header | Network shows OPTIONS preflight before main request when applicable | Distinguish preflight from actual request |
| LAB-04 | Use form to send state change from another test page | Request can be issued even when response is unreadable; server rejects if CSRF token is missing | CORS does not substitute for CSRF protection |
| LAB-05 | Render query string via `textContent` and `innerHTML` | Strings containing HTML characters render differently | Must choose the right DOM sink |
| LAB-06 | Configure CSP Report-Only then enforcement | Observe violations and impact on targeted scripts | Roll out CSP with measurement and fix flows |
| LAB-07 | Embed sample page in iframe before/after `frame-ancestors` | Browser blocks embedding once valid policy takes effect | Target page controls its own embeddability |
| LAB-08 | Compare three responses: login, JSON API, static asset | Header sets and cache policies differ per asset | Headers must align with response context |

For any "blocked" outcome, distinguish clearly:

1. Browser **did not send** the main request because preflight was blocked.
2. Browser **sent** the request yet **prevented JavaScript from reading** the response.
3. Browser received the response and **blocked execution/embedding** under CSP or framing policy.
4. Server **rejected** the action due to invalid CSRF token, authentication, or authorization.

These four cases produce different error messages and side effects. Looking only at status codes is insufficient.

## 6. Misconceptions That Commonly Cause Design Flaws

| False statement | Accurate understanding |
| --- | --- |
| “Cross-origin means cross-site.” | Two subdomains can be cross-origin yet same-site; different ports also change origin. |
| “SOP/CORS blocks all cross-origin requests.” | Some requests are still sent. CORS mainly governs whether JS can read cross-origin responses; preflight may block the main request. |
| “CORS alone prevents CSRF.” | CSRF does not need to read the response. State-changing endpoints must validate legitimate intent on the server. |
| “`HttpOnly` cookies prevent XSS.” | They restrict JS from reading cookies, not malicious code running in the origin or sending requests with the session. |
| “`SameSite=Lax` solves all CSRF.” | SameSite has limitations around navigation flows, methods, site relationships, and browser behavior; does not fully protect same-site cross-origin cases. |
| “Escaping HTML once is safe everywhere.” | Encoding/sanitization must match context; text, attributes, URLs, CSS, and JS differ. |
| “CSP replaces fixing XSS.” | CSP is a mitigation layer; avoid placing untrusted data into executable sinks in the first place. |
| “`frame-src` protects a page from clickjacking.” | `frame-ancestors` specifies who may embed the current page. |
| “Turn on as much COOP/COEP/CORP as possible.” | Isolation policies can break popup flows and cross-origin assets; inventory and test first. |
| “Having headers means it is secure.” | Headers must have valid values, be enforced by the browser, and have matching behavioral evidence. |

## 7. Capstone Exercise: Hardening a Profile Application

**Context:** an application has a profile page at `app.example.com` and an API at `api.example.com`; logs in via session cookie; users can change their display email; the page has a bio box; the product team plans to embed a help page via iframe.

**Implementation requirements:**

1. Diagram the participating origins/sites, assets to protect, and state-changing requests.
2. Allow only the authorized frontend to read API responses via CORS; simultaneously ensure the API enforces authentication and authorization itself.
3. Choose cookie flags matching the deployment and explain cases where browsers do not send cookies cross-site.
4. Protect the profile-update endpoint with a server-verified CSRF token, request-source checks under an appropriate policy, and never use `GET` to write data.
5. Render the user bio safely; audit HTML sinks and process rich text with a sanitizer if the feature genuinely needs it.
6. Propose a CSP with safe script governance, explore Trusted Types on supporting browsers, and test with Report-Only before enforcement.
7. Block embedding of sensitive pages unless needed, while defining explicit policy for pages genuinely meant for iframes; validate all `postMessage` messages.
8. Create a per-response header table and re-run tests after configuration changes.

**Result report template:**

| Asset/flow | Risk | Defense mechanism | Test and expectation | Evidence |
| --- | --- | --- | --- | --- |
| Profile API | Response read from unauthorized origin | CORS allowlist and auth | JS on invalid origin cannot read response; server still checks permissions | Network + Console + API logs |
| Email change | CSRF via cookie session | CSRF token, origin check | Requests missing/wrong token rejected by server | Request/response + logs |
| Bio field | DOM XSS | Text sink or context-aware sanitization | Input renders as intended text, never turns into script | DOM + Console |
| Account page | Clickjacking | `frame-ancestors` | Cannot be embedded from unauthorized origin | Console + iframe |
| App HTML | Unauthorized scripts | CSP, Trusted Types where supported | Violations logged/blocked per policy | Console + response headers |

### Completion Criteria

A lab exercise is considered **passing** when all four pieces of evidence are present: (1) accurate description of boundaries and risks, (2) defensive configs/code placed in the right layer, (3) valid flows still work, (4) invalid cases are blocked by the exact expected mechanism. A single Console error, a tool score, or header presence alone does not prove security.

To self-assess progress:

- **Level 1 – Identify:** name and distinguish origin, site, SOP, CORS, cookie flags, CSP, and framing.
- **Level 2 – Explain:** predict which requests are sent, which responses JS can read, which cookies may attach, and where the browser will block.
- **Level 3 – Implement:** fix code and configurations defending against XSS, CSRF, clickjacking; prove valid flows remain unbroken.
- **Level 4 – Analyze:** build threat models, evaluate limits of each control, uncover misconfigurations via DevTools, and propose regression tests.

## 8. Review Order and Further Extensions

When a difficult scenario appears, use the following six-question process: **(1)** which data/action needs protection; **(2)** which origin/site initiates the request or runs the code; **(3)** what can the browser send; **(4)** what does the browser allow reading, executing, or embedding; **(5)** does the server check authentication, authorization, and valid intent; **(6)** what test evidence confirms the mechanism worked?

After completing the core roadmap, you can study deeper topics: cookie partitioning and evolving third-party cookie policies; Service Workers and origin scope; storage partitioning; frontend supply-chain/dependency risks; XS-Leaks; and deployment details of cross-origin isolation for applications needing special capabilities. These are advanced topics best studied on a solid foundation of origin, cookies, response read access, and browser policy enforcement.

**Bottom line of the roadmap:** browser security is the ability to describe and verify **boundaries**. SOP/CORS govern how origins interact; cookies/CSRF govern session-bearing requests; XSS/CSP/Trusted Types protect code-execution paths; clickjacking defenses and isolation headers protect display contexts; and authentication, authorization, and business checks must always be enforced on the server side.
