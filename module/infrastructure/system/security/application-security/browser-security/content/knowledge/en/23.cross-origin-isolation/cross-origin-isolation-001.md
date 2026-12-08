# Cross-Origin Isolation Policy

> **Chapter:** Cross-origin isolation  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

A web page can load scripts, images, fonts, iframes, and workers from many origins. Browsers use the Same-Origin Policy (SOP), CORS, and other mechanisms to restrict data reading between those origins. However, powerful features such as `SharedArrayBuffer` and high-resolution timers can increase side-channel exploitation capabilities if a page is compromised.

**Cross-origin isolation** is a security state that a browser grants only when a document satisfies the relevant isolation policies. A common deployment model combines `Cross-Origin-Opener-Policy` (COOP) with `Cross-Origin-Embedder-Policy` (COEP), while also requiring a secure context and appropriate permission conditions. When successfully enabled, JavaScript can inspect `crossOriginIsolated`; certain APIs such as `SharedArrayBuffer` are only available under this condition in modern browsers.

Cross-origin isolation does not eliminate SOP and does not allow a page to read arbitrary cross-origin data. It changes how the browser isolates browsing contexts and controls embedded cross-origin resources. To deploy it properly, you must understand the distinct roles of COOP, COEP, Cross-Origin Resource Policy (CORP), and CORS.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain cross-origin isolation and the risks it helps mitigate.
2. Distinguish between SOP, site isolation, and cross-origin isolation.
3. Describe the role of COOP and its impact on `window.opener`/popups.
4. Describe the role of COEP `require-corp` and `credentialless`.
5. Distinguish CORP from CORS and determine when resources need to opt in.
6. Configure response headers to enable cross-origin isolation.
7. Check `crossOriginIsolated` and the availability of `SharedArrayBuffer`.
8. Handle CDN resources, fonts, images, iframes, and workers when COEP is enabled.
9. Deploy Report-Only, diagnose violations, and roll out in phases.

## 2. What Problem Does Cross-Origin Isolation Solve?

Browsers must allow pages to load resources from elsewhere for the web to work: CDNs, font providers, APIs, videos, widgets, and third-party libraries. At the same time, browsers need to prevent one origin from reading private data belonging to another origin. SOP and CORS address part of this boundary.

Certain side-channel attacks can infer data through timing, cache state, CPU behavior, or shared-memory APIs, even when an attacker cannot directly read the cross-origin DOM. Techniques such as Spectre demonstrated that sharing a process or hardware resources can weaken isolation assumptions at the JavaScript layer.

Cross-origin isolation requires the browser to establish stricter boundaries between a top-level document and related contexts, while requiring embedded cross-origin resources to explicitly signal permission. This allows the browser to grant certain side-channel-sensitive capabilities in a more strongly isolated environment.

Cross-origin isolation is a mitigation measure. It does not eliminate all side channels, does not protect against XSS within the same origin, does not replace server-side authorization, and does not guarantee that all cross-origin data cannot be inferred.

## 3. Distinguishing Related Concepts

| Mechanism | Primary boundary / function | What it does not do |
| --- | --- | --- |
| Same-Origin Policy (SOP) | Restricts script access to DOM and data across origins | Does not prevent all cross-origin requests or resource loads |
| CORS | Allows servers to declare which origins can read cross-origin responses | Is not a process isolation mechanism or clickjacking defense |
| Site isolation | How browsers implement process isolation between sites | Is not a web platform state an application turns on with a single header |
| COOP | Isolates a top-level browsing context from certain cross-origin contexts and opener relationships | Does not control loading of cross-origin images/fonts/scripts |
| COEP | Requires embedded cross-origin resources to opt in via CORP/CORS or a credentialless policy | Does not grant JavaScript permission to read cross-origin responses |
| CORP | Resource server declares who may load a resource in certain no-CORS contexts | Does not grant response read access like CORS |
| Cross-origin isolation | Combined policy state that unlocks certain sensitive APIs/capabilities | Does not replace SOP, CORS, or authorization |

## 4. Two Pillars: COOP and COEP

The commonly used pattern to enable cross-origin isolation for a top-level page is:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

These two headers address two different directions:

- **COOP** controls the relationship between a top-level document and other browsing contexts, especially windows opened with `window.open` and `window.opener`.
- **COEP** controls cross-origin resources embedded by the document, requiring resources to opt in via CORP or CORS depending on the request mode; another option is `credentialless`.

Having only one of the two headers is usually not sufficient to achieve the cross-origin isolated state. The headers must be sent on the actual document response; declaring them in an HTML meta tag cannot replace response headers for these mechanisms.

## 5. COOP — Cross-Origin-Opener-Policy

COOP controls whether a top-level document shares a browsing context group with windows of another origin. A browsing context group is a group of windows that can maintain opener relationships and certain interactions with one another.

Common values:

| Value | General behavior | When to consider |
| --- | --- | --- |
| `unsafe-none` | Default behavior, allowing certain cross-origin opener relationships | Legacy application compatibility; does not provide the COOP isolation required for cross-origin isolation |
| `same-origin` | Separates the document from non-same-origin browsing context groups per COOP rules | Common choice to enable cross-origin isolation |
| `same-origin-allow-popups` | Retains certain relationships with popups that have a compatible COOP | May be needed for OAuth/payment popups, but does not replace the COOP configuration required for cross-origin isolation |
| `noopener-allow-popups` | Severs opener relationships according to the policy defined for this value | Use only after verifying popup compatibility and target browsers |

When COOP `same-origin` creates a new browsing context group, the `window.opener` relationship between cross-origin documents may be severed. This reduces risks such as cross-window attacks and XS-Leaks based on observing opened windows.

Example response:

```http
Cross-Origin-Opener-Policy: same-origin
```

### 5.1 Impact on Popups and Login Flows

An application may use popups for OAuth, third-party login, payments, or support widgets. COOP `same-origin` can sever the opener relationship that legacy flows rely on, preventing callbacks from calling `window.opener.postMessage(...)` as before or altering window state checks.

Before enabling COOP, inventory:

- `window.open` and `window.opener`.
- OAuth/OIDC, SSO, payment, and identity verification flows.
- Popup callbacks and popup-closing mechanisms.
- Third-party SDKs that need to communicate with the opener.
- Navigation flows across different subdomains or origins.

Redesign callbacks using redirects or a controlled communication channel. Do not weaken COOP across the entire application just to fix a single unanalyzed popup. If a page strictly requires a different popup policy, you can separate that route or sub-application with its own threat model; evaluate the impact on cross-origin isolation for each context.

## 6. COEP — Cross-Origin-Embedder-Policy

COEP controls which cross-origin resources a document or worker embeds. Common values:

| Value | Meaning |
| --- | --- |
| `unsafe-none` | Default value; does not require cross-origin resources to opt in under COEP |
| `require-corp` | Cross-origin resources loaded in no-CORS mode must opt in via CORP; resources in CORS mode must pass the CORS check |
| `credentialless` | Allows certain cross-origin no-CORS requests without credentials and without requiring CORP opt-in; CORS requests must still satisfy CORS |

Example:

```http
Cross-Origin-Embedder-Policy: require-corp
```

When `require-corp` is enabled, cross-origin resources may be blocked if the origin server does not publish an appropriate embedding opt-in policy. This often surfaces dependencies that previously loaded without CORS/CORP.

`credentialless` can reduce changes needed for some public resources, but cross-origin no-CORS requests will not carry credentials. If a resource requires cookies or authentication, it may not work as intended. Do not treat `credentialless` as a way to disable security checks or as the right choice for every application.

## 7. CORP — Cross-Origin-Resource-Policy

CORP is a response header sent by the **server owning the resource** to declare which sites/origins are allowed to embed that resource in certain no-CORS requests.

Values:

| Value | General meaning | Example usage |
| --- | --- | --- |
| `same-origin` | Allows the resource to be embedded only from the same origin | API responses or private resources intended solely for the same-origin app |
| `same-site` | Allows same-site embedding according to the browser's site rules | Assets shared across trusted subdomains of the same site |
| `cross-origin` | Allows embedding from other origins | Public images/fonts/resources intentionally permitting cross-origin use |

Example response for a public image:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Example response for a resource used only within the same origin:

```http
Cross-Origin-Resource-Policy: same-origin
```

CORP is an opt-in signal for resource embedding; it does not grant JavaScript from another origin permission to read the response. If JavaScript needs to read a cross-origin response, the server must still configure CORS appropriately.

Do not set `Cross-Origin-Resource-Policy: cross-origin` on private data or responses containing account information just to avoid COEP errors. Classify resources and choose values based on their publicity level.

## 8. How Do CORS and CORP Differ?

These two mechanisms are often confused because both appear when loading cross-origin resources:

| Criterion | CORS | CORP |
| --- | --- | --- |
| Primary header | `Access-Control-Allow-Origin` | `Cross-Origin-Resource-Policy` |
| Who configures it | Server returning the response | Server returning the resource |
| Purpose | Allows other origins to read the response in CORS mode | Allows/blocks resource embedding in certain no-CORS contexts |
| Does it eliminate SOP? | No; only opens read access per policy | No |
| Do they replace each other? | No | No |

Example CORS for a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If a request uses credentials, the server must configure a specific origin and `Access-Control-Allow-Credentials: true`; you cannot combine wildcard `*` with credentialed CORS responses. CORS is a contract between request mode and response headers, whereas CORP is a declaration regarding no-CORS embeddability.

## 9. How Does COEP Handle Requests by Mode?

To diagnose errors, you need to know which mode a request is sent in:

| Resource loading method | Common request mode | Requirement under COEP `require-corp` |
| --- | --- | --- |
| `<img src="...">` without `crossorigin` | `no-cors` | Cross-origin resource needs permitting CORP |
| `<img crossorigin="anonymous">` | `cors` | Response needs CORS headers allowing the origin |
| Classic `<script src="...">` without `crossorigin` | Usually `no-cors` | Cross-origin resource needs appropriate CORP |
| `<script type="module">` | CORS mode | Module and dependencies need appropriate CORS |
| `fetch()` | Defaults to `cors` for cross-origin URLs | Response needs appropriate CORS |
| Fonts via `@font-face` | CORS mode per font fetching rules | Font server needs appropriate CORS |
| Stylesheet `<link>` without `crossorigin` | Can be `no-cors` | Resource needs appropriate CORP |

Request mode details also depend on the `crossorigin` attribute, resource type, and API. When a resource is blocked, inspect Network to view the request mode, response headers, and final redirect instead of blindly adding hosts to a general list.

## 10. `COEP: credentialless` and Credentials

`credentialless` is a COEP option for documents that want to load certain cross-origin no-CORS resources without requiring the resource server to send CORP. The browser sends cross-origin no-CORS requests without credentials such as cookies or HTTP authentication per the defined credentialless behavior.

This means:

- Public resources can load without modifying the response server to add CORP in some cases.
- Resources that depend on sessions/cookies may return different content or be rejected.
- Requests in CORS mode still require a valid CORS response.
- `credentialless` does not give JavaScript permission to read cross-origin data.
- Browser support and detailed behavior must be tested in your target deployment environment.

Do not choose `credentialless` simply because `require-corp` is blocking a sensitive resource. First determine whether the resource should actually be embedded and whether it needs credentials.

## 11. Enabling Cross-Origin Isolation

For a top-level page, a common starting configuration is:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Or, after evaluating the trade-offs of credentialless:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
```

Other conditions to keep in mind:

- The page must run in a secure context. Production should use HTTPS; `localhost` is treated by browsers as a trustworthy environment in many development scenarios.
- Headers must be present on the top-level document response; COOP and COEP cannot be enabled equivalently via meta tags.
- All embedded cross-origin resources must satisfy the corresponding COEP policy.
- Workers and resources imported by workers must also be checked against applicable policies.
- Permissions Policy can restrict the use of the `cross-origin-isolated` capability in certain iframe contexts.
- The browser must support the mechanism and no other condition may invalidate the isolated state.

COOP `same-origin` and COEP `require-corp`/`credentialless` are common configurations, not a copy-paste recipe for every application. Verify actual responses and your browser matrix.

## 12. Checking Status with `crossOriginIsolated`

After deployment, check in the page's Console:

```js
console.log(window.crossOriginIsolated);
```

In a worker, you can check on the corresponding global scope if supported by the browser:

```js
console.log(self.crossOriginIsolated);
```

A value of `true` indicates that the current context has achieved cross-origin isolated status according to the browser. If it is `false`, do not guess from a single header; inspect COOP, COEP, secure context, Permissions Policy, redirects, and blocked resources.

Checking the API:

```js
const canUseSharedMemory =
  self.crossOriginIsolated === true &&
  typeof SharedArrayBuffer === "function";

if (canUseSharedMemory) {
  const buffer = new SharedArrayBuffer(1024);
  console.log("Shared memory available", buffer.byteLength);
} else {
  console.log("Use a non-shared-memory fallback");
}
```

Check both the isolation state and the actual API. Do not assume `crossOriginIsolated === true` guarantees that every browser/version implements the exact same set of APIs.

## 13. `SharedArrayBuffer`, Atomics, and Workers

`SharedArrayBuffer` allows multiple agents such as the main thread and workers to access the same memory region. `Atomics` provides synchronized operations on shared memory. These capabilities are useful for:

- Parallel computation in Web Workers.
- Large data processing with fewer copy steps.
- Game engines, audio/video processing, simulations, and multithreaded WebAssembly libraries.
- Scientific or image-processing applications requiring high performance.

Example of creating a shared buffer and passing it to a worker:

```js
if (crossOriginIsolated && typeof SharedArrayBuffer !== "undefined") {
  const sharedBuffer = new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT);
  const sharedValue = new Int32Array(sharedBuffer);

  const worker = new Worker("/workers/counter.js", { type: "module" });
  worker.postMessage({ buffer: sharedBuffer });
}
```

The worker can receive a reference to shared memory via structured clone and use `Atomics` for synchronized reads/writes. `SharedArrayBuffer` is not a secure channel for passing secrets; any code within the same agent cluster granted a reference can access that memory region. Only share memory regions with workers controlled by the application.

Do not call `Atomics.wait()` on the main thread in UI applications; synchronous waiting may be disallowed or freeze the interface. Design workers and synchronization using appropriate APIs.

## 14. Workers and Imported Resources

When COEP is enabled, it is not only the main document that must be checked. Dedicated workers, shared workers, module workers, and the scripts/resources they load may be subject to related policy requirements. An incompatible worker entrypoint or cross-origin dependency can cause worker initialization to fail or fail to reach the desired state.

Worker checklist:

- Worker scripts are served from an appropriate origin and responses include required headers.
- Module imports, WASM, auxiliary scripts, and fetched resources are checked for CORS/CORP.
- Do not assume workers inherit all capabilities from the document without verification.
- Workers only accept shared memory from trusted code and validate messages like any other channel.
- A fallback exists when the browser does not support shared memory or isolation.

Service Workers have their own lifecycle and scope; do not infer that all Dedicated Worker rules apply verbatim to Service Workers. Test the exact worker types your application actually uses.

## 15. Iframes and Permissions Policy

A cross-origin isolated page can embed iframes, but whether an iframe can use capabilities related to cross-origin isolation depends on ancestor policies, Permissions Policy, and browser support.

The relevant feature policy can be restricted via Permissions Policy `cross-origin-isolated`; when delegating to an iframe is needed, you must configure an appropriate allowlist and check `allow` on the iframe. Illustrative example:

```http
Permissions-Policy: cross-origin-isolated=(self "https://worker-ui.example.net")
```

```html
<iframe
  src="https://worker-ui.example.net/tool"
  allow="cross-origin-isolated"
  title="Data processing tool"></iframe>
```

This configuration must be verified per specific browser and architecture; not every iframe can become cross-origin isolated simply by adding `allow`. COOP applies primarily to top-level browsing contexts, while iframes have their own ancestor/policy requirements.

If a widget does not need `SharedArrayBuffer` or sensitive APIs, do not delegate this capability. Maintain least privilege and avoid placing sensitive data inside uncontrolled frames.

## 16. Impact on Popups, OAuth, and Payments

COOP `same-origin` can alter the opener relationship between a page and a popup. Legacy flows relying on `window.opener` may fail even when CORS/COEP for resources are configured properly.

Before release, test these flows:

- OAuth/OIDC redirects and popup callbacks.
- Cross-origin SSO.
- Payment providers that open a separate window.
- Support widgets using `window.opener` or `postMessage`.
- Popup closing and parent state update flows.

Prefer redirect protocols with server-side verified state/nonce or callbacks on a controlled origin. If `postMessage` is required, use an exact origin and validate source and schema; never send access tokens or refresh tokens via messages just to work around COOP.

A sub-page can be separated into its own route/app with a COOP suitable for popups. However, that route may no longer be cross-origin isolated; do not assume the entire site retains the same state after changing COOP.

## 17. Related Headers and Their Individual Roles

| Header | Where typically configured | Purpose |
| --- | --- | --- |
| `Cross-Origin-Opener-Policy` | Top-level document response | Isolates browsing context/opener relationships |
| `Cross-Origin-Embedder-Policy` | Document and applicable worker responses | Requires cross-origin resources to opt in |
| `Cross-Origin-Resource-Policy` | Loaded resource response | Allows/blocks no-CORS embedding by origin/site |
| `Access-Control-Allow-Origin` | CORS API/resource response | Allows specific origins to read the response |
| `Permissions-Policy` | Document response | Restricts/delegates certain browser capabilities |
| `Origin-Agent-Cluster` | Document response | Requests origin-keyed agent clusters in supporting browsers; does not replace COOP/COEP |

`Origin-Agent-Cluster: ?1` can increase agent cluster isolation per origin, but does not by itself enable cross-origin isolation and does not replace the COOP/COEP pair. Site isolation is also a browser implementation concept, not another name for this header.

## 18. Reporting and Report-Only Mode

Before enforcement, you can use the corresponding Report-Only headers to observe impact:

```http
Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to coop-endpoint
Cross-Origin-Embedder-Policy-Report-Only: require-corp; report-to coep-endpoint
Reporting-Endpoints: coop-endpoint="https://reports.example.com/coop", coep-endpoint="https://reports.example.com/coep"
```

Report-Only helps detect certain opener relationships or cross-origin resources that do not meet the policy without enforcing blocks yet. It does not make `crossOriginIsolated` become `true`; actual enforcement headers and the remaining conditions are required.

Reporting endpoints must:

- Limit request size and rate.
- Never treat URLs or fields in reports as trusted data.
- Avoid storing cookies, tokens, or unnecessary personal information.
- Restrict access permissions, retention periods, and query capabilities.
- Distinguish violations originating from the application, browser extensions, redirects, and third-party dependencies.

Report-Only does not replace testing on real browsers. Certain behaviors can vary across browsers/versions; inspect response headers and Network logs.

## 19. Deployment Roadmap

Do not enable COOP/COEP in production without inventorying resources and popup flows. A practical roadmap:

1. **Inventory:** list cross-origin scripts, stylesheets, images, fonts, media, iframes, workers, WASM, and APIs.
2. **Classify requests:** determine request mode (`cors` or `no-cors`), credentials, and resource server owners.
3. **Audit popups:** locate `window.open`, `window.opener`, OAuth, payment, and callback flows.
4. **Choose policy:** decide between COEP `require-corp` or `credentialless` based on credential needs and resource opt-in feasibility.
5. **Configure resource servers:** add CORP for permitted no-CORS embedded resources; configure CORS for resources/APIs requiring CORS mode.
6. **Report-Only:** deploy COOP/COEP Report-Only and collect violations in staging.
7. **Fix dependencies:** self-host, switch CDNs, add proper headers at the resource owner, or remove unnecessary resources.
8. **Enforcement:** enable COOP `same-origin` and the chosen COEP on appropriate responses.
9. **Verify:** check `crossOriginIsolated`, `SharedArrayBuffer`, workers, iframes, popups, and all primary flows.
10. **Monitor:** track reports, resource loading failures, and changes from dependencies/CDNs after release.

Do not add CORP `cross-origin` to every resource just to clear violations. Determine whether a resource is genuinely public and meant to be embedded cross-origin.

## 20. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `crossOriginIsolated` is `false` | Missing COOP/COEP enforcement, not a secure context, or restricted policy | Check document response, secure context, and Permissions Policy |
| Images/scripts/stylesheets blocked | COEP `require-corp`, no-CORS resource missing CORP or CORS mode missing ACAO | Identify request mode and configure proper CORP/CORS on resource server |
| Fonts fail to load | Font request requires CORS but server does not allow the origin | Configure appropriate `Access-Control-Allow-Origin` |
| API fetch CORS error | API missing CORS response headers or misconfigured credentials | Fix CORS; do not add CORP as a replacement |
| Cross-origin widget fails to render | COEP/iframe opt-in or inappropriate frame policy | Check iframe response, CORP/CORS, and ancestor policies |
| OAuth popup does not update parent | COOP severs opener relationship | Redesign callback/redirect or evaluate separate route policy |
| Worker fails to initialize | Worker entrypoint/imports incompatible with policy or URL | Check worker response, imports, and COEP/CORS/CORP |
| `SharedArrayBuffer` unavailable | Browser support or cross-origin isolation not achieved | Check API, `crossOriginIsolated`, secure context, and fallback |
| Resource loads only with cookies | COEP `credentialless` strips credentials from no-CORS requests | Choose appropriate `require-corp`/CORS or design public resource |
| Report-Only logs violations but page loads | Report-Only only observes | Fix resources, then switch policy to enforcement |

When debugging, record the document URL, COOP, COEP, resource response, request mode, CORP/CORS headers, redirect chain, browser/version, and `crossOriginIsolated` status. Do not fix issues by opening wildcards or permitting all cross-origin resources.

## 21. Example Response Configurations

### 21.1 Application Page and Same-Origin Assets

```http
HTTP/1.1 200 OK
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Same-origin assets are generally compatible with the policy. Cross-origin resources still require opt-in.

### 21.2 Public Image on a CDN

An image response from a CDN can send:

```http
Cross-Origin-Resource-Policy: cross-origin
```

If the application switches the image to CORS mode using `crossorigin="anonymous"`, the CDN needs to return appropriate CORS headers. Choose the mechanism matching the actual request mode.

### 21.3 API for a Specific Frontend

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If credentials are used, configure credentialed CORS with a specific origin and `Access-Control-Allow-Credentials: true`; never use wildcard `*` for credentialed responses.

These examples cover only the headers related to cross-origin isolation. Production applications also require CSP directives, cache policies, cookie attributes, authentication, and authorization tailored to their threat model.

## 22. Hands-On Verification in a Lab Environment

Use only local/test domains and resources you manage. Do not modify headers of external websites or test against real accounts.

### Lab A — Observing Isolation State

1. Run a local HTTPS page or `localhost`.
2. Open Console and read `window.crossOriginIsolated`.
3. Add COOP `same-origin` and COEP `require-corp` to the document response.
4. Reload and check the state again.

**Expected:** When the browser supports it, the response has the required enforcement headers, and necessary conditions are met, the state can transition to `true`. Adding only one header is usually insufficient.

### Lab B — Testing `SharedArrayBuffer`

Run:

```js
console.log({
  isolated: crossOriginIsolated,
  sharedArrayBuffer: typeof SharedArrayBuffer,
});
```

If the API is available, create a small buffer and pass it to a lab worker. If not, record the browser/version, headers, and Console violations; do not weaken policies with wildcards to force it to run.

### Lab C — COEP `require-corp` with Cross-Origin Images

Create a public image on a second origin you manage. Load the image with `<img>` without `crossorigin`, first without sending CORP, then add `Cross-Origin-Resource-Policy: cross-origin` to the image response. Also test the `<img crossorigin="anonymous">` variant with CORS headers.

**Expected:** No-CORS requests require CORP opt-in under `require-corp`; the CORS variant requires a valid CORS response. CORP does not grant JavaScript pixel/response read access like CORS.

### Lab D — COEP `credentialless`

Create a lab no-CORS resource returning public content and log on the server whether the request carries a lab cookie. Run the page with COEP `credentialless` and compare with non-credentialless mode.

**Expected:** Cross-origin no-CORS requests under credentialless do not send credentials; resources requiring a session may return different content or fail to function. Do not use real cookies in the lab.

### Lab E — COOP and Popups

Create a lab top-level page that opens a popup on another origin. Observe `window.opener` in the popup and the parent's ability to receive callbacks before and after applying COOP `same-origin`.

**Expected:** COOP can sever the opener relationship when browsing context groups are separated. Callback designs should not depend on unguaranteed cross-origin opener relationships.

## 23. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "COOP alone enables cross-origin isolation." | COEP and appropriate environment conditions are also required; verify `crossOriginIsolated`. |
| "COEP lets pages read all cross-origin responses." | COEP controls embedded resources; CORS still governs response read access. |
| "CORP and CORS are the same header under different names." | CORP opts in to certain no-CORS embeddings; CORS grants read access in CORS mode. |
| "Adding CORP cross-origin to everything is safe." | Use only for truly public resources meant to be broadly embedded. |
| "Credentialless means bypassing COEP." | It changes how credentials are sent for certain no-CORS requests; it does not skip CORS checks. |
| "Cross-origin isolated pages can read cross-origin DOM." | SOP still applies; isolation does not grant cross-origin DOM access. |
| "Site isolation and cross-origin isolation are the same." | One is a browser process implementation; the other is a web platform/policy state. |
| "Origin-Agent-Cluster replaces COOP/COEP." | It is a separate mechanism and does not enable cross-origin isolation by itself. |
| "Enabling COOP does not affect popups." | Opener relationships and OAuth/payment flows can change. |
| "Report-Only already enables isolation." | Report-Only only reports; enforcement is required to achieve the isolated state. |

## 24. Cross-Origin Isolation Review Checklist

- [ ] There is a clear product reason to require `SharedArrayBuffer` or capabilities needing cross-origin isolation.
- [ ] The page runs in a secure context and target browsers support it.
- [ ] COOP `same-origin` is sent on appropriate top-level responses.
- [ ] COEP `require-corp` or `credentialless` is chosen after evaluating credentials/resources.
- [ ] Cross-origin scripts, styles, images, fonts, media, iframes, workers, WASM, and APIs have been inventoried.
- [ ] Each no-CORS resource has an appropriate CORP or is handled under credentialless.
- [ ] Each CORS-mode resource has proper ACAO/CORS responses.
- [ ] CORP `cross-origin` is not used for private data.
- [ ] Workers and imported dependencies have been tested.
- [ ] Iframes and Permissions Policy have been tested if capability delegation is needed.
- [ ] Popups, OAuth, SSO, and payments have been tested after COOP.
- [ ] `crossOriginIsolated` is checked at runtime; a fallback exists when false or when APIs are unavailable.
- [ ] Report-Only is used to uncover issues prior to enforcement.
- [ ] HTML, headers, and CDN/proxy behavior are verified on final responses.
- [ ] A browser matrix, regression tests, and post-release monitoring are in place.

## 25. Self-Check Questions

1. What is cross-origin isolation, and what types of risks does it help mitigate?
2. How does COOP control browsing contexts and `window.opener`?
3. How does COEP `require-corp` handle no-CORS and CORS-mode resources?
4. Which requests have their credentials altered by `credentialless`, and what are its limits?
5. How does CORP differ from CORS in purpose and response read permissions?
6. Why should `Cross-Origin-Resource-Policy: cross-origin` not be added indiscriminately?
7. What conditions are required for `crossOriginIsolated` to be `true`?
8. Why can COOP break OAuth or payment popup flows?
9. How must workers and iframes be checked when COEP is enabled?
10. Why do site isolation and `Origin-Agent-Cluster` not replace COOP/COEP?

## 26. Key Takeaways

Cross-origin isolation combines opener isolation policies with embedded resource controls. COOP `same-origin` separates a top-level browsing context from certain cross-origin relationships; COEP `require-corp` requires no-CORS resources to opt in via CORP, while CORS-mode resources must satisfy CORS. `credentialless` is an alternative for certain no-CORS requests by omitting credentials, without bypassing CORS.

Inventory resources, workers, iframes, and popups before deployment; configure CORP/CORS on the proper resource servers; use Report-Only to observe; then enable enforcement and verify `crossOriginIsolated` along with required APIs. **Cross-origin isolation strengthens browser isolation and unlocks sensitive capabilities; SOP, CORS, authorization, and XSS defenses each retain their own roles.**
