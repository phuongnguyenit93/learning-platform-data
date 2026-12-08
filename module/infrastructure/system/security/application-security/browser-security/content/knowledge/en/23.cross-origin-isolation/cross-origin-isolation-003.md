# COEP: Controlling Cross-Origin Resources Embedded in a Document

> **Chapter:** Cross-origin isolation  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

**Cross-Origin-Embedder-Policy (COEP)** is an HTTP response header that allows a document to control the embedding of cross-origin resources loaded in **no-cors** mode. With the **require-corp** policy, cross-origin resources must explicitly express permission via Cross-Origin-Resource-Policy (CORP), or be loaded in CORS mode and pass CORS checks. With **credentialless**, the browser can load cross-origin resources in no-cors mode without requiring CORP, but credentials are stripped from the request and cookies in the response are ignored.

COEP is commonly deployed alongside **Cross-Origin-Opener-Policy (COOP)** to enable cross-origin isolation. This header pair helps the browser reduce the ability of a malicious document to observe or infer data from cross-origin resources via side channels. Certain APIs such as SharedArrayBuffer, higher-resolution timers, and certain memory measurement APIs only operate with fewer restrictions when a document is genuinely cross-origin isolated.

COEP can break images, scripts, fonts, workers, iframes, or third-party SDKs if those resources have not opted in properly. Therefore, it is necessary to clearly understand the roles of COEP, CORP, and CORS, inventory all dependencies, run Report-Only first, and test real flows before enabling enforcement.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain that COEP is a policy of the embedding document and primarily controls cross-origin requests in no-cors mode.
2. Distinguish the three values: unsafe-none, require-corp, and credentialless.
3. Explain that CORP is a header set by the resource-providing server, whereas COEP is a header set by the embedder page.
4. Distinguish CORP from CORS and choose the right opt-in approach for images, scripts, fonts, fetch, and iframes.
5. Understand why credentialless omits cookies/credentials in cross-origin no-cors requests and ignores cookies in responses.
6. Combine COEP with COOP to enable cross-origin isolation and check crossOriginIsolated.
7. Identify impacts on iframes, workers, CDNs, analytics, OAuth popups, and third-party integrations.
8. Deploy COEP Report-Only, read violation reports, and troubleshoot resource loading errors.
9. Practice require-corp and credentialless using two localhost origins.

## 1. What Problem Does COEP Solve?

### 1.1 Documents Can Embed Cross-Origin Resources

A page can load resources from multiple origins:

~~~html
<img src="https://images.example.net/banner.png" alt="Banner">
<script src="https://cdn.example.net/app.js"></script>
<link rel="stylesheet" href="https://fonts.example.net/site.css">
<iframe src="https://widget.example.net/embed"></iframe>
~~~

Browsers usually allow many types of cross-origin resources to be embedded even though the page's JavaScript is not permitted to read the response content due to the Same-Origin Policy. For example, a page can display an image from another domain without being allowed to read the image's pixels unless the image is granted appropriate CORS headers.

The fact that a page can embed a resource does not mean the resource has consented to being embedded. In certain situations, an attacker can exploit the browser loading a cross-origin resource to infer state or data through side channels, timing, or rendering behavior.

### 1.2 The Embedder Must Require Resources to Opt In

COEP places a requirement on the embedding document: cross-origin resources loaded in no-cors mode need explicit permission from the resource server if the policy is require-corp.

For example, the page https://app.example.com loads the image https://images.example.net/banner.png. If the image request is no-cors and the app page uses:

~~~http
Cross-Origin-Embedder-Policy: require-corp
~~~

the image server must return a CORP header allowing the app to embed the image, or the application must switch the request to CORS mode and the image server must allow CORS.

COEP thus establishes a contract between two parties:

- **Embedder:** the page that sets COEP to require cross-origin resources to opt in.
- **Resource provider:** the resource server that uses CORP or CORS to permit loading/embedding appropriately.

### 1.3 COEP Is Not CORS and Does Not Grant Response Read Access

COEP does not grant JavaScript permission to read cross-origin responses. CORS is the mechanism that determines whether a CORS request is permitted to share the response with scripts.

For example:

- An image with Cross-Origin-Resource-Policy: cross-origin can be embedded in no-cors mode under COEP require-corp, yet JavaScript still cannot automatically read its pixels via canvas.
- An image loaded with crossorigin="anonymous" uses CORS mode; the server needs an appropriate Access-Control-Allow-Origin.
- A fetch() request using mode: "cors" must still pass CORS; COEP does not bypass CORS checks.

## 2. Three Values of Cross-Origin-Embedder-Policy

### 2.1 unsafe-none: Default Behavior

~~~http
Cross-Origin-Embedder-Policy: unsafe-none
~~~

unsafe-none is the default if a response has no COEP header. The document can load cross-origin resources in no-cors mode without requiring resources to send a CORP opt-in.

This value is convenient for compatibility, but does not satisfy the COEP condition required for a document to achieve cross-origin isolation. If the goal is to use SharedArrayBuffer in cross-origin isolated mode, require-corp or credentialless is needed along with an appropriate COOP.

### 2.2 require-corp: Requiring Resource Opt-In

~~~http
Cross-Origin-Embedder-Policy: require-corp
~~~

With require-corp:

- Same-origin resources can be loaded according to normal rules.
- Cross-origin resources requested in no-cors mode require a CORP response permitting the embedder.
- Resources requested in cors mode can load if the server permits via CORS.
- If a cross-origin resource lacks an appropriate CORP and the request does not succeed with CORS, the browser blocks the resource.

Example resource server allowing any origin to embed in no-cors mode:

~~~http
Cross-Origin-Resource-Policy: cross-origin
~~~

This is a broad choice. Use it only for public resources whose owner genuinely intends to allow cross-origin embedding.

If the resource should only be embedded from the same site:

~~~http
Cross-Origin-Resource-Policy: same-site
~~~

If it may only be embedded by a same-origin document:

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

### 2.3 credentialless: Allowing Cross-Origin no-cors Without Credentials

~~~http
Cross-Origin-Embedder-Policy: credentialless
~~~

With credentialless, the browser can load cross-origin resources in no-cors mode without requiring a CORP opt-in response. In return:

- Cookies are stripped from the request.
- Other request credentials are also not sent under this mode.
- Cookies set in the response are ignored by the browser.
- CORS requests must still satisfy CORS as usual.

This value is useful when cross-origin isolation is needed while still depending on some public resources from providers that have not configured CORP. It is not a way to bypass CORS for APIs requiring response read access and is unsuitable if a resource needs cookies for personalization or authentication.

### 2.4 Quick Comparison

| COEP | Cross-origin no-cors | Credentials | CORS requests |
|---|---|---|---|
| unsafe-none | Can load without CORP opt-in | Per normal request | Still must pass CORS if response sharing is needed |
| require-corp | Requires permitting CORP | Per normal request, but resource must opt in | Must pass CORS |
| credentialless | Can load without CORP opt-in | Cookies/credentials stripped from request; response cookies ignored | Must pass CORS |

Choose the policy based on the data model and actual integrations. credentialless reduces opt-in requirements on resource providers for no-cors, but alters the semantics of credentialed requests. require-corp requires resource providers to express explicit permission.

### 2.5 COEP Does Not Override a Resource's CORP

COEP is a requirement from the embedder side; CORP remains a decision of the resource-providing server. If a resource returns CORP same-origin, a cross-origin page cannot embed that resource simply by switching COEP to credentialless. Similarly, credentialless does not turn a response restricted by CORP into a public resource. Distinguish between stripping credentials from a request and the resource provider permitting the embedder.

An HTML response should have only one valid COEP value. Do not send multiple tokens or duplicate COEP headers across both the application and reverse proxy; duplicate/malformed configurations can prevent the browser from applying the policy as expected.

## 3. Distinguishing COEP, CORP, and CORS

### 3.1 COEP Is the Embedder's Policy

COEP is sent in the response of the document embedding the resources:

~~~http
Cross-Origin-Embedder-Policy: require-corp
~~~

It tells the browser: "This document requires cross-origin no-cors resources to opt in via CORP, or to be loaded via valid CORS."

### 3.2 CORP Is the Resource Provider's Policy

CORP is sent in the response of the resource itself:

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

Three common values:

| CORP | Allows |
|---|---|
| same-origin | Requests from the same origin only |
| same-site | Requests from the same site per the browser's site rules |
| cross-origin | Requests from other origins can also embed the resource |

An origin includes scheme, host, and port. Site is based on the browser's concepts of registrable domain and schemeful site; thus two subdomains can be same-site yet cross-origin. CORP same-site is broader than same-origin.

CORP is the resource provider's opt-in for no-cors requests. It does not grant scripts permission to read the response and is not a CORS response header.

### 3.3 CORS Is a Response-Sharing Mechanism

A server can return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

If a CORS request is sent from the stated origin, the browser can let scripts read the response according to CORS rules.

For credentialed CORS requests, the server needs a specific origin and:

~~~http
Access-Control-Allow-Credentials: true
~~~

Do not use wildcard Access-Control-Allow-Origin: * together with credentials. The request mode and credentials mode must match the API.

### 3.4 Comparison Table

| Question | Mechanism |
|---|---|
| Does the embedder page require no-cors resources to opt in? | COEP |
| Which same-origin/same-site/cross-origin contexts does the resource provider allow to embed the resource? | CORP |
| Is JavaScript allowed to read the cross-origin response? | CORS |
| Are the top-level page and a window opened via popup separated into different browsing context groups? | COOP |
| Has the document met the conditions for cross-origin isolation? | crossOriginIsolated and COOP/COEP/Permissions Policy conditions |

Do not use CORP to replace CORS for an API from which JavaScript needs to read data. Do not use CORS to replace CORP for a resource loaded as no-cors under COEP require-corp.

## 4. Request Mode Determines Handling

### 4.1 no-cors Resources

Many HTML tags load resources in no-cors mode when no appropriate crossorigin attribute is present. For example, an image:

~~~html
<img src="https://images.example.net/banner.png" alt="Banner">
~~~

If the embedder page uses COEP require-corp, the cross-origin image response needs a permitting CORP. Otherwise, the browser blocks the image and logs a COEP violation.

### 4.2 Switching Images to CORS Mode

If the resource provider supports CORS, you can use:

~~~html
<img
  src="https://images.example.net/banner.png"
  crossorigin="anonymous"
  alt="Banner">
~~~

The crossorigin="anonymous" attribute instructs the browser to send the request in CORS mode with the credentials mode appropriate for anonymous requests. The image server must return ACAO allowing the page's origin, or wildcard when credentials are not used.

If credentials are required:

~~~html
<img
  src="https://images.example.net/private-banner.png"
  crossorigin="use-credentials"
  alt="Private banner">
~~~

The server must permit the specific origin and credentials; cookies also depend on SameSite, third-party cookie policies, and other browser conditions.

### 4.3 Fetch API

CORS request:

~~~js
const response = await fetch('https://api.example.net/data', {
  mode: 'cors',
  credentials: 'omit'
});

if (!response.ok) {
  throw new Error('Request failed: ' + response.status);
}

const data = await response.json();
~~~

A cors-mode request still requires the server to return proper CORS headers. COEP does not bypass CORS.

A no-cors-mode request usually returns an opaque response whose content JavaScript cannot read. Under COEP require-corp, cross-origin no-cors resources still need an appropriate CORP. Switching to no-cors is not a workaround to read an API.

### 4.4 Scripts, Stylesheets, and Fonts

Scripts can be switched to CORS mode using crossorigin:

~~~html
<script
  src="https://cdn.example.net/library.js"
  crossorigin="anonymous"></script>
~~~

The CDN server needs a corresponding ACAO. Without crossorigin, the script may be requested as no-cors, in which case COEP require-corp requires CORP.

Web fonts are typically loaded under CORS rules; inspect font responses and CDN configurations. Stylesheets and subresources referenced by CSS must also be inventoried. Do not check only the main CSS file and conclude that all dependencies have opted in.

## 5. Enabling Cross-Origin Isolation with COOP and COEP

### 5.1 Two Headers Working Together

For a document to achieve cross-origin isolation in the standard configuration, the HTML response needs:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

Or using COEP credentialless:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
~~~

In addition, Permissions Policy must not block the cross-origin-isolated feature. The default allowlist of this directive is self, but custom configurations can accidentally disable permission.

If the application explicitly configures Permissions Policy, it can explicitly declare permission for same-origin documents:

~~~http
Permissions-Policy: cross-origin-isolated=(self)
~~~

Do not set an empty allowlist for this feature on a document that needs SharedArrayBuffer. For iframes, delegate only when the architecture truly requires it and the browser supports that flow.

COOP separates the browsing context group from incompatible cross-origin windows, helping protect opener relationships. COEP requires embedded resources to opt in. Both address two distinct aspects of isolation.

### 5.2 Checking crossOriginIsolated

In JavaScript:

~~~js
console.log('crossOriginIsolated:', window.crossOriginIsolated);
~~~

In a worker:

~~~js
console.log('worker isolated:', self.crossOriginIsolated);
~~~

A value of true indicates the document or worker is in the cross-origin isolated state. If false, check:

- Is the COOP response header set to same-origin?
- Is COEP set to require-corp or credentialless?
- Is Permissions Policy blocking cross-origin-isolated?
- Are headers being overwritten, stripped, or duplicated by a proxy/CDN?
- Did the document under inspection actually receive those response headers?

### 5.3 SharedArrayBuffer

When cross-origin isolated and supported by the browser:

~~~js
if (window.crossOriginIsolated &&
    typeof SharedArrayBuffer !== 'undefined') {
  const shared = new SharedArrayBuffer(1024);
  const view = new Int32Array(shared);

  Atomics.store(view, 0, 42);
  console.log(Atomics.load(view, 0));
} else {
  console.log('SharedArrayBuffer is unavailable in this context.');
}
~~~

SharedArrayBuffer lets multiple agents such as windows and workers share a memory region. This is useful for parallel processing and certain high-performance applications. It also enables finer-grained timing side channels, which is why browsers require a cross-origin isolated environment before providing full functionality.

### 5.4 Other APIs

Cross-origin isolation is also associated with:

- Higher resolution of Performance.now() in browsers that apply timer clamping.
- Certain memory measurement APIs such as performance.measureUserAgentSpecificMemory() depending on browser support.
- Certain features using SharedArrayBuffer in WebAssembly or media-processing libraries.

Do not assume all APIs have identical browser support. Perform feature detection and provide a fallback when the document is not isolated.

### 5.5 COOP Can Change Popup Behavior

Cross-Origin-Opener-Policy: same-origin can separate a page from cross-origin windows opened with window.open(). The window.opener relationship may be severed and legacy popup flows may change.

Test thoroughly:

- OAuth/OIDC login popups.
- Payment provider popups.
- Support or dashboard windows opened from the application.
- Flows using postMessage between opener and popup.
- Callbacks needing opener access after navigation.

It may be necessary to redesign popup flows using redirects, server callbacks, or an authenticated message-exchange mechanism. Do not relax COOP just to fix one flow without evaluating the impact on cross-origin isolation.

## 6. Impact on Iframes, Workers, and Dependencies

### 6.1 Cross-Origin Iframes

COEP applies to embedded resources, including iframes and nested frames. When require-corp is enabled, cross-origin iframes can be blocked if the child response/loading flow fails to opt in appropriately. Some integrations require the child document to carry its own policy and require checking the entire frame chain.

Inventory:

- Initial iframe origin.
- Redirects to other origins.
- COEP/CORP headers of the child document.
- Subresources loaded by the iframe itself.
- Related sandbox, Permissions Policy, and CSP.
- Cookies/SSO required for the iframe.

You cannot simply add an allow attribute or CORS header to the parent page to resolve all iframe errors. Each policy layer has its own responsibility.

### 6.2 Workers and Service Workers

A worker script is a dependency that must be inspected alongside the application's headers and origins. Same-origin workers are usually simpler for compatibility; workers or imported scripts from another origin must satisfy fetch/CORS rules and corresponding policies.

With a cross-origin isolated document, workers can inspect self.crossOriginIsolated and use SharedArrayBuffer when permitted. If a worker is created from a blob URL or module import, check CSP worker-src, script sources, and browser support separately. COEP does not replace CSP.

### 6.3 CDNs and Third-Party SDKs

Common sources of failure when enabling COEP:

- CDN images and videos without CORP.
- Font CDNs missing proper CORS headers.
- Analytics scripts or tag managers loaded in no-cors mode.
- SDKs loading secondary scripts from other domains.
- Captchas, chat widgets, and payment iframes.
- Media/workers hosted by another provider.
- Public resources redirecting through an unexpected origin.

Ask providers to support CORP/CORS or adjust loading methods accordingly. If a resource is strictly public no-cors and needs no cookies, credentialless may be an option, though semantics and privacy must be verified.

## 7. Implementing CORP on the Resource Server

### 7.1 Same-Origin Only

For responses containing private data, you can set:

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

The browser will not allow that resource to be embedded by a cross-origin document in no-cors mode. This header is useful for resources that should only be used within their owning origin.

### 7.2 Same-Site

~~~http
Cross-Origin-Resource-Policy: same-site
~~~

Allows embedding from the same site per the browser's site rules. Two subdomains can be cross-origin yet same-site. Choose same-site when subdomains belong to the same trust boundary and need to share resources; do not use it merely because they share a domain string.

### 7.3 Public Cross-Origin Resources

~~~http
Cross-Origin-Resource-Policy: cross-origin
~~~

Allows the resource to be embedded cross-origin in applicable requests. Set this only for content the owner genuinely wants to make public for embedding, such as public assets from a CDN.

CORP cross-origin is not a CORS permission for JavaScript to read the response. If scripts need to read the content, the server must still configure CORS.

### 7.4 Choosing the Least-Privilege Value

| Resource | Potentially suitable policy |
|---|---|
| User's private avatar, used only inside the app | same-origin |
| Assets shared across same-site subdomains | same-site |
| Public logos/images on CDN for any website to embed | cross-origin |
| JSON API needing JavaScript read access | CORS for permitted origins; do not rely on CORP |

Do not set cross-origin across all domain responses just to fix one embedder page. Classify endpoints and data.

## 8. Report-Only and Monitoring COEP Violations

### 8.1 COEP Report-Only

Before actually blocking, you can send:

~~~http
Reporting-Endpoints: coep-endpoint="https://reports.example.net/coep"
Cross-Origin-Embedder-Policy-Report-Only: require-corp; report-to="coep-endpoint"
~~~

Report-Only lets the browser evaluate the policy and record violations without blocking resources solely due to the trial policy. It is useful for finding images, scripts, fonts, or iframes that have not yet opted in.

Do not confuse COEP Report-Only with the enforcement header Cross-Origin-Embedder-Policy. When ready, move the policy to the enforcement header and continue monitoring.

### 8.2 Report Data

COEP violation reports can provide:

- URL of the document where the violation occurred.
- URL of the blocked or evaluated resource.
- Destination/resource type such as image, script, or iframe.
- Violation type, such as CORP.
- Disposition as reporting or enforce per the report format.

Fields may be missing or truncated depending on the browser. The report endpoint must limit payload size, rate, and never render raw data via HTML sinks.

### 8.3 ReportingObserver

Some reports can be observed inside the page:

~~~js
if ('ReportingObserver' in window) {
  const observer = new ReportingObserver((reports) => {
    for (const report of reports) {
      console.log('Report type:', report.type);
      console.log('Report body:', report.body);
    }
  }, {
    types: ['coep'],
    buffered: true
  });

  observer.observe();
}
~~~

This is a diagnostic tool. Do not treat reports as sole proof of an attack or as an exhaustive list of every affected resource. Combine DevTools Network, Console, response headers, and application flow testing.

### 8.4 Do Not Automatically Allowlist Every Violation

A report for a third-party resource does not mean you should grant access to that domain. For each resource, ask:

1. Is it still used by the application?
2. Does the resource need cookies/credentials?
3. Can it be switched to CORS mode?
4. Can the provider add CORP?
5. Can the asset be hosted on your own origin?
6. Is there private data in the response?
7. Are there redirects or secondary scripts loaded from other origins?

Remove unnecessary dependencies before adding exceptions.

## 9. COEP Rollout Process

### 9.1 Inventory Requests Before Enabling

Collect requests from real browsers across flows:

- Login, logout, and MFA.
- Dashboards and content pages.
- Images, avatars, videos, fonts.
- Analytics, tag managers, and SDKs.
- Workers, service workers, and WebAssembly.
- Payment, captcha, chat, and SSO iframes.
- OAuth/OIDC or payment popups.
- Downloads/uploads and legacy routes.

Classify each request by origin, destination, mode (cors, no-cors, navigate), credentials, and opt-in headers.

### 9.2 Choosing require-corp vs. credentialless

Choose require-corp when resource providers can configure CORP or CORS and you want explicit opt-in.

Choose credentialless when you need to load certain cross-origin no-cors resources lacking CORP, provided those resources do not need cookies or credentials. Carefully inspect ignored Set-Cookie responses and requests that depend on login state.

Do not choose credentialless simply because it clears resource loading errors. A widget requiring cookies may stop working or lose its session.

### 9.3 Enable Report-Only

Deploy COEP Report-Only in staging or to a pilot user group. Monitor reports in target browsers and run full business flows. Triage each violation and work with resource providers to fix headers.

### 9.4 Enable COOP and COEP Enforcement

Deploy:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

Or replace require-corp with credentialless based on your evaluated choice. Check window.crossOriginIsolated on all critical HTML routes.

COOP can affect popups, so deploy and test simultaneously with login/partner flows.

### 9.5 Post-Release Monitoring

Monitor:

- Blocked images, fonts, scripts, and iframes.
- Console errors and COEP violations.
- Whether crossOriginIsolated is true.
- Whether SharedArrayBuffer/worker paths are functioning.
- Login popups, payments, SSO, and third-party widgets.
- Error rates by browser and version.
- New dependencies added after the policy was enabled.

Keep a rollback plan for headers and know clearly which routes already depend on cross-origin isolation before making changes.

## 10. Hands-On: Testing require-corp and credentialless with Node.js

The lab uses two distinct origins by port: the embedder page runs on localhost:3000, and the resource server runs on localhost:3001. Two origins on the same host with different ports are cross-origin. The lab generates demo images without using real cookies or real accounts.

### 10.1 Create coep-lab.mjs

~~~js
import { createServer } from 'node:http';

const mode = process.env.COEP_MODE || 'require-corp';
if (!['require-corp', 'credentialless'].includes(mode)) {
  throw new Error('COEP_MODE must be require-corp or credentialless');
}

const png = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jXioAAAAASUVORK5CYII=',
  'base64'
);

const page = [
  '<!doctype html>',
  '<html lang="en">',
  '<head><meta charset="utf-8"><title>COEP lab</title></head>',
  '<body>',
  '<h1>COEP mode: ' + mode + '</h1>',
  '<p id="isolation"></p>',
  '<h2>no-cors image without CORP</h2>',
  '<img src="http://localhost:3001/no-corp.png" alt="No CORP">',
  '<h2>no-cors image with CORP cross-origin</h2>',
  '<img src="http://localhost:3001/corp.png" alt="CORP opt-in">',
  '<h2>CORS image with ACAO</h2>',
  '<img src="http://localhost:3001/cors.png" crossorigin="anonymous" alt="CORS opt-in">',
  '<script>',
  'document.querySelector("#isolation").textContent =',
  '  "crossOriginIsolated: " + window.crossOriginIsolated;',
  'if (window.crossOriginIsolated && typeof SharedArrayBuffer !== "undefined") {',
  '  const shared = new SharedArrayBuffer(16);',
  '  const view = new Int32Array(shared);',
  '  Atomics.store(view, 0, 42);',
  '  document.querySelector("#isolation").textContent +=',
  '    " | SharedArrayBuffer OK: " + Atomics.load(view, 0);',
  '}',
  '</script>',
  '</body></html>'
].join('\n');

const parent = createServer((req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Cross-Origin-Opener-Policy': 'same-origin',
    'Cross-Origin-Embedder-Policy': mode
  });
  res.end(page);
});

const resources = createServer((req, res) => {
  if (!req.url?.endsWith('.png')) {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.setHeader('Content-Type', 'image/png');
  res.setHeader('Cache-Control', 'no-store');

  if (req.url === '/corp.png') {
    res.setHeader('Cross-Origin-Resource-Policy', 'cross-origin');
  }

  if (req.url === '/cors.png') {
    res.setHeader('Access-Control-Allow-Origin', '*');
  }

  res.writeHead(200);
  res.end(png);
});

parent.listen(3000, 'localhost', () => {
  console.log('Embedder: http://localhost:3000');
  console.log('COEP mode:', mode);
});

resources.listen(3001, 'localhost', () => {
  console.log('Resources: http://localhost:3001');
});
~~~

### 10.2 Running with require-corp

~~~bash
node coep-lab.mjs
~~~

Open http://localhost:3000 and inspect DevTools Console/Network:

- Image /no-corp.png is requested as no-cors and has no CORP, so COEP blocks it.
- Image /corp.png has Cross-Origin-Resource-Policy: cross-origin, so embedding is permitted.
- Image /cors.png uses crossorigin="anonymous" and the server returns Access-Control-Allow-Origin: *, so the CORS request is valid.
- The page displays crossOriginIsolated: true in supporting browsers if no other policy blocks it.

### 10.3 Running with credentialless

Stop the server, then run:

~~~bash
COEP_MODE=credentialless node coep-lab.mjs
~~~

On PowerShell:

~~~powershell
$env:COEP_MODE = "credentialless"
node coep-lab.mjs
~~~

When using credentialless:

- Image /no-corp.png can load even without CORP because the no-cors request does not send credentials.
- Image /corp.png is still allowed via CORP.
- Image /cors.png still requires valid CORS.
- crossOriginIsolated can be true when COOP/COEP and other conditions are satisfied.

### 10.4 Inspecting Headers and Experimenting

In Network, select the document response on port 3000 and verify:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

or:

~~~http
Cross-Origin-Embedder-Policy: credentialless
~~~

Select each image on port 3001 to inspect its response headers. Use Console to observe the COEP violation for the image without CORP in require-corp mode.

This lab does not test cookie stripping with user data. Credentialless behavior is illustrated through allowing no-cors resources without CORP; in a real application, verify that requests do not send cookies and response cookies are ignored by the browser.

After the lab, stop both servers.

## 11. Troubleshooting COEP Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cross-origin image disappears after enabling require-corp | no-cors request and response missing CORP | Ask resource provider to add CORP or use CORS if supported |
| CDN script blocked | no-cors script lacks appropriate CORP | Use crossorigin with valid CORS or ask CDN to configure CORP |
| Font fails to load | Font server missing CORS headers or improper request mode | Check font response and ACAO |
| CORS fetch fails | Server does not permit origin or credentials mode | Fix CORS; COEP does not replace CORS |
| Credentialless causes widget to lose login | no-cors request sends no cookies and response cookies are ignored | Choose require-corp/CORS or design resource without credential dependency |
| Third-party iframe fails to display | Child document/redirect or subresources do not satisfy policy | Inspect the entire frame chain and headers of each response |
| crossOriginIsolated is false | Missing COOP/COEP, stripped policy, or Permissions Policy block | Inspect document response and cross-origin-isolated |
| SharedArrayBuffer missing/unusable | Document not isolated or browser unsupported | Check crossOriginIsolated, feature detection, and browser |
| OAuth popup separated from opener | COOP same-origin alters browsing context group | Redesign callback/message flow and test SSO |
| Resource has CORP but is still blocked | CORP value does not permit embedder or request differs from expected origin | Compare actual origin/site with CORP value |
| Report-Only logs violations but page still loads | Expected behavior of Report-Only | Fix dependencies, then switch to enforcement |
| Some routes isolated, others not | Headers applied inconsistently or routes receive different responses | Inspect all HTML responses and proxy/CDN configurations |

## 12. Self-Check Questions

**Question 1.** Which type of cross-origin request does COEP primarily control?

**Answer:** COEP primarily controls cross-origin resources loaded in no-cors mode. cors requests must still pass CORS.

**Question 2.** What does require-corp require from cross-origin no-cors resources?

**Answer:** The response must have a CORP permitting the embedder, such as same-site or cross-origin depending on relationship and need; otherwise, the browser blocks the resource.

**Question 3.** What does credentialless change?

**Answer:** Allows cross-origin no-cors resources without CORP, while stripping cookies/credentials from the request and ignoring cookies in the response.

**Question 4.** How does CORP differ from CORS?

**Answer:** CORP is the resource provider's opt-in for embedding in no-cors; CORS controls whether JavaScript is allowed to read cross-origin responses.

**Question 5.** Is Cross-Origin-Resource-Policy: same-site synonymous with same-origin?

**Answer:** No. Subdomains can be cross-origin yet same-site; same-site is broader than same-origin.

**Question 6.** Does COEP require-corp block a valid CORS request?

**Answer:** No. CORS requests are evaluated under CORS; the server must still permit the origin and credentials mode if needed.

**Question 7.** Which headers are typically needed to enable cross-origin isolation?

**Answer:** Cross-Origin-Opener-Policy: same-origin and Cross-Origin-Embedder-Policy: require-corp or credentialless; Permissions Policy must also not block cross-origin-isolated.

**Question 8.** How do you check whether a document is isolated?

**Answer:** Check window.crossOriginIsolated in the document or self.crossOriginIsolated in a worker.

**Question 9.** Why can COOP break OAuth popups?

**Answer:** COOP same-origin can separate browsing context groups and sever opener relationships with cross-origin popups; callback and postMessage flows must be re-tested.

**Question 10.** Should credentialless be used for an API needing login cookies?

**Answer:** No, if the request is cross-origin no-cors and depends on cookies. Credentialless strips cookies; design an appropriate CORS/credential flow or use resources that do not need credentials.

## 13. COEP Deployment Checklist

Before enabling enforcement, check:

1. **Resource inventory:** have images, scripts, stylesheets, fonts, media, workers, iframes, and SDKs been inventoried?
2. **Request mode:** identify which resources are no-cors, which are CORS, and which are navigate.
3. **CORP:** have resource providers returned same-origin, same-site, or cross-origin with the proper scope?
4. **CORS:** do APIs/scripts/fonts/images requiring CORS have appropriate ACAO and credentials policies?
5. **Policy choice:** choose require-corp when explicit opt-in is needed; choose credentialless only when no-cors resources do not need cookies/credentials.
6. **COOP:** evaluate same-origin and its impact on popups, OAuth, payments, openers, and postMessage.
7. **Permissions Policy:** do not block cross-origin-isolated on documents needing the feature.
8. **Iframes:** check origins, redirects, nested frames, sandbox, and child document policies.
9. **Workers:** check worker scripts, imports, blob URLs, and CSP worker-src.
10. **Report-Only:** collect violations on real flows before enforcement.
11. **Cross-origin isolation:** verify crossOriginIsolated in documents and workers; feature-detect SharedArrayBuffer.
12. **Deployment:** inspect response headers on all HTML routes and through CDNs/reverse proxies.
13. **Fallback:** prepare a code path without SharedArrayBuffer or with more restricted APIs when the browser is not isolated.
14. **Maintenance:** review new dependencies, CORP/CORS, and popup flows after each integration.

**Key takeaway:** COEP determines whether a document accepts cross-origin no-cors resources. require-corp requires resources to opt in with CORP; credentialless allows no-cors resources without CORP while stripping credentials. CORS requests still require CORS. When combining COEP with COOP same-origin, check crossOriginIsolated to confirm the document has genuinely achieved cross-origin isolation.

## References

- [MDN — Cross-Origin-Embedder-Policy (COEP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy)
- [MDN — Cross-Origin-Resource-Policy (CORP)](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CORP)
- [MDN — Cross-Origin-Opener-Policy (COOP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated)
- [MDN — COEP Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy-Report-Only)
- [W3C — Cross-Origin-Embedder-Policy](https://html.spec.whatwg.org/multipage/origin.html#cross-origin-embedder-policy)
- [WHATWG HTML — Cross-origin isolation](https://html.spec.whatwg.org/multipage/webappapis.html#cross-origin-isolated-capability)
