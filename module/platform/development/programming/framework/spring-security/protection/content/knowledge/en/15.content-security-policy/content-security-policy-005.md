# script-src, style-src, and Inline Code

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Context: Why Do JavaScript and CSS Need Separate Rules?

On a website, JavaScript can read or modify the DOM, interact with UI state, and call APIs; CSS controls visual layout, loads additional images/fonts, and can obscure content or craft misleading interfaces. If an application inserts user-controlled HTML directly into a page, an attacker can try injecting unwanted scripts, event handler attributes, or styles.

**Content Security Policy (CSP)** is a defense layer applied by the **browser** based on HTTP response headers provided by the application. Two critical directives:

- `script-src`: sets sources and specific conditions allowing JavaScript execution.
- `style-src`: sets sources and specific conditions allowing CSS application.

The tricky part is not writing the directive names, but distinguishing **external files** from **inline code**. The exact same policy can allow `/js/app.js` while rejecting `<script>alert(1)</script>`, or allow `/css/main.css` while rejecting `style="color:red"`.

Example:

~~~html
<!-- JS/CSS files from URLs -->
<script src="/js/app.js"></script>
<link rel="stylesheet" href="/css/app.css">

<!-- Inline code placed directly inside HTML -->
<script>initPage();</script>
<button onclick="submitForm()">Submit</button>
<style>.banner { color: navy; }</style>
<p style="color: red;">Warning</p>
~~~

With the policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'
~~~

the two same-origin files are generally allowed to load, whereas the inline script/style snippets above are rejected without a suitable inline allowance mechanism.

**Lesson objective:** accurately explain the behavior of `script-src`, `style-src`, and granular directives; handle inline code via refactoring, nonces, or hashes; configure equivalents in Spring Security Servlet and WebFlux; verify the policy in the browser rather than merely checking headers.

## 2. Reading a Source List: Same Origin Does Not Mean Inline

Each directive typically consists of a name and one or more *source expressions*:

~~~http
Content-Security-Policy: script-src 'self' https://static.example.net; style-src 'self' https://styles.example.net
~~~

| Expression | Practical Meaning |
|---|---|
| `'self'` | Same origin as the document: matching scheme, host, and port |
| `'none'` | No sources allowed; used alone in a source list |
| `https://static.example.net` | Allows a source matching the specified origin/URL per CSP rules |
| `https:` | Broad allowance for HTTPS sources, usually too permissive for scripts |
| `'unsafe-inline'` | Allows broad forms of inline scripts/styles; weakens protection if used indiscriminately |
| `'unsafe-eval'` | Allows JavaScript string-to-code compilation mechanisms within the corresponding CSP scope |
| `'nonce-...'` | Allows specific inline script/style elements with a matching `nonce` attribute |
| `'sha256-...'`, `'sha384-...'`, `'sha512-...'` | Allows inline code whose content matches the hash value; also depends on code type and directive |

`'self'` does not include all subdomains. If a page runs on `https://app.example.com`, a script from `https://cdn.example.com` is **cross-origin** and is not automatically allowed. Conversely, `'self'` also does not grant permission for JavaScript written directly inside HTML.

When `script-src` or `style-src` is **omitted**, the browser can fall back to `default-src` along the corresponding fallback chain. When a specialized directive is present, its source list **does not automatically inherit** sources from `default-src`.

~~~http
Content-Security-Policy: default-src 'self'; script-src https://scripts.example.net
~~~

In this example, scripts from the page's own origin can be denied because `script-src` only lists the external script source. To allow both:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://scripts.example.net
~~~

## 3. Which Execution Forms Does script-src Control?

Scripts can enter a page through several paths:

~~~html
<!-- A. External script -->
<script src="/js/main.js"></script>

<!-- B. Inline script -->
<script>
  console.log("ready");
</script>

<!-- C. Inline event handler -->
<button onclick="saveDraft()">Save</button>

<!-- D. JavaScript URL -->
<a href="javascript:alert('demo')">Test</a>
~~~

With `script-src 'self'` and no inline allowance, case A is allowed to load if the URL is same-origin; B and C are generally blocked when the browser attempts execution. The JavaScript URL in case D also belongs to inline script forms that CSP can block.

An example with untrusted data:

~~~html
<div class="comment">
  <img src="/does-not-exist" onerror="alert('XSS demo')">
</div>
~~~

If the comment is inserted into the DOM as executable HTML, `onerror` can run. `script-src 'self'` adds a barrier blocking inline handlers. However, CSP blocking the handler **does not fix the bug of inserting user data as HTML**, and spoofed content may still render. The application must still perform context-aware escaping and sanitize if users are genuinely allowed to input HTML.

### Why Do Scripts from Allowed Sources Still Carry Risk?

A script from an origin in the `script-src` allowlist can still load even if its code is malicious. Scenarios to consider include file upload systems that serve JavaScript from the same origin, compromised CDNs, or third-party libraries exhibiting unwanted behavior. Source-based CSP **does not replace** source code governance, upload path security, dependency auditing, or DOM XSS avoidance.

## 4. script-src-elem and script-src-attr in CSP Level 3

CSP Level 3 provides finer separation:

- `script-src-elem`: rules for `<script>` elements, including external script loads and inline scripts inside those tags.
- `script-src-attr`: rules for JavaScript in event handler attributes such as `onclick` or `onerror`.
- `script-src`: general rules for script behaviors within its scope, and the fallback source for the granular directives when omitted.

When checking a script element, the browser checks `script-src-elem` first; if absent, it uses `script-src`, then `default-src`. For inline event handlers, precedence is `script-src-attr`, then `script-src`, and finally `default-src`.

Example:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-attr 'none'; object-src 'none'
~~~

Same-origin external scripts can still load. Event handlers in attributes are explicitly blocked by `script-src-attr 'none'`; in browsers not supporting this directive yet, `script-src 'self'` still disallows regular inline handlers.

**Fallback pitfall:**

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-elem https://static.example.net; script-src-attr 'none'
~~~

In browsers supporting `script-src-elem`, a script from `/js/app.js` **is not automatically allowed** just because `script-src 'self'` is present: script element sources were explicitly set to `https://static.example.net`. To allow both:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-elem 'self' https://static.example.net; script-src-attr 'none'
~~~

| Script Type | Priority Directive | When Priority Directive Is Absent |
|---|---|---|
| `<script src="...">` | `script-src-elem` | `script-src` → `default-src` |
| `<script>...</script>` | `script-src-elem` | `script-src` → `default-src` |
| `onclick`, `onerror` | `script-src-attr` | `script-src` → `default-src` |
| Other script behaviors, e.g., string-to-code evaluation | `script-src` and matching keywords | `default-src` per the behavior's rules |

Granular support can vary across browser versions; deployed policies should be verified on the browsers actual users run.

## 5. style-src: External Stylesheets, Style Blocks, and Style Attributes

CSS also has multiple ways into a page:

~~~html
<!-- A. External stylesheet -->
<link rel="stylesheet" href="/css/layout.css">

<!-- B. Inline style block -->
<style>
  .notice { color: darkred; }
</style>

<!-- C. Inline style attribute -->
<div style="font-weight: bold">Notice</div>
~~~

With:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'
~~~

same-origin stylesheet A is allowed, while B and C lack inline permission under this policy. This easily affects UI libraries that generate dynamic `<style>` tags or templates heavily using `style` attributes.

CSP Level 3 adds:

- `style-src-elem`: rules for stylesheets associated with `<link rel="stylesheet">` and `<style>` tags.
- `style-src-attr`: rules applying to HTML `style="..."` attributes.

Like scripts, the fallback is:

| CSS Type | Priority Directive | Fallback |
|---|---|---|
| `<link rel="stylesheet">` | `style-src-elem` | `style-src` → `default-src` |
| `<style>...</style>` | `style-src-elem` | `style-src` → `default-src` |
| `style="..."` | `style-src-attr` | `style-src` → `default-src` |

Example splitting restrictions:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'; style-src-elem 'self'; style-src-attr 'none'
~~~

This policy intentionally allows same-origin stylesheets while forbidding inline `style` attributes. If `style-src-elem` and `style-src-attr` are removed, the browser falls back to `style-src 'self'` per the appropriate fallback rule.

**Distinguishing URLs loaded from inside CSS:** `style-src` controls stylesheets, whereas image URLs in `background-image: url(...)` are additionally governed by `img-src` and fonts are governed by `font-src`. A stylesheet may load successfully while background images or fonts are still refused.

**Evaluation boundary:** certain CSSOM operations from JavaScript (such as updating style properties via DOM APIs) behave differently from injecting `style="..."` directly into HTML. Test the exact UI update flows your application uses; do not assume `style-src` stops every visual change made by scripts already permitted to run.

## 6. Two Preferred Options When Handling Inline Code

For both JavaScript and CSS, the easiest-to-control approaches are usually **moving content to separate files** or **allowing it selectively with nonces/hashes**.

### 6.1. Moving Inline JavaScript to a File

Before refactoring:

~~~html
<button id="save" onclick="saveDraft()">Save</button>
<script>
  function saveDraft() {
    console.log("saved");
  }
</script>
~~~

After refactoring:

~~~html
<button id="save" type="button">Save</button>
<script src="/js/draft.js" defer></script>
~~~

~~~javascript
// /js/draft.js — file served from the same origin
document.getElementById("save").addEventListener("click", () => {
  console.log("saved");
});
~~~

With `script-src 'self'`, `/js/draft.js` is permitted to load under CSP, while writing handlers directly in attributes is no longer necessary.

### 6.2. Moving Inline CSS to a Stylesheet

Before:

~~~html
<p style="color: darkred; font-weight: bold">Error occurred</p>
~~~

After:

~~~html
<link rel="stylesheet" href="/css/site.css">
<p class="error-message">Error occurred</p>
~~~

~~~css
/* /css/site.css */
.error-message {
  color: darkred;
  font-weight: bold;
}
~~~

With `style-src 'self'`, the stylesheet is permitted to load; the page no longer relies on inline style attributes.

**Why prefer this approach?** Scripts/CSS in files have clear URLs, are easy to inventory, and are easy to test. However, this does not automatically guarantee code safety: file contents, origins, and deployment pipelines must still be secured.

## 7. Nonce: Allowing Exact Trusted Script and Style Elements

A **nonce** is an unpredictable value generated fresh for each HTML response. The server authorizes specific `<script>` or `<style>` elements by placing the nonce value in both the CSP header and the `nonce` attribute of trusted elements.

Suppose the server generates nonce `DEMO_RANDOM_VALUE_PER_RESPONSE`, used here only to illustrate syntax:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-DEMO_RANDOM_VALUE_PER_RESPONSE'; style-src 'self' 'nonce-DEMO_RANDOM_VALUE_PER_RESPONSE'; object-src 'none'; base-uri 'self'
~~~

In the HTML of **that exact response**:

~~~html
<script nonce="DEMO_RANDOM_VALUE_PER_RESPONSE">
  initializeApp();
</script>

<style nonce="DEMO_RANDOM_VALUE_PER_RESPONSE">
  .banner { color: navy; }
</style>
~~~

Nonce-supporting browsers can allow the script/style blocks above, while inline blocks lacking a valid nonce remain rejected. This does **not** mean every inline handler or inline style attribute with the same string is allowed: nonces are a mechanism tied to supported elements (notably `<script>` and `<style>`), not a way to add `nonce` to `onclick` or `style="..."`.

### Mandatory Requirements When Using Nonces

1. Generate nonces using a **cryptographically secure** random generator—never fixed strings, timestamps, sequential numbers, or predictable values.
2. Generate a **fresh value for every HTML response**, placing the same value in the CSP header and trusted elements of that response.
3. Ensure user-controlled data cannot obtain the nonce or attach it to injected scripts. If an application lets an attacker alter markup of a nonced script element, CSP cannot guarantee safety.
4. Coordinate with template rendering and caching: headers and HTML must share the matching nonce; caching must never accidentally turn a nonce into a long-lived value reused across users.
5. Avoid putting a CSP nonce inside a constant string in Spring Security config. `policyDirectives("script-src 'nonce-fixed'")` only writes a static string; it does not generate dynamic nonces.
6. Do not treat the nonce as an application secret for user authentication; it is a per-response CSP token used by the browser during document processing.

**Do not use nonces to auto-fix every violation.** If a page already contains untrusted third-party scripts or handlers, adding nonces to them simply grants more execution power. You must determine which code is genuinely trusted.

## 8. Hash: Allowing by Exact Content

Another option is declaring the hash of a trusted inline snippet:

~~~http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH_OF_INLINE_SCRIPT'; object-src 'none'
~~~

~~~html
<script>initializeApp();</script>
~~~

In the example, `BASE64_HASH_OF_INLINE_SCRIPT` is a **placeholder**, not a valid hash. In real usage, the server must compute SHA-256 over the **exact script byte/character content** per CSP rules and Base64-encode it. Changing a single character, space, or newline can invalidate the hash. Do not include the `<script>` tags themselves in the hashed content.

Example command in an environment with OpenSSL to obtain the hash of the **exact** string `initializeApp();` (without a trailing newline):

~~~bash
printf %s 'initializeApp();' | openssl dgst -sha256 -binary | openssl base64 -A
~~~

Then add the result to the directive as `'sha256-<Base64-value>'`. For multiline or indented inline scripts, compute the hash over the exact content between the opening and closing tags. In many browsers, DevTools violation messages suggest the hash of the blocked snippet; still verify it is trusted content before allowing it.

Hashes fit small, **stable** inline scripts/styles well. For inline code that varies per user or session, per-response dynamic nonces are usually easier to manage. `sha256`, `sha384`, and `sha512` are supported CSP algorithms; do not invent formats or use wrong encodings.

### Hash for Style Blocks

The same mechanism applies to a trusted `<style>` tag:

~~~http
Content-Security-Policy: style-src 'self' 'sha256-BASE64_HASH_OF_STYLE_BLOCK'
~~~

~~~html
<style>.notice { color: darkred; }</style>
~~~

The hash must still be computed over the **exact content** of the style block. If a formatter alters whitespace inside the inline CSS, the hash must be regenerated.

### Inline Attributes Differ from Inline Elements

Hashes used directly for `<script>...</script>` or `<style>...</style>` **do not automatically** permit event handlers like `onclick="..."` or `style="..."` attributes. In some cases CSP supports `'unsafe-hashes'` combined with a hash to allow inline attribute contents whose hash matches.

Illustrative syntax example:

~~~http
Content-Security-Policy: script-src 'self'; script-src-attr 'unsafe-hashes' 'sha256-BASE64_HASH_OF_HANDLER'
~~~

Do not use this placeholder in production. `'unsafe-hashes'` risks authorizing that exact handler string if it appears elsewhere via attacker injection; support/interpretation also depends on the browser. **Prefer refactoring event handlers to `addEventListener` and style attributes to CSS classes.** Use attribute hashes only after carefully evaluating compatibility and risk.

## 9. unsafe-inline, unsafe-eval, and strict-dynamic: Understand Before Using

These three keywords often show up when fixing UI bugs or upgrading frameworks, yet their effects are very different.

| Keyword | Used With | Impact and Notes |
|---|---|---|
| `'unsafe-inline'` | Corresponding script/style directive | Allows broad forms of inline code; diminishes blocking of injected content |
| `'unsafe-eval'` | Script execution rules | Relaxes restrictions on APIs turning strings into JavaScript such as `eval`/`Function`; not the same as allowing inline handlers |
| `'strict-dynamic'` | `script-src` | Delegates part of the trust model to scripts authorized by nonce/hash; alters how trusted scripts load subsequent scripts |

### 9.1. Why Is unsafe-inline Dangerous?

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-inline'
~~~

In this configuration, many inline scripts and handlers are allowed to run. If the application still has an HTML injection bug, defense against inline payloads drops sharply. With `style-src 'unsafe-inline'`, restrictions on inline CSS are likewise relaxed. Certain interactions between `'unsafe-inline'` and nonces/hashes differ across CSP/browser versions; that does not make adding `'unsafe-inline'` a safe default fix.

### 9.2. unsafe-eval Does Not Solve the Same Error as unsafe-inline

Some libraries may use:

~~~javascript
const fn = new Function("return 2 + 2");
const result = fn();
~~~

With a script policy disallowing `'unsafe-eval'`, the browser may refuse string-compilation calls like the one above. The preferred remedy is replacing the library or using a build that does not require evaluating strings as code; grant `'unsafe-eval'` only after weighing risks with concrete justification. If the application uses WebAssembly, related rules such as `'wasm-unsafe-eval'` exist and should be evaluated separately per supported browser.

### 9.3. strict-dynamic Is for Advanced Designs

Example policy with a nonce:

~~~http
Content-Security-Policy: script-src 'nonce-NONCE_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
~~~

In supporting browsers, `'strict-dynamic'` allows trust from a nonce/hash-verified script to propagate to scripts it dynamically loads under CSP rules; simultaneously, it can cause host allowlists/`'self'` to be ignored for corresponding script checks. **Do not add `'strict-dynamic'` without understanding how the frontend loads scripts**, especially when the application relies on source allowlists.

To preserve compatibility across browser versions, appropriate fallbacks and target-browser testing may be required. This is an advanced topic; for straightforward server-rendered applications, moving scripts to same-origin files or using nonces/hashes properly is usually simpler to operate.

## 10. Practical CSP Design for an Application with Scripts and Styles

Suppose a dashboard runs at `https://app.example.com`, serves JS/CSS files from the same origin, displays same-origin images, calls an API at `https://api.example.com`, and disallows framing by other pages.

A starting policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-attr 'none'; style-src 'self'; style-src-attr 'none'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

**What this policy allows or blocks:**

| Behavior | Prediction Under CSP | Directive |
|---|---|---|
| Loading `/js/app.js` | Allowed | `script-src 'self'` |
| Loading `https://unknown.example/x.js` | Blocked | `script-src` |
| `<script>alert(1)</script>` without nonce/hash | Blocked | `script-src` |
| `onclick="..."` | Blocked | `script-src-attr 'none'` or fallback |
| Loading `/css/app.css` | Allowed | `style-src 'self'` |
| `<style>...</style>` without nonce/hash | Blocked | `style-src` |
| `style="color:red"` | Blocked | `style-src-attr 'none'` or fallback |
| Calling `fetch("https://api.example.com/profile")` | Allowed by CSP; still depends on API CORS | `connect-src` |
| Loading same-origin images | Allowed | `img-src 'self'` |
| Another website embedding the dashboard in an iframe | Blocked | `frame-ancestors 'none'` |

"Allowed" in the table means **not rejected by this CSP policy**. Other security policies, CORS, network connectivity, server 404/500 responses, or other enforcing CSPs can still affect the outcome.

### When Some Inline Blocks Are Unavoidable

The application can keep its same-origin file policy and add a **dynamic** nonce:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' 'nonce-VALUE_PER_RESPONSE'; script-src-attr 'none'; style-src 'self' 'nonce-VALUE_PER_RESPONSE'; style-src-attr 'none'; img-src 'self'; object-src 'none'; base-uri 'self'
~~~

Script and style blocks with matching nonces are allowed; inline handlers and style attributes remain denied by the attribute directives. This illustrative policy has not yet opened `connect-src`, `font-src`, or other sources; add them to match real application needs when deploying.

## 11. Spring Security Servlet Configuration with a Static Policy

In a Spring MVC application on the Servlet stack, use `SecurityFilterChain` and the headers DSL:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {
    private static final String CSP_POLICY =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "script-src-attr 'none'; " +
            "style-src 'self'; " +
            "style-src-attr 'none'; " +
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.com; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );
        return http.build();
    }
}
~~~

Spring Security places the application-provided directive string into the `Content-Security-Policy` header on responses traversing the applicable chain. This configuration **does not generate nonces or hashes automatically**. On Servlet, you can also use `ContentSecurityPolicyHeaderWriter` if the project registers header writers directly, though the two approaches should not overlap for the same policy.

### When Is a Per-Response Policy Needed?

If HTML templates contain legitimate inline scripts/styles and use nonces, the CSP value must change for **each response**. Never generate a nonce as a `static final` constant or inside `application.yml`. Design a component that generates the nonce before view rendering, passes it into the template model/request, and writes the header matching that nonce before the response commits.

Here is an **illustrative Servlet filter example** showing the flow of generating a nonce and attaching the header (register it only once in the project):

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonceFilter extends OncePerRequestFilter {
    private final SecureRandom secureRandom = new SecureRandom();

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {
        byte[] randomBytes = new byte[16];
        secureRandom.nextBytes(randomBytes);
        String nonce = Base64.getEncoder().encodeToString(randomBytes);

        // View/template must read this exact attribute from the request.
        request.setAttribute("cspNonce", nonce);

        response.setHeader(
            "Content-Security-Policy",
            "default-src 'self'; " +
            "script-src 'self' 'nonce-" + nonce + "'; " +
            "style-src 'self' 'nonce-" + nonce + "'; " +
            "object-src 'none'; base-uri 'self'; form-action 'self'"
        );

        chain.doFilter(request, response);
    }
}
~~~

**This snippet only illustrates the mechanism; it is not a complete production configuration.** Determine which URLs actually return HTML, filter registration placement and ordering, how templates receive the nonce, redirect/error/caching behavior, and remaining security headers. If `http.headers().contentSecurityPolicy(...)` is already active for the same responses, do not let it accidentally overwrite the nonce policy; keep one clear owner responsible for the final header.

With Thymeleaf, you can pass the nonce from request/model to trusted tags:

~~~html
<!-- Template example when cspNonce has been provided in request/model -->
<script th:attr="nonce=${cspNonce}">
  initializeApp();
</script>
<style th:attr="nonce=${cspNonce}">
  .banner { color: navy; }
</style>
~~~

Once rendered into HTML, both `nonce` attributes must receive the **exact value** appearing in that response's CSP header. Never attach a nonce to user-controlled markup.

## 12. Spring Security Reactive/WebFlux Configuration

With WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`. The static script/style policy retains the exact same meaning:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String policy =
                "default-src 'none'; " +
                "script-src 'self'; " +
                "script-src-attr 'none'; " +
                "style-src 'self'; " +
                "style-src-attr 'none'; " +
                "img-src 'self'; " +
                "font-src 'self'; " +
                "connect-src 'self' https://api.example.com; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "form-action 'self'; " +
                "frame-ancestors 'none'";

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(policy)
            )
        );
        return http.build();
    }
}
~~~

If a WebFlux server-rendered frontend requires dynamic nonces, the principle stays the same as Servlet: a `WebFilter`/request handler generates the nonce, supplies it to the renderer, and sets the corresponding header on the HTTP response before committing. Do not copy Servlet's `HttpServletRequest`, `OncePerRequestFilter`, or `ContentSecurityPolicyHeaderWriter` directly into a reactive chain; they are different APIs.

In architectures where the frontend is decoupled from the backend (e.g., HTML/JavaScript served from a CDN and Spring WebFlux returns only JSON), **the HTML document's CSP must be emitted by the system serving HTML**. Attaching CSP to API responses does not automatically become the policy of a page served from another origin.

## 13. Testing Headers and Browser Behavior

### 13.1. Testing Servlet Responses

With Spring Security filters enabled and a valid HTML route like `/dashboard`, MockMvc can be used:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src 'self'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("style-src 'self'")
    ));
~~~

The test above only proves **the server emits the header**, not that inline code was blocked. For a dynamic nonce filter, tests should verify that the nonce in the header differs across responses and matches the nonce in **that response's HTML**, without asserting against a hard-coded nonce.

### 13.2. Testing WebFlux

~~~java
// Inside a test class with WebTestClient and the /dashboard route.
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*script-src 'self'.*"
    );
~~~

### 13.3. Browser Behavior Matrix

On a demo page with CSP `script-src 'self'; style-src 'self'`, no nonce/hash, and no relaxing granular directives:

| Scenario | Expected CSP Outcome |
|---|---|
| Load `/js/app.js` from same origin | Allowed |
| Load script from an origin outside policy | Blocked |
| `<script>console.log(1)</script>` | Blocked |
| `onclick="alert(1)"` | Blocked |
| `href="javascript:alert(1)"` | Blocked when attempting execution |
| Load `/css/app.css` from same origin | Allowed |
| `<style>.x{color:red}</style>` | Blocked |
| `style="color:red"` | Blocked |
| Inline script/style tag with a valid nonce in the corresponding policy | Allowed per nonce condition |
| Inline tag with mismatched nonce and no matching hash | Blocked |

Verification steps:

1. In DevTools Network, select the **HTML document** request; inspect the actual CSP header.
2. Test each case on a page you control, watching Console/Issues to identify the blocking directive.
3. When legitimate script/style elements use nonces/hashes, confirm the nonce appears on the right elements and in the same response's CSP header.
4. Distinguish `Content-Security-Policy-Report-Only` reports from blocking caused by `Content-Security-Policy`. Report-Only by itself **does not block** actions; it only records violations.
5. Test across target browsers, especially when using `script-src-elem`/`script-src-attr`, `style-src-elem`/`style-src-attr`, or `'strict-dynamic'`.

Do not simply execute `alert(1)` in the DevTools Console and conclude whether CSP protects the page. Code run from the Console can face different conditions from HTML/DOM parsed on the page. Always test the application's actual injection point and execution path.

## 14. Diagnosing Deployment Conflicts

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Clicking button has no effect | Inline `onclick` handler blocked by `script-src` or `script-src-attr` | Move to `addEventListener` in a trusted JS file |
| Page errors running template scripts | Inline `<script>` lacks an allowed nonce/hash | Move to a file or issue nonce/hash properly |
| CDN script blocked while internal scripts work | `script-src`/`script-src-elem` omits the CDN | Consider self-hosting or adding the exact vetted source |
| JS from `'self'` is still blocked | A specialized `script-src-elem` or another enforcing CSP is present | Read all headers and the fallback chain |
| CSS disappears after enabling CSP | External stylesheet is missing from `style-src`/`style-src-elem` | Declare the exact CSS source |
| CSS-in-JS or component library loses styling | Dynamic `<style>` tags or style attributes are restricted | Choose a compatible rendering/styling method; evaluate nonce/hash |
| Script hash mismatches after deployment | Whitespace/build output changed | Recompute hash from the exact content received by the browser |
| Nonce appears in header yet script is blocked | HTML nonce differs from header, tag lacks nonce, or another policy blocks it | Inspect HTML response and all CSP headers |
| Nonce stays identical across responses | Constant used or improper caching | Generate nonce per response and adjust caching |
| `new Function(...)` is blocked | Policy restricts string-to-code evaluation | Remove `eval`/`Function` usage or evaluate `'unsafe-eval'` very cautiously |
| No CSP error on script, yet `fetch` fails | `connect-src` or API CORS may block at another step | Separate connection CSP analysis from CORS response checks |
| CSP header is on API but missing on page | Frontend HTML served by another server/CDN | Place policy on actual HTML responses |

### Troubleshooting Principles

- Read the **effective directive name** reported by DevTools; do not loosen `default-src` if the error is solely in scripts or styles.
- If `script-src-elem` or `style-src-elem` is declared, do not expect `script-src`/`style-src` to automatically grant element permissions.
- Never add `'unsafe-inline'` or `'unsafe-eval'` just to make warnings vanish.
- Avoid concatenating request values, arbitrary hostnames, or user input into CSP headers; policies must come from trusted configuration.
- Identify which responses are served by the Spring Security chain and which are altered by a reverse proxy/CDN. When multiple enforcing CSPs exist, the browser enforces **all** policies rather than treating the last one as the sole policy.
- When rolling out a strict policy onto a live product, use `Content-Security-Policy-Report-Only` to observe first, then transition to the enforcing header once legitimate violations are resolved.

## 15. Capstone Practice Exercise

**Scenario:** A Spring MVC dashboard has same-origin JS and CSS files, one widget using an inline handler, and one component rendering a style block at render time. The team wants to block injected code while preserving dashboard functionality.

1. Configure CSP with `script-src 'self'; style-src 'self'` and inspect the HTML response in DevTools.
2. Test `<script>console.log('test')</script>`, `onclick="alert('test')"`, and `<style>.test{color:red}</style>` in a test environment; record the directive blocking each case.
3. Move the `onclick` handler to `addEventListener` inside `/js/app.js`; move the style attribute to a CSS class. Verify functionality still works without `'unsafe-inline'`.
4. For a legitimate script/style block that must stay inline, design a per-response random nonce. Verify the nonce matches between the CSP header and HTML; verify an un-nonced inline block remains blocked.
5. If the script/style is stable, try a hash and observe the effect of changing one character or adding a newline.
6. Add `script-src-attr 'none'` and `style-src-attr 'none'` and observe how browsers handle inline attributes. Record results per target browser.
7. Use `Content-Security-Policy-Report-Only` to evaluate the new policy on a sample page before switching to enforcing mode.
8. Reproduce the same configuration in a WebFlux application; verify header names and browser behavior rather than checking only server code.

**Self-assessment questions:**

1. Why does `script-src 'self'` not grant permission for `<script>...</script>`?
2. How do `script-src-elem` and `script-src-attr` differ? When they are absent, which fallback does the browser use?
3. Why can `style-src 'self'` still block a `style="..."` attribute?
4. What is the difference between a nonce for `<script>` tags and a hash for inline code? When should each be chosen?
5. Why must a nonce vary per response and stay synchronized between headers and HTML?
6. Why does a hash for a script tag not automatically authorize an `onclick` attribute with identical content?
7. How do `'unsafe-inline'` and `'unsafe-eval'` govern different risks?
8. If legitimate JavaScript loads from a CDN yet `fetch` still fails, which additional directive and mechanism should be inspected?

## 16. Key Takeaways

`script-src` and `style-src` are two core CSP directives for constraining **JavaScript** and **CSS**. Allowing files from `'self'` does not mean allowing inline content. When using CSP Level 3, `script-src-elem`/`script-src-attr` and `style-src-elem`/`style-src-attr` specify rules for elements and attributes, while also altering the fallback chain that must be tested.

For legitimate inline content, prefer refactoring into secure external files; when necessary, use per-response random nonces or exact-content hashes, avoiding arbitrary `'unsafe-inline'`/`'unsafe-eval'`. In Spring Security Servlet or WebFlux, the application supplies the directive string and emits the header on **actual HTML documents**; the browser decides what gets blocked. CSP is only one defense layer alongside escaping/sanitization, CSRF, CORS, HSTS, HTTP firewall, and session protection.
