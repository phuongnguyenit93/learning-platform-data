# Service worker test

Service worker testing is the process of verifying that a worker is registered under the proper origin and scope, transitions states properly, handles requests and messages strictly as designed, and does not leak data through caching or background tasks. A service worker runs in a separate context without a DOM, can be woken up by the browser when events arrive even while no page is open, and has authority to intercept requests within its scope of control. Consequently, a bug in a worker can affect multiple pages or subsequent visits.

In browser security, service workers are commonly used for offline support, resource caching, push notifications, and background synchronization. These features introduce additional data-processing paths: requests pass through `fetch` handlers, responses are stored in Cache Storage, messages arrive from pages or other workers, and new versions can replace older workers while multiple tabs remain open.

The goal of service worker testing is to prove that these boundaries are properly enforced. Testing must cover normal behavior, error conditions, version updates, and untrusted inputs. A service worker that works properly on first install can still introduce security vulnerabilities when caching personal data, processing page-supplied URLs, or activating a new version while older clients are still running.

## Within what boundaries does a service worker run?

A service worker is a script running in a browser-managed worker environment. It cannot directly access `window`, the DOM, or `localStorage`; instead, it communicates with page clients via messaging and uses appropriate APIs such as `fetch`, Cache Storage, and IndexedDB. A service worker is bound to a specific origin and scope.

~~~mermaid
flowchart TD
    Page[Page in origin] -->|register and postMessage| Reg[ServiceWorkerRegistration]
    Reg --> SW[Service worker]
    SW -->|fetch event| Net[Network]
    SW -->|Cache API| Cache[Cache Storage]
    SW -->|IndexedDB| DB[IndexedDB]
    SW <-->|Client message| Other[Other pages or clients in scope]
    SW -->|push / sync event if supported| BG[Background tasks]
~~~

Boundary points to note:

- **Origin:** a worker controls only resources and clients within its own origin. A page on another origin cannot register a worker to hijack content on this origin.
- **Scope:** scope determines which URLs the worker can control. By default, scope is the directory containing the worker script file; the `Service-Worker-Allowed` response header can allow a broader scope.
- **Secure context:** registering a service worker requires a secure context. HTTPS is the standard deployment approach; `localhost` and loopback are treated by browsers as trustworthy environments for development.
- **Lifecycle:** a worker can be terminated when idle and restarted on events. Do not rely on global variables to maintain long-lived state.
- **Client:** a page has `navigator.serviceWorker.controller` only when controlled by a worker. The first page load after registration may not yet be controlled until the next navigation, unless the worker explicitly calls `clients.claim()`.

Service workers do not bypass the Same-Origin Policy or CORS. Cross-origin requests made by a worker remain subject to standard fetch and CORS rules. An `opaque` response from a `no-cors` request does not allow the worker to read status or headers; think carefully before placing such responses into a cache.

## Checking registration and scope

Worker registration is typically performed from a page:

~~~javascript
if ('serviceWorker' in navigator) {
  window.addEventListener('load', async () => {
    try {
      const registration = await navigator.serviceWorker.register('/sw.js', {
        scope: '/'
      });

      console.info('Service worker registration state', {
        scope: registration.scope,
        active: registration.active?.state ?? null
      });
    } catch (error) {
      // Do not write tokens or URLs with sensitive data to logs.
      console.error('Service worker registration failed', error.name);
    }
  });
}
~~~

During review, verify:

1. The worker script is loaded from the expected origin and over HTTPS in deployed environments.
2. The script URL, scope, and `Service-Worker-Allowed` response header do not expand privileges unintentionally.
3. The worker file is served with an appropriate JavaScript MIME type; a login HTML page or error page must not be mistakenly served with a success status.
4. The registration route does not redirect to another origin and does not depend on a user-controlled path.
5. Pages outside the scope are not controlled by the worker; pages inside the scope are controlled as designed once the lifecycle completes.

For example, a worker at `/app/sw.js` can by default control only URLs under `/app/`. To allow that worker to control `/`, the server must permit the broader scope with `Service-Worker-Allowed: /`. Review must confirm this expansion is intentional, because it increases the number of routes a fetch handler can affect.

Do not confuse `registration.scope` with the script file URL. The script determines which code runs; the scope determines which clients the worker can control. The two values can differ and must be verified separately.

## Testing lifecycle and updates

The standard lifecycle of a new worker comprises these main states:

~~~mermaid
stateDiagram-v2
    [*] --> parsed: Script loaded and parsed
    parsed --> installing: install event
    installing --> installed: Installation succeeded
    installed --> activating: No old worker blocking or skipWaiting
    activating --> activated: activate completed
    parsed --> redundant: Script error
    installing --> redundant: install failed
    activating --> redundant: activate failed
    activated --> redundant: Worker replaced or unregistered
~~~

During `install`, the worker typically prepares initial caches. During `activate`, the worker may clean up previous-version caches and perform migrations. A new worker may remain in the `waiting` state while an older worker still controls open tabs.

Properties to observe on `ServiceWorkerRegistration` include `installing`, `waiting`, `active`, `scope`, `updateViaCache`, and the `updatefound` event. On the `ServiceWorker` object, common states are `installing`, `installed`, `activating`, `activated`, and `redundant`.

Test the following scenarios:

- First install: the worker installs and activates successfully; required caches are fully populated.
- Install failure: for example, a URL in `cache.addAll()` returns an error. The new worker must be discarded and the old worker must continue operating if present.
- Activate failure: the worker must not be marked active successfully if migration or cache cleanup fails.
- Existing tabs open: the new worker may remain `waiting`; the application must handle update notifications and version-switch timing cleanly.
- Worker update: modify script contents, imports, or related resources to verify the browser detects the new version.
- Unregister: registration is removed, but Cache Storage and IndexedDB are not deleted automatically. Testing must verify a separate data cleanup policy.

`skipWaiting()` allows a waiting worker to transition to activation sooner. `clients.claim()` allows an active worker to take control of matching open clients. Both APIs are useful for rapid updates, but they can cause pages running older code to be controlled by a new worker with a different cache or messaging protocol. Test compatibility between page and worker versions, especially when changing cache schemas, message APIs, or asset paths.

Do not assume `registration.update()` means the new worker is already active and controlling the page. Observe `updatefound`, `installing`/`waiting`/`active` states, `controllerchange`, and perform navigation or reload as designed.

## Testing fetch handlers and request scope

The fetch handler is one of the most critical security surfaces. A worker can return responses from cache, hit the network, redirect, or serve offline fallbacks. An overly broad handler can accidentally cache personal responses, serve data to the wrong user, or turn a user-controlled URL into a background request.

Example of a cache-first worker explicitly restricted to specific same-origin static resources:

~~~javascript
const CACHE_NAME = 'site-static-v3';
const STATIC_PATHS = new Set([
  '/assets/app.css',
  '/assets/app.js',
  '/assets/logo.svg'
]);

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll([...STATIC_PATHS]);
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== 'GET') return;
  if (url.origin !== self.location.origin) return;
  if (!STATIC_PATHS.has(url.pathname)) return;
  if (url.search) return;
  if (request.cache === 'no-store') return;
  if (request.headers.has('Authorization')) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request);
    if (cached) return cached;

    const response = await fetch(request);
    const cacheControl = response.headers.get('Cache-Control') || '';
    const isPrivate = /\b(private|no-store)\b/i.test(cacheControl);

    if (response.status === 200 && response.type === 'basic' && !isPrivate) {
      await cache.put(request, response.clone());
    }

    return response;
  })());
});
~~~

This example intentionally caches only a known list of static paths. It ignores non-GET requests, cross-origin requests, `no-store` requests, and requests with an `Authorization` header. It also skips storing responses with `Cache-Control: private` or `no-store`, and caches only same-origin responses of type `basic`.

This is an illustrative pattern, not a caching policy suited to every application. If an application uses cookies for authentication, requests will not necessarily carry an `Authorization` header; therefore, the path allowlist must still exclude APIs, account pages, personalized responses, and any routes containing per-user data. Do not rely on a single simple condition to infer that a response is public.

### Essential fetch tests

| Input | Expected result |
|---|---|
| GET to an allowlisted static asset | Worker may serve from cache or network per chosen strategy |
| POST, PUT, DELETE | Not placed into static cache; handled via original request or dedicated handler |
| Request to `/api/profile` | Not cached if it contains personal data or depends on a session |
| Cross-origin request | Not cached per the example's same-origin rule; CORS still enforced by the browser |
| `Cache-Control: private` or `no-store` response | Not written to Cache Storage |
| URL with unusual query string | Must not expand allowlist via prefix-only checks; must match normalized route |
| Error response or unexpected redirect | Not cached per policy; error handling must not leak data |

Do not use `url.pathname.startsWith('/assets')` as the sole allowlist if similar-looking routes or differing path normalizations exist. Match exact paths or use tested routing rules. For cache keys containing query strings, the Cache API treats queries as part of the request by default; options that ignore queries can cause different variants to share a response and mix data.

## Testing Cache Storage and cache poisoning

Cache Storage differs from the browser's HTTP cache. It is manipulated directly by the service worker and can persist across tab close/reopen cycles. A cached response can continue being served even after the server has changed if update and invalidation strategies are flawed.

Check the following points:

- Caches contain only authorized resources and never store personal pages, sensitive APIs, tokenized responses, or session-dependent data.
- Cache names are explicitly versioned; `activate` deletes only caches in the application's namespace and does not delete caches of other applications on the same origin.
- Error responses, cross-origin responses, or responses unverified against policy are not cached.
- Untrusted queries, headers, or messages are not used to select cache keys or overwrite responses for other users.
- Old caches are cleaned up after updates; new caches are fully populated before the new worker activates.
- Logout, account switching, or privilege revocation enforces an appropriate sensitive-data cleanup policy.

Cache poisoning can happen when a worker stores a response constructed from untrusted input or when cache keys fail to distinguish variants properly. For example, a handler using `ignoreSearch: true` on `/api/profile` may ignore query parameters distinguishing accounts or languages. A handler that caches every GET response may store a personalized HTML page and serve it later to another user on the same browser profile.

Do not treat Cache Storage as a secret vault. Same-origin scripts can potentially read cached data; XSS within the application can leverage same-origin access to read or tamper with stored data. Sensitive data should be kept out of offline storage whenever possible; if unavoidable, design proper encryption, lifecycle, and key management, while assessing the risk of XSS reading data while the application runs.

## Testing messages between pages and workers

Pages and service workers commonly use `navigator.serviceWorker.controller.postMessage()` to communicate. A message event is not automatically trustworthy merely because it originates from a same-origin page. If the page suffers from XSS or hosts untrusted controllable content, it can send forged messages instructing the worker to perform actions.

Example of a handler supporting only a non-sensitive build version query:

~~~javascript
const BUILD_VERSION = '3.2.0';
const APP_ORIGIN = self.location.origin;

self.addEventListener('message', (event) => {
  let sourceUrl;
  try {
    if (!event.source || !('url' in event.source)) return;
    sourceUrl = new URL(event.source.url);
  } catch {
    return;
  }

  const scopeUrl = new URL(self.registration.scope);
  if (sourceUrl.origin !== APP_ORIGIN) return;
  if (!sourceUrl.pathname.startsWith(scopeUrl.pathname)) return;

  const message = event.data;
  if (!message || typeof message !== 'object') return;
  if (message.type !== 'GET_BUILD_VERSION') return;

  const port = event.ports[0];
  if (!port) return;

  port.postMessage({
    type: 'BUILD_VERSION',
    version: BUILD_VERSION
  });
});
~~~

In production, catch errors when parsing `event.source.url`, validate the full schema, and explicitly verify supported source types. The example above only demonstrates restricting origin and message type. Origin checking alone is insufficient to prove a message is safe: a same-origin page may still suffer from XSS. Do not expose generic commands like `EXECUTE`, `FETCH_URL`, `READ_COOKIE`, or `DELETE_ALL_DATA` without tightly controlled permissions and business conditions.

Message test cases:

1. A schema-compliant message from an authorized page receives a properly formatted response.
2. Messages with missing fields, wrong types, excessive lengths, or abnormally deep nesting are rejected safely.
3. Messages with unsupported types do not trigger privileged actions.
4. Messages from out-of-scope clients or invalid sources are not processed as trusted requests.
5. The worker does not return tokens, personal data, or cached data to arbitrary same-origin clients without separate authorization checks.
6. Multiple tabs sending messages concurrently do not receive another tab's response or state.

When using `MessageChannel`, verify that the worker responds only over the corresponding port and closes the port when finished. Never use a single global variable to pair requests and responses across multiple tabs.

## Testing offline mode and navigation fallbacks

Offline support must be tested separately for navigations and subresources. A fallback page is useful when the user loses connectivity, but an HTML fallback should never be returned for all requests because APIs or POST requests might misinterpret it as success.

Verify:

- Online GET navigations load the live document from the server.
- Offline GET navigations serve a user-facing fallback containing no stale personal data.
- Offline API requests return errors conforming to the API contract; never return an offline HTML page with status 200 when the client expects JSON.
- POST or state-changing methods are not replayed automatically unless the design uses idempotency keys and a safe retry mechanism.
- Requests with queries or headers affecting content do not share a cache with other requests.
- Fallbacks do not disclose private route details, account names, or data saved from previous sessions.

If the worker uses navigation preload, test preload success, timeout, and error responses. Navigation preload can reduce latency by starting the network request in parallel with worker boot; the handler must pick the right response and avoid triggering duplicate unintended writes.

## Testing push notifications and background tasks

If the application uses the Push API, push events are delivered to the service worker even when no page is open. Review the payload as untrusted input: parse JSON safely, enforce size limits, and never render arbitrary content as HTML.

For `notificationclick`, verify that the target URL is normalized and restricted to allowed origins/routes. Never let a push payload direct the worker to open an arbitrary URL or navigate the user to a phishing site. If using Background Sync, verify bounded retries, idempotency of operations, and appropriate expiration for queued data.

Push subscriptions contain endpoints and keys that must be protected. Do not write subscriptions, push endpoints, or sensitive payloads to public logs. When a user logs out or revokes permissions, verify the application handles subscriptions and queued data according to documented policy.

## Testing updates and version consistency

A characteristic risk of service workers is that the page and the worker can run two different versions simultaneously. For example, an older page sends a v1 message schema while the new worker accepts only v2; or the new worker deletes old caches while an older tab still needs old assets.

Test these scenarios:

- Tab A is open using worker v1; Tab B triggers an update to v2.
- Worker v2 installs but waits because v1 still controls clients.
- The user chooses to update immediately and v2 calls `skipWaiting()`/`clients.claim()`.
- The older tab sends messages, requests, or asset references using the v1 protocol after v2 becomes active.
- Cache v1 is retained or deleted per compatibility policy; resources still needed by older clients are not deleted prematurely.
- An update fails midway and the browser continues running the old worker.

A safe design typically maintains a transition compatibility window: the new worker understands older messages for as long as needed, caches are versioned, and old caches are removed only when no dependent clients remain. If immediate cutover is required, enforce a reload mechanism and clearly notify the user.

The registration's `updateViaCache` property affects how the browser uses HTTP caching when checking the worker script and imported scripts. Common values are `imports` (default), `all`, and `none`. Deployment testing must verify that the browser detects new scripts under actual settings, CDNs do not serve stale workers unexpectedly, and imported files do not drift out of version sync.

## Testing with DevTools

In Chrome DevTools, open the Application tab and select Service Workers. There you can observe script URL, scope, state, update time, running worker, and actions such as Update, Skip waiting, or Unregister.

Select Cache Storage to inspect cache names, request keys, and stored responses. Select Storage to check related data in the origin. Use Network to determine which requests were handled by the worker, which went straight to the network, and whether responses originated from the service worker. When testing offline behavior, enable Offline mode in DevTools or use automation's offline emulation.

Useful actions:

- **Update:** instructs the browser to check for a new script version.
- **Unregister:** deletes the registration; this action does not automatically delete Cache Storage or IndexedDB.
- **Skip waiting:** instructs a waiting worker to transition to `activate` early; use only while testing update behavior.
- **Offline:** verifies fallbacks and caches work when network connectivity is cut.
- **Update on reload:** development convenience that checks for new workers on every reload; should not be treated as production behavior.

After testing, restore browser state and clear test profiles if they contain test data that should be removed. Do not use Unregister as the sole verification that data has been wiped.

## Automating tests with Playwright

Playwright can test registration, scope, controller state, and offline behavior. The following example assumes the application self-registers `/sw.js` upon visiting `/sw-test/` and the worker controls scope `/`:

~~~javascript
import { test, expect } from '@playwright/test';

test('registers a worker with the expected scope', async ({ page }) => {
  await page.goto('/sw-test/');

  const registration = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.ready;
    return {
      scope: reg.scope,
      activeState: reg.active?.state ?? null
    };
  });

  expect(registration.scope).toBe('https://app.example.test/');
  expect(registration.activeState).toBe('activated');

  await page.reload();
  await expect.poll(() => page.evaluate(() => Boolean(navigator.serviceWorker.controller)))
    .toBe(true);
});

test('serves an allowlisted static asset while offline', async ({ page, context }) => {
  await page.goto('/sw-test/');
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    return true;
  });
  await page.reload();

  const warmResult = await page.evaluate(async () => {
    const response = await fetch('/assets/app.js');
    return { ok: response.ok, body: await response.text() };
  });
  expect(warmResult.ok).toBe(true);

  await context.setOffline(true);
  const offlineResult = await page.evaluate(async () => {
    try {
      const response = await fetch('/assets/app.js');
      return { ok: response.ok, body: await response.text() };
    } catch {
      return { ok: false, body: '' };
    }
  });

  expect(offlineResult.ok).toBe(true);
  expect(offlineResult.body).toBe(warmResult.body);
  await context.setOffline(false);
});
~~~

This is a skeleton example to adapt to your project's origin and fixtures. `navigator.serviceWorker.ready` waits until a registration has an active worker, but does not guarantee the current page is already controlled; hence the example reloads before checking `controller`. If the worker calls `clients.claim()`, the timing of control changes, so tests should wait on actual events or conditions rather than fixed sleeps.

In Playwright, browser contexts allow service workers by default. If `serviceWorkers: 'block'` is configured, service worker tests will not behave like production. Do not rely on route interception as sole proof of fetch handler behavior, because service workers can alter how Playwright observes requests. Combine checks from the page, browser context, and DevTools protocol as needed.

## Common mistakes in service worker testing

| Mistake | Consequence | How to check or fix |
|---|---|---|
| Checking only `register()` without checking `controller` | Current page may not yet be controlled by the worker | Wait for the active worker and verify after navigation or `clients.claim()` |
| Overly broad scope | Worker can intercept more routes than intended | Check scope and `Service-Worker-Allowed` |
| Caching all GET responses | May store personal data or session-scoped responses | Cache only public assets in an explicit allowlist |
| Arbitrarily setting `ignoreSearch: true` | URLs with different queries share cache entries | Define cache keys and meaningful query parameters |
| Deleting all caches during `activate` | Wipes caches of other apps on the same origin or breaks old clients | Use dedicated cache namespaces and versioning |
| Calling `skipWaiting()` without compatibility testing | New worker may control an older page | Test page/worker versions and reload flows |
| Trusting messages from same-origin pages | XSS can send malicious messages | Check schema, source, permissions, and action allowlists |
| Assuming `unregister()` clears all data | Cache Storage and IndexedDB may still remain | Inspect and clear each store per policy |
| Using a service worker to bypass CORS | Cross-origin requests remain subject to fetch/CORS rules | Test preflight, credentials, and response types |
| Testing offline only on the home page | APIs or other routes may return incorrect fallbacks | Test navigations, assets, APIs, and methods separately |

## Pre-release testing procedure

1. Identify origin, script URL, scope, and worker-controlled routes.
2. Check secure context, MIME type, redirects, CSP `worker-src`, and `Service-Worker-Allowed` header.
3. Test `install`, `activate`, `waiting`, updates, installation failures, and `unregister`.
4. Test the fetch handler across different methods, origins, paths, queries, headers, redirects, and responses.
5. Verify Cache Storage retains only allowed data; test cache poisoning, cache keys, and invalidation.
6. Test messages from pages, multiple tabs, malformed schemas, and invalid sources.
7. Check offline fallbacks, navigation preload, push, or sync if used by the application.
8. Test updates while old tabs remain open and verify page/worker/cache compatibility.
9. Run automated tests on target browsers and record results, worker version, scope, and cache state.
10. Clean up test profiles and test data per procedure, then verify a clean environment.

## Service worker testing checklist

- [ ] Registration runs only in a secure context and on the expected origin.
- [ ] Script URL, scope, and `Service-Worker-Allowed` are within expected bounds.
- [ ] Script response has an appropriate MIME type and no unexpected redirects.
- [ ] Lifecycle states `install`, `activate`, `waiting`, update, and errors have been tested.
- [ ] The current page is considered controlled only when confirmed by `navigator.serviceWorker.controller`.
- [ ] Fetch handler restricts methods, origins, and path allowlists.
- [ ] APIs, personal responses, `private`, and `no-store` are not cached.
- [ ] Cache keys, query strings, versioning, and cache cleanup do not mix data.
- [ ] Message handler validates source, schema, and allowed action types.
- [ ] Offline fallback does not violate API contracts or replay write operations.
- [ ] Push, notification clicks, and background sync are tested if used.
- [ ] Worker updates do not break older pages or caches in use by clients.
- [ ] Unregister, logout, and data deletion are tested separately.
- [ ] Tested with real browsers and automation with service workers enabled.

## Self-check questions

1. Why can a page register a service worker successfully yet still have `navigator.serviceWorker.controller` equal to `null`?
2. How do `scope` and the worker script URL differ in role?
3. Why can caching all GET responses leak data across sessions or accounts?
4. What compatibility issues can `skipWaiting()` and `clients.claim()` introduce when multiple tabs are open?
5. Why must messages from a same-origin page still undergo schema and permission checks?
6. Why is `unregister()` insufficient to confirm all offline data has been deleted?

A service worker is an independently lifecycled component capable of affecting many subsequent visits long after the initial page has closed. Comprehensive testing must observe registration, lifecycle, scope, fetch, cache, messaging, and updates. Use test data, verify in real browsers, and record evidence for each boundary to catch flaws early that could expose data or grant unintended privileges.
