# Inline scripts: controlling embedded JavaScript with Content Security Policy

## 1. What is an inline script?

In a web page, JavaScript can be loaded from a separate file or written directly inside the HTML document. JavaScript written directly inside HTML is called an **inline script**. Simple example:

```html
<script>
  document.querySelector("#status").textContent = "Ready";
</script>
```

Inline scripts also appear in less obvious forms:

- Event handler attributes such as `onclick`, `onerror`, or `onload`.
- URLs using the `javascript:` scheme.
- Certain ways of executing code dynamically generated from strings.

When an application deploys a strict **Content Security Policy (CSP)**, browsers by default can block inline scripts if the policy does not explicitly grant permission. The goal is to prevent unintended code injected into HTML from executing within the application's origin.

For example, if a page has the CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'
```

then JavaScript files from the same origin may be allowed to load, while a `<script>...</script>` block without an authorized nonce/hash will be blocked. Nor does this policy allow inline event handlers simply because the handler sits on a same-origin HTML element.

In module `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`, CSP is studied alongside browser boundaries, origins, cookies, SOP, and XSS defenses. This lesson focuses on controlling inline scripts: identifying embedded code types, choosing nonces or hashes, refactoring legacy event handlers, rolling out gradually, and verifying results in the browser.

### Learning outcomes

After this lesson, learners will be able to:

1. Identify inline script blocks, event handler attributes, and `javascript:` URLs.
2. Explain how `script-src`, `script-src-elem`, and `script-src-attr` control different script forms.
3. Compare `unsafe-inline`, nonces, hashes, and `unsafe-hashes`.
4. Generate a random nonce per response and attach it properly to headers and allowed scripts.
5. Refactor inline event handlers to `addEventListener` and separate JavaScript files.
6. Deploy CSP Report-Only, read violations, and transition to enforcement.
7. Distinguish inline scripts from `eval`, inline styles, and JSON data blocks.

## 2. Why must inline scripts be controlled?

HTML is a structured document, whereas a script is code that can execute in the page's origin. If untrusted data is inserted into HTML at a position the browser interprets as script, the payload can run with the privileges of that page.

Example of a page displaying user-submitted content:

```html
<div class="comment">
  USER_CONTENT
</div>
```

If the application concatenates raw data into the response without HTML-context encoding, a user can alter the document structure. In certain positions, injected content can create a script element or event handler. This is a common path for reflected or stored XSS.

CSP adds a control layer: the browser only executes inline scripts when the policy permits them via a declared mechanism. If the application does not use `unsafe-inline`, inline payloads lacking a valid nonce/hash are typically blocked.

However, CSP is not a sanitizer:

- CSP does not turn HTML injection into safe data.
- A payload can still alter the DOM or page content even if scripts are blocked.
- A legitimate script granted a nonce can still have an XSS bug if it passes untrusted data into a dangerous sink.
- A policy with `unsafe-inline` or overly broad script sources can significantly weaken protection.

Therefore, you must still apply context-appropriate output encoding, use safe DOM APIs, sanitize rich HTML when needed, and check source-to-sink flows.

## 3. Forms of inline script CSP needs to control

### 3.1. Inline script blocks

This is JavaScript content placed between `<script>` tags:

```html
<script>
  initializePage();
</script>
```

Module scripts can also be written inline:

```html
<script type="module">
  import { start } from "/assets/app.js";
  start();
</script>
```

Under CSP, inline script elements are controlled by `script-src-elem` if that directive is present; otherwise, the browser falls back to `script-src`. A nonce or hash can grant permission to a specific script element.

### 3.2. Event handler attributes

HTML allows attaching JavaScript directly to attributes:

```html
<button onclick="saveProfile()">Save</button>
<img src="/missing.png" onerror="showFallback()">
```

This is also an inline script. It is controlled by `script-src-attr` if the policy declares that directive; otherwise, the browser falls back to `script-src`.

A nonce does not authorize event handler attributes. The recommended refactoring:

```html
<button id="save-profile" type="button">Save</button>
```

```js
document
  .querySelector("#save-profile")
  .addEventListener("click", saveProfile);
```

Separating behavior from markup enables a stricter CSP while making events easier to test, reuse, and manage.

### 3.3. `javascript:` URLs

Example:

```html
<a href="javascript:showHelp()">Help</a>
```

`javascript:` URLs can execute code when activated in contexts supported by the browser. CSP controls this URL type via inline script rules; do not treat it as an ordinary HTTPS link.

Replace it with a real navigation link or a button whose behavior is attached via JavaScript:

```html
<button id="help" type="button">Help</button>
```

```js
document.querySelector("#help").addEventListener("click", showHelp);
```

### 3.4. Other mechanisms not to confuse

| Mechanism | Example | Related CSP |
| --- | --- | --- |
| Inline script block | `<script>run()</script>` | `script-src-elem` or fallback `script-src` |
| Event handler | `<button onclick="run()">` | `script-src-attr` or fallback `script-src` |
| `javascript:` URL | `<a href="javascript:run()">` | Inline script checks in CSP |
| `eval`/`Function` | `eval(text)`, `new Function(text)` | `unsafe-eval` in `script-src` |
| String-accepting timer | `setTimeout("run()", 10)` | Also part of string evaluation, requires `unsafe-eval` |
| Inline style | `<div style="color:red">` | `style-src-attr` or fallback `style-src` |
| JSON data block | `<script type="application/json">...</script>` | Non-executable data; not a regular JavaScript script |

Do not enable `unsafe-eval` to fix an inline script error, and do not enable `unsafe-inline` just because the application uses `eval`. These are distinct permissions that require separate handling.

## 4. CSP directives controlling inline scripts

### 4.1. `script-src`

`script-src` is the common script policy directive. It specifies script sources and execution-granting mechanisms such as nonces/hashes:

```http
Content-Security-Policy: script-src 'self' 'nonce-RANDOM_VALUE'
```

This directive also acts as the fallback for `script-src-elem` and `script-src-attr` when the specialized directives are not declared.

### 4.2. `script-src-elem`

`script-src-elem` applies to scripts loaded via `<script>` elements, including `<script src>` elements and inline script blocks:

```http
Content-Security-Policy: script-src 'self'; script-src-elem 'self' 'nonce-RANDOM_VALUE'
```

When `script-src-elem` is declared, it controls script elements; `script-src` can still control other script types such as event handler attributes via fallback if `script-src-attr` is absent.

### 4.3. `script-src-attr`

`script-src-attr` controls event handler attributes:

```http
Content-Security-Policy: script-src 'self'; script-src-attr 'none'
```

With this configuration, inline handlers like `onclick="..."` are blocked. Event listeners registered from a valid JavaScript file continue to work.

### 4.4. Fallback relationships

| Declared directives | Inline script element | Event handler attribute |
| --- | --- | --- |
| `script-src` only | Follows `script-src` | Follows `script-src` |
| `script-src` + `script-src-elem` | Follows `script-src-elem` | Follows `script-src` |
| `script-src` + `script-src-attr` | Follows `script-src` | Follows `script-src-attr` |
| All three directives | Follows `script-src-elem` | Follows `script-src-attr` |

If a specialized directive is present, the browser uses it for that script category rather than taking the policy from `script-src`. This is useful when you want to block event handlers while allowing script elements with a nonce/hash.

### 4.5. Example policy blocking inline by default

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; script-src-attr 'none'; object-src 'none'; base-uri 'none'
```

This policy:

- Allows same-origin scripts per the source list.
- Allows script elements whose nonce matches the response's nonce.
- Blocks inline event handler attributes.
- Blocks unnecessary objects/plugins.
- Prevents changing the base URL via `<base>`.

Nonces must be freshly generated for every response using a CSPRNG. The string `RANDOM_PER_RESPONSE` in the example is a placeholder only; never use it literally in production.

## 5. Allowing inline scripts with a nonce

### 5.1. How do nonces work?

A nonce is a random, unpredictable value generated by the server for a single response. The server places that nonce in the CSP header and in the `nonce` attribute of each allowed script element:

```http
Content-Security-Policy: script-src 'self' 'nonce-abc123...'
```

```html
<script nonce="abc123...">
  initializePage();
</script>
```

The browser compares the nonce on the script element with the nonce source in the policy. Only scripts with a matching value are authorized by that nonce. Other script elements lacking a nonce or having a wrong nonce are blocked, unless permitted by another source/policy.

A nonce is not a user password and not an authentication token. It is part of the script execution policy for a specific response.

### 5.2. Requirements for nonces

- Generate with a CSPRNG on the server or trusted edge layer.
- Use a sufficiently long value, typically at least 128 random bits.
- Generate a new nonce for each HTML response; never hardcode or reuse long-term.
- Put the exact same value in the CSP header and only the authorized script elements.
- Do not allow untrusted data to determine or alter the nonce value.
- Do not include nonces in URLs, public logs, or unnecessary places.
- Do not blindly add a nonce to every script; every script granted a nonce becomes part of the trusted computing base.

Server-side pseudocode example:

```js
import { randomBytes } from "node:crypto";

function renderPage(req, res) {
  const nonce = randomBytes(16).toString("base64");

  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; script-src 'self' 'nonce-" +
      nonce +
      "'; script-src-attr 'none'; object-src 'none'; base-uri 'none'"
  );

  res.render("page", { cspNonce: nonce });
}
```

In the template:

```html
<script nonce="{{ cspNonce }}">
  initializePage();
</script>
<script src="/assets/app.js" defer></script>
```

The example assumes the template engine escapes attributes properly. Function names and APIs depend on the framework; confirm that a fresh nonce is generated for each response and that the header and HTML receive the exact same value.

### 5.3. Nonces and caching

A nonce is tied to one response. If a CDN or reverse proxy caches HTML containing an old nonce while the CSP header is regenerated with a new nonce, the browser sees two mismatched values and blocks legitimate scripts. Conversely, if the entire response with its nonce is cached too long, the nonce can be reused across multiple visits.

When using nonces with caching:

- Prefer dynamic rendering for HTML containing nonces.
- If using edge rendering, generate the nonce at the edge and synchronize the header with the HTML in the same response.
- Do not cache HTML and CSP headers along two independent paths that can desynchronize nonces.
- If the architecture cannot issue per-response nonces, consider hashes for stable blocks or moving scripts to external files.

A nonce in HTML can be observed by the recipient of the response; that is normal. Security comes from the nonce being fresh, unpredictable, and issued only to scripts chosen by the trusted application.

### 5.4. Nonces do not authorize every form of inline code

Nonces bind to `<script>` elements. They do not authorize event handler attributes such as `onclick`, nor do they make `javascript:` URLs a recommended mechanism. Migrate handlers to `addEventListener` and remove `javascript:` URLs.

## 6. Allowing inline scripts with a hash

### 6.1. Hash source expressions

Hashes are suitable when inline script content is stable, such as a small bootstrap block that does not change across responses. The server or build pipeline computes the hash of the script content and inserts it into CSP:

```http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_DIGEST'
```

```html
<script>
  initializeStaticWidget();
</script>
```

The browser computes the digest of the script content and compares it against the hash source in the policy. Content must match exactly; changing even whitespace, line breaks, or a single character can break the hash match.

### 6.2. Computing hashes in the build pipeline

Node.js example generating a SHA-256 base64 digest from exact inline script content:

```js
import { createHash } from "node:crypto";

const scriptContent = "\n  initializeStaticWidget();\n";
const digest = createHash("sha256")
  .update(scriptContent, "utf8")
  .digest("base64");

const sourceExpression = "'sha256-" + digest + "'";
console.log(sourceExpression);
```

The value placed in the policy is the hash source expression with the algorithm and base64 digest. Hash only the script content as checked by the browser, excluding the surrounding `<script>` tags. Compute from the final rendered artifact, paying attention to encoding and line endings; never hash a source version that differs from actual output.

### 6.3. When to choose nonce vs. hash?

| Criterion | Nonce | Hash |
| --- | --- | --- |
| Script content | Can vary per response | Usually stable |
| Authorization method | Attach nonce to script element and CSP header | Put content digest in policy |
| Policy generation | Runtime or edge | Build/release pipeline or runtime |
| Caching | Must keep header and HTML paired with fresh nonce | Easier fit for static content |
| Maintenance | Must synchronize per response | Must update hash whenever content changes |
| Best suited for | SSR, dynamic bootstrap, pages with valid inline scripts | Small, fixed, rarely changing blocks |

If a script block varies based on user data, hashing is not a way to make that data safe. Separate data from code, serialize properly, and render with safe APIs.

## 7. `unsafe-inline` and `unsafe-hashes`

### 7.1. Why is `unsafe-inline` dangerous?

The `unsafe-inline` source expression allows inline scripts within the applicable directive's scope. This can include inline script blocks and event handler attributes, reducing CSP's ability to block XSS payloads injected into HTML.

Overly broad policy example:

```http
Content-Security-Policy: script-src 'self' 'unsafe-inline'
```

With this policy, the browser is allowed to execute many forms of inline scripts. If a page has an XSS injection point, an attacker can exploit the already-open inline permission.

In browsers supporting nonces/hashes under modern CSP, when a directive's source list includes a nonce/hash source, `unsafe-inline` in the same directive is ignored for re-opening inline scripts. However, do not rely on this rule to keep a confusing policy or to accommodate older browsers; remove `unsafe-inline` after migrating.

### 7.2. `unsafe-hashes` as a limited exception

Some legacy applications cannot immediately replace all event handler attributes. CSP has the `unsafe-hashes` source expression to allow specific hashes of accepted event handler contents:

```http
Content-Security-Policy: script-src 'self'; script-src-attr 'unsafe-hashes' 'sha256-HANDLER_DIGEST'
```

The hash is computed from the handler content, such as `saveProfile()`; it excludes the `onclick=` attribute name and surrounding quotes. Only handlers whose content matches the hash are permitted by the policy.

`unsafe-hashes` is a transitional measure, not a default choice:

- Hash only specific handlers that genuinely must stay.
- Do not add `unsafe-inline` at the same time, which would defeat the scoping goal.
- Avoid short, common handlers or ones that could be reused in unintended places.
- Gradually migrate to `addEventListener` and remove hashes whenever possible.

### 7.3. Do not confuse keywords

| Keyword | Meaning |
| --- | --- |
| `unsafe-inline` | Allows inline scripts per directive and applicable CSP rules |
| `unsafe-hashes` | Allows specific hashes for inline event handlers when paired with matching hash sources |
| `unsafe-eval` | Allows certain APIs that evaluate strings as code, such as `eval` and `Function` |
| `strict-dynamic` | Allows trust propagation from nonce/hash-granted scripts to scripts they dynamically load per CSP3 |

Do not use broader keywords just to silence console errors. Identify the exact type of script being blocked and handle the right directive.

## 8. strict-dynamic and dynamically loaded scripts

An application may use a small bootstrap script to load other modules or bundles based on configuration. CSP3 provides the `strict-dynamic` source expression, allowing trust propagation from a nonce/hash-granted script element to non-parser-inserted scripts created and dynamically loaded by the trusted script under CSP conditions.

Example policy:

```http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'
```

In CSP3-supporting browsers, a script with a valid nonce can load other scripts using DOM APIs; trust propagates via `strict-dynamic`. When `strict-dynamic` is used with a nonce/hash source, CSP3 browsers ignore host/scheme source expressions like `'self'` for script authorization; in older browsers that do not understand `strict-dynamic`, `'self'` can act as a fallback.

### 8.1. Why be cautious?

`strict-dynamic` shifts part of the trust responsibility onto the script loader. If a nonce-granted script takes a script URL from untrusted data and loads it arbitrarily, an attacker can abuse the loader to fetch unintended code.

Design to avoid:

```js
function loadPlugin(urlFromUser) {
  const script = document.createElement("script");
  script.src = urlFromUser;
  document.head.append(script);
}
```

Script loaders must select modules from an allowlist or trusted manifest, validate identifiers, and never use arbitrary user-supplied URLs. A nonce does not make an uncontrolled script loader safe.

### 8.2. When to use it?

- The application has a reviewed bootstrap loader that needs to load dynamic bundles/modules.
- Sources and identities of child scripts are clearly controlled.
- CSP3 browsers and target browser fallbacks have been tested.
- Loaded scripts are monitored in production.

If the application does not need dynamic script loading, a simple nonce/hash policy is usually easier to understand and audit.

## 9. Migrating inline handlers to separate JavaScript

### 9.1. Before: handlers embedded in HTML

```html
<button onclick="submitOrder()">Place Order</button>
<a href="javascript:openDetails()">Details</a>
```

These snippets make the application depend on inline script permissions. They also mix HTML structure with behavior, making CSP review and testing harder.

### 9.2. After: markup free of executable code

```html
<button id="submit-order" type="button">Place Order</button>
<button id="open-details" type="button">Details</button>
<script src="/assets/orders.js" defer></script>
```

File /assets/orders.js:

```js
document
  .querySelector("#submit-order")
  .addEventListener("click", submitOrder);

document
  .querySelector("#open-details")
  .addEventListener("click", openDetails);
```

Logic lives in managed, reviewed script files authorized by CSP. Do not inject user data into handler source code.

### 9.3. Event delegation

For dynamically generated lists of elements, use event delegation instead of attaching inline handlers or adding listeners per element:

```js
document.querySelector("#orders").addEventListener("click", event => {
  const button = event.target.closest("[data-action]");
  if (!button) return;

  if (button.dataset.action === "cancel") {
    cancelOrder(button.dataset.orderId);
  }
});
```

Data attributes only carry data; they are not code. Still, values like order IDs must be validated and authorized on the server before canceling an order. Do not take a function name from an attribute and invoke it via a global object if that data can be controlled.

## 10. Inline styles and JSON data blocks are not inline JavaScript

### 10.1. Inline styles have their own policy

Example:

```html
<div style="color: red">Notice</div>
<style>
  .notice { color: red; }
</style>
```

This is CSS, not JavaScript. Browsers control them via `style-src`, `style-src-elem`, or `style-src-attr` depending on placement. Adding a nonce to `script-src` does not grant permission to inline styles. Moving styles to CSS files or using classes typically makes policies clearer.

### 10.2. JSON data blocks do not execute as scripts

An application may embed JSON data in a script element with a non-executable MIME type:

```html
<script id="page-data" type="application/json">
  {"displayName":"An"}
</script>
```

This is a data block, not JavaScript executed as an ordinary script. The client can read the text and parse it:

```js
const raw = document.querySelector("#page-data").textContent;
const pageData = JSON.parse(raw);
document.querySelector("#display-name").textContent =
  pageData.displayName;
```

However, if JSON data is concatenated directly into HTML, the HTML parser still processes script element boundaries. A string containing a closing script tag can break out of the data block before JSON.parse is called. Use a serializer built for HTML embedding, escape `<` into an appropriate JSON Unicode escape such as `\u003C`, or fetch JSON from a separate endpoint. Plain JSON serialization alone is not enough to protect every form of HTML embedding.
 
## 11. Rolling out CSP for an existing application

Do not switch a large application to enforcement without knowing where legitimate inline scripts exist. A controlled rollout workflow:

1. **Inventory:** locate script blocks, event handler attributes, javascript: URLs, string evaluations, and script loaders.
2. **Classify:** identify which scripts are app code, third-party code, bootstrap code, and removable code.
3. **Refactor:** migrate handlers to addEventListener, move stable scripts to external files, and separate data from code.
4. **Choose mechanisms:** use nonces for dynamic inline scripts or hashes for stable blocks; do not enable unsafe-inline to mask errors.
5. **Report-Only:** send a trial policy, collect violations, and resolve false positives.
6. **Enforcement:** promote to Content-Security-Policy once legitimate flows work.
7. **Monitor:** track reports, test releases, and review template/script changes.

### 11.1. Report-Only example

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; script-src-attr 'none'; object-src 'none'; base-uri 'none'; report-to csp-reports
Reporting-Endpoints: csp-reports="https://reports.example.com/csp"
```

Content-Security-Policy-Report-Only only logs violations without blocking scripts. Reporting-Endpoints declares the endpoint group for the Reporting API mechanism. If older browser support is needed, evaluate adding report-uri based on the compatibility matrix.

Reporting endpoints need size limits, rate limits, retention policies, and access control; do not include tokens or personal data in custom reports. CSP reports can contain URLs, directives, and samples depending on configuration, so treat them as telemetry that may hold sensitive data.

### 11.2. Reading violation reports

When receiving a CSP violation report, inspect:

- Violated directive, such as script-src-elem or script-src-attr.
- blocked-uri or blocked source.
- Page where the violation occurred.
- Script or template producing the behavior.
- Whether the violation is remaining legitimate code, an extension/browser injection, or an XSS signal.

Do not automatically add blocked sources to the allowlist. First verify whether the source belongs to the application and is necessary. Browser extensions or security tools can produce reports that do not reflect app bugs; triage with evidence.

## 12. Hands-on: testing nonces and blocking event handlers

Practice in a local environment you control. The Node.js example below creates a new nonce per response, allows the nonce-bearing script element, and blocks event handler attributes.

Create a lab file:

```js
const http = require("node:http");
const { randomBytes } = require("node:crypto");

http.createServer((_req, res) => {
  const nonce = randomBytes(16).toString("base64");
  const policy = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "'",
    "script-src-attr 'none'",
    "object-src 'none'",
    "base-uri 'none'"
  ].join("; ");

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Content-Security-Policy": policy,
    "Cache-Control": "no-store"
  });

  const html =
    "<!doctype html><meta charset=\"utf-8\">" +
    "<title>CSP inline script lab</title>" +
    "<h1>Inline script lab</h1>" +
    "<button id=\"inline\" onclick=\"alert('inline handler')\">Inline handler</button>" +
    "<button id=\"safe\" type=\"button\">Event listener</button>" +
    "<p id=\"result\">Not run yet</p>" +
    "<script>" +
    "document.body.dataset.unauthorized = 'ran';" +
    "</script>" +
    "<script nonce=\"" + nonce + "\">" +
    "document.querySelector('#safe').addEventListener('click', function () {" +
    "document.querySelector('#result').textContent = 'Valid listener ran';" +
    "});" +
    "</script>";

  res.end(html);
}).listen(3000, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:3000");
});
```

Run the file with Node.js and open the local address. Expected results:

- The script block without a nonce is blocked by the browser; Console shows a CSP violation.
- The onclick event handler is blocked by script-src-attr 'none'.
- The script block with the nonce runs and registers the listener on the Event listener button.
- Clicking the Event listener button updates the status line.
- Each page reload generates a new nonce on the server; the header and script element still match within the same response.

The example uses benign data and actions in a local lab. Do not reuse the example's fixed logic or relax production policies just to make test cases pass.

### 12.1. Inspecting headers and DOM

1. Open DevTools → Network, select the document response.
2. Verify Response Headers include Content-Security-Policy.
3. Compare the nonce in the header with the nonce on the authorized script in the HTML response.
4. Open Console and confirm the non-nonce script and inline event handler are blocked.
5. Click the button bound with addEventListener and confirm valid behavior still works.
6. Reload the page, confirm a new nonce is generated and still matches.

Never copy production nonces into issues, logs, or public documentation. During testing, simply note that the nonce changed and valid scripts ran.
 
## 13. CSP inline script test matrix

| ID | Case | Policy | Expected result |
| --- | --- | --- | --- |
| CSP-IN-01 | Inline script block without nonce/hash | script-src without unsafe-inline | Browser blocks script |
| CSP-IN-02 | Inline script block with matching nonce | Header and element nonces match | Script allowed |
| CSP-IN-03 | Wrong or missing nonce | Nonce source configured | Browser blocks script |
| CSP-IN-04 | Properly hashed script block | Hash source matches actual content | Script allowed |
| CSP-IN-05 | Script block changed by one character | Old hash kept unchanged | Browser blocks script |
| CSP-IN-06 | Event handler attribute | script-src-attr 'none' | Handler blocked |
| CSP-IN-07 | Event listener from external file | Script file allowed to load | Listener works |
| CSP-IN-08 | javascript: URL | Inline permission not granted | Browser blocks behavior |
| CSP-IN-09 | eval or Function | No unsafe-eval | Browser blocks string evaluation |
| CSP-IN-10 | Inline style attribute | style-src-attr configured separately | Result follows style policy, not script-src |
| CSP-IN-11 | JSON data block | Non-executable MIME type | Does not run as JavaScript; JSON parses successfully |
| CSP-IN-12 | Nonce after reload | Fresh nonce per response | Header and HTML match, value changes |

### 13.1. Diagnosing common failures

If a legitimate script is blocked, check in order:

1. Actual CSP headers in the response, not just source code configuration.
2. Applicable directive: script-src-elem, script-src-attr, or script-src fallback.
3. Whether the nonce matches exactly between header and element.
4. Whether the hash was computed from the exact rendered script content, including spaces and line endings.
5. Whether HTML caching caused a nonce mismatch with the header.
6. Whether multiple CSP policies apply simultaneously; all concurrently enforced policies must be satisfied.
7. Whether a script loader creates dynamic scripts and whether the policy includes strict-dynamic.
8. Whether the browser supports the directives or keywords used.

Do not resolve errors by immediately adding unsafe-inline or unsafe-eval. First determine exactly which script was blocked and why it needs to be allowed.
 
## 14. Common mistakes

| Misconception | Correct understanding |
| --- | --- |
| Inline scripts are only `<script>` tags with content | Event handler attributes and javascript: URLs also belong to inline scripts requiring control |
| Having script-src self allows inline scripts on the same page | self allows same-origin script sources; it does not grant permission to inline blocks |
| Adding a nonce to script-src allows all inline code | Nonces authorize script elements with matching nonces; they do not authorize event handler attributes |
| A nonce can be a fixed string | Nonces must be random, unpredictable, and fresh per response |
| Hashes can be used without caring about whitespace | Hashes must match the exact script content |
| unsafe-inline only opens one specific snippet | It opens inline permissions across the directive and weakens XSS protection |
| unsafe-hashes is the same as unsafe-inline | unsafe-hashes only allows handlers whose content matches a declared hash |
| unsafe-eval fixes inline script errors | unsafe-eval governs string evaluation like eval/Function; it is a different permission |
| Nonces are safe so they can be added to every script | Grant nonces only to reviewed scripts; nonces confer execution privileges to those elements |
| CSP automatically cleans untrusted HTML | CSP is an execution policy, not an HTML sanitizer |
| JSON inside a script element is always harmless | Data blocks do not execute, yet HTML boundaries must still be protected when embedding data |
| Inline styles are governed by script-src | CSS has its own style-src directives |
| strict-dynamic makes every script loader safe | Authorized scripts must still control child script sources and data driving the loader |

## 15. Synthesis scenario: migrating an admin portal to strict CSP

**Context:** an admin portal uses many server-side templates. Several buttons use onclick, some bootstrap scripts are rendered directly in HTML, and a third-party library is loaded from a CDN. The operations team wants to block inline scripts to reduce XSS risk without breaking functionality.

Migration design:

1. Inventory all script elements, event handler attributes, javascript: URLs, eval/Function calls, and script loaders.
2. Move handlers into separate JavaScript files using addEventListener or event delegation.
3. Move static bootstrap scripts to external files; if dynamic data is truly needed, serialize data separately and use a nonce on a small reviewed script element.
4. For fixed inline blocks, compute hashes from the exact final content and update hashes in the build pipeline.
5. Do not enable unsafe-inline; if some legacy handlers must remain briefly, evaluate unsafe-hashes per handler with a removal deadline.
6. Allow only specific CDNs; consider SRI and a hash update workflow when vendors change.
7. Deploy Report-Only, triage reports, and fix legitimate flows.
8. Switch to enforcement, monitor violations post-release, and test key admin flows.

### Report template

| Component | Initial state | Change | Evidence |
| --- | --- | --- | --- |
| Action buttons | Inline onclick | addEventListener in separate file | Buttons work; inline handlers blocked |
| Bootstrap | Inline script varying per request | Per-response nonce or JSON data + external file | Nonce/header match; data parses correctly |
| Fixed script | Stable inline block | Hash source expression | Hash matches published artifact |
| CDN library | Broad host allowlist | Specific source + SRI if suitable | Network and integrity check |
| CSP rollout | No enforcement | Report-Only then enforcement | Reports triaged; no remaining legitimate violations |

### Completion criteria

- Inline handlers and javascript: URLs are eliminated or covered by a limited, reviewed transition plan.
- Legitimate inline scripts are granted permission only via specific nonces/hashes.
- Nonces are freshly generated per response and never drift due to caching.
- Script loaders do not accept arbitrary URLs from untrusted data.
- External scripts load only from reviewed sources.
- CSP reports are triaged and enforcement policies are tested.
- Critical admin features continue functioning in target browsers.

## 16. Inline script implementation checklist

- [ ] Inventory script blocks, inline modules, event handler attributes, and javascript: URLs.
- [ ] Distinguish inline scripts from eval/Function and inline styles.
- [ ] Use script-src-elem and script-src-attr when separate policies are needed.
- [ ] Remove unsafe-inline from enforcing policies.
- [ ] Migrate event handlers to addEventListener or event delegation.
- [ ] Use a fresh CSPRNG nonce per response if dynamic inline scripts are needed.
- [ ] Synchronize nonces between CSP headers and script elements; control caching.
- [ ] Use hashes for stable blocks and compute from actual content.
- [ ] Use unsafe-hashes only as a scoped transitional measure.
- [ ] Use strict-dynamic only when script loaders are controlled.
- [ ] Do not embed raw JSON data into HTML script elements.
- [ ] Use CSP Report-Only before enforcement and triage reports.
- [ ] Test in real browsers, covering both blocked and allowed cases.
- [ ] Combine CSP with output encoding, safe DOM APIs, and sanitizers to defend against XSS.

### Key takeaway

**CSP controls inline scripts by requiring explicit execution permission.** Prioritize moving event handlers and static code into separate JavaScript files. When inline scripts are needed, use a fresh random nonce per response or a hash of fixed content. Avoid unsafe-inline; consider unsafe-hashes only for specific legacy handlers during migration. script-src-elem and script-src-attr separate policies for script elements and event handlers. CSP is a defense-in-depth layer: output encoding, validation, sanitizers, and source-to-sink controls remain essential.
