# Unsafe-inline: why allowing inline code weakens CSP?

> **Chapter:** Advanced CSP  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying actual behavior.

In Content Security Policy (CSP), the `'unsafe-inline'` source expression allows the browser to execute or apply certain inline content embedded directly in the HTML document, rather than accepting only resources authorized by a nonce, hash, or declared source. For `script-src`, it can open permissions for inline `<script>`, event handlers such as `onclick`, and `javascript:` URLs. For `style-src`, it allows inline CSS such as `<style>` elements and `style` attributes.

The word "unsafe" accurately reflects the risk: when an application broadly permits inline scripts, an HTML injection flaw can easily turn into JavaScript execution. CSP then loses one of its most important defensive layers against XSS. For inline styles, the impact differs: it does not directly enable JavaScript execution, but can allow untrusted CSS to alter UI appearance, obscure buttons, create overlays, or distort what users see.

This lesson examines precisely how `'unsafe-inline'` affects scripts and styles, how nonces/hashes interact with it in CSP2/CSP3, how to replace inline handlers/styles with safe APIs, and how to eliminate the exception in a live application.

## Learning objectives

After this lesson, you will be able to:

1. Explain which forms of inline content `'unsafe-inline'` permits in `script-src` and `style-src`.
2. Distinguish inline script elements, event handler attributes, `javascript:` URLs, style elements, and style attributes.
3. Distinguish `'unsafe-inline'` from `'unsafe-eval'` and understand why the two address different risk classes.
4. Understand that nonces/hashes can cause `'unsafe-inline'` to be ignored in CSP2+ browsers, without relying on that to keep confusing policies.
5. Use `script-src-elem`, `script-src-attr`, `style-src-elem`, and `style-src-attr` to control each inline category.
6. Replace inline event handlers with `addEventListener()` and inline styles with controlled classes/CSS.
7. Apply `'unsafe-hashes'` in very narrow legacy scenarios and evaluate its limitations.
8. Plan a migration from a policy with `'unsafe-inline'` to nonces/hashes or external resources.
9. Verify enforcement, Report-Only, and nonce behavior with Node.js and DevTools.

## 1. What is inline content?

### 1.1 Inline script elements

An inline script is written directly inside the document:

~~~html
<script>
  document.querySelector('#status').textContent = 'Ready';
</script>
~~~

The JavaScript content sits inside the HTML response. If CSP does not authorize inline scripts via a nonce, hash, or suitable source expression, the browser blocks execution.

With `script-src 'unsafe-inline'`, the browser allows this kind of inline script without a nonce or hash. When an application has an XSS flaw letting an attacker inject a script element, this broad policy can allow the script to run.

### 1.2 Inline event handler attributes

Event handlers are written directly in HTML attributes:

~~~html
<button onclick="saveProfile()">Save</button>
<img src="/avatar" onerror="showFallback()">
~~~

This is also inline JavaScript. `'unsafe-inline'` in the script policy can permit these handlers to run.

This style couples logic with markup, complicates code-source control, and makes removing inline scripts harder. Use event listeners instead:

~~~html
<button id="save-profile" type="button">Save</button>
~~~

~~~js
document
  .querySelector('#save-profile')
  .addEventListener('click', saveProfile);
~~~

Markup then contains no JavaScript and can run under a CSP that forbids inline handlers.

### 1.3 javascript: URLs

Example:

~~~html
<a href="javascript:showHelp()">Help</a>
~~~

The `javascript:` URL scheme can execute code upon navigation/activation in browser-supported contexts. This is a form of inline script to avoid.

Replace with a genuine navigation link or button:

~~~html
<button id="help" type="button">Help</button>
~~~

~~~js
document.querySelector('#help').addEventListener('click', showHelp);
~~~

Never construct `javascript:` URLs from user data and never treat HTML-encoding attributes as a substitute for scheme validation.

### 1.4 Inline style elements

CSS can be written directly in the document:

~~~html
<style>
  .notice { color: darkblue; }
</style>
~~~

`'unsafe-inline'` in the style policy allows this inline stylesheet. Without matching permission, the browser can block style elements lacking an appropriate nonce/hash.

### 1.5 Style attributes

CSS can also sit directly in an attribute:

~~~html
<p style="color: darkblue; margin: 1rem">Notice</p>
~~~

`style-src 'unsafe-inline'` can permit style attributes. This is a separate scope from inline scripts: it permits CSS, not JavaScript.

CSS injection does not equate to script execution, yet it can cause security or UI impacts depending on the data and DOM. For instance, untrusted CSS can hide warnings, highlight fake buttons, alter content order/visibility, or exploit side channels in specialized applications. Inline styles should not be dismissed as harmless simply because CSS is not JavaScript.

## 2. unsafe-inline in script-src

### 2.1 What is allowed?

When a policy contains:

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-inline'
~~~

the browser permits scripts from the same origin and inline script forms within the directive's scope, including:

- Inline `<script>` without a nonce/hash.
- Inline event handler attributes like `onclick`, `onload`, `onerror`.
- `javascript:` URLs in supported execution contexts.

The exact scope is affected by CSP version and specialized directives. CSP3 separates script elements and event handlers into `script-src-elem` and `script-src-attr`. If specialized directives are not declared, the browser uses the corresponding fallback.

### 2.2 Why does XSS risk increase sharply?

Suppose an application has a reflected XSS flaw and an attacker can inject markup into the page. If the policy blocks inline scripts, a script element or event handler payload can be blocked by the browser. If the policy grants `'unsafe-inline'`, the browser can execute the injected inline code.

That does not mean removing `'unsafe-inline'` stops every XSS: attackers can still exploit script gadgets, allowlisted script sources, DOM sinks, or other execution paths. However, eliminating broad inline permissions is an essential step for a strict CSP to be meaningful.

### 2.3 unsafe-inline is not equivalent to unsafe-eval

Two frequently confused keywords:

| Keyword | Allows | Risk example |
|---|---|---|
| `'unsafe-inline'` | Inline scripts and event handlers under script directives; or inline CSS under style directives | Markup injection can create inline scripts/handlers |
| `'unsafe-eval'` | APIs evaluating code from strings such as `eval()`, `new Function()`, and certain forms of dynamic compilation | Data flowing into code strings may be executed |
| Both | Two distinct behavior groups | Enabling both weakens the policy substantially |

Removing `'unsafe-inline'` does not automatically allow `eval()`. Adding `'unsafe-eval'` is also not a replacement for inline scripts. Enable an exception only with technical proof and a risk assessment.

### 2.4 unsafe-inline does not allow every script

A `script-src 'unsafe-inline'` policy remains subject to other CSP restrictions. For instance, it does not automatically allow scripts loaded from an unpermitted CDN, nor does it grant permission for all worker/resource types. Directives like `connect-src`, `worker-src`, and `object-src` serve their own roles.

Still, if XSS can inject an inline script, an attacker does not need to load a script file from an external host. This is why the keyword is dangerous.

## 3. unsafe-inline in style-src

### 3.1 Scope of inline CSS

Policy:

~~~http
Content-Security-Policy: style-src 'self' 'unsafe-inline'
~~~

allows same-origin stylesheets and inline styles within the style directive's scope. Depending on the browser/CSP version, inline styles may cover:

- `<style>` elements.
- `style="..."` attributes.
- Certain DOM/CSSOM style creation/insertion operations subject to CSP checks.

To know precisely whether a CSSOM API is blocked by a policy, test target browsers and real CSP violations. Do not infer that every JavaScript property assignment shares identical semantics with markup style attributes.

### 3.2 UI and CSS injection risks

Inline CSS does not turn on JavaScript itself, yet attacker-controlled CSS can:

- Hide security notices or transaction status messages.
- Overlay real controls and cause users to click the wrong target.
- Spoof interfaces or alter display order.
- Leak certain state via selectors/side channels in specific structures.
- Corrupt content or accessibility.

A CSP style policy is a risk-reduction layer. Applications must still avoid feeding untrusted data into CSS parsers, validate dynamic values, and use predefined classes.

### 3.3 Distinguishing style elements and style attributes

CSP3 provides specialized directives:

- `style-src-elem` controls stylesheet elements such as `<style>` and `<link rel="stylesheet">`.
- `style-src-attr` controls inline style attributes.

If specialized directives are absent, the browser falls back to `style-src` and then `default-src`. Thus, an application can allow stylesheet elements via nonce/hash while still blocking all style attributes.

## 4. Nonce/hash and the rule ignoring unsafe-inline

### 4.1 Nonces or hashes can cause unsafe-inline to be ignored

In browsers supporting CSP2 or newer, if a directive's source list includes a valid nonce-source or hash-source, `'unsafe-inline'` in the same source list is ignored per CSP rules. This allows some transitional policies to carry both the legacy keyword and newer nonces/hashes, though browser support levels must be clearly understood.

Example:

~~~http
Content-Security-Policy: script-src 'self' 'unsafe-inline' 'nonce-RANDOM_VALUE'
~~~

In browsers supporting CSP nonces, inline scripts need a matching nonce; the `'unsafe-inline'` keyword no longer opens all inline scripts as before. Older browsers that do not understand nonces may ignore the nonce source and still apply `'unsafe-inline'`.

This can serve as a compatibility strategy during migration, but **it is not a strict CSP for all browsers**. If the goal is to block inline scripts across all supported browsers, remove the keyword and clearly define the browser support policy.

### 4.2 Nonces apply only to script/style elements

Example:

~~~http
Content-Security-Policy: script-src 'nonce-ABC123'; script-src-attr 'none'
~~~

~~~html
<script nonce="ABC123">
  initializeApp();
</script>
<button onclick="initializeApp()">Run</button>
~~~

The script element with a valid nonce is allowed. The event handler attribute is not authorized by the script element's nonce; `script-src-attr 'none'` blocks the handler.

A nonce is an attribute on a `<script>` or `<style>` element. There is no equivalent mechanism to attach a nonce to an `onclick` or `style` attribute to authorize it.

### 4.3 Hashes for fixed inline scripts

A fixed inline script element can be allowed by hash:

~~~http
Content-Security-Policy: script-src 'sha256-BASE64_HASH'; script-src-attr 'none'
~~~

The hash must match the exact script content per the CSP algorithm. Changing one character or whitespace can cause a hash mismatch.

A script element's hash does not automatically permit inline event handlers. Legacy handlers must be handled separately; migrating to event listeners is preferred.

### 4.4 unsafe-hashes as a narrow exception for legacy handlers

CSP includes the `'unsafe-hashes'` source expression allowing hashes matching certain inline event handlers or style attributes when paired with the corresponding hash source.

Illustrative example:

~~~http
Content-Security-Policy: script-src 'unsafe-hashes' 'sha256-HASH_OF_HANDLER'; script-src-attr 'unsafe-hashes' 'sha256-HASH_OF_HANDLER'
~~~

This approach only permits handler snippets whose content matches the hash; it does not open all inline handlers like `'unsafe-inline'`. Yet the handler remains in markup and can be harder to maintain. Use it only as a transitional measure when code cannot yet be refactored, then replace with `addEventListener()`.

Do not copy fake hashes from examples. Production hashes must be computed from the exact bytes/strings of the handler per CSP rules and verified on target browsers.

### 4.5 Specialized directives can reopen inline access

A policy can block inline script elements while accidentally allowing event handlers:

~~~http
Content-Security-Policy: script-src-elem 'nonce-ABC123'; script-src-attr 'unsafe-inline'
~~~

Script elements require a nonce, yet event handler attributes remain permitted due to the separate directive. When reviewing CSP3, check all of:

- `script-src`
- `script-src-elem`
- `script-src-attr`
- `style-src`
- `style-src-elem`
- `style-src-attr`

Do not conclude a policy is safe merely because `script-src` lacks `'unsafe-inline'`. A specialized directive can separately open permission for another inline category.

## 5. Eliminating inline JavaScript

### 5.1 Moving event handlers to addEventListener

Before:

~~~html
<button onclick="submitOrder()">Place Order</button>
~~~

After:

~~~html
<button id="submit-order" type="button">Place Order</button>
<script src="/assets/order.js" defer></script>
~~~

File `/assets/order.js`:

~~~js
document
  .querySelector('#submit-order')
  .addEventListener('click', submitOrder);
~~~

Logic resides in managed, reviewed script files authorized by CSP. Do not inject user data into handler source code.

### 5.2 Attaching listeners to dynamically created elements

If the UI creates buttons dynamically, event delegation can still be used:

~~~js
document.querySelector('#orders').addEventListener('click', event => {
  const button = event.target.closest('[data-action="cancel"]');
  if (!button) return;

  cancelOrder(button.dataset.orderId);
});
~~~

Markup only holds data attributes; logic stays in trusted JavaScript. Data attribute values must still undergo server-side business validation and authorization checks.

### 5.3 Replacing javascript: URLs

Before:

~~~html
<a href="javascript:openDialog()">Open dialog</a>
~~~

After:

~~~html
<button id="open-dialog" type="button">Open dialog</button>
~~~

~~~js
document
  .querySelector('#open-dialog')
  .addEventListener('click', openDialog);
~~~

If the control genuinely navigates, use a validated HTTPS URL instead of a javascript URL.

### 5.4 Inline data-initialization scripts

Server-rendered applications sometimes embed variables directly:

~~~html
<script>
  window.currentUser = 'USER_INPUT';
</script>
~~~

Never concatenate untrusted data into JavaScript strings. Better options:

- Fetch JSON from a same-origin endpoint after page initialization.
- Place data into attributes/data nodes with context-appropriate encoding and read them via DOM APIs.
- If JSON embedding is unavoidable, use a serializer safe for HTML script contexts, escape `<` as `\u003c` so `</script>` cannot close the script element, and attach an appropriate nonce/hash.

A nonce authorizes the script element to execute; it does not make data embedded inside the script safe.

## 6. Eliminating inline CSS

### 6.1 Moving style attributes to classes

Before:

~~~html
<p style="color: red; font-weight: bold">Payment failed</p>
~~~

After:

~~~html
<p class="payment-error">Payment failed</p>
~~~

CSS:

~~~css
.payment-error {
  color: red;
  font-weight: bold;
}
~~~

The CSS class is defined in a same-origin stylesheet or a CSP-permitted source. User data is no longer parsed as CSS.

### 6.2 Moving style elements to stylesheets

Before:

~~~html
<style>
  .card { border-radius: 8px; }
</style>
~~~

After:

~~~html
<link rel="stylesheet" href="/assets/app.css">
~~~

If a server-rendered application needs a dynamic style block, a nonce can be used for the style element; do not enable `'unsafe-inline'` merely to avoid issuing nonces.

### 6.3 Controlled dynamic CSS values

Some UI elements require dynamic values such as progress bar width or state-based color. Prefer mapping values to predefined classes:

~~~js
const stateClass = {
  success: 'status-success',
  warning: 'status-warning',
  error: 'status-error'
};

const className = stateClass[status] || 'status-neutral';
statusElement.className = className;
~~~

If a dynamic numeric value is truly required, validate type, range, and unit before assigning via a CSS property. Never take arbitrary CSS strings from users and put them into style attributes.

## 7. Writing policies without unsafe-inline

### 7.1 Separating script elements and event handlers

A CSP3 policy can explicitly separate both categories:

~~~http
Content-Security-Policy: default-src 'none'; script-src-elem 'self' 'nonce-RANDOM_VALUE'; script-src-attr 'none'; object-src 'none'; base-uri 'none'; connect-src 'self'; img-src 'self'; style-src-elem 'self' 'nonce-RANDOM_VALUE'; style-src-attr 'none'; form-action 'self'; frame-ancestors 'none'
~~~

Meaning:

- Script elements are loaded from same-origin or inline scripts with a valid nonce.
- Inline event handlers are blocked.
- Stylesheet elements are loaded from same-origin or style elements with a nonce.
- Style attributes are blocked.
- Other sources are explicitly constrained.

If older browsers that do not understand specialized directives must be supported, declare suitable `script-src`/`style-src` fallbacks and verify behavior across CSP versions. Do not place `unsafe-inline` into fallbacks without understanding that older browsers will execute it.

### 7.2 Using a nonce-based strict policy

A cleaner policy example:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-RANDOM_VALUE' 'strict-dynamic'; style-src 'self' 'nonce-RANDOM_VALUE'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

This policy does not permit inline event handlers. Trusted script elements must carry a nonce; `strict-dynamic` can propagate trust to scripts dynamically loaded by a nonce-bearing script in CSP3-supporting browsers.

Do not automatically add `unsafe-inline` to fix compatibility issues. Inventory browsers and script loaders before deciding on fallbacks.

### 7.3 Hash-based policy

If the application has small, fixed inline scripts:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'sha256-BASE64_HASH'; script-src-attr 'none'; style-src 'self'; object-src 'none'; base-uri 'none'
~~~

The build pipeline must compute hashes and update headers simultaneously with the HTML. Do not use fixed hashes for content that varies per request.

### 7.4 Allowing inline styles only where necessary

If all inline styles cannot be removed yet, evaluate nonces for style elements or hashes/`'unsafe-hashes'` for a few fixed style attributes per CSP support. Avoid opening `style-src 'unsafe-inline'` across the entire application if only one legacy component needs an exception.

A better option is isolating the legacy component onto a separate route/application with a scoped policy and a clear removal plan. Never let one page's exception weaken the policy for all sensitive pages.

## 8. Report-Only and migrating away from unsafe-inline

### 8.1 Measuring before blocking

Start with a Report-Only policy without `'unsafe-inline'`:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-RANDOM_VALUE'; script-src-attr 'none'; style-src 'self' 'nonce-RANDOM_VALUE'; style-src-attr 'none'; object-src 'none'; base-uri 'none'
~~~

The browser will log inline scripts/styles that violate the trial policy without blocking them solely due to Report-Only. Watch Console or the report endpoint to see which components still depend on inline code.

Report-Only does not prove an enforcing policy will work flawlessly; it only provides data about behaviors flagged as violations by the trial policy during exercised flows.

### 8.2 Classifying each violation

For each violation, determine:

- Was the inline script element written by the application or injected by a third party?
- Can the event handler be migrated to a listener?
- Can a fixed script block use a hash?
- Can a per-response varying script use a nonce?
- Can the style attribute be replaced by a class?
- Does an old library need updating or replacing?
- Did the violation come from a browser extension or testing tool?

Do not automatically add sources or `unsafe-inline` based on reports. Each exception needs a justification, owner, and sunset deadline.

### 8.3 Migrating by route group

A migration roadmap:

1. Inventory all `onclick`, `onload`, `onerror`, `javascript:` URLs, inline `<script>`, `<style>`, and `style=`.
2. Refactor event handlers to `addEventListener`.
3. Move CSS to files/classes; replace dynamic strings with validated values.
4. Choose nonces for per-response dynamic scripts or hashes for fixed scripts.
5. Send the Report-Only policy and exercise login, checkout, uploads, SSO, and dashboards.
6. Fix legitimate violations rather than habitually allowlisting.
7. Enable enforcement for a subset of routes or staging.
8. Monitor errors and maintain a controlled rollback if critical features are blocked.
9. Remove `unsafe-inline` from all directives and subdirectives.
10. Re-verify final response headers in real browsers.

### 8.4 Searching for inline code in the repository

Indicators can be searched in source/templates:

~~~bash
rg -n -i 'on(click|load|error|change|submit)\s*=|javascript:|style\s*=' src templates public
rg -n '<script|<style' src templates
~~~

Results require manual review. Regex cannot fully determine HTML parsing context or find every inline snippet; templates may emit attributes via helpers or frameworks.

## 9. Interaction with other defense layers

### 9.1 Output encoding remains mandatory

Removing `'unsafe-inline'` helps browsers block many forms of inline scripts, yet does not replace output encoding. Untrusted data must still be encoded for HTML text/attribute contexts, URLs validated, and rich HTML sanitized when allowed.

Never rely on CSP to clean data before storing or forwarding it to other systems.

### 9.2 Trusted Types controls DOM sinks

Trusted Types can require dangerous DOM XSS sinks to accept values created through a trusted policy:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

This mechanism reduces passing arbitrary strings into sinks like `innerHTML`. It does not eliminate inline handlers in markup by automatically turning them into listeners, and it does not replace removing `unsafe-inline`.

### 9.3 CSP does not stop all XSS

Even a policy without `'unsafe-inline'` can still be bypassed via script gadgets, unsafe allowlisted script sources, leaked/misattached nonces, or uncontrolled dynamic script-loading logic.

Treat CSP as a layer that reduces execution likelihood. Fix XSS root causes, use safe DOM APIs, and review privileged scripts.

### 9.4 Do not confuse CSP nonces with CSRF tokens

A CSP nonce authorizes script elements in a document. A CSRF token protects state-changing requests. Both values have different purposes, lifecycles, and validation points; never reuse the same token.

## 10. Hands-on: comparing unsafe-inline, nonce, and strict mode

This lab uses built-in Node.js with no external packages. It runs on localhost, uses demo scripts/styles, and makes no requests to external websites.

### 10.1 Create `unsafe-inline-lab.mjs`

~~~js
import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';

const mode = process.env.CSP_MODE || 'strict';
const nonce = randomBytes(16).toString('base64');

if (!['strict', 'unsafe', 'nonce', 'report'].includes(mode)) {
  throw new Error('CSP_MODE must be strict, unsafe, nonce or report');
}

const scriptSources = mode === 'unsafe'
  ? "'self' 'unsafe-inline'"
  : mode === 'nonce'
    ? "'self' 'nonce-" + nonce + "' 'unsafe-inline'"
    : "'self'";

const styleSources = mode === 'unsafe'
  ? "'self' 'unsafe-inline'"
  : mode === 'nonce'
    ? "'self' 'nonce-" + nonce + "' 'unsafe-inline'"
    : "'self'";

const scriptAttr = mode === 'unsafe' ? "'unsafe-inline'" : "'none'";
const styleAttr = mode === 'unsafe' ? "'unsafe-inline'" : "'none'";

const policy = [
  "default-src 'none'",
  'script-src ' + scriptSources,
  'script-src-attr ' + scriptAttr,
  'style-src ' + styleSources,
  'style-src-attr ' + styleAttr,
  "img-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'"
].join('; ');

const nonceAttr = mode === 'nonce' ? ' nonce="' + nonce + '"' : '';

const html = [
  '<!doctype html>',
  '<html lang="en">',
  '<head>',
  '<meta charset="utf-8">',
  '<title>unsafe-inline CSP lab</title>',
  '<style' + nonceAttr + '>',
  'body { font-family: sans-serif; padding: 2rem; }',
  '.notice { color: green; }',
  '</style>',
  '</head>',
  '<body>',
  '<h1>unsafe-inline lab</h1>',
  '<p id="status" class="notice">Inline script has not run yet.</p>',
  '<p style="color: purple">This paragraph uses a style attribute.</p>',
  '<button id="demo" type="button" onclick="document.getElementById(\'status\').textContent=\'Handler ran\'">',
  'Inline event handler',
  '</button>',
  '<script' + nonceAttr + '>',
  'document.getElementById("status").textContent = "Inline script element ran.";',
  '</script>',
  '<p>Mode: ' + mode + '</p>',
  '</body>',
  '</html>'
].join('\n');

createServer((req, res) => {
  const headerName = mode === 'report'
    ? 'Content-Security-Policy-Report-Only'
    : 'Content-Security-Policy';

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    [headerName]: policy
  });
  res.end(html);
}).listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
  console.log('CSP mode:', mode);
});
~~~

### 10.2 Running strict mode

~~~bash
node unsafe-inline-lab.mjs
~~~

The default mode is `strict`:

- Inline script elements without a nonce are blocked.
- Inline event handlers are blocked.
- Style elements without a nonce and style attributes are blocked.
- Console displays the corresponding CSP violations.

### 10.3 Running unsafe mode

Stop the server and run:

~~~bash
CSP_MODE=unsafe node unsafe-inline-lab.mjs
~~~

In PowerShell:

~~~powershell
$env:CSP_MODE = "unsafe"
node unsafe-inline-lab.mjs
~~~

In this mode, the policy includes `unsafe-inline` for script and style. Observe that the script element, event handler, and style attribute work. Other directives like `object-src`, `base-uri`, and `frame-ancestors` remain in effect.

### 10.4 Running nonce mode

~~~bash
CSP_MODE=nonce node unsafe-inline-lab.mjs
~~~

In PowerShell:

~~~powershell
$env:CSP_MODE = "nonce"
node unsafe-inline-lab.mjs
~~~

In CSP2+ browsers, inline script/style elements with a matching nonce are allowed; event handlers and style attributes remain blocked due to `*-src-attr 'none'`. `unsafe-inline` in a source list with a nonce/hash is ignored under CSP2+ rules; this illustrates compatibility behavior, not a policy recommended to retain long-term.

### 10.5 Running Report-Only mode

~~~bash
CSP_MODE=report node unsafe-inline-lab.mjs
~~~

In PowerShell:

~~~powershell
$env:CSP_MODE = "report"
node unsafe-inline-lab.mjs
~~~

The browser logs violations without blocking solely for the Report-Only policy. Because this mode does not attach a nonce to inline scripts, the inline script can run while Console still records violations.

After the lab, stop the server and close the localhost tab.

## 11. Troubleshooting

| Symptom | Possible cause | How to fix |
|---|---|---|
| Inline script still runs despite CSP | Policy contains `unsafe-inline`, or browser is not applying expected policy | Check response headers and other CSP policies |
| Inline handler runs while script element is blocked | `script-src-attr` opens `unsafe-inline` or fallback policy permits it | Set `script-src-attr 'none'`, replace handler with listener |
| Style attribute is still applied | `style-src-attr` or fallback allows inline styles | Migrate to classes or set `style-src-attr 'none'` |
| Nonce script is blocked | Nonce mismatches between header/body or response cached wrongly | Generate per-response nonce and attach synchronously |
| Nonce script runs but onclick is blocked | Expected behavior: nonces do not authorize event handlers | Use `addEventListener` |
| `unsafe-inline` is in header yet inline is blocked | Nonce/hash in same directive causes keyword to be ignored in CSP2+ browsers | Check browser support and specialized directives |
| Older browser lets inline script run | Browser lacks nonce/hash support and applies unsafe-inline fallback | Review support policy; drop fallback if protecting that browser |
| Nonce added yet CSS attributes still apply | Style attributes opened by separate directive or fallback | Inspect `style-src-attr` and `style-src` |
| Removing unsafe-inline breaks framework | Framework emits inline handlers/styles or script blocks | Update config/build, migrate to external resources or nonces |
| Report-Only still lets inline code run | Expected behavior | Fix violations then switch policy to enforcement |
| CSP did not prevent XSS | Script gadget/allowlisted source/nonce misuse or another sink | Fix root cause, narrow sources, and use safe DOM APIs |

## 12. Self-check questions

**Question 1.** Which content forms does `script-src 'unsafe-inline'` allow?

**Answer:** It permits inline script elements, inline event handlers, and `javascript:` URLs in browser-supported contexts; external script sources must still satisfy other allowed sources.

**Question 2.** Does `style-src 'unsafe-inline'` allow JavaScript to run?

**Answer:** No. It allows inline CSS such as style elements/attributes per policy, not JavaScript execution. However, CSS injection can still distort the UI or user-visible state.

**Question 3.** How does `unsafe-inline` differ from `unsafe-eval`?

**Answer:** `unsafe-inline` opens inline script/style permissions per directive; `unsafe-eval` opens APIs that evaluate/compile code from strings like eval or new Function. They are two separate exceptions.

**Question 4.** If `script-src` has both `unsafe-inline` and a valid nonce, how do CSP2+ browsers handle it?

**Answer:** The nonce/hash source causes `unsafe-inline` in the same source list to be ignored per CSP2+ rules. Older browsers lacking nonce support may still apply `unsafe-inline`.

**Question 5.** Does a nonce on a `<script>` tag allow `onclick`?

**Answer:** No. Nonces authorize script elements, not event handler attributes. Use `script-src-attr 'none'` and `addEventListener`.

**Question 6.** Does the hash of an inline script element automatically allow event handlers?

**Answer:** No. Handlers are a separate context. `unsafe-hashes` can allow matching handler hashes in narrow legacy scenarios, but handlers should be migrated to listeners.

**Question 7.** Why remove `style-src 'unsafe-inline'` even though it does not directly enable JavaScript?

**Answer:** Untrusted CSS can alter appearance, hide content or controls, create UI redressing, and mislead users about state. Use classes/stylesheets and constrain dynamic CSS.

**Question 8.** What role does `script-src-attr 'none'` play?

**Answer:** It blocks inline event handler attributes like onclick, even when script elements are separately authorized by nonce/hash.

**Question 9.** Does Report-Only block violating inline scripts?

**Answer:** No. It logs violations to evaluate the policy; an enforcing header performs actual blocking.

**Question 10.** Is removing `unsafe-inline` sufficient to declare an application free of XSS?

**Answer:** No. CSP reduces execution likelihood, yet script gadgets, unsafe allowlisted sources, nonce misuse, or other DOM sinks can still exist. Output encoding, sanitizers, safe DOM APIs, and root-cause fixes are required.

## 13. Checklist for removing unsafe-inline

Before removing the exception from CSP, check:

1. **Script inventory:** have you located all inline `<script>`, `on*` event handlers, and `javascript:` URLs?
2. **Style inventory:** have you located all `<style>`, `style=`, and libraries generating inline CSS?
3. **Specialized directives:** have you checked `script-src-elem`, `script-src-attr`, `style-src-elem`, and `style-src-attr`?
4. **Externalize:** move event handlers to `addEventListener` and stylesheets to files/classes.
5. **Nonce/hash:** choose nonces for per-response content and hashes for fixed content.
6. **Legacy:** if using `unsafe-hashes`, restrict hashes, document rationale, and set a removal deadline.
7. **CSP2/CSP3:** understand how browsers support nonces/hashes and fallbacks; do not treat hybrid policies as strict across all browsers.
8. **Report-Only:** gather violations on real flows prior to enforcement.
9. **Enforcement:** roll out by route/staging, monitor errors, and have a rollback.
10. **No accidental reopening:** ensure `*-src-attr` directives do not reopen inline access after `script-src` is tightened.
11. **Other defenses:** continue using output encoding, URL validation, sanitizers, Trusted Types, and CSRF protection.
12. **Review:** verify final response headers in target browsers and remove unneeded exceptions.

**Key takeaway:** `unsafe-inline` makes the browser trust all inline scripts/styles under the corresponding directive. For scripts, this directly weakens CSP's ability to prevent XSS; for styles, it opens the door to CSS injection and UI manipulation. Replace inline handlers with listeners, replace style attributes with classes, use nonces/hashes for elements that genuinely must be inline, and inspect all specialized CSP3 directives.

## References

- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
- [W3C — Content Security Policy Level 2](https://www.w3.org/TR/CSP2/)
- [MDN — Content-Security-Policy: script-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src)
- [MDN — Content-Security-Policy: style-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/style-src)
- [MDN — CSP: script-src-attr](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src-attr)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [Google web.dev — Strict CSP](https://web.dev/articles/strict-csp)
