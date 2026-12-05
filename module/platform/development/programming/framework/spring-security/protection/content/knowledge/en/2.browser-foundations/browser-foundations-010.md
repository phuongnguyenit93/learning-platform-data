# Threats from In-Page Code and Externally Initiated Requests

## Lesson Objectives

In a web application, two behaviors that look similar from the outside have **very different privilege boundaries**:

1. **Code running directly inside the application page**, such as first-party JavaScript, embedded third-party libraries, or code injected via a **Cross-Site Scripting (XSS)** vulnerability.
2. **Code or pages on another website** attempting to trigger requests to the application, such as POST forms, navigations, resource loads, or cross-origin fetches. This group relates to **Cross-Site Request Forgery (CSRF)**, clickjacking, and certain information leaks via browser behavior.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Learners apply this knowledge to HTTP and browser defense layers in Spring Security—**CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection**—on both **Servlet** and **Reactive/WebFlux**.

After this lesson, you can:

1. Analyze **the execution origin of JavaScript** and the privileges it holds over the DOM, cookies, storage, and same-origin APIs.
2. Distinguish XSS and CSRF by **point of origin, data-reading privileges, request-sending capability, how credentials are used, and defensive measures**.
3. Explain why **HttpOnly, SameSite, SOP, and CORS** are useful yet cannot replace one another.
4. Identify risks from **third-party scripts, compromised dependencies, iframes, postMessage, clickjacking, and client-side CSRF**.
5. Apply defense in depth: **output encoding, safe DOM APIs, CSP, Trusted Types, CSRF tokens, Origin/Fetch Metadata, cookie flags, authentication, and authorization**.
6. Configure HTTP protection on **Spring Security Servlet/WebFlux**, and test using DevTools, browsers, and Spring Security testing tools.

## 1. Two Origins of an HTTP Request

Suppose an application has:

~~~text
Application:     https://app.example.com
Session API:     https://api.example.com
External site:   https://outside.test
~~~

In the first scenario, the user is on **app.example.com** and the page loads a JavaScript snippet. If that script executes as code of the application document, it possesses broad capabilities within **the page's origin**.

In the second scenario, the user opens **outside.test**; code there attempts to issue requests to app.example.com or api.example.com. The browser applies the **Same-Origin Policy (SOP)**, **CORS**, **SameSite** cookies, and other policies, yet legitimate ways to initiate requests via links, forms, and embedded resources still exist.

~~~mermaid
flowchart LR
    subgraph A["Code executing inside app.example.com"]
      X["First-party JS / XSS / third-party script"]
      D["DOM + storage in page origin"]
      F["Fetch/API with page privileges"]
      X --> D
      X --> F
    end
    subgraph B["Page outside.test"]
      E["HTML form / navigation / fetch / iframe"]
      P["Browser policies: SOP, CORS, SameSite"]
      E --> P
    end
    F --> API["Spring Security API"]
    P --> API
    API --> C["Authentication + Authorization + CSRF + business checks"]
~~~

The diagram does not mean defense layers apply to only one side. For instance, an XSS script can leverage session cookies to send requests; a cross-site request can also exploit an endpoint with unsafe data handling.

### 1.1. Foundational Comparison Table

| Criterion | Code running inside the application's origin | External page initiating cross-origin/cross-site requests |
| --- | --- | --- |
| **Can read the application page's DOM?** | Generally yes, if executing in the same document/origin and not isolated by sandbox/isolated world. | Cannot read cross-origin DOM arbitrarily under SOP. |
| **Read the application origin's localStorage/IndexedDB?** | Generally yes via that origin's APIs, if running in a privileged context. | Cannot directly read cross-origin storage areas. |
| **Read HttpOnly cookies via document.cookie?** | No. | No. |
| **Send requests using session cookies?** | Yes; browser attaches cookies automatically when conditions match. | Possible in certain contexts, depending on SameSite, request type, and cookie policy. |
| **Read responses from the application origin's API?** | Can read same-origin responses; calling another origin's API requires CORS with fetch/XHR. | Restricted by SOP/CORS when cross-origin. |
| **Attach a Bearer token held in app JS?** | Possible if the script accesses the token or intercepts token usage flows. | Generally has no access to tokens in another origin's JS/storage. |
| **Typical threats** | XSS, supply-chain compromise, script privilege abuse, data theft, or unauthorized actions. | CSRF, clickjacking, XS-Leaks, navigation-flow manipulation. |
| **Core defenses** | Prevent injection, output encoding, safe DOM APIs, CSP/Trusted Types, dependency control. | CSRF tokens, authorization, SameSite cookies, Origin/Fetch Metadata, frame-ancestors; never rely on CORS alone. |

**No layer in this table authenticates the user on its own.** Even when a request originates from the same origin, the server must still authenticate credentials, authorize resources, and verify sensitive operations.

## 2. What Privileges Does "In-Page" JavaScript Have?

In the standard web model, JavaScript embedded via a **script** element in a document executes within **that document's origin context**, even when the script file is loaded from another host/CDN, unless a special isolation mechanism is used.

Example page:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script src="https://cdn.example.net/ui/widget.js"></script>
</head>
<body>
  <main id="profile"></main>
</body>
</html>
~~~

If widget.js loads and executes as a normal script in **https://app.example.com**, it has the privileges of code running inside app.example.com's document. Do not assume that because the JavaScript file resides on cdn.example.net, it is **automatically restricted to accessing only cdn.example.net's data**.

Depending on page structure, that code can:

- Read or modify most accessible DOM in the document.
- Read localStorage and sessionStorage of the page's origin when APIs permit.
- Make same-origin requests and read responses with the page's privileges.
- Call cross-origin APIs; if allowed by CORS, read response data.
- When matching session cookies exist, cause the browser to **automatically attach HttpOnly cookies** to requests even though the script cannot read the cookie value.
- Observe values entered into forms on the page or intercept UI events.

**Privileges here are script privileges in the browser, not server-side business permissions.** If a user lacks permission to change roles, a JavaScript request attempting to change roles must still be rejected by the server.

### 2.1. Why Is XSS Dangerous Even with HttpOnly Cookies?

Suppose the application has a cookie:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

An XSS script cannot use document.cookie to read the HttpOnly cookie's value. Yet if it runs inside a legitimate page, it can try:

~~~javascript
// Simulating a call made by same-origin code.
// The server must still enforce authorization and CSRF per configuration.
const response = await fetch("/api/me", {
  credentials: "same-origin"
});
~~~

The browser can send the valid cookie; the script receives the same-origin response if permitted. The script does not need to know the session ID to act within the active session. It can also locate or use CSRF tokens that the legitimate page itself was authorized to receive.

Therefore:

> **HttpOnly reduces the risk of directly reading session IDs; it does not render same-origin XSS code harmless.**

Nor should you conclude "CSRF tokens prevent XSS": if an attacker can execute scripts directly within the trusted origin, many anti-CSRF mechanisms designed to distinguish external sites from the legitimate site can be bypassed in that context.

### 2.2. Cookies Do Not Mean Every Request Carries Credentials

When calling a cross-origin API like **https://api.example.com**, fetch defaults to **credentials: same-origin** and does not automatically attach API cookies to cross-origin requests. A legitimate frontend must choose **credentials: include** when the model allows:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

Cookies must also satisfy Domain/Path/Secure/SameSite and browser policies. For JavaScript at app.example.com to read a credentialed cross-origin API response, the server must grant **matching CORS permission**. Even when loaded from a CDN, the script still uses **the document's origin** as the source origin for fetch.

### 2.3. Same-Origin Code and Iframe Boundaries

Not all code on the same screen shares the same privileges:

- **Direct scripts** in a document or loaded via normal script src generally run in the document's context.
- **Cross-origin iframes** have a document with their own origin; scripts inside an iframe normally cannot directly read a cross-origin parent's DOM.
- **Sandboxed iframes** can further restrict script execution, form submission, navigation, or origin depending on sandbox flags.
- **Browser extensions** have their own permission model and should not be treated as equivalent to ordinary website scripts.
- **Dedicated workers/service workers** have execution environments and APIs distinct from documents; privileges depend on origin, scope, and corresponding policies.

Isolation design must consider the **actual execution context**, not merely the domain of the downloaded file.

## 3. XSS: When Untrusted Data Becomes Executable Code

**Cross-Site Scripting (XSS)** occurs when an application allows untrusted data to be interpreted as script or executable content within a trusted page context.

Three common types:

| Type | Mechanism | Example data sources |
| --- | --- | --- |
| **Reflected XSS** | Request data is reflected into an HTML response unsafely. | Search parameters, queries, error messages. |
| **Stored XSS** | Payload is persisted and rendered on subsequent views. | Comments, bios, filenames, user-entered content. |
| **DOM-based XSS** | Client-side JavaScript passes untrusted data into a **DOM sink** that interprets HTML/code. | location.search/hash, postMessage, API responses, localStorage. |

These describe **data flow paths**, not three distinct browser privilege models. Once data is interpreted as script inside the application's origin, the impact can be similar.

### 3.1. Example of a Dangerous DOM Sink

The following code is an **unsafe** example:

~~~javascript
const search = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#search-title").innerHTML =
  "Search results: " + search;
~~~

If q contains markup, innerHTML can turn the input into HTML elements and unwanted execution behaviors depending on content. Users only provide a search keyword; **never let URL parameters control DOM structure**.

Proper handling when only displaying text:

~~~javascript
const search = new URLSearchParams(location.search).get("q") ?? "";

document.querySelector("#search-title").textContent =
  "Search results: " + search;
~~~

textContent treats the string as **plain text**, not parsing it as HTML. This is an example of a **safe sink** for normal text display.

### 3.2. Output Encoding Context Determines the Defense

There is no single "escape everything" function that works correctly everywhere:

| Output context | Defensive approach |
| --- | --- |
| Text inside HTML | Use a template engine with auto-escaping or DOM textContent. |
| HTML attribute values | Use setAttribute/proper DOM properties, validate attribute names and values; avoid building attributes via string concatenation. |
| URLs in href/src | Restrict allowed URL schemes, normalize, and validate targets; disallow dangerous schemes like javascript: in navigation targets. |
| JavaScript script contents | Avoid embedding arbitrary data in script source; pass JSON/data attributes safely with appropriate CSP. |
| CSS or styles | Never concatenate untrusted CSS directly; use safe APIs and property/value allowlists. |
| User-formatted HTML | Use a maintained **HTML sanitizer** configured with an allowlist; text escaping alone will not suffice if markup must be preserved. |

Avoid inventing ad-hoc regex filters because HTML, URLs, and JavaScript have many equivalent representations. Identify the **data source, transmission path, sink location, and output context**.

### 3.3. Server-Rendered Example with Thymeleaf

In a Spring MVC application, a template rendering a user-entered nickname:

~~~html
<p th:text="${nickname}">Display name</p>
~~~

Thymeleaf **th:text** renders content with proper text escaping. Using **th:utext** renders unescaped HTML, so use it only when content is trusted or already sanitized according to policy.

For React, Vue, Angular, or other template engines, understand their default escaping rules and be cautious with APIs that intentionally insert raw HTML, such as for WYSIWYG content.

### 3.4. Risks Beyond Visible HTML

XSS can arise from less obvious sources:

- User-supplied product names, author names, or filenames.
- Content from an API that the frontend considers "internal" yet actually contains another user's input.
- Data stored in localStorage/sessionStorage and fed into innerHTML on a later page load.
- **postMessage** receiving data from another iframe/website without verifying event.origin.
- User-uploaded Markdown/HTML or SVG embedded without isolation.
- Error pages, ops dashboards, or admin screens displaying unescaped input logs.

**Server-side validation remains necessary**, yet does not replace context-aware output encoding or safe DOM APIs. Validation checks business data validity; encoding and sandboxing control how data enters parsers/execution.

## 4. Third-Party Scripts and Supply-Chain Risk

A development team may add libraries, analytics, chat widgets, or script files from a CDN. When loaded via standard script embedding, the code is **granted execution privileges in the page's context**, not merely those of the file's hosting origin.

### 4.1. Risks When Scripts Change Unexpectedly

If a legitimate script host is compromised, a dependency is tampered with, or a release is poisoned, the browser can run unwanted code on the application page itself.

Possible actions depend on privileges and UI:

- Reading information displayed in the DOM and client-side storage.
- Monitoring interactions or user inputs on the page.
- Sending requests with the active session per cookie/API rules.
- Altering links, forms, or displayed content to deceive users.
- Making network requests to external targets if browser policies permit.

This is a **code trust risk**, not merely a CORS risk. CORS does not turn a CDN script loaded via standard script src into a "guest script restricted to CDN data only".

### 4.2. Mitigations

- **Minimize dependencies and third-party scripts** on pages handling sensitive data.
- **Pin versions** and control update pipelines and release sources.
- Use **Subresource Integrity (SRI)** for suitable static assets to detect content modified from the accepted hash.
- Configure **CSP script-src** to restrict allowed script sources and avoid allowing arbitrary inline scripts.
- Place untrusted widgets inside **sandboxed cross-origin iframes** rather than running scripts directly, if functional requirements allow.
- Control widget permissions, data channels, and which origins the widget may communicate with.

Illustrative SRI structure:

~~~html
<script
  src="https://cdn.example.net/library/v1.2.3/app.min.js"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_HASH"
  crossorigin="anonymous"></script>
~~~

The hash string above is **only a placeholder**, not a valid hash to run. In production, generate the real hash of the audited file; if the hash mismatches, the browser rejects the asset. Evaluate SRI together with CORS on cross-origin assets and CDN configuration.

**SRI does not protect against all supply-chain risks**: if you intentionally upgrade to a compromised version and update the hash alongside it, SRI still matches. It primarily detects when downloaded content differs from the approved content.

## 5. CSP, Trusted Types, and Defense in Depth Against In-Page Code

**Content-Security-Policy (CSP)** is a response header that helps browsers restrict allowed resource types, scripts, connections, and framing. It is a **damage-mitigation and preventive support layer**, not a replacement for eliminating XSS at the source.

### 5.1. An Illustrative CSP

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
~~~

This policy illustrates:

- **default-src 'self'**: fallback for several resource types if a dedicated directive is omitted.
- **script-src 'self'**: restricts script sources to the same origin, disallowing inline scripts by default unless permitted appropriately.
- **object-src 'none'**: blocks unnecessary dangerous plugins/objects.
- **base-uri 'self'**: restricts how base URLs may be declared.
- **frame-ancestors 'none'**: forbids other websites from embedding this document in an iframe (in CSP-supporting browsers).
- **form-action 'self'**: restricts URLs to which forms in the document may submit.

This example may not fit every SPA, because apps often need to fetch cross-origin APIs or load CDN scripts. Design **connect-src, img-src, style-src, script-src** around the actual destinations needed.

**Do not simply add 'unsafe-inline' to silence CSP errors** without evaluating the risk. When inline scripts are necessary, prefer **nonces or hashes** suited to the architecture alongside strict script management.

### 5.2. CSP Report-Only for Controlled Rollout

Policies can be tested with the response header:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'
~~~

Report-only observes violations before enforcement, yet **does not block** like an enforcing Content-Security-Policy. Report collection must avoid exposing sensitive data and cap log volume.

Before switching to enforcing CSP, test login, checkout, widgets, lazy-loading, and varied network flows. An incompatible CSP can break app features even while the backend works fine.

### 5.3. Trusted Types for DOM XSS

**Trusted Types** is a browser mechanism that helps restrict passing raw strings into dangerous DOM sinks. For example, a CSP can require Trusted Types at sinks:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
~~~

This adds protection in supporting browsers; support levels and code migration requirements vary by environment. Do not enable this header expecting legacy innerHTML calls to keep working unmodified. Design **policies producing TrustedHTML/TrustedScriptURL properly**, and prefer avoiding dangerous sinks whenever unnecessary.

Trusted Types does not replace URL validation, output encoding, and HTML sanitization; it forces usage of sensitive sinks through explicitly governed interfaces.

### 5.4. Complementary Security Headers

- **X-Content-Type-Options: nosniff** reduces the risk of browsers MIME-sniffing applicable resources unexpectedly.
- **Strict-Transport-Security (HSTS)** helps browsers prefer HTTPS for hosts with a known policy, yet does not directly address XSS or CSRF.
- **Content-Security-Policy: frame-ancestors** and **X-Frame-Options** reduce clickjacking risk by restricting page framing.
- **Referrer-Policy** limits source URL information sent via Referer.
- Cross-origin isolation policies such as **CORP/COOP/COEP** serve distinct purposes and should be evaluated against application architecture.

None of these headers allow skipping **authentication, authorization, CSRF tokens, data validation, or session management**.

## 6. Externally Initiated Requests: Being Able to Send Does Not Mean Being Able to Read

Suppose a user is logged into **https://bank.example**, while an externally controlled page runs at **https://outside.test**. The external page generally cannot read the bank's DOM or localStorage due to the **Same-Origin Policy**, yet can still trigger certain network activities toward the bank:

- Navigating the browser to another URL via a link.
- Creating an **HTML form** with action pointing to the target URL.
- Embedding images, stylesheets, or iframes if the browser and resource policies allow.
- Attempting **cross-origin fetch/XHR**; sending and reading are governed by CORS and request mode conditions.

That is why **SOP does not mean every cross-origin request is blocked**.

### 6.1. Distinguishing Sending Requests from Reading Responses

| Mechanism | Can trigger cross-origin requests? | Can read response body/DOM from another origin? |
| --- | --- | --- |
| **Top-level navigation via link** | Usually yes | Source page cannot read cross-origin target page's DOM. |
| **HTML form GET/POST** | Usually yes per form rules | Source page cannot automatically read another origin's response. |
| **img, stylesheet, script src** | Many resource types can load cross-origin, depending on policy | Data-reading capability and load behavior vary by resource type; do not assume arbitrary content reading. |
| **Cross-origin iframe** | Can embed unless blocked by frame policy | SOP restricts cross-origin DOM interaction. |
| **fetch/XHR CORS** | Can send directly or after preflight | Response readable only if CORS allows; a sent request does not guarantee readable response. |

**HTTP authentication and session cookies can be automatically attached by the browser** under matching conditions. Therefore the server must verify request intent on state-changing operations.

### 6.2. Form POST Differs from JSON Fetch

A standard form:

~~~html
<form action="https://bank.example/api/transfer" method="POST">
  <input type="hidden" name="destination" value="demo-destination">
  <input type="hidden" name="amount" value="100">
  <button type="submit">Confirm</button>
</form>
~~~

can send a request with Content-Type **application/x-www-form-urlencoded** without going through a CORS preflight like a JSON POST with custom headers.

Conversely, JavaScript sending a JSON POST with an anti-CSRF header to a cross-origin API:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

normally causes the browser to send an **OPTIONS preflight** before POST. In this example, **csrfToken must be validly issued by the application**; an arbitrary string will not pass real CSRF checks.

**Preflight does not protect every request type**. An attacker does not need to make the browser send a JSON POST if the endpoint accepts a form POST producing the same side effect. Thus, **enforcing JSON Content-Type** can be a supplementary defense when handled strictly, yet should never be the sole CSRF defense.

### 6.3. CORS Grants Response Read Permission, Not Business Permissions

When frontend **https://app.example.com** needs to read responses from API **https://api.example.com**, the API may return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

This tells the browser that scripts from the allowed origin may read credentialed responses under applicable rules. However:

- CORS does not authenticate the user or validate CSRF tokens.
- CORS does not force cookies to be sent; cookies still follow SameSite and other rules.
- When responses use credentials, never combine **Access-Control-Allow-Origin: *** with **Access-Control-Allow-Credentials: true**.
- A non-browser HTTP client can send requests directly and read responses **without SOP/CORS enforcement** as in a browser.

Never use Origin sent to the server as an identity token. Origin helps assess browser context; it does not replace authentication and authorization.

## 7. CSRF: Borrowing the User's Session Without Knowing the Session ID

**Cross-Site Request Forgery (CSRF)** typically exploits the browser's **automatic credential attachment** (such as session cookies) on matching requests. The attacker does not necessarily read the response or know the cookie value.

A typical flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant E as outside.test
    participant S as Spring Application
    U->>B: Log into bank
    B->>S: POST /login
    S-->>B: Set-Cookie: session=opaque; Secure; HttpOnly; SameSite=Lax
    U->>E: Open external website
    E->>B: Trigger request to bank
    B->>B: Apply cookie policy/SameSite
    B->>S: Actual request (may carry cookie if allowed)
    S->>S: Check CSRF, authentication, authorization
    S-->>B: Accept or reject action
~~~

Key differences from XSS:

- The attacker normally controls **another origin/site**, rather than executing code within the target application's origin.
- The browser decides on its own whether to attach cookies.
- SOP may block reading the response, yet **does not automatically stop every request with side effects from reaching the server**.
- CSRF tokens and additional server checks verify that state-changing requests originated from valid application flows.

### 7.1. SameSite Reduces Risk, Yet Does Not Replace CSRF

| Cookie SameSite | Typical behavior | Defensive implication |
| --- | --- | --- |
| **Strict** | Not sent in regular cross-site contexts | Mitigates many cross-site CSRFs, yet does not block untrusted **same-site** sources. |
| **Lax** | Restricts many cross-site requests like regular POST forms; typically sent on **top-level GET navigations** | GET must never perform state-changing operations. |
| **None; Secure** | Can be sent in cross-site contexts if other cookie policies allow | Expands CSRF surface in auto-sent cookie models; matching defenses required. |

Many browsers apply a Lax-like default to cookies without SameSite; some have short-term compatibility exceptions for newly created cookies. Never rely on defaults instead of an explicit CSRF policy.

**Same-site differs from same-origin**: https://blog.example.com and https://api.example.com are typically same-site yet cross-origin. If one subdomain is controlled by an untrusted party, requests from that subdomain may still count as same-site for cookie sending.

### 7.2. GET Must Never Perform State-Changing Operations

SameSite=Lax cookies can be sent when a user clicks a top-level GET navigation link from outside.test to the application. Therefore endpoints like:

~~~text
GET /api/orders/42/cancel
GET /transfer?amount=100
GET /logout
~~~

are risky designs if they actually alter state. HTTP methods considered **safe**, such as GET and HEAD, must retain pure query semantics; never use them to cancel orders, change passwords, transfer money, or invalidate sessions.

State-changing methods **POST, PUT, PATCH, DELETE** require authentication, authorization, and CSRF protection when using automatically sent credentials in a session model.

### 7.3. CSRF Tokens and Session Cookies Serve Different Roles

The session cookie identifies the session; the CSRF token is **supplementary proof** issued and verified by the application for state-changing requests.

Example valid request per application mechanism:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: __Host-session=opaque-session-id
Content-Type: application/json
X-CSRF-TOKEN: token-issued-for-this-flow

{"productId":42}
~~~

The server must verify the actual token, not merely check that the X-CSRF-TOKEN header exists. Tokens can be passed in form fields or request headers depending on mechanism, and may need rotation after login/logout or session rotation.

**CSRF tokens do not grant resource ownership permissions**. A user holding a valid token still must not modify another user's order without permission.

### 7.4. Login CSRF and Logout CSRF

CSRF is not limited to payments. Other sensitive flows include:

- **Login CSRF**: an external actor tries to force the victim into an unintended account session or manipulate login state to trick the user.
- **Logout CSRF**: an external actor triggers unintended logout when an application has an easily invoked state-changing endpoint.
- **Changing email, password, or security settings**: if requests carry auto-sent cookies without CSRF/re-authentication checks, impact can be severe.
- **OAuth2/OIDC login flows**: require **state**, PKCE, or flow-binding protections suited to each flow; do not assume a business-form CSRF token replaces protocol-level protections.

In Spring Security using sessions, **keep default CSRF protection** and integrate proper token issuance. Never turn GET /logout into a side-effect operation just so the frontend can use an anchor link.

## 8. Client-Side CSRF: Legitimate Code Steered to Send the Wrong Request

A case to distinguish from classic form CSRF is **client-side CSRF**. An attacker does not necessarily inject new JavaScript into the app. Instead, the attacker influences a value that **legitimate frontend code** uses to decide which API to call.

Example of **unsafe** frontend logic:

~~~javascript
const params = new URLSearchParams(location.search);
const action = params.get("action");

if (action) {
  await fetch("/api/" + action, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "X-CSRF-TOKEN": currentCsrfToken
    }
  });
}
~~~

Here **currentCsrfToken** is a valid token the frontend received through the app's flow. The flaw is not that the attacker stole the token: the attacker can manipulate the **action** query parameter in the URL so **the legitimate page's own script** sends a request to an unintended path. This example is for defensive analysis; never use untrusted URL parameters to execute real transactions.

A safer design:

~~~javascript
const params = new URLSearchParams(location.search);
const action = params.get("action");

const readOnlyActions = new Map([
  ["show-order", "/api/orders/current"],
  ["show-profile", "/api/me"]
]);

const target = readOnlyActions.get(action);

if (target) {
  const response = await fetch(target, {
    method: "GET",
    credentials: "same-origin"
  });
  // Process authenticated and authorized data from the server.
}
~~~

State-changing actions must be initiated via **trusted UI/condition flows**, with appropriate confirmation steps, CSRF protection, and server-side authorization; never construct sensitive URLs/methods by concatenating input directly from location, postMessage, or untrusted data.

### 8.1. Why Both CSP and CSRF Tokens Can Still Fall Short

- **CSP** restricts which script sources may execute, yet the script in the example is **the application's own legitimate code**, so CSP cannot automatically detect that it is using dangerous input.
- **CSRF tokens** may be attached by legitimate code to the request, so token validation may not detect that the action was steered by an untrusted parameter.
- **SameSite** offers little help when the request is issued by the app's own script on the same origin.
- The server must still enforce authorization and business-state checks; the client must restrict data controlling sensitive requests.

Client-side CSRF shows why we must care not only about **who can run code**, but also **which data steers that legitimate code**.

## 9. Clickjacking: Tricking Users into UI Actions

**Clickjacking** (or *UI redressing*) is when an external page embeds or overlays the target application's UI so the user performs an unintended click.

A cross-origin iframe is still blocked by SOP from having the external page read its internal DOM. However, if the target page **allows embedding**, the external page can arrange layout/overlays around the iframe to trick the user into clicking a button inside the embedded content.

The crucial defense layer is **whether the page allows framing**, not CORS:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

For pages that must be embedded by a trusted partner, use **frame-ancestors** with a specific origin allowlist instead of none, while considering limiting functionality inside embedded views. **X-Frame-Options** has limited options and does not replace all capabilities of CSP frame-ancestors.

**Frame policy does not replace CSRF or authorization**: it prevents a specific framing scenario, yet does not prove every state-changing request was intentionally initiated by the user.

### 9.1. Iframes and postMessage

To communicate between a parent and a cross-origin iframe, use **postMessage** with proper two-way validation:

~~~javascript
// Inside parent app.example.com, send only to the known origin.
const iframe = document.querySelector("#partner-frame");

iframe.contentWindow.postMessage(
  { type: "REQUEST_STATUS" },
  "https://partner.example.net"
);
~~~

The receiver must validate the message origin and data shape:

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://partner.example.net") {
    return;
  }

  if (event.data?.type === "STATUS_UPDATED") {
    renderStatusText(event.data.status);
  }
});
~~~

**renderStatusText()** is an assumed app function that must render content safely (e.g. textContent when only text is needed). Never trust event.data solely because event.origin matches; still validate schema and value bounds.

In real applications, clarify **who is parent, who is iframe, and the exact origins of sender and receiver**, checking event.source when appropriate. **Never use targetOrigin "*" for sensitive data** when the destination origin is known.

## 10. XS-Leaks: SOP Blocks Direct Reads, Yet Side Channels Remain

**Cross-Site Leaks (XS-Leaks)** encompass techniques that infer certain states from another website through observable browser signals—such as differences in load status, navigation, timing, or rendering behavior in specific contexts.

Do not equate XS-Leaks with the external page **directly reading JSON bodies**: SOP normally blocks that. The risk lies in the application producing **observable behavioral differences correlated with sensitive data** that an external page can infer.

Mitigations to evaluate per feature:

- Avoid designing endpoints whose behavior distinctly leaks secret states in embedded or cross-site navigation contexts.
- Use **SameSite cookies** and restrict cross-site credentials when appropriate.
- Consider **Fetch Metadata** to restrict unwanted cross-site request types.
- Use **Cross-Origin-Resource-Policy (CORP)**, **Cross-Origin-Opener-Policy (COOP)**, and **Cross-Origin-Embedder-Policy (COEP)** where suited to your resource isolation model.
- Control **frame-ancestors**, caching, and responses containing private data.
- Avoid leaking sensitive info in URLs, response headers, or unnecessary redirect behavior.

These policies have different scopes and trade-offs; do not enable all of them in production without testing integrations, iframes, OAuth2 logins, and asset loading.

## 11. Summary of Defense Layers

| Risk | Primary defense layers | What those layers cannot do alone |
| --- | --- | --- |
| **Reflected/stored/DOM XSS** | Context-aware output encoding, safe DOM APIs, proper HTML sanitizer, CSP, and Trusted Types. | HttpOnly cookies do not stop XSS scripts from calling APIs. |
| **Compromised CDN script/dependency** | Dependency control, update review, SRI, CSP, iframe isolation where applicable. | CORS does not sandbox scripts embedded into the document. |
| **CSRF with session cookies** | CSRF tokens, SameSite, proper HTTP methods, authentication/authorization; Origin/Fetch Metadata as supplements. | CORS only restricts cross-origin response reads; does not block all form POSTs. |
| **Client-side CSRF** | Never let untrusted input determine sensitive URLs/methods; action allowlists, confirmation, server-side authorization. | CSRF tokens can be attached by legitimate script to steered requests. |
| **Clickjacking** | CSP frame-ancestors, X-Frame-Options, sensitive UI design with proper confirmation. | SOP does not stop framing or manipulating context outside the iframe. |
| **XS-Leaks** | Reduce side channels, resource isolation, SameSite, Fetch Metadata, proper cache policies. | SOP does not eliminate all indirectly observable signals. |
| **Session loss/ID exposure** | HTTPS/HSTS, Secure/HttpOnly/SameSite, session rotation, server-side invalidation, session lifetimes. | Cookie flags do not replace authentication, authorization, or XSS fixes. |
| **Unauthorized resource access** | Authentication, per-resource/tenant/object authorization. | Origin/CORS/CSRF tokens do not prove the user holds that permission. |

**Effective security is defense in depth**, yet you must understand exactly which layer solves which problem. Never cite a single header to declare an application immune to XSS or CSRF.

## 12. Configuring Spring Security Servlet

The example below targets **Spring Security 6.x with Spring MVC/Servlet**. Suppose the application has server-rendered pages on a trusted origin and APIs under **/api/**, while also accepting CORS requests from a frontend at **https://app.example.com** when the architecture permits.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletBrowserProtectionConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; " +
                                        "script-src 'self'; " +
                                        "connect-src 'self' https://api.example.com; " +
                                        "object-src 'none'; " +
                                        "base-uri 'self'; " +
                                        "frame-ancestors 'none'; " +
                                        "form-action 'self'")))
                // Do not disable CSRF: protects state-changing methods by default.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "Authorization"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This configuration illustrates **three separate layers**:

1. **CORS** restricts which origins/methods/headers cross-origin browsers may read or use under CORS rules.
2. **CSRF** stays active by default for state-changing operations in session/cookie applications.
3. **CSP** restricts how HTML documents served by this application may load scripts, make connections, and be framed.

**Key point:** CSP is a policy of **the document receiving the response containing CSP**. If the UI is served entirely by **https://app.example.com**, while the Spring app at **https://api.example.com** only returns JSON, then CSP attached to the API's JSON responses **does not automatically enforce script-src on app.example.com's HTML pages**. CSP must be configured where the **HTML/frontend pages** are served, or at a reverse proxy/gateway controlling those responses.

### 12.1. CSP Must Be Tuned to the Actual Frontend

The **script-src 'self'** policy in the example will not allow external scripts or inline scripts without a compatible mechanism. If the frontend requires CDN libraries, nonces/hashes, or embedded widgets, design an allowlist and test carefully.

Do not use **script-src *** or **'unsafe-inline'** as a temporary fix without assessing risk. A good CSP reduces risk while staying compatible with legitimate features; start with report-only when auditing large apps.

Although the CSP config has **frame-ancestors 'none'**, an app may legitimately need embedding. In that case adjust to a real origin allowlist rather than opening arbitrarily. X-Frame-Options can be used for legacy compatibility contexts; test policies in target browsers.

### 12.2. Session Cookies and CSRF Must Work Together

For Servlet applications using session cookies, configure cookie attributes in Spring Boot when deploying over HTTPS:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        path: /
        secure: true
        http-only: true
        same-site: lax
~~~

The name **__Host-session** requires the cookie to have **Secure**, **Path=/**, and no Domain. Avoid broad cookie domains unless necessary, especially when untrusted subdomains exist.

This cookie configuration **does not replace** issuing and checking CSRF tokens. For SPAs needing to send POST/PUT/PATCH/DELETE, design an endpoint or mechanism to obtain valid CSRF tokens compatible with **Spring Security's CSRF repository** and token request handler.

### 12.3. Issuing CSRF Tokens to the Frontend in a Controlled Manner

With Spring MVC, an example endpoint showing how to expose the token from the existing CSRF mechanism:

~~~java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(CsrfToken csrfToken) {
        return Map.of(
                "headerName", csrfToken.getHeaderName(),
                "token", csrfToken.getToken());
    }
}
~~~

This is a token-issuance pattern so a legitimate frontend can retrieve the token via a **permission- and CORS-controlled response**. This endpoint must sit inside a properly configured session/CSRF flow; in modern Spring Security pay attention to **deferred tokens**, token masking/encoding to mitigate BREACH, and refreshing tokens after authentication or logout where needed.

Do not expose tokens to all external websites via credentialed CORS. Restrict allowed origins and avoid unintended caching of sensitive token responses. Receiving a valid token grants no extra business permissions; authorization is still required on every endpoint.

### 12.4. Session Fixation Protection and Logout

After login, Spring Security provides **session fixation** protection suited to the stack and configuration. A session-based application also needs:

- Unpredictable session IDs protected via HTTPS and HttpOnly.
- Server-side session lifetime independent of cookie expiry.
- Invalidating the session on logout, not just deleting the cookie.
- Limiting session privileges and checking authorization on every resource.
- Accounting for refresh/remember-me tokens if the system uses long-lived authentication.

Never create a state-changing GET /logout just for anchor-link convenience. When CSRF protects logout, the frontend must use a valid method with a token.

## 13. Configuring Spring Security Reactive/WebFlux

In WebFlux, use **SecurityWebFilterChain**, **ServerHttpSecurity**, and CORS sources from **org.springframework.web.cors.reactive**.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveBrowserProtectionConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth -> auth
                        .pathMatchers("/public/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; " +
                                        "script-src 'self'; " +
                                        "connect-src 'self' https://api.example.com; " +
                                        "object-src 'none'; " +
                                        "base-uri 'self'; " +
                                        "frame-ancestors 'none'; " +
                                        "form-action 'self'")))
                // Keep default CSRF for WebSession/cookie apps.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "Authorization"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**Similarities:** browsers enforce SOP/CORS, SameSite, CSP, and cookie rules identically whether the backend is Servlet or Reactive. CSRF still matters whenever WebSession/cookies can be sent automatically.

**Differences:** WebFlux has WebSession, a reactive filter chain, and publisher-based token exposure distinct from Servlet; never mix Servlet CorsConfigurationSource classes into Reactive. Configure session cookies, CSRF repository, and token issuance **compatibly with WebFlux** if the frontend uses cookies.

The CSP example here likewise protects **only documents actually served by WebFlux responses**. If the API returns JSON while HTML lives on another host, CSP must be deployed on that frontend host.

### 13.1. Do Not Block Preflight as a Session-Requiring Request

With cross-origin frontend/API, a JSON POST with X-CSRF-TOKEN usually triggers an **OPTIONS preflight**:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Preflight usually **carries no session cookie**. CORS must run before filters that might return 401/403 simply because no session is present. The actual POST sent after preflight must still pass CSRF token, authentication, and authorization checks.

Do not open all APIs to anonymous access to fix OPTIONS errors; let only the CORS handler evaluate valid preflights.

## 14. Testing Boundaries: Was the Request Sent or Did the Browser Block Reading?

A test plan must observe both **browser behavior** and **server-side business state**. Never look solely at Console errors.

### 14.1. Testing DOM Injection Safely

In a test environment, create a string containing markup without needing a data-theft payload:

~~~javascript
const testText = "<strong>Text that must not be interpreted as HTML</strong>";

document.querySelector("#result").textContent = testText;
~~~

Expected result: the browser renders the literal characters of the string without creating a new strong element from untrusted data.

If the app must support user HTML, test the sanitizer with tricky inputs such as attributes, URL schemes, SVG/MathML, and nested markup; never feed untrusted data directly into innerHTML.

### 14.2. Observing Content-Security-Policy

In DevTools:

1. Open **Network** and select the response of the **HTML document**.
2. Inspect **Content-Security-Policy** or **Content-Security-Policy-Report-Only**.
3. Exercise legitimate UI flows: login, forms, API fetches, widgets, and iframes.
4. Check **Console** for any CSP violation messages and which directive was violated.
5. Determine whether the violation is from an **unapproved source**, inline script, out-of-allowlist API connection, or genuinely invalid behavior.
6. Tune the policy based on clear requirements rather than opening wildcards unconditionally.

**Never use an API's JSON response as proof that the frontend HTML has a proper CSP** when served from different origins.

### 14.3. Observing a POST from an External Origin

A request initiated by an external page may be unreadable in response yet still sent by the browser under certain conditions. In a test environment with a non-destructive endpoint, observe:

- **Origin** if sent by the browser.
- **Sec-Fetch-Site** (same-origin/same-site/cross-site/none), if supported by the browser.
- Whether the request carries **Cookie**, and why the cookie was/was not eligible.
- Whether the method is GET or POST; whether there was an **OPTIONS preflight**.
- Whether the request reached the server or was blocked beforehand by the browser.
- Whether the server rejected it for CSRF, authorization, or a missing endpoint.

Use only environments and data you are authorized to test; never run test forms against real accounts or APIs that could cause unintended actions.

### 14.4. Checking Preflight with curl

In a test API environment:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Change Origin to a disallowed origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://outside.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Verify the API **does not grant CORS with credentials** to origins outside the allowlist. You may see 403 or a response omitting allow headers depending on handling layer.

**curl is not constrained by browser SOP/CORS**, so it cannot prove a JavaScript fetch will be allowed to read the response. Use DevTools and browser tests to confirm the real policy.

### 14.5. MockMvc: Distinguishing CSRF Token and Authentication

With **spring-security-test** and matching Servlet configuration, you can compare POST requests with and without a CSRF token:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersCsrfMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void requestWithInvalidCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void requestWithValidCsrfCanReachController() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42}"))
            .andExpect(status().isCreated());
    }
}
~~~

**Assumptions:** the POST /api/orders endpoint exists, the test user has sufficient permissions, and the controller returns **201 Created** on success. In a real application, status or conditions may differ; adjust assertions to the endpoint contract.

Testing with **.with(csrf())** is a simulation helper from spring-security-test, not guidance for production clients to invent arbitrary tokens. Add tests for unauthenticated users, unauthorized users, and verifying data remains unchanged when requests are rejected.

### 14.6. WebTestClient for Reactive

With WebFlux, spring-security-test supports simulating users and CSRF:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

// webTestClient is a WebTestClient wired to the application and security chain.
webTestClient
    .mutateWith(mockUser("tester"))
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isForbidden();

webTestClient
    .mutateWith(mockUser("tester"))
    .mutateWith(csrf())
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isNoContent();
~~~

This snippet illustrates assertions inside a test, **not a complete test class**. It assumes a valid endpoint, an authorized test user, and a handler returning **204 No Content** after execution. Requests with a valid CSRF token can still be rejected by authorization or business logic.

### 14.7. Diagnostic Matrix

| Symptom | Possibilities to check | Resolution approach |
| --- | --- | --- |
| Code from CDN reads page DOM data. | Embedded script runs in document context, not isolated like an iframe. | Audit script, consider SRI/CSP/iframe sandbox. |
| Cookie has HttpOnly, yet injected code still calls APIs. | HttpOnly does not stop browser from sending cookies or same-origin scripts from calling APIs. | Eliminate XSS, enforce CSP, authorization, business checks. |
| User-entered string becomes interactive HTML. | Unsafe innerHTML/th:utext/DOM sink used. | Use textContent, output encoding, proper sanitizer. |
| Legitimate script executes POST from arbitrary URL query. | Client-side CSRF or untrusted data steering requests. | Allowlist actions, separate mutation flows, server authorization. |
| OPTIONS gets 401/403 before POST. | Preflight blocked by auth/firewall/gateway or denied by CORS policy. | Check CORS config and filter ordering. |
| OPTIONS passes, yet POST gets 403. | Wrong CSRF token, invalid session, or insufficient permissions. | Check actual POST, CSRF repository, and authorization. |
| POST executed, yet JavaScript reports CORS error. | Actual response missing valid CORS headers. | Check POST response; do not retry transactions blindly. |
| Page embedded in unwanted iframe. | Missing frame-ancestors or proper X-Frame-Options. | Configure framing policy and verify legitimate needs. |
| postMessage mutates UI from unfamiliar message. | Missing event.origin/source or data schema validation. | Allowlist origins, validate event.data, use safe DOM sinks. |
| CSP blocks legitimate script. | script-src omits loading method or script used by app. | Check Console, policy, and actual load flow; avoid opening wildcards blindly. |
| CORS is right, yet CSP blocks API fetch. | CSP connect-src disallows target URL. | Adjust CSP on the frontend HTML origin. |
| SameSite=Strict cookie still sent from blog.example.com to same-site API. | Same-site differs from same-origin; subdomain may be untrusted. | Keep CSRF tokens and strict subdomain trust policies. |
| Browser reports "blocked by response" when embedding page. | frame-ancestors, X-Frame-Options, CORP, or other policy. | Read the exact policy type and source/target URLs; do not blame everything on CORS. |

## 15. Scenario Exercises

### Scenario A — Is a CDN Script Isolated to the CDN Origin?

Page https://app.example.com embeds a JavaScript file from https://cdn.example.net via script src. A team member claims that code only has cdn.example.net's privileges and cannot access app.example.com's DOM. Is that true?

**Answer:** No. A script loaded and executed normally in a document runs with the privileges of the **app.example.com** page context unless a dedicated isolation model is used. You must trust the script source, manage dependencies, apply CSP/SRI, and isolate untrusted widgets when needed.

### Scenario B — HttpOnly Cookie Yet XSS Exists

Session cookies have Secure and HttpOnly. An XSS payload executes in the application's origin. It cannot read the cookie via document.cookie—so is the session completely safe?

**Answer:** No. XSS can read DOM data, call APIs using the active session, and observe legitimate responses. HttpOnly limits direct session ID theft, yet does not neutralize all actions of same-origin code.

### Scenario C — Using innerHTML to Render a Username

The frontend fetches displayName from an API and assigns it directly to innerHTML. The API already authenticated the user, so is the data trustworthy to interpret as HTML?

**Answer:** Not by default. DisplayName could have been entered by the user or another source. If displaying plain text, use textContent or the framework's default escaping. API authentication does not make every field safe HTML.

### Scenario D — CORS Blocks External Site from Reading Response

Website outside.test submits a POST form to a payment API. The browser prevents external JavaScript from reading the response due to missing CORS. Is that enough to conclude the API has strong CSRF protection?

**Answer:** No. The form request may already have reached the server and executed the action before response reading was blocked. Verify CSRF tokens, SameSite cookies, authentication, authorization, and HTTP methods.

### Scenario E — SameSite=Lax and GET Link

An application uses SameSite=Lax cookies and has a GET /transfer?amount=100 endpoint that transfers money. A user clicks that link from an external website. Can the cookie be sent?

**Answer:** Possibly. SameSite=Lax usually allows cross-site top-level GET navigations. That is why GET must never be used for transfers, cancellations, or state-changing actions.

### Scenario F — Presence of X-CSRF-TOKEN Header

The server only checks whether POST has an X-CSRF-TOKEN header without comparing the token value against the repository. Is this proper CSRF protection?

**Answer:** No. Checking header presence is not equivalent to verifying a real token issued and bound to a legitimate flow. Use Spring Security's genuine CSRF protection mechanism.

### Scenario G — Sec-Fetch-Site: same-site

A request arrives at the API with Sec-Fetch-Site: same-site and Origin: https://untrusted.example.com. Can the API skip CSRF token validation because it is same-site?

**Answer:** No. An untrusted subdomain can share a registrable domain with the API. Sec-Fetch-Site is only a browser-assisted signal, not proof of identity or permission to act.

### Scenario H — CSP on JSON API

Frontend is at https://app.example.com, API is at https://api.example.com. The API adds CSP script-src 'self' to every JSON response. Can you conclude the HTML page at app.example.com is protected by CSP?

**Answer:** No. CSP applies to the document/response processed by the browser; CSP on a cross-origin JSON API does not automatically apply to the frontend HTML. Configure CSP on the response serving the frontend document.

### Scenario I — CSP Permits a Compromised Script Source

A CDN script is in the script-src allowlist and gets replaced with malicious code on the CDN. Does CSP guarantee that code will not execute?

**Answer:** No. A CSP allowlist only restricts origins; it does not prove that origin's content is trustworthy. Consider SRI for static assets, version pinning, dependency controls, and lowering script trust levels.

### Scenario J — Cross-Origin Iframe Using postMessage

An app accepts every message and assigns event.data.html to innerHTML without checking event.origin. What are the issues?

**Answer:** External pages can send unwanted messages, even feeding data into dangerous DOM sinks. Verify event.origin/source, validate schema, restrict actions, and use safe DOM APIs; if rendering text, use textContent.

### Scenario K — Client-Side CSRF from Query String

The frontend reads an action parameter from the URL, appends it to /api/, and sends a POST with a valid CSRF token. An external URL makes the script call an unintended action. What kind of bug is this?

**Answer:** That is a form of **client-side CSRF**, where untrusted data steers legitimate code into sending requests. CSRF tokens do not block it by themselves because the legitimate frontend attached the token. Eliminate dynamic sensitive path/method concatenation, use allowlists, and enforce server-side authorization.

### Scenario L — Clickjacking Even While SOP Works

A banking page lets any website embed it in an iframe. External sites cannot read the iframe's DOM due to SOP. Can it be considered protected against clickjacking?

**Answer:** No. Clickjacking involves UI manipulation causing unintended user clicks, which does not require reading cross-origin DOM. Use frame-ancestors/X-Frame-Options and proper confirmations for sensitive features.

### Scenario M — API POST Errors with CORS Yet Already Processed

Frontend sends an order-creation POST and reports a CORS error. Server logs show the order was created, yet the response lacked Access-Control-Allow-Origin. Should the frontend immediately retry automatically?

**Answer:** No. The request may have succeeded on the server while JavaScript was blocked from reading the response. Before retrying, inspect business state, idempotency, and fix the CORS response to avoid duplicate orders.

### Scenario N — OPTIONS Returns 401 Because It Has No Cookie

Frontend sends a JSON POST with X-CSRF-TOKEN to a cross-origin API. OPTIONS preflight carries no session cookie and receives 401. Should the frontend be forced to send a Cookie header in OPTIONS?

**Answer:** No. Browsers manage preflight, which normally carries no session cookies. Process CORS before authentication layers that might reject preflight; the actual POST must still pass authentication, CSRF, and authorization.

### Scenario O — Does Trusted Types Replace Output Encoding?

An application enables require-trusted-types-for 'script' and skips output encoding while trusting user-entered HTML. Is this decision correct?

**Answer:** No. Trusted Types adds governance over certain DOM sinks; it does not sanitize data by itself. Use a proper HTML sanitizer when HTML is allowed, encode per context, and keep safe DOM APIs.

### Scenario P — XSS and Access Permissions

An XSS script sends a valid POST to an endpoint modifying someone else's order. It runs in the app's origin and carries the user's CSRF token. Should the server accept it?

**Answer:** No. CSRF tokens and origin do not grant permission to access another user's order. Authorization must check whether the authenticated user is permitted to act on that object.

### Scenario Q — Defending Against CSRF Only with CORS and JSON

A team allows cross-origin JSON POSTs from a single frontend and believes external forms cannot POST JSON, so no CSRF token is needed. Yet the server also accepts text/plain with JSON-like bodies and parses them. What is the problem?

**Answer:** The endpoint can be triggered by non-preflighted requests via an unintentionally accepted media type. Enforce Content-Type strictly per contract, use CSRF tokens with automatic credentials, SameSite, and permission checks; never treat CORS preflight as the sole defense.

### Scenario R — CSP Violation Reports in Production

After enabling a strict CSP, some buttons stop working and Console reports script-src violations. Should CSP be turned off completely?

**Answer:** No need to disable it completely. Identify which legitimate scripts are blocked, inspect inline/nonce/hash mechanisms and asset origins, and use report-only when testing policy changes. Relax only verified requirements rather than opening wildcards or unsafe-inline unconditionally.

## 16. Checklist for Applying to a Spring Security Project

When reviewing a new web feature, you can use the following checklist:

### 16.1. Code Running Inside the Page

- [ ] Untrusted data is output-encoded or passed through context-appropriate safe DOM APIs.
- [ ] innerHTML, th:utext, eval, or string-execution mechanisms are avoided unless strictly justified and tightly controlled.
- [ ] Third-party scripts are inventoried, version-pinned, and evaluated for trustworthiness.
- [ ] Appropriate CSP is present on **HTML responses of the frontend-serving origin**, not only on JSON APIs.
- [ ] Untrusted widgets are isolated in sandboxed iframes where feasible.
- [ ] postMessage verifies event.origin/source and data schema, never using wildcard targetOrigin for sensitive data.
- [ ] XSS/DOM injection is tested and CSP violations are monitored.

### 16.2. Requests from External Websites

- [ ] GET/HEAD never intentionally mutate business state.
- [ ] POST/PUT/PATCH/DELETE using cookies/sessions have appropriate CSRF protection.
- [ ] Session cookies have Secure/HttpOnly/SameSite and reasonable host/path scope.
- [ ] CORS uses origin/method/header allowlists matching actual needs, never reflecting arbitrary Origins when credentials are enabled.
- [ ] OPTIONS preflight is evaluated before filters that might block it for lacking session cookies.
- [ ] Origin/Referer/Fetch Metadata serve only as supplementary signals with sensible fallbacks; they do not replace authentication.
- [ ] The server authorizes per user and per resource/tenant, even with a valid CSRF token.
- [ ] Sensitive pages restrict framing with appropriate frame-ancestors/X-Frame-Options.
- [ ] Untrusted URL/query/hash values or postMessage payloads are never allowed to directly dictate state-changing requests.
- [ ] Redirect paths, error responses, caching, and proxy/security headers are verified in the real deployment environment.

### 16.3. Pre-Release Verification

- [ ] Tests cover both **same-origin requests** and **requests from disallowed origins/sites**.
- [ ] Tests verify **missing/wrong CSRF tokens** are rejected, and valid tokens with unauthorized users are still rejected.
- [ ] **OPTIONS preflight** and **actual requests** are tested separately.
- [ ] CSP is verified on **HTML documents** and CORS on **API responses**.
- [ ] DevTools confirms whether cookies are sent or blocked and the exact reason.
- [ ] Logout/session invalidation is tested so old credentials can no longer access resources.
- [ ] Functionality is verified with CSP/frame policies enabled and when third-party assets fail or are blocked.

## 17. Takeaways

1. **Code running in the application's origin** can read much of the DOM/storage and call APIs with the page's privileges. Scripts loaded from a CDN via normal embedding **are not automatically sandboxed to the CDN origin**.
2. **XSS** is untrusted data interpreted as code; **CSRF** exploits the browser's automatic credential sending from external requests. They are different models yet can reinforce each other in real attacks.
3. **HttpOnly stops JavaScript from reading cookies**, yet does not stop the browser from sending cookies on matching requests and does not neutralize XSS scripts calling APIs.
4. **SOP/CORS restricts cross-origin read permission**, not guaranteeing that all form requests, navigations, or embedded resources are blocked. CORS is not authentication or CSRF protection.
5. **SameSite cookies** mitigate some CSRF patterns, yet **same-site is not same-origin**, and top-level GET navigations can carry SameSite=Lax cookies.
6. **Context-aware output encoding, safe DOM APIs, and HTML sanitization** are foundational against XSS; **CSP, Trusted Types, SRI, and script isolation** provide defense in depth.
7. **CSRF tokens and authorization** must be enforced server-side for state-changing actions using automatic credentials. CSRF tokens do not grant permission to modify someone else's data.
8. **Client-side CSRF** occurs when legitimate frontend code uses untrusted data to decide sensitive requests; use flow allowlists and server-side authorization.
9. **Clickjacking** requires frame-ancestors/X-Frame-Options; **XS-Leaks** require evaluating side channels, SameSite, Fetch Metadata, and appropriate isolation policies.
10. With **Spring Security Servlet and WebFlux**, configure CSRF/CORS/security headers accurately on the **actual stack and origins**, test both browser and server, and never conflate CSP, CORS, CSRF, or authorization errors.
