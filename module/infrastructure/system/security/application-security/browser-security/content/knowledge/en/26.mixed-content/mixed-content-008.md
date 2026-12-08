# Checking mixed content

## 1. What is mixed content?

**Mixed content** occurs when a page is loaded over HTTPS yet requests resources over unencrypted HTTP. For example, a user opens `https://shop.example` while the page loads images, JavaScript, or stylesheets from `http://cdn.example`. The connection to the main page is protected by TLS, whereas requests to HTTP resources can be eavesdropped on or modified in transit.

Mixed content undermines the security guarantee created by HTTPS. If the HTTP resource is JavaScript, a stylesheet, an iframe, or API data, an on-path attacker can alter the content processed by the browser within the HTTPS page's context. With images or media, content can also be replaced, tracked, or manipulated.

Modern browsers classify mixed content and automatically upgrade or block many requests. However, the outcome depends on resource type, initial URL, redirects, and browser policies. Therefore, checking mixed content requires inspecting source code, actual requests, and final responses in DevTools.

Within module `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`, mixed content relates to browser security boundaries, origins, security headers, and cross-origin isolation. This lesson guides you through identifying insecure requests, understanding how browsers handle each resource type, fixing URL sources, and verifying after deployment.

### Learning outcomes

After this lesson, learners can:

1. Explain mixed content and why an HTTPS page loading HTTP resources creates risk.
2. Distinguish blocked resources from resources browsers auto-upgrade.
3. Inspect initial URLs, redirect chains, request initiators, and Console warnings.
4. Distinguish mixed content from mixed downloads, insecure form actions, and CORS errors.
5. Use CSP `upgrade-insecure-requests` and HSTS for their intended purposes.
6. Find and fix HTTP URLs in HTML, CSS, JavaScript, CMS, APIs, and CDN configurations.
7. Verify that a page has no remaining mixed content requests after release.

## 2. Why is mixed content dangerous?

HTTPS protects confidentiality, integrity, and server authentication for the connection to the accessed origin. However, an HTTPS page may depend on resources loaded over HTTP. When that happens, an attacker capable of intercepting the HTTP connection can modify the response before the browser uses it.

Example of an HTTPS page loading a script:

```html
<script src="http://cdn.example.net/app.js"></script>
```

If the browser executes this script, the code runs in the context of the containing page. The script can read the DOM, interact with the UI, and send requests with the page's privileges. An attacker can modify the JavaScript file in transit to inject malicious code. Therefore, mixed active content is especially dangerous.

An HTTP image may not execute JavaScript directly in the page's context, yet it still poses risks of content replacement, request tracking, IP address exposure, or UI manipulation. Browsers typically treat images/media differently from scripts because their risk levels differ.

Mixed content can also break legitimate features. For example, an HTTPS page calling an HTTP API via `fetch()` may be blocked by the browser before the application receives a response. Developers sometimes mistake this error for CORS, but CORS and mixed content are two separate verification layers.

## 3. Identifying mixed content types

In the modern model, mixed content resources are usually divided into two behavioral groups: **blockable mixed content** and **upgradable mixed content**. Older documentation may use the terms active/passive or optionally blockable; when auditing current systems, rely on actual browser behavior.

### 3.1. Blockable mixed content

These are resource types that browsers typically block when a secure document attempts to load them over HTTP. Common examples:

- JavaScript and module scripts.
- CSS stylesheets.
- iframes or frames.
- `fetch()` and `XMLHttpRequest` requests.
- Web fonts.
- Workers and certain other executable resource types.
- Certain media/object types or other sensitive requests per browser rules.

Example:

```html
<script src="http://assets.example.net/app.js"></script>
<link rel="stylesheet" href="http://assets.example.net/site.css">
<iframe src="http://legacy.example.net/account"></iframe>
```

```js
fetch("http://api.example.net/profile");
```

These requests should not be expected to work on an HTTPS page. The browser may block them and log a mixed content error in the Console.

### 3.2. Upgradable mixed content

Some resource types can be auto-upgraded by the browser from HTTP to HTTPS before loading. Common examples are images, audio, and video:

```html
<img src="http://media.example.net/banner.jpg" alt="Banner">
<audio src="http://media.example.net/intro.mp3" controls></audio>
<video src="http://media.example.net/demo.mp4" controls></video>
```

The browser may switch the request URL to HTTPS. If the server does not support HTTPS or the resource does not exist over HTTPS, the request will fail. Browser auto-upgrading does not mean the source URL has been fixed in the application.

There is an important exception: upgradable resources pointing directly to an IP address may be blocked rather than auto-upgraded. Browsers may also differ by element type, attribute, and version. Do not rely on auto-upgrading as a long-term solution; update URLs in data and source code.

### 3.3. Quick identification table

| Resource type | Example HTTP URL on HTTPS page | Common behavior |
| --- | --- | --- |
| Script | `script src="http://..."` | Blocked |
| Stylesheet | `link rel="stylesheet" href="http://..."` | Blocked |
| iframe | `iframe src="http://..."` | Blocked |
| Fetch/XHR | `fetch("http://...")` | Blocked |
| Font | `@font-face` with HTTP URL | Blocked |
| Image | `img src="http://..."` | Typically auto-upgraded to HTTPS; fails if HTTPS is unavailable |
| Audio/video | `audio` or `video` with HTTP URL | Typically auto-upgraded to HTTPS; fails if HTTPS is unavailable |
| WebSocket | `ws://...` from an HTTPS page | Use `wss://`; insecure connections may be blocked |

This table is for inspection guidance. Verify in target browsers because exact lists and handling depend on specifications and implementations.

## 4. How browsers check mixed content

The browser knows the document was loaded in a secure context, such as HTTPS. When the document requests a resource, the browser evaluates the target URL and request type before using the response.

General flow:

```mermaid
flowchart TD
    A["Document loaded over HTTPS"] --> B["Page requests a resource"]
    B --> C["Browser determines URL, destination, and mode"]
    C --> D{"Does the request use HTTP?"}
    D -->|No| E["Proceed to other security checks"]
    D -->|Yes| F{"Resource type"}
    F -->|Blockable| G["Block mixed content request"]
    F -->|Upgradable| H["Attempt to upgrade URL to HTTPS"]
    H --> I{"HTTPS resource loads?"}
    I -->|Yes| J["Use HTTPS response"]
    I -->|No| K["Request fails"]
```

### 4.1. Initial URL and redirect chain

Not only the URL appearing in HTML matters. An HTTPS URL can redirect to HTTP:

```text
https://assets.example.net/current.js
    -> 302 Location: http://legacy.example.net/current.js
```

The browser can block a redirect to HTTP in a mixed content context. Therefore, when DevTools shows a failing request, inspect the redirect chain and `Location` headers. Fixing only the initial URL while ignoring server-side redirects may not resolve the error.

### 4.2. Scheme, host, and port

A request using HTTPS to a different host is cross-origin, yet it is not mixed content merely for having a different host. Mixed content concerns a secure document requesting an insecure resource, usually HTTP. CORS, CORP, CSP, and other policies may still apply to cross-origin HTTPS resources.

Example:

- `https://app.example.com` loading `https://cdn.example.net/app.js`: not mixed content solely for being cross-origin.
- `https://app.example.com` loading `http://cdn.example.net/app.js`: mixed content.
- `http://app.example.com` loading `http://cdn.example.net/app.js`: not mixed content under the secure-document-to-insecure-resource definition, though the page lacks HTTPS protection as well.

### 4.3. Localhost and secure contexts

Browsers treat certain local origins like `http://localhost` or loopback addresses as potentially trustworthy for secure-context APIs. This is useful for local development, but you should not generalize that all internal HTTP hosts are safe. A LAN domain, custom hostname, or internal IP is not automatically treated like `localhost`.

When testing mixed content, use a real HTTPS origin or a local TLS setup with a browser-trusted certificate; confirm the browser considers the document a secure context.

## 5. Mixed content and similar-looking errors

### 5.1. Mixed content is not CORS

Mixed content is evaluated based on the secure document, URL scheme, and request type. CORS controls whether JavaScript is permitted to read a cross-origin response.

A request can be blocked for mixed content before CORS becomes relevant. Conversely, an HTTPS request may have no mixed content yet still fail because the server lacks `Access-Control-Allow-Origin`.

| Symptom | Check layer | Investigation direction |
| --- | --- | --- |
| HTTPS page calls HTTP API and browser blocks it | Mixed content | Migrate the API to HTTPS |
| HTTPS page calls HTTPS API yet Console reports CORS | CORS | Inspect CORS response headers |
| HTTPS page embeds HTTPS image yet is rejected by CORP | CORP | Inspect `Cross-Origin-Resource-Policy` |
| HTTPS page loads HTTPS script blocked by CSP | CSP | Inspect `script-src` and permitted sources |
| HTTPS certificate expired or invalid | TLS/certificate validation | Fix certificate and trust chain |

Do not fix mixed content errors by loosening CORS. CORS headers do not turn HTTP into HTTPS.

### 5.2. Mixed downloads

A mixed download occurs when an HTTPS page provides a file download over HTTP. It may be warned about or blocked by the browser depending on file type, browser, and risk level. This is a related issue but not identical to mixed subresource content.

Example:

```html
<a href="http://downloads.example.net/installer.exe">Download app</a>
```

Switch download links to HTTPS and ensure files are distributed via secure endpoints. Do not rely on users bypassing browser warnings.

### 5.3. Forms submitting to HTTP

A form on an HTTPS page may have an `action` pointing to HTTP:

```html
<form action="http://legacy.example.net/submit" method="post">
  <input name="email">
  <button type="submit">Submit</button>
</form>
```

This causes form data to potentially travel over an unencrypted connection. It is an insecure data submission flow that needs fixing, even though it should not be lumped under every mixed subresource rule. Move the form-receiving endpoint to HTTPS and inspect redirects, cookies, CSRF, and server configurations.

### 5.4. Insecure WebSockets

An HTTPS page must establish WebSocket connections securely using `wss://`:

```js
const socket = new WebSocket("wss://realtime.example.net/events");
```

If an application uses `ws://`, the browser can block the connection as a mixed-content risk. Migrate the WebSocket server to TLS, configure the reverse proxy, and verify the certificate.

## 6. Finding mixed content sources in an application

Mixed content often does not live in just a single HTML file. HTTP URLs can be generated from templates, databases, CMS, CSS, environment configurations, API responses, or runtime scripts.

### 6.1. Inspect HTML

Search resource-loading attributes:

```html
<script src="http://..."></script>
<link href="http://..." rel="stylesheet">
<img src="http://..." alt="">
<iframe src="http://..."></iframe>
<video src="http://..."></video>
<audio src="http://..."></audio>
```

Also check `srcset`, `poster`, `source`, `object`, `embed`, manifests, and other URL attributes used by the application.

### 6.2. Inspect CSS

CSS can reference resources via `url()` or `@import`:

```css
@import url("http://fonts.example.net/legacy.css");

.hero {
  background-image: url("http://images.example.net/hero.jpg");
}

@font-face {
  font-family: "Brand";
  src: url("http://fonts.example.net/brand.woff2") format("woff2");
}
```

A page with no HTTP URLs in HTML can still emit mixed content from stylesheets. Inspect external CSS files, inline CSS, and CSS dynamically generated by themes or components.

### 6.3. Inspect JavaScript and runtime data

Look for URLs assembled in code:

```js
const apiBase = "http://api.example.net";
fetch(apiBase + "/profile");

const image = document.createElement("img");
image.src = config.bannerUrl;
document.querySelector("#banner").replaceChildren(image);
```

`config.bannerUrl` may come from an API, database, or CMS. Inspect the actual runtime value and where it is produced. Fix the source data rather than patching only one render location.

### 6.4. Inspect redirects and infrastructure config

A URL may look like HTTPS while a CDN, reverse proxy, or storage redirects to HTTP. Check:

- HTTP `Location` headers at each hop.
- CDN origin and protocol configurations.
- URLs generated by CMS/media libraries.
- Base URL configurations in each environment.
- API responses containing HTTP links.
- Service workers or old scripts still returning HTML/CSS referencing HTTP.
- CDN/browser caches still holding old versions.

## 7. Inspection tools in DevTools

### 7.1. Console

Open DevTools → Console and reload the page. Browsers usually explicitly log blocked mixed content or auto-upgraded URLs. Record:

- The HTTPS document URL.
- The original HTTP resource URL.
- Resource type.
- Behavior: blocked, auto-upgraded, or request failed.
- The frame or script initiating the request.

Console is a fast starting point, but not the sole evidence. A request may only be generated after user interaction or after the application fetches data.

### 7.2. Network

In DevTools → Network:

1. Enable Preserve log if the page navigates or reloads.
2. Enable Disable cache during inspection.
3. Filter by `http://` or search for requests with an HTTP scheme.
4. Inspect the Initiator column to locate the file or call stack initiating the request.
5. Inspect Request URL, redirect chain, status, and Response Headers.
6. Distinguish the initial URL from the final URL after redirects/upgrades.

If the browser auto-upgrades a URL, the request may appear under HTTPS in Network. Console may indicate the source URL was upgraded; cross-reference with source and config to find what needs fixing.

### 7.3. Security panel and certificate inspection

Use the Security panel to inspect the document's security state, certificate, and connection issues. A page with a valid certificate can still contain mixed content. HTTPS on the main document does not prove all resources are loaded securely.

### 7.4. Check after user interactions

Do not just reload the homepage. Walk through flows:

- Login and logout.
- Opening modals, tabs, menus, and widgets.
- Upload/download.
- Search and pagination.
- Video/audio playback.
- Opening admin pages.
- Creating content in CMS.
- Payment flows or third-party embeds.

An HTTP URL generated only after a user action may not appear on initial load.
## 8. Fixing mixed content

### 8.1. Fix URLs at the source

The sustainable fix is moving resources to HTTPS and updating URLs where they are generated:

- Replace HTTP URLs with HTTPS once the resource server supports TLS.
- Update base URLs, environment variables, and CDN configs.
- Fix links in CMS/databases using verified migrations.
- Update URLs in CSS, templates, HTML emails, and admin-managed content.
- Replace API endpoints and WebSocket endpoints with HTTPS/WSS.
- Eliminate redirects from HTTPS back to HTTP.

Do not blindly replace every `http://` string in the database. Some strings may be plain text, examples, or non-resource URL data. Identify URL columns/fields, verify hosts, and test migrations before applying.

### 8.2. Prefer absolute HTTPS URLs

Example:

```html
<script src="https://cdn.example.net/app.js"></script>
<img src="https://media.example.net/banner.jpg" alt="Banner">
```

Do not leave HTTP URLs expecting the browser to auto-upgrade them. If a vendor does not yet support HTTPS, move the resource to another host with TLS, proxy through trusted infrastructure, or remove that dependency. Do not load active resources over HTTP merely for compatibility.

### 8.3. Scheme-relative URLs

Protocol-relative URLs:

```html
<img src="//media.example.net/banner.jpg" alt="Banner">
```

inherit the document's scheme; on an HTTPS page, the browser uses HTTPS. This avoids hardcoding HTTP, though explicit HTTPS absolute URLs are clearer and easier to audit. Do not convert URLs to `//host` if the host does not support HTTPS.

### 8.4. Fix dynamically generated URLs

If URLs are constructed from configuration, validate the protocol where the config is consumed:

```js
function requireHttpsUrl(raw) {
  const url = new URL(raw);

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS URLs are accepted");
  }

  return url.href;
}

const imageUrl = requireHttpsUrl(config.bannerUrl);
const image = document.createElement("img");
image.src = imageUrl;
document.querySelector("#banner").replaceChildren(image);
```

If a feature needs to access specific hosts, also validate hostname/port against an allowlist. Checking protocol alone does not guarantee the URL points to the right vendor or trusted resource.

### 8.5. When a resource does not yet support HTTPS

If a resource server does not support HTTPS, several options exist:

1. Ask the provider to enable TLS on the resource host itself.
2. Move the resource to an organization-controlled CDN or object storage with HTTPS.
3. Proxy the resource through the application backend if there is a business reason and caching, access control, content types, and SSRF can be controlled.
4. Remove the legacy resource or feature if it cannot be served securely.

Do not create an open proxy accepting arbitrary URLs from clients. That kind of proxy can become an SSRF endpoint. Use host/path allowlists, restrict redirects, limit sizes, and validate content types.

## 9. Using CSP upgrade-insecure-requests

### 9.1. Function

The CSP directive `upgrade-insecure-requests` instructs the browser to upgrade insecure resource URLs in the document to HTTPS before sending requests:

```http
Content-Security-Policy: upgrade-insecure-requests
```

Markup example:

```html
<img src="http://media.example.net/banner.jpg" alt="Banner">
<script src="http://cdn.example.net/app.js"></script>
```

With this directive, the browser attempts to request the corresponding URLs over HTTPS. An upgraded HTTP script can load if the HTTPS endpoint exists and other policies permit it. If the host does not serve HTTPS, the request will fail.

### 9.2. Scope and limitations

`upgrade-insecure-requests` is a useful transitional tool while an application still has many known HTTP URLs. However:

- It does not fix source code, databases, or CMS content.
- It does not guarantee the target host has HTTPS or a valid certificate.
- It does not replace CORS, CSP source allowlists, CORP, or authentication.
- It should not be seen as a substitute for fixing source URLs.
- It should not be used instead of protecting top-level navigations or download links.
- It does not turn an HTTP endpoint into an HTTPS endpoint with identical configuration and semantics.

The directive is applied by the browser when handling document resources. Verify behavior against target request types and browsers; do not assume every URL in every context is upgraded.

### 9.3. Combining with an existing CSP

The directive can be included in your active CSP policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'; upgrade-insecure-requests
```

This is only an illustrative example. Source directives should be designed for your application. `upgrade-insecure-requests` does not grant permission for a script blocked by `script-src`, nor does it bypass certificate errors.

### 9.4. block-all-mixed-content

Some older documents mention the directive:

```http
Content-Security-Policy: block-all-mixed-content
```

This directive was previously used to tell browsers to block mixed content instead of upgrading certain resource types. In modern browsers, most non-auto-upgraded mixed content is already blocked by default; `block-all-mixed-content` is considered obsolete and should not be relied upon as a primary protection layer.

Use HTTPS URLs, inspect browser behavior, and consider `upgrade-insecure-requests` as a transitional measure. Do not add legacy directives without understanding their support and actual effect.

## 10. How does HSTS protect a host?

### 10.1. Strict-Transport-Security

HTTP Strict Transport Security (HSTS) lets a server instruct the browser to access the host only over HTTPS for a specified period:

```http
Strict-Transport-Security: max-age=31536000
```

Once the browser receives a valid header over an HTTPS connection, it remembers the policy and automatically upgrades subsequent HTTP accesses to that host to HTTPS for the duration of `max-age`.

HSTS differs from `upgrade-insecure-requests`:

| Mechanism | Primary scope | Goal |
| --- | --- | --- |
| `upgrade-insecure-requests` | Resource requests of the document applying the CSP | Upgrade HTTP resource URLs in the page to HTTPS |
| HSTS | Visits to the host that has recorded HSTS | Force the browser to use HTTPS when accessing that host |
| Source URL fixes | Application code, data, and config | Eliminate HTTP references at the source |

HSTS does not automatically fix URLs in databases/CMS and does not replace CSP. A page can still contain HTTP URLs to hosts without HSTS.

### 10.2. includeSubDomains

HSTS can be applied to subdomains:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Only enable `includeSubDomains` when all relevant subdomains stably support HTTPS. A legacy HTTP-only host may become inaccessible once the browser applies the policy.

### 10.3. preload

Some organizations register hosts on the HSTS preload list so browsers know the HTTPS policy before the very first visit. Preload has its own requirements and process; removal can take time to propagate across browser releases.

Do not add `preload` simply because `max-age` is set. Before registering, verify all subdomains support HTTPS, redirects are correct, and long-term certificate operations are in place.

### 10.4. HSTS does not replace valid certificates

HSTS requires the browser to use HTTPS; it does not make an invalid certificate valid. If a certificate is expired, has a mismatched hostname, or lacks a trusted chain, the browser still reports a security error and should not let users bypass it.
## 11. Step-by-step mixed content audit procedure

You can apply the following procedure to a running website:

1. **Confirm secure document:** open the page over HTTPS and verify the certificate.
2. **Establish a baseline:** open DevTools, enable Preserve log and Disable cache, and reload the page.
3. **Record Console:** save each mixed content warning, resource type, and URL.
4. **Review Network:** locate HTTP requests, redirects, initiators, and final URLs.
5. **Inspect sources:** find URLs in HTML, CSS, JavaScript, configs, CMS, and API responses.
6. **Classify:** blockable, upgradable, mixed download, form action, or WebSocket.
7. **Fix sources:** migrate endpoints to HTTPS/WSS, fix redirects and data.
8. **Deploy transitionally:** if appropriate, use `upgrade-insecure-requests` in CSP to reduce errors during migration.
9. **Retest:** reload, exercise interactive flows, and check subpages.
10. **Verify post-release:** check on target browsers, production environment, and CDN caches.

### 11.1. Create a tracking table

| URL/source | Resource type | Browser behavior | Cause | Action | Status |
| --- | --- | --- | --- | --- | --- |
| `http://cdn.example.net/app.js` | Script | Blocked | URL hardcoded in template | Switch to HTTPS | Open |
| `http://media.example.net/banner.jpg` | Image | Upgraded | CMS stores HTTP URL | Fix CMS data | Open |
| `https://api.example.net/profile` | Fetch | CORS error | Missing ACAO | Configure CORS for origin | Separate issue |
| `https://assets.example.net/current.css` | Stylesheet | Redirect to HTTP | CDN origin misconfigured | Fix redirect/origin | Open |
| `ws://realtime.example.net/events` | WebSocket | Blocked | Endpoint lacks TLS | Migrate to WSS | Open |

A tracking table helps separate mixed content bugs from other CORS/TLS/CSP issues, avoiding fixing the wrong layer.

## 12. Practice: auditing an HTTPS page

The lab should run on staging or a test domain you control, with a valid HTTPS certificate and a separate HTTP/HTTPS resource host for observation. Do not use real accounts or sensitive data in the lab.

### 12.1. Create the test page

Replace example hostnames with hosts you control. Place this file on an HTTPS page:

```html
<!doctype html>
<meta charset="utf-8">
<title>Mixed content audit lab</title>
<h1>Mixed content audit</h1>

<img
  src="http://assets.example.test/sample.png"
  alt="Image request">

<script src="http://assets.example.test/sample.js"></script>
<link rel="stylesheet" href="http://assets.example.test/sample.css">

<iframe
  src="http://assets.example.test/frame.html"
  title="Mixed content frame">
</iframe>

<button id="fetch-test" type="button">Test HTTP fetch</button>
<pre id="result">Not tested yet</pre>

<script>
  document.querySelector("#fetch-test").addEventListener("click", async () => {
    try {
      const response = await fetch("http://assets.example.test/data.json");
      document.querySelector("#result").textContent =
        "HTTP fetch status: " + response.status;
    } catch (error) {
      document.querySelector("#result").textContent = String(error);
    }
  });
</script>
```

Ensure the HTTP URLs above actually point to a test host you manage. Some browsers auto-upgrade images; scripts, stylesheets, iframes, and fetch are typically blocked. If the host supports HTTPS, enable the upgrade directive in the next step to compare.

### 12.2. Enable upgrade-insecure-requests

On the test HTTPS page response, add the header:

```http
Content-Security-Policy: upgrade-insecure-requests
```

Reload the page and compare:

- Are HTTP resource URLs upgraded to HTTPS by the browser?
- Do Script/CSS/iframe load if the host serves HTTPS?
- Do images still have warnings or failed requests?
- Does Fetch still throw a mixed content error or switch to a different CORS/TLS error?
- Does the resource host have a valid certificate and matching hostname?

If the endpoint does not support HTTPS, the upgraded request may fail. This is expected when the server is not ready; do not remove HTTPS to make the lab pass.

### 12.3. Confirm no mixed content remains

After replacing source URLs with HTTPS:

1. Remove the test HTTP URLs from the page.
2. Reload with cache disabled.
3. Confirm Console has no remaining mixed content warnings/blocks.
4. Confirm Network has no HTTP resource requests.
5. Test clicking the Fetch button and dynamic loading features.
6. Check the redirect chain of every resource.
7. Verify CSP/HSTS headers on production responses.

## 13. Test matrix

| ID | Case | Expected outcome |
| --- | --- | --- |
| MIX-01 | HTTPS page loads HTTP script | Browser blocks |
| MIX-02 | HTTPS page loads HTTP stylesheet | Browser blocks |
| MIX-03 | HTTPS page loads HTTP iframe | Browser blocks |
| MIX-04 | HTTPS page calls HTTP fetch | Browser blocks |
| MIX-05 | HTTPS page loads HTTP image | Browser may auto-upgrade; request fails if HTTPS is absent |
| MIX-06 | HTTPS page loads HTTP audio/video | Browser typically upgrades; check HTTPS endpoint |
| MIX-07 | HTTPS URL redirects to HTTP | Redirect to insecure resource is blocked |
| MIX-08 | HTTP resource upgraded via CSP | Browser requests HTTPS; TLS/404 can still fail request |
| MIX-09 | HTTPS API lacks CORS header | CORS failure, not mixed content |
| MIX-10 | HTTPS page opens `ws://` WebSocket | Insecure connection blocked; use `wss://` |
| MIX-11 | File download link over HTTP | Check mixed download warning/block |
| MIX-12 | HTTPS form submits to HTTP | Data may be sent unencrypted; move action to HTTPS |
| MIX-13 | HTTPS resource redirects between HTTPS hosts | Not mixed content solely for changing hosts; check CORS/CSP/CORP separately |
| MIX-14 | HTTP URL generated after user action | Must be caught through interactive testing |
| MIX-15 | Browser caches old HTML/CSS version | Clear cache/purge and inspect new response |
| MIX-16 | HSTS applies to host | Browser auto-upgrades HTTP access to HSTS-recorded host |

## 14. Common mistakes

| Misconception | Correct understanding |
| --- | --- |
| HTTPS page means every request is secure | Every resource must be checked; HTTP subresources can weaken the page |
| Browsers always block every HTTP resource | Certain types like images/media may be auto-upgraded |
| Image got upgraded means the fix is complete | The source URL may still be HTTP and will fail when HTTPS is unavailable |
| CORS permits HTTP resources on HTTPS pages | CORS does not bypass mixed-content checks |
| Adding `upgrade-insecure-requests` completes migration | It is a transitional measure; source URLs must be fixed and endpoints verified |
| `block-all-mixed-content` is a required header on every site | The directive is obsolete in modern browsers; do not rely on it |
| HSTS replaces CSP upgrade | HSTS applies to remembered hosts; CSP upgrade handles resource URLs inside the document |
| HTTPS URL redirecting to HTTP is still safe | Final redirect to HTTP can be blocked |
| Cross-origin equals mixed content | Cross-origin HTTPS is not automatically mixed content |
| CORP/CORS/CSP are all the same mechanism | Each policy controls a different aspect |
| Localhost HTTP always represents production HTTP | Localhost receives special treatment in the secure-context model |
| HTTP form action is always checked like HTTP script | It is an insecure data submission flow; assess separately and move to HTTPS |

## 15. Deployment checklist

- [ ] Open the page over HTTPS and verify a valid certificate.
- [ ] Inspect Console and Network with Preserve log and Disable cache.
- [ ] Search for HTTP URLs in HTML, CSS, JavaScript, APIs, CMS, and databases.
- [ ] Check requests triggered after user interactions as well.
- [ ] Inspect request initiators, redirect chains, and final URLs.
- [ ] Distinguish blockable from upgradable mixed content.
- [ ] Migrate scripts, CSS, iframes, fetch/XHR, fonts, and WebSockets to HTTPS/WSS.
- [ ] Fix image/media URLs at the source without relying on auto-upgrade.
- [ ] Fix form actions and download links so data/files are not sent over HTTP.
- [ ] Configure `upgrade-insecure-requests` as a migration support layer where appropriate.
- [ ] Deploy HSTS once HTTPS is stable on the host and scoped subdomains.
- [ ] Do not use CORS to work around mixed content.
- [ ] Purge caches and re-verify after deployment.
- [ ] Confirm no mixed-content warnings/blocks remain in target browsers.

### Key takeaway

**Mixed content occurs when a secure page requests an insecure resource over HTTP.** Browsers typically block scripts, stylesheets, iframes, and fetch/XHR; certain images/audio/video may be auto-upgraded to HTTPS. Inspect source URLs, request initiators, and redirect chains in DevTools, and fix endpoints and data to use HTTPS/WSS. `upgrade-insecure-requests` assists migration and HSTS forces browsers to use HTTPS for remembered hosts; neither replaces fixing original URLs and checking certificates. Distinguish mixed content from CORS, CORP, mixed downloads, and form actions to remediate at the right security layer.
