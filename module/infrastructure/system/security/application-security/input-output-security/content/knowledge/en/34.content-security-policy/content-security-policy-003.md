# Do Not Use `unsafe-inline` and `unsafe-eval` Arbitrarily

## Scope and Objective

Content Security Policy (CSP) is a browser-enforced policy to restrict the sources and behaviors a web page is allowed to use. CSP can reduce the impact of certain Cross-Site Scripting (XSS), injection, and unintended resource-loading flaws. However, an overly broad policy can forfeit most of its protective value. Two source expressions, `'unsafe-inline'` and `'unsafe-eval'`, are often added to keep legacy applications working, yet they loosen critical CSP boundaries.

`'unsafe-inline'` permits certain inline content such as scripts or styles depending on the applicable directive. In `script-src`, it can permit inline scripts, event handlers, and `javascript:` URLs; in `style-src`, it permits inline styles. `'unsafe-eval'` permits APIs that evaluate strings as code, such as `eval()` and `new Function()`, along with similar mechanisms. When these sources are broadly enabled, the browser struggles to distinguish trusted application-authored code from untrusted data injected into the page.

This lesson belongs to the **Content Security Policy** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. CSP is a supplementary defensive layer for those controls; it does not replace keeping data separate from code, output encoding, sanitizers, or authorization.

Core principles:

- Do not enable `'unsafe-inline'` or `'unsafe-eval'` merely to silence console errors or make an old library run.
- Move inline scripts to external JavaScript files, event handlers to `addEventListener()`, and inline styles to static classes/CSS.
- When inline scripts/styles are genuinely required, prefer per-response random nonces or hashes for reviewed static content.
- Eliminate `eval`, `Function`, and string-based timers; if WebAssembly compilation is needed, evaluate the narrow `'wasm-unsafe-eval'` directive instead of enabling broad `'unsafe-eval'`.
- Deploy CSP via HTTP response headers, test with Report-Only first, and only then enforce.
- Test the policy across real browsers and rendering paths; CSP cannot fix XSS occurring in a sink not covered by the policy.

## 1. What Does CSP Control?

CSP is a set of directives in the `Content-Security-Policy` response header. Each directive defines allowed sources or behaviors for a resource type. For example, `script-src` controls script sources, `style-src` controls stylesheets/styles, `img-src` controls images, and `connect-src` controls connections such as fetch/WebSocket depending on the browser.

Simple header example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
```

This policy defaults resources to the current origin, allows scripts only from the current origin, blocks plugin objects, and prevents changing the page's base URL. This is only a starting example; applications must review each resource type and its appropriate directives.

### 1.1. CSP Is Defense in Depth

CSP helps the browser block certain behaviors when an injection flaw occurs, but it does not turn untrusted data into safe data. You still need:

- Input validation against schemas and business rules.
- Canonicalization before comparisons or allowlist checks when multiple equivalent representations exist.
- Sanitization using a dedicated library when the product permits rich HTML.
- Output encoding matching HTML, attribute, URL, JavaScript, or JSON contexts.
- Safe DOM APIs such as `textContent`, avoiding `innerHTML` with untrusted strings.
- Server-side authorization and permission checks for every resource.

If an application concatenates input into JavaScript source or template source, CSP may block some outcomes, but it is not a fix for the root cause. Nor does CSP prevent SQL injection, command injection, or log leaks.

### 1.2. CSP Header vs. Meta Element

Prefer sending the policy via the `Content-Security-Policy` HTTP response header. `<meta http-equiv="Content-Security-Policy">` can be used in some scenarios, but meta policies have limitations: they do not support all directives and only take effect after the browser parses that element. They do not protect content appearing before the meta tag. Directives such as `frame-ancestors` and certain reporting capabilities require an HTTP header.

Do not rely on meta elements as the primary policy for production applications. Set the header at the authoritative application server, reverse proxy, or gateway, and inspect actual responses across routes.

## 2. `'unsafe-inline'` and Its Risks

`'unsafe-inline'` is a source expression that allows inline content under the active directive. Its specific impact depends on the directive and browser capabilities.

### 2.1. Inline Scripts

Example of inline content:

```html
<script>
  initializePage();
</script>
```

If `script-src` allows `'unsafe-inline'`, the browser can execute inline scripts lacking a valid nonce or hash. When an attacker finds an HTML injection sink, injected content can be treated as a script by the browser.

### 2.2. Event Handler Attributes

Example:

```html
<button onclick="submitForm()">Submit</button>
<img src="/missing" onerror="showFallback()">
```

Event handler attributes are inline JavaScript. Allowing `'unsafe-inline'` in `script-src` can permit these handlers to run. Replace them with static code:

```html
<button id="submit-button" type="button">Submit</button>
```

```js
document
  .getElementById("submit-button")
  .addEventListener("click", submitForm);
```

Event-handling code lives in a JavaScript file allowed by CSP; the markup contains no data-generated executable code.

### 2.3. `javascript:` URLs

URLs using the `javascript:` scheme can execute code when activated in certain contexts. Do not use them as links or actions. Use validated `https` or relative URLs and attach event listeners in static code.

CSP can block certain `javascript:` navigations depending on directives and browsers, but the application must still validate schemes and hosts. Do not treat CSP as a URL validator.

### 2.4. Inline Styles

Example:

```html
<div style="color: red; position: absolute">Notice</div>
<style>
  .notice { color: red; }
</style>
```

`'unsafe-inline'` in `style-src` allows inline styles. CSS is not JavaScript, and permitting inline styles does not by itself equate to script execution. However, CSS injection can alter the UI, obscure buttons or warnings, enable UI redressing, or introduce resource-loading risks depending on the browser and supported CSS features.

Prefer classes and static stylesheets:

```html
<div class="notice">Notice</div>
```

```css
.notice {
  color: red;
  position: static;
}
```

### 2.5. `'unsafe-inline'` Is Not a Minor Exception

Adding `'unsafe-inline'` to `script-src` to fix one event handler can grant permission to many other inline scripts. With CSP3, when a script directive includes a nonce or hash source, standards-compliant browsers ignore `'unsafe-inline'` for inline scripts; however, do not rely on this interaction to keep policies confusing or to accommodate legacy browsers. Remove the unsafe source and use explicit nonces or hashes.

For styles, control inline styles separately via `style-src`, `style-src-elem`, and `style-src-attr` where supported by the browser. Do not add `'unsafe-inline'` globally or across directives just because a single component uses a `style` attribute.

## 3. Replacing Inline Scripts with Static Code

Most inline scripts can be moved into external JavaScript files. This lets the code be reviewed, bundled, and managed as an application asset.

Before:

```html
<button onclick="saveProfile()">Save</button>
<script>
  const userName = "...";
  initializeProfile(userName);
</script>
```

After:

```html
<button id="save-profile" type="button">Save</button>
<script src="/assets/profile.js" defer></script>
```

```js
document
  .getElementById("save-profile")
  .addEventListener("click", saveProfile);

async function initializeProfile() {
  const response = await fetch("/api/profile");
  const profile = await response.json();
  document.getElementById("profile-name").textContent = profile.displayName;
}
```

Data is fetched as JSON and displayed via `textContent`; user values are never interpolated directly into script source. If bootstrap data must be passed, use JSON serialization safe for a script context or a dedicated JSON endpoint.

### 3.1. Do Not Create Dynamic Event Handlers

Avoid:

```js
element.setAttribute("onclick", userProvidedCode);
element.onclick = new Function(userProvidedCode);
```

Use a predefined set of actions in code:

```js
const actions = {
  save: saveProfile,
  cancel: cancelEdit
};

const action = actions[button.dataset.action];
if (action) {
  button.addEventListener("click", action);
}
```

`data-action` remains client-modifiable input; mapping through an allowlist object only selects an existing function in code rather than turning that value into new code. The server must still verify authorization for the requested action.

## 4. Using Nonces for Necessary Inline Scripts

A nonce is a random, unpredictable value generated uniquely for a single HTTP response. The server places the nonce in the CSP header and on each allowed inline script/style block. The browser only allows blocks whose nonce matches the policy.

Markup example:

```html
<script nonce="SERVER_GENERATED_NONCE">
  initializeStaticPage();
</script>
```

A nonce is not a long-term secret or authentication token. It is an authorization marker for inline content within a specific response. Any script carrying a nonce must be static code controlled by the application; never insert user input into a block merely because it has a nonce.

### 4.1. Generating Nonces Securely

Requirements:

- Use the platform's cryptographic random generator.
- Use sufficient entropy; standard practice is at least 128 random bits.
- Generate a fresh nonce for every HTML response.
- Use the same nonce in the header and in the allowed blocks of that exact response.
- Do not derive the nonce from query strings, cookies, request headers, or client input.
- Do not log nonces and do not reuse nonces across responses.

Node.js example:

```ts
import { randomBytes } from "node:crypto";

function createCspNonce(): string {
  return randomBytes(16).toString("base64");
}
```

16 random bytes correspond to 128 bits prior to Base64 encoding. Use the runtime's crypto API; do not use `Math.random()` or timestamps.

### 4.2. Attaching Nonces to Responses

Conceptual middleware example:

```ts
app.use((req, res, next) => {
  const nonce = createCspNonce();

  res.locals.cspNonce = nonce;
  res.setHeader(
    "Content-Security-Policy",
    [
      "default-src 'none'",
      `script-src 'self' 'nonce-${nonce}'`,
      `style-src 'self' 'nonce-${nonce}'`,
      "img-src 'self'",
      "font-src 'self'",
      "connect-src 'self'",
      "object-src 'none'",
      "base-uri 'none'",
      "form-action 'self'",
      "frame-ancestors 'none'"
    ].join("; ")
  );

  next();
});
```

Templates attach the nonce only to reviewed static inline blocks:

```html
<script nonce="{{ cspNonce }}">
  initializeStaticPage();
</script>
```

The template engine must encode attributes properly; `cspNonce` is server-generated as Base64 and never sourced from the client. Do not use template interpolation to embed raw user data into scripts. If possible, extract that script into an external file and remove the need for a nonce.

The policy example above is an illustrative baseline, not a complete configuration for all applications. Add or adjust `img-src`, `connect-src`, `frame-src`, `worker-src`, `manifest-src`, and other directives based on actually required resources.

### 4.3. Nonces and Caching

HTML containing a nonce must match its own response's CSP header. If a CDN or shared cache stores an HTML response and serves the same nonce to multiple users, the nonce gets reused and the policy no longer satisfies its per-response goal.

Design practices:

- Avoid shared-caching HTML containing static nonces.
- Use `Cache-Control: no-store` or `private` when appropriate for dynamic/sensitive content.
- If CDN caching is required, only use an edge nonce-replacement mechanism designed and tested so that headers and HTML always match per response.
- Do not cache the CSP header and HTML body under separate keys or timestamps that can drift out of sync.
- Test cache hits, misses, revalidation, and origin errors.

A nonce does not need to remain secret after the response reaches the browser; its value in HTML is observable. Its security relies on an attacker not being able to predict or inject arbitrary content into the response before the nonce is generated.

## 5. Using Hashes for Static Inline Code

A hash source expression authorizes a specific inline block based on its content. Hashes are suitable when scripts/styles are small, static, and do not vary per request.

Directive example:

```http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH'; object-src 'none'; base-uri 'none'
```

The hash must be computed over the exact bytes of the inline content according to CSP rules. Changes to whitespace, newlines, or characters can invalidate the hash.

### 5.1. When to Use Hashes

- Inline script is very small and fixed.
- Content is managed in source control / build pipeline.
- Generating a per-response nonce is unnecessary.
- A process exists to update the hash when the script changes.

### 5.2. Limitations of Hashes

- Every change to inline content requires updating the hash.
- Hashes do not fit scripts whose content is generated dynamically per user or request.
- A CSP hash source is not a way to validate runtime data.
- Inline event handlers need separate handling; CSP3 provides `unsafe-hashes` to allow handlers matching a hash, but migrating handlers to `addEventListener()` is preferred.

Do not add `'unsafe-hashes'` just to retain a large set of legacy event handlers. It broadens execution to any handler matching the hash and makes the policy harder to govern. Moving handlers to static code is usually safer and easier to maintain.

### 5.3. CSP Hashes vs. Subresource Integrity

CSP hash sources and Subresource Integrity (SRI) are related but serve different purposes. A CSP hash can authorize a specific inline block; SRI verifies that the content of an external script or style file matches the hash declared in the `integrity` attribute. SRI does not replace CSP, and CSP hashes do not replace integrity checks for all external resources.

## 6. `'unsafe-eval'` and String Evaluation Risks

`'unsafe-eval'` relaxes CSP to permit APIs that turn strings into code. If untrusted data reaches these APIs, the boundary between data and executable code breaks down.

APIs and behaviors to audit:

- `eval(string)`.
- `new Function(string)`.
- `setTimeout(string, delay)` and `setInterval(string, delay)`.
- Runtime template/expression libraries compiling expressions into JavaScript.
- Certain debug, hot-reload, or source-map mechanisms in development builds.
- WebAssembly compilation, depending on browser and directives used.

Unsafe examples:

```js
// Do not do this: data becomes JavaScript source.
eval(userInput);

// Do not do this: Function constructor compiles strings into code.
const run = new Function(userInput);

// Do not do this: timers receiving code strings.
setTimeout(userInput, 1000);
```

Replace with callbacks or predefined functions:

```js
setTimeout(() => {
  refreshStatus();
}, 1000);
```

### 6.1. Replacing `eval` with Parsers or Explicit Dispatch

If code uses `eval()` to parse JSON, replace it with `JSON.parse()`:

```js
const data = JSON.parse(jsonText);
```

`JSON.parse()` only parses JSON; it does not evaluate JavaScript expressions. After parsing, schema validation, depth/size limits, and proper output handling are still required.

If the application lets users choose an action, map the selection code to predefined functions:

```ts
const handlers = {
  refresh: refreshDashboard,
  export: startExport
} as const;

function runAction(name: keyof typeof handlers) {
  return handlers[name]();
}
```

Do not let input become an arbitrary function name or source code. Verify permissions on the server for any action with side effects.

### 6.2. Template and Expression Engines

Some template engines or expression libraries compile strings into JavaScript at runtime. You should:

- Prefer templates compiled at build time or on the server from reviewed sources.
- Pass data via typed variables/context rather than concatenating input into template source.
- Choose an engine with an eval-free mode if available.
- If users are allowed to author expressions, use a restricted DSL, a dedicated parser, and low-privilege sandboxing; do not rely on CSP to sandbox server-side templates.
- Test production builds to verify the runtime does not call `eval` or `Function`.

Do not enable `'unsafe-eval'` site-wide just because an editor, charting library, or template runtime needs it. Update or replace the dependency, or isolate the feature on a separate origin with an appropriately strict policy.

### 6.3. WebAssembly

WebAssembly compilation can be controlled by CSP. In browsers supporting CSP3, `'wasm-unsafe-eval'` is a narrow source specifically for WebAssembly compilation and does not grant permission to JavaScript `eval()` like `'unsafe-eval'`. If the application genuinely needs WebAssembly, verify target browser support and add this narrow directive to `script-src` only when evidence proves it is necessary.

Do not use `'unsafe-eval'` as a default compatibility workaround for WebAssembly or an uninvestigated library. If older browsers that do not understand the narrow directive must be supported, explicitly evaluate the trade-offs and limit the scope.

## 7. Related CSP Directives

Policies should start with least privilege and open only the required sources.

| Directive | Purpose | Defensive Recommendation |
| --- | --- | --- |
| `default-src` | Fallback for many resource types | Use `'none'` or minimal sources, then open individual directives. |
| `script-src` | Script sources and certain script behaviors | Prefer nonce/hash; avoid `'unsafe-inline'` and `'unsafe-eval'`. |
| `script-src-elem` | Script elements | Can separate script element policy from event handlers. |
| `script-src-attr` | Event handler attributes | Set to `'none'` where possible. |
| `style-src` | Stylesheet and style sources | Prefer CSS files, nonces, or hashes. |
| `style-src-elem` | `<style>` and stylesheet elements | Allow only necessary sources. |
| `style-src-attr` | Inline `style` attributes | Set to `'none'` and use controlled classes/properties. |
| `object-src` | Plugin/object resources | Typically set to `'none'`. |
| `base-uri` | Document base URL | Typically set to `'none'` to prevent base URL hijacking. |
| `frame-ancestors` | Who is allowed to embed the page | Set to `'none'` or allowlist parent origins. |
| `form-action` | Form submission targets | Allow only necessary origins. |
| `connect-src` | fetch, XHR, WebSocket, EventSource, and similar connections | Allowlist required APIs. |
| `img-src` | Image sources | Allow only genuinely required origins/data schemes. |
| `font-src` | Font sources | Allowlist font sources. |
| `worker-src` | Worker, SharedWorker, and ServiceWorker | Allow only necessary worker sources. |

In CSP3, `script-src-elem` and `script-src-attr` allow separating script elements from event handler attributes. When a specialized directive is unsupported or omitted, browsers fall back per CSP rules, typically to `script-src` and then `default-src`. Check compatibility and maintain appropriate fallbacks.

### 7.1. Strict Baseline Example

```http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; script-src-attr 'none'; style-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; style-src-attr 'none'; img-src 'self'; font-src 'self'; connect-src 'self'
```

Replace `{PER_RESPONSE_NONCE}` with the nonce generated for the current response; do not send the literal placeholder. This policy assumes the application only needs same-origin resources and requires no external images, fonts, or APIs. If external sources exist, add exact origins after inventorying; do not broaden to `https:` or `*` out of habit. Note that `script-src 'self'` allows scripts from any same-origin URL matching the resource type; if the application serves uploaded files or user-controlled content on the same origin, move them to a separate origin or enforce a stricter nonce/hash-only script policy. Do not treat `'self'` as safe if an attacker can upload script files to that origin.

The sample policy does not include every directive. `frame-src`, `worker-src`, `manifest-src`, `media-src`, `upgrade-insecure-requests`, or `require-trusted-types-for 'script'` may be needed depending on architecture and browser support. Add directives only once their purpose is identified and tested.

### 7.2. `strict-dynamic`

`strict-dynamic` allows trust from a nonce- or hash-verified script to propagate to scripts it dynamically loads, in browsers supporting CSP3. This is useful for loader/bootstrap scripts, but it alters how host sources are interpreted: in supporting browsers, host/source allowlists may be ignored for scripts when `strict-dynamic` is combined with a nonce or hash.

Use `strict-dynamic` only when you clearly understand which script loaders are trusted and all dynamic script loading paths are controlled. A script with a nonce that subsequently loads a user-controlled URL can expand trust unexpectedly. Check fallbacks for older browsers and do not add `strict-dynamic` as a copy-paste snippet.

## 8. Safe CSP Rollout

Do not switch a large application to a strict policy without first inventorying actual scripts, styles, and resources. A phased rollout helps uncover dependencies still needing inline/eval without keeping indefinite exceptions.

### 8.1. Inventory

Collect:

- Inline `<script>` and `<style>` blocks.
- Event handler attributes such as `onclick`/`onload`.
- `javascript:` URLs.
- Inline `style` attributes and JavaScript-generated styles.
- `eval`, `Function`, string timers, and runtime template compilation APIs.
- External scripts/styles, CDNs, analytics, tag managers, and widgets.
- Workers, WebSockets, image/font/media, and frame origins.
- Development-only behaviors that differ from production builds.

Use source search, dependency documentation, browser DevTools, and test flows. Do not rely solely on CSP violation reports because some paths might not yet be exercised by users.

### 8.2. Running Report-Only

Send `Content-Security-Policy-Report-Only` to have browsers report violations without blocking content. Example:

```http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; object-src 'none'; base-uri 'none'; report-uri /csp-report
```

`report-uri` is an older reporting mechanism still supported by many browsers; Reporting API/`report-to` can be used depending on browser and infrastructure support. Do not assume all browsers send the same format or support the same directives.

Report-Only aids observation but does not protect against the reported behavior. Do not leave a policy in Report-Only indefinitely once violations have been resolved.

### 8.3. Triaging Violations

Each report must be categorized:

- Violation from application code that needs fixing.
- Third-party dependency needing update, replacement, or restriction.
- Legitimate resource missing from the allowlist.
- Violation caused by a browser extension or user environment.
- False report, malformed payload, or noise from crawlers/tests.

Do not add broad sources to the policy just to lower report counts. Verify the owner, loading source, content, and genuine need before permitting it.

### 8.4. Transitioning to Enforce

Once significant violations have been addressed:

1. Enable the enforcing policy in staging and run browser tests.
2. Deploy to production by route group or traffic slice if the architecture supports it.
3. Monitor CSP reports, frontend errors, conversions, and business flows.
4. Maintain a controlled rollback capability, but never roll back by broadly adding `'unsafe-inline'` or `'unsafe-eval'`.
5. Once stable, remove redundant legacy/Report-Only policies and document the CSP contract.

## 9. Handling CSP Reports Safely

The report endpoint receives browser-sent data and can be called directly. Never treat reports as trusted data.

Endpoint controls:

- Limit request body bytes, field counts, nesting depth, and request rate.
- Parse according to supported media types/report formats; reject or isolate malformed payloads.
- Do not reflect reports into HTML or dashboards without output encoding.
- Redact URL queries, fragments, tokens, and personal data before storing.
- Do not use raw `blocked-uri` or `document-uri` as unbounded metric labels.
- Do not log full reports if they may contain URLs or sensitive information.
- Enforce appropriate retention and access controls; reports can reveal routes, script paths, or application structure.

Reports can be forged or flooded. Use them as observational telemetry, not as sole proof that XSS occurred or to automatically modify policies.

## 10. Dependency and Framework Migration

Frontend libraries may use inline scripts, dynamic code generation, or style attributes. Address each dependency:

### 10.1. Frameworks and Build Tools

- Use production builds; development servers/HMR may use eval or inline behaviors unnecessary in production.
- Check bundler/source-map configuration and actual output.
- Upgrade frameworks to versions supporting CSP nonces/hashes.
- Configure nonce propagation for runtime scripts/styles if the framework requires it.
- Verify hydration, lazy loading, dynamic imports, and worker behavior.
- Prevent frameworks from injecting scripts/styles without a nonce when the policy requires nonces.

### 10.2. UI Libraries and Components

- Replace inline event handlers with listeners or component event bindings compiled to static code.
- Replace style attributes with classes or style APIs that accept only validated values.
- Check whether chart, editor, or markdown libraries use `innerHTML`, `eval`, or `new Function`.
- If a library cannot run under a strict policy, find a CSP-compatible configuration or replace it.
- Do not relax CSP application-wide to accommodate a non-essential widget.

### 10.3. Third-Party Scripts

Third-party scripts running in the page's origin typically carry significant privileges. A nonce or hash only proves the application permitted the script to load; it does not make third-party code behaviorally trustworthy.

- Load only necessary vendors and review their purpose.
- Prefer self-hosting or SRI where appropriate.
- Restrict tag managers capable of loading arbitrary scripts.
- Isolate risky widgets onto separate origins/iframes.
- Control script loaders so URLs are never decided by user input.

## 11. CSP, Trusted Types, and DOM Injection Sinks

Trusted Types can require sensitive DOM sinks such as `innerHTML` to accept only values created via a defined policy in supporting browsers. The CSP directive `require-trusted-types-for 'script'` enables this control; `trusted-types` can restrict allowed policy names.

Example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Trusted Types does not sanitize content by itself. If the `app-html` policy accepts any string and returns `TrustedHTML` without sanitizing, it merely moves the dangerous sink into a new wrapper. The policy must invoke a maintained, tested allowlist sanitizer.

CSP and Trusted Types are supplementary layers. Continue prioritizing `textContent`, safe DOM construction, template auto-escaping, and sanitizers when rich text is needed.

## 12. Testing the Policy

Testing must verify real response headers, browser behavior, and business flows. Unit tests on header-building functions are not enough.

### 12.1. Header Tests

- Production HTML responses contain `Content-Security-Policy` with the right policy.
- No `script-src` or `style-src` directive contains `'unsafe-inline'`/`'unsafe-eval'` outside reviewed exceptions.
- `object-src`, `base-uri`, `frame-ancestors`, and `form-action` have appropriate values.
- The nonce in the header matches the nonce on authorized inline blocks.
- The nonce changes between two independent responses.
- The CSP header is not overwritten or stripped at the gateway/CDN.
- The policy is not unexpectedly weakened or altered by a second header.

Multiple enforced CSP headers have a combined effect; a second policy typically adds further restrictions rather than overriding the first policy to grant permissions. Check all sent headers and the browser's effective policy.

### 12.2. Browser Tests for Inline Content

- Inline scripts without a nonce/hash are blocked.
- Inline scripts with a valid nonce run if the application requires them.
- Invalid nonces or nonces from another response are rejected.
- Inline event handlers are blocked; static listeners still work.
- `javascript:` URLs are blocked by the policy and rejected by URL validators.
- Inline `style` attributes are blocked when `style-src-attr 'none'`; valid CSS classes still work.
- `<style>` blocks only apply when carrying a valid nonce/hash if required by policy.

### 12.3. Browser Tests for Eval

- `eval()` and `new Function()` are blocked under the enforcing policy.
- Callback-based `setTimeout`/`setInterval` works; string forms are blocked.
- Production bundles do not require `'unsafe-eval'`.
- WebAssembly works only if the narrow directive is enabled and the browser supports it.
- Editor, chart, hydration, lazy loading, and dynamic import features continue working.

### 12.4. Regression and Compatibility

Test on target browsers and supported product versions. Verify:

- Login, logout, MFA, navigation, and form submission.
- Editor, preview, upload, export, and download.
- Analytics, API calls, WebSockets, workers, and service workers.
- CDN/cache hits, nonce consistency, and HTML revalidation.
- Browsers lacking support for a specialized directive still have a sufficiently safe fallback.
- CSP report endpoints enforce rate/body limits and do not cause log injection.

Do not just check whether the console has errors. Assert actual behavior, DOM state, network requests, and response headers.

## 13. Common Configuration Mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Adding `'unsafe-inline'` to fix an event handler | Grants execution to many inline scripts/handlers. | Use `addEventListener()` and nonces/hashes for required static blocks. |
| Adding `'unsafe-eval'` for one dependency | Permits string-to-code across the entire directive scope. | Replace/configure the dependency; use production builds; remove eval APIs. |
| Using a static nonce | Attackers can predict or reuse the nonce. | Fresh cryptographically random nonce for every response. |
| Taking the nonce from the request | Clients can choose the authorization value. | Generate nonces solely on the server. |
| Desynchronized HTML and nonce caching | Header and markup can mismatch or nonces get reused. | Do not shared-cache nonce HTML or replace nonces safely per response. |
| Embedding user input in a nonce-authorized script | Authorized code can still contain injection. | Keep data separate from source; use JSON/APIs and context-appropriate output handling. |
| Using hashes for dynamic scripts | Changing content causes hash mismatches or constant updates. | Use nonces or extract code into external files. |
| Allowing broad `https:` or `*` | Many unnecessary hosts can supply scripts/resources. | Allowlist specific origins and review every dependency. |
| Using CSP meta instead of main header | Some directives/reporting are unsupported and policy applies late. | Send HTTP response headers. |
| Running only Report-Only | Violations are reported but not blocked. | Transition to enforcement after rollout and monitor. |
| Treating CSP as a sanitizer | Input can still be stored/rendered wrongly or reach other sinks. | Retain validation, sanitization, and output encoding. |
| Trusting CSP reports implicitly | Reports can be spoofed, flooded, or contain sensitive URLs. | Validate, rate limit, redact, and use as telemetry. |

## 14. Review Checklist

- [ ] Inventoried inline scripts/styles, event handlers, `javascript:` URLs, and eval-like APIs.
- [ ] No `'unsafe-inline'` in `script-src`/`style-src` without an evaluated and approved exception.
- [ ] No `'unsafe-eval'` in the production policy.
- [ ] Event handlers converted to listeners in static code.
- [ ] Necessary inline scripts use per-response nonces or hashes for static content.
- [ ] Nonce is generated via CSPRNG, at least 128 bits, never sourced from the request, and never reused.
- [ ] HTML caching does not desynchronize header/body nonces or reuse them across responses.
- [ ] Inline styles converted to classes; if style blocks are needed, use appropriate nonces/hashes.
- [ ] `javascript:` URLs eliminated; URL schemes/hosts validated independently of CSP.
- [ ] `eval`, `Function`, string timers, and runtime template compilation removed or under reviewed narrow exceptions.
- [ ] WebAssembly, if needed, evaluated with `wasm-unsafe-eval` instead of broad `unsafe-eval`.
- [ ] `default-src`, `script-src`, `object-src`, `base-uri`, `frame-ancestors`, `form-action`, and resource directives follow least privilege.
- [ ] Policy sent via HTTP header and verified at gateway/CDN.
- [ ] Report-Only rollout, violation triage, and transition to enforcement completed.
- [ ] CSP report endpoint enforces body/rate limits, validation, redaction, and retention.
- [ ] Trusted Types considered for DOM sinks; `TrustedHTML` policies invoke a real sanitizer.
- [ ] Browser tests cover nonces/hashes, inline handlers, eval, styles, caching, and framework production builds.
- [ ] CSP is treated as defense in depth; input validation, sanitization, and output encoding remain enforced.

## Conclusion

`'unsafe-inline'` and `'unsafe-eval'` weaken CSP's ability to stop untrusted code from executing in the browser. Move scripts and event handlers to static code, convert inline styles to classes, use per-response random nonces or hashes for fixed blocks, and eliminate APIs that turn strings into code. If WebAssembly is required, evaluate the narrow `wasm-unsafe-eval` directive. Deploy least-privilege policies via HTTP headers, roll out with Report-Only, resolve violations before enforcing, and test in real browsers. CSP is only an additional defensive layer: keeping data separate from code, validating input, sanitizing rich HTML, and context-aware output encoding remain the core responsibilities of the application.
