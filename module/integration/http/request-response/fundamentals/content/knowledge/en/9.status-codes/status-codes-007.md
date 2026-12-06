# 304 Not Modified and Reusing Stored Representations

In HTTP, clients frequently request the same resource repeatedly: browsers reload CSS, apps read configuration, or an intermediate *cache* serves many requests to the same URL. The server does not have to retransmit the full payload every single time. If the client already holds a **representation** and has evidence that it has not changed, the server can return **`304 Not Modified`** so the client **reuses the stored body**.

`304` belongs to class **`3xx`**, yet it is **not a redirect to another URL**. It is a response to a **conditional request** with `GET` or `HEAD`, usually based on `ETag` or `Last-Modified`. To interpret the result, examine the **URL, method, status code, request/response headers, body, HTTP version, cache, and connection** within the same request–response journey.

> **Core point:** `304 Not Modified` means **"The stored representation being validated by this request can still be reused under the sent conditions."** A `304` response **contains no resource body**. To display content, the client/cache must already hold a **valid body from earlier**.

## 1. Distinguishing Resource, Representation, and Cached Entry

A **resource** is identified by a URI, such as `https://static.example.test/assets/app.css`. The server may provide one or more **representations** for that resource, such as uncompressed CSS or `gzip`-compressed CSS. Request headers like `Accept-Encoding` or `Accept-Language` can influence which representation is selected.

When an eligible response is stored, a cache typically retains:

| Stored Component | Example | Purpose |
|---|---|---|
| Request URI and method | `GET /assets/app.css` | Identifies which requests can use the stored entry |
| Headers involved in variant selection | `Accept-Encoding: gzip` if response has `Vary: Accept-Encoding` | Prevents serving the wrong representation |
| Status and response headers | `200 OK`, `Content-Type`, `Cache-Control` | Preserves semantics and reuse rules |
| **Response body** | CSS payload | Supplies the actual data when serving from cache |
| **Validator** | `ETag: "css-v7"` or `Last-Modified` | Validates whether the representation has changed |
| Freshness information | `Date`, `Age`, `max-age`, `Expires` | Decides whether to serve immediately or contact the server |

**Storing a representation** and **knowing it is still fresh** are two separate things. A cache may hold the complete body yet not be allowed to serve it directly if the entry is **stale** and policy requires revalidation.

### Fresh and Stale Do Not Mean Changed or Unchanged Content

- **Fresh:** The cached entry is still within its permitted freshness lifetime per policy, so typically **no network request is needed** to validate it.
- **Stale:** The freshness lifetime has expired; the content **may still be identical** on the server, yet the cache must follow revalidation policies or rules governing stale reuse.
- **Not modified:** When the client sends preconditions and the server determines the matching representation **has not changed**, a `304` response can update metadata so the cache reuses the body.

Therefore, **a stale cache entry does not mean the resource on the server has definitely changed**.

## 2. Complete Flow: First `200`, Next `304`

Suppose a browser visits a page using `/assets/app.css`. The server provides an ETag and a cache lifetime.

### Step 1 — Fetch the Representation and Store with Validator

Client sends:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
Accept: text/css

```

Server returns:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=60
ETag: "css-v7"

body { margin: 0; }
```

Here, the body is the CSS; `ETag: "css-v7"` is a server-managed version label. `Cache-Control: public, max-age=60` allows eligible caches to treat the response as fresh for up to 60 seconds per HTTP freshness calculations. This illustrates a public asset; personal data requires tailored policies.

### Step 2 — While Fresh, Serve Directly from Cache

While the cache entry remains fresh and reuse rules hold, the browser can load the CSS from cache **without sending a `GET` to the server**. At this point there is **no new `304` response**. The application still sees the CSS content because the stored body is ready locally.

### Step 3 — When Revalidation Is Needed, Send a Conditional GET

Once the cached entry becomes stale, or policy mandates validation, the client can send a request **to the same resource** carrying the prior validator:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
If-None-Match: "css-v7"

```

`If-None-Match` tells the server the client holds a representation associated with that validator and wants to know if the current representation differs. The server compares the validator against the **currently selected representation** per HTTP conditional semantics.

### Step 4A — Unchanged: Server Returns `304`

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "css-v7"
Cache-Control: public, max-age=60

```

There is **no CSS body** after the headers of the `304` response. The client/cache **reuses the body** `body { margin: 0; }` from the stored `200` response while updating cache metadata fields according to HTTP rules.

### Step 4B — Changed: Server Returns New Representation

If the CSS changed, the server can return `200 OK` with the new body and new ETag:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:02:00 GMT
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=60
ETag: "css-v8"

body { margin: 8px; }
```

The cache then stores the new matching representation instead of continuing to serve `v7`'s body.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Client / HTTP cache
    participant S as Origin server
    C->>S: GET /assets/app.css
    S-->>C: 200 OK + ETag "css-v7" + CSS body
    Note over C: Store body, ETag, and cache metadata
    Note over C: While fresh: serve stored copy, send no request
    C->>S: GET /assets/app.css + If-None-Match "css-v7"
    alt Representation unchanged
        S-->>C: 304 Not Modified + metadata, no body
        Note over C: Reuse old CSS body
    else Representation changed
        S-->>C: 200 OK + new ETag + new CSS body
        Note over C: Store new body
    end
```

Note that this diagram simplifies caching to a single client cache and origin server. In practice there may be **browser caches, CDNs, and reverse proxy caches**; reuse or revalidation happens at multiple layers, so not every request reaches the origin.

## 3. `ETag` and `If-None-Match`: Version-Based Validation

An **ETag** (*entity tag*) is a validator generated by the server for a representation. It usually changes whenever the representation changes, though **there is no requirement that an ETag be a content hash**. Clients should treat ETag values as **opaque** strings, never parsing them to deduce modification timestamps, IDs, or payloads.

For example, a server can return:

```http
ETag: "article-42-rev9"
```

A later request:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "article-42-rev9"

```

If the `If-None-Match` condition **evaluates to false** because the sent tag matches the current representation's tag and the method is `GET` or `HEAD`, the server can return `304` when other conditions are satisfied.

### Strong ETag vs. Weak ETag

| Validator | Example | Meaning |
|---|---|---|
| **Strong ETag** | `ETag: "file-v17"` | Suitable for comparisons requiring byte-for-byte equivalence of the representation |
| **Weak ETag** | `ETag: W/"article-semantic-v5"` | Indicates semantic equivalence by the server's criteria, not necessarily identical bytes |

For `If-None-Match`, HTTP uses **weak comparison**: two ETags with matching opaque-tag portions can match for cache revalidation, even if one carries the `W/` prefix. This works because `GET` revalidation only decides whether the stored representation can still be reused under that validator's criteria.

**Do not apply this mechanically to every precondition.** `If-Match` serves update preconditions and uses **strong comparison**; `If-Range` used to resume byte ranges also needs an appropriate strong validator to avoid splicing bytes from different versions.

### Multiple ETags and `*`

`If-None-Match` can hold a comma-separated list:

```http
If-None-Match: "css-v6", "css-v7"
```

The condition evaluates to false if any listed tag matches the current representation under the comparison rules. The form:

```http
If-None-Match: *
```

... means the condition evaluates to false **if any current representation exists for the resource**. With `GET`/`HEAD`, this scenario can lead to `304`; with state-changing methods, failing the precondition typically yields **`412 Precondition Failed`**. `If-None-Match: *` is also used to create a resource **only if it does not already exist**, for example with `PUT`.

### Why Does `If-None-Match` Take Precedence Over `If-Modified-Since`?

A request may accidentally or intentionally send both:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "article-42-rev9"
If-Modified-Since: Sun, 29 Nov 2026 08:30:00 GMT

```

Per precondition evaluation rules, when `If-None-Match` is present, the recipient **ignores `If-Modified-Since`**. ETags generally detect changes more reliably than timestamps with limited resolution. Therefore, do not decide on a `304` response by arbitrarily combining both with an `AND`.

## 4. `Last-Modified` and `If-Modified-Since`: Time-Based Validation

Not every resource carries an ETag. A server can instead supply a last-modified timestamp:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Content-Type: text/plain
Cache-Control: max-age=30

Current guide content
```

Later, the client can send:

```http
GET /guides/http.txt HTTP/1.1
Host: docs.example.test
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT

```

If the current representation **has not been modified since the stated time**, the server can return:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: max-age=30

```

HTTP header timestamps use the **HTTP-date** format (standard, e.g., `Sun, 29 Nov 2026 08:45:00 GMT`). This is not an arbitrary date string such as `2026-11-29 08:45`.

### When Is Time-Based Checking Prone to Drift?

- **Resolution:** `Last-Modified` typically has one-second granularity, so multiple changes within the same second cannot be distinguished.
- **Clocks/metadata:** File modification times across systems may be unsynchronized or altered.
- **Dynamic resources:** A representation may depend on parameters, permissions, or configuration and lack a single reliable modification timestamp.

Accordingly, when both ETag and Last-Modified are available, clients can store both while **preferring ETag preconditions** for revalidation. If no suitable validator exists, the cache may need to reload via a normal `GET` and receive `200` with a full body.

## 5. When Does a Cache Send a Conditional GET?

Developers often mistakenly believe "reloading the page must always make the server return `304`." In reality there are **three paths**:

| Stored Copy State and Policy | Typical Behavior | Is There a New `304` Response? |
|---|---|---|
| **Fresh**, reusable | Serves body from cache without sending a network request | **No** |
| **Stale** or forced revalidation, **with validator** | Sends `GET`/`HEAD` with `If-None-Match` or `If-Modified-Since` | **May** receive `304` if unchanged; `200` if changed |
| No suitable stored copy or cache disallowed | Sends request for full representation | Usually receives `200` (or another code), **no `304` needed** |

Crucially, caching policies evaluate **freshness lifetime**, *current age*, and reuse rules per RFC 9111; simply counting seconds since download does not cover every scenario because `Date`, `Age`, intermediary caches, and clock skew also apply.

### Common `Cache-Control` Directives

| Directive | Meaning Relevant to `304` |
|---|---|
| `max-age=60` | Response is considered fresh for 60 seconds and can be revalidated once stale |
| `s-maxage=120` | Sets a separate freshness lifetime for shared caches, when applicable |
| `no-cache` | **May be stored**, but must revalidate with the origin before reuse per rules |
| `no-store` | Cache must not store the request/response under applicable rules, so typically **no stored body exists** to pair with `304` |
| `private` | Permits only private caches to store the response; shared caches must not store it |
| `public` | Indicates shared caches may store it under eligible conditions |
| `must-revalidate` | Once stale, must not be reused without successful revalidation, except where protocol rules allow |

**`no-cache` does not mean `no-store`.** `no-cache` requires **revalidating before use**, so it appears frequently in `304` workflows. Conversely, `no-store` prevents storage; when a client has no old body at all, receiving only `304` would not provide anything to render.

### Request Forcing Revalidation

A client can send:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
Cache-Control: no-cache

```

The request header `Cache-Control: no-cache` tells caches to revalidate before serving a stored copy. It **does not itself contain an ETag**: if the cache holds an appropriate validator, it can add `If-None-Match` when contacting the server. Do not confuse this request directive with a response body or status code.

In explicitly defined cases (such as `stale-while-revalidate` or other permitting policies), a cache can serve a stale copy while revalidating asynchronously. That is a policy-specific exception, **not the default meaning of `304`**.

## 6. Which Headers Does `304` Contain, and Does It Have a Body?

`304` **contains no response body**, ending right after the header fields. This differs from `200 OK` carrying content, and also differs from `204 No Content`, which likewise lacks a body yet expresses **a completed operation returning no data**.

A valid illustrative response:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "css-v7"
Cache-Control: public, max-age=60

```

Per HTTP Semantics, when sending `304`, a server must generate any header fields from **`Content-Location`, `Date`, `ETag`, `Vary`, `Cache-Control`, and `Expires`** that it would have sent in the corresponding `200`. Other representation metadata generally **need not be repeated**, unless they serve cache updates under protocol rules.

### Why Not Resend CSS/JSON in `304`?

The goal is **saving data transfer**: the server only needs to say the stored copy remains usable and supply updated metadata if any. The client/cache must merge that metadata with the **previously stored representation**; without a prior body, `304` cannot synthesize a complete representation.

Do not do this:

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"message":"not changed"}
```

This is a **bad example** because `304` must never have a body. If the server wants to return a JSON object, it must choose a response whose semantics and framing allow a body—usually `200` when actually returning a representation.

### Is `Content-Length` Permitted in `304`?

Some people assume that because `304` has no body, it must always include `Content-Length: 0`. That is **incorrect**. HTTP allows `Content-Length` in `304` **only if its value equals the octet length of the content that would have been sent in the corresponding `200 OK`**, not the body length of the `304` itself (which has no body). To avoid confusion, the examples in this guide **omit `Content-Length`** in `304`.

Never assume `Content-Length: 2000` on a valid `304` means **2,000 bytes were sent in the `304` body**: when emitted per spec, it reports the hypothetical size of the `200` representation.

## 7. `Vary`, Variants, and Reusing the Right Representation

The same URL can return **multiple representations** depending on request headers. Example:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
ETag: "help-vi-v3"
Cache-Control: public, max-age=30

<h1>Hướng dẫn</h1>
```

If another client sends:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: en

```

The server can return the English version with a different ETag. **`Vary: Accept-Language`** tells caches which request header participated in choosing the representation, preventing them from mistakenly serving the Vietnamese body to an English request.

### Rules for Validating Caches with Multiple Variants

1. The cache identifies the **exact eligible stored response** by URL, method, `Vary`, and other conditions.
2. The cache sends the validator belonging to **the stored representation being validated**; never send the Vietnamese copy's ETag to validate the English copy.
3. Upon receiving `304`, the cache applies RFC 9111 rules to select the matching stored response and update its metadata before reusing the body.

For instance, with `Accept-Encoding: gzip` and `Accept-Encoding: identity`, wire bytes differ. Servers and caches must keep validators, `Vary: Accept-Encoding`, content coding, and representations aligned; `304` does not allow arbitrarily mixing compressed and uncompressed slices.

**Note on personal data:** A response varying by user, cookie, or access rights needs proper caching policies, such as `Cache-Control: private` or `no-store` where required. `Vary` distinguishes variants, yet **it does not replace authorization checks or sensitive-data storage policies**. Responses to requests carrying `Authorization` are also subject to special restrictions in shared caches.

## 8. How `304` Differs from Easily Confused Codes

| Code | Meaning | Has Body? | Client Behavior |
|---|---|---|---|
| **`200 OK`** | `GET` succeeded and returns a full representation (normally) | Usually yes for `GET` | Read and optionally store the new body |
| **`204 No Content`** | Request completed successfully, no content returned | **No** | Handle success, **do not look up a cached body because of `204`** |
| **`304 Not Modified`** | Validated representation is unchanged per conditions | **No** | Reuse stored body and update cache metadata |
| **`301` / `302` / `307` / `308`** | Redirect to another URI under specific rules | Redirect responses typically need no body | Check `Location`, method, and redirect-following policy |
| **`412 Precondition Failed`** | An HTTP precondition failed where `304` does not apply | May have an explanatory body | Handle failed precondition, usually reload/avoid overwriting |
| **`206 Partial Content`** | Returns one or more byte slices of a representation | Has a body carrying requested slices | Use `Content-Range` and validators to manage segments |

### Why Is `304` in `3xx` Without `Location`?

The `3xx Redirection` class in HTTP encompasses cases where **further action is needed to complete the request**. For `304`, that action is **reusing a stored representation**, not navigating to a new URL. `304` is not equivalent to `302 Found`; clients must not look for `Location` to redirect after seeing `304`.

### `304` vs. `412` When Using `If-None-Match`

If a `GET`/`HEAD` request sends `If-None-Match` and a tag matches, the server can return `304`. However, the exact same precondition on an **unsafe** method like `PUT` instructs the server **not to execute the write** if the precondition fails and instead return `412 Precondition Failed`.

Example creating a resource only if it does not yet exist:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"New document"}
```

If the resource already exists, `If-None-Match: *` fails and **`412`** is typically the proper response—**not `304`**—because this is a `PUT`, not a cache-validating `GET`/`HEAD`.

## 9. HTTP/1.1, HTTP/2, HTTP/3, and Intermediary Layers

In **HTTP/1.1**, the response starts with a status line:

```http
HTTP/1.1 304 Not Modified
ETag: "css-v7"

```

In **HTTP/2 and HTTP/3**, the status is conveyed via the **`:status`** pseudo-header (e.g., value `304`); there is no literal `HTTP/1.1 304 Not Modified` on the wire. The semantics of `304`, headers, and caching remain governed by **HTTP Semantics** and **HTTP Caching**, so they do not change across protocol versions.

### One Request Can Be Handled by Multiple Cache Layers

```mermaid
flowchart LR
    B[Browser] -->|GET or conditional GET| C[Browser cache]
    C -->|When validation/fetch needed| D[CDN or reverse proxy cache]
    D -->|When origin contact needed| O[Origin server]
    O -->|200 body or 304 metadata| D
    D -->|Matching representation| C
    C -->|Content for application| B
```

This diagram is conceptual; the "browser cache" is actually part of the browser's request pipeline rather than a separate network hop. A CDN can receive `304` from the origin, refresh its stored `200` entry, and deliver the **stored body** to the browser. Thus, the code observed at one layer may differ from the effective status presented to application code after cache assembly.

**Accurate observation:** A wire trace may show `304`, while application APIs observe an effective `200` response with a body supplied from the HTTP cache. Exact presentation depends on the browser, cache mode, resource type, and DevTools. Never conclude "the server sent fresh CSS" merely because the application received data or the Network tab shows a `200` resolved from cache.

## 10. Hands-On Practice with `curl`

The `example.test` URLs below are **illustrative addresses** only. Replace them with real endpoints; the server must actually support validators to emit `304`.

```bash
# First call: inspect response headers, body, and look for ETag/Last-Modified.
curl -i https://static.example.test/assets/app.css

# Revalidate using the received ETag.
curl -i \
  -H 'If-None-Match: "css-v7"' \
  https://static.example.test/assets/app.css

# Revalidate using last-modified timestamp, if supported by the server.
curl -i \
  -H 'If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT' \
  https://docs.example.test/guides/http.txt

# View detailed HTTP-level request/response exchange.
curl -v \
  -H 'If-None-Match: "css-v7"' \
  https://static.example.test/assets/app.css
```

If the validator matches and conditions hold, the server can return `304` **with headers only**. If the resource changed or the server does not accept the precondition as expected, it can return `200` with the new body. Without a local cache or matching validator, `curl` **will not synthesize old data just because it received `304`**.

**Note:** `curl -I` sends a `HEAD` request—useful for inspecting metadata, not for downloading a resource body. In the commands above, `curl` **does not provide a persistent HTTP cache** like a browser; you must manually track ETags and bodies to simulate the full reuse flow.

In the browser's **Network** tab, inspect:

- **Request URL/Method:** Is it `GET` or `HEAD` for revalidation?
- **Request Headers:** Are `If-None-Match`/`If-Modified-Since` present?
- **Response Status/Headers:** Are `304`, `ETag`, `Cache-Control`, `Date`, and `Vary` consistent?
- **Transfer Size / Cache Source:** Was the body transferred over the wire or served from disk/memory cache?
- **Variants and access rights:** Could `Accept-Language`, `Accept-Encoding`, or user/session state select a different representation?

## 11. JavaScript: Relying on Browser Cache vs. Self-Managing Representations

### Common Approach: Let the Browser Manage HTTP Caching

In browsers, a call like:

```js
const response = await fetch('/assets/app.css');
const css = await response.text();

console.log('Effective HTTP status:', response.status);
console.log('CSS character count:', css.length);
```

... normally lets the browser apply its default caching policy. The browser may **use a fresh body**, **revalidate with the server**, or **fetch a new body**, depending on headers and cache state. When the browser handles `304` internally, application code typically sees an **effective `200` response with the stored content**. Never require code to observe `response.status === 304` to prove caching is working.

When you want to force browser revalidation, `fetch` supports `cache: 'no-cache'`, though how the response and DevTools display it varies by environment:

```js
const response = await fetch('/assets/app.css', {
  cache: 'no-cache'
});
const css = await response.text();
console.log(response.status, css.length);
```

### Pedagogical Example: Application Storing Body and ETag Itself

If an application **stores representations itself**, it must explicitly handle `304`. The snippet below models **a single same-origin resource**, not a complete HTTP cache implementation:

```js
const localRepresentations = new Map();

async function readCssWithOwnValidator(path) {
  const saved = localRepresentations.get(path);
  const headers = {};

  if (saved?.etag) {
    headers['If-None-Match'] = saved.etag;
  }

  // no-store here prevents the browser from merging its own HTTP cache;
  // the application is simulating a separate in-memory representation store.
  const response = await fetch(path, {
    method: 'GET',
    headers,
    cache: 'no-store'
  });

  if (response.status === 304) {
    if (!saved) {
      throw new Error('Received 304 with no saved body');
    }
    // 304 has no body: return the stored content.
    return saved.body;
  }

  if (response.status !== 200) {
    throw new Error('HTTP error: ' + response.status);
  }

  const body = await response.text();
  const etag = response.headers.get('ETag');
  localRepresentations.set(path, { body, etag });
  return body;
}
```

**Limitations of this example:** It omits `Vary`, authorization, URI changes, responses with different `Content-Encoding`, freshness, `Date`, `Age`, updating metadata from `304`, and connection failures. Do not use a simple `Map` like this as a shared cache in production. For **cross-origin** requests, JavaScript may be unable to read `ETag` unless the server configures CORS with `Access-Control-Expose-Headers`.

### Java `HttpClient`: Receiving `304` with No Body to Parse

With Java 11+ `java.net.http.HttpClient`, the example below sends an explicit conditional GET. The application **must already hold a stored body** to use data when receiving `304`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ConditionalGetExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create("https://static.example.test/assets/app.css");

        // Suppose the app previously received 200 and saved the body and ETag.
        String savedEtag = "\"css-v7\"";
        byte[] savedBody = /* read from application cache */ null;

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("If-None-Match", savedEtag)
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() == 304) {
            if (savedBody == null) {
                throw new IllegalStateException("304 without a stored body");
            }
            System.out.println("Reusing " + savedBody.length + " bytes");
        } else if (response.statusCode() == 200) {
            byte[] newBody = response.body();
            String newEtag = response.headers()
                .firstValue("ETag").orElse(null);
            System.out.println("Stored " + newBody.length
                + " bytes with ETag " + newEtag);
        } else {
            System.out.println("HTTP status: " + response.statusCode());
        }
    }
}
```

`savedBody` is set to `null` as a reminder that this example **does not implement a cache itself**; in a real application, read the stored bytes from memory or storage. `HttpClient` should not be assumed to manage a full representation cache automatically for this logic.

## 12. Diagnosing Confusing Cases

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client sends `If-None-Match` but server returns `200` | Representation changed, server lacks validator support, or request selects a different variant | Compare current ETag, `Vary`, URL, and request headers |
| No network request visible, yet CSS still renders | Cached copy is **fresh** | Inspect `Cache-Control` and cache info in DevTools |
| Network shows `304`, yet page still has full HTML/CSS | Browser/cache merged the **body from a stored `200`** | Check cache source, transfer size, and effective response |
| Library tries to parse JSON from `304` and fails | `304` **has no body** | Check status before reading body; use stored representation |
| `If-Modified-Since` sent, yet no `304` | Content changed, timestamp mismatch, or `If-None-Match` took precedence | Inspect all conditional request headers |
| English version displays Vietnamese data | Cache fails to distinguish variants by `Vary` or is misconfigured | Check `Vary: Accept-Language` and cache key |
| Response has `Cache-Control: no-store` yet logic expects `304` | No representation was stored per rules | Redesign storage/caching and validation policy |
| `PUT` with `If-None-Match: *` returns `412` | Create-only-if-absent precondition failed | Check method, resource existence, and precondition |
| No HTTP status visible because request errored | DNS/TCP/TLS/CORS or connection dropped before response | Separate transport errors from HTTP `304`/`500` |

### Why Must Servers Not Return `304` to Every Request?

A server must not return `304` to an **unconditional `GET`**: the client has not claimed to hold a validatable representation. Per HTTP Semantics, a server **must not generate `304` unless the request includes `If-None-Match` or `If-Modified-Since`**. Returning `304` when the client has no matching body leaves the application unable to render content from just a status code and headers.

### What If Cache Has a Body Whose ETag No Longer Matches?

If the server updates `ETag`, a conditional `GET` receives `200` with the new body when conditions no longer match. The client must update **both body and validator**; never swap the ETag while keeping the old body. Likewise, if `Vary` changes how representations are selected, the cache must re-evaluate which stored response is eligible for reuse.

### How Do Connection Failures Differ from a `304` Response?

`304` is a **valid HTTP response** resulting from cache validation. If a request fails on DNS, TLS, TCP reset, or timeout before receiving a response, the client may **have no HTTP status** to inspect. A browser reporting "network error" or `fetch()` rejecting does not prove the server returned `304` or `500`. Whether a cache may serve stale content when offline depends on specific HTTP caching policies, not on the `304` status itself.

## 13. Practice Scenarios

**Scenario 1 — Cache entry is still fresh.** Server previously returned `200` with `Cache-Control: max-age=600`. After 20 seconds, the client wants to view the same representation and the cache is eligible. Must it send a request to get `304`?

**Explanation:** No. The cache can immediately serve the stored body; there is no new `304` response if no conditional request goes over the network.

**Scenario 2 — Successful revalidation.** A client holds CSS body and `ETag: "css-v7"`, sends `If-None-Match: "css-v7"`, and the server returns `304` with the same ETag. Where does the client get the body?

**Explanation:** From the **previously stored `200` response**. `304` only supplies the validation signal and applicable metadata; there is no new CSS body.

**Scenario 3 — No stored copy.** A script sends `If-None-Match: "css-v7"` without ever storing the CSS. The server returns `304`. Can the script parse CSS from the `304` body?

**Explanation:** No. The script has no representation to reuse; it must re-fetch with an appropriate request without preconditions that trigger `304`, and manage caching properly.

**Scenario 4 — Both ETag and timestamp sent.** A request carries both `If-None-Match` and `If-Modified-Since`. Which condition must the server evaluate to decide on `304`?

**Explanation:** When `If-None-Match` is present, the server **ignores `If-Modified-Since`** when evaluating this condition per the standard.

**Scenario 5 — Mixed language variants.** An API serves English and Vietnamese versions of `GET /help`. The cache keys only by URL, ignoring `Accept-Language`. What can happen?

**Explanation:** Clients can see the wrong language. The server needs an appropriate `Vary`, and the cache must select the stored response by variant before checking validators and merging `304` metadata.

**Scenario 6 — Using `no-cache`.** A response carries `Cache-Control: no-cache`. Does that mean caches cannot retain this entry to get `304`?

**Explanation:** No. `no-cache` permits storage under applicable conditions while requiring validation before reuse. `no-store` is the strict directive forbidding storage.

**Scenario 7 — Conditional `PUT`.** A client sends `PUT /documents/42` with `If-None-Match: *`, and the resource already exists. Should it return `304`?

**Explanation:** No. Failing preconditions on write methods usually yields `412 Precondition Failed`, not the `304` mechanism used for `GET`/`HEAD`.

**Scenario 8 — Fetching only missing bytes.** A client already downloaded the first 10 MiB of a file and wants the next 5 MiB. Does `304` send the missing 5 MiB?

**Explanation:** No. `304` only confirms the stored representation is still valid; byte ranges use `Range`/`206 Partial Content`, optionally paired with `If-Range` and an appropriate validator to avoid splicing mismatched versions.

## 14. Summary: Reading `304 Not Modified` Correctly

When analyzing a `304` response, proceed in order:

1. **Inspect the original request:** Is it `GET`/`HEAD` to which URI? Is `If-None-Match` or `If-Modified-Since` present?
2. **Identify the stored representation:** Does the cache have a prior valid body? Do request headers and `Vary` point to the right variant?
3. **Read the status code:** `304` revalidates a representation; it is **not a redirect** and returns no body.
4. **Read the `304` headers:** Validators, `Date`, `Cache-Control`, `Expires`, and `Vary` when present; update cache metadata per HTTP rules.
5. **Source the body properly:** On `304`, reuse the stored representation; on `200`, read and store the new body; on HTTP or network errors, handle per cause.
6. **Verify cache safety:** Ensure matching user, permissions, origin, variant, freshness, and storage rules; never reuse an incompatible body.

**`304 Not Modified` avoids retransmitting unchanged data**, yet its effectiveness and correctness depend on **validators, caching policies, accurate variant selection, and how clients combine responses**. Understanding those conditions helps read logs accurately, design efficient APIs, and handle the entire HTTP request–response journey properly.

### References

- [RFC 9110 — HTTP Semantics: `304 Not Modified`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.5): semantics, conditions for emitting `304`, and response headers.
- [RFC 9110 — If-None-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.2) and [If-Modified-Since](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.3): validator evaluation and precondition precedence.
- [RFC 9110 — ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3), [Last-Modified](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.2), and [Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5): representation descriptions, validators, and variant selection.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, revalidation, updating stored responses from `304`, and storage rules.
- [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests): practical use cases for validators and conditional GETs.
