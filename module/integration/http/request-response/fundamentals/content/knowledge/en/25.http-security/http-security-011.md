# XSS, HttpOnly, and the Protection Limits of Each Mechanism

## 1. Protected Cookies Do Not Mean an Application Is Safe from XSS

**Cross-Site Scripting (XSS)** occurs when untrusted data is placed by an application into a position where **the browser interprets it as executable code within the application's origin**. Unwanted scripts can then read page data, call same-origin APIs, inspect responses, and perform actions with the privileges granted to the current session.

`HttpOnly` is a useful cookie attribute: it stops JavaScript from directly reading session cookies via `document.cookie` and browser cookie-reading APIs. However, the browser still **attaches the cookie automatically** when sending requests matching cookie policy. If XSS occurs, injected scripts can call same-origin APIs without needing to know the cookie's raw value. Therefore:

> **HttpOnly reduces the risk of directly exposing raw session IDs to JavaScript; it does not stop XSS from executing and does not stop XSS scripts from using the active session.**

In `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, this ties directly into the HTTP request-response journey: URLs, methods, headers, and bodies deliver inputs to the app; responses carry `Content-Type` and `Set-Cookie`; browsers parse bodies into the DOM; subsequent requests attach `Cookie` when eligible.

Goals after this lesson:

- Distinguish **reflected, stored, and DOM-based XSS**.
- Spot where data turns into HTML/JavaScript syntax and identify dangerous DOM sinks.
- Accurately explain what `HttpOnly` protects and its limits alongside `Secure`, `SameSite`, `Domain`, and `Path`.
- Distinguish the roles of output encoding, sanitizers, CSP, Trusted Types, CORS, SOP, and CSRF tokens.
- Read illustrative requests/responses, design defenses, and test safely.

## 2. Where Does XSS Arise in Request-Response?

Consider a search page:

```http
GET /search?q=network HTTP/1.1
Host: portal.example.test
Accept: text/html
```

The response may render the search term:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<!doctype html>
<html lang="vi">
<body>
  <h1>Search results for: network</h1>
</body>
</html>
```

If the application concatenates untrusted `q` straight into HTML, the browser can parse HTML tags, attributes, or scripts embedded in that string. When foreign code runs, the browser treats it as belonging to the affected page's origin.

```text
Client sends untrusted input
        |
        v
HTTP request: query, body, headers
        |
        v
Server / database / API / frontend
        |
        v
HTML, JSON, or DOM content response
        |
        +---- Data stays plain text → safe in that context
        |
        +---- Data becomes uncontrolled HTML/JS
                       |
                       v
              Script runs in app origin
                       |
                       v
              Reads DOM, calls same-origin APIs,
              acts within logged-in session
```

Distinguish two boundaries: **data → executable code** is where XSS originates; **script → credentialed request** is where `HttpOnly` and cookie policies apply. Fixing only the second boundary never cures a flaw in the first.

## 3. Three Types of XSS and Data Flows

### 3.1. Reflected XSS

Request input is reflected directly into the current response, such as a search parameter or error message:

```text
GET /search?q=<input>
    → server builds HTML from q
    → browser renders response
    → input becomes markup/script if mishandled
```

Risk depends on **render context** and parser behavior, not merely whether the response contains `q`.

### 3.2. Stored XSS

Input is saved in a database, cache, or document and later displayed to others. Entry points include comments, usernames, ticket bodies, product descriptions, or imported files.

```text
POST /comments → stores content
       |
       v
GET /article/42 → fetches comments
       |
       v
Renders comment → dangerous DOM/HTML sink → XSS
```

Data in a database does not automatically become trustworthy. It may originate from legacy app versions, APIs, or imports, so input checks on forms alone never guarantee safe output.

### 3.3. DOM-Based XSS

Page JavaScript reads data from `location.search`, `location.hash`, `postMessage`, `document.referrer`, or APIs and passes it to a **DOM sink** capable of parsing HTML or executing code.

**Unsafe** example when `message` is caller-controlled:

```js
const message = new URLSearchParams(location.search).get('message') ?? '';
document.querySelector('#message').innerHTML = message;
```

Safe version when only plain text is needed:

```js
const message = new URLSearchParams(location.search).get('message') ?? '';
document.querySelector('#message').textContent = message;
```

`textContent` inserts text nodes; characters like `<` and `>` are never parsed as tags. Conversely, `innerHTML` parses the string as HTML. That is the difference between an untrusted **source** and an executable **sink**.

| Type | Common Sources | Where the Flaw Manifests |
| --- | --- | --- |
| Reflected | Current query/body/headers | Template outputs HTML containing unescaped input |
| Stored | Database, cache, stored content | Template or frontend displays stored data in wrong context |
| DOM-based | URL, DOM, messages, API responses | JavaScript turns input into HTML or executable code |

An app can combine stored and DOM-based XSS: an API returns stored data as JSON, and the frontend assigns a JSON field to `innerHTML`.

## 4. Not Just `<script>` Tags: Every Context Has Its Own Syntax

XSS is not limited to `<script>` strings. Browsers parse executable code or markup across many contexts:

- **HTML text:** data between elements needs HTML-escaping.
- **HTML attributes:** quotes and attribute syntax can alter the DOM; event-handler attribute names are dangerous surfaces.
- **JavaScript literals:** data embedded directly inside `<script>` follows its own escaping rules.
- **URLs:** `href`, `src`, `action`, and JS navigation need scheme, origin, and destination validation.
- **CSS and DOM APIs:** understand each sink and avoid feeding arbitrary data to code/markup-evaluating APIs.
- **Rich text/Markdown:** when formatting tags are permitted, run a trusted sanitizer post-conversion before inserting HTML.

Example keeping input as text:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<p>You entered: &lt;strong&gt;Hello&lt;/strong&gt;</p>
```

The browser displays `<strong>Hello</strong>` literally as text. How you encode depends on **the insertion context**: HTML text, quoted attributes, URL components, JS strings, and CSS share no single universal escape function.

## 5. How Is `HttpOnly` Applied?

A server sets a session cookie:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store
```

In compliant browsers, JavaScript cannot read `__Host-session` directly via `document.cookie`. Still, the browser can send:

```http
GET /api/me HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: application/json
```

The `Cookie` request header **carries only name/value pairs**, never echoing back `HttpOnly`, `Secure`, or `SameSite` flags. The server uses the session ID to identify the user, session, and permissions.

Legitimate same-origin scripts can call the API:

```js
// Example for a system/lab you own.
const response = await fetch('/api/me', {
  method: 'GET',
  credentials: 'same-origin'
});
if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

The script never reads the session cookie. The browser attaches it when sending the request; same-origin API responses can typically be read by page scripts. If XSS executes foreign code in that origin, that code can call the exact same API.

**Two distinct conclusions:**

1. Can scripts steal **the raw session ID**? `HttpOnly` prevents direct reading via standard JavaScript APIs when cookies aren't leaked elsewhere.
2. Can scripts **act using the active session**? Yes. They run inside the origin and can leverage APIs/DOM exposed by the app.

Never equate "`document.cookie` omits the session" with "the app is immune to XSS."

## 6. HttpOnly, Secure, SameSite: Each Attribute Protects Something Different

| Attribute | Primary Protection | Limit Regarding XSS |
| --- | --- | --- |
| `HttpOnly` | Blocks JavaScript from reading cookie via cookie APIs. | Does not stop injected scripts from running or issuing sessioned requests. |
| `Secure` | Restricts sending cookie over insecure channels, usually HTTPS. | Does not prevent XSS on HTTPS pages. |
| `SameSite=Strict` | Restricts cookies on cross-site requests. | Same-origin XSS scripts can still call same-site APIs. |
| `SameSite=Lax` | Restricts some cross-site requests; supports safe top-level navigation. | Does not prevent XSS; state-changing GETs add CSRF risk. |
| `SameSite=None; Secure` | Allows cookies cross-site when browser permits. | Increases CSRF defense needs; does not prevent XSS. |
| Host-only, no `Domain` | Cookie belongs to exact hostname. | Scripts on that same hostname can still use the session. |
| `Path` | Restricts request paths receiving the cookie. | Not a JavaScript isolation boundary within the same origin. |
| `__Host-` prefix | Requires `Secure`, `Path=/`, no `Domain` in supporting browsers. | Does not enforce `HttpOnly` or stop XSS. |

`SameSite` generally evaluates **scheme + registrable domain** (site), whereas same-origin evaluates **scheme + host + port**. Two subdomains can be same-site yet cross-origin. XSS running inside the app's own origin is not classified by SameSite as an external site merely because an attacker injected the script.

`HttpOnly` remains very valuable: it shrinks the surface for extracting **raw cookies** for off-site replay. Yet **mitigating one session-theft vector** is not stopping all session abuse.

## 7. How Do XSS, CSRF, Same-Origin Policy, and CORS Differ?

- **XSS:** Untrusted data executes as script within the application's origin.
- **CSRF:** Another page/source makes the browser send an unintended request carrying auto-attached credentials.
- **Same-Origin Policy (SOP):** Restricts scripts from origin A reading origin B's resources.
- **CORS:** Server specifies when scripts from another origin may read responses and issue certain cross-origin requests.

XSS executing inside `https://portal.example.test` is treated by browsers as portal's own script. Hence SOP does not treat it as foreign, and CORS does not protect same-origin APIs from it.

CSRF tokens stop unintended forged requests, yet same-origin XSS scripts can generally read tokens rendered in the DOM/forms or fetch tokens from same-origin endpoints. Thus **CSRF tokens do not replace XSS protection**. Conversely, `HttpOnly` does not prevent CSRF because browsers still send cookies per `SameSite` rules.

| Defense | Stops Injected Scripts Running? | Blocks Direct Read of HttpOnly Cookies? | Stops XSS Calling Same-Origin APIs? |
| --- | --- | --- | --- |
| HttpOnly | No | Yes, via standard cookie APIs | No |
| SameSite | No | Not its goal | Usually no |
| SOP/CORS | No if script runs in affected origin | Not its goal | No, for same-origin APIs |
| CSRF token | No | Not its goal | Not guaranteed when XSS reads same-origin tokens |
| Context-appropriate output encoding | Blocks script injection at protected points | Indirect | Indirectly by preventing XSS |
| Rich HTML sanitizer | Can strip dangerous markup at render points | Indirect | Indirect |
| Strict CSP | Restricts many unauthorized code executions | Does not replace HttpOnly | Reduces some impact, not absolute |

XSS can also exfiltrate data by making browsers send outbound requests; CORS restricts **reading responses** of cross-origin requests, not always **sending them**. CSP egress limits restrict some channels without replacing script-execution prevention.

## 8. Tokens in Cookies vs. localStorage?

SPAs may store access tokens in `localStorage`, `sessionStorage`, JS variables, or use `HttpOnly` session cookies. Each brings trade-offs:

| Option | Advantage | Limit Once XSS Exists |
| --- | --- | --- |
| `HttpOnly` cookie | JS cannot read raw session ID; browser manages scope. | Scripts can still call APIs via session; needs CSRF defense. |
| `localStorage` | Easy to use; persists across page loads. | Same-origin scripts can read stored tokens. |
| `sessionStorage` | Typically scoped per tab lifetime. | Same-origin scripts in that tab can read it. |
| JS memory/variables | Not persisted to storage. | Scripts can call code, intercept requests, or read runtime data. |
| Backend-for-Frontend (BFF) holding tokens server-side | Keeps access tokens out of frontend entirely. | XSS scripts can still abuse browser-callable BFF APIs. |

No token storage mechanism makes XSS harmless. Choose based on token lifetimes, API scopes, OAuth/OIDC flows, CSRF, XSS posture, and frontend/backend architecture.

## 9. Root Defense: Context-Aware Output Encoding

When displaying input strictly as **text**, encode/escape syntax-significant characters for **the exact output context**.

Java example using **OWASP Java Encoder** (requires declaring library dependency):

```java
import org.owasp.encoder.Encode;

String input = request.getParameter("q");
String safeHtmlText = Encode.forHtml(input == null ? "" : input);

response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<p>Results for: " + safeHtmlText + "</p>");
```

`Encode.forHtml` fits **HTML text contexts**. Inserting into attributes, URLs, or JavaScript requires the encoder for that specific context. Never assume an HTML-escaped string is safe inside a JavaScript literal.

Template engines with auto-escaping protect common slots, yet **raw HTML, unescaped output** directives or post-render DOM manipulations can bypass them. In Thymeleaf, `th:text` escapes text; exercise caution whenever using `th:utext`.

### JavaScript: Use Non-HTML-Parsing DOM APIs

```js
const name = new URLSearchParams(location.search).get('name') ?? '';
const element = document.querySelector('#displayName');

element.textContent = name;
```

Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` with unprotected inputs. Avoid code-evaluating APIs like `eval` and `new Function`.

**Note:** `setAttribute` does not make every attribute safe. Attribute names could be event handlers; `href`/`src` values could hold dangerous URLs. Control attribute names, schemes, hosts, and URL types.

### Input Validation Does Not Replace Output Encoding

Validating types, lengths, schemas, and business rules is essential. Yet a valid name might still contain `<` or quotes. Blacklisting a few characters degrades valid data without guaranteeing safety. Principle:

> **Validate input for business rules; encode or sanitize at the point of rendering, matching the exact parser context.**

## 10. Rich Text/Markdown Needs Proper Sanitizers

If a feature supports bold, italics, links, or lists, you cannot HTML-escape everything and keep formatting. Use a **maintained HTML sanitizer library** with an allowlist of safe tags and attributes.

Sanitizers must consider:

- Allowed tags and attributes; stripping event handlers.
- Valid schemes for links and resources (`https`, safe relative paths).
- SVG/MathML markup, iframes, styles, or special constructs per actual need.
- Output produced after Markdown converters or rich-text editors generate HTML.
- Parser discrepancies between sanitizer and browser; keep libraries patched.

Never build regex sanitizers like "strip `<script>` tags"—syntax variations, parser quirks, and non-`<script>` execution vectors easily bypass them.

**DOM rule:** sanitized content is safe only within its intended context and policy. If frontend code appends untrusted data into `innerHTML` after sanitization, new XSS arises.

## 11. Response Content-Type, JSON, and MIME Sniffing

HTTP responses declare `Content-Type` so clients know how to process bodies:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
X-Content-Type-Options: nosniff

{"displayName":"<strong>Lan</strong>"}
```

Inside JSON, `"<strong>Lan</strong>"` is **data**, not HTML. Yet the frontend can turn it into markup:

```js
const response = await fetch('/api/me');
const profile = await response.json();

// Unsafe when displayName is untrusted data:
document.querySelector('#displayName').innerHTML = profile.displayName;
```

Appropriate approach when displaying a plain name:

```js
const response = await fetch('/api/me');
const profile = await response.json();

document.querySelector('#displayName').textContent = profile.displayName;
```

`X-Content-Type-Options: nosniff` helps restrict certain MIME sniffing—notably for scripts/styles and some cross-origin resources—yet **does not fix unescaped HTML** if the server returns `text/html`. `Content-Type` protection helps, without replacing DOM sink controls.

### Caching Also Needs Review

If personalized HTML or embedded tokens are cached for other users, data leaks independently of XSS. Sensitive responses generally need policies like `Cache-Control: private, no-store` per design. Never treat cache headers as XSS filters.

## 12. Content Security Policy (CSP): Reducing Unauthorized Code Execution

**CSP** lets browsers restrict script/style sources, resource loading, form actions, and related behaviors. Against XSS, a strict CSP blocks many injected script executions, though it must accompany root data-handling fixes.

Illustrative nonce-based CSP example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: script-src 'nonce-RANDOM_VALUE_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'; form-action 'self'
```

Authorized scripts carry the matching nonce:

```html
<script nonce="RANDOM_VALUE_PER_RESPONSE" src="/assets/app.js"></script>
```

**In production**, nonces must come from a cryptographically strong random source generated uniquely **per response**, matching consistently across the CSP header and authorized scripts—never reuse static example values.

Key limitations:

- `script-src` with nonces/hashes restricts unauthorized inline scripts.
- `'strict-dynamic'` alters script trust propagation for scripts loaded by nonce/hash-trusted scripts in supporting browsers; audit libraries and script loaders.
- `object-src 'none'` and `base-uri 'none'` shrink extra attack surfaces.
- `connect-src` constrains Fetch/XHR/WebSocket/EventSource channels without covering every browser outbound request.
- `'unsafe-inline'`, overly broad script sources, or gadgets in legitimate code weaken protection.
- `Content-Security-Policy-Report-Only` only **reports** violations; it **does not block**.
- Behavior can differ across browsers; roll out and test carefully.

CSP is **defense in depth**. Never leave dangerous `innerHTML` calls intact merely because CSP blocked a test payload once.

### Trusted Types

Browsers supporting **Trusted Types** and CSP directive `require-trusted-types-for 'script'` enforce that dangerous DOM sinks accept only policy-approved typed values, centralizing markup sanitization. Trusted Types do not replace sanitizers and lack uniform support across all browsers; ensure safe behavior on unsupported browsers too.

## 13. Controls Commonly Overestimated

| Control | When Useful? | Limitation |
| --- | --- | --- |
| WAF | Blocks common attack patterns and adds monitoring. | Can miss DB-stored inputs, DOM-only paths, or parser differentials. |
| `<script>` blacklist | Catches naive patterns. | Misses other HTML/JS/CSS/URL contexts and DOM sinks. |
| Input validation | Keeps data typed/schema-valid and reduces bugs. | Does not ensure context-safe rendering. |
| HttpOnly | Protects session cookies from direct JS reading. | Does not stop XSS scripts from calling APIs. |
| SameSite | Mitigates cross-site CSRF vectors. | Does not stop scripts running in the same origin. |
| CORS | Governs cross-origin data reading. | Does not stop injected same-origin code reading APIs. |
| CSRF token | Reduces unintended state-changing requests. | Same-origin XSS scripts can typically read the token. |
| CSP | Limits many code executions and data channels. | Does not replace fixing DOM/template sinks. |
| Framework auto-escape | Protects standard template slots. | Raw HTML escape hatches and post-render DOM manipulation bypass it. |

Classify controls by **the exact risk they mitigate** rather than counting layers to declare an app XSS-free.

## 14. Complete Example: Profile Page with an HttpOnly Cookie

### 14.1. Server Sets Session Cookie

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store
```

The browser stores the cookie and hides it from JavaScript via `document.cookie`.

### 14.2. Frontend Calls Same-Origin API

```http
GET /api/me HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Cache-Control: private, no-store

{"displayName":"<strong>Lan</strong>"}
```

`displayName` here is a **JSON string**. Assigning it to `innerHTML` turns it into DOM markup. Using `textContent` renders it safely as text.

### 14.3. Why Doesn't HttpOnly Solve Everything?

A script running in the portal origin can call `/api/me` under the active session, read returned data per origin rights, or call any API the user is permitted to use. It never needs the raw session ID. The real fix is **preventing untrusted data from becoming executable script**, minimizing API privileges and exposed data, adding CSP/Trusted Types, and properly securing session cookies.

Never describe "script called `/api/me`" as "stole the cookie." Those are two distinct forms of evidence.

## 15. Regression Testing in an Isolated Environment

Test only on authorized websites, accounts, and data. Use synthetic test data and inspect server logs, DOM state, and browser network panels together.

| Case | Data Path or Behavior | Expected Result |
| --- | --- | --- |
| HTML text | Name with `<`, `>`, `&`, quotes | Displays as text; no extra elements created |
| HTML attribute | Data placed in `title`/`data-*` | Context-encoded; cannot break out of attribute |
| URL attribute | User-supplied link | Disallowed schemes/targets blocked |
| JavaScript string | Data displayed by app | Never embedded directly into code; passed via safe data channels/APIs |
| Query → DOM | `location.search` rendered into element | Uses `textContent`; markup never executes |
| Stored comment | Saved content viewed across pages | Every render point protected |
| Markdown/rich HTML | Converter emits HTML | Only allowlisted markup survives |
| JSON → DOM | API returns HTML-like string | Frontend never parses unexpectedly as HTML |
| HttpOnly session | Browser receives `Set-Cookie` | `document.cookie` cannot read session cookie |
| Cookie scope | `Secure`, `SameSite`, host-only | Browser sends/withholds per policy |
| Same-origin API | Test script calls API while logged in | Confirms HttpOnly doesn't block same-origin calls; authz enforced |
| CSP enforce | Attempt nonced-less script in lab | Browser blocks per active policy |
| CSP report-only | Reporting enabled only | Emits reports, does not count as blocking |
| Browser matrix | Target desktop/mobile browsers | Cookie/CSP/Trusted Types behave per product requirements |
| Personalized page cache | Response holds session data | Never served mistakenly to another user |

After tests, verify **actual DOM state**, script execution, emitted HTTP requests, API responses, and cookie attachment. Confirming `document.cookie` lacks the session does not prove the app is XSS-safe.

## 16. Diagnosing via HTTP Logs and Browser Tools

Access logs show backend requests and responses, yet **DOM-based XSS** can occur purely after the frontend reads URLs or JSON. Combine browser DevTools, client testing, CSP configuration, and server observability.

Simulated combined log (fields like `render_context` and `frontend_sink` are illustrative instrumentation, not built-in HTTP server logs):

```text
trace=search-17 route=/search method=GET
response_type=text/html render_context=HTML_TEXT
encoding=APPLIED status=200

trace=profile-28 route=/api/me method=GET
auth=session response_type=application/json status=200
frontend_sink=textContent result=SAFE_RENDER

trace=csp-31 page=/settings
csp_mode=ENFORCE directive=script-src
event=VIOLATION resource=inline-script
```

Misconceptions to avoid:

- `200 OK` does not prove returned HTML is safe.
- `Content-Type: application/json` does not guarantee the frontend avoids `innerHTML`.
- `403` from a WAF does not prove all XSS vectors are blocked.
- Absence of session cookies in `document.cookie` does not mean foreign scripts aren't running.
- Zero CSP violations does not prove the app is immune to XSS.

Logs must never record session IDs, bearer tokens, sensitive bodies, personal data, or URLs carrying secrets. When capturing CSP violation reports, avoid collecting sensitive payloads verbatim and bound report volume.

## 17. Case Study Questions

### A. HttpOnly Is Enabled—Is XSS Still Serious?

An app marks its session cookie `HttpOnly`, yet inserts a query parameter into `innerHTML`.

**Answer:** Still high risk. `HttpOnly` blocks direct cookie reading, not same-origin scripts issuing sessioned requests or reading DOM/responses. Fix the HTML sink and apply layered defenses.

### B. The API Only Returns JSON—Can XSS Happen?

An API returns `{"bio":"<em>Hello</em>"}`. The SPA assigns `bio` to `innerHTML`.

**Answer:** Yes. JSON is safe only as data; the frontend passed it to the HTML parser. Use `textContent` for plain text, or sanitize properly when rich HTML is required.

### C. Does CSP Report-Only Block Payloads?

The browser logs violation reports yet still executes injected code.

**Answer:** That is Report-Only behavior. Switch tested policies to **enforce**, alongside fixing the rendering flaw.

### D. Does a `SameSite=Strict` Cookie Stop XSS?

Foreign script already runs on `https://portal.example.test`; session cookie is `SameSite=Strict`.

**Answer:** No. `SameSite` governs cross-site cookie sending; scripts running inside the portal origin can still call same-origin APIs. Prevent untrusted scripts from executing.

### E. Is Blocking `<` Enough Against XSS?

The app blocks `<` yet inserts input into an unquoted HTML attribute.

**Answer:** No. Quote attributes, encode for the attribute context, and control attribute/URL names. Single-character blacklists never replace output encoding.

### F. Tester Claims "Stole the Cookie" After Calling `/api/me`

`document.cookie` had no session ID, yet a same-origin script read the API response.

**Answer:** Evidence shows **exercising session privileges and reading API data**, not extracting the raw session cookie. Describing the impact accurately guides proper remediation.

### G. Backend Runs a Sanitizer, Frontend Concatenates Into HTML

Backend sanitizes rich text, and frontend later appends a URL parameter into `innerHTML`.

**Answer:** Still vulnerable to XSS. A sanitizer protects only the data it actually processed. The new data path must be secured at the sink.

## 18. Implementation Checklist

1. Map input flows from URLs, bodies, headers, databases, and APIs into templates, DOM, and scripts.
2. Identify output contexts and apply matching encoders/sanitizers at **every render point**.
3. Prefer framework auto-escaping, `textContent`, and safe DOM node creation APIs.
4. Use raw HTML only when business-required, backed by a trusted sanitizer.
5. Never pass untrusted data into `eval`, `new Function`, event handlers, or dangerous URL schemes.
6. Configure session cookies with `Secure`, `HttpOnly`, `SameSite`, and minimal scope; manage session rotation.
7. Weigh risks of storing access tokens in `localStorage`/`sessionStorage`; never assume `HttpOnly` cures XSS.
8. Deploy nonce/hash CSPs, test enforcement, and consider Trusted Types where supported.
9. Enforce backend authorization across all APIs, as same-origin scripts can invoke APIs under valid sessions.
10. Write tests for reflected/stored/DOM XSS, JSON-to-DOM, cookie flags, CSP, and rich text.
11. Log security decisions without storing session cookies, tokens, or sensitive inputs.
12. Report **script execution**, **data reading**, **session usage**, and **raw session ID extraction** distinctly.

## 19. Takeaways and Reference Materials

`Set-Cookie` establishes sessions; browsers auto-send `Cookie` on matching requests. `HttpOnly` makes raw session cookies harder to read via JavaScript, yet **XSS is the problem of untrusted code executing inside the application's origin**. Once running, scripts can abuse APIs and data meant for legitimate pages.

Core defense is **keeping data in its intended context when rendering**: context-aware output encoding, safe DOM APIs, and sanitizers for rich text. Combine cookie flags, CSP, Trusted Types, session management, authorization, and regression tests to contain impact if any single layer fails.

Foundational references:

- **OWASP Cross Site Scripting Prevention Cheat Sheet:** context-aware output encoding, DOM sinks, and defenses.
- **OWASP DOM based XSS Prevention Cheat Sheet:** DOM sources and safe handling of dangerous sinks.
- **OWASP HTML Sanitization Cheat Sheet:** library-based sanitizers and markup policies.
- **OWASP Session Management Cheat Sheet:** `HttpOnly`, `Secure`, `SameSite`, and session lifecycles.
- **MDN — Set-Cookie, Content Security Policy, Trusted Types, and Same-Origin Policy:** browser behaviors and limits of each mechanism.
- **RFC 6265 and RFC6265bis updates** along with **RFC 9110:** cookies and HTTP request-response semantics.

**Closing Question:** If `document.cookie` cannot read the session ID, have all XSS impacts been eliminated? **No.** You have only closed one path to reading the raw cookie; you must prevent injected scripts from executing and constrain what the session permits.
