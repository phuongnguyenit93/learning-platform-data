# Content-Security-Policy

> **Chapter:** Security headers  
> **Topic:** Content-Security-Policy  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms. Practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Content-Security-Policy (CSP) controls document resources and behavior.
2. Read and construct policies using directives, source expressions, and fallbacks.
3. Use nonces or hashes to allow necessary scripts/styles without enabling `unsafe-inline`.
4. Distinguish between `script-src`, `connect-src`, `img-src`, `frame-src`, `frame-ancestors`, `base-uri`, and `form-action`.
5. Roll out CSP in stages: Report-Only → fix violations → Enforce.
6. Read CSP violation reports and resolve issues caused by caches, CDNs, frameworks, or dependencies.
7. Combine CSP with output encoding, sanitization, and Trusted Types to reduce XSS risk.

## 1. What is CSP and what does it protect?

**Content-Security-Policy (CSP)** is a security policy sent by the server to the browser, typically via an HTTP response header. The browser enforces the policy to decide which resources a document may load, which scripts may execute, where forms may submit, and which origins may embed the document in a frame.

A basic policy:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
```

This policy uses the same origin as the default source for multiple resource types, forbids plugin objects, and restricts the document's base URL. In real applications, you should explicitly declare each key resource group instead of relying solely on `default-src`.

CSP helps reduce XSS exploitability by restricting which scripts can execute. For example, if an attacker injects an inline `<script>` tag while the policy forbids inline scripts, the browser can block that script. CSP can also restrict where data is sent or prevent the page from being embedded by other websites.

However, CSP is an **impact-mitigation layer**, not a substitute for fixing the root cause of XSS:

- CSP does not make untrusted input safe.
- CSP does not automatically HTML-encode data or sanitize rich text.
- A policy containing `unsafe-inline`, overly broad script sources, or unsafe JSONP/script endpoints can lose most of its effectiveness.
- If an attacker can already execute script within the origin, many actions can still be performed using the page's privileges.
- CSP does not replace `SameSite` cookies, CSRF tokens, authorization checks, or server-side protections.

The deployment goal is a policy strict enough to block unwanted scripts while still allowing the resources the application genuinely requires.

## 2. How do browsers apply CSP?

The server sends the CSP header in the document's response. The browser reads the policy before processing the page content and enforces the corresponding directives throughout the document lifecycle.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-value'
```

There are two common ways to deliver a policy:

- `Content-Security-Policy`: an enforced policy. Behavior that violates a directive is blocked by the browser according to CSP rules.
- `Content-Security-Policy-Report-Only`: the browser records and reports violations without blocking behavior. Used for observation before enforcing.

A single response can send multiple CSP headers. The browser enforces all policies simultaneously; an additional policy can tighten restrictions further, and a second header cannot be used to loosen the first header.

### 2.1. Header vs. meta element

Prefer HTTP response headers:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'
```

CSP can also be declared using a `<meta>` element:

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; object-src 'none'">
```

The `<meta>` element has limitations: it does not support Report-Only; certain directives like `frame-ancestors` and `sandbox` have no effect via `<meta>`; and the policy only takes effect after the browser encounters the `<meta>` tag, leaving content parsed before it unprotected. Therefore, `<meta>` does not replace the response header for primary security policies.

### 2.2. Multiple policies enforced together

Suppose the server sends:

```http
Content-Security-Policy: script-src 'self'
Content-Security-Policy: img-src 'self'
```

The browser enforces both policies. Scripts must satisfy the first policy and images must satisfy the second policy. Do not split policies across multiple headers assuming a later header overrides an earlier one.

## 3. Structure of a CSP policy

A policy consists of directives separated by semicolons:

```http
Content-Security-Policy: default-src 'self'; script-src 'nonce-abc123'; img-src 'self' data:; object-src 'none'
```

Each directive controls a group of behaviors or resource types. Values can be source expressions such as `'self'`, `'none'`, hostnames, schemes, nonces, or hashes.

### 3.1. Common source expressions

| Source expression | Meaning |
|---|---|
| `'self'` | Origin of the current document |
| `'none'` | Allow no sources for that directive |
| `https:` | Allow sources using HTTPS; very broad scope |
| `https://cdn.example.test` | Allow a specific origin |
| `https://cdn.example.test/assets/` | Restrict by host and path |
| `*.example.test` | Wildcard for matching subdomains; does not include the apex domain |
| `'nonce-<value>'` | Allow script/style elements with a matching nonce |
| `'sha256-<base64>'` | Allow inline content with a matching hash |
| `'strict-dynamic'` | Propagates trust from nonce/hash-allowed scripts to scripts they dynamically load in supporting browsers |

Keywords such as `'self'`, `'none'`, `'unsafe-inline'`, and `'unsafe-eval'` must be enclosed in single quotes. Hostnames and schemes are not quoted.

Avoid overly broad sources like `*`, `https:`, or `*.example.test` if the application only needs a few endpoints. An allowlisted origin might host user-uploaded scripts, JSONP endpoints, open redirects, or third-party-controlled endpoints; add domains only after understanding their content and functionality.

### 3.2. default-src and fallbacks

`default-src` serves as a fallback for many resource groups when the corresponding specific directive is not declared. For example:

```http
Content-Security-Policy: default-src 'self'
```

If `img-src` is omitted, the browser uses `default-src` to decide image sources. If `img-src` is declared, it overrides the fallback for images.

Not every directive falls back to `default-src`. Directives governing standalone policies such as `base-uri`, `form-action`, `frame-ancestors`, and `sandbox` must be declared explicitly if the application needs them protected.

Some more specialized directives:

- `script-src-elem` and `script-src-attr` control `<script>` elements and inline event handlers respectively; if omitted, they fall back to `script-src`, then `default-src`.
- `style-src-elem` and `style-src-attr` work similarly for `<style>` elements and `style` attributes.
- `worker-src` has its own fallback chain through `child-src`, `script-src`, and then `default-src` per CSP rules.

When debugging, identify which directive actually applies to the sink rather than looking only at `default-src`.

## 4. Important directives

| Directive | Controls | Example |
|---|---|---|
| `default-src` | Source fallback for multiple resource types | `default-src 'self'` |
| `script-src` | Script sources and script execution methods | `script-src 'self'` |
| `script-src-elem` | `<script>` elements | `script-src-elem 'self'` |
| `script-src-attr` | Inline event handlers | `script-src-attr 'none'` |
| `style-src` | Stylesheets and inline styles via fallback | `style-src 'self'` |
| `img-src` | Images | `img-src 'self' data:` |
| `font-src` | Fonts | `font-src 'self' https://fonts.example.test` |
| `connect-src` | Fetch, XHR, WebSocket, EventSource, sendBeacon | `connect-src 'self' https://api.example.test` |
| `media-src` | Audio/video | `media-src 'self'` |
| `object-src` | Object/embed plugins | `object-src 'none'` |
| `frame-src` | Iframe sources the current page is allowed to load | `frame-src https://widget.example.test` |
| `frame-ancestors` | Origins allowed to embed the current page | `frame-ancestors 'self'` |
| `base-uri` | URLs allowed in the `<base>` tag | `base-uri 'none'` |
| `form-action` | Form submission destinations | `form-action 'self'` |
| `manifest-src` | Web app manifest | `manifest-src 'self'` |
| `worker-src` | Worker, SharedWorker, and ServiceWorker script URLs | `worker-src 'self'` |
| `upgrade-insecure-requests` | Upgrades HTTP resource requests to HTTPS | `upgrade-insecure-requests` |
| `report-to` | Reporting API endpoint group | `report-to csp-endpoint` |
| `report-uri` | Legacy CSP reporting endpoint | `report-uri /csp-report` |

### 4.1. script-src

`script-src` is the central directive for mitigating XSS risk. Example:

```http
Content-Security-Policy: script-src 'self' https://static.example.test
```

The policy allows scripts from the same origin and a specific CDN host. However, if the same origin hosts an endpoint where users can upload JavaScript or contains an unsafe JSONP endpoint, `'self'` can still leave a path for script injection.

For modern applications, prefer nonces or hashes and avoid relying solely on host allowlists. Do not add `'unsafe-inline'` just to make a legacy page work; identify which inline scripts are legitimate and migrate them to nonces/hashes or external files.

### 4.2. connect-src

`connect-src` controls destinations that scripts can connect to via Fetch/XHR, WebSocket, EventSource, and `sendBeacon`. Example:

```http
Content-Security-Policy: connect-src 'self' https://api.example.test wss://socket.example.test
```

If the application uses a separate API domain, that exact origin must be added. Do not add `*` just to fix connection errors; inspect the actual URLs in Network and allowlist only required origins.

### 4.3. frame-src and frame-ancestors

These two directives control opposite directions:

- `frame-src` on the parent restricts which iframe sources the parent can load.
- `frame-ancestors` on the child document restricts which origins may embed that document.

Parent example:

```http
Content-Security-Policy: frame-src https://widget.example.test
```

Child example:

```http
Content-Security-Policy: frame-ancestors https://app.example.test
```

`frame-ancestors` replaces the anti-framing role of `X-Frame-Options` in CSP-supporting browsers. You can use `frame-ancestors 'none'` to forbid embedding or `'self'` to allow only same-origin embedding. This directive must be sent via an HTTP header.

### 4.4. object-src, base-uri, and form-action

These are small directives that often deliver high protective value:

```http
Content-Security-Policy: object-src 'none'; base-uri 'none'; form-action 'self'
```

- `object-src 'none'` forbids plugin content via `<object>` and `<embed>`.
- `base-uri 'none'` prevents injected `<base>` tags from altering relative URL resolution.
- `form-action 'self'` restricts forms to submitting to the same origin; if the product has a legitimate form submitting to a payment gateway, add that gateway's exact origin.

`default-src 'none'` does not automatically substitute for `base-uri` or `form-action`. Declare them explicitly.

## 5. Nonce: permitting specific scripts per response

A nonce is a random, unpredictable value generated by the server for each response. The server places the same nonce in the CSP header and on legitimate script/style elements.

Header example:

```http
Content-Security-Policy: script-src 'nonce-r4nd0mValue'; object-src 'none'; base-uri 'none'
```

HTML example:

```html
<script nonce="r4nd0mValue">
  initializeApplication();
</script>
```

The browser permits `<script>` elements whose `nonce` matches the value in the policy. An injected inline script without a matching nonce is blocked.

### 5.1. Requirements for nonces

- Generate using a server-side cryptographic random number generator, e.g., 16–32 random bytes encoded as Base64.
- Generate a fresh nonce for every HTML response; do not use timestamps, counters, user IDs, or fixed strings.
- Attach nonces only to script/style elements controlled by the application.
- Never let user input dictate where a nonce attribute is attached.
- Avoid caching HTML with a shared nonce across multiple responses or multiple users.
- Do not log nonces into logs/analytics without a clear operational reason.

A nonce is not a long-lived secret; it is a per-response execution token. If an attacker can read the document's nonce and inject arbitrary markup into the same document, CSP can be bypassed. Therefore, you must still fix XSS and protect sinks.

### 5.2. Caching and CDNs

The nonce must match between the header and the HTML. If a CDN caches headers and bodies independently, or assembles HTML from multiple fragments, nonces can mismatch or get reused.

Common approaches:

- Render the nonce at the edge/origin per response and ensure the header and body are replaced in sync.
- Do not share-cache HTML containing reused nonces; use an appropriate cache policy.
- For static inline script content, consider hashes instead of nonces if the build/deploy pipeline controls the content.
- Test responses behind CDNs, reverse proxies, and service workers, not only on the development server.

## 6. Hash: permitting fixed inline content

Hashes are suited for inline scripts/styles with stable content. The server or build pipeline computes a SHA-256/SHA-384/SHA-512 hash of the inline content according to CSP hash rules and declares it in the policy.

Example:

```http
Content-Security-Policy: script-src 'sha256-BASE64_HASH_VALUE'
```

HTML:

```html
<script>
  initializeApplication();
</script>
```

The hash must match the content exactly. Changing whitespace, newlines, or characters changes the hash.

### 6.1. When to use a nonce vs. a hash?

| Criterion | Nonce | Hash |
|---|---|---|
| Script content | Can vary per response | Must be stable |
| Authorization mechanism | Attach nonce attribute to element | Hash content and include in header |
| Best fit | SSR, request-specific inline scripts | Static inline scripts controlled by build pipeline |
| Caching | Must keep header/body nonce synchronized | Easier to cache if content does not change |
| Content changes | No need to recompute hash, but needs fresh nonce per response | Must update hash on every content change |

Do not use a hash for a script snippet rendered from user input. A hash only proves the content matches an approved value; it does not make dynamic content safe.

### 6.2. Hashes for inline event handlers

By default, a script element hash does not permit inline event handlers such as `onclick`. CSP3 includes `'unsafe-hashes'` to apply hashes to certain event handlers and `style` attributes, though this is a transitional option that requires careful evaluation. Prefer removing inline handlers and using `addEventListener`.

## 7. strict-dynamic and strict script policies

`'strict-dynamic'` allows CSP3 browsers to propagate trust from a script authorized by a nonce or hash to scripts that it dynamically loads. Example:

```http
Content-Security-Policy: script-src 'nonce-random-value' 'strict-dynamic'; object-src 'none'; base-uri 'none'
```

In CSP3-supporting browsers, host allowlists in `script-src` may be ignored when `'strict-dynamic'` is active alongside a nonce/hash. This reduces reliance on broad domain allowlists, while placing greater responsibility on the trusted root script.

If a root script loads scripts based on untrusted data, an attacker can abuse that loader. Therefore:

- Only attach nonces to script loaders controlled by the application.
- Never concatenate user-supplied URLs into `script.src` without parsing and allowlisting.
- Audit every dynamic script loading code path.
- Combine CSP `script-src` with Trusted Types `TrustedScriptURL` where appropriate.
- Test older browsers that do not support `'strict-dynamic'`; fallback sources must be configured deliberately.

## 8. Keywords that weaken CSP

| Keyword | Impact | Recommendation |
|---|---|---|
| `'unsafe-inline'` | Allows inline scripts/styles within directive scope and can drastically weaken XSS protection | Avoid; move scripts to nonces/hashes or external files |
| `'unsafe-eval'` | Allows string-execution APIs such as `eval()`/`Function()` within script policy scope | Remove if possible; replace with logic that does not generate code from strings |
| `'wasm-unsafe-eval'` | Allows compiling/instantiating WebAssembly from text/module sources in supporting browsers | Enable only if the application genuinely requires it |
| `'unsafe-hashes'` | Allows hashes to apply to inline event handlers/style attributes in eligible cases | Consider only as a transitional step; prefer removing handlers |
| `*` or `https:` | Permits overly broad sources | List only required origins/paths |

Do not add these keywords merely to clear Console errors. Identify which feature requires them and whether it can be refactored away.

In CSP3-supporting browsers, if a directive's source list contains a nonce-source or hash-source, the `'unsafe-inline'` keyword is ignored per CSP rules. Do not rely on differing behavior between older and newer browsers to use `'unsafe-inline'` as a fallback; test across your browser matrix and keep policies explicit.

## 9. Report-Only and safe rollout process

Do not enable a very strict policy in production before knowing what the application actually loads. CSP can break analytics, fonts, APIs, payment widgets, editor scripts, or login flows if legitimate sources are missing.

Rollout process:

1. **Inventory:** list all scripts, styles, images, fonts, APIs, iframes, form actions, and workers in use.
2. **Baseline:** observe Network and Console across key workflows.
3. **Report-Only:** serve the planned policy via `Content-Security-Policy-Report-Only`.
4. **Triage:** group violations by directive, URL, route, and browser; distinguish legitimate resources from injections or unnecessary dependencies.
5. **Refactor:** eliminate inline handlers, `eval`, unsafe dynamic script loaders, and overly broad sources.
6. **Enforce staging:** enable `Content-Security-Policy` on staging and run regression tests.
7. **Canary production:** roll out to a subset of traffic or appropriate routes, monitoring errors and reports.
8. **Broad enforcement:** expand only after critical flows work cleanly and the policy has no unnecessary broad exceptions.

Report-Only does not block violating behavior. It is an observation tool, not a protective layer replacing an enforced policy.

## 10. CSP reporting

There are two common reporting mechanisms:

- `report-to` uses the Reporting API and an endpoint group declared via the `Reporting-Endpoints` HTTP response header.
- `report-uri` is an older mechanism that remains useful as a fallback in some browsers.

Example:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
Content-Security-Policy-Report-Only: default-src 'self'; report-to csp-endpoint; report-uri /csp-report
```

The endpoint must handle POST reports safely:

- Limit request body size and ingestion rate.
- Do not reflect reports into HTML or treat report contents as commands.
- Do not trust report fields as authenticated input.
- Filter or strip sensitive query strings/tokens/identifiers before storage.
- Protect against spam and enforce retention limits.
- Track report rates by route, directive, browser, and application version.

Reports may contain URLs, line numbers, blocked URIs, or data from the browser environment. Never assume reports are always clean, complete, or free of sensitive data.

## 11. CSP and related protection mechanisms

CSP works best when combined with other defense layers:

| Mechanism | Role | Relationship to CSP |
|---|---|---|
| Output encoding | Keeps data in the proper HTML/attribute/URL/JS context | Fixes the root cause of injection; CSP reduces the chance malicious scripts run |
| HTML sanitization | Retains rich-text markup according to an allowlist | Used when the product must accept HTML; CSP does not replace a sanitizer |
| Trusted Types | Controls strings flowing into DOM injection sinks | Can be enabled via CSP `require-trusted-types-for 'script'` |
| SameSite cookies / CSRF tokens | Mitigates forged credentialed requests | CSP does not replace CSRF defense |
| `frame-ancestors` | Restricts websites allowed to embed the document | Framing/clickjacking protection on the embedded document side |
| CORS | Controls cross-origin script read access to responses | CORS is not CSP and does not govern which scripts are loaded |
| SRI | Verifies integrity of external script/style assets | CSP restricts sources; SRI verifies the exact resource content |

A strict CSP policy does not make `innerHTML` a safe API. If untrusted data enters the DOM, you still need `textContent`, an appropriate sanitizer, or a tested Trusted Types policy.

## 12. Reference policy template

A web application with SSR, its own API, and one external widget can start from the following template and adjust to its actual resources:

```http
Content-Security-Policy:
  default-src 'none';
  base-uri 'none';
  object-src 'none';
  script-src 'nonce-<NONCE_PER_RESPONSE>' 'strict-dynamic';
  script-src-attr 'none';
  style-src 'self' 'nonce-<NONCE_PER_RESPONSE>';
  img-src 'self' data:;
  font-src 'self';
  connect-src 'self' https://api.example.test;
  frame-src https://widget.example.test;
  frame-ancestors 'none';
  form-action 'self';
  upgrade-insecure-requests;
  report-to csp-endpoint;
  report-uri /csp-report
```

This is a starting point for review, not a policy to copy verbatim into every application:

- Replace the nonce placeholder with a server-generated random value for the current response; the same nonce must appear on legitimate script/style elements.
- Keep `data:` in `img-src` only if the application genuinely renders `data:` URL images.
- Adjust `frame-ancestors 'none'` if the product needs to be embedded; list only verified parent origins.
- Add font, API, worker, or media sources as needed.
- `'strict-dynamic'` requires testing target browsers and script loaders; if there is no trusted loader, do not add it merely because it is a modern keyword.
- `upgrade-insecure-requests` is helpful when the application is ready to serve resources over HTTPS; it does not replace fixing HTTP URLs in data or configuration.

Do not use a single shared policy across all routes if routes have different resource requirements. You may group policies by application area, but ensure no sensitive route receives an unexpectedly weaker policy.

## 13. Hands-on: CSP lab with Node.js

The lab uses built-in Node.js modules with no external packages required. The server generates a random nonce per response and offers two modes:

- `mode=report`: sends `Content-Security-Policy-Report-Only`; violating inline handlers are reported but still execute.
- `mode=enforce`: sends `Content-Security-Policy`; inline handlers without a nonce/hash are blocked by the browser.

The page has one legitimate script carrying a nonce and one button with an inline event handler to test the difference between the two modes.

### Step 1 — Create `csp-lab.cjs`

```js
const http = require('node:http');
const crypto = require('node:crypto');

function renderPage(nonce, mode) {
  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>CSP lab</title></head><body>',
    '<h1>Content-Security-Policy lab</h1>',
    '<p id="mode">Mode: ' + mode + '</p>',
    '<p id="result">Handler not executed yet</p>',
    '<button id="safe" type="button">Handler via addEventListener</button>',
    '<button id="inline" type="button"',
    ' onclick="document.getElementById(&quot;result&quot;).textContent=&quot;inline handler ran&quot;">',
    'Try inline handler</button>',
    '<script nonce="' + nonce + '">',
    "document.querySelector('#safe').addEventListener('click', () => {",
    "  document.querySelector('#result').textContent = 'nonce script ran';",
    '});',
    '</script>',
    '</body></html>',
  ].join('\n');
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'POST' && url.pathname === '/csp-report') {
    let bytes = 0;
    let tooLarge = false;
    req.on('data', (chunk) => {
      bytes += chunk.length;
      if (bytes > 16384) tooLarge = true;
    });
    req.on('end', () => {
      if (tooLarge) {
        res.writeHead(413);
        return res.end();
      }
      // The lab logs metadata only, not the raw report body.
      console.log('CSP report received; bytes=' + bytes);
      res.writeHead(204);
      res.end();
    });
    return;
  }

  if (url.pathname !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  const mode = url.searchParams.get('mode') === 'enforce'
    ? 'enforce' : 'report';
  const nonce = crypto.randomBytes(18).toString('base64');
  const policy = [
    "default-src 'none'",
    "base-uri 'none'",
    "object-src 'none'",
    "script-src 'nonce-" + nonce + "'",
    "style-src 'self'",
    "img-src 'self' data:",
    "connect-src 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "report-to csp-endpoint",
    "report-uri /csp-report",
  ].join('; ');

  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    'Reporting-Endpoints': 'csp-endpoint="http://localhost:3000/csp-report"',
  };

  if (mode === 'enforce') {
    headers['Content-Security-Policy'] = policy;
  } else {
    headers['Content-Security-Policy-Report-Only'] = policy;
  }

  res.writeHead(200, headers);
  res.end(renderPage(nonce, mode));
});

server.listen(3000, 'localhost', () => {
  console.log('Report-Only: http://localhost:3000/?mode=report');
  console.log('Enforce:     http://localhost:3000/?mode=enforce');
});
```

### Step 2 — Run the lab

```sh
node csp-lab.cjs
```

Open your browser to `http://localhost:3000/?mode=report`. Open DevTools → Console and Network.

### Step 3 — Verify Report-Only

1. Click **Handler via addEventListener**. The text should change to `nonce script ran`.
2. Click **Try inline handler**. In Report-Only mode, the handler can execute and the text changes to `inline handler ran`.
3. Open Console to find the CSP violation related to the inline event handler.
4. Watch Network or the terminal to check whether a report is sent to `/csp-report` if the browser supports the configured reporting path.

Report-Only logs violations without blocking, so the inline handler executing is expected during the observation phase.

### Step 4 — Verify Enforce

Open `http://localhost:3000/?mode=enforce` and reload the page:

1. Click **Handler via addEventListener**. The nonced script should run normally.
2. Click **Try inline handler**. The browser must block the event handler without a nonce/hash; the text stays `Handler not executed yet` if the safe button has not been clicked.
3. Open Console and verify the CSP violation.
4. Open Network → document response and check that `Content-Security-Policy` is being sent.

If the inline handler still executes, verify you are on the enforce URL, the response is not cached, and the browser actually received the enforcing header.

### Step 5 — Controlled policy modifications

In the lab environment, test each change one at a time:

- Remove the nonce from the legitimate script: the script must be blocked.
- Add an inline `<script>` element without a nonce: the script must be blocked.
- Add `img-src 'none'` and try loading an image: the image must not load.
- Replace `frame-ancestors 'none'` with a specific origin in the response header: only that origin is allowed to embed the document.
- Remove `form-action 'self'` from the policy and compare form behavior under the default policy; then declare the directive explicitly again.

Test only one directive change at a time to isolate its exact impact.

## 14. Troubleshooting CSP issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Legitimate script blocked | Missing nonce/hash or source not in policy | Check the actual response header and script element |
| Inline script runs despite CSP | Policy has `unsafe-inline`, header not sent, or only Report-Only used | Inspect Network response and `script-src` directive |
| Event handler blocked | Inline `onclick`/`onload` not permitted | Use `addEventListener` |
| API call blocked | Missing origin in `connect-src` | Verify endpoint in Network and allowlist the specific origin |
| Images/fonts do not display | Missing `img-src` or `font-src` | Add the exact required sources |
| Iframe fails to load | Parent `frame-src` blocks or child `frame-ancestors` denies parent | Check headers on both responses |
| Form fails to submit | `form-action` does not allow destination | Add the legitimate destination origin |
| Nonce mismatch | CDN caches header/body separately or fragments use different nonces | Generate nonce per response and keep header/body synchronized |
| Report-Only generates many violations | Policy does not match baseline or legacy code paths exist | Group by route/directive and triage before enforcing |
| CSP blocks third-party script | Host not allowlisted or `strict-dynamic` changes source evaluation | Verify whether script is truly needed; check loader and browser fallback |

### 14.1. Distinguishing real violations from noise

A CSP report does not automatically prove an attack occurred. Violations can come from:

- Unmigrated application code.
- Legitimate libraries or tag managers using inline scripts.
- Browser extensions or testing tools.
- Unused resources that code still attempts to load.
- Actual attack payloads.

Do not allowlist every URL appearing in reports. First verify the route, initiator, source code, dependency owner, and product requirement. Browser reports can also be incomplete or spoofed at the reporting endpoint.

## 15. CSP deployment checklist

Before enabling enforcement, verify:

- [ ] Scripts, styles, images, fonts, APIs, workers, iframes, and form actions are inventoried.
- [ ] `object-src 'none'` and `base-uri 'none'` are declared if the app needs no exceptions.
- [ ] `frame-ancestors` is declared according to your embedding policy.
- [ ] `script-src` does not rely on `'unsafe-inline'` or `'unsafe-eval'` without an approved justification.
- [ ] Legitimate inline scripts use per-response random nonces or hashes of static content.
- [ ] Header and HTML nonces match and are never reused via caching.
- [ ] `connect-src`, `img-src`, `font-src`, `frame-src`, and `form-action` contain only necessary sources.
- [ ] Report-Only has been tested across critical workflows.
- [ ] Reports have been triaged and code/dependency violations fixed.
- [ ] Enforce has been tested on staging and target browsers.
- [ ] Reporting endpoints enforce body size limits, rate limits, and avoid storing sensitive data.
- [ ] CSP is delivered via an HTTP response header.
- [ ] Output encoding, sanitization, and Trusted Types remain enforced at corresponding sinks.

## 16. Self-check questions

**1.** How does the browser primarily receive CSP?  
**Answer:** Via the `Content-Security-Policy` HTTP response header; `<meta>` elements have limitations and do not replace the primary header.

**2.** How does `Content-Security-Policy-Report-Only` differ from `Content-Security-Policy`?  
**Answer:** Report-Only records violations without blocking; the standard header enforces the policy.

**3.** Does `default-src 'self'` replace `base-uri` and `form-action`?  
**Answer:** No. These directives must be declared separately.

**4.** How should nonces be generated and used?  
**Answer:** Generated with a server-side CSPRNG per response, placed identically in the header and trusted script/style elements, and never reused across cached responses.

**5.** When is a hash better suited than a nonce?  
**Answer:** When inline content is static and the build/deploy pipeline can accurately compute and update the hash whenever the content changes.

**6.** How does `frame-src` differ from `frame-ancestors`?  
**Answer:** `frame-src` controls which frames the current page can load; `frame-ancestors` controls who is allowed to embed the current page.

**7.** Why does `'unsafe-inline'` weaken CSP?  
**Answer:** It permits inline scripts/styles within directive scope, weakening the ability to block XSS payloads based on inline code.

**8.** Which connections does `connect-src` control?  
**Answer:** Fetch/XHR, WebSocket, EventSource, `sendBeacon`, and similar script-initiated connections.

**9.** Does CSP replace output encoding and Trusted Types?  
**Answer:** No. CSP restricts browser behavior; output encoding and Trusted Types control data entering dangerous contexts/sinks.

**10.** Why shouldn't every domain appearing in CSP reports be added to the allowlist?  
**Answer:** Reports can come from unnecessary dependencies, browser extensions, legacy code, or attacks. You must verify the requirement and source before trusting it.

## Summary

CSP is a browser-side control layer that restricts scripts, resources, connections, and document framing permissions. Policies should declare directives based on real requirements, prefer nonces/hashes for inline scripts, define clear source limits, and avoid weakening keywords such as `'unsafe-inline'` or `'unsafe-eval'`. Roll out via Report-Only to uncover violations, fix application code and dependencies, and then enable Enforce after testing workflows. CSP does not replace output encoding, sanitizers, Trusted Types, or CSRF defenses; its effectiveness depends on a tight policy and how the application manages trusted scripts.
