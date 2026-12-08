# Cache test

## Objectives

Cache testing in web applications aims to verify that data is stored, reused, and refreshed according to security policy. A caching flaw can cause users to see data from a previous session, receive stale content after access permissions change, or cause a shared cache to distribute a private response to multiple users.

After this lesson, you will be able to:

- Distinguish HTTP caches, shared caches at proxies/CDNs, Back/Forward Cache (bfcache), and the Service Worker Cache API.
- Read and evaluate `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and `Age` directives.
- Test data isolation between two accounts, response revalidation, and cache poisoning susceptibility.
- Gather evidence from DevTools and `curl`, then identify root causes when results violate policy.

## 1. Scope and cache model

Caching reduces latency and server load by retaining copies of responses. In security testing, it is essential to identify exactly which component holds a copy and which component has permission to reuse it.

| Cache type | Where stored | Risks to test |
|---|---|---|
| Private HTTP cache | Browser of a single user profile | Account pages remain visible after logout or switching accounts on the same device |
| Shared cache | Reverse proxy, CDN, or corporate proxy | User A's response is served to User B |
| Cache API | Origin-scoped storage managed by the application or Service Worker | Application code actively caches private APIs and returns them offline or in another session |
| Back/Forward Cache (bfcache) | In-memory document snapshot kept by the browser for returning to previous pages | Sensitive content appears when the user presses Back after logging out |

HTTP cache and Cache API are two distinct mechanisms. HTTP cache obeys HTTP caching rules and response headers. Cache API is a storage area directly managed by JavaScript code; the application must decide which contents are written, read, and deleted. You cannot infer that Cache API usage is safe solely from `Cache-Control: no-store`.

bfcache is not the HTTP cache either. Browsers can restore an entire document snapshot when a user navigates via Back or Forward. bfcache behavior varies by browser and version; it must be tested directly on supported browsers.

## 2. Reading HTTP cache policies

The following directives commonly appear in response `Cache-Control` headers:

| Directive | Meaning when testing |
|---|---|
| `no-store` | HTTP caches must not store the response. Used for sensitive content that should never enter HTTP caches. This directive does not purge existing copies and does not prevent application code from writing data to Cache API, IndexedDB, or other storage. |
| `no-cache` | The response may be stored, but must be revalidated with the server before reuse. It does not mean “do not store.” |
| `private` | Browser private caches may store the response; shared caches must not store it. Suitable for certain personal content safe to cache locally. |
| `public` | Allows shared caches to store the response in cases where storage might otherwise be restricted. Use only when content is genuinely public. |
| `max-age=N` | The response is considered fresh for N seconds in private caches. |
| `s-maxage=N` | Freshness lifetime for shared caches; takes precedence over `max-age` in shared caches. |
| `must-revalidate` | Once the response becomes stale, caches must successfully revalidate before reusing it. |
| `immutable` | Indicates the representation does not change during its freshness lifetime; commonly used for static assets with version-hashed filenames. |

Common points of misunderstanding:

- `Cache-Control: no-cache` allows storing the response, but requires revalidation before use. To forbid storing in HTTP caches, verify `no-store`.
- `max-age=0` makes the response immediately stale; it is not equivalent to `no-store`.
- The presence of `Set-Cookie` does not automatically prove a response will not be cached. Inspect the actual cache policy.
- Do not rely on `Pragma: no-cache` or `Expires: 0` as substitutes for modern `Cache-Control`. They may appear for legacy compatibility, but evaluate the primary header.
- A request header `Cache-Control: no-cache` may instruct caches to revalidate. It does not prove the response will not be stored after that load.

For personal data or secrets, a common configuration is:

```http
Cache-Control: private, no-store
```

For personal content permitted to be cached in the browser while requiring permission and version checks on each use, consider:

```http
Cache-Control: private, no-cache
ETag: "profile-version-42"
```

Policy choice depends on sensitivity, offline requirements, and device model. Never apply a single configuration across all resource types. Public static assets with immutable versioned filenames can use long cache lifetimes, such as `Cache-Control: public, max-age=31536000, immutable`.

## 3. Cache keys, variants, and revalidation

A cache key determines which cached response a request can reuse. The base key typically relies on method and target URI; caches may also factor in headers listed in `Vary`. Specific URL normalization and key construction rules can differ among browsers, reverse proxies, and CDNs.

For example, if the server returns different content based on `Accept-Language`, the response should declare:

```http
Vary: Accept-Language
```

If the server reflects an allowed origin into `Access-Control-Allow-Origin`, the response must declare `Vary: Origin` so caches separate variants by `Origin`:

```http
Access-Control-Allow-Origin: https://client.example.test
Vary: Origin
```

Missing `Vary` can cause caches to serve a previous variant's headers or body to a request carrying different headers. Conversely, adding too many headers to `Vary` reduces cache efficiency. Do not rely on `Vary: Cookie` as the sole mechanism to isolate personal pages; for private content, set `private` or `no-store` appropriately and verify CDN caching as well.

`ETag` and `Last-Modified` support revalidation:

1. The server returns content along with an `ETag` or `Last-Modified`.
2. When the cached copy becomes stale, the cache sends `If-None-Match` or `If-Modified-Since`.
3. If the representation is unchanged and the request is authorized, the server may return `304 Not Modified`; the browser reuses the stored body.
4. If the representation has changed, the server returns new content, typically with status `200` and a new validator.

A `304` status is not a vulnerability by itself. However, the server must still verify authentication and authorization before deciding to return `304`. Never treat a validator as proof that the sender has permission to read the data. When switching accounts or revoking privileges, stale cached responses must never bypass access control.

## 4. Preparing the test environment

Test in staging or an authorized testing environment. Prepare two test accounts A and B with distinct identifying data, such as different display names and mock profile IDs. Never use real customer data.

Open two independent browser profiles or two separate sessions to compare behavior. For same-device account-switching tests, log in as A, visit private pages, log out, and then log in as B in the same browser profile. Record URL, method, status code, and relevant headers. Never include real session cookies or tokens in screenshots, reports, or commands that might persist in terminal history.

In Chrome or Edge DevTools:

1. Open the **Network** tab and enable **Preserve log** to keep request history across navigations.
2. Load the page and select the HTML/API request to inspect.
3. Check **Headers** to record `Cache-Control`, `Vary`, `ETag`, `Last-Modified`, `Age`, `Date`, and CDN-provided headers such as `X-Cache` or `CF-Cache-Status` if present.
4. Observe the **Size** column or request details to identify whether the response came from memory cache, disk cache, or the network.
5. Open **Application → Cache Storage** to inspect caches created by Service Workers.

Enabling **Disable cache** in DevTools alters test conditions and usually applies only while DevTools is open. Do not enable this option when testing whether caches reuse responses. You may use it in a separate pass to compare the network path.

## 5. Security tests

### 5.1. Verifying private responses do not enter shared caches

**Goal:** confirm that profile pages, invoices, transaction histories, or private APIs are not stored by a CDN/proxy and served to other accounts.

Execution:

1. Log in as Account A and request a personal URL, such as `/account/profile`.
2. Record A's identifying content, `Cache-Control`, `Age`, `X-Cache`, or equivalent headers.
3. Log in as Account B in an independent session and request the exact same URL.
4. Compare bodies and headers. Repeat multiple times to observe HIT/MISS status if provided by the infrastructure.
5. Repeat the same test for download endpoints or endpoints returning sensitive data.

Expected result: B receives only B's data; personal responses carry an appropriate cache policy, typically `private` or `no-store`; shared caches never return A's copy. An `X-Cache: HIT` header is not automatically a bug if the resource is designed to be public, but a HIT on a personal response requires immediate investigation.

### 5.2. Testing logout and account switching

**Goal:** detect whether data from a previous session remains displayed from browser caches.

Execute within the same browser profile:

1. Log in as A, open pages containing personal data, and record the displayed contents.
2. Log out using the application's official logout flow.
3. Use the Back button to return to the previously viewed page, then try reloading the page.
4. Log in as B and open the same URL.
5. Repeat in a new tab and by closing/reopening the browser if the workflow supports it.

Expected result: A's data must not appear as B's current data or to an unauthenticated user. If a page is restored from bfcache, the application must handle page visibility/resumption, re-check session/permissions before permitting actions, and mask sensitive data when necessary. The `pageshow` event's `persisted` property indicates when a page was restored from bfcache:

```javascript
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    // Refresh session/permission state before displaying sensitive data.
    // Content can be masked until verification completes.
  }
});
```

Do not assume bfcache is already handled merely because the response carries `no-store`; test actual behavior on each supported browser.

### 5.3. Testing ETag revalidation

**Goal:** ensure caches do not use stale responses to bypass authentication or authorization checks.

Execution:

1. Fetch Account A's response and record the `ETag`.
2. Resend the request with matching `If-None-Match` while A's session is valid; observe `304` or `200` depending on data state.
3. Log out A or revoke A's privileges.
4. Send a request with the stale validator while unauthenticated or authenticated as Account B.
5. Check whether the server performs authentication and authorization before returning `304`.

Example using a mock session cookie; substitute your staging environment's test authentication mechanism. Never use real cookies in commands that may be saved or shared:

```bash
curl -i \
  -H 'Cookie: session=TEST_SESSION_A' \
  -H 'If-None-Match: "profile-version-42"' \
  https://app.example.test/account/profile
```

Expected result: unauthorized requests receive an appropriate denial response, such as `401` or `403` per design. Never return `304`, which would cause the browser to reuse private content the current user is no longer authorized to view. If the content is genuinely unchanged and the caller remains authorized, `304` can be a valid outcome.

### 5.4. Testing `Vary` and response variants

**Goal:** confirm caches distinguish responses that depend on request headers.

Send two requests to the same URL with different `Accept-Language` values, or two different valid `Origin` values to a CORS endpoint that reflects the origin. Record body, `Content-Language`, `Access-Control-Allow-Origin`, and `Vary`.

Example:

```bash
curl -i -H 'Accept-Language: vi' https://app.example.test/help
curl -i -H 'Accept-Language: en' https://app.example.test/help
```

Expected result: each request receives the right variant. If body or headers vary by a request header, cacheable responses must declare the corresponding `Vary` or use an appropriate no-cache policy. Test the reverse order too: a Vietnamese request following an English request must not receive the English version due to stale variant reuse.

### 5.5. Testing cache poisoning

**Goal:** identify cases where request inputs alter the response without being included in the cache key.

A common scenario is an application building absolute URLs, links, or response bodies from `Host` or `X-Forwarded-Host` headers while the CDN uses only the canonical URL as the cache key. If the response is cached, subsequent requests may receive content generated from the previous request's header.

In staging, use a benign test header containing no dangerous payload and verify:

1. Which headers alter the response body or response headers?
2. Does the CDN/proxy cache key differentiate that header's value?
3. After sending a request with test value A, does a subsequent normal request receive the affected response?
4. Do changes to query strings, parameter ordering, casing, trailing slashes, or URL encoding produce unexpected cache keys?

Expected result: the application trusts only configured hosts/proxies, normalizes URLs consistently, and never caches responses influenced by headers omitted from the cache key. Never test cache poisoning on production systems or shared caches used by others.

### 5.6. Testing Service Worker Cache API

**Goal:** confirm the application writes only permitted resources into Cache Storage and does not inadvertently store private APIs.

In DevTools, open **Application → Cache Storage** and inspect cache names and request lists. You can enumerate entries in the Console on a same-origin page with the snippet below; run only in test environments because URLs may contain sensitive information:

```javascript
async function listCacheEntries() {
  const names = await caches.keys();
  const rows = [];

  for (const name of names) {
    const cache = await caches.open(name);
    const requests = await cache.keys();

    for (const request of requests) {
      rows.push({
        cache: name,
        method: request.method,
        url: request.url,
      });
    }
  }

  console.table(rows);
}

listCacheEntries();
```

Check these questions:

- Are endpoints like `/api/me`, `/account`, `/orders`, or URLs containing personal identifiers present in Cache Storage?
- Does the cache separate user sessions, and is it reused after logging out and logging into another account?
- When data changes or the user logs out, does the application purge related entries according to policy?
- Does the offline flow serve stale personal data without checking session state?
- Does Service Worker code handle query strings and `Vary` properly? `Cache.match()` options `ignoreSearch`, `ignoreMethod`, and `ignoreVary` can alter request matching.

The Cache API does not automatically expire entries per `Cache-Control`; the application must manage cache lifecycles itself. Therefore, review `cache.put()`, `cache.match()`, `cache.delete()`, and Service Worker cache version upgrade logic.

The example below illustrates a cache-first strategy strictly for a dedicated public static assets directory. Do not broaden this condition to APIs or paths containing personal content:

```javascript
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  // /assets/ contains only versioned public static assets.
  if (!url.pathname.startsWith("/assets/")) {
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open("public-assets-v1");
    const cached = await cache.match(request);
    if (cached) return cached;

    const response = await fetch(request);
    if (response.ok && response.type === "basic") {
      await cache.put(request, response.clone());
    }
    return response;
  })());
});
```

When applying this pattern, ensure `/assets/` genuinely serves only public content and implement a cache renaming/deletion strategy upon releasing new versions. Path-based restriction is safe only when the contents of that path convention are strictly controlled.

### 5.7. Testing browser and shared caches with `curl`

`curl` is useful for inspecting HTTP headers independently of browser UIs. The example below sends a request only to a test server:

```bash
curl -sS -D - -o /dev/null https://app.example.test/public/catalog
```

Inspect `Cache-Control`, `Age`, `Date`, `ETag`, `Vary`, and infrastructure cache-status headers. Resend the request to observe whether `Age` increments or status shifts from MISS to HIT if caching is enabled.

To test responses requiring authentication, use a test account and temporary session cookie in an isolated environment. Never copy real cookies into reports or shared commands:

```bash
curl -i \
  -H 'Cookie: session=TEST_SESSION_A' \
  https://app.example.test/account/profile
```

Repeat with Session B for the same URL. The expected outcome is that each account's data stays isolated and shared caches never distribute the wrong response. If revalidation behavior needs checking, add `Cache-Control: no-cache` to the request to ask caches to revalidate, then compare with a normal call.

## 6. Expected results matrix

| Test | Passing result |
|---|---|
| Account A then Account B requests same personal URL | B receives only B's data; no shared HIT returning A's data |
| Log out then press Back | Sensitive content cannot continue being used as a valid session; session state is re-checked |
| Send old validator after losing permissions | Server authenticates and authorizes first; never returns `304` to reuse unauthorized content |
| Change a header listed in `Vary` | Cache returns the matching variant per header |
| Untrusted header alters response | Response is not cached and distributed cross-user unexpectedly |
| Inspect Cache Storage | No personal data cached outside policy; cache entries purged or refreshed on time |
| Reload versioned public assets | May receive HIT during freshness lifetime; contents match the version |

## 7. Analyzing common failures

| Symptom | Possible cause | Investigation path |
|---|---|---|
| User B sees User A's data | Shared cache stored personal response; cache key omitted distinguishing factor; Service Worker reused shared cache | Inspect `Cache-Control`, `Vary`, CDN status, and Cache Storage; reproduce with two accounts |
| Old page appears after logout | HTTP cache or bfcache restored the document; app failed to re-check session on display | Identify response source in Network; inspect `pageshow` events and logout flow |
| API returns stale data after server update | `max-age` too long; validator didn't update properly; Cache API not refreshed | Check `Age`, `ETag`, `Last-Modified`, and Service Worker logic |
| Language or CORS responses get mixed | Missing or wrong `Vary` | Compare responses when varying `Accept-Language` or `Origin` |
| Cached copy changes with unusual header | App improperly trusts proxy headers or cache key ignores that header | Identify which header alters the response, then inspect proxy config and cache keys |
| DevTools cannot reproduce HIT | Disable cache is enabled, request bypassed cache, or cache expired | Uncheck Disable cache, retest in a fresh session, and record test conditions |

Do not conclude a leak from a single `HIT`, `MISS`, or `304` header alone. Cross-check the returned body, account identity, authentication state, cache key, and actual request path. Likewise, do not conclude safety simply because one page load returned `200` from the network; test cache reuse and session-switching conditions as well.

## 8. Evidence recording procedure

For each finding, record:

1. Environment, browser, and version; type of cache tested.
2. Test accounts, login state, and reproduction steps.
3. URL, method, relevant request headers, and status code.
4. Key response headers: `Cache-Control`, `Vary`, `ETag`, `Age`, and CDN status headers if any.
5. Response source: network, memory cache, disk cache, Cache Storage, or bfcache.
6. Whether the received content matches the right user and session. Use mock data and redact tokens, cookies, and personal information from evidence.
7. Expected result, actual result, impact severity, and preconditions required to reproduce.

A test is marked passing only after checking both the normal path and relevant session-switching, expiration, or privilege-revocation scenarios. For personal content, evidence must demonstrate that another account cannot receive or continue reusing a stale copy.

## 9. Completion checklist

- [ ] Classified HTTP cache, shared cache, Cache API, and bfcache.
- [ ] Verified `Cache-Control` policies match each content category.
- [ ] Tested the same URL with two accounts and checked for cross-account leakage.
- [ ] Tested logout, re-login, and Back/Forward navigation.
- [ ] Tested revalidation with `ETag` or `Last-Modified` where validators are used.
- [ ] Checked `Vary` for headers that alter representations.
- [ ] Reviewed Service Worker Cache Storage and offline flows.
- [ ] Tested response-influencing headers and cache poisoning susceptibility in staging.
- [ ] Saved evidence with cookies, tokens, and personal data removed.

Cache testing is complete when every cache type has an explicit policy, public responses are reused properly, and private data remains protected across reloads, account switches, logouts, expirations, and privilege revocations.
