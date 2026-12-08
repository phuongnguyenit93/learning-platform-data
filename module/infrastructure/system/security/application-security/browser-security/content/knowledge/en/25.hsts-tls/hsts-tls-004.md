# Mixed Content: Why Can an HTTPS Page Still Load Insecure Resources?

> **Chapter:** HSTS and TLS  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and real-world behavior verification.

**Mixed content** occurs when a document loaded securely over HTTPS requests a resource over unencrypted HTTP. For example, a login page runs over HTTPS, yet its images, stylesheets, scripts, iframes, or APIs are still loaded via HTTP. The encrypted main connection does not protect the data or behavior of HTTP resources: an attacker on the network path can observe or modify content before the browser uses it.

Modern browsers typically block types of mixed content that can execute code or alter page structure. Some resources such as images, audio, and video may be automatically upgraded from HTTP to HTTPS; if the server does not support HTTPS, the resource fails to load. The sustainable fix is to update URLs and configure every resource origin to use valid TLS, then use HSTS and CSP as complementary layers.

This lesson explains how to identify mixed content, distinguish blocked types from auto-upgraded types, understand the limits of HSTS and CSP, inspect redirects and third-party dependencies, and practice on an HTTPS localhost page.

## Learning Objectives

After this lesson, learners will be able to:

1. Define mixed content and explain why an HTTPS document loading HTTP resources still poses risk.
2. Distinguish blockable mixed content from resource types browsers may automatically upgrade.
3. Identify mixed content across scripts, stylesheets, iframes, fetch/XHR, workers, WebSockets, images, audio, and video.
4. Distinguish mixed content from insecure navigation and insecure downloads.
5. Explain why CORS cannot permit loading HTTP resources from an HTTPS page.
6. Use HSTS to force browsers to upgrade connections to hosts with an existing HSTS policy.
7. Use CSP `upgrade-insecure-requests` to upgrade HTTP URLs within a document.
8. Handle hard-coded URLs, CSS `url()`, redirects, CDNs, APIs, and CMS/database-stored content.
9. Inspect mixed content using DevTools, Network, Console, and a Node.js lab.

## 1. What Is Mixed Content?

### 1.1 HTTPS Pages and HTTP Resources

Suppose a user visits:

~~~text
https://shop.example.com/account
~~~

The main document is transmitted over TLS. However, the HTML contains:

~~~html
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/logo.png" alt="Logo">
<iframe src="http://support.example.net/widget"></iframe>
~~~

The browser receives an HTTPS page, yet some resource requests travel over HTTP. HTTP does not authenticate the server and does not protect the integrity or confidentiality of responses. A network attacker can modify scripts, swap images, inject content, or observe data sent in unencrypted requests.

If an HTTP script is altered, an attacker can run JavaScript inside the HTTPS page's origin. That script can then manipulate the DOM, read data the page has access to, alter forms, or send requests with the privileges of the active session. Consequently, a single HTTP script on an HTTPS page can undermine the security benefits of TLS for the entire application.

### 1.2 HTTPS on the Parent Page Does Not Make HTTP URLs Secure

TLS protects each connection to each host. An HTTPS page is only protected on the HTTPS connection of that document itself. A resource fetched from another host over HTTP remains an unencrypted connection.

Example:

~~~text
Browser
  |
  | HTTPS + TLS
  v
https://shop.example.com
  |
  | HTTP, no TLS
  v
http://cdn.example.net/app.js
~~~

The TLS certificate of `shop.example.com` does not protect the connection to `cdn.example.net`. Every origin/resource host requires valid HTTPS and its URLs must use HTTPS.

### 1.3 Mixed Content Can Come from Multiple Layers

Directly written HTML is not the only source of mixed content. HTTP URLs can be produced by:

- Server-side templates.
- CSS containing `url()` or `@import`.
- JavaScript constructing image, script, iframe, or fetch URLs.
- APIs returning image or link URLs.
- CMS entries, rich text, articles, or banner configurations.
- Databases storing URLs from legacy systems.
- CDNs or third-party services redirecting to HTTP.
- Environment variables or build configurations.
- Service workers/caches serving stale HTML.

Therefore, simply searching for `http://` in a single HTML file is not enough. You must inspect the full resource path in the browser.

## 2. Types of Mixed Content

### 2.1 Blockable Mixed Content

Browsers block resource types that can execute code or directly affect the page's execution environment. Commonly blocked types include:

| Resource Type | Example | Risk |
|---|---|---|
| JavaScript | `script src` over HTTP, script imports | Code can be altered and executed within the page's origin |
| Stylesheet | `link rel=stylesheet` over HTTP, CSS import | CSS altered, changing UI or triggering other resource loads |
| Iframe/frame | `iframe src` over HTTP | Embeds insecure document, able to spoof UI or interactions |
| Fetch/XHR | `fetch` or `XMLHttpRequest` over HTTP | Requests/responses unprotected by TLS |
| Worker | `Worker` or `SharedWorker` from HTTP | Worker code can be modified |
| Object/embed | `object` or `embed` over HTTP | Insecure content/plugins |
| WebSocket | `ws://` from an HTTPS document | Unencrypted real-time channel |
| Fonts and executable/dependent resources | Fonts loaded over HTTP depending on request/browser | Resource content can be modified |

Category names and exact behaviors have evolved across browser versions. In practice, treat every HTTP request originating from an HTTPS page as a bug to fix, even when a current browser auto-upgrades or blocks it.

### 2.2 Resources That May Be Auto-Upgraded

Modern browsers may automatically upgrade certain image, audio, and video requests from HTTP to HTTPS before loading them. Example:

~~~html
<img src="http://images.example.net/banner.png" alt="Banner">
<audio src="http://media.example.net/intro.mp3" controls></audio>
<video src="http://media.example.net/demo.mp4" controls></video>
~~~

The browser may attempt to load the corresponding URLs over HTTPS. If the host supports HTTPS and has a valid certificate, the resource can load successfully. If the host serves HTTP only, the HTTPS request fails and the content does not render.

This is a compatibility mechanism to reduce some passive mixed content. It is not a reason to keep HTTP URLs in source code. Fix the underlying URLs to HTTPS to avoid relying on browser-specific auto-upgrade behavior.

### 2.3 Not All Resources Are Auto-Upgraded Equally

Do not assume the browser will rewrite every HTTP URL. Scripts, stylesheets, iframes, fetch/XHR, and workers are normally blocked rather than auto-upgraded under default mixed content rules. The CSP directive `upgrade-insecure-requests` can request broader upgrading, but the HTTPS destination must actually work.

Browsers may vary in which resource types get upgraded and how warnings appear. DevTools Console and Network are the places to verify actual behavior.

### 2.4 Insecure Navigation and Insecure Downloads Are Separate Cases

A link:

~~~html
<a href="http://legacy.example.net/">Open legacy site</a>
~~~

is not necessarily mixed content because the browser does not load the HTTP document as a subresource of the current page; it is a user-initiated navigation. However, the user leaves a secure page and visits an unprotected site without TLS.

Similarly, downloading files over HTTP from an HTTPS page can trigger insecure download warnings. This is a related security warning category and should not be confused with mixed subresource rules.

Migrate links and downloads to HTTPS, especially for documents, updates, executables, or content that may contain sensitive information.

## 3. How Does the Browser Handle Mixed Content?

### 3.1 Requests Are Blocked Before the Application Uses the Response

When the browser detects an HTTPS document requesting a blockable insecure resource, it can reject the request. Applications cannot use CORS to ask the browser to bypass this rule.

Example:

~~~js
fetch('http://api.example.net/profile')
  .then(response => response.json());
~~~

If this code runs in an HTTPS document, the HTTP request may be blocked by the browser as mixed content before CORS could ever allow response sharing. Even if the server returns `Access-Control-Allow-Origin`, that does not turn HTTP into TLS.

### 3.2 Redirects Can Introduce Mixed Content

The initial URL might be HTTPS while the server redirects to HTTP:

~~~text
https://cdn.example.net/asset.js
        |
        | 302 Location: http://legacy.example.net/asset.js
        v
http://legacy.example.net/asset.js
~~~

The browser evaluates the final destination after redirects as well. If the result is a disallowed HTTP resource, the request will be blocked or upgraded according to the active policy.

Inspect redirect chains in DevTools Network and CDN/load balancer configurations. Fixing the initial URL while leaving an HTTP redirect on the server can keep the error alive.

### 3.3 An HTTPS Resource with a Broken Certificate Is Still Insecure

Switching from `http://` to `https://` is insufficient if the certificate:

- Is expired.
- Does not match the hostname.
- Is not trusted by the browser.
- Lacks a required intermediate certificate.
- Uses a TLS configuration failing browser requirements.

Never bypass certificate warnings in production. The browser must properly authenticate the server and complete the TLS handshake.

### 3.4 localhost and Development Environments

Browsers typically consider `localhost` and loopback addresses potentially trustworthy for many secure-context APIs. Certain HTTP `localhost` cases are exempt from mixed content checks under secure-origin rules.

This is a development convenience exception. Do not infer that HTTP on an internal hostname or LAN IP address is also safe. Production testing must use HTTPS domains and valid certificates.

## 4. Mixed Content and Other Security Mechanisms

### 4.1 Mixed Content and CORS

CORS answers the question: Is JavaScript from origin A allowed to read a response from origin B?

Mixed content answers the question: Is an HTTPS document allowed to load an insecure resource over HTTP?

| Scenario | Mechanism Involved |
|---|---|
| HTTPS page loads HTTP script | Mixed content; browser blocks or policy upgrades |
| HTTPS page fetches cross-origin HTTPS API, needs to read response | CORS |
| HTTPS page loads cross-origin HTTPS image | SOP/canvas tainting and CORS depending on usage |
| HTTP page fetches HTTPS API | CORS if cross-origin; request transport is still HTTPS |
| HTTPS page fetches HTTP API | Mixed content first; CORS cannot save the request |

### 4.2 Mixed Content and SOP

SOP restricts how scripts access data across origins. However, SOP does not protect the integrity of an HTTP script embedded into an HTTPS page: that script runs in the embedder page's context once loaded and executed.

This is why an HTTP script is more dangerous than an HTTP image. An image does not normally execute JavaScript; a script can run with the document's privileges.

### 4.3 Mixed Content and CSP

CSP has the directive:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

The browser is instructed to upgrade the document's insecure resource URLs from HTTP to HTTPS before loading them. This can aid migration when source code still contains HTTP URLs, but it works only if the target host has valid HTTPS.

CSP can also restrict load sources using directives such as `default-src`, `script-src`, `img-src`, `connect-src`, and `frame-src`. A narrow source policy reduces the hosts a page can load from, though it does not replace fixing HTTP URLs.

The `block-all-mixed-content` directive was formerly used to tell browsers to block mixed content, but it is no longer needed for new policies in modern browsers. Browsers already block or upgrade mixed content; prioritize fixing URLs and using `upgrade-insecure-requests` where appropriate.

### 4.4 Mixed Content and HSTS

HSTS is sent by the server over HTTPS:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

The browser remembers that the host must be accessed only via HTTPS for the duration of `max-age`. HTTP requests to a host with an active HSTS policy are upgraded to HTTPS before being sent over the network.

HSTS helps when:

- An application has links or HTTP requests pointing to the host itself that has HSTS enabled.
- The browser has already recorded the host's policy from a prior HTTPS visit.
- The domain is on the HSTS preload list, if submitted and meeting criteria.

However, HSTS does not replace auditing mixed content:

- An HSTS policy applies to the declared host/domain, not automatically to every third-party host.
- Prior to the browser receiving HSTS for the first time, an unpreloaded host may still lack protection on the initial HTTP visit.
- Another CDN or API domain must deploy HSTS for its own domain.
- HSTS does not fix URLs in source code, databases, or CMSes.
- If a host does not serve valid HTTPS, the upgraded request still fails.

### 4.5 How upgrade-insecure-requests Differs from HSTS

| Property | upgrade-insecure-requests | HSTS |
|---|---|---|
| Where declared | Document's CSP response header | Host's `Strict-Transport-Security` response header |
| Scope | HTTP URLs requested by the document, including multiple resource hosts | The host sending HSTS, plus subdomains if `includeSubDomains` |
| Duration | Applies to the document receiving the policy | Cached by browser per `max-age`; can be preloaded |
| Purpose | Upgrade insecure requests within the document | Force the browser to access the host over HTTPS |
| Limitations | Does not rewrite general navigation links; HTTPS endpoint must exist | Does not cover third-party hosts without HSTS and does not fix source code |

Both mechanisms can coexist. CSP upgrades the document's requests; HSTS reinforces HTTPS access to the host that declared the policy.

## 5. Commonly Overlooked Sources of Mixed Content

### 5.1 HTML and Templates

Check URL attributes:

~~~html
<script src="http://..."></script>
<link rel="stylesheet" href="http://...">
<img src="http://...">
<iframe src="http://..."></iframe>
<video poster="http://..."></video>
<form action="http://..."></form>
~~~

Some URLs represent navigation or form submission rather than mixed subresources, yet they still need to be inspected and switched to HTTPS.

### 5.2 CSS

CSS can load subresources:

~~~css
.hero {
  background-image: url("http://images.example.net/hero.jpg");
}

@import url("http://cdn.example.net/theme.css");
~~~

An HTTPS stylesheet can reference HTTP images or stylesheets. Check CSS bundles, CSS-in-JS, themes, and CMS-generated styles.

### 5.3 JavaScript

Code can construct URLs at runtime:

~~~js
const image = new Image();
image.src = 'http://images.example.net/avatar.png';

fetch('http://api.example.net/data');

const socket = new WebSocket('ws://stream.example.net/events');
~~~

Update source/configuration to use HTTPS and WSS. Do not fix markup alone, because requests may originate after user interaction.

### 5.4 APIs and Database Content

An HTTPS API can return JSON containing HTTP URLs. The browser then fetches those URLs as images or media. Thus, running the API server over HTTPS does not guarantee all URLs in its responses are safe.

Audit:

- Avatar and banner image URLs.
- Video/audio URLs inside articles.
- Links entered by editors in a CMS.
- Callback URLs or endpoints configured by tenants.
- Links imported from legacy systems.
- Stale cached data and HTML rendered before migration.

Normalize URLs when writing data and recheck at the output boundary. Do not blindly rewrite schemes for arbitrary hosts without confirming those hosts support HTTPS.

### 5.5 Third-Party Dependencies

Analytics, tag managers, CAPTCHAs, chat widgets, payment SDKs, CDNs, font providers, and video embeds can load additional resources from secondary hosts. A primary script loaded over HTTPS can still initiate HTTP requests at runtime.

Inspect the request tree in Network and require vendors to fix their full redirect/resource chain. If HTTPS cannot be supported, evaluate replacing or removing the integration from sensitive pages.

## 6. How to Fix Mixed Content

### 6.1 Fix the Original URLs to HTTPS

This is the best approach when the destination server supports TLS:

~~~html
<!-- Before -->
<img src="http://images.example.net/logo.png" alt="Logo">

<!-- After -->
<img src="https://images.example.net/logo.png" alt="Logo">
~~~

Fix it in source/templates/CMS/config so requests use HTTPS from the start. Do not rely on browser auto-upgrading.

### 6.2 Use Relative URLs When Appropriate

If a resource shares the same host as the document, relative path URLs avoid hard-coding the scheme:

~~~html
<script src="/assets/app.js"></script>
<img src="/assets/logo.svg" alt="Logo">
~~~

These URLs inherit the current document's scheme and host. This works well for same-origin resources. Avoid protocol-relative URLs like `//cdn.example.net` when the goal is explicitly enforcing HTTPS; those still depend on the document's scheme and are harder to audit.

### 6.3 Fix APIs and WebSockets

~~~js
// HTTPS API
const response = await fetch('https://api.example.net/profile');

// Secure WebSocket
const socket = new WebSocket('wss://stream.example.net/events');
~~~

Ensure API and WebSocket endpoints have valid TLS certificates, proxies support TLS, and CORS is configured if cross-origin requests need to read responses.

### 6.4 Use CSP upgrade-insecure-requests During Migration

You can deploy:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

The browser upgrades the document's HTTP requests to HTTPS before loading. This directive is helpful when all URLs generated from templates or legacy data cannot be fixed immediately.

Limitations to keep in mind:

- The destination host must serve HTTPS with a valid certificate.
- HTTP URLs in user-clicked navigations are not turned into a general HTTPS navigation mechanism replacing link fixes.
- Resources on custom ports still require TLS on those respective ports after scheme upgrade.
- Final redirects back to HTTP must still be resolved.
- Do not treat this directive as a substitute for fixing source code and data.

When using this directive, test on staging, monitor Console/Network, and watch for resources that fail after upgrade.

### 6.5 Enable HSTS Once HTTPS Is Ready

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Only enable `includeSubDomains` when every subdomain within scope reliably supports HTTPS. HSTS is accepted by browsers only from valid HTTPS responses; sending this header over HTTP has no effect.

Preloading is a long-term deployment commitment with its own process and eligibility criteria. Do not add `preload` merely to deal with a few mixed content URLs. Ensure HTTP→HTTPS redirects, certificates, and all subdomains are ready before registering.

## 7. Inspecting Mixed Content in DevTools

### 7.1 Console

Open the HTTPS page and DevTools → Console. Look for messages:

- `Mixed Content: The page was loaded over HTTPS, but requested an insecure resource.`
- `Mixed Content: The request has been blocked.`
- `Automatically upgraded insecure request.`
- `Failed to load resource` after the browser upgrades to HTTPS.
- `WebSocket connection to ws://... failed.`

The Console usually states the resource URL and the action taken. Use that URL to locate the source in HTML, CSS, JavaScript, or API responses.

### 7.2 Network

In DevTools → Network:

1. Reload the page with cache disabled.
2. Filter by Img, JS, CSS, Fetch/XHR, Media, WS, and Doc.
3. Inspect the Request URL and redirect chain.
4. Identify the HTTP or HTTPS scheme.
5. Check status, blocked reason, and response headers.
6. For auto-upgraded resources, verify whether the browser switched the request to HTTPS.
7. For WebSockets, check the `ws`/`wss` URL and handshake.

Do not just check whether the main document returned status 200 over HTTPS. A page can load successfully while critical resources were blocked.

### 7.3 Auditing Source Code

You can search for insecure URL indicators in the repository:

~~~bash
rg -n -i 'http://|ws://' src public templates styles
~~~

Results must be triaged manually:

- Test/example URLs that are not deployed.
- Navigation URLs actively opened by users.
- Resource URLs actually loaded.
- URLs inside fixtures or migration data.
- URLs returned by APIs/CMSes.
- URLs already upgraded by the browser where source code still needs fixing.

Regex does not replace Network inspection; URLs may be concatenated dynamically or fetched from runtime data.

### 7.4 Checking Responses and Redirects

Use Network or HTTP tools to inspect:

- Redirects from HTTPS to HTTP.
- CDN `Location` headers.
- HSTS headers on each host.
- TLS certificates and hostnames.
- Document CSP headers.
- Whether caches/service workers return stale HTML.

After fixing, clear appropriate caches, update service workers, and retest in a clean browser to avoid stale results.

## 8. Lab: Observing Mixed Content with Node.js

This lab creates an HTTPS page on `localhost` and a separate HTTP resource server. One image points to another HTTPS port so you can observe the browser auto-upgrading the image; scripts, stylesheets, iframes, and fetch point to the HTTP server to observe blocking behavior. Use a `localhost` certificate trusted by the browser; never use an untrusted self-signed certificate to draw conclusions about production behavior.

### 8.1 Prepare a localhost Certificate

If `mkcert` is installed:

~~~bash
mkcert -install
mkcert -key-file localhost-key.pem -cert-file localhost-cert.pem localhost 127.0.0.1 ::1
~~~

The command creates two files:

- `localhost-key.pem`
- `localhost-cert.pem`

Run the commands inside the lab directory. If you do not use `mkcert`, use a development certificate trusted by the OS/browser; untrusted self-signed certificates can introduce separate TLS errors that skew mixed content results.

### 8.2 Create `mixed-content-lab.mjs`

~~~js
import { createServer as createHttpServer } from 'node:http';
import { createServer as createHttpsServer } from 'node:https';
import { readFileSync } from 'node:fs';

const key = readFileSync('./localhost-key.pem');
const cert = readFileSync('./localhost-cert.pem');

const page = [
  '<!doctype html>',
  '<html lang="en">',
  '<head>',
  '<meta charset="utf-8">',
  '<title>Mixed content lab</title>',
  '<link rel="stylesheet" href="http://localhost:3001/style.css">',
  '</head>',
  '<body>',
  '<h1>HTTPS page with HTTP resources</h1>',
  '<p>This image uses an HTTP URL on port 3444; the browser may auto-upgrade it to HTTPS.</p>',
  '<img src="http://localhost:3444/pixel.svg" alt="Auto-upgrade image">',
  '<p>The script, stylesheet, iframe, and fetch below point to HTTP port 3001.</p>',
  '<script src="http://localhost:3001/app.js"></script>',
  '<iframe src="http://localhost:3001/frame" title="HTTP frame"></iframe>',
  '<button id="fetch" type="button">Try HTTP fetch</button>',
  '<pre id="result">Fetch not attempted yet.</pre>',
  '<script>',
  'document.querySelector("#fetch").addEventListener("click", async () => {',
  '  try {',
  '    await fetch("http://localhost:3001/api");',
  '    document.querySelector("#result").textContent = "Fetch completed.";',
  '  } catch (error) {',
  '    document.querySelector("#result").textContent = error.name + ": " + error.message;',
  '  }',
  '});',
  '</script>',
  '<a href="http://localhost:3001/landing">HTTP navigation (loads only when clicked)</a>',
  '</body></html>'
].join('\n');

const httpResources = createHttpServer((req, res) => {
  if (req.url === '/style.css') {
    res.writeHead(200, { 'Content-Type': 'text/css' });
    return res.end('body { background: #f5f5f5; }');
  }

  if (req.url === '/app.js') {
    res.writeHead(200, { 'Content-Type': 'text/javascript' });
    return res.end('console.log("HTTP script executed");');
  }

  if (req.url === '/frame') {
    res.writeHead(200, { 'Content-Type': 'text/html' });
    return res.end('<p>HTTP iframe content</p>');
  }

  if (req.url === '/api') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end('{"ok":true}');
  }

  res.writeHead(200, { 'Content-Type': 'text/html' });
  res.end('<h1>HTTP navigation destination</h1>');
});

const httpsResources = createHttpsServer({ key, cert }, (req, res) => {
  if (req.url === '/pixel.svg') {
    res.writeHead(200, {
      'Content-Type': 'image/svg+xml',
      'Cache-Control': 'no-store'
    });
    return res.end(
      '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="60">' +
      '<rect width="120" height="60" fill="green"/>' +
      '<text x="8" y="35" fill="white">HTTPS image</text>' +
      '</svg>'
    );
  }

  res.writeHead(404);
  res.end('Not found');
});

const httpsPage = createHttpsServer({ key, cert }, (req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });
  res.end(page);
});

httpResources.listen(3001, 'localhost', () => {
  console.log('HTTP resources: http://localhost:3001');
});

httpsPage.listen(3443, 'localhost', () => {
  console.log('HTTPS page: https://localhost:3443');
});

httpsResources.listen(3444, 'localhost', () => {
  console.log('HTTPS image: https://localhost:3444/pixel.svg');
});
~~~

### 8.3 Run the Lab

~~~bash
node mixed-content-lab.mjs
~~~

Open:

~~~text
https://localhost:3443
~~~

Observe:

- The main page loads over HTTPS.
- The HTTP image on port 3444 may be upgraded to HTTPS by the browser and load successfully because the HTTPS image server listens on the same port.
- The stylesheet, script, iframe, and fetch pointing to HTTP port 3001 are typically blocked by the browser as mixed content.
- The HTTP navigation link does not load until clicked by the user; it is a navigation, not a mixed subresource.
- Console and Network show which resources were blocked or upgraded.

If the browser does not trust the `localhost` certificate, fix trust before evaluating results. Do not disable mixed content protections to complete the lab.

### 8.4 Try `upgrade-insecure-requests`

You can add the header to the HTTPS page response:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

After adding it, the browser will attempt to upgrade many of the document's HTTP requests to HTTPS. In the lab, URLs on port 3001 will be rewritten to HTTPS port 3001, yet that server only runs HTTP, so the requests will fail due to lacking a TLS listener. This illustrates that the directive only upgrades the scheme; it does not install TLS on servers.

To verify a successful upgrade, the target resource host and port must actually serve HTTPS with a valid certificate. After experimenting, remove the header if you need to compare default behavior.

## 9. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| HTTP script is blocked | Active mixed content | Host the script over HTTPS and fix the source URL |
| Image disappears despite browser auto-upgrade | Image host lacks HTTPS or has a certificate error | Configure TLS for the image host and update the URL |
| HTTPS page calling HTTP API fails | Mixed content before CORS runs | Use an HTTPS API; then configure CORS if cross-origin |
| WebSocket fails to connect | Code uses `ws://` from an HTTPS page | Switch to `wss://` and configure TLS on the reverse proxy |
| URL starts with HTTPS yet is still blocked | Redirect chain ends on HTTP or TLS fails | Inspect all redirects and certificates |
| Some images load while others are blocked | Browser auto-upgrades, but host does not support HTTPS | Fix URLs and deploy TLS consistently |
| HTTPS CSS still causes mixed content | CSS contains HTTP `url()` or `@import` | Inspect CSS dependencies and fix URLs |
| CMS continues generating HTTP URLs | Legacy database/templates or editors saving absolute URLs | Run data migration and normalize on write |
| HSTS fails to fix third-party resources | That host lacks HSTS or is not preloaded | Ask the provider to enable HTTPS/HSTS or replace the resource |
| CSP `upgrade-insecure-requests` breaks resources | URL scheme upgraded, but endpoint has no TLS | Configure HTTPS on the exact host/port |
| Console shows nothing yet `http://` remains in source | Browser may auto-upgrade or the URL was not executed in the tested flow | Audit source code and test full flows |
| Works on `localhost` but fails in production | `localhost` has a potentially trustworthy exception | Test using a production hostname and real TLS |

## 10. Self-Check Questions

**Question 1.** When does mixed content occur?

**Answer:** When a document loaded over HTTPS requests a resource over unencrypted HTTP, such as a script, image, stylesheet, or API.

**Question 2.** Why is an HTTP script on an HTTPS page dangerous?

**Answer:** The script can be altered in transit and then executed inside the HTTPS page's origin, allowing an attacker to manipulate the DOM and send requests with the page's privileges.

**Question 3.** How do browsers typically handle active mixed content?

**Answer:** They normally block resources capable of executing code or creating a browsing context, such as scripts, stylesheets, iframes, fetch/XHR, and workers; exact behavior depends on browser/version.

**Question 4.** Why do HTTP images sometimes still appear on an HTTPS page?

**Answer:** Modern browsers can automatically upgrade some images/audio/video to HTTPS. If the host lacks valid HTTPS, the resource fails.

**Question 5.** Can CORS allow an HTTPS page to load an HTTP script?

**Answer:** No. Mixed content is a browser transport/security restriction; CORS does not convert HTTP into HTTPS.

**Question 6.** Which hosts does HSTS protect?

**Answer:** The host that sent the HSTS policy over HTTPS; `includeSubDomains` extends it to subdomains. Third-party hosts require their own policy or appropriate preloading.

**Question 7.** How does `upgrade-insecure-requests` differ from HSTS?

**Answer:** CSP upgrades the document's HTTP requests; HSTS caches a requirement to access the declared host/domain over HTTPS.

**Question 8.** Can an HTTPS URL redirecting to HTTP cause mixed content?

**Answer:** Yes. The browser evaluates the final destination; an HTTP redirect can be blocked or handled per policy.

**Question 9.** Is an HTTP anchor link always mixed content?

**Answer:** No. A user-triggered navigation is not a mixed subresource, though it still takes the user to an insecure connection.

**Question 10.** Why shouldn't you rely on `localhost` to conclude production has no mixed content?

**Answer:** Browsers can treat `localhost`/loopback as potentially trustworthy for development. You must test on a production hostname with HTTPS and valid certificates.

## 11. Mixed Content Elimination Checklist

Before shipping an HTTPS page, verify:

1. **Document:** all critical HTML pages are served over HTTPS.
2. **HTML:** scripts, stylesheets, images, iframes, media, forms, and dynamic URLs have been reviewed.
3. **CSS:** check `url()`, `@import`, CSS-in-JS, and CMS stylesheets.
4. **JavaScript:** check `fetch`, XHR, `Worker`, `WebSocket`, dynamic scripts/images, and configured endpoints.
5. **Runtime data:** check URLs from APIs, databases, CMSes, caches, and imported data.
6. **Redirects:** no HTTPS resource redirects down to HTTP.
7. **TLS:** every resource host uses HTTPS with a valid certificate and matching hostname.
8. **Third parties:** CDNs, analytics, CAPTCHAs, payments, chat, and font providers support HTTPS.
9. **CSP:** use `upgrade-insecure-requests` as a migration aid where appropriate; keep source policies narrow.
10. **HSTS:** enable after all hosts/subdomains in scope are HTTPS-ready.
11. **Navigation/downloads:** switch sensitive links and file downloads to HTTPS.
12. **DevTools:** Console has no mixed content warnings; Network shows no unintended HTTP requests.
13. **Automation:** scan source code and run browser tests on staging/production-like hostnames.
14. **Regression:** recheck after adding new SDKs, CDNs, CMS content, or routes.

**Remember:** An HTTPS page fully protects users only when the resources it uses are also loaded securely. Browsers may block active mixed content or auto-upgrade some passive resources, but those are risk-reduction compatibility measures. Fix URLs at the source, ensure TLS on each host, use CSP to aid migration, and use HSTS to keep browsers on HTTPS.

## References

- [MDN — Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content)
- [W3C — Mixed Content](https://www.w3.org/TR/mixed-content/)
- [MDN — upgrade-insecure-requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/upgrade-insecure-requests)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [OWASP — Transport Layer Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Protection_Cheat_Sheet.html)
- [Chrome for Developers — Mixed content](https://developer.chrome.com/blog/mixed-content-autoupgrade)
