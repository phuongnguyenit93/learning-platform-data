# Limits of Broad Allowlists Alongside unsafe-inline and unsafe-eval

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Why Can a CSP That "Has a Header" Still Provide Very Weak Protection?

**Content Security Policy (CSP)** is a browser-enforced defense layer restricting which resource sources and code execution forms a document may use. In Spring Security, the application supplies the policy string and sends it via the `Content-Security-Policy` header; Spring does not automatically infer which domains are trusted or which execution styles should be permitted.

Consider the policy:

~~~http
Content-Security-Policy: default-src * https: data: blob:; script-src * https: 'unsafe-inline' 'unsafe-eval'; style-src * 'unsafe-inline'
~~~

Even though the response **contains** a CSP header, this policy opens numerous resource-loading paths and JavaScript execution methods. Two major problems:

1. **Overly broad allowlist:** `*`, `https:`, or hard-to-govern host sets allow far more sources than intended.
2. **Relaxed execution rules:** `'unsafe-inline'` and `'unsafe-eval'` remove critical CSP restrictions on JavaScript code.

A weak policy does not mean CSP is completely useless: some restrictions may still apply depending on specific directives, browsers, and sources. However, merely seeing the header in DevTools **does not prove** the application is effectively protected against XSS or unintended data transmission.

### Lesson Objectives

After this lesson, you will be able to:

- Evaluate the difference between specific allowlists and broad sources like `*`, `https:`, and wildcard subdomains.
- Accurately explain `'unsafe-inline'`, `'unsafe-eval'`, and their effects on scripts, handlers, `eval`, and styles.
- Recognize the limits of host allowlists even when sources are `'self'` or an approved CDN.
- Choose remediation paths using trusted script files, nonces/hashes, carefully evaluated `'strict-dynamic'`, and supporting defense layers.
- Write, test, and deploy CSP in Spring Security Servlet/WebFlux, distinguishing CSP errors from CORS/CSRF and other browser errors.

## 2. Placing CSP in a Realistic Threat Model

A page can be attacked when user data is rendered into unsafe HTML, when trusted JavaScript processes strings unsafely, or when an authorized script source is compromised.

~~~mermaid
flowchart TD
    A[Page receives content or code from multiple sources] --> B{Risk source}
    B --> C[HTML injection]
    B --> D[DOM XSS inside allowed script]
    B --> E[Script from CDN or same origin improperly controlled]
    C --> F[Inline script, handler, or external resource]
    D --> G[Code runs in application context]
    E --> G
    F --> H[CSP can block part of the execution paths]
    G --> I[CSP does not verify intent of already-allowed code]
    H --> J[Escaping, sanitization, permissions, tight CSP, source governance]
    I --> J
~~~

**CSP is a supplementary defense, not an HTML filter or code-trust evaluator.** It is especially valuable when an injection bug only lets an attacker insert markup or an unauthorized script. However, if the application already lets a malicious script execute from a valid source, CSP cannot make that script safe.

For this lesson, examine three independent questions:

| Question | Related CSP Mechanism | Issue with Weak Configuration |
|---|---|---|
| **Where** are scripts/resources loaded from? | `script-src`, `style-src`, `img-src`, `connect-src`, etc. | Broad allowlists permit too many sources |
| May **inline** code execute? | `script-src`, `script-src-elem`, `script-src-attr`; corresponding style directives | `'unsafe-inline'` opens multiple execution paths |
| May JavaScript **compile strings into code**? | `'unsafe-eval'` rules in `script-src` or fallback | `'unsafe-eval'` re-enables string-evaluation APIs |

Never fix an issue in one category by loosening another. For instance, adding an image source to `img-src` does not allow `eval`; enabling `'unsafe-eval'` does not grant permission to load external JavaScript from arbitrary hosts.

## 3. Allowlists: How Specific Must They Be to Matter?

A source list is the set of allowed source expressions. You might encounter:

~~~http
script-src 'self'
script-src https://static.example.net
script-src https:
script-src *
script-src https://*.example.net
~~~

These lines illustrate **five different directive values**, not five policies to attach simultaneously.

| Source Expression | General Meaning | Risk or Limitation |
|---|---|---|
| `'none'` | No sources allowed for that directive | Strict, though can break features if uninventoried |
| `'self'` | Same origin as the document | Still trusts any matching script-serving path on that origin |
| `https://static.example.net` | Specific HTTPS source | Depends on that host being securely controlled |
| `https:` | Broad HTTPS sources | Too broad if only 1–2 CDNs are needed |
| `*` | Broad hosts per CSP matching rules | Too broad; does not implicitly include all schemes like `data:` or `blob:` |
| `https://*.example.net` | Multiple subdomains of the specified domain | New or hijacked subdomains can become authorized sources |

`'self'` means **same origin**, not all subdomains; scheme, host, and port all matter. Subdomain wildcards like `*.example.net` should not be assumed to automatically include the bare apex domain `example.net`. When both apex and subdomains are needed, understand source matching syntax and declare them accurately.

### Example: Two Allowlists That Look Similar Yet Differ in Risk

Suppose an application needs only one script from a CDN:

~~~html
<script src="https://static.example.net/app-v2.js" defer></script>
~~~

Narrow policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' https://static.example.net; object-src 'none'; base-uri 'self'
~~~

Broad policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' https:; object-src 'none'; base-uri 'self'
~~~

In the second policy, vast numbers of other HTTPS hosts become valid script sources. **HTTPS only protects transport to the host; it does not certify that every HTTPS host is trustworthy.**

If injected content creates a script tag with an externally managed HTTPS URL, the second CSP may fail to prevent loading that script. The narrow policy shrinks that surface, though it still depends on whether `static.example.net` and same-origin scripts are safe.

### Do Not Use a Broad default-src as a Shortcut

~~~http
Content-Security-Policy: default-src https:
~~~

When a specific fetch directive is absent, it can fall back to `default-src`. Consequently, an overly broad `default-src` can inadvertently affect many resource types: scripts, styles, images, fonts, connections, and other fallback-enabled groups.

Instead:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.net; font-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

This policy starts from a closed default and opens exact groups. It is a starting example, **not yet suitable for every app**: pages using iframes, workers, video, other CDNs, or legitimate inline code must be assessed and configured further.

## 4. Why Can an Allowlist of Only Trusted Hosts Still Be Bypassed?

A host appearing in `script-src` is a **CSP-authorized source**; that does not mean every JavaScript file that host might return is trustworthy.

### 4.1. Same-Origin Scripts

~~~http
Content-Security-Policy: script-src 'self'
~~~

If the application lets users upload files and those files can be served from the same origin in an executable form like JavaScript, CSP `'self'` can still let the browser load that file via a script tag. Likewise, a legacy endpoint might return JavaScript constructed from poorly controlled data.

Mitigations:

- Isolate user-uploaded content onto an independent origin that shares no script-execution privilege with the main application page.
- Enforce content types, `Content-Disposition`, appropriate anti-sniffing headers, and file-serving rules.
- Never allow untrusted content endpoints to serve JavaScript embeddable on the same origin.
- Escape/sanitize data contextually and avoid DOM XSS within the application's own code.

### 4.2. CDNs and Third-Party Services

~~~http
Content-Security-Policy: script-src 'self' https://cdn.example.net
~~~

This policy authorizes scripts from the CDN. If the CDN is compromised, its deployment pipeline is tampered with, or untrusted content on that host can serve JavaScript, the source policy cannot distinguish good code from bad code.

For external scripts, consider **Subresource Integrity (SRI)** when versions are pinned and loading mechanisms support it:

~~~html
<script
  src="https://cdn.example.net/vendor-v3.js"
  integrity="sha384-BASE64_DIGEST_OF_APPROVED_FILE"
  crossorigin="anonymous"
  defer></script>
~~~

`BASE64_DIGEST_OF_APPROVED_FILE` is a placeholder; compute the real digest before use. SRI verifies the downloaded file's contents match the declared digest, yet does not fix bugs in approved code or solve all supply chain issues. The CSP allowlist still controls sources, and CORS also affects how SRI checks cross-origin resources.

### 4.3. Wildcard Subdomains and Complex Domains

If an application allows `https://*.example.net` while certain subdomains belong to test environments, arbitrary tenants, upload buckets, or third-party services, the overall source set becomes hard to govern.

You cannot conclude solely from a wildcard that a system is definitely exploitable. The point is that **ownership models and content serving on each subdomain** must be evaluated. Domain-based allowlists are only effective when actual sources remain constrained to the security intent.

## 5. unsafe-inline: Re-Opening Execution Paths from HTML

Inline code includes:

~~~html
<!-- A. Inline script element -->
<script>
  window.pageReady = true;
</script>

<!-- B. Inline event handler -->
<button onclick="refreshData()">Refresh</button>

<!-- C. Handler on another element -->
<img src="/missing.png" onerror="console.log('error')">

<!-- D. JavaScript URL -->
<a href="javascript:console.log('clicked')">Run</a>
~~~

With the policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'
~~~

the browser can load same-origin external scripts while rejecting A, B, C, and D if they lack a valid inline allowance mechanism.

If changed to:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' 'unsafe-inline'
~~~

then many forms of previously blocked inline JavaScript can execute. This is especially dangerous when an application has an HTML injection bug: a payload can run without loading any external script file.

### Why Should unsafe-inline Not Be Used to Fix Template Errors?

A developer might notice a broken page after turning on CSP:

~~~html
<button onclick="saveDraft()">Save</button>
~~~

Instead of enabling `'unsafe-inline'`, move the handler to a managed script:

~~~html
<button id="saveDraftButton" type="button">Save</button>
<script src="/js/draft.js" defer></script>
~~~

~~~javascript
// /js/draft.js — file served and reviewed by the application.
document.getElementById("saveDraftButton")
  .addEventListener("click", () => saveDraft());
~~~

With `script-src 'self'`, the same-origin external script can load. Inline event handlers are no longer needed.

### unsafe-inline Is Not Equivalent to CSP Nonces/Hashes

Example policy with a nonce:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-RANDOM_PER_RESPONSE'
~~~

A trusted script tag with a matching nonce can run; an injected inline tag **without a nonce** remains blocked. With hashes, the browser matches the **exact content** of the code block against the policy's digest.

This is **conditional, narrower authorization** than opening `'unsafe-inline'` for all inline code. Still, nonces/hashes do not fix flaws if you attach nonces or compute hashes for untrusted code itself.

## 6. unsafe-eval: Allowing Strings to Become Executable JavaScript

`'unsafe-eval'` is a distinct keyword, not synonymous with `'unsafe-inline'`.

Example same-origin external JavaScript file:

~~~javascript
// /js/app.js
console.log("Application is running");

// APIs accepting source code as strings:
const calculate = new Function("return 6 * 7");
const answer = calculate();
console.log(answer);

eval("console.log('evaluated string')");
~~~

With:

~~~http
Content-Security-Policy: script-src 'self'
~~~

`/js/app.js` can load, yet mechanisms like `eval(...)` or `new Function(...)` can be blocked at runtime because the policy disallows `'unsafe-eval'`. Certain APIs taking string code to execute, such as `setTimeout("doSomething()", 100)`, also belong to behaviors needing review.

If changed to:

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-eval'
~~~

the browser can permit string-based JavaScript evaluation operations. This policy **does not automatically allow** inline `<script>...</script>` blocks or event handlers without separate inline permission.

### Why Does unsafe-eval Increase Risk?

When legitimate code can compile a string influenced by untrusted data into a JavaScript program, a data-handling bug can escalate into code execution. Blocking string-evaluation mechanisms cuts off certain attack paths; re-enabling `'unsafe-eval'` removes that barrier.

If a library requires eval due to a development build, template compiler, or bundler setting, you should:

1. Check whether an eval-free production build exists.
2. Replace string-evaluation APIs with structured data handling: `JSON.parse(...)`, function dispatchers, or declared action maps.
3. Never concatenate user data into code expressions.
4. Consider enabling `'unsafe-eval'` only after specific evaluation and understanding the residual risk.

Example avoiding eval:

~~~javascript
// Never interpret arbitrary expressions as JavaScript.
const approvedActions = {
  refresh: () => refreshDashboard(),
  save: () => saveDraft()
};

function runApprovedAction(name) {
  const action = approvedActions[name];
  if (!action) {
    throw new Error("Unsupported action");
  }
  action();
}
~~~

The key point is **separating data from executable code**, not swapping `eval(...)` for another string-compilation trick.

### WebAssembly and wasm-unsafe-eval

Some browsers implement `'wasm-unsafe-eval'` to allow WebAssembly compilation/execution when script rules otherwise restrict it, without opening all JavaScript eval APIs.

Illustrative example:

~~~http
Content-Security-Policy: script-src 'self' 'wasm-unsafe-eval'
~~~

Do not confuse `'wasm-unsafe-eval'` with `'unsafe-eval'`: browser support and control scopes are not identical, and `'unsafe-eval'` carries a broader impact. Only add either keyword if the application truly needs that capability and target browsers have been tested.

## 7. Two Unsafe Keywords That Cause Confusion When Combined with Nonces/Hashes

The following policy often appears in legacy-browser compatibility patterns:

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-inline' 'nonce-EXAMPLE_PER_RESPONSE'
~~~

In browsers supporting nonces/hashes per relevant CSP versions, the presence of a nonce or hash in `script-src` causes `'unsafe-inline'` to **be ignored for the relevant inline checks**. Consequently, inline code lacking a nonce/hash is not automatically permitted merely because `'unsafe-inline'` appears in the policy string.

However, an older CSP browser **lacking nonce/hash support** may interpret `'unsafe-inline'` broadly to allow inline code. This can be an intentional compatibility choice, yet you must understand the protection level per browser rather than assuming uniform security everywhere.

### unsafe-inline in script-src Differs from style-src

~~~http
Content-Security-Policy: script-src 'self'; style-src 'self' 'unsafe-inline'
~~~

The policy above does not automatically let inline JavaScript run just because `style-src` has `'unsafe-inline'`; it broadens inline CSS forms within style scope. CSS injection carries its own risks such as altering UI layout, hiding content, or assisting phishing. Therefore, avoid loosening styles without justification as well.

When wanting to separate style elements and style attributes under CSP Level 3, you can use:

~~~http
Content-Security-Policy: style-src 'self'; style-src-elem 'self'; style-src-attr 'none'
~~~

CSP Level 3 browsers prioritize `style-src-elem` for stylesheets/style elements and `style-src-attr` for `style="..."` attributes. Similarly, scripts have `script-src-elem` and `script-src-attr`. Once a granular directive is declared, it does not automatically inherit source expressions from the general directive; understand fallback rules before designing policies.

## 8. Nonce, Hash, and strict-dynamic: Conditional Alternatives

When host allowlists are not strong enough and inline code must be supported, you can shift from "trust every script on a host list" to "authorize trusted bootstrap scripts."

### 8.1. Per-Response Nonce

A template with a legitimate inline script:

~~~html
<script nonce="RANDOM_VALUE_FOR_THIS_RESPONSE">
  initializeDashboard();
</script>
~~~

Header of **the same response**:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-RANDOM_VALUE_FOR_THIS_RESPONSE'
~~~

`RANDOM_VALUE_FOR_THIS_RESPONSE` is a placeholder. In real deployments, the server must generate a cryptographically random, unpredictable nonce **fresh for each HTML response**, matching it in both the header and trusted script tags.

Never use a static nonce stored in application config or sessions. Also never automatically attach nonces to user-controlled markup; doing so grants execution authority to that snippet.

### 8.2. Hash for Truly Static Inline Code

~~~http
Content-Security-Policy: script-src 'self' 'sha256-ACTUAL_BASE64_DIGEST'
~~~

`ACTUAL_BASE64_DIGEST` is a placeholder: compute the SHA-256 digest and Base64-encode the **exact content** between `<script>...</script>`. The hash excludes opening/closing tags and changes whenever whitespace or code changes.

For fixed inline scripts/styles, hashes avoid per-response nonce generation. For inline code varying per request, nonces and safe data rendering are usually more practical. Never auto-hash arbitrary user-supplied HTML strings to allowlist them: that turns untrusted content into authorized code.

### 8.3. strict-dynamic: Trusting a Bootstrap Script Rather Than Entire CDNs

Example:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
~~~

In browsers supporting CSP Level 3, `'strict-dynamic'` allows scripts authorized via nonce/hash to propagate trust to scripts they load **dynamically via appropriate mechanisms**. Simultaneously, host/scheme allowlist expressions in `script-src` may be ignored for script checks under that policy.

This **does not mean every script appearing in the DOM can run**. Parser-inserted scripts lacking a nonce/hash, or loading paths outside trust propagation, can still be blocked. Behavior depends on how the frontend loads scripts and browser CSP support.

In particular, an already-nonced/hashed script tricked into loading an attacker-controlled URL can pull in unwanted code. `'strict-dynamic'` does not replace dynamic URL validation and bootstrap script security.

### Decision Matrix

| Need | Usually Preferred Solution | What to Verify |
|---|---|---|
| Static JavaScript controlled by the app | Same-origin external files, tight source list | Does the origin host untrusted uploads? |
| A few immutable inline scripts | CSP hash | Digest matches HTML after build/render |
| Legitimate inline script on server-rendered page | Per-response nonce | Header, template, and cache stay synchronized |
| App dynamically loads scripts via trusted bootstrap | Nonce/hash + consider `'strict-dynamic'` | Loader, dynamic URLs, browser support |
| Legacy `onclick` event handlers | Refactor to `addEventListener` | Do not add `'unsafe-inline'` just to keep legacy syntax |
| Code using eval in development | Eval-free production build | Avoid enabling `'unsafe-eval'` app-wide |
| Valid WebAssembly blocked | Check `'wasm-unsafe-eval'` per browser | Do not open JavaScript `'unsafe-eval'` unnecessarily |

## 9. CSP Level 3: Precedence Rules and Configuration Traps

CSP Level 3 splits scripts and styles into granular directives:

| Content | Priority Directive | Fallback if Absent |
|---|---|---|
| `<script src="...">` or `<script>...</script>` | `script-src-elem` | `script-src` → `default-src` |
| `onclick="..."`, `onerror="..."` | `script-src-attr` | `script-src` → `default-src` |
| Stylesheet or `<style>...</style>` | `style-src-elem` | `style-src` → `default-src` |
| `style="..."` | `style-src-attr` | `style-src` → `default-src` |

Example:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' 'nonce-RANDOM'; script-src-elem https://static.example.net; script-src-attr 'none'
~~~

In browsers supporting `script-src-elem`, `<script>` tags are governed by the dedicated `script-src-elem` directive. An inline script whose nonce is only in `script-src` can **still be blocked**, because the nonce is not automatically copied into `script-src-elem`. When using nonces for script elements, declare them in the directive actually governing those elements and verify in browsers.

### unsafe-hashes Is Not a Default Fix

Some legacy cases require inline handlers or style attributes. CSP Level 3 offers `'unsafe-hashes'` paired with attribute-content hashes in the matching directive:

~~~http
Content-Security-Policy: script-src 'self'; script-src-attr 'unsafe-hashes' 'sha256-BASE64_DIGEST_OF_HANDLER'
~~~

`BASE64_DIGEST_OF_HANDLER` is only a placeholder. This **authorizes handler content matching the hash**, not one specific DOM button. That same handler string could appear elsewhere; browser support also varies. **Prefer removing inline handlers**, rather than turning `'unsafe-hashes'` into a general fix.

### Do Not Forget object-src, base-uri, and form-action

Even with a tight script policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-RANDOM'
~~~

`form-action` and `base-uri` **do not automatically inherit** `default-src`. If the application wants to restrict submission targets and `<base>` tags, declare them explicitly:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-RANDOM'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

`object-src 'none'` restricts object/embed; `frame-ancestors 'none'` restricts other websites from embedding the current document. Each directive has its own responsibility; you cannot rely solely on `script-src` to block every resource-loading or page-interaction vector.

## 10. Two Scenarios Evaluating Weak Policies

### Scenario A: HTML Injection and unsafe-inline

An application displays user-entered content:

~~~html
<div class="review">
  <!-- User data should have been escaped before rendering -->
  <img src="/not-found" onerror="console.log('inline handler executed')">
</div>
~~~

This is a non-exfiltrating demo, yet it demonstrates the execution path: when the image fails to load, the inline handler can run if the policy permits it.

| Policy | Prediction in Supporting Browsers |
|---|---|
| `script-src 'self'` | Inline handler is blocked |
| `script-src 'self' 'unsafe-inline'` | Inline handler can run |
| `script-src 'self'; script-src-attr 'none'` | Handler explicitly blocked by granular directive |
| Valid nonce policy, but handler has no separate inline allowance | Handler remains blocked |

**Never conclude CSP replaces escaping:** if injection allows displaying spoofed forms, bad links, or external images, users can still be harmed. CSP only blocks specific behaviors matching the policy.

### Scenario B: Legitimate Script Using eval with Unsafe Data

Suppose an internal library runs in `/js/expression-engine.js` with:

~~~javascript
// Illustrating a dangerous API to remove from production code.
function interpretExpression(expression) {
  return new Function("return (" + expression + ")")();
}

console.log(interpretExpression("21 * 2"));
~~~

With `script-src 'self'` lacking `'unsafe-eval'`, string compilation can be blocked. If a developer adds `'unsafe-eval'` so the library runs, the application re-enables string-to-code execution. When `expression` is influenced by untrusted data, the risk is far higher than evaluating a controlled expression.

A better solution is replacing the string-evaluation library with a bounded math parser, choosing actions from a controlled map, or handling structured data. Relying solely on trusted inputs and validation is insufficient to justify an arbitrary eval API.

## 11. Designing a Defense-in-Depth Policy for a Spring App

A hypothetical server-rendered application:

- HTML, JavaScript, and CSS from the same origin `https://app.example.com`.
- A REST API at `https://api.example.net`.
- Product images at `https://images.example.net`.
- Same-origin fonts.
- No iframes/objects/plugins or eval needs.
- Same-origin form submissions.
- One genuinely necessary inline script attached with a per-response random nonce.

Target policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' 'nonce-NONCE_PER_RESPONSE'; script-src-attr 'none'; style-src 'self'; style-src-attr 'none'; img-src 'self' https://images.example.net; font-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

`NONCE_PER_RESPONSE` is a placeholder and must be replaced by a fresh per-response nonce. **Never use this fixed string in production.**

Intentional decisions:

| Decision | Benefit | What to Evaluate |
|---|---|---|
| `default-src 'none'` | Avoids opening undeclared groups | Inventory all auxiliary resources completely |
| `script-src 'self'` | Allows app scripts | Does the origin have unsafe uploads or JS-returning endpoints? |
| Dynamic nonce | Allows trusted inline script tags | Must keep headers and templates/cache synchronized |
| No `'unsafe-inline'` | Blocks many inline XSS paths | Refactor legacy handlers and unnecessary inline scripts |
| No `'unsafe-eval'` | Restricts string-to-code evaluation | Library/build compatibility |
| Exact hosts for `img-src`/`connect-src` | Limits external sources to necessities | CDN host changes, API origin changes, WSS if used |
| `object-src 'none'`, `base-uri 'none'` | Narrows object and base URL injection | Confirm no valid object/base tags are needed |
| `form-action 'self'` | Restricts form submission destinations | Cross-origin SSO/payment forms |

### Minimalist Path When No Inline Scripts Remain

Once scripts/styles are moved into same-origin files, you can drop nonces and run an easy-to-operate static policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.net; font-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

This policy still does not eliminate XSS completely, since same-origin scripts can still contain DOM XSS flaws. Yet it avoids the two major relaxations `'unsafe-inline'`/`'unsafe-eval'` and enforces a clearer allowlist.

## 12. Spring Security Servlet Configuration

Spring MVC/Servlet example using a static policy after moving inline scripts and styles into trusted files:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    private static final String CSP_POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "script-src-attr 'none'; " +
        "style-src 'self'; " +
        "style-src-attr 'none'; " +
        "img-src 'self' https://images.example.net; " +
        "font-src 'self'; " +
        "connect-src 'self' https://api.example.net; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'; " +
        "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );

        // Authentication, authorization, CSRF, CORS, session, etc. are
        // independent protections and must be configured per app requirements.
        return http.build();
    }
}
~~~

Spring Security writes the `Content-Security-Policy` header on responses traversing matching chains. It does not inspect HTML or strip `'unsafe-inline'`/`'unsafe-eval'` automatically if the application requested them.

### When Dynamic Nonces Are Needed in Servlet

`policyDirectives(CSP_POLICY)` with a `static final` string is strictly for **static** policies. If a page genuinely needs per-response nonces, the system must generate a random nonce during request handling, pass it to the template, and emit the header carrying that matching nonce before the response commits.

Do not write:

~~~java
// Wrong: fixed nonce at configuration level, reused across responses.
String policy = "script-src 'self' 'nonce-fixed-value'";
~~~

A sound design has one per-request nonce generator and one clear owner writing the final CSP header. When using a custom filter/header writer, avoid simultaneously letting the static DSL emit an extra conflicting policy.

### Multiple SecurityFilterChain Beans or Frontend CDN

If the application has a chain for `/api/**` and a chain for HTML, verify that **actual HTML responses** receive the intended CSP. Putting the header solely on JSON APIs does not apply that policy to frontend pages served from a separate CDN/origin.

## 13. Spring Security Reactive/WebFlux Configuration

With Reactive/WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String policy =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "script-src-attr 'none'; " +
            "style-src 'self'; " +
            "style-src-attr 'none'; " +
            "img-src 'self' https://images.example.net; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.net; " +
            "object-src 'none'; " +
            "base-uri 'none'; " +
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

The meaning of `script-src`, `'unsafe-inline'`, and `'unsafe-eval'` **does not change** between Servlet and WebFlux, because the browser enforces CSP. The difference is the server API configuring the HTTP security chain.

If WebFlux renders HTML with nonces, you can generate the nonce in a `WebFilter` per request/exchange, pass it to the model, and emit the synchronized header. Never rely on singletons or `ThreadLocal` in reactive processing. A JSON API request does not need its own nonce merely to serve data to HTML on another origin.

## 14. Report-Only and the Policy-Tightening Roadmap

Abruptly switching from a broad policy to a tight one can break UI libraries, inline event handlers, bootstrap scripts, or builds using eval. A live application should test a **candidate policy** via:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; script-src-attr 'none'; style-src 'self'; img-src 'self' https://images.example.net; connect-src 'self' https://api.example.net; object-src 'none'; report-uri /_csp/report
~~~

Report-Only logs violations of the experimental policy, yet **does not block solely because of that experimental policy**. If the response simultaneously carries an enforcing CSP, that enforcing CSP can still block resources.

**Rollout steps:**

1. **Inventory current state:** source lists, CDN scripts, inline scripts/handlers, CSS-in-JS, eval-using libraries, and image/API/font/worker sources.
2. **Classify risk:** which hosts the app genuinely controls, which paths host user uploads, and where `'unsafe-inline'` or `'unsafe-eval'` is still used.
3. **Reduce dependencies:** refactor handlers to `addEventListener`, remove eval, move inline scripts to files, or implement proper nonces/hashes.
4. **Test Report-Only:** inspect Console/reports across target pages and browsers; verify each violation before opening sources.
5. **Enable controlled enforcement:** promote candidate to `Content-Security-Policy`, testing core flows and edge branches.
6. **Monitor regressions:** behind CDNs/proxies, inspect CSP headers on final HTML; avoid unintended overlapping policies.

Do not turn every CSP violation into an automatically added source expression. Violations can stem from extensions, untrusted content, or altered endpoints. What matters is that **legitimate features** work and every allowed source has a clear rationale.

### Multiple Policies: Opening in One Header Does Not Guarantee Effect

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-inline'
Content-Security-Policy: script-src 'self'
~~~

When the browser receives multiple **enforcing** CSPs, all apply. Inline scripts can still be blocked by the second policy even though the first contains `'unsafe-inline'`. This also happens when both Spring Security and a proxy/CDN add headers. Never assume the last policy "overrides" all preceding policies.

## 15. Server-Side Testing with MockMvc and WebTestClient

### 15.1. Servlet: Confirming the Policy String Dropped Both Unsafe Keywords

Assuming the app has HTML route `/dashboard` passing through the Spring Security filter chain and properly configured tests:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src 'self'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        not(containsString("'unsafe-inline'"))
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        not(containsString("'unsafe-eval'"))
    ));
~~~

This test verifies **the header string on server responses**. It does not simulate a browser running inline code or eval. If the route requires authentication, prepare suitable mock authentication to inspect the actual HTML response.

A useful complementary assertion is parsing the policy and verifying `script-src` contains no `*`, scheme-only `https:`, or unapproved hosts. Simple `containsString` checks may fall short for complex rule sets or multiple CSP headers.

### 15.2. Reactive: Checking Headers on HTML Routes

~~~java
// Inside a test class with WebTestClient and the /dashboard HTML route.
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*script-src 'self'.*"
    );
~~~

With WebFlux, you can inspect headers and assert `'unsafe-inline'`/`'unsafe-eval'` are absent. If frontend HTML is returned by another system, these tests must run against the system actually serving HTML to be meaningful.

## 16. Controlled Browser Experiments

### Demo Page and Experiments

Build a test page containing only a same-origin external script and CSP:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'
~~~

Run the experiments below in **an environment you control**. Use illustrative data; never send real data to external domains.

| Experiment | Under Tight Policy | When Relaxing `'unsafe-inline'` or `'unsafe-eval'` |
|---|---|---|
| `<script src="/js/app.js">` | Allowed if same-origin file | Still allowed |
| `<script>console.log('inline')</script>` | Blocked without nonce/hash | Can run when `'unsafe-inline'` is enabled for scripts |
| `onclick="console.log('click')"` | Blocked | Can run with `'unsafe-inline'`, unless a stricter granular directive applies |
| External script calling `eval("2 + 2")` | Blocked when eval is disallowed | Can run when `'unsafe-eval'` is enabled |
| External script calling `new Function("return 42")` | Blocked when eval is disallowed | Can run when `'unsafe-eval'` is enabled |
| Script tag loading from unlisted HTTPS host | Blocked | Neither unsafe keyword authorizes external URLs |
| Script tag from unlisted HTTPS host under `script-src https:` | Can be allowed by broad policy | Does not require unsafe-inline to load external scripts |

**Note:** if you declared `script-src-elem`/`script-src-attr`, outcomes may be governed by those granular directives rather than `script-src`. Read the actual received policy rather than looking at one source expression in isolation.

### Observation Steps

1. Open DevTools → Network, select the **HTML document** request, and read all `Content-Security-Policy` and `Content-Security-Policy-Report-Only` headers.
2. Inspect Console/Issues for `Refused to execute inline script`, `Refused to evaluate a string as JavaScript`, or rejected script source messages.
3. Compare application requirements against the policy under test; distinguish behavior *permitted by CSP* from behavior succeeding due to other conditions.
4. Change one variable at a time in the test environment: open `'unsafe-inline'`, then revert; open `'unsafe-eval'`, then revert. Record which execution path changed.
5. Test target browsers, especially when using nonces/hashes, `'strict-dynamic'`, or `-elem`/`-attr` directives.
6. Confirm after remediation that legitimate scripts/styles still work while unauthorized payloads remain blocked.

Code entered directly in the **DevTools Console** can be handled differently by the browser than code arriving through HTML or application scripts. To measure CSP effectiveness, test through the demo page itself and the document's code-loading pipeline rather than relying solely on Console execution.

## 17. Diagnosing Conflicts When Removing Broad Allowlists and Unsafe Keywords

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Enabling CSP breaks buttons | Inline `onclick` blocked | Move handler to a trusted JS file |
| Inline bootstrap script fails to run | Missing nonce/hash after dropping `'unsafe-inline'` | Move to a file or implement nonce/hash properly |
| Framework throws eval error after tightening CSP | Build/library uses `eval`/`new Function` | Switch to production build or replace library |
| CDN script blocked | Host absent from `script-src` | Vet host and open exact source if needed |
| Script from `'self'` still blocked | Dedicated `script-src-elem` or another CSP present | Check priority directive and all headers |
| Nonced script still blocked | Header/HTML nonce mismatch, wrong directive, or another policy | Check HTML response and all CSPs |
| CSP has `'strict-dynamic'` yet host allowlist behaves differently | Browser may ignore host sources under strict-dynamic | Review bootstrap/loader model and browser support |
| Script still runs despite seeing reports | Likely Report-Only not blocking | Check header name and enforcing policy |
| Works locally, fails in production | CDN/proxy alters headers, different asset hosts, different build | Inspect production HTML, network, and source lists |
| Images/APIs fail to load after tightening `default-src` | `img-src`/`connect-src` omitted | Open only required directives |
| API fetch blocked despite backend returning CORS | Page's `connect-src` restricts destination | Check CSP on frontend HTML |
| Server returns 403 on POST | CSRF/authorization or business logic | Inspect server side; do not loosen CSP |
| Added `'unsafe-eval'` yet inline handler still blocked | Eval differs from inline | Refactor handler or use proper inline mechanism |
| Added `'unsafe-inline'` yet `eval` still blocked | Inline differs from eval | Eliminate eval; do not hastily add unsafe-eval |

### Systematic Troubleshooting Principles

When encountering an error, determine step by step:

1. **Which response** contains the CSP? Is it the actual HTML the browser is rendering?
2. **Which directive** decides the behavior? `script-src`, `script-src-elem`, `script-src-attr`, `connect-src`, or another policy?
3. **Which execution path** is blocked: external file, inline block, event handler, `eval`, WebAssembly, or API connection?
4. **Is the source or code genuinely trusted?** Open only verified paths.
5. **Can code be refactored to remove unsafe needs?** This is usually the most durable solution.
6. **Are other layers**—CORS, CSRF, HSTS, HTTP firewall, cookies/sessions, and data handling—still configured properly?

## 18. Trusted Types and Supplementary Protection Against DOM XSS

CSP helps constrain execution paths from injected markup, yet an application still faces **DOM XSS** risk when legitimate scripts pass untrusted data into DOM APIs capable of parsing HTML or code.

Code example to watch out for:

~~~javascript
// Unsafe if htmlFromUser is not properly controlled:
document.getElementById("content").innerHTML = htmlFromUser;
~~~

A simpler design when only plain text needs rendering:

~~~javascript
document.getElementById("content").textContent = textFromUser;
~~~

In supporting browsers, **Trusted Types** can add a barrier at supported *DOM injection sinks*. Related CSP directives can include:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appPolicy
~~~

The example only illustrates the directives; enabling Trusted Types requires inventorying sinks, writing genuinely safe policies, and checking browser support. Never treat Trusted Types as a substitute for escaping/sanitization, and never write a pass-through policy that blindly returns raw user HTML just to pass checks. On browsers without support, never rely exclusively on this mechanism.

### Overall Limits of CSP

Even a tight CSP does not protect against every flaw:

- An allowed script can still mishandle the DOM or leak data through authorized APIs.
- A server endpoint lacking authorization can still expose data that should be restricted.
- CSRF is mitigated by server mechanisms and proper cookies, not `script-src`.
- CORS governs cross-origin response reads by JavaScript, without replacing CSP or server authorization checks.
- HSTS, secure session cookies, HTTP firewalls, and request validation address distinct risks.

Thus, the goal is not merely "getting a CSP score" or "zero Console errors," but **raising the integrity of trust boundaries from data, HTML, and JavaScript through to the HTTP server**.

## 19. Capstone Practice Exercise

**Scenario:** A Spring Boot dashboard has same-origin scripts, a UI library loaded from a CDN, several legacy `onclick` handlers, development code using `new Function(...)`, and an API at `https://api.example.net`. The current CSP has `script-src https: 'unsafe-inline' 'unsafe-eval'`.

1. Record which script sources are genuinely used. Explain why `https:` grants more hosts than currently needed and replace it with exact approved sources.
2. Create a test page containing a same-origin external script, an inline script, and an inline event handler. Test `script-src 'self'` and then `script-src 'self' 'unsafe-inline'`; record the outcomes.
3. Refactor legacy handlers to `addEventListener` inside a JS file and eliminate the need for `'unsafe-inline'`.
4. Test `eval("2 + 2")` or `new Function("return 42")` from a same-origin JS file; observe the difference with and without `'unsafe-eval'`. Then refactor code to remove string evaluation.
5. Pick one legitimate, static inline script to authorize via hash; for dynamic cases, design per-response nonces and pass them synchronously into templates.
6. If wanting to use `'strict-dynamic'`, identify which bootstrap script gets the nonce/hash, which scripts load dynamically, and URL constraints inside the loader.
7. Configure Spring Security Servlet using `HttpSecurity.headers(...).contentSecurityPolicy(...)` with a static policy once inline code and eval are removed.
8. Repeat the configuration on WebFlux using `ServerHttpSecurity` and verify headers with WebTestClient.
9. Enable the candidate policy in Report-Only in a test environment; reconcile violations with legitimate features before promoting to enforcement.
10. Use the browser to verify blocked and allowed behaviors, separating CSP issues from CORS/CSRF if APIs or forms fail.

**Self-assessment questions:**

1. Why is `script-src https:` weaker than `script-src 'self' https://static.example.net` when the application needs only one CDN?
2. Is `script-src 'self'` always safe if the same origin serves user-uploaded files?
3. Which extra execution paths does `'unsafe-inline'` open, and why can it undermine CSP against HTML injection?
4. Does `'unsafe-eval'` automatically allow `onclick="..."`? Conversely, does `'unsafe-inline'` automatically allow `eval(...)`?
5. When a policy includes both a nonce/hash and `'unsafe-inline'`, is behavior identical across every CSP/browser version?
6. How can `'strict-dynamic'` change the way host allowlists are applied?
7. Why can a script loaded from an allowlisted CDN still pose a risk?
8. Can `script-src-elem` prevent a hash/nonce placed only in `script-src` from applying to script elements as expected?
9. Why does CSP not replace HTML escaping/sanitization, access control, and CSRF protection?
10. How do you verify a new policy takes effect on actual HTML responses when frontend and API have separate origins?

## 20. Key Takeaways

**Broad allowlists, `'unsafe-inline'`, and `'unsafe-eval'` relax CSP along three different dimensions.** Allowing a host or scheme does not make every script served there trustworthy. `'unsafe-inline'` can authorize code directly inside HTML and handlers, while `'unsafe-eval'` opens string-to-JavaScript execution paths. These two keywords **do not replace each other** and should never be added just to silence warnings.

In Spring Security Servlet/WebFlux apps, inventory actual sources, use narrow allowlists, prefer trusted external JS/CSS, eliminate inline handlers/eval, use nonces/hashes appropriately, consider `'strict-dynamic'` only with clear loader understanding, and roll out via Report-Only before testing enforcement. CSP is one defense layer in `SPRING_SECURITY_HTTP_PROTECTION`, working alongside output encoding, Trusted Types where appropriate, CORS, CSRF, HSTS, HTTP firewall, and session protection.
