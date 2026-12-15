# Recovery page cache policy

## 1. What does a cache policy protect in the recovery flow?

An account recovery page may contain a partially masked email address, verification state, CSRF tokens, device information, or instructions specific to a single recovery attempt. This data must appear to the right person, at the right time, and on the right step.

Example:

1. User A opens the MFA recovery form on a shared computer.
2. A finishes the operation and leaves the page.
3. User B reopens the same URL or clicks Back.
4. A stale copy might show B information belonging to A, or an interface that still appears authorized to continue.

Another scenario happens when a CDN caches HTML by pathname while ignoring query strings and cookies: a response meant for one recovery attempt can be served to someone else.

**Recovery page cache policy** is the design deciding where recovery data may be stored, when it may be reused, and how the application handles stale rendered copies. It must work in concert with server-side authorization checks. No cache policy by itself turns an expired token into a valid one.

URLs, cookies, and values in this article are illustrative only.

## 2. Multiple layers retain content

Do not use the phrase "browser cache" to refer to every kind of copy.

| Layer | Content that may be retained | Design decision |
| --- | --- | --- |
| Browser HTTP cache | HTML, JSON, asset responses | Apply appropriate HTTP policy per response |
| Shared cache at proxy or CDN | Responses served to multiple clients | Bypass cache writes and reads for sensitive recovery routes |
| Service Worker Cache API | Requests/responses saved by application code | Exclude recovery from cache strategies and offline fallbacks |
| Back/forward cache, abbreviated bfcache | Page state during history navigation | Handle pages restored with stale state |
| Application memory and storage | State in JavaScript, localStorage, IndexedDB | Do not auto-save recovery secrets or forms for convenience |

A response passes through the CDN before reaching the browser. If the CDN serves a wrong cached copy, headers the origin intended to send on a fresh request may never reach the client.

Conversely, a response with the right headers can still be proactively saved by application code into another mechanism. Therefore, identify the responsibility of each layer instead of adding one header and considering the entire issue solved.

## 3. Distinguishing common HTTP directives

For responses, the following directives have distinct meanings:

| Directive | Primary meaning |
| --- | --- |
| `no-store` | Do not store the response for reuse in an HTTP cache |
| `no-cache` | Must revalidate before reusing a stored copy |
| `private` | Shared caches must not store; private caches may still store |
| `max-age=0` | Freshness lifetime is zero |
| `must-revalidate` | Stale copies must be revalidated before use |

These are concepts from [RFC 9111 on HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html#name-response-directives).

For instance, `private, no-cache` may suit some personalized pages requiring revalidation, yet still does not express the goal "do not store sensitive recovery responses". This article selects `no-store` for that group of responses.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: no-store
```

`no-cache` does not mean "do not cache". `private` does not mean "another user on the same machine cannot see it". Directive names must be read according to storage and reuse semantics, not colloquial English meaning.

There is no need to pile every directive into one long string to feel stronger. Headers such as `Pragma` or an `Expires` timestamp in the past do not replace the purpose of `no-store`.

## 4. Default policy for the recovery zone

The illustrative design uses the following rule:

> Every response containing data or state of a recovery attempt receives `Cache-Control: no-store`.

The [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html#cache-control) also specifies `no-store` to avoid caching responses carrying sensitive information.

Scope should be determined by data and routes, not solely by HTTP status codes:

| Response | Policy in design |
| --- | --- |
| Page ingesting a tokenized link | `no-store` |
| Password reset form | `no-store` |
| Lost-MFA or passkey verification page | `no-store` |
| JSON describing permitted recovery step | `no-store` |
| Redirect after exchanging token for a limited session | `no-store` |
| Notice of expired, used, or invalid token | `no-store` |
| Completion or cancellation result of a recovery attempt | `no-store` |
| Shared content-hashed JavaScript/CSS, non-personalized | May use a separate static asset cache policy |

An error page does not become public data simply because it returns `400`, `404`, or `410`. It can still contain request details or recovery state.

Nor should you assume POST automatically makes every response safe from storage. Recovery-zone rules must apply independently of that assumption.

If the HTML is purely a static shell containing zero user data, a separate cache design for the shell is possible. In that case, recovery data must be fetched from a non-cached endpoint, and the UI must not treat itself as authorized to proceed before receiving valid state from the server. For many applications, using `no-store` for all recovery HTML reduces the number of exceptions to manage.

## 5. Attach the policy before processing branches

If headers are set only in the success branch, error branches or redirect middleware can omit the policy.

Pseudocode for a recovery serving pipeline:

```text
if request belongs to sensitive recovery routes:
    mark response as no-store before rendering or handling errors
    bypass application response cache

execute route logic

if an error response or redirect replaces the original response:
    preserve the recovery no-store policy

send response
```

This is a responsibility model, not verbatim configuration for every framework. Implementation may live in a filter, middleware, or response-building layer, provided the policy stays attached to the final response.

Example redirect after a valid POST:

```http
HTTP/1.1 303 See Other
Location: /recovery/continue
Cache-Control: no-store
Referrer-Policy: no-referrer
Set-Cookie: recovery_session=DEMO_NOT_VALID; Path=/recovery; Secure; HttpOnly; SameSite=Lax
```

The page at `/recovery/continue` must also carry its own policy. Headers on a redirect do not replace headers for the target response. APIs outside the cookie path need appropriate session and cookie-scope design; the example above does not grant a recovery session for the entire application.

`Referrer-Policy` governs origin information sent on subsequent requests. It is a different protective layer from cache policy, even though both often appear on pages carrying tokens.

For sensitive responses, the design does not need optimization with `ETag` or `Last-Modified` validators. If the application actively supports conditional requests, a branch returning `304` must never skip checking the current session or recovery privileges. `304` pertains to reusing a stored representation, not an assertion that "the user is authenticated".

## 6. Shared caches: do not turn URLs into user boundaries

Consider a dangerous configuration:

```text
Origin response:
  /recovery/form?token=TOKEN_A
  contains masked address and recovery form state

CDN cache key:
  hostname + pathname
  query and cookies are ignored
```

If the response is cached, a request with `TOKEN_B` could receive `TOKEN_A`'s content. That is data leakage even if the backend still rejects every unauthorized action.

Design direction for the recovery zone:

- Define sensitive routes using the same URL normalization the application uses.
- Bypass both reading existing cached entries and writing new responses at the CDN/proxy.
- Preserve origin headers; prevent "cache all HTML" rules from overriding the policy.
- Do not serve stale copies of recovery responses when the origin fails or loses connectivity.
- Cover rewritten paths, localized variants, and related API endpoints.

Merely adding cookies to the cache key does not achieve the same goal as not storing sensitive content. It also creates numerous variants of personal data inside the shared cache. `Vary: Cookie` likewise does not substitute for a decision not to cache.

When `Set-Cookie` is present, do not assume every infrastructure component automatically skips caching. Actual intermediate-layer configurations must still obey route policies.

Non-personalized static assets can remain cached. Never let sensitive recovery HTML share a rule merely because its path carries an extension resembling a static resource.

## 7. Service Workers require a separate decision

According to the [official documentation on Service Worker caching strategies](https://developer.chrome.com/docs/workbox/caching-strategies-overview/#the_cache_interface_versus_the_http_cache), the Cache API is separate from the HTTP cache. `Cache-Control` does not govern what application code explicitly puts into the Cache API.

Therefore, the following operation is inappropriate for sensitive recovery responses:

```javascript
// Example to avoid: actively retaining a recovery response.
await cache.put(request, recoveryResponse.clone());
```

A more suitable design routes recovery requests to the network with no fallback containing stale data. The example below is one branch inside the application's single Service Worker router:

```javascript
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const isRecovery =
    url.origin === self.location.origin &&
    (
      url.pathname === "/recovery" ||
      url.pathname.startsWith("/recovery/") ||
      url.pathname === "/api/recovery" ||
      url.pathname.startsWith("/api/recovery/")
    );

  if (isRecovery) {
    event.respondWith(
      fetch(event.request, { cache: "no-store" }).catch(() =>
        new Response("Network connection required to continue recovery.", {
          status: 503,
          headers: {
            "Content-Type": "text/plain; charset=UTF-8",
            "Cache-Control": "no-store"
          }
        })
      )
    );
    return;
  }

  // Strategies for other routes belonging to the application router.
});
```

Path scopes in the example should be replaced with actual mappings, including localized or rewritten routes. This branch must be integrated into the main routing flow; do not simply add a listener while another generic caching branch still processes the same data.

The `cache: "no-store"` option on fetch controls HTTP cache usage for that request. It does not delete copies previously saved by older code in the Cache API, nor does it replace server response headers or CDN bypass rules.

Do not include tokenized URLs in precache lists. Never replay offline POSTs for password changes, MFA removal, or passkey registration just because a library offers background sync: by replay time, privileges and context may have changed.

## 8. Back/forward cache is not the HTTP cache

Bfcache can hold a loaded page along with its state for fast restoration when the user navigates Back or Forward. A stale form can reappear without equaling a fresh response fetch from the server.

Do not claim `Cache-Control: no-store` always prevents bfcache across all browsers. [Chrome documentation on no-store and bfcache](https://developer.chrome.com/docs/web-platform/bfcache-ccns) describes permitting certain `no-store` pages into bfcache under specific conditions. This behavior differs from the HTTP cache and can vary by browser.

Recovery UI design should treat page restoration as a moment when state may already be stale:

1. Disable sensitive actions while synchronizing state.
2. Ask the server to confirm whether the session is still valid and what the current step is.
3. If privileges have expired or the action already completed, switch to a neutral notice.
4. Enable only actions matching the newly confirmed state.
5. If offline, do not allow proceeding based on stale data.

The `pageshow` event and `persisted` property help detect restoration; see [web.dev's bfcache guide](https://web.dev/articles/bfcache#observe_when_a_page_is_restored_from_bfcache). Applications may also need to sync when a tab returns after a long period, even without a bfcache restore event.

Hiding or clearing sensitive data from the UI before leaving the page lowers redisplay risk. However, lifecycle callbacks are not guaranteed to execute in every process-termination scenario. Never promise that a client-side handler will wipe all state snapshots or every trace on the device.

## 9. The server remains the authority on permissions

A restored form may still show a "Continue" button even after the token has been spent. That is a UI issue; it only becomes unauthorized execution if the server trusts stale client state.

Every account-changing action needs to re-verify:

- The recovery session is valid and unrevoked.
- The session binds to the exact account and purpose.
- Required verification steps are complete.
- Single-use tokens or grants have not been consumed.
- The request meets applicable CSRF and anti-abuse requirements.

State transitions must be atomic so two tabs or concurrent requests cannot reuse a one-time grant. Example:

```text
state before:
  recovery session allows password reset

on valid final submission:
  atomically consume reset permission and update password

state after:
  same session cannot submit another reset
  stale browser form receives an unavailable/expired outcome
```

Password recovery, MFA removal, and passkey registration are distinct purposes. Obtaining a stale form or a password-only session grants no permission to alter other authentication factors.

Completion results should likewise not become cached copies holding new secrets. For example, do not put newly issued backup codes into the URL so the success page can be arbitrarily reopened.

## 10. When improper caching occurred previously

Adding new headers protects responses receiving the new policy; it is not a command that revokes all previously existing copies.

A remediation plan may include:

| Where data was stored | Scoped remediation |
| --- | --- |
| CDN or reverse proxy | Bypass routes and invalidate related cached entries |
| Cache API of old Service Worker versions | Migration removing exact known recovery caches/keys |
| Application-created state or storage | Stop writing and remove exact recovery data within fix scope |
| HTTP cache or history on user devices | Reduce remaining value of data, revoke privileges if needed; do not assume all copies can be wiped remotely |
| Recovery sessions created from potentially exposed tokens | Handle according to incident scope and granted privileges |

Do not wipe all origin data by default just to address one route. Doing so can affect active user accounts, legitimate offline data, or other applications on the same origin. Understand the exact scope before using broad cleanup mechanisms.

If cached entries held still-valid tokens or data sufficient to continue recovery, evaluate revoking the related tokens and sessions. If only display information was cached, still assess data exposure without immediately concluding every account was compromised.

Remediation goals include both stopping new copies from being created and reducing the value of existing ones.

## 11. Limitations to understand clearly

| Misconception | Accurate understanding |
| --- | --- |
| `no-cache` forbids storing responses | It requires revalidation before using a stored copy |
| `private` prevents subsequent users on the same machine from seeing it | It distinguishes shared caches from private caches |
| Having `no-store` means Back always reloads from network | Bfcache and history have separate mechanics |
| Responses with cookies will certainly not be cached by CDNs | Requires explicit route policies and intermediate configurations |
| Disabling cache on the client is sufficient | Origin, shared caches, and application code all share responsibility |
| Cache policy makes tokens impossible to leak | Logs, referrers, page scripts, and shared content are separate channels |
| UI still showing the form means privileges are still active | The server must determine current authority on every operation |

The policy in this article keeps sensitive recovery responses out of HTTP caches, excludes them from application-controlled caches, and treats restored UIs as potentially stale state. Authority to alter an account is always decided from current server-side state.
