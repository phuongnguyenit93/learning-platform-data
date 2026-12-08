# Strict-dynamic

**strict-dynamic** is a Content Security Policy (CSP) Level 3 source expression for **script-src**. When a policy includes a valid nonce or hash source along with strict-dynamic, the browser can propagate trust from an already-allowed root script to scripts that the trusted root actively creates and loads dynamically. This lets an application use a small set of controlled root scripts as starting points instead of maintaining a long host allowlist for every subsequently loaded script.

This is a **trust propagation** mechanism, not a URL filter, and it does not automatically make all scripts on the page trustworthy. If a root script has a vulnerability or loads an attacker-controlled URL, strict-dynamic can allow malicious scripts to be loaded as trusted descendants. Therefore, it is necessary to protect root scripts, tightly control script loaders, generate nonces with proper lifecycles, and test CSP in real browsers.

This lesson belongs to the **Advanced CSP** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). The content analyzes the boundary between browser, origin, cookies, and web applications; focusing on CSP, XSS, script loading, Trusted Types, and verifying real-world behavior.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain strict-dynamic and the conditions under which the browser applies trust propagation.
2. Distinguish trusted root scripts from dynamically loaded scripts and parser-inserted scripts.
3. Understand the roles of nonce source, hash source, and fallbacks for older browsers.
4. Identify risks when a script loader receives a URL or script name from untrusted data.
5. Design a script loader based on an application-controlled registry/allowlist.
6. Manage nonces per response, cache, templates, and logs.
7. Combine strict-dynamic with other CSP directives, Subresource Integrity, and Trusted Types.
8. Use Node.js and DevTools to verify which scripts are executed or blocked by the browser.

## 2. Problems with traditional host allowlists

A traditional CSP policy often lists script sources:

~~~http
Content-Security-Policy: script-src 'self' https://cdn.example.com https://widgets.example.net
~~~

The browser allows loading scripts from the listed sources. This can work, but host lists do not always express which scripts are actually trusted:

- A CDN host may serve multiple applications or multiple tenants.
- An allowed host may have JSONP endpoints, uploads, or user-controlled content.
- Application scripts may load additional scripts from other sources that CSP does not clearly describe as a trust chain.
- Source lists easily bloat with plugins, analytics, tag managers, and widgets.
- A legitimate host does not guarantee every path on that host is safe.

A host allowlist only describes where the browser is allowed to fetch scripts from. It does not prove each downloaded script is code the application intentionally trusts.

### 2.1. Trust model with strict-dynamic

Strict-dynamic shifts the focus to **root scripts verified by nonce/hash**. A root script can intentionally load additional scripts; CSP3-supporting browsers propagate trust to scripts dynamically inserted by the trusted script.

~~~mermaid
flowchart TD
    A["HTTP response with CSP"] --> B["script-src contains nonce/hash<br/>and strict-dynamic"]
    B --> C["Root script has valid nonce/hash"]
    C --> D["Browser marks root script trusted"]
    D --> E["Root script creates script element<br/>and inserts into DOM"]
    E --> F["Browser propagates trust<br/>to dynamically loaded script"]
    F --> G["Child script executes"]
    H["Parser-inserted script<br/>without nonce/hash"] --> I["Blocked in CSP3"]
~~~

This is a browser mechanism, not JavaScript logic manually marking child scripts. The application remains responsible for ensuring the root script only loads code it is permitted to trust.

## 3. strict-dynamic syntax

A basic policy:

~~~http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
~~~

Where:

- **nonce source** allows script elements whose nonce attribute matches the nonce in the response header.
- **strict-dynamic** lets CSP3 browsers propagate trust from an allowed root script to scripts dynamically inserted by that script.
- **object-src 'none'** blocks legacy plugins/objects.
- **base-uri 'none'** prevents the document's base URL from being altered via a base tag.

In deployments supporting older browsers, the policy can include fallback sources such as 'self' or required hosts:

~~~http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'
~~~

In CSP3 browsers supporting strict-dynamic, when a nonce/hash source and strict-dynamic are both present, host-sources and scheme-sources in the same directive such as 'self' or https: are ignored for script decisions under the strict-dynamic mechanism. In older browsers that do not understand strict-dynamic, the fallback sources can be used according to the CSP version the browser supports.

**Fallbacks reduce strictness in older browsers.** For example, 'self' allows same-origin scripts in browsers that do not support strict-dynamic. If older browser support is required, clearly define the acceptable protection level and only add necessary hosts; do not add https: or wildcards just to clear Console errors.

## 4. Nonce source and hash source

Strict-dynamic requires one or more verified root scripts. The two common methods are nonces and hashes.

### 4.1. Nonce source

A nonce is a random value generated by the server for a response. The header and script element must use the same value:

~~~http
Content-Security-Policy: script-src 'nonce-abc123BASE64' 'strict-dynamic'
~~~

~~~html
<script nonce="abc123BASE64" src="/assets/bootstrap.js"></script>
~~~

The example value only illustrates syntax. Production needs:

- Generate nonces with a CSPRNG, e.g., 16 random bytes or more.
- Generate a fresh nonce for each HTML response.
- Attach the exact same nonce to the CSP header and allowed root scripts.
- Do not let user data choose or override the nonce.
- Do not log nonces along with full HTML/session data.

Node.js example:

~~~js
import { randomBytes } from 'node:crypto';

const nonce = randomBytes(16).toString('base64');
~~~

A nonce is not a long-term password. It lives for a single response and appears in the HTML for the browser to match. The critical requirement is that an attacker cannot predict the nonce before the response is created and the application does not accidentally issue nonces for untrusted markup.

### 4.2. Hash source

Instead of a nonce, CSP can allow specific inline scripts using the hash of the script content:

~~~http
Content-Security-Policy: script-src 'sha256-BASE64_HASH_OF_SCRIPT' 'strict-dynamic'
~~~

A hash source must match the exact bytes of the script content per CSP rules. Changing even one character, whitespace, or newline can cause the hash to mismatch. Hashes fit static inline scripts that rarely change and are controlled in the build.

For external scripts, CSP hash sources need to be paired with the integrity attribute as required by CSP; do not assume that merely declaring a hash in the header will automatically accept any external script with matching content.

### 4.3. Choosing nonce or hash?

| Criterion | Nonce | Hash |
| --- | --- | --- |
| Suitable for | HTML dynamically rendered per response | Static, stable inline scripts |
| Value generation | CSPRNG per response | Computed from script content |
| Cache | Must synchronize header and HTML containing nonce | Hash is stable if content does not change |
| Script changes | No hash update needed when content changes, provided nonce stays valid | Content changes require updating hash |
| Integration | Requires server/template to attach nonce | Requires build pipeline to manage hashes |

Both nonces and hashes can be used for different script groups. What matters is that the list of root scripts remains small, explicit, and reviewed.

## 5. Parser-inserted and dynamically inserted scripts

To understand strict-dynamic, you need to distinguish how script elements are introduced into the document.

### 5.1. Parser-inserted scripts

These are script elements created by the HTML parser while parsing markup:

~~~html
<script src="/assets/app.js"></script>
~~~

In a strict-dynamic policy with a nonce/hash source, parser-inserted scripts need a valid nonce/hash to become trusted root scripts. Simply having a same-origin URL or a host in an allowlist is insufficient to be trusted under the CSP3 strict-dynamic mechanism.

Example:

~~~html
<!-- No nonce/hash: blocked by CSP3 strict-dynamic -->
<script src="/assets/legacy.js"></script>

<!-- Valid nonce: allowed as a root script -->
<script nonce="NONCE_FROM_RESPONSE" src="/assets/bootstrap.js"></script>
~~~

### 5.2. Scripts dynamically inserted by a trusted script

An authenticated root script can create a script element and append it to the DOM:

~~~js
const child = document.createElement('script');
child.src = '/assets/feature.js';
document.head.append(child);
~~~

In browsers supporting CSP3 strict-dynamic, a script dynamically inserted this way can inherit trust from the nonce/hash-allowed root script. This is why strict-dynamic is useful for applications using loaders to fetch modules or features on demand.

### 5.3. document.write is not equivalent dynamic insertion

Do not assume every script created after page load inherits trust. Scripts injected with document.write are still processed by the HTML parser as parser-inserted in relevant situations; it is not equivalent to a trusted script calling createElement and append.

Design loaders using explicit DOM APIs and test behavior in target browsers. Avoid using document.write to load scripts.

### 5.4. Summary behavior table

| Case | CSP3 strict-dynamic with nonce/hash root | Notes |
| --- | --- | --- |
| Static script with valid nonce | Allowed | Acts as a trusted root |
| Static script with valid hash | Allowed | Content must match hash |
| Parser-inserted script without nonce/hash | Blocked | Host 'self' does not re-open permission in strict-dynamic mode |
| Script created by trusted root via createElement and append | Can be allowed | Trust propagates from root |
| Script inserted via document.write | Not treated as dynamic insertion descendant | Handled under parser-inserted rules |
| Inline event handlers such as onclick | Not allowed by strict-dynamic alone | Remove inline handlers; do not enable unsafe-inline |
| eval or new Function | Not allowed by strict-dynamic alone | unsafe-eval is a separate permission and should be avoided |

## 6. The script loader is the most critical trust boundary

When strict-dynamic is enabled, the script loader becomes part of the security boundary. If a loader takes an arbitrary URL from a query string, API response, DOM attribute, or postMessage and creates a script element, the browser can trust that script because the root loader was verified by nonce/hash.

### 6.1. Dangerous loader

~~~js
// Unsafe: URL data controlled by user.
const requested = new URLSearchParams(location.search).get('script');
const script = document.createElement('script');
script.src = requested;
document.head.append(script);
~~~

With CSP strict-dynamic, do not expect a host allowlist in script-src to block child scripts dynamically loaded by a trusted root. If an attacker controls requested, they can make the loader fetch code from an unintended source.

### 6.2. Fixed registry-based loader

Create an application-controlled registry:

~~~js
const featureScripts = Object.freeze({
  charts: '/assets/charts.8f31a2.js',
  reports: '/assets/reports.4b7c10.js',
  editor: '/assets/editor.2d9e61.js',
});

function loadFeature(name) {
  const src = featureScripts[name];
  if (!src) {
    throw new Error('Unknown feature');
  }

  const script = document.createElement('script');
  script.src = src;
  script.async = true;
  document.head.append(script);
}
~~~

The registry only maps known feature names to built and reviewed script paths. Do not use raw URLs from users, queries, datasets, API responses, or postMessage as script sources.

### 6.3. If scripts must be loaded from a CDN

Make sure to:

- Manage CDN hosts and paths in trusted build/deploy configurations.
- Use SRI with integrity hashes when script content can be pinned.
- Set appropriate crossorigin attributes when needed for cross-origin SRI resources.
- Control versions, publish permissions, and package change workflows.
- Avoid CDN paths containing arbitrary user- or tenant-writable content.
- Assess supply chain risks and the execution privileges of third-party scripts.

A CDN host allowed by CSP does not by itself prove a package or file on that host is safe.

## 7. Script gadgets and the risk of trusting root scripts too broadly

A **script gadget** is legitimate code that can be abused to turn attacker-controlled data into dangerous behavior. Strict-dynamic does not eliminate script gadgets; it can amplify a gadget's impact if the gadget resides within a trusted root.

Example of a legitimate loader receiving configuration:

~~~js
function loadWidget(config) {
  const script = document.createElement('script');
  script.src = config.widgetUrl;
  document.head.append(script);
}
~~~

If an attacker controls config.widgetUrl, the loader can load a malicious script. The loader having a valid nonce does not make that URL trustworthy.

Data sources that must be carefully inspected:

- Query strings, fragments, and paths.
- data-* attributes or DOM elements vulnerable to DOM clobbering.
- JSON from APIs or tenant configurations.
- postMessage from other iframes/windows.
- User-supplied plugin or module names.
- Content from tag managers, CMSs, or databases with broad edit permissions.

Defenses:

1. Root scripts must be small and easy to review.
2. Loaders only accept identifiers from application-defined enums/registries.
3. Do not let user configurations supply arbitrary script URLs.
4. Validate URLs and origins in the loader as an additional layer, while prioritizing a fixed-path registry.
5. Use Trusted Types for supported sinks if the application can deploy a strict policy.
6. Monitor changes to root scripts and dependencies as privileged executable code changes.

## 8. Nonce lifecycle, cache, and templates

A nonce is only valuable when the server properly manages its lifecycle.

### 8.1. Generating a fresh nonce per response

Node.js nonce generation example:

~~~js
import { randomBytes } from 'node:crypto';

function createNonce() {
  return randomBytes(16).toString('base64');
}
~~~

The server must use the same nonce in the header and markup of the exact same response:

~~~js
const nonce = createNonce();
const csp = "script-src 'nonce-" + nonce + "' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'";

res.setHeader('Content-Security-Policy', csp);
res.setHeader('Cache-Control', 'no-store');
~~~

In the template:

~~~html
<script nonce="NONCE_GENERATED_FOR_THIS_RESPONSE" src="/assets/bootstrap.js"></script>
~~~

Do not hardcode nonces in source code, do not use a single fixed nonce for all requests, and do not allow users to control the template nonce.

### 8.2. HTML caching and CDNs

If a CDN caches HTML while the CSP header is regenerated with a different nonce, header and markup will mismatch; the browser will block scripts. If a CDN caches both header and HTML with the same nonce for a long time, the nonce can be reused across many users/requests, weakening unpredictability.

Options:

- Do not cache HTML responses containing nonces in shared caches; use appropriate Cache-Control such as private/no-store depending on requirements.
- If caching is needed, design the edge/server to generate nonces and atomically replace header + markup consistently per response; test atomicity and prevent cache leaks.
- For static inline scripts, consider hash source to avoid relying on dynamic nonces.

Do not configure a CDN to modify only the header or only replace the nonce in the HTML. Both parts must always match exactly.

### 8.3. Do not issue nonces to user-controlled content

Do not attach a nonce to every script element via a generic post-render pass. If user-provided HTML is injected into the document and then receives a nonce, an attacker can get an allowed script. Templates should only attach nonces to reviewed and explicitly identified root scripts.

Nor is a nonce a secret that can be hidden from JavaScript running on the same page. If an attacker already has XSS executing in the origin, they can usually read the DOM and find ways to leverage page privileges; CSP nonces are not a cure for already-successful XSS.

## 9. Fallbacks for browsers that do not support strict-dynamic

Strict-dynamic belongs to CSP Level 3. Older browsers may understand nonces while ignoring strict-dynamic; very old browsers may not understand nonces at all. Therefore, know what the fallback policy actually permits.

Example:

~~~http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'
~~~

| Browser capability | Policy interpretation |
| --- | --- |
| CSP3 with strict-dynamic | Uses nonce root and propagates trust; 'self' is ignored for script decisions under strict-dynamic |
| CSP2 with nonce but no strict-dynamic | Nonce still works; 'self' acts as fallback source and can allow same-origin scripts |
| CSP1 without nonce/strict-dynamic support | May only understand 'self'; lower protection level |

If the application needs broader compatibility, choose fallbacks based on actual user browsers. Narrow host allowlists can be used instead of 'self' if scripts are served from a specific CDN. Avoid adding wildcards or https: without evaluating the trust scope.

There is no need to include 'unsafe-inline' in a modern strict-dynamic policy. If used as a fallback for CSP1, understand that older browsers can allow inline scripts and event handlers; this is a noticeably lower level of protection. Prefer raising the supported browser baseline if the product allows.

## 10. strict-dynamic does not replace other directives

Strict-dynamic only relates to script decisions in script-src (and corresponding script directives per CSP). It does not replace the rest of CSP.

| Directive | Role | Why still needed |
| --- | --- | --- |
| script-src | Script source policy and strict-dynamic | Defines trusted roots and script rules |
| object-src | Controls object/embed | Blocks legacy plugins, reduces attack surface |
| base-uri | Restricts base URL | Prevents base tags from changing how relative URLs resolve |
| style-src | CSS sources | Script trust does not control CSS |
| img-src | Image sources | Limits tracking/external resource loading |
| connect-src | fetch/XHR/WebSocket/EventSource | Restricts connection endpoints |
| frame-src | Iframe sources | Controls embedded documents |
| frame-ancestors | Who can embed the current page | Clickjacking defense |
| form-action | Form submission targets | Reduces form data exfiltration redirection |
| require-trusted-types-for | Trusted Types enforcement | Adds control over supported DOM XSS sinks |

A policy can start like this and then be tailored to the application:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'; style-src 'self'; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; frame-src 'self'; frame-ancestors 'none'; form-action 'self'
~~~

Nonces must be replaced per response. Host lists in img-src/connect-src/frame-src/style-src are separate policies for those resource types; strict-dynamic does not expand them.

## 11. Combining Subresource Integrity and Trusted Types

### 11.1. Subresource Integrity (SRI)

SRI lets the browser verify whether the content of certain external scripts/styles matches a declared hash:

~~~html
<script
  src="https://cdn.example.com/library-4.2.1.min.js"
  integrity="sha384-BASE64_HASH"
  crossorigin="anonymous"></script>
~~~

SRI is useful when file content has a fixed version. If the file changes without updating the hash, the browser rejects the resource. SRI and CSP address two different layers:

- CSP decides which sources/scripts are permitted to load.
- SRI checks whether the resource's bytes match the expected hash.

Strict-dynamic does not verify the content of child scripts on its own. If a loader dynamically loads a script from a URL, use managed integrity hashes if possible and never take hashes from attacker-controlled sources.

### 11.2. Trusted Types

Trusted Types can restrict certain dangerous DOM sinks from accepting arbitrary strings. Enforcement example:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Trusted Types helps protect sinks like innerHTML and certain script sinks implemented in browsers. It does not replace URL allowlists for all anchors/navigations and does not by itself make a loader safe. A policy creating a TrustedScriptURL from arbitrary strings can still pave the way for script injection.

### 11.3. A CSP nonce is not a CSRF token

A CSP nonce is attached to scripts in a response and used by the browser to determine allowed scripts. A CSRF token verifies state-changing requests tied to a session. Both token types have different purposes and lifecycles; do not use them interchangeably.

## 12. Reporting and testing CSP

Before enabling enforcement across all traffic:

1. Inventory root scripts, loaders, tag managers, analytics, and widgets.
2. Deploy CSP in Report-Only mode on staging or an appropriate traffic slice.
3. Collect violations, identify blocked legitimate scripts, and spot unintended sources.
4. Fix loaders or configure via registry instead of adding broad sources to silence warnings.
5. Test lazy-load flows, different routes, login, checkout, and embedded pages.
6. Enable enforcement and continue monitoring violations.

Reporting headers can use browser-supported endpoints:

~~~http
Content-Security-Policy-Report-Only: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'none'; report-to csp-endpoint
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
~~~

Reporting support and report formats vary by browser/version. Do not assume every browser sends identical reports. Reports may contain URLs, line numbers, and page data; treat them as telemetry that may contain sensitive data, restricting access and retention.

## 13. Hands-on: verifying strict-dynamic with Node.js

This lab uses **Node.js 18 or higher**, requiring no external packages. The server generates a nonce per response, sends a root script with the nonce, a parser-inserted script without a nonce, and has the root script load a child script via createElement.

### 13.1. Create strict-dynamic-lab.mjs

~~~js
import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';

const html = (nonce) => (
  '<!doctype html>' +
  '<html lang="en"><head><meta charset="utf-8">' +
  '<title>strict-dynamic lab</title></head><body>' +
  '<h1>strict-dynamic</h1>' +
  '<p id="parser-status">Parser script has not run yet.</p>' +
  '<p id="root-status">Root script has not run yet.</p>' +
  '<p id="child-status">Child script has not run yet.</p>' +
  '<script src="/parser-without-nonce.js"></script>' +
  '<script nonce="' + nonce + '" src="/root.js"></script>' +
  '</body></html>'
);

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname;

  if (path === '/') {
    const nonce = randomBytes(16).toString('base64');
    const policy =
      "default-src 'none'; " +
      "script-src 'nonce-" + nonce + "' 'strict-dynamic' 'self'; " +
      "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; " +
      "script-src-attr 'none'";

    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Content-Security-Policy': policy,
      'Cache-Control': 'no-store',
    });
    res.end(html(nonce));
    return;
  }

  if (path === '/parser-without-nonce.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(
      "window.parserScriptRan = true;" +
      "document.querySelector('#parser-status').textContent =" +
      "'Parser-inserted script ran';"
    );
    return;
  }

  if (path === '/root.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(
      "window.rootScriptRan = true;" +
      "document.querySelector('#root-status').textContent =" +
      "'Root script with nonce ran';" +
      "var child = document.createElement('script');" +
      "child.src = '/child.js';" +
      "document.head.append(child);"
    );
    return;
  }

  if (path === '/child.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(
      "window.childScriptRan = true;" +
      "document.querySelector('#child-status').textContent =" +
      "'Child script dynamically loaded by root ran';"
    );
    return;
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
}).listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

Run:

~~~bash
node strict-dynamic-lab.mjs
~~~

Open http://localhost:3000 in a browser supporting CSP3 strict-dynamic. Open DevTools → Console and Network, enabling Preserve log if needed.

### 13.2. Expected results on browsers supporting strict-dynamic

| Component | How added to page | Result |
| --- | --- | --- |
| parser-without-nonce.js | Script in HTML parser, no nonce/hash | Blocked by CSP |
| root.js | Parser-inserted script with valid nonce | Allowed to run |
| child.js | Root script creates element and appends | Allowed to run via trust propagation |

In Console, the browser may log a CSP violation for the parser script missing a nonce/hash. In Network, script requests may appear differently depending on timing and browser; a request completing does not by itself prove the script was permitted to execute. Observe both DOM state and Console.

### 13.3. Experimenting with changing the loader

In root.js, try replacing the fixed path:

~~~js
child.src = '/child.js';
~~~

with a URL taken from the query:

~~~js
const requested = new URLSearchParams(location.search).get('script');
child.src = requested;
~~~

This is an **unsafe** variant to analyze in an isolated lab. Because child is created by a trusted root, strict-dynamic can allow it to load scripts outside host allowlists. Never deploy this kind of loader in a real application. Replace it with a registry mapping module names → reviewed static paths.

### 13.4. Comparing older browsers

Browsers that do not support strict-dynamic will ignore this source expression. With the 'self' fallback in the example, a CSP2 browser may allow same-origin parser-inserted scripts even without a nonce. This is an intentional effect of the fallback; do not evaluate results based on a single browser.

### 13.5. Lab limitations

- The lab uses HTTP localhost for ease of running; production must use HTTPS.
- Nonces are freshly generated on every page load and responses are not cached.
- Root and child scripts only modify text on the page, performing no sensitive actions.
- The lab does not replace testing across all browsers/versions supported by the product.
- Do not attempt to load scripts from untrusted websites or put real account data on the test page.

## 14. strict-dynamic implementation checklist

1. **Choose trusted roots:** only nonce/hash root scripts that are reviewed and genuinely required.
2. **Generate nonces securely:** CSPRNG, fresh value per response, header and HTML must match.
3. **Control caching:** do not let CDNs separate headers from HTML or reuse nonces unintentionally.
4. **Inspect loaders:** never accept arbitrary script URLs from queries, APIs, postMessage, DOM, or tenant configs.
5. **Use a registry:** map defined module names to fixed script paths/versions.
6. **Distinguish parser vs. dynamic insertion:** static scripts need nonce/hash; child scripts are only trusted via root-controlled flows.
7. **Avoid document.write:** replace with createElement/append using validated URLs.
8. **Keep fallbacks narrow:** only add 'self' or necessary hosts for older browsers; understand older browsers may allow more broadly.
9. **Keep other directives:** object-src, base-uri, form-action, frame-ancestors, connect-src, and required policies.
10. **Consider SRI:** verify static external script content; strict-dynamic does not replace integrity checks.
11. **Protect the DOM:** Trusted Types, sanitizers, and Safe DOM APIs reduce script gadgets/XSS inside trusted roots.
12. **Report then enforce:** inspect violations, lazy-loads, tag managers, routes, and login flows before enabling blocking.
13. **Do not log nonces/tokens:** CSP reports and logs must filter sensitive data.
14. **Monitor dependencies:** changes to root scripts, loaders, or packages are trust-boundary changes requiring review.

## 15. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| “strict-dynamic allows every script on the page.” | It propagates trust from trusted roots to scripts dynamically inserted by the root; parser scripts without nonce/hash are still blocked in CSP3. |
| “Having 'self' means same-origin scripts are always allowed.” | When strict-dynamic operates with nonce/hash, host-sources like 'self' are ignored for script decisions under this mechanism. |
| “Dynamically loaded child scripts are guaranteed safe.” | They are trusted due to the creator; if the loader takes an attacker-controlled URL, malicious scripts can be loaded. |
| “Nonces can be hardcoded.” | Nonces must be unpredictable and fresh per response; hardcoding defeats the protection goal. |
| “Nonces must be hidden from all JavaScript.” | Nonces appear in responses/DOM; they do not protect once an attacker already executes same-origin XSS. |
| “document.write is the same as createElement + append.” | document.write goes through the HTML parser and does not share the same trust propagation rules as dynamic insertion. |
| “strict-dynamic replaces all of CSP.” | It only affects script policy; directives for frames, images, connections, forms, and objects are still needed. |
| “strict-dynamic blocks eval on its own.” | eval/new Function have separate policies; strict-dynamic does not grant unsafe-eval. |
| “A CSP nonce is a CSRF token.” | Nonces authorize scripts the browser allows to run; CSRF tokens verify session-bound requests. |
| “If CSP allows a script, its content integrity is verified.” | CSP decides execution permission; SRI checks whether bytes match the expected hash. |

## 16. Self-assessment questions

**Question 1.** What condition must strict-dynamic be paired with to define trusted roots?

**Suggested answer:** The script-src policy must include a valid nonce source or hash source alongside strict-dynamic. Root scripts must carry the corresponding nonce/hash.

**Question 2.** Why are parser-inserted scripts without a nonce blocked under CSP3 strict-dynamic even when the host is self?

**Suggested answer:** When strict-dynamic operates with a nonce/hash source, host-sources and scheme-sources in the directive are no longer grounds for allowing scripts; parser-inserted scripts require a nonce/hash.

**Question 3.** A root script with a nonce creates a script element and appends it to the DOM. How do CSP3-supporting browsers handle it?

**Suggested answer:** The browser can propagate trust from the trusted root to that dynamically inserted script.

**Question 4.** Why must a loader not take script URLs from a query string?

**Suggested answer:** Child scripts loaded by a trusted root can inherit trust; an attacker controlling the URL could make the application load malicious code.

**Question 5.** How should nonces be managed when a CDN caches HTML?

**Suggested answer:** The header and HTML must use the same nonce for the exact response. Do not partially cache or reuse nonces unintentionally; typically no-store/private or atomic edge replacement is needed.

**Question 6.** Does strict-dynamic allow inline onclick or eval?

**Suggested answer:** No. Inline event handlers and eval have separate rules; remove inline handlers and avoid unsafe-eval.

**Question 7.** What does SRI add alongside strict-dynamic?

**Suggested answer:** strict-dynamic decides whether a script is trusted to load; SRI checks whether the resource content matches the expected hash.

## References

- W3C — [Content Security Policy Level 3: strict-dynamic](https://www.w3.org/TR/CSP3/#strict-dynamic-usage).
- MDN — [Content-Security-Policy: script-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src), [CSP guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP).
- Google Web Fundamentals — [Mitigate cross-site scripting with a strict Content Security Policy](https://web.dev/articles/strict-csp).
- OWASP — [Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html), [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- MDN — [Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity), [Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API).
