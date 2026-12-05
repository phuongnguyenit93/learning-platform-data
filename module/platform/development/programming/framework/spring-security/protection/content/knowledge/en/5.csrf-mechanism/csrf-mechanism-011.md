# How XSS Undermines the Assumptions of CSRF Protection

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Describe the **core trust assumption of CSRF tokens**: an attacker outside the application's origin can trigger certain requests yet ordinarily **cannot read the token** or response contents of the target application.
- Explain why **Cross-Site Scripting (XSS)** breaks that assumption when untrusted code executes **inside the application's origin**, enabling it to read tokens or send requests with valid tokens.
- Distinguish **reflected**, **stored**, and **DOM-based** XSS, and identify paths that turn untrusted data into **JavaScript/HTML execution**.
- Understand why `HttpOnly`, `SameSite`, random CSRF tokens, HMAC-signed tokens, XOR masking, and CORS **cannot by themselves stop** a malicious script already running in the same origin from performing permitted actions under the active session.
- Analyze **same-site yet cross-origin subdomains**: `SameSite` may not block cookies, yet the Same-Origin Policy still isolates tokens inside the target app as long as no XSS exists in that origin.
- Apply **context-aware output encoding, safe DOM APIs, HTML sanitization, CSP, Trusted Types, authorization, and sensitive-action re-confirmation**, alongside CSRF tokens.
- Write examples and tests for **Spring Security Servlet** and **Reactive/WebFlux** ensuring CSRF filters remain active and user data is never rendered as executable code.
- Diagnose false conclusions such as "CSRF tokens are valid so XSS doesn't matter" or "enabling CSP/`HttpOnly` alone is enough".

## 1. Problem Statement: Which Origin Boundary Do CSRF Tokens Rely On?

A web application using cookie authentication can receive `POST` requests with credentials automatically attached by the browser. When an external website makes a victim submit a form to the app, the server sees a valid login session even though the request did not originate from a trusted UI.

Example request to the application:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=attacker@example.test
~~~

If `/profile/email` can change the account email, a request lacking an additional check risks **CSRF**.

The **synchronizer token** pattern addresses this by issuing a token bound to session A and requiring clients to submit it in a hidden form field or HTTP header:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=alice@example.test&_csrf=SESSION_A_TOKEN
~~~

The server compares the submitted token against session A's expected token before processing.

**Why does this help?** A page at `https://other.test` can cause the browser to submit a form `POST` to `https://app.example.com` in certain contexts. Yet that page **ordinarily cannot read `app.example.com`'s HTML, DOM, origin-scoped cookies, or responses** due to the Same-Origin Policy and related browser policies. Consequently, it does not know the right random token to attach.

**But what if attacker-controlled code already executes inside the `https://app.example.com` origin?** Then the assumption "the attacker is off-origin and cannot read the token" no longer holds. That is the intersection between **XSS** and **CSRF**.

> **Central conclusion:** CSRF tokens are an effective defense against forged requests triggered off-origin; **XSS in the target origin can weaken or bypass this defense** because malicious scripts typically wield privileges equivalent to the application's legitimate JavaScript.

This lesson belongs to the **SPRING_SECURITY_HTTP_PROTECTION** module, focusing on HTTP/browser defenses in Spring Security via CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for both **Servlet** and **Reactive**. XSS defense and CSRF defense must be built **simultaneously**, never using one to substitute for the other.

## 2. Security Assumptions of CSRF Tokens

### 2.1. The Typical CSRF Attacker Model

In a classic CSRF scenario:

1. The user is logged into `app.example.com` via a session cookie or another browser-auto-attached credential.
2. The attacker controls a page on a different origin, such as `evil.other.test`.
3. The attacker can cause the browser to issue certain requests to the target app via links, forms, embedded resources, or permitted navigations.
4. The attacker **cannot read CSRF tokens** issued by the target app through HTML, DOM, or APIs protected by the Same-Origin Policy.
5. The server accepts state-changing requests only when a client-submitted token matches the request context.

A CSRF token does not have to prove a user clicked a mouse in an absolute sense. It proves the request carries a value that an attacker outside the trust boundary **ordinarily cannot know or forge**.

### 2.2. What Protects Tokens from External Websites?

Several layers participate:

| Layer | Relevant Capability |
|---|---|
| **Same-Origin Policy (SOP)** | Prevents off-origin scripts from directly reading the target app's DOM or private response contents in most cases |
| **CORS** | Governs when cross-origin scripts may read responses/call APIs under specific conditions; misconfiguration can leak data |
| **CSRF repository** | Issues/stores/verifies expected tokens per session or other mechanism |
| **CSRF request handler** | Exposes tokens to legitimate clients and resolves submitted tokens from forms/headers |
| **CSRF filter** | Rejects requests in scope when tokens are missing/invalid |
| **Cookie `SameSite`** | Restricts certain cross-site requests from auto-sending cookies |
| **CSP / XSS prevention** | Limits untrusted data from becoming executable script inside the app's origin |

**Boundary to preserve:** An off-origin attacker cannot simply tell the browser "read that token for me" when SOP/CORS and related layers are implemented properly. An attacker with **same-origin XSS** stands inside a different boundary: their code runs in an environment the browser treats as **the application's own script**.

### 2.3. Which Capabilities Does XSS Change?

| Capability | Attacker with Off-Origin Website Only | XSS Script Running in Target Origin |
|---|---|---|
| Trigger a form `POST` to the app | Possible, depending on browser context | Yes |
| Browser auto-sending session cookies on eligible requests | Browser decides per cookie policy | Browser decides per cookie policy; same-origin is normally allowed |
| Read tokens in app hidden fields/meta tags | Normally **no** | Normally **yes** if DOM contains the token |
| Read non-`HttpOnly` CSRF cookies of the app | Normally **no** | Normally **yes** via `document.cookie` |
| Read `HttpOnly` session cookies | No | **No** via ordinary JavaScript |
| Send same-origin `POST` carrying `HttpOnly` cookies | No script in origin; only certain off-origin requests allowed | **Possible**: browser auto-attaches cookies on eligible requests |
| Read same-origin responses | Normally **no** | Normally **yes** |
| Fetch new tokens from same-origin forms/endpoints | Normally **no** | **Possible** if the app exposes a readable channel |

This table describes scripts executing **in the exact application origin without extra sandbox/permission restrictions**. Not every HTML injection bug or subdomain flaw equates to same-origin XSS.

## 3. What Is XSS and Where Does It Come From?

**Cross-Site Scripting (XSS)** occurs when untrusted data is inserted into a page/application in a way that browsers can **interpret as executable code or DOM manipulation with the target origin's privileges**, instead of displaying it as plain data.

Common forms:

| Type | Data Path | Example Vulnerability Source |
|---|---|---|
| **Reflected XSS** | Request input is echoed back in HTML without proper encoding | Search parameter interpolated directly into results page |
| **Stored XSS** | Dangerous input is persisted and later displayed to others | Comments, document descriptions, or display names rendered as trusted HTML |
| **DOM-based XSS** | Client-side JavaScript feeds untrusted input into a dangerous DOM sink | `innerHTML` populated from `location.search`, API data, or untrusted messages |

XSS does not require an `/execute` endpoint. It can begin from an ordinary text field, URL parameter, API payload, product description, comment, or external system feed.

### 3.1. Dangerous DOM Sink: `innerHTML`

Example frontend reading a message from the URL:

~~~javascript
const params = new URLSearchParams(window.location.search);
const message = params.get("message") ?? "";

// UNSAFE with untrusted input:
document.querySelector("#message").innerHTML = message;
~~~

`innerHTML` tells the browser to parse input as markup. Untrusted data can contain HTML constructs with execution behavior or DOM side effects. Not every `<script>` injected via `innerHTML` runs directly; XSS has many other execution vectors. Never conclude "browsers don't run script tags in `innerHTML` so `innerHTML` is safe".

Simple way to display **plain text**:

~~~javascript
const params = new URLSearchParams(window.location.search);
const message = params.get("message") ?? "";

// Data is treated as text, not parsed as HTML:
document.querySelector("#message").textContent = message;
~~~

The first example demonstrates an **unsafe sink**, not a recommended implementation. For complex inputs, control data sources, output contexts, and corresponding sinks.

### 3.2. Rendering Data in Spring MVC/Thymeleaf

A controller can place input into the model:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class PreviewPageController {

    @GetMapping("/notes/preview")
    String preview(@RequestParam(defaultValue = "") String message,
                   Model model) {
        model.addAttribute("message", message);
        return "notes/preview";
    }
}
~~~

Template rendering as text:

~~~html
<!-- templates/notes/preview.html -->
<p id="preview" th:text="${message}">Preview content</p>
~~~

`th:text` escapes content for an HTML text context. Conversely:

~~~html
<!-- Do not use with unvalidated/unsanitized data. -->
<p th:utext="${message}">Unescaped content</p>
~~~

`th:utext` renders unescaped content as raw HTML. It is appropriate only when content genuinely requires HTML and has been processed by a maintained **allowlist HTML sanitizer** with clear policies. Never use `th:utext` merely to "preserve quotes" or "make formatting look nice".

### 3.3. Not Every XSS Needs to Read Cookies

A common misconception is treating XSS as dangerous only when it can read `JSESSIONID`. In reality:

- `HttpOnly` session cookies mitigate **reading the session ID string via JavaScript**.
- Yet code running inside the application page can still issue same-origin requests; the browser **automatically attaches `HttpOnly` cookies**.
- Same-origin scripts can also read the DOM, rendered CSRF tokens, API payloads, and readable responses.

Thus **`HttpOnly` is an important safeguard protecting credentials from direct reading**, yet it does not strip an XSS script of its ability to interact with the application inside the active session.

## 4. How Does XSS Break CSRF Token Assumptions?

### 4.1. Tokens Inside Hidden Fields or Meta Tags

A legitimate form page may contain:

~~~html
<form method="post" action="/profile/email">
  <input type="email" name="email">
  <input type="hidden" name="_csrf" value="ACTUAL_SESSION_TOKEN">
  <button type="submit">Save</button>
</form>
~~~

Or expose tokens for JavaScript:

~~~html
<meta name="_csrf" content="ACTUAL_SESSION_TOKEN">
<meta name="_csrf_header" content="X-CSRF-TOKEN">
~~~

To scripts outside the origin, both values are ordinarily unreadable directly. However, if an attacker **injects JavaScript into the application's own origin**, that code can access the DOM just like legitimate frontend code.

Example of **legitimate application JavaScript** reading meta tags to send a `POST`:

~~~javascript
const csrfToken = document.querySelector('meta[name="_csrf"]').content;
const csrfHeader = document.querySelector('meta[name="_csrf_header"]').content;

async function savePreference(theme) {
  return fetch("/api/preferences", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrfHeader]: csrfToken
    },
    body: JSON.stringify({ theme })
  });
}
~~~

**Security point:** This is normal SPA behavior. If an XSS script runs in the same origin and accesses these elements, it can use those exact frontend capabilities to issue requests under the browser's session. **Having the right token does not prove the API caller script is benign.**

### 4.2. Even When the Token Isn't on the Current Page, It Isn't Necessarily Safe

Suppose the XSS-affected page lacks a hidden CSRF field. Do not hastily conclude an attacker cannot act:

- Same-origin script can fetch another form page of the app and **read its response** if request/security policies allow.
- It can call the CSRF-token endpoint used by the legitimate frontend.
- It can manipulate an existing legitimate form or invoke application code managing tokens.
- The browser still auto-sends session cookies when the script calls same-origin APIs.

Exact paths depend on app architecture, CSP policies, sessions, token repositories, and token-delivery channels. XSS **does not guarantee** every token is instantly readable in every design, yet it **breaks a key boundary** assumed by standard CSRF defenses.

### 4.3. When CSRF Cookies Are Readable by JavaScript

Many SPAs use `CookieCsrfTokenRepository.withHttpOnlyFalse()` (Servlet) or its Reactive counterpart. The dedicated CSRF cookie can be read by same-origin clients and sent in `X-XSRF-TOKEN`.

If same-origin XSS occurs, untrusted script can likewise:

- Read the non-`HttpOnly` CSRF cookie readable by app scripts.
- Send that token in the properly named header.
- Issue requests riding on browser-auto-attached authentication cookies.

**Authentication cookies should remain `HttpOnly`**, even when CSRF cookies must be readable by JavaScript. The two cookies serve different purposes; never use "the CSRF cookie is readable" as an excuse to make session cookies readable.

### 4.4. XSS Causes Harm Without Stealing Credentials

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser at app.example.com
    participant S as Spring Security
    participant A as Business API

    U->>B: Open page containing XSS-injected data
    Note over B: Untrusted script runs in target origin
    B->>B: Access DOM or app's CSRF token channel
    B->>S: Same-origin request + auto-sent session cookie + valid token
    S->>S: CSRF check sees valid token
    S->>A: Proceed to auth, authorization, processing
    A-->>B: Response
    Note over S,A: CSRF tokens do not distinguish legitimate scripts from same-origin XSS
~~~

This diagram **explains trust boundaries**; it does not depict exploitation steps against any specific application.

### 4.5. CSRF Tokens Still Have Value Even When XSS Might Exist

Never reason "if XSS exists, CSRF is useless so disable CSRF".

- **Without same-origin XSS:** Valid tokens still block forged off-origin requests that cannot learn the token.
- **With XSS on another origin:** An attacker does not automatically bypass SOP to read the target app's tokens.
- **With XSS inside the target origin:** Fix the XSS urgently; CSRF tokens are no longer a reliable boundary separating attacker code from app code within that origin.
- **Once XSS is patched:** Keep the CSRF token layer to defend against forged off-origin requests.

CSRF and XSS must be managed as **two independent, complementary security layers**, not interchangeable switches.

## 5. Comparing Token Strategies Against XSS

| CSRF Approach | Primary Defense | When an XSS Script Runs in Target Origin |
|---|---|---|
| **Synchronizer token** stored in `HttpSession`/`WebSession` | Session-bound expected token, client sends form/header | Script can read tokens issued to pages or call legitimate token flows when permitted |
| **Plain double-submit cookie** | CSRF cookie and header/form share identical value | Script reads non-`HttpOnly` CSRF cookie if frontend-readable and sends valid requests |
| **Session-bound signed double-submit HMAC** | Stops forged tokens/cookie injection and cross-session tokens | Signature remains valid for tokens **issued in the victim's own session**; XSS can use it |
| **Canonical token XOR/masked on render** | Mitigates response-compression leaks such as BREACH | If same-origin code can read the active masked representation, masking adds no barrier |
| **Per-request re-issued tokens** | Limits replay in some models | May hinder offline replay, yet live XSS scripts can follow the active token-issuance flow if permitted |
| **CSRF token in header** | External pages cannot easily attach custom headers with right tokens | Same-origin scripts can attach custom headers just like legitimate frontend code |

**Takeaway:** **No standard CSRF token algorithm is designed to distinguish two JavaScript snippets running with the same origin's privileges.** Long random tokens, HMACs, masking, and custom headers remain vital for their own threat models, yet cannot cure XSS bugs.

### 5.1. XSS and Signed Double-Submit

A session-bound HMAC-signed token tells the server the token wasn't fabricated by an attacker or taken from another session. Yet if a malicious script runs inside the victim's own valid browser session and reads the issued token, it **never needs to forge a new signature**. It simply reuses the policy-valid token.

Therefore, never claim "our CSRF token is HMAC-signed so XSS cannot pass CSRF". HMAC verification and XSS prevention address two separate problems.

### 5.2. XSS and XOR Masking / BREACH

`XorCsrfTokenRequestAttributeHandler` on Servlet outputs varying masked representations of the same raw token to prevent leaks over compression side channels. That is **not** a defense against same-origin scripts reading tokens from the DOM.

Logic example:

~~~text
Raw token in repository: R

Render 1: masked(R, random_1) = M1
Render 2: masked(R, random_2) = M2

M1 and M2 can differ.
If XSS reads M1 from an active form,
the legitimate handler can still decode M1 and match against expected R.
~~~

Do not disable masking just because XSS exists; masking has its own purpose. Nor should you expect masking to replace output encoding or CSP.

## 6. Distinguishing Same-Origin XSS from a Compromised Subdomain

A common point of confusion arises when an attacker controls `https://blog.example.com` while the app lives at `https://app.example.com`.

These two origins:

- May be **same-site** under schemeful same-site due to matching scheme and registrable domain.
- Remain **cross-origin** because their hostnames differ.
- Under SOP, code at `blog` **cannot by default read** the app's origin-scoped DOM, meta tags, or responses.
- The app's session cookie may still be sent **to the app** by the browser in a same-site request triggered by `blog` if cookie policies permit.

Therefore:

| Situation | `SameSite` | SOP | Value of CSRF Token |
|---|---|---|---|
| External page `evil.other.test` → app | Usually restricts cross-site cookies per mode | Blocks reading app's private DOM/responses | Remains a vital defense |
| Page `blog.example.com` → app, no XSS on app | `Strict`/`Lax` cookies can still be sent because same-site | `blog` is still cross-origin, normally cannot read app tokens | **Crucial** |
| XSS script executing directly at `app.example.com` | Script requests are usually same-origin | Browser treats script as running in app origin | Insufficient to tell malicious from legitimate scripts |
| Iframe with isolated sandbox origin | Depends on sandbox/cookie policy | May establish a separate origin boundary | Depends on sandbox policy and token-channel design |

**Design consequence:** Never assume a compromised subdomain automatically reads CSRF tokens of every other subdomain. Yet also never treat `SameSite` as sufficient protection against requests coming from same-site subdomains.

### 6.1. Overly Broad Cookie Sharing via `Domain`

If an app sets `Domain=example.com`, cookie scope can span many subdomains. That increases trust-boundary mixing and certain **cookie injection** paths.

For session cookies, consider host-only, `Secure`, `HttpOnly`, `SameSite`, and `__Host-` prefixes where appropriate. For CSRF cookies, scope control, duplicate cookie names, and attacker cookie-planting risks are additional considerations.

These cookie settings narrow certain attack paths; **they do not render same-origin XSS harmless**.

## 7. `HttpOnly`, `SameSite`, CORS, CSP: What Does Each Block?

### 7.1. Separation of Responsibilities Table

| Layer | What Can It Help Prevent? | What Does It **Not** Solve Alone? |
|---|---|---|
| **`HttpOnly` cookie** | Stops ordinary JavaScript from directly reading credential cookies | Does not stop the browser from sending cookies on requests from same-origin scripts |
| **`Secure` / HTTPS / HSTS** | Reduces risks of cookies traveling unencrypted or HTTP downgrade within policy scope | Does not stop XSS scripts running inside HTTPS pages |
| **`SameSite`** | Limits many cross-site requests from carrying cookies | Does not stop same-origin XSS; not a boundary between same-site subdomains |
| **CORS** | Controls response-reading rights and certain cross-origin requests in browsers | Does not block same-origin code; does not replace CSRF tokens |
| **CSRF token** | Defends against forged requests from sources lacking the token | Does not distinguish malicious JavaScript already running inside target origin |
| **CSP** | Restricts allowed script/resource sources, reducing XSS execution vectors | Does not replace output encoding; loose or misconfigured CSP can be bypassed |
| **Trusted Types** | Reduces DOM XSS at supported browser sinks by requiring policy-created types | Does not replace sanitization/encoding; does not cover all browsers or XSS types |
| **Output encoding / sanitization** | Prevents untrusted data from being parsed as dangerous HTML/code | Does not replace CSRF, authentication, or authorization |
| **Authorization / re-authentication** | Blocks unauthorized actions or demands extra verification | Does not fix XSS; actions within the current user's rights can still be triggered |

**Defense in depth** is not piling up headers to "check boxes". You must understand **the boundary each mechanism guards** and test its underlying assumptions.

### 7.2. `HttpOnly` Is Not an "Account Interaction Lock"

Consider the cookie:

~~~http
Set-Cookie: JSESSIONID=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` is vital: scripts cannot easily grab `JSESSIONID` via `document.cookie`.

Yet the web page still needs to call its own APIs. Hence same-origin scripts can call `fetch("/api/...", { credentials: "same-origin" })` and the browser attaches matching cookies. Under XSS, an attacker leverages legitimate app capabilities **without needing to know the session ID string**.

### 7.3. `SameSite` Does Not Stop XSS Within the Same Site

`SameSite=Strict` or `Lax` mainly governs whether cookies accompany cross-site requests. An XSS script running at `app.example.com` calling `/api/profile` is a same-origin request; thus `SameSite` **adds no new blocking barrier**.

`SameSite` should still be configured per cookie policy, yet never cited as an excuse to skip output escaping or CSP.

### 7.4. CORS Cannot Block Code Already Running in an Allowed Origin

An API may permit only JavaScript from `https://app.example.com` to read responses. If XSS occurs inside that origin, the malicious script **runs inside the allowed origin**.

CORS cannot distinguish "application JavaScript" from "JavaScript injected via untrusted input" when both run in the same origin. When untrusted content must be isolated, consider **sandboxed separate origins**, dedicated domains, and origin-checked messaging instead of relying on same-origin CORS.

## 8. XSS Prevention: Stopping Untrusted Data from Becoming Script

### 8.1. Output Encoding Must Match Context

There is no universal "escape everything" function safe for every context. Untrusted data may land inside:

- HTML text;
- HTML attributes;
- JavaScript strings/JSON embedded in HTML;
- URLs and URL attributes;
- CSS;
- Client-side DOM APIs/sinks.

**Different contexts require different encoding rules.** For example, HTML text should use context-aware template escaping such as `th:text`. Data placed into URLs needs explicit URL validation/construction policies; HTML entity encoding alone cannot cover every case.

Avoid free-form HTML string concatenation:

~~~java
// Unsafe pattern when message is untrusted data:
String html = "<div>" + message + "</div>";
~~~

Prefer auto-escaping template engines and proper output mechanisms.

### 8.2. DOM APIs: Use `textContent` for Text Data

~~~javascript
const title = responseData.title; // Example data from API.
const target = document.querySelector("#title");

// Preferred when the goal is displaying text:
target.textContent = title;

// Avoid if title is untrusted/unsanitized:
// target.innerHTML = title;
~~~

Sinks like `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and string-evaluating APIs like `eval` or `new Function` require strict control. Dangerous URL attributes and inline event handlers must also be checked per context.

### 8.3. When Rich Text Must Be Allowed

Applications sometimes need to render user-authored HTML (e.g., descriptions with bold/italics). In those cases:

1. Define an explicit list of **allowed tags and attributes**.
2. Use a **maintained allowlist HTML sanitizer** rather than ad-hoc string replacements or regexes.
3. Restrict URL protocols, event handlers, and script-triggering constructs.
4. Never pass sanitized output through another library that mutates the DOM into unsafe structures.
5. Test in target browsers and keep the sanitizer library updated.

Never use a simple regex to "strip all `<script>` tags" and treat input as safe. XSS has many execution contexts requiring no direct script tag.

### 8.4. Do Not Rely Solely on Input Validation

Validation ensures **data fits business rules**, such as username length limits or valid email syntax. However, legitimate user data can still contain quotes or angle brackets depending on domain context.

Context-aware output encoding prevents browsers from interpreting data as dangerous HTML/JavaScript. **Validation and encoding serve different goals**, so both are often needed.

## 9. Content Security Policy and Trusted Types

### 9.1. CSP Helps Restrict Execution of Untrusted Code

**Content Security Policy (CSP)** is a response header restricting scripts, styles, resources, frames, and other mechanisms a page may use. For XSS defense, strict policies reduce the likelihood that injected markup executes code.

Example **illustrating the structure** of a nonce-oriented policy:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'nonce-{FRESH_RANDOM_NONCE}'; frame-ancestors 'none'
~~~

`{FRESH_RANDOM_NONCE}` here is a **placeholder**, not a fixed constant to copy into production. Every response needs a strong server-generated random nonce attached strictly to authorized scripts. Never reuse a static nonce across responses as a permanent secret.

Key points:

- Do not casually add `'unsafe-inline'` or `'unsafe-eval'`, which can weaken XSS protections.
- Allow only genuinely needed script sources; a broad `script-src 'self'` policy may be insufficient if untrusted scripts/files can be served from the same origin.
- `Content-Security-Policy-Report-Only` logs violations **without blocking execution**.
- CSP does not replace output escaping, sanitization, or DOM sink controls. Once an attacker executes JavaScript permitted by CSP, CSRF tokens cannot tell malicious code from benign same-origin code.

CSP policies must match how the frontend actually loads scripts, bundles, frameworks, and nonces; never copy a sample directive without functional testing.

### 9.2. Trusted Types Reduce DOM XSS in Supporting Browsers

`Trusted Types` is a browser mechanism requiring sensitive DOM sinks to receive typed values produced by an explicit policy instead of raw strings. Example CSP structure:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html-policy
~~~

This enforces routing data through a controlled policy before reaching covered sinks. **Declaring a policy alone does not guarantee the policy outputs safe HTML**; the policy itself must perform proper sanitization.

Browser support for Trusted Types varies by browser/version, so treat it as an added layer rather than the sole XSS defense. When an app needs no rich HTML, **`textContent` and default escaped rendering** are far simpler.

### 9.3. CSP and CSRF Tokens Should Be Tested Independently

CSP can block certain XSS vectors; CSRF filters reject forged form `POST`s. Never prove CSP quality using only `csrf()` tests, and never prove CSRF safety merely by adding a CSP header.

Test **both that untrusted markup fails to execute** and that **`POST`s missing/carrying wrong tokens are blocked**.

## 10. Servlet Example: Keeping CSRF and Rendering Data Safely

### 10.1. `SecurityFilterChain` for a Session-Based App

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class ServletWebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

`HttpSessionCsrfTokenRepository` stores expected tokens per session; `CsrfFilter` validates submitted tokens on protected requests. This **does not HTML-escape controller/template output**: rendering must be controlled separately.

Never disable CSRF because you are fixing XSS. Even after untrusted inputs are properly handled, off-origin pages can still attempt forged form submissions; tokens remain a valuable defense layer.

### 10.2. A Page Rendering Text While Carrying a CSRF Token

~~~html
<!-- templates/notes/preview.html -->
<h1>Note Preview</h1>

<!-- User data displayed as text, not parsed as HTML. -->
<p id="preview" th:text="${message}">Note content</p>

<form method="post" action="/notes/save">
  <textarea name="body" required></textarea>

  <!-- Only real token issued by Spring Security. -->
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save note</button>
</form>
~~~

Distinct boundaries:

- `message`: **untrusted data**, rendered safely via `th:text`.
- `_csrf`: **anti-forgery value** supplied by the framework to legitimate clients.
- `POST /notes/save`: **write operation**, traversing the CSRF filter and authorization.
- Session cookie: authentication credential carrying protective attributes such as `HttpOnly`, `Secure`, `SameSite`.

If `th:text` is replaced with `th:utext` on untrusted input, keeping the hidden CSRF token **does not fix XSS**. If using `th:action`, note that form integration may auto-generate the CSRF field; inspect rendered HTML to avoid duplicate fields.

### 10.3. Configuring CSP in Servlet

Spring Security provides APIs to emit CSP headers, yet **does not automatically generate per-script random nonces inside templates from a static config line alone**. Nonce-based CSP therefore requires coordination between filters/rendering and script tags.

An example **not relying on nonces** for pages loading only vetted same-origin scripts:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; " +
            "script-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'self'")));
~~~

This illustrates the header configuration API; `script-src 'self'` **is not the strongest XSS policy** in every app, particularly if untrusted files/scripts can be hosted under the same origin. Where feasible, investigate stricter policies using nonces/hashes, tight script sources, and supporting directives.

Spring Security does not automatically escape all HTML/API outputs against XSS. Output encoding, DOM sinks, and sanitization remain application-layer responsibilities.

## 11. Reactive/WebFlux Example: XSS Remains a View and DOM Concern

WebFlux uses security web filters instead of Servlet filters, yet the browser trust model stays identical: **XSS code in the target origin wields that origin's privileges**, even when APIs return `Mono`/`Flux`.

### 11.1. Enabling CSRF with `WebSession`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveWebSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/login").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

`CsrfWebFilter` protects unsafe requests per configuration. `WebSessionServerCsrfTokenRepository` stores expected tokens in `WebSession`.

It **does not automatically stop a reactive view from rendering data in the wrong context**. Client-side JavaScript passing data from a Reactive endpoint into `innerHTML` can still introduce DOM XSS.

### 11.2. Supplying Tokens to Views When Needed

In a WebFlux flow with Spring Security, CSRF tokens can be exposed as `Mono<CsrfToken>` in exchange attributes:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveNotePage {

    @GetMapping("/notes/preview")
    Mono<Rendering> preview(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
                exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("notes/preview")
                .modelAttribute("_csrf", token)
                .modelAttribute("message", "Example content")
                .build());
    }
}
~~~

This assumes `CsrfWebFilter` placed the token publisher on the exchange and the app uses an appropriate view engine/handler to render it. When taking `message` from users or APIs, **escape output for the target context** rather than concatenating HTML directly.

### 11.3. A Reactive Flow Is Not Automatically Immune to XSS

~~~java
// Not a Mono/Flux issue if downstream HTML rendering is flawed.
Mono<String> userInput = service.loadUntrustedNote();
~~~

If the frontend receives the note and executes `target.innerHTML = note`, XSS can occur. If the frontend uses `target.textContent = note`, the same data renders as text. Choosing WebFlux over Servlet **does not change the Same-Origin Policy or DOM protection responsibilities**.

## 12. Testing: Two Independent Yet Related Dimensions

**Test suites should cover both branches:**

1. **CSRF baseline:** Write requests missing/carrying invalid tokens are rejected; requests with valid tokens and proper permissions are processed.
2. **XSS defense:** Untrusted data never becomes executable HTML/script; test output encoding, DOM sinks, CSP, and key rendering points.

A test proving a tokenless `POST` returns `403` does not prove the app resists XSS. Conversely, a test confirming input escaping does not prove off-origin `POST`s are blocked by the CSRF filter.

### 12.1. Scenario Matrix

| Scenario | CSRF Token | XSS / Execution Source | Expected Result |
|---|---|---|---|
| `POST` from external page ignorant of token | Missing/wrong | No script in app origin | Rejected by CSRF filter if within protection scope |
| Valid `POST` from app form | Valid | No XSS | Passes CSRF; still needs authentication/authorization |
| User text containing markup, rendered with `th:text` | Irrelevant | Must not become code | Content escaped and displayed as text |
| User text fed into uncontrolled `innerHTML` | Irrelevant | DOM XSS risk | Test must catch unsafe sink; fix rendering |
| XSS running inside app origin | Can access valid tokens | Present | CSRF tokens are **not** a reliable boundary against that script |
| Attacker compromises only a sibling subdomain | Cannot read app tokens if SOP holds | Cross-origin | App CSRF tokens remain valuable even if `SameSite` allows cookies |
| Session cookie set to `HttpOnly` | Separate CSRF token if needed | Same-origin XSS | Cannot directly read session ID; script can still send cookie-bearing requests |
| CSP in `Report-Only` mode | As CSRF-configured | XSS vector can still run | Reports collected without blocking |
| Action with re-authentication | Present | XSS can trigger requests | Extra verification reduces impact; needs abuse-resistant design |

### 12.2. Servlet `MockMvc`: Does the CSRF Filter Work?

Assume the app has `POST /notes/save` returning `204 No Content` on success and protected by `SecurityFilterChain`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfServletDefenseTests {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenIsRejected() throws Exception {
        mvc.perform(post("/notes/save")
                .with(user("alice"))
                .param("body", "Content"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsRejected() throws Exception {
        mvc.perform(post("/notes/save")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("body", "Content"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenPassesCsrfLayer() throws Exception {
        mvc.perform(post("/notes/save")
                .with(user("alice"))
                .with(csrf())
                .param("body", "Content"))
            .andExpect(status().isNoContent());
    }
}
~~~

`with(user("alice"))` is mock authentication; `with(csrf())` is a test helper and does not fully simulate a browser reading HTML and sending real tokens. The last test assumes the endpoint returns `204` and the user has permission. This is a **CSRF-layer test**, not an XSS test.

### 12.3. Servlet `MockMvc`: Verifying Output Encoding in Views

With `GET /notes/preview` using `th:text` as in Section 3, tests can pass **benign** markup to verify output is not rendered as an actual HTML tag:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class EscapingServletTests {

    @Autowired MockMvc mvc;

    @Test
    void untrustedMarkupIsRenderedAsText() throws Exception {
        mvc.perform(get("/notes/preview")
                .with(user("alice"))
                .param("message", "<em>test</em>"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("&lt;em&gt;test&lt;/em&gt;")));
    }
}
~~~

This example assumes Thymeleaf's `th:text` outputs character-escaped HTML matching the assertion. With other template engines, what matters is that **the real DOM produces no `em` element from the input**, not necessarily identical byte escaping. Browser-based DOM tests should supplement this, especially for DOM XSS after JavaScript processes responses.

### 12.4. Reactive `WebTestClient`: Checking the CSRF `WebFilter`

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class CsrfReactiveDefenseTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void postWithoutTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/notes/save")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void postWithTokenPassesCsrfLayer() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/notes/save")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

The final test assumes the Reactive endpoint accepts the request and returns `204`. To test XSS in WebFlux, test response/view rendering with untrusted data and, for DOM sinks, use browser automation in an authorized environment. `WebTestClient` itself does not execute JavaScript in a browser.

### 12.5. Safe Browser Testing for XSS/CSRF

A test plan executable in an **authorized test environment**:

1. Open pages reflecting input; test **benign** markup like `<em>test</em>` and confirm the DOM renders plain text without unexpected HTML elements.
2. Audit sources taking data from query strings, fragments, `postMessage`, APIs, forms, and storage; inspect any insertion into `innerHTML`/DOM sinks.
3. Confirm pages emit **CSP in enforce mode** when required; `Report-Only` only gathers reports.
4. Verify there are no unauthorized inline scripts/event handlers and that nonces/hashes follow proper lifecycles.
5. Verify `GET` is read-only and the CSRF filter still rejects `POST`s missing or carrying invalid tokens.
6. Create two sessions A/B to confirm per-session tokens cannot be swapped when binding is required.
7. Verify session cookie `HttpOnly`, `Secure`, and `SameSite` flags; never confuse JS being unable to read cookies with JS being unable to issue authenticated requests.
8. Review sensitive operations (transfers, MFA changes, account deletion) for proper re-confirmation steps limiting what can be reused inside a compromised session.

Never test XSS exploitation against live pages or real user data; injection and execution checks must stay strictly within authorized test environments using test data.

## 13. Business Controls When the Browser Is Compromised

When a malicious script runs inside the same origin, the server struggles to tell it from the legitimate frontend using CSRF tokens alone. Business-layer constraints can still **limit blast radius**:

- **Per-resource and per-action authorization:** Even with a valid CSRF token, a user cannot view data or perform actions outside their privileges.
- **Re-authentication / step-up** for high-risk actions: require current password, WebAuthn user verification, or another independent factor. Simply asking to "resend the CSRF token" is not step-up authentication.
- **Transaction limits and alerts:** Detect anomalous changes, enforce risk controls, and trigger out-of-band confirmations when needed.
- **Auditing and revocation:** Maintain capabilities to detect abuse, terminate sessions, and investigate post-incident.
- **Minimize JavaScript privileges:** Never store sensitive access/refresh tokens arbitrarily in DOM/storage readable by all scripts; isolate third-party components.
- **Origin isolation** for untrusted user content or rich documents where architecture permits, using sandboxes and origin-checked messaging.

These layers limit impact yet **never replace the primary goal of preventing XSS execution in the first place**.

## 14. Diagnosing and Responding When XSS Weakens CSRF

### 14.1. Common Misconceptions Matrix

| Claim | Why Is It Wrong or Insufficient? |
|---|---|
| "Our CSRF token is 256 bits long so XSS cannot bypass it." | Same-origin XSS can **use the validly issued token** without guessing it |
| "We set `HttpOnly` so XSS isn't dangerous." | `HttpOnly` blocks reading cookies, not the browser sending cookies on same-origin script requests |
| "`SameSite=Strict` blocks XSS scripts." | Same-origin scripts are not treated as cross-site by `SameSite` |
| "CSRF tokens are HMAC-signed so attackers cannot act." | If a script uses the active session's validly signed token, it needs no forged signature |
| "Masked tokens change on every render so XSS cannot read them." | Masking does not stop DOM scripts from reading the active valid representation |
| "We configured CORS for the app's origin only so we are safe." | XSS inside the app's origin runs inside the exact allowed origin |
| "Having a CSP header in responses is enough." | CSP may be loose, in `Report-Only`, or fail to cover all sinks/execution paths |
| "Just disable CSRF for simplicity and fix XSS instead." | Different risks; disabling CSRF opens forged off-origin request paths |
| "XSS only happens if `<script>` tags are rendered." | DOM sinks, event handlers, URLs, and HTML contexts also enable code execution |
| "WebFlux auto-escapes because it's reactive." | Browser/DOM semantics do not depend on Servlet vs. Reactive |
| "XSS on a same-site blog means reading app forms." | If **cross-origin**, SOP can still block reads; `SameSite` and SOP are distinct mechanisms |

### 14.2. Evidence-Based Incident Response Workflow

If real XSS is discovered:

1. **Isolate entry point and execution sink:** Which input was rendered unsafely? Reflected, stored, or DOM-based? Which URLs/pages are affected?
2. **Block source and fix sink:** Apply safe output encoding/sanitizers/DOM APIs; clean up malicious stored payloads if present.
3. **Contain impact:** Temporarily restrict sensitive features, enable extra controls, or notify appropriately for incident severity.
4. **Review sessions and tokens:** Assess whether unauthorized requests occurred or credentials/tokens leaked; invalidate sessions, revoke credentials, and rotate keys when **evidence or risk warrants it**.
5. **Inspect logs without leaking secrets:** Focus on anomalous operations, routes, users, timestamps, origins, and policies. Never log full session IDs, access tokens, or CSRF tokens.
6. **Add regression tests:** Cover output encoding, DOM sinks, CSP, authorization, and CSRF baselines.
7. **Audit shared patterns:** Search other pages, dependencies, or components for the same unsafe rendering pattern.
8. **Maintain defense in depth:** Never remove CSRF, `HttpOnly`, `Secure`, `SameSite`, or CSP merely because one XSS spot was patched.

Never claim "rotating CSRF tokens fixed the XSS". While XSS still runs, it can keep using newly issued valid tokens. **You must eliminate the root cause executing untrusted code.**

## 15. Self-Assessment Questions

**Question 1.** Why does a hidden CSRF token block a form `POST` from `evil.other.test` yet potentially fail against an XSS script running inside `app.example.com`?

**Answer:** Off-origin pages are typically prevented by SOP/CORS from reading tokens in the app's DOM/responses. XSS running inside the app's origin can read tokens rendered to the page or invoke token channels used by legitimate code.

**Question 2.** The session cookie is `HttpOnly; Secure; SameSite=Strict`. Can an XSS script running inside the application page call APIs in that session?

**Answer:** Yes. `HttpOnly` prevents scripts from reading the cookie directly, yet the browser still automatically sends cookies on valid same-origin requests. `SameSite=Strict` does not stop same-site/same-origin requests. APIs still need authorization and additional safeguards.

**Question 3.** An app uses session-bound signed double-submit tokens. Does an XSS script need to know the HMAC key to send requests carrying the current session's valid token?

**Answer:** Not necessarily. If the script reads or obtains the valid token already issued in that session, it does not need to sign a new token. HMAC protects integrity and session binding, not distinguishing XSS scripts from legitimate same-origin frontend scripts.

**Question 4.** Subdomain `blog.example.com` is compromised while `app.example.com` has no XSS. Are CSRF tokens useless since both hosts are same-site?

**Answer:** No. They remain **two different origins**; SOP normally blocks `blog` from reading the app's tokens. `SameSite` might not stop cookies on a same-site request, making CSRF tokens all the more important.

**Question 5.** Why is `textContent` generally safer than `innerHTML` when you only want to display a text note?

**Answer:** `textContent` treats the value as text; `innerHTML` instructs the browser to parse and construct markup, opening paths for untrusted constructs with dangerous behavior. When rich HTML is mandatory, use an allowlist sanitizer and proper sink controls.

**Question 6.** Can CSP be used to skip output encoding?

**Answer:** No. CSP restricts execution when flaws occur; context-aware output encoding/sanitization prevents data from becoming code in the first place. Weak or misconfigured CSP, or already-permitted code paths, can still cause impact.

**Question 7.** A `MockMvc` test for a tokenless `POST` returns `403`, and a `POST` with a token returns `204`. Is that enough to conclude there is no XSS?

**Answer:** No. That tests only the CSRF filter. You must test that untrusted data renders safely and browsers never execute unintended HTML/JavaScript.

## Conclusion

The **key assumption of CSRF tokens** is that off-origin attackers can trigger requests yet **cannot know or supply the exact token issued by the application** inside its trusted context. **XSS executing inside the application's origin** breaks that assumption: untrusted scripts can read DOM/tokens or invoke same-origin frontend APIs while the browser keeps attaching `HttpOnly` session cookies per its rules.

This **does not make CSRF tokens useless**. Tokens still block forged requests from other origins and remain an essential defense layer. However, they cannot replace **output encoding, safe DOM APIs, HTML sanitization, CSP/Trusted Types, session protection, and authorization**. Conversely, strong XSS prevention is never a reason to drop CSRF on endpoints using automatically sent credentials.

With **Spring Security Servlet** (`CsrfFilter`, `HttpSessionCsrfTokenRepository`) and **Reactive/WebFlux** (`CsrfWebFilter`, `WebSessionServerCsrfTokenRepository`), test **two independent capabilities**: write requests missing/carrying wrong tokens are rejected, and untrusted data never executes as code within the origin. Only when both hold do CORS, CSP, HSTS, HTTP firewall, cookie/session controls, and CSRF reinforce one another effectively in **SPRING_SECURITY_HTTP_PROTECTION**.

## References

- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-aware encoding, safe DOM APIs, CSP, and limitations.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, double-submit tokens, and relationship to XSS.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): boundaries on reading/accessing content across origins.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): configuring CSP and execution restriction layers.
- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): filters, repositories, request handlers, token masking, and SPAs.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF in Reactive applications.
