# Checking Isolation: Verifying a Page's Cross-Origin Isolated State

Cross-origin isolation is a security state of a browsing context in which the browser enforces stricter limits on relationships between windows and cross-origin resources. When properly configured, an application can use certain timing- or shared-memory-sensitive capabilities, notably **SharedArrayBuffer** and higher-precision performance measurements. This state is not determined by a single header alone: security conditions, document policies, subresources, iframes, workers, and actual browser behavior must all be checked.

The most direct check in JavaScript is **window.crossOriginIsolated**. A value of **true** indicates the current environment is in the cross-origin isolated state according to the browser. A value of **false** indicates conditions have not been met or the environment does not support it. Reading this value is the final confirmation step, while finding root causes requires inspecting response headers such as COOP, COEP, CORP, and CORS in Network/Console.

This lesson belongs to the **Cross-origin isolation** chapter, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications; understanding Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Check isolation status using **crossOriginIsolated**.
2. Explain the roles of COOP and COEP in establishing a cross-origin isolated browsing context.
3. Distinguish **Cross-Origin-Resource-Policy** from CORS and understand when each mechanism is used.
4. Identify resources, iframes, or workers that break isolation conditions.
5. Check conditions for using **SharedArrayBuffer** and **Atomics**.
6. Use DevTools to locate missing or incompatible response headers.
7. Deploy COOP/COEP in phases and test impacts on popups, embeds, and third-party dependencies.
8. Distinguish isolation status from authentication, authorization, and the Same-Origin Policy.

## 2. What Is Cross-Origin Isolation?

Browsers have multiple mechanisms protecting boundaries between origins. Cross-origin isolation adds an isolation tier for a browsing context, signaling to the browser that the document has actively applied the policies necessary to restrict interactions with cross-origin resources and windows.

At the application level, this state is typically sought when needing to:

- Use **SharedArrayBuffer** to share memory regions between the main thread and workers.
- Use **Atomics** to synchronize access to shared memory.
- Use higher-resolution time measurements in supporting browsers.
- Run high-performance compute workloads, such as media processing, simulations, or multithreaded WebAssembly libraries.

Cross-origin isolation does **not** mean:

- The page is permitted to read the DOM of every other origin.
- CORS is automatically enabled for APIs.
- All cross-origin resources become trustworthy.
- The user is logged in or authorized to perform an action.
- The application is exempt from checking XSS, CSRF, or clickjacking.

SOP and CORS continue to operate under their own rules. Isolation is an additional condition governing how the browser organizes browsing contexts and accepts embedded resources.

## 3. Checking Status with crossOriginIsolated

In the page's Console or in JavaScript:

```js
console.log(window.crossOriginIsolated);
```

In a worker, you can check:

```js
console.log(self.crossOriginIsolated);
```

The value is a boolean:

| Value | Meaning |
| --- | --- |
| true | Current context is confirmed by the browser to be cross-origin isolated. |
| false | Context has not met the conditions or the current browser/environment does not provide this state. |

This runtime signal is more reliable than merely seeing headers in server configs. A header might be stripped by a reverse proxy, overwritten, applied only to certain routes, or invalidated by a subresource.

### Checking Additional Isolation-Dependent APIs

Example:

```js
const isolationReport = {
  crossOriginIsolated: window.crossOriginIsolated,
  sharedArrayBufferAvailable:
    typeof SharedArrayBuffer !== 'undefined',
  atomicsAvailable:
    typeof Atomics !== 'undefined'
};

console.table(isolationReport);
```

`SharedArrayBuffer` may be unavailable even when other APIs exist, depending on browser and environment. Therefore, check both the isolation state and the exact APIs your feature requires.

Do not use `typeof SharedArrayBuffer` alone as a conclusion about the entire configuration. Some environments may hide the constructor or restrict APIs for compatibility and platform policy reasons.

## 4. Conditions Typically Needed for Cross-Origin Isolation

In modern browsers supporting this mechanism, a standard web page typically needs to be served in a secure context with the policies:

- **Cross-Origin-Opener-Policy: same-origin**
- **Cross-Origin-Embedder-Policy: require-corp** or **credentialless**

Example:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

After configuring, verify with `crossOriginIsolated`. Having both headers in a config file does not prove the actual response or all dependencies satisfy the requirements.

### Secure Context

Production applications should use HTTPS. `localhost` is typically considered potentially trustworthy for local development, though other hosts and webview environments may have their own rules. Check `isSecureContext`:

```js
console.log(window.isSecureContext);
```

If the page is not in a secure context, related capabilities may not be provided even if headers are present.

### COOP and COEP Address Two Different Parts

| Header | Role |
| --- | --- |
| COOP | Controls whether the document shares a browsing context group and `window.opener` relationship with cross-origin windows. |
| COEP | Requires the document to use embedded cross-origin resources only when they satisfy CORS/CORP or an allowed mechanism. |
| CORP | Declared by the resource response to specify who may embed/load the resource in applicable no-CORS requests. |
| CORS | Allows another origin to make requests and read responses according to server policy. |

COOP and COEP usually must work together. Setting only COOP does not automatically make all subresources compatible; setting only COEP does not replace the COOP condition for standard isolation status.

## 5. COOP: Cross-Origin-Opener-Policy

COOP controls the relationship between a document and browsing contexts opened from it or that opened it. This policy can place pages into different browsing context groups, restricting interaction via `window.opener` across groups.

### same-origin

```http
Cross-Origin-Opener-Policy: same-origin
```

This is the choice commonly used to achieve cross-origin isolation. The document retains opener relationships only under same-origin conditions per COOP rules. When opening or being opened by a cross-origin page, the browser can separate browsing context groups and sever opener relationships that legacy applications rely on.

### same-origin-allow-popups

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

This policy retains certain relationships with popups that have default/non-splitting COOP in ways `same-origin` does not. It can be helpful for OAuth or payment flows using popups, but **is not an equivalent alternative for achieving cross-origin isolation** in standard configurations.

### unsafe-none

```http
Cross-Origin-Opener-Policy: unsafe-none
```

This is the default behavior in many situations when no stronger COOP policy is present. It permits broader browsing context relationships. Do not use `unsafe-none` when the goal is isolation.

### Impact on Popups and OAuth

When COOP separates browsing context groups, an application may observe:

- `window.opener` in the popup or opening page may become `null`.
- `popup.closed` checks and opener-based communication may change depending on browser implementation.
- OAuth/payment callbacks relying on popups and openers may need to move to redirects or `postMessage` with a specific origin.
- Payment flows, federated logins, and third-party integrations require end-to-end testing.

Do not lower COOP just to fix a popup without assessing the risk. Adjust the integration flow and pick a policy matching security requirements.

## 6. COEP: Cross-Origin-Embedder-Policy

COEP controls how a document loads or embeds cross-origin resources. With `require-corp`, cross-origin resources loaded as no-CORS need an appropriate CORP; if requested via CORS, the server must return valid CORS headers.

### require-corp

```http
Cross-Origin-Embedder-Policy: require-corp
```

This is the strict mode. A cross-origin resource embedded via a no-CORS request must explicitly opt in through an appropriate `Cross-Origin-Resource-Policy`. For resources needing to be read via CORS, the server must provide `Access-Control-Allow-Origin` and necessary headers matching the request.

If a third-party image, font, script, stylesheet, media asset, or iframe fails to meet the policy, the browser can block it. Therefore, COEP must be tested across all application resources.

### credentialless

```http
Cross-Origin-Embedder-Policy: credentialless
```

This mode allows certain cross-origin no-CORS requests to load without sending credentials, while not requiring the response to include CORP in those cases under the credentialless model. It can aid compatibility with certain public resources that lack CORP.

Credentialless does not mean every request drops cookies or every resource is permitted. CORS requests, credentialed resources, and other embedding types remain subject to their respective rules. Test actual behavior with your product's resources and target browsers.

### COEP Is Not CORS

COEP does not automatically grant JavaScript permission to read cross-origin responses. If JavaScript uses `fetch()` against a cross-origin API, the API server still needs proper CORS configuration. Conversely, valid CORS does not automatically guarantee a no-CORS resource can be embedded under COEP `require-corp`.

## 7. CORP: Cross-Origin-Resource-Policy

CORP is a response header sent by the **resource-providing server** to declare which sites/origins may embed that resource in applicable no-CORS requests.

Example:

```http
Cross-Origin-Resource-Policy: same-origin
```

Common values:

| Value | Meaning |
| --- | --- |
| same-origin | Allows requests only from the same origin per CORP rules. |
| same-site | Allows from the same site, even if origins differ. |
| cross-origin | Allows other origins to use the resource in CORP-applicable contexts. |

### Choosing CORP by Resource Purpose

- Internal images used only within the same origin can set `same-origin`.
- Public images used across multiple subdomains on the same site may need `same-site`.
- Public fonts, images, or scripts embedded across multiple sites may need `cross-origin`, or CORS if the request type requires it.

Do not mechanically set `same-origin` on every CDN resource if legitimate apps need to embed them. Conversely, do not set `cross-origin` on private resources just to make COEP errors go away.

CORP does not replace authentication. A resource permitted for cross-origin embedding may still require application-layer authentication if it contains private data.

## 8. How Do CORS and CORP Differ?

Both mechanisms often appear together yet solve different problems:

| Characteristic | CORS | CORP |
| --- | --- | --- |
| Where declared | Resource server response | Resource server response |
| Purpose | Allows cross-origin JavaScript to read responses under CORS | Controls embedding/loading of resources in applicable no-CORS requests |
| Typical header | Access-Control-Allow-Origin | Cross-Origin-Resource-Policy |
| Scope | Fetch/XHR and other CORS requests | Resource embedding under CORP, especially no-CORS |
| Outcome | Response can be exposed to scripts if CORS conditions pass | Browser permits or blocks resource usage per CORP policy |

Example API returning:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

to allow a specific origin to read the response via CORS. A public image returning:

```http
Cross-Origin-Resource-Policy: cross-origin
```

can permit embedding in certain no-CORS requests from another site. Do not substitute one header for the other.

### CORS Credentialed Requests

If fetch uses credentials, the server generally must return a specific origin rather than a wildcard and permit credentials:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

COEP does not fix a misconfigured CORS setup. If a response lacks headers or the origin mismatches, JavaScript still cannot read the response.

## 9. Subresources Can Cause Isolation to Fail

A page may return proper COOP/COEP yet still fail to achieve isolation because an incompatible dependency or child response interferes.

Places to inspect:

- Images, fonts, scripts, stylesheets, and media from CDNs.
- `fetch()`/XHR calls to cross-origin APIs.
- Iframes, video players, widgets, maps, and payment gateways.
- Worker scripts, module workers, and resources imported by workers.
- Popups or OAuth login windows.
- Service workers and routes served from cache.
- Redirects across multiple hosts or proxies altering headers.

### Cross-Origin Iframes

The parent page's COEP can prevent cross-origin iframes from loading if the child document/response does not satisfy embedding requirements. An iframe may also need its own COEP policy if it must operate as a cross-origin isolated context. Do not assume that because the parent is isolated, every child iframe is automatically isolated.

For third-party iframes, verify whether the provider supports COEP/CORP and their recommended integration method. If provider headers cannot be changed, consider removing that iframe from pages requiring isolation, using a dedicated integration page, or choosing another architecture.

### Workers

Worker scripts must be loaded from valid sources per worker rules and CSP. If using a worker to share `SharedArrayBuffer`, check `crossOriginIsolated` in both the worker and the document. Module workers can load additional modules/resources; inspect all dependencies, not just the entry file.

## 10. Practical Inspection with DevTools

When `crossOriginIsolated` returns `false`, check in order:

1. **Security context:** is the page on HTTPS or a trustworthy local environment?
2. **Main document response:** do COOP and COEP actually appear in the Network response?
3. **Redirects:** do redirect responses/destinations strip or alter headers?
4. **Subresources:** are cross-origin no-CORS resources being blocked by COEP?
5. **Iframes:** is an iframe failing embedding requirements or altering context structure?
6. **Workers:** did the worker load successfully and receive the proper environment/policy?
7. **Runtime:** do `window.crossOriginIsolated` and `self.crossOriginIsolated` return `true` in the contexts where needed?

### Network

Open DevTools → Network, enable Preserve log if redirects occur, reload the page, and select the **document** request. Check Response Headers:

- Cross-Origin-Opener-Policy
- Cross-Origin-Embedder-Policy

Then filter by Img, JS, CSS, Font, Media, Fetch/XHR, and Doc. For blocked resources, inspect the request URL, initiator, status, and Console message. Select the resource response to inspect `Cross-Origin-Resource-Policy` or `Access-Control-Allow-Origin`.

### Console

Console usually logs the reason a resource was denied embedding under COEP or why CORS failed. Read the exact message and URL; do not blindly add a `crossorigin` attribute or widen CORS by guessing.

### Application/Issues

Depending on the DevTools version, the Issues or Application tab may show warnings related to COEP/COOP, cookies, and resources. These are supplemental signals; response headers and runtime behavior remain the primary evidence.

## 11. Hands-On: Setting Up and Testing Isolation on localhost

Practice on a local server controlled by you. Use dummy resources and do not modify headers of external websites.

### 11.1. Creating the Check Page

Create a `/isolation-check.html` page:

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Cross-origin isolation check</title>
<h1>Isolation check</h1>
<pre id="result"></pre>
<script src="/isolation-check.js"></script>
</html>
```

In `/isolation-check.js`:

```js
const report = {
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated,
  sharedArrayBuffer: typeof SharedArrayBuffer !== 'undefined',
  atomics: typeof Atomics !== 'undefined'
};

document.querySelector('#result').textContent =
  JSON.stringify(report, null, 2);
console.table(report);
```

### 11.2. Serving the Response Headers

On the HTML page response, configure:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Reload the page and observe `crossOriginIsolated`. If still `false`, inspect Network and Console before altering policies.

### 11.3. Testing a Cross-Origin no-CORS Resource

Use a test image from a second local origin you manage. With COEP `require-corp`, the image response may need:

```http
Cross-Origin-Resource-Policy: cross-origin
```

or be loaded via CORS with a valid CORS response and matching request attribute. Reload the page and observe whether the image displays or is blocked.

### 11.4. Testing CORS for fetch

From the main page, call an API on the second local origin:

```js
fetch('http://localhost:5174/api/demo', {
  mode: 'cors'
})
  .then((response) => response.json())
  .then((data) => console.log(data))
  .catch((error) => console.error(error));
```

On the API server, return `Access-Control-Allow-Origin` matching the page's origin. If CORS is misconfigured, the request may appear in Network, yet JavaScript cannot read the response. CORP `cross-origin` does not replace the CORS header for this CORS fetch case.

### 11.5. Testing a Third-Party Iframe

Embed a test iframe from another origin you manage. Observe under COEP `require-corp`, then adjust the iframe's response according to the required policy. Inspect the iframe's document response and the iframe's own subresources; modifying headers solely on the parent page does not ensure the iframe works.

### 11.6. Checking SharedArrayBuffer

When `crossOriginIsolated` is `true` and supported by the browser:

```js
const buffer = new SharedArrayBuffer(16);
const view = new Int32Array(buffer);

Atomics.store(view, 0, 42);
console.log(Atomics.load(view, 0)); // 42
```

If the constructor is unavailable, re-check secure context, COOP, COEP, browser support, and actual responses. Do not treat a result in one browser as a guarantee across all webviews.

### 11.7. Testing COEP credentialless

In a dedicated test environment, change:

```http
Cross-Origin-Embedder-Policy: require-corp
```

to:

```http
Cross-Origin-Embedder-Policy: credentialless
```

Compare how public cross-origin no-CORS resources load in both modes. Observe request cookies/credentials in Network and verify behavior on target browsers. Do not infer that `credentialless` strips credentials for all request types.

### 11.8. Evidence to Record

| Evidence | What to confirm |
| --- | --- |
| Main document response | COOP and COEP are sent properly by the server. |
| Runtime report | `isSecureContext` and `crossOriginIsolated` have expected values. |
| Subresource responses | CORP or CORS matches request type. |
| Console/Network | Blocked resources have identifiable causes and initiators. |
| Iframes/workers | Child contexts load and have required isolation state. |
| SharedArrayBuffer | API works in needed contexts where supported by browser. |
| Popup flows | OAuth/payment flows still work after COOP is enabled. |

## 12. Rollout in Real-World Applications

Do not enable COEP `require-corp` across all of production without inventorying dependencies. An image, font, or iframe lacking compatible headers can disappear after deployment.

Suggested deployment workflow:

1. Inventory cross-origin subresources, iframes, workers, popups, and APIs.
2. Determine which resources need CORS, which can use CORP, and which should not be embedded.
3. Check whether CDN/widget providers support the necessary headers.
4. Use report-only mode if supported by browsers and infrastructure to observe violations prior to enforcement.
5. Deploy to staging and test login, payment, popup, media, and worker flows.
6. Enable COOP/COEP on the route group needing isolation, not necessarily the entire site.
7. Verify `crossOriginIsolated` at runtime on target browsers.
8. Monitor post-deploy errors and maintain a clear header rollback plan.

### Report-Only

Appropriate COOP/COEP reporting headers supported by browsers and infrastructure can be used to collect violations prior to enforcement. Example header names include `Cross-Origin-Opener-Policy-Report-Only` and `Cross-Origin-Embedder-Policy-Report-Only`. Support and Reporting API mechanisms vary by browser; check current implementation documentation before relying on them.

Report-Only helps observe, yet does not create a cross-origin isolated context. Actual policy enforcement must be enabled and `crossOriginIsolated` verified.

### Choosing Separate Routes and Hosts When Needed

If only a single computation tool needs `SharedArrayBuffer`, consider deploying it on a separate route or subdomain with COOP/COEP. This can reduce impact on popup flows, payment integrations, and third-party content across the rest of the site.

However, splitting into a subdomain creates a new origin boundary. Cookies, authentication, CORS, `postMessage`, and data access between the main application and that tool must be redesigned accordingly.

## 13. Common Mistakes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| crossOriginIsolated is false | Missing COOP/COEP, insecure context, or browser unsupported | Inspect runtime and main document response. |
| Header in config but missing in Network | Reverse proxy/CDN/redirect strips or overwrites headers | Inspect final response delivered to browser. |
| Cross-origin images/fonts blocked | COEP require-corp but resource lacks appropriate CORP/CORS | Check request mode, response headers, and Console. |
| fetch API cannot read response | CORS does not permit current origin to read response | Check ACAO, credentials, and preflight. |
| Iframe disappears after deploy | Child document or subresources fail COEP | Inspect iframe response and internal dependencies. |
| OAuth popup stops working | COOP alters browsing context group/opener relationship | Test popup flows and design alternative callbacks. |
| SharedArrayBuffer unavailable | Isolation not achieved, browser unsupported, or API restricted | Check `crossOriginIsolated`, secure context, and runtime API. |
| Only one worker is not isolated | Worker or worker creation/resources fail requirements | Inspect worker script, response, and `self.crossOriginIsolated`. |

### Do Not Fix Errors by Opening All Resources

When COEP blocks a resource, do not drop the entire policy or automatically add `cross-origin` to every server. Determine whether the resource is necessary, who owns it, and whether the data is public. For private resources, choose proper authentication and CORS; for unnecessary resources, remove them from isolated pages.

## 14. Isolation Verification Checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Secure context | Does the page have `isSecureContext === true`? | HTTPS or trustworthy development environment. |
| COOP | Does the main document have appropriate COOP? | `same-origin` when standard isolation is the goal. |
| COEP | Does the main document have appropriate COEP? | `require-corp` or `credentialless` per browser and requirements. |
| Runtime | Is `crossOriginIsolated` true in needed contexts? | Confirmed directly in document/worker. |
| CORP | Do cross-origin no-CORS resources have appropriate CORP? | Permits only intended sites/origins for embedding. |
| CORS | Do cross-origin fetch/APIs have correct CORS? | Specific origins, credentials, and preflight configured properly. |
| Iframes | Are iframe documents and subresources compatible with COEP? | Entire frame tree inspected. |
| Workers | Do worker scripts and module imports load successfully? | Runtime verified inside workers. |
| Popups | Do OAuth/payments depend on opener? | Tested alternative flow in place. |
| Shared memory | Is `SharedArrayBuffer` truly needed? | Enabled only with a valid use case and synchronized properly via `Atomics`. |
| Compatibility | Do target browsers/webviews support it? | Fallbacks and engine-specific testing in place. |
| Monitoring | Are COOP/COEP violations monitored? | Reporting, triage, and owners assigned. |

## 15. Self-Check Questions

1. What does `crossOriginIsolated` indicate, and why must it be checked at runtime rather than relying solely on server config inspection?
2. Which two parts of cross-origin isolation do COOP and COEP handle?
3. Why is `Cross-Origin-Opener-Policy: same-origin-allow-popups` not an equivalent alternative to `same-origin` for isolation?
4. What does COEP `require-corp` require from cross-origin no-CORS resources?
5. How does COEP `credentialless` differ from `require-corp`, and why does it not mean all requests drop credentials?
6. In what purpose and request types do CORP and CORS differ?
7. Why does valid CORS for `fetch` not automatically guarantee a no-CORS image can be embedded under COEP?
8. Which dependencies commonly cause isolation to fail?
9. Why can COOP affect OAuth and payment popups?
10. How do you use Network, Console, and `crossOriginIsolated` to diagnose why a context is not isolated?

**Completion criteria:** learners can verify cross-origin isolation status at runtime, explain and inspect COOP/COEP/CORP/CORS, locate failing resources or frames/workers, confirm `SharedArrayBuffer` availability where supported, and deploy policies in phases while controlling impact on popups and third-party dependencies.
