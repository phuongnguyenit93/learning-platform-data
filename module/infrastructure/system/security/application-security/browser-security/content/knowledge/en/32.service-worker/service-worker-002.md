# Worker scope: the URL range controlled by a Service Worker

A Service Worker is a background worker built on an event-driven model. It can receive events such as `install`, `activate`, `fetch`, and `message`, enabling resource caching or offline experiences. A website may host multiple pages and sub-applications, so you must precisely define which pages a given Service Worker controls.

`Worker scope` is the URL range attached to a Service Worker registration. When the browser creates or navigates a client, it looks up the registration with a matching scope to determine which worker can control that client. Scope therefore determines which pages receive a controller and which fetch events originate from controlled clients.

Scope is a critical architectural and security configuration. If set too broadly, a worker can affect more pages than intended; if set too narrowly, part of the application will go uncontrolled and offline features may behave inconsistently.

## Learning objectives

After this lesson, you will be able to:

- Explain worker scope and the relationship between scope, script URL, and registration.
- Determine the default scope from the Service Worker file location.
- Register a worker with an explicit scope using `navigator.serviceWorker.register()`.
- Understand URL matching rules and the effect of a trailing slash in the path.
- Use `Service-Worker-Allowed` to expand the scope limit when genuinely needed.
- Distinguish the client's scope from the URL of a request handled inside a fetch event.
- Explain how multiple registrations with overlapping scopes are selected.
- Handle open pages, controllers, `clients.claim()`, and navigation after registration.
- Design safe scopes for applications deployed under a subpath, multiple same-origin apps, and reverse proxies.
- Test registration, scope, and controller using DevTools.

## 1. What is worker scope?

A registration binds a Service Worker script to a scope URL. The scope defines which document URLs the registration can control.

Example website:

~~~text
https://example.test/
├── index.html
├── account/
│   ├── index.html
│   └── settings.html
└── shop/
    ├── index.html
    └── checkout.html
~~~

If a worker registers with scope `https://example.test/shop/`, pages under `/shop/` can be controlled by that registration once the worker is active and eligible clients are assigned a controller.

Pages under `/account/` fall outside this scope and will not be controlled by the `/shop/` registration.

### 1.1 Scope belongs to the registration

A registration holds key properties:

- `scope`: the scope URL.
- `installing`: the worker currently installing, if any.
- `waiting`: the worker that has installed and is waiting to activate, if any.
- `active`: the currently active worker, if any.

Scope is not a variable inside the worker file, nor is it an automatic filter on every URL the worker can fetch. It is the client range bound to the registration.

### 1.2 Scope is not a security sandbox between same-origin applications

SOP still applies per origin. Two applications sharing the same scheme, hostname, and port still belong to the same origin, even if they have different Service Worker scopes.

Scope helps select which worker controls a client. It does not create a security boundary equivalent to a separate origin, does not isolate cookies or IndexedDB, and does not prevent same-origin JavaScript from accessing resources permitted by SOP.

If two applications have different trust levels, consider separating origins. Do not rely on scope to isolate sensitive data between same-origin applications.

## 2. Relationship between script URL and scope

When registering a Service Worker, the application passes the script file's URL and can optionally pass a scope:

~~~js
navigator.serviceWorker.register("/shop/sw.js", {
  scope: "/shop/"
});
~~~

The two values have distinct meanings:

- `scriptURL` specifies which JavaScript file is loaded as the Service Worker.
- `scope` specifies which client URLs the registration is allowed to control.

The script URL and scope do not have to share the exact same path. However, by default, the scope cannot be broader than the path limit of the script's location. The `Service-Worker-Allowed` header can change this maximum limit.

### 2.1 Default scope

If the `scope` option is omitted, the browser uses the directory containing the Service Worker script as the default scope.

Examples:

| Script URL | Default scope |
|---|---|
| `https://example.test/sw.js` | `https://example.test/` |
| `https://example.test/shop/sw.js` | `https://example.test/shop/` |
| `https://example.test/assets/sw.js` | `https://example.test/assets/` |
| `https://example.test/app/workers/sw.js` | `https://example.test/app/workers/` |

Common pitfall: the default scope is derived from the script URL's location, not the directory of the page calling `register()`.

For example, the page `/shop/index.html` calls `register("/assets/sw.js")`. If no scope is specified, the default registration only has scope `/assets/`, not automatically `/shop/`.

### 2.2 Relative or absolute paths?

The script and scope URLs are resolved according to the browser's URL resolution rules. Relative paths can produce different results if the registration code is called from pages with different base URLs.

Example:

~~~js
// URL relative to the current page
navigator.serviceWorker.register("./sw.js", {
  scope: "./"
});

// URL relative to the origin root
navigator.serviceWorker.register("/shop/sw.js", {
  scope: "/shop/"
});
~~~

For applications reliably deployed under a subpath, site-relative paths like `/shop/sw.js` and `/shop/` are usually easier to review because they do not depend on which page performs the registration.

If the application has a `<base>` tag, check the actual base URL because it can affect how relative URLs are resolved.

### 2.3 Script URL must be same-origin and use a secure context

A Service Worker can only be registered in a secure context, typically HTTPS. `localhost` and certain loopback addresses are exceptions for development.

The script URL and scope must be same-origin with the registering page. A page at `https://app.example.test` cannot register a worker script from `https://cdn.example.test/sw.js` as a standard cross-origin Service Worker.

The worker file must be served with a valid JavaScript MIME type. Redirects, an incorrect MIME type, an invalid URL, or an invalid response can all cause registration to fail.

CORS cannot be used to turn a cross-origin script into a valid Service Worker. The same-origin constraint still applies.

## 3. Scope matching rules

The browser matches the client's URL against the scope URL. Broadly, matching is based on the prefix of the serialized URL, and the registration with the most specific matching scope takes precedence when multiple registrations match.

This makes the trailing slash in the path very important.

### 3.1 Why use a trailing slash?

Suppose the scope is `https://example.test/app`. Because matching is by URL prefix, this scope can match all of:

- `https://example.test/app`
- `https://example.test/app/home`
- `https://example.test/application`

If the goal is to control only the `/app/` section, use the scope `https://example.test/app/` to avoid unintentionally matching `/application`.

Example table:

| Scope | Client URL | Matches by prefix? |
|---|---|---|
| `/app/` | `/app/` | Yes |
| `/app/` | `/app/home` | Yes |
| `/app/` | `/application` | No |
| `/app` | `/application` | Yes |
| `/shop/` | `/shop/cart/` | Yes |
| `/shop/` | `/account/` | No |

This is a URL prefix rule, not a segment boundary check like an OS directory comparison. Choose a scope with a trailing slash that aligns with your application boundaries.

### 3.2 Same-origin remains mandatory

A scope cannot cross to another origin. A scope is valid only if it is same-origin with the registering page.

For example, the page `https://example.test` cannot set the scope to `https://admin.example.test/` or `https://example.test:8443/`.

A different scheme, hostname, or port means a different origin.

### 3.3 Fragments do not define separate registrations

The fragment of a scope URL is not retained to identify a registration. Do not use a hash like `/app/#section` to create a separate Service Worker scope.

Design scopes using stable URL paths. Avoid embedding UI state or query parameters in the scope.

## 4. Service-Worker-Allowed: expanding maximum scope

By default, a worker script can only be registered with a scope no broader than the directory containing the script. If the script file resides at `/shop/sw.js`, the default maximum scope is `/shop/`.

If you want this script to control the entire website at `/`, the server must return the `Service-Worker-Allowed` response header on the worker file's response itself.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript
Service-Worker-Allowed: /

~~~

Then the page can register:

~~~js
navigator.serviceWorker.register("/shop/sw.js", {
  scope: "/"
});
~~~

Without the header permitting expansion, requesting a scope broader than the script path limit will fail.

### 4.1 Which response carries the header?

`Service-Worker-Allowed` must be present on the Service Worker script response. Placing this header on the registering HTML page or on another API response does not alter the script's scope limit.

Example with script `/shop/sw.js`:

- Response for `/shop/sw.js` has `Service-Worker-Allowed: /`: allows requesting the root scope.
- Response for `/shop/index.html` has that header while the worker response does not: does not expand the worker's limit.
- Worker response has `Service-Worker-Allowed: /shop/`: does not allow root scope `/`.

The header value sets the maximum permitted scope. It does not replace the `scope` option in `register()`.

### 4.2 Expand only with clear justification

A worker at `/shop/sw.js` can be permitted to control the entire origin if the server returns `Service-Worker-Allowed: /`. This is very powerful because the worker can become the controller for pages outside the shop area.

Before expanding, determine:

- Does the worker genuinely need to control pages outside the script directory?
- Which areas' navigations or requests could the worker intercept?
- Will other applications on the same origin be affected?
- Does the cache policy distinguish routes and accounts?
- Can the operations team roll back the registration if the worker has bugs?

Do not set a wide scope header just as a quick fix for a registration error.

## 5. Scope controls the client, not a fetch URL allowlist

This is a critical distinction when designing a fetch handler.

Suppose a page at `/shop/checkout/` is controlled by a worker with scope `/shop/`. This page calls:

~~~js
fetch("/api/orders/current");
~~~

The request URL is `/api/orders/current`, which is outside the `/shop/` path. Nevertheless, the fetch event can still be dispatched to the Service Worker controlling the client that initiated the request.

Scope determines which clients are controlled. It is not simply an allowlist that only lets the worker see requests whose URLs sit under the same path.

If you need to restrict how the worker handles requests, check the URL, method, mode, and destination yourself inside the fetch handler:

~~~js
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (url.origin !== self.location.origin) {
    return;
  }

  if (request.method !== "GET") {
    return;
  }

  if (!url.pathname.startsWith("/shop/assets/")) {
    return;
  }

  event.respondWith(handleShopAsset(request));
});
~~~

`handleShopAsset()` is an application-defined function. The example only illustrates a cache-handling allowlist for same-origin GETs in the assets area. It does not change the registration scope.

### 5.1 Scope and fetch handler are two separate layers

| Component | What does it decide? |
|---|---|
| Registration scope | Which client URLs can be controlled |
| Active worker | Which worker is currently active in the registration |
| `navigator.serviceWorker.controller` | The worker currently controlling the document |
| Fetch handler | How requests are handled, ignored, or responded to |
| Cache strategy | Which responses are read/written in Cache Storage |

A worker can control clients under `/shop/` while only caching certain resources under `/shop/assets/`. The caching scope is decided by code, not automatically inherited from the registration scope.

## 6. Multiple Service Worker registrations and overlapping scopes

An origin can have multiple registrations if each registration has a different scope URL.

Example:

~~~text
https://example.test/
├── sw-root.js       scope /
├── shop/
│   └── sw-shop.js   scope /shop/
└── admin/
    └── sw-admin.js  scope /admin/
~~~

If a client URL matches multiple scopes, the browser selects the registration with the most specific matching scope—meaning the longest scope URL among the matches.

Example:

| Client URL | Matching scopes | Selected registration |
|---|---|---|
| `/home` | `/` | Root worker |
| `/shop/cart` | `/` and `/shop/` | Shop worker |
| `/admin/users` | `/` and `/admin/` | Admin worker |
| `/shop/admin/report` | `/`, `/shop/` | Shop worker |

Avoid creating overlapping scopes when unnecessary. A root worker can affect sub-applications, while a more specific worker will be selected for clients inside a sub-area.

### 6.1 Registering the same scope

A scope URL identifies a registration within the corresponding storage key. If `register()` is called with the same scope, the browser updates the existing registration with the new script URL and options instead of creating a parallel registration for the same scope.

If you need to change the scope, design a process to register the new scope and unregister the old registration once no clients depend on it. Do not assume editing the scope string for an existing registration will automatically change the registration key.

### 6.2 Separating applications by subpath

Suppose one origin serves two applications:

~~~text
https://portal.example.test/
├── customer/
└── staff/
~~~

You can use:

~~~js
navigator.serviceWorker.register("/customer/sw.js", {
  scope: "/customer/"
});

navigator.serviceWorker.register("/staff/sw.js", {
  scope: "/staff/"
});
~~~

Each application has its own worker. However, they are still same-origin, so cookies, storage, and same-origin privileges may still be shared under browser rules.

If two applications require true security isolation, use separate subdomains or origins and design authentication, cookies, and CORS accordingly.

## 7. Scope and the page control lifecycle

A successful registration does not mean the current page immediately has a controller.

The states a worker typically goes through:

~~~text
register()
   |
   v
installing
   |
   v
installed / waiting
   |
   v
activating
   |
   v
activated
   |
   v
controller of matching clients
~~~

A page already open before the worker is installed may not be controlled right away. Normally, the next navigation to a URL within scope will be controlled by the active worker.

### 7.1 Checking the controller

In the page:

~~~js
if (navigator.serviceWorker.controller) {
  console.log("Page is controlled");
} else {
  console.log("Page does not have a controller yet");
}
~~~

To listen for controller changes:

~~~js
navigator.serviceWorker.addEventListener("controllerchange", () => {
  console.log("Page controller changed");
});
~~~

`navigator.serviceWorker.ready` resolves to a registration with an active worker matching the page. It does not mean every request on the page is cached or every API fetch will succeed.

### 7.2 clients.claim()

An active worker can call `clients.claim()` in the activate event to take control of existing clients within the matching scope:

~~~js
self.addEventListener("activate", event => {
  event.waitUntil(self.clients.claim());
});
~~~

This can cause already-open pages to receive a controller without reloading. However, test carefully because the current page may not be designed to work with the new worker version.

### 7.3 skipWaiting and claim do not change scope

`skipWaiting()` affects when a waiting worker is activated. `clients.claim()` affects which eligible clients are claimed by the active worker.

Neither API expands or narrows the registration scope. Scope remains determined by the registered registration.

### 7.4 unregister does not immediately disconnect current clients

`registration.unregister()` requests unregistration so that subsequent navigations no longer use that registration. Clients currently controlled by the worker may continue using it until they unload.

If you need to remove a worker from a running application:

1. Call unregister on the right registration.
2. Handle caches owned by the worker if needed.
3. Navigate or reload clients according to plan.
4. Verify no unintended old registrations remain.

Do not delete all caches or unregister every registration on the origin if other applications on the same origin depend on them.

## 8. Designing scope for apps deployed under a subpath

An application may run at the root in local development but be deployed under a prefix such as `/portal/` or `/customer/app/`. If `/` is hardcoded as the scope, the worker could control more broadly than intended.

Example:

~~~text
Local:
http://localhost:5173/

Production:
https://example.test/portal/
~~~

If the worker is served at `/portal/sw.js`, register it as:

~~~js
navigator.serviceWorker.register("/portal/sw.js", {
  scope: "/portal/"
});
~~~

Do not use `scope: "/"` unless the application genuinely owns the entire origin and the server permits the corresponding maximum scope.

### 8.1 Reverse proxy and base path

When deploying behind a reverse proxy, verify:

- The public URL seen by the browser.
- The worker script URL after rewrites.
- The scope requested by `register()`.
- The `Service-Worker-Allowed` header on the script response.
- Redirects from the script URL.
- Whether SPA fallback returns HTML instead of JavaScript for the worker URL.

A server might return `index.html` for any non-existent route. If `/portal/sw.js` falls back to HTML, worker registration will fail due to an incorrect MIME type or invalid script content.

### 8.2 Build output and asset path

Build tools may place the worker in the public, assets, or root directory. The script path must point to the actual deployed file.

Do not inspect only the source code. Open the worker URL in the deployed environment and verify:

- Response status.
- JavaScript Content-Type.
- Redirect chain.
- Service-Worker-Allowed response header.
- Correct version of the script contents.

## 9. Security when choosing scope

A Service Worker can intercept navigations and fetches from the clients it controls. A buggy or altered worker can broadly impact the application.

### 9.1 Least privilege

Choose the smallest scope that satisfies functionality. For example, a shop app placed under `/shop/` should use `/shop/` if it does not need to control other pages.

A root scope `/` has origin-wide impact. If a website hosts an admin panel, customer portal, legacy app, and marketing site on the same origin, a root worker can cause unintended interactions.

### 9.2 Controlling the script URL

Do not take the worker URL from a query string, localStorage, API response, or untrusted input and pass it directly into `register()`.

Unsafe example:

~~~js
const scriptURL = new URLSearchParams(location.search).get("worker");
navigator.serviceWorker.register(scriptURL);
~~~

An attacker could try to make the application register an unwanted script. Hardcode the script URL in code or pull it from controlled configuration.

A CSP with the `worker-src` directive helps restrict worker sources. If the site enforces Trusted Types, `register()` is also an injection sink that may require a `TrustedScriptURL` per the page's policy.

### 9.3 Scope does not replace authorization

A worker scope only decides which clients are controlled. It does not grant permission to read account data, authenticate users, or replace server-side authorization.

Do not use pathname checks inside the worker as the sole authorization mechanism. The server must authenticate and authorize every sensitive request.

### 9.4 Avoid caching personal data in a broad scope

If a root worker handles both public and private pages, classify requests carefully. Do not cache account responses or responses containing tokens just because the request originated from an in-scope client.

A broad scope increases the number of clients and requests a worker can affect. This increases the complexity of cache invalidation, logout, and account switching.

## 10. Inspecting scope with JavaScript

You can list registrations visible to the current origin:

~~~js
async function inspectRegistrations() {
  if (!("serviceWorker" in navigator)) {
    return [];
  }

  const registrations = await navigator.serviceWorker.getRegistrations();

  return registrations.map(registration => ({
    scope: registration.scope,
    activeScript: registration.active?.scriptURL ?? null,
    installingScript: registration.installing?.scriptURL ?? null,
    waitingScript: registration.waiting?.scriptURL ?? null
  }));
}

inspectRegistrations().then(console.table);
~~~

You can find the registration matching a client URL:

~~~js
const registration =
  await navigator.serviceWorker.getRegistration(location.href);

console.log(registration?.scope ?? "No matching registration");
~~~

This is an inspection tool for registrations. Do not use it to automatically delete registrations whose owner is unknown.

### 10.1 Inspecting scope and controller

~~~js
console.log({
  controllerScript: navigator.serviceWorker.controller?.scriptURL ?? null
});

navigator.serviceWorker.ready.then(registration => {
  console.log({
    scope: registration.scope,
    activeScript: registration.active?.scriptURL ?? null
  });
});
~~~

`registration.scope` shows the registration's scope. `controller.scriptURL` shows the script of the worker currently controlling the document. The two values serve different roles.

## 11. Testing with DevTools

In Chrome or a Chromium-based browser, open DevTools and look for Application → Service Workers. Depending on the browser, panel names or locations may differ.

Inspect:

- Script URL.
- Scope URL.
- Installing, waiting, or activated state.
- Whether the current page has a controller.
- Whether the registration is updating or blocked.
- Which worker receives fetch events.
- Which caches belong to the application.

In the Network panel:

1. Enable Preserve log.
2. Reload the page within scope.
3. Inspect the document and subresource requests.
4. Check requests marked as served by the Service Worker if the browser supports it.
5. Compare the page URL against the scope.
6. Check the script response and Service-Worker-Allowed header.

In the Console:

~~~js
navigator.serviceWorker.controller?.scriptURL;
~~~

and:

~~~js
(await navigator.serviceWorker.getRegistrations())
  .map(registration => registration.scope);
~~~

### 11.1 Minimum test matrix

| Client URL | Expected scope | Observed result needed |
|---|---|---|
| `/shop/` | `/shop/` | Controlled after activation/appropriate navigation |
| `/shop/cart` | `/shop/` | Controlled |
| `/shopper/` | `/shop/` | Not controlled |
| `/account/` | `/shop/` | Not controlled |
| `/shop/assets/app.js` | Controlled `/shop/` client | Fetch event can fire even though the asset path is a separate request URL |
| `/shop/` | Root and `/shop/` both match | More specific scope `/shop/` is selected |

Do not test only the home page. Test boundary paths like `/shopper/` to catch a scope missing a trailing slash.

## 12. Common configuration errors

### 12.1 Setting scope broader than the script location

Script is at `/assets/sw.js` but registers with scope `/`. Without an appropriate Service-Worker-Allowed header, registration fails.

Fix by using a narrower scope or moving the script to a suitable location. Only use the header to widen scope when there is a reviewed requirement.

### 12.2 Confusing scope with the registering page

Page `/shop/index.html` registers `/assets/sw.js` and assumes the worker defaults to controlling `/shop/`. The actual default scope follows the script's directory `/assets/`.

Specify the scope explicitly and verify with `registration.scope`.

### 12.3 Missing trailing slash

Scope `/app` can also match `/application` due to URL prefix matching. Use `/app/` if you want to restrict to the app area.

### 12.4 Using root scope for a sub-application

An app lives only under `/portal/` yet registers `/`. The worker can control other pages on the same origin.

Choose scope `/portal/` and only expand when there is a site-wide design.

### 12.5 Assuming scope filters request URLs

An in-scope page calling an API outside the scope path still triggers fetch events on the worker controlling the client. If you want to restrict request handling, check the URL in the fetch handler.

### 12.6 Forgetting the current page's controller

Registration succeeded, yet the current page still has no controller. Check the active state, navigate again, or use clients.claim() when required by the design.

### 12.7 Multiple overlapping registrations

A root worker and an app worker matching together can make it hard for developers to tell which worker controls a page. List registrations, pick scopes with clear ownership, and avoid unnecessary overlap.

### 12.8 Header placed on the wrong response

Service-Worker-Allowed must be on the worker script's response. Placing it on the HTML page does not widen the limit.

### 12.9 Server fallback returning HTML for the worker file

A worker URL returning status 200 with an HTML body is still not a valid script. Check the MIME type and response body in production.

### 12.10 Treating scope as a security boundary between sub-apps

Two applications on the same origin still share many origin-scoped permissions and data. Use separate origins if strong isolation is required.

## 13. Worker scope deployment workflow

Before releasing:

1. Map out the website's public URL structure.
2. Identify which clients/pages need to be controlled by a Service Worker.
3. Place the worker file in a clear, stable location.
4. Choose the smallest scope that meets the requirements.
5. Use a trailing slash to express path boundaries.
6. Configure Service-Worker-Allowed only when widening beyond the script directory is necessary.
7. Verify the script URL, MIME type, HTTPS, and redirects.
8. Verify registration.scope and controller on boundary routes.
9. Verify the fetch handler filters URLs, methods, and destinations appropriately.
10. Check for overlapping registrations on the same origin.
11. Test updates, waiting workers, reloads, and rollbacks.
12. Monitor errors after deployment and maintain a way to unregister old registrations.

Each registration should have a single owner and a scope documented in deployment notes.

## 14. Practice exercises

Perform these on localhost or an HTTPS origin you control. Do not register workers on third-party websites.

### Exercise 1: Observe the default scope

Create a worker at `/lab/sw.js`. Register without passing a scope. Read `registration.scope` and explain why the result is `/lab/`.

### Exercise 2: Narrow the scope

Create a worker at `/sw.js` and register with scope `/lab/`. Verify that `/lab/index.html` is controlled while `/account/index.html` is not controlled.

### Exercise 3: Test prefix and trailing slash

Register scope `/app` and then `/app/`. Test URLs `/app/home` and `/application/home`. Record which registration matches.

### Exercise 4: Expand with Service-Worker-Allowed

Place the script at `/lab/sw.js` and request scope `/`. Observe that registration fails when the header is missing. Add `Service-Worker-Allowed: /` to the worker script response and retry.

### Exercise 5: Multiple overlapping registrations

Create a root scope `/` and a scope `/shop/` with two different scripts. Visit `/shop/cart` and `/about`. Identify the selected registration via `controller.scriptURL`.

### Exercise 6: Scope and fetch URL

Create a `/shop/` page controlled by a worker. From that page, fetch `/api/status`. Observe the fetch event in the worker even though the request URL is outside `/shop/`. Then restrict the handler by pathname yourself.

### Exercise 7: Subpath deployment

Build the app into `/portal/`. Register the worker at `/portal/sw.js` with scope `/portal/`. Verify the reverse proxy, MIME type, response headers, and pages outside `/portal/`.

## 15. Worker scope review checklist

- [ ] Listed public URLs the worker needs to control.
- [ ] Script URL is same-origin with the registering page.
- [ ] Website runs in a secure context.
- [ ] Script response has a valid JavaScript MIME type.
- [ ] Scope is explicitly specified when the app is deployed under a subpath.
- [ ] Default scope is understood to follow the script's directory.
- [ ] Scope uses a trailing slash aligned with path boundaries.
- [ ] Scope is not broader than actually needed.
- [ ] Service-Worker-Allowed is placed on the script response when needed.
- [ ] Header value only widens up to the reviewed level.
- [ ] Client scope is distinguished from request URLs inside the fetch handler.
- [ ] Fetch handler has an appropriate allowlist for origin, method, and path.
- [ ] Overlapping registrations and longest matching scope have been checked.
- [ ] Controller, clients.claim, and post-activation navigation have been verified.
- [ ] Updates, unregistration, and open tabs have been tested.
- [ ] Scope is not treated as a security boundary between same-origin applications.
- [ ] CSP worker-src and script sources are controlled.
- [ ] Tested on production paths, reverse proxies, and CDNs.

## 16. Self-check questions

**1. What is worker scope?**

It is the scope URL bound to a registration, determining which client URLs a Service Worker can control.

**2. Where is the default scope derived from?**

From the directory containing the Service Worker script, not the directory of the page calling register().

**3. What is the default scope of a script at /shop/sw.js?**

`/shop/`.

**4. What is Service-Worker-Allowed used for?**

It allows the server to expand the maximum scope limit beyond the directory containing the script. The header must be in the Service Worker script's response.

**5. Why use /app/ instead of /app?**

Because scope matching is by URL prefix; /app can match /application. A trailing slash helps represent the intended path boundary.

**6. Does scope filter all fetch URLs by path?**

No. Scope determines which clients are controlled. Fetches from that client can have request URLs outside the scope path; the fetch handler must filter them itself if needed.

**7. What happens if multiple scopes match one client?**

The browser chooses the registration with the most specific matching scope, i.e., the longest scope URL among the matching scopes.

**8. Does a successful registration mean the current page already has a controller?**

Not necessarily. The current page may require a navigation/reload; an active worker can use clients.claim() to claim eligible clients.

**9. Does a separate scope isolate two same-origin applications?**

No. They remain same-origin and can share cookies, storage, and same-origin privileges.

**10. When is Service-Worker-Allowed needed?**

When the script resides in a subdirectory but the application genuinely needs a broader scope than that directory, and the server has permitted the appropriate maximum range.

## Remember

Worker scope determines which client URLs are controlled by a Service Worker registration. The default scope follows the directory containing the script; expanding it requires Service-Worker-Allowed on the script's response. Matching is based on URL prefixes, so choose paths and trailing slashes carefully. Scope is not an allowlist for all fetch requests and does not create a security boundary between same-origin applications. Choose the smallest scope, check for overlapping registrations, and verify the controller on actual URLs.

## References

- [MDN: ServiceWorkerContainer.register()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register)
- [MDN: Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers)
- [MDN: Service-Worker-Allowed header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Service-Worker-Allowed)
- [MDN: ServiceWorkerRegistration.scope](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/scope)
- [W3C: Service Workers specification](https://www.w3.org/TR/service-workers/)
