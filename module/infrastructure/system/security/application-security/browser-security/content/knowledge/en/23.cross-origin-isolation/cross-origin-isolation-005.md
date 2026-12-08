# SharedArrayBuffer: Sharing Memory Between JavaScript Contexts

## 1. What Is SharedArrayBuffer Used For?

Normally, when a page sends data to a Web Worker using `postMessage()`, the browser copies the data via the structured clone algorithm or transfers ownership of certain transferable objects. This works well for many applications, but when exchanging large data blocks or synchronizing state continuously, copy overhead and latency can become significant.

**SharedArrayBuffer (SAB)** allows multiple JavaScript execution contexts to access the same memory region simultaneously. For example, the main page and a Web Worker can both create typed arrays backed by a single buffer and read/write the same bytes. There is no need to send a fresh copy of the entire dataset every time state changes.

Sharing memory also introduces risks: two contexts can read and write simultaneously, leading to race conditions without proper synchronization. JavaScript provides `Atomics` to perform atomic operations and synchronization on shared memory.

Because shared memory can assist sophisticated timing techniques, modern browsers only allow applications meeting **cross-origin isolation** conditions to use SharedArrayBuffer in standard web contexts. This ties SAB to COOP, COEP, CORP, CORS, and cross-origin boundaries.

After this lesson, you will be able to:

- Explain how SharedArrayBuffer differs from ArrayBuffer and transferable objects.
- Check the `crossOriginIsolated` condition before using SAB.
- Configure COOP and COEP to enable cross-origin isolation.
- Understand the roles of CORP and CORS when loading cross-origin resources.
- Share SAB between a page and a worker, and synchronize using Atomics.
- Diagnose errors when a third-party resource breaks COEP.
- Evaluate the impact of cross-origin isolation on popups, OAuth, and external integrations.

## 2. ArrayBuffer and SharedArrayBuffer Differ

`ArrayBuffer` is a fixed-size memory region containing binary data. A typed array such as `Uint8Array`, `Int32Array`, or `Float64Array` creates a view to read/write elements in that memory region.

Example:

```javascript
const buffer = new ArrayBuffer(16);
const bytes = new Uint8Array(buffer);
bytes[0] = 42;

console.log(bytes[0]); // 42
```

If a regular `ArrayBuffer` is sent via `postMessage()` without transferring ownership, the browser structured-clones the data and the worker receives a copy. If the buffer is placed in the transfer list, ownership moves to the receiving context; the sender can no longer use the detached buffer.

With `SharedArrayBuffer`, receiving contexts access the same memory region:

```javascript
const shared = new SharedArrayBuffer(16);
const bytes = new Uint8Array(shared);
bytes[0] = 42;

// Another context with a view on the same shared buffer
// will read the value 42.
```

| Characteristic | ArrayBuffer | SharedArrayBuffer |
| --- | --- | --- |
| Memory region | A regular buffer. | Memory region shareable across contexts. |
| Sending via postMessage | Cloned or transferred. | Structured clone creates a shared reference to the same memory region. |
| Transfer list | Can transfer ownership. | Do not transfer SAB like ArrayBuffer; SAB is shared. |
| Access synchronization | No coordination needed if each context has its own copy. | Synchronization design needed when multiple contexts read/write. |
| Browser requirements | Supported in secure contexts depending on API. | In standard web contexts, requires cross-origin isolation. |

### 2.1 Typed Arrays Are Just Views

SAB does not directly provide APIs to read/write integers or floats. The application creates an appropriate view:

```javascript
const shared = new SharedArrayBuffer(4 * Int32Array.BYTES_PER_ELEMENT);
const values = new Int32Array(shared);

values[0] = 10;
values[1] = 20;
```

Multiple views can point to the same buffer. If a worker updates `values[0]`, another context can observe that change. Visibility and ordering of operations must be designed properly, especially when concurrent operations occur.

## 3. Cross-Origin Isolation Requirement

SharedArrayBuffer in standard web browsers requires the document to run in a **cross-origin isolated** environment. Direct check:

```javascript
if (window.crossOriginIsolated) {
  // Can instantiate SharedArrayBuffer if browser supports the API.
} else {
  // Use ArrayBuffer/transfer or a non-shared-memory approach.
}
```

`crossOriginIsolated` is a boolean property provided by the browser. It indicates that the document is in an environment meeting the platform's isolation requirements. Do not infer this value solely because the page runs over HTTPS or has a CSP header.

For standard applications, key deployment requirements include:

- The page is served in a secure context, typically HTTPS (`localhost` may be treated as potentially trustworthy in development environments).
- COOP establishes appropriate browsing context group isolation.
- COEP requires embedded resources to comply with cross-origin policies.
- Cross-origin resources must have CORS or CORP matching their loading mode.

Example of two commonly used response headers:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Some deployments may use `COEP: credentialless` instead of `require-corp`, with different semantics and limitations explained later.

### 3.1 HTTPS Is Important But Insufficient

Secure contexts help browsers ensure powerful capabilities only run in secure environments. However, enabling HTTPS alone does not automatically make `window.crossOriginIsolated` become `true`.

Similarly, sending only COOP or only COEP is insufficient. Inspect both response headers on the main document and verify with `window.crossOriginIsolated`.

### 3.2 Secure Contexts and Local Environments

During development, `http://localhost` is usually treated by browsers as potentially trustworthy and can be used to test secure-context APIs. However, custom local hosts or IP addresses on a network might not be handled identically to localhost. When deploying to staging/production, use HTTPS and inspect headers on actual responses.

## 4. COOP: Separating Browsing Context Groups

**Cross-Origin-Opener-Policy (COOP)** controls the relationship between the current document and other browsing contexts, especially windows opened via `window.open()` and opener relationships.

Common value to enable cross-origin isolation:

```http
Cross-Origin-Opener-Policy: same-origin
```

With `same-origin`, a document retains opener relationships only within compatible same-origin boundaries. When navigating or opening a cross-origin page, the browser may place the document in a different browsing context group and sever opener references between groups.

This reduces the ability of a cross-origin page to interact with the window that opened it and helps isolate browsing contexts. It is a key part of allowing browsers to provide shared memory more safely.

### 4.1 Impact on window.opener and Popups

Some login, OAuth, payment, or partner integration flows rely on:

- Main page opening a popup via `window.open()`.
- Popup finishing work and calling `window.opener.postMessage(...)`.
- Main page receiving the message and closing the popup.

When COOP `same-origin` is applied, the opener relationship with cross-origin popups may be severed. Code relying on `window.opener` may see `null` or fail to work as before. Therefore, test popup flows before enabling isolation in production.

Mitigation approaches include:

- Using a redirect-based flow if supported by the provider.
- Designing a same-origin callback or intermediary endpoint with state/nonce verification.
- Using a provider-supported communication mechanism that does not depend on cross-origin openers.
- Evaluating a different COOP policy where appropriate, without assuming it still enables cross-origin isolation.

`same-origin-allow-popups` can retain certain popup relationships in specific cases, but is not equivalent to `same-origin` for cross-origin isolation purposes. If changing COOP to keep popups working, re-verify `crossOriginIsolated`.

### 4.2 COOP Is Not CORS

COOP controls relationships between browsing contexts and openers. CORS controls JavaScript reading cross-origin responses. One header does not replace the other.

## 5. COEP: Requiring Embedded Resources to Comply with Policy

**Cross-Origin-Embedder-Policy (COEP)** specifies how a document handles cross-origin resources embedded or loaded into its context. When COEP is enabled, the page must ensure cross-origin resources are intentionally shared via CORS or CORP, depending on request mode.

Two key values:

```http
Cross-Origin-Embedder-Policy: require-corp
```

and:

```http
Cross-Origin-Embedder-Policy: credentialless
```

### 5.1 require-corp

With `require-corp`, cross-origin requests in `no-cors` mode require a response permitting embedding via Cross-Origin-Resource-Policy (CORP). If a resource lacks appropriate permission, the browser blocks using that resource inside the COEP document.

For example, a public image from a CDN can return:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Or a resource allowing only the same site:

```http
Cross-Origin-Resource-Policy: same-site
```

For requests in CORS mode, the server must return appropriate CORS headers, such as `Access-Control-Allow-Origin` for the application's origin.

### 5.2 credentialless

`credentialless` allows certain cross-origin `no-cors` requests to load without sending credentials, and does not require the response to grant CORP like `require-corp` in that scenario. The browser processes the request in a credential-less mode; cookies and HTTP authentication are not sent in the usual way for that request.

This can reduce CORP configuration effort for third-party public resources, provided the resources do not rely on login cookies to return content. CORS requests must still satisfy CORS; `credentialless` does not bypass CORS for fetch/XHR needing response access.

Do not choose `credentialless` just to silence resource loading errors. Verify whether resources need credentials and evaluate behavior on target browsers.

### 5.3 COEP Affects Many Resource Types

Integrations that can be affected include:

- Images, fonts, stylesheets, and scripts from external CDNs.
- Iframes and embedded content.
- Worker scripts and resources subsequently loaded by workers.
- Third-party analytics, ads, video, or widget SDKs.
- Resources loaded in `no-cors` mode without CORP.

Not all cross-origin requests are handled identically. Determine the request mode (`cors`, `no-cors`, `same-origin`), credentials mode, and response headers of each resource.

## 6. How Do CORP and CORS Support COEP?

These two mechanisms are frequently mentioned alongside COEP but address different scenarios.

| Mechanism | Where configured? | Role |
| --- | --- | --- |
| COEP | Document/worker response | Requires embedded resources to comply with cross-origin policy. |
| CORP | Resource response | Allows or restricts resource embedding by cross-origin/cross-site contexts in `no-cors` requests. |
| CORS | Resource response and caller request mode | Allows JavaScript to read cross-origin responses per allowlist. |

Common CORP values:

| Header | Meaning |
| --- | --- |
| `Cross-Origin-Resource-Policy: same-origin` | Allows the resource to be used only under same-origin policy. |
| `Cross-Origin-Resource-Policy: same-site` | Allows same-site per schemeful site definition. |
| `Cross-Origin-Resource-Policy: cross-origin` | Allows cross-origin embedding in CORP-controlled contexts. |

Example API returning JSON for the frontend to read:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
```

Example public resource embedded cross-origin only in no-cors mode:

```http
Cross-Origin-Resource-Policy: cross-origin
Content-Type: image/png
```

Do not add `Access-Control-Allow-Origin: *` or `Cross-Origin-Resource-Policy: cross-origin` indiscriminately to all responses. Open sharing only on resources that truly require it, considering the data and credentials served.

## 7. Minimal Configuration to Enable SharedArrayBuffer

Example document response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

After loading the page:

```javascript
console.log(window.isSecureContext);
console.log(window.crossOriginIsolated);
console.log(typeof SharedArrayBuffer);
```

Expected results in supporting browsers with proper configuration:

- `window.isSecureContext` is `true`.
- `window.crossOriginIsolated` is `true`.
- `SharedArrayBuffer` is available.

If `crossOriginIsolated` is `false`, check COOP, COEP, secure context, and blocked resources. Do not check `typeof SharedArrayBuffer` alone, as availability behavior can vary by browser and context.

### 7.1 Workers Also Need Proper Configuration

If the application spawns a Dedicated Worker to operate on shared memory, the worker must be loaded from an appropriate environment and is subject to relevant embedder policies. Same-origin worker scripts are usually simpler; if a worker script or `importScripts` fetches from another origin, check CORS/CORP and COEP across the resource chain.

Example:

```javascript
const worker = new Worker("/workers/compute.js");
```

The worker can check:

```javascript
self.postMessage({
  secureContext: self.isSecureContext,
  crossOriginIsolated: self.crossOriginIsolated,
  sharedArrayBufferAvailable: typeof SharedArrayBuffer !== "undefined"
});
```

## 8. Sharing SharedArrayBuffer with a Web Worker

Minimal example: page creates a shared buffer and sends it to a worker:

```javascript
if (!crossOriginIsolated || typeof SharedArrayBuffer === "undefined") {
  throw new Error("SharedArrayBuffer requires cross-origin isolation");
}

const shared = new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT);
const view = new Int32Array(shared);

const worker = new Worker("/worker.js");
worker.postMessage({ shared });

console.log("Initial value:", Atomics.load(view, 0));
```

Worker:

```javascript
self.addEventListener("message", event => {
  const { shared } = event.data;
  const view = new Int32Array(shared);

  Atomics.store(view, 0, 123);
  self.postMessage({ type: "UPDATED" });
});
```

Main page:

```javascript
worker.addEventListener("message", event => {
  if (event.data?.type === "UPDATED") {
    console.log("Shared value:", Atomics.load(view, 0));
  }
});
```

The worker and main page are using the same memory region. The `UPDATED` message merely signals that the worker completed its operation; the actual data resides in the shared buffer.

Note: `SharedArrayBuffer` is structured-cloned when sent via `postMessage()`, yet the underlying memory region is shared. Do not place SAB in the transfer list like an ArrayBuffer.

## 9. Synchronizing Shared Memory with Atomics

When multiple contexts access the same memory region, race conditions must be avoided. `Atomics` provides atomic read/write operations on supported integer typed arrays, along with wait and notify operations.

### 9.1 Load and Store

```javascript
const shared = new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT);
const state = new Int32Array(shared);

Atomics.store(state, 0, 7);
const current = Atomics.load(state, 0);

console.log(current); // 7
```

`Atomics.load()` and `Atomics.store()` perform atomic accesses to element positions. This ensures value observation/writing remains consistent under the JavaScript memory model.

### 9.2 Compare-and-Exchange

`Atomics.compareExchange()` updates an element only when the current value matches the expected value:

```javascript
const state = new Int32Array(
  new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT)
);

Atomics.store(state, 0, 0);
const previous = Atomics.compareExchange(state, 0, 0, 1);

console.log(previous); // 0
console.log(Atomics.load(state, 0)); // 1
```

This forms the foundation for building locks or state transitions without racy separate read/write steps.

### 9.3 Wait and Notify

A worker can wait for a value to change:

```javascript
// Worker
const state = new Int32Array(shared);

const result = Atomics.wait(state, 0, 0);
// Worker resumes when notified or when wait finishes.
```

Another context wakes it up:

```javascript
Atomics.store(state, 0, 1);
Atomics.notify(state, 0, 1);
```

`Atomics.wait()` is disallowed on a browser's main thread because it can block the UI; it is normally used in workers. The main thread can use `Atomics.waitAsync()` in supporting environments or design message/event protocols to avoid blocking the UI. Verify API support on target browsers.

## 10. Race Condition Risks and Protocol Design

Sharing a buffer does not automatically make data safe. For example, two workers incrementing a counter:

```javascript
// Unsafe if multiple contexts execute concurrently:
view[0] = view[0] + 1;
```

This is a separate sequence of read, add, and write. Both workers could read 10, both compute 11, and both write 11; one increment is lost.

Use atomic operations:

```javascript
Atomics.add(view, 0, 1);
```

### 10.1 Choose Data Structures with Clear Ownership

For complex shared memory, define:

- Which context writes to each region.
- Which fields are read-only after publishing.
- How states are represented: empty, writing, ready, consumed.
- How producer/consumer synchronization works.
- How worker crashes or timeouts are handled.
- Limits on buffer size and input data.

Where possible, partition buffers into regions owned by individual workers to reduce contention. Use Atomics for synchronization flags and counters; do not assume regular reads/writes automatically enforce desired synchronization ordering.

### 10.2 Do Not Use Shared Memory as a Trust Channel Between Untrusted Parties

Any context holding a reference to a SAB can modify data in the shared region. Share buffers only with workers/contexts owned and controlled by the application. Validate schemas, ranges, and state before using data, especially when data may originate from messages or external content.

## 11. Third-Party Resources Can Cause COEP to Fail

One of the hardest parts of enabling cross-origin isolation is inventorying all cross-origin resources. For example, an application may load:

- Fonts from a CDN not returning CORP or CORS.
- Public images from a host not providing CORP.
- Analytics SDKs using scripts or requests across multiple domains.
- Partner videos, iframes, or widgets.
- Worker scripts or module imports from another host.

With COEP `require-corp`, the browser can block cross-origin `no-cors` resources lacking proper CORP. If a resource is loaded in CORS mode, the server must return proper CORS headers.

### 11.1 How to Handle

1. Inspect Console for COEP/CORP/CORS messages.
2. Open Network and identify blocked resources, request modes, and response headers.
3. If you control the resource server, configure CORP or CORS per actual needs.
4. If it is a CDN/partner, check CORS/CORP support and integration terms.
5. If the server cannot be modified, consider proxying the resource through your own backend when legal and appropriate, or removing the integration from pages needing isolation.
6. Consider `credentialless` only if cross-origin `no-cors` resources do not need credentials and target browsers support it.

Do not use global wildcard allowlists for all resources just to turn on SAB quickly.

## 12. Impact on Applications and Architecture

Cross-origin isolation is an architectural change, not just flipping two HTTP headers. Evaluate:

| Component | Potential impact |
| --- | --- |
| OAuth/popups | COOP can sever opener relationships with cross-origin popups. |
| Payment widgets | Partner iframes or popups may stop working as before. |
| Analytics/ads | Cross-origin resources or SDKs may be blocked by COEP. |
| CDN images/fonts | Requires appropriate CORP/CORS. |
| Workers | Worker scripts and imports must be compatible with isolation. |
| Micro-frontends | Cross-origin iframes and communication flows must be re-tested. |
| Older browsers | May lack full support for SAB, Atomics, or newer policies. |

If only one feature requires SAB, consider placing that feature in a separate application/subdomain with cross-origin isolation rather than applying it across the entire system. However, splitting origins must be accompanied by proper design of authentication, cookies, APIs, and cross-app communication.

## 13. Diagnosing crossOriginIsolated and SharedArrayBuffer

### 13.1 Console Checks

Run:

```javascript
({
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated,
  sharedArrayBuffer: typeof SharedArrayBuffer
});
```

If `crossOriginIsolated` is `false`, check:

- Does the document response have `Cross-Origin-Opener-Policy: same-origin`?
- Does the document response have `Cross-Origin-Embedder-Policy: require-corp` or `credentialless`?
- Is the page in a secure context?
- Are cross-origin resources being blocked by COEP?
- Are workers loading properly and receiving the appropriate policy?
- Are multiple redirects or differing responses stripping the headers?

### 13.2 Inspecting Response Headers

In DevTools → Network:

1. Select the main document request.
2. Check Response Headers of the final document after redirects.
3. Confirm COOP and COEP appear on the actual response.
4. Filter blocked requests and inspect resource CORP/CORS headers.
5. Check popups/iframes/workers if application flows use them.

Headers placed in an HTML meta element do not replace COOP/COEP response headers.

### 13.3 curl Only Checks Headers, Not Browser Isolation

You can view headers:

```bash
curl -I https://app.example.com/
```

However, curl does not execute browsing context groups, COEP enforcement, or `window.crossOriginIsolated`. Open the page in a real browser to confirm isolation status and worker behavior.

## 14. Server Configuration Examples

### 14.1 Nginx

Example for an application requiring cross-origin isolation:

```nginx
add_header Cross-Origin-Opener-Policy "same-origin" always;
add_header Cross-Origin-Embedder-Policy "require-corp" always;
```

If using `credentialless`, switch COEP only after confirming resource credential requirements:

```nginx
add_header Cross-Origin-Opener-Policy "same-origin" always;
add_header Cross-Origin-Embedder-Policy "credentialless" always;
```

Check `http`, `server`, `location` scopes and `add_header` inheritance rules. If a specific location defines another `add_header`, parent-level headers may stop applying as expected.

### 14.2 Apache

Example:

```apache
Header always set Cross-Origin-Opener-Policy "same-origin"
Header always set Cross-Origin-Embedder-Policy "require-corp"
```

Ensure `mod_headers` is enabled and the configuration sits in the right virtual host/directory. Inspect responses behind proxies/CDNs because upstream layers can remove or overwrite headers.

### 14.3 Node/Express

Middleware example:

```javascript
app.use((req, res, next) => {
  res.setHeader("Cross-Origin-Opener-Policy", "same-origin");
  res.setHeader("Cross-Origin-Embedder-Policy", "require-corp");
  next();
});
```

Apply the middleware only to routes/applications evaluated as compatible. If the same server serves both pages requiring cross-origin popups and pages requiring SAB, consider separating policies by route or subdomain.

## 15. Fallbacks Without Cross-Origin Isolation

Not every application needs shared memory. If the browser does not support SAB or the document is not cross-origin isolated, choose an appropriate communication approach:

| Need | Approach |
| --- | --- |
| Send data once to a worker | `postMessage()` with structured clone. |
| Move a large buffer without needing it on the sender | Transfer `ArrayBuffer` in the transfer list. |
| Send small, frequent updates | Message protocol with batching or coalescing. |
| Background computation | Web Worker with batched input/output data. |
| True concurrent shared state | `SharedArrayBuffer` when cross-origin isolation and browser support exist. |

Example of transferring `ArrayBuffer` ownership:

```javascript
const buffer = new ArrayBuffer(1024 * 1024);
const worker = new Worker("/worker.js");

worker.postMessage({ buffer }, [buffer]);

// After transfer, the sender's buffer is detached.
console.log(buffer.byteLength); // 0
```

The worker receives the buffer and can process it without making an initial copy. If the sender needs the data later, design an ownership lifecycle or allocate a new buffer.

### 15.1 Fallbacks Must Not Trade Away Security Checks

Do not weaken COOP/COEP across the entire application just so older browsers can use SAB. Use capability detection and functional fallbacks. Endpoints and data must still be protected by authentication, authorization, CORS/CORP, and appropriate policies.

## 16. Common Implementation Mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| crossOriginIsolated is false despite HTTPS | Missing COOP or COEP, or final response lacks headers. | Inspect document response after redirects. |
| SAB unavailable | Browser/context unsupported or not isolated. | Check secure context, crossOriginIsolated, and feature support. |
| CDN images/fonts blocked | COEP require-corp but no-cors resources lack proper CORP. | Configure CORP on resource server or use appropriate CORS mode. |
| Cross-origin Fetch API CORS error | API does not grant CORS to frontend origin. | Configure CORS with exact origin and credentials policy. |
| Widget or ads fail to load | Iframe/SDK incompatible with COEP or missing required headers. | Check vendor, replace integration, or isolate the feature. |
| OAuth popup cannot call opener | COOP separated browsing context groups. | Switch to redirect/callback flow or redesign integration. |
| SAB works but counter is wrong | Race condition from non-atomic read/add/write. | Use `Atomics.add()` or an appropriate synchronization protocol. |
| UI freezes | Main thread calls synchronous wait operation. | Do not call `Atomics.wait()` on the main thread. |
| Headers present in config but missing in browser | Proxy/CDN/location drops or overwrites headers. | Check final response and header inheritance rules. |
| credentialless changes third-party content | Requests omit cookies/HTTP credentials. | Use only for credential-free resources or switch to proper CORS/CORP. |

## 17. Cross-Origin Isolation Rollout Process

1. **Identify why SAB is needed:** measure copy overhead, latency, and benefits of shared memory. If messages/transfers suffice, avoid adding isolation complexity.
2. **Map resources:** list cross-origin images, fonts, scripts, iframes, workers, analytics, videos, APIs, and popups.
3. **Classify requests:** determine request mode, credentials mode, response headers, and owner of each host.
4. **Test integrations:** verify OAuth, payments, popups, widgets, micro-frontends, and rarely used routes.
5. **Choose COEP:** use `require-corp` when CORP/CORS can be fully configured; consider `credentialless` when no-cors requests do not need credentials.
6. **Deploy to staging:** emit COOP/COEP on required documents and workers; check `crossOriginIsolated`.
7. **Resolve violations:** use DevTools Network/Console to fix each blocked resource, avoiding global wildcards.
8. **Test shared memory:** exercise workers, Atomics, timeouts, worker restarts, and fallbacks.
9. **Monitored rollout:** track popup, resource, worker errors, and browser compatibility post-release.
10. **Maintain:** update allowlists and re-evaluate when adding new SDKs, CDNs, or partners.

## 18. SharedArrayBuffer Deployment Checklist

- [ ] Page runs in a secure context.
- [ ] `window.crossOriginIsolated` returns `true` on target browsers.
- [ ] COOP is configured as needed, typically `same-origin`.
- [ ] COEP is explicitly selected: `require-corp` or `credentialless`.
- [ ] Cross-origin resources are inventoried by request mode.
- [ ] CORS/CORP are configured with least privilege on required resource servers.
- [ ] Popups, OAuth, payments, iframes, and analytics have been tested.
- [ ] Worker scripts and imports are compatible with isolation.
- [ ] `SharedArrayBuffer` is shared only with controlled contexts.
- [ ] `Atomics` is used for contested synchronized state.
- [ ] Main thread is never blocked with `Atomics.wait()`.
- [ ] A fallback using `ArrayBuffer`/transfer or messages exists when SAB is unavailable.
- [ ] Buffer limits, timeouts, and worker error handling are implemented.
- [ ] Response headers have been verified behind reverse proxies/CDNs.

## 19. Self-Check Questions

1. How does `SharedArrayBuffer` differ from `ArrayBuffer` in how memory is shared?
2. Why does SAB in standard web contexts require cross-origin isolation?
3. What does `window.crossOriginIsolated` indicate?
4. How does COOP `same-origin` affect opener relationships with popups?
5. What does COEP `require-corp` require from cross-origin `no-cors` resources?
6. How does `credentialless` differ from `require-corp` in sending credentials?
7. How do CORP and CORS differ?
8. Why does adding `Access-Control-Allow-Origin` not always resolve a COEP error?
9. Why can `view[0] = view[0] + 1` lose updates when multiple workers run concurrently?
10. How do `Atomics.add()` and `Atomics.wait()`/`notify()` support synchronization?
11. Why should `Atomics.wait()` not run on the main thread?
12. Which product flows must be tested before enabling COOP/COEP?

## 20. Summary

`SharedArrayBuffer` allows multiple JavaScript contexts to access the same memory region, useful for large data processing and low-latency worker communication. In return, the application must manage race conditions and synchronize using appropriate `Atomics` operations. In standard web contexts, SAB requires a cross-origin isolated environment; verify status using `window.crossOriginIsolated`.

To enable isolation, typically configure COOP `same-origin` and COEP `require-corp` or `credentialless` on the document response, while ensuring cross-origin resources comply with CORS/CORP according to request mode. COOP can affect popups and OAuth; COEP can block CDNs, fonts, iframes, or third-party SDKs. Inventory integrations, test on target browsers, and prepare an `ArrayBuffer`/transfer fallback before broad rollout. Shared memory should only be shared with controlled contexts, and sensitive operations still require application/backend checks.
