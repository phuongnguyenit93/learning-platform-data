# Cache-Control, expires, ETag, and Last-Modified for Static Content

## 1. Why Does Static Content Need a Caching Policy?

A website typically serves many kinds of resources: HTML, CSS, JavaScript, fonts, images, icons, and downloadable files. These resources do not change at the same frequency:

- HTML is usually the application entry point and can reference new JavaScript/CSS versions after every deployment.
- JavaScript and CSS files with content fingerprints in their filenames can remain unchanged indefinitely.
- Images and fonts change infrequently, though sometimes they are replaced at the same URL.
- Personalized content or private files require stricter cache policies.

If browsers must re-download every resource on every visit, latency and bandwidth increase. If a URL whose content mutates is cached for too long, users may execute stale JavaScript or see mismatched UI states.

Nginx provides mechanisms to control this behavior:

- **Cache-Control:** instructs browsers and intermediate caches whether a resource may be stored, for how long, and when it must be revalidated.
- **expires:** Nginx directive that generates `Expires` and `Cache-Control` headers according to a configured duration.
- **ETag:** validator identifying a version of a representation so clients can check whether their cached copy still matches the server's.
- **Last-Modified:** validator based on the time a file was last modified.

In the **NETWORK_PROXY_NGINX** module, these mechanisms optimize static-content web servers, reduce backend/CDN load, and enable safe asset versioning across releases.

**Learning objectives:** after this lesson, learners can design `Cache-Control` for HTML and static assets, configure `expires`, explain `ETag`/`Last-Modified`, interpret conditional requests, recognize `304` responses, inspect headers with `curl`, and diagnose stale cache issues after deployments.

## 2. Two Concepts: Freshness and Validation

Caches have two primary ways to avoid re-downloading content:

1. **Freshness:** the cache knows its stored copy is still within its usable lifetime, so it reuses it immediately without contacting the origin server.
2. **Validation:** once the stored copy becomes stale, the cache sends a request carrying a validator. The server confirms the old copy is still valid or returns a new representation.

~~~mermaid
flowchart TD
    A["Client has cached copy"] --> B{"Still fresh?"}
    B -->|Yes| C["Use cached copy, no origin request needed"]
    B -->|No| D["Send conditional request"]
    D --> E{"Validator still matches?"}
    E -->|Yes| F["304 Not Modified"]
    F --> G["Reuse stored body, update cache metadata"]
    E -->|No| H["200 OK + new representation"]
    H --> I["Replace cached copy"]
~~~

`Cache-Control: max-age=3600` tells caches the response may be considered fresh for 3,600 seconds from generation time per HTTP caching rules.

`Cache-Control: no-cache` still permits storing the response, but requires the cache to revalidate before reusing it.

`Cache-Control: no-store` instructs caches not to store the response at all.

These three directives have distinct meanings; never treat `no-cache` as a synonym for `no-store`.

## 3. Cache-Control and Common Directives

`Cache-Control` is the modern response header for controlling HTTP caching. A single header can contain multiple directives separated by commas.

| Directive | Meaning |
| --- | --- |
| `public` | Response may be stored by shared caches if other conditions allow |
| `private` | Response is intended for a user's private cache; shared caches must not store it |
| `no-cache` | May be stored, but must validate with the origin before reuse |
| `no-store` | Do not store the response in any cache |
| `max-age=N` | Maximum freshness lifetime for general caches, in seconds |
| `s-maxage=N` | Freshness lifetime for shared caches; overrides `max-age` in shared caches |
| `must-revalidate` | Once stale, caches must revalidate before using the response |
| `immutable` | While fresh, clients need not revalidate merely on normal user reloads |
| `no-transform` | Intermediate caches must not alter the representation |
| `stale-while-revalidate=N` | Permits serving stale copy for a window while revalidating in the background, if supported |
| `stale-if-error=N` | Permits serving stale copy for a window when the origin errors, if supported |

### 3.1. max-age and s-maxage

~~~http
Cache-Control: public, max-age=600, s-maxage=3600
~~~

Browsers treat the response as fresh for 600 seconds. Shared caches such as CDNs can use 3,600 seconds because `s-maxage` takes precedence for shared caches.

If a response contains logged-in user data, do not mechanically add `public` or `s-maxage`. A shared cache could serve that content to another user if cache keys and policies are not designed properly.

### 3.2. no-cache Does Not Mean Do Not Store

~~~http
Cache-Control: no-cache
~~~

Browsers can store the body and validators. When reusing it, they send a conditional request so the server confirms whether the copy is still valid. If unchanged, the server returns `304` and the browser reuses the stored body.

### 3.3. no-store Is for Data That Must Not Be Cached

~~~http
Cache-Control: no-store
~~~

This directive suits sensitive content or responses forbidden from storage by application policy. It does not delete previously cached copies; consider URLs, cache keys, and invalidation policies when security requirements change.

### 3.4. private and public

- `private` prevents shared caches from storing the response, though a browser's private cache can still store it if other directives allow.
- `public` permits shared caches to store the response in cases where default rules might disallow it.

`public` is not an authentication or authorization mechanism. Never use it to turn a personalized endpoint into public content.

### 3.5. immutable Is Only Appropriate for Immutable URLs

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

This policy fits files whose names include a content fingerprint, such as `app.8c31e4ab.js`. When content changes, the build generates a new filename and new HTML points to the new URL.

Never apply a one-year `immutable` policy to fixed URLs such as `/app.js` if files can be replaced at the same path. Clients may hold stale versions for the entire freshness lifetime.

## 4. Expires and Nginx's expires Directive

### 4.1. Expires Is an Absolute Timestamp

`Expires` is an HTTP response header containing the date/time after which the response becomes stale. Example:

~~~http
Expires: Mon, 06 Dec 2027 10:00:00 GMT
~~~

`Cache-Control` `max-age` expresses relative freshness in seconds. In modern HTTP caching, `max-age` takes precedence over `Expires` for caches that understand `Cache-Control`.

### 4.2. expires Automatically Emits Two Headers

In Nginx, the `expires` directive adds or modifies `Expires` and `Cache-Control`:

~~~nginx
location /assets/ {
    expires 1h;
}
~~~

Nginx generates the corresponding `Expires` timestamp and `Cache-Control: max-age=3600`. Therefore, avoid adding a second `Cache-Control` header for the same purpose in the same location without understanding how duplicate headers combine.

### 4.3. Common Value Forms

| Configuration | Behavior |
| --- | --- |
| `expires 1h;` | Fresh for one hour; sets `Expires` and `Cache-Control` `max-age` |
| `expires 30d;` | Fresh for 30 days |
| `expires modified +24h;` | Computes `Expires` as file modification time plus 24 hours |
| `expires -1;` | `Expires` in the past and `Cache-Control: no-cache` |
| `expires epoch;` | `Expires` at epoch and `Cache-Control: no-cache` |
| `expires max;` | `Expires` far in the future and `max-age` ~10 years |
| `expires off;` | Does not add or modify these two headers |

Units `s`, `m`, `h`, `d`, `w`, `M`, or `y` can be used per Nginx time syntax. Verify directive syntax against your Nginx version before deploying.

### 4.4. Computing from Last-Modified Using modified

~~~nginx
location /downloads/ {
    expires modified +24h;
}
~~~

If a file was modified at 10:00 on day 1, `Expires` is calculated as that timestamp plus 24 hours, rather than 24 hours from the current response time.

This is helpful when cache lifetime should track file age, though note that an older file nearing expiration will be served with a short remaining cache window.

### 4.5. Do Not Configure Overlapping expires and add_header Cache-Control

~~~nginx
location /assets/ {
    expires 1y;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

`expires 1y` already emits `Cache-Control: max-age=...`. `add_header` appends another `Cache-Control` header field. Multiple headers with the same name can lead to unpredictable interpretations across clients and intermediaries.

Pick one approach:

- Use `expires 1y` when only `Expires` and `max-age` are needed.
- Use `expires off` alongside `add_header Cache-Control ...` when full control over directives like `public`, `immutable`, or `s-maxage` is needed.

## 5. ETag and Last-Modified Are Two Validators

### 5.1. ETag

`ETag` is an opaque validator tag generated by the server. Example:

~~~http
ETag: "64f8a21c-2b70"
~~~

Clients must not parse internal meaning from an `ETag`. They store it and send it back on subsequent requests via `If-None-Match`.

Nginx provides the directive:

~~~nginx
etag on;
~~~

For static files, Nginx defaults to generating `ETag` from file metadata, combining modification time (`mtime`) and file size. It is not a content checksum or cryptographic hash of the entire file.

Consequence: if file contents change while a deploy preserves both `mtime` and byte size, Nginx's metadata-based `ETag` may remain unchanged. Fingerprinted filenames or deploy workflows that ensure metadata updates reduce this risk.

`ETag` generation for static responses can be disabled via `etag off`, though consider carefully because clients lose a valuable validator mechanism.

### 5.2. Last-Modified

`Last-Modified` indicates when the representation was last modified:

~~~http
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
~~~

For static files, Nginx uses the file's modification timestamp as `Last-Modified`. Clients send it back via `If-Modified-Since` when revalidating.

`Last-Modified` is intuitive and widely compatible, though HTTP date precision is in whole seconds. Two edits within the same second can be indistinguishable by timestamp alone.

### 5.3. Comparison

| Characteristic | ETag | Last-Modified |
| --- | --- | --- |
| Format | Opaque entity tag | HTTP date |
| Request validator | `If-None-Match` | `If-Modified-Since` |
| Resolution | Depends on server tag generation | Typically 1-second resolution |
| For Nginx static files | Based on metadata such as `mtime` and size | Based on `mtime` |
| Is it a content hash? | Not by default for Nginx static ETags | No |
| Purpose | Compare representation versions | Compare modification timestamps |

Both validators can appear together in a response. Clients can store both and send corresponding conditional headers on later requests.

## 6. Conditional GET and 304 Not Modified Responses

### 6.1. Initial Download

The client lacks a cached copy, so it sends a normal request:

~~~http
GET /assets/app.8c31e4ab.js HTTP/1.1
Host: static.example.test
~~~

Nginx returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
ETag: "64f8a21c-2b70"
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
Content-Type: application/javascript

<file body>
~~~

The client caches the body, `Cache-Control`, and validators.

### 6.2. Stale Cache Sending Validators

Once the response becomes stale, the client can send:

~~~http
GET /assets/app.8c31e4ab.js HTTP/1.1
Host: static.example.test
If-None-Match: "64f8a21c-2b70"
If-Modified-Since: Sun, 06 Dec 2026 09:30:00 GMT
~~~

If the representation has not changed, the server returns:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=31536000, immutable
ETag: "64f8a21c-2b70"
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
~~~

The 304 response carries no body. The client retains its cached body and updates freshness metadata from the response.

If the representation has changed, the server returns 200 with the new body and validators.

### 6.3. If-None-Match Takes Precedence When Both Conditions Are Present

If a request includes both `If-None-Match` and `If-Modified-Since`, the `ETag` condition takes precedence under HTTP semantics. Do not assume the two conditions act as independent filters that must both pass.

For `GET`/`HEAD`, if the validator matches, the server returns 304. If it does not match, the server returns the updated representation.

### 6.4. Nginx's if_modified_since

~~~nginx
if_modified_since exact;
~~~

Options:

| Value | Meaning |
| --- | --- |
| `exact` | Considers representation unchanged only on exact timestamp match; default |
| `before` | Considers unchanged when file mtime is no newer than the client's timestamp |
| `off` | Ignores `If-Modified-Since` |

This directive governs `If-Modified-Since` handling; it does not disable `ETag` validation. Change from default only for specific compatibility needs after testing clients/caches.

## 7. Cache Policies by Resource Type

Do not apply a single global TTL to every URL. Choose policies based on change frequency and sensitivity.

| Content Type | Suggested Policy | Reason |
| --- | --- | --- |
| HTML entry point | `Cache-Control: no-cache` or short freshness | Must pick up new asset references after deploy |
| Fingerprinted JS/CSS | `public, max-age=31536000, immutable` | URL changes whenever content changes |
| Versioned images/fonts | Long TTL, optionally `immutable` | Content is uniquely identified by URL |
| Unfingerprinted static files | Short TTL or `no-cache` to revalidate | Content may change at the same URL |
| Public config JSON | Short TTL or `no-cache` | Config updates need relatively fast propagation |
| Personalized API | `private, no-cache` or `no-store` per requirements | Prevents shared caches serving wrong user's data |
| Sensitive data | `no-store` | Prevent caches from storing the response |

### 7.1. HTML Should Revalidate

HTML typically embeds paths to built assets:

~~~html
<script src="/assets/app.8c31e4ab.js"></script>
<link rel="stylesheet" href="/assets/site.73bd90c1.css">
~~~

If browsers cache HTML for too long, they continue requesting old assets or miss new releases. Setting HTML to `no-cache` allows storing a copy while requiring revalidation before reuse.

### 7.2. Fingerprinted Assets Can Be Cached Long-Term

~~~text
/assets/app.8c31e4ab.js
/assets/site.73bd90c1.css
/assets/logo.4e12f0aa.svg
~~~

The build pipeline generates fingerprints from content. When a file changes, its URL changes. Thus, a one-year `immutable` cache will not serve stale versions at the new URL; new HTML points to the new URL.

Ensure old files remain available long enough for users with open older HTML tabs or CDNs still caching older documents.

### 7.3. Unfingerprinted Resources

If a URL is `/images/logo.png` and its contents can change at the same path, do not attach long-term `immutable`. Use a short TTL, `no-cache`, or versioned URLs when updating content.

## 8. Sample Nginx Configuration for a Static Site

The example below demonstrates HTML revalidation, long caching for fingerprinted assets, and short caching for unfingerprinted files:

~~~nginx
http {
    server {
        listen 443 ssl;
        server_name static.example.test;

        root /srv/www/app/current/public;

        etag on;
        if_modified_since exact;

        # HTML is the entry point; revalidate to pick up new releases.
        location ~* \.html$ {
            expires -1;
        }

        # Regex for fingerprinted files must precede the general regex.
        location ~* \.[0-9a-f]{8,}\.(?:css|js|woff2|png|jpg|jpeg|svg)$ {
            expires off;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }

        # Unfingerprinted files cache only briefly.
        location ~* \.(?:css|js|woff2|png|jpg|jpeg|svg)$ {
            expires 1h;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

This is an HTTP server snippet; real deployments require TLS certificates and appropriate security settings.

Key points to note:

1. `etag on` enables `ETag` for static responses; this is also Nginx's typical default.
2. `if_modified_since exact` retains default behavior for `Last-Modified` conditional requests.
3. HTML uses `expires -1` to emit a past `Expires` date and `Cache-Control: no-cache`.
4. Fingerprinted files set `expires off` to avoid generating another `Cache-Control`, then set the complete policy via `add_header`.
5. The fingerprinted regex appears before the general static file regex because Nginx selects the first matching regex in declaration order.
6. Unfingerprinted static files use `expires 1h`, so Nginx emits `Expires` and `Cache-Control: max-age=3600`.
7. `try_files` checks file existence and returns 404 when absent.

## 9. add_header, always, and Inheritance Rules

### 9.1. add_header

~~~nginx
location /assets/ {
    add_header Cache-Control "public, max-age=3600";
}
~~~

By default, `add_header` adds headers only for a fixed set of status codes defined by Nginx, covering success responses and certain redirects: 200, 201, 204, 206, 301, 302, 303, 304, 307, and 308.

### 9.2. always

~~~nginx
location /private/ {
    add_header Cache-Control "private, no-store" always;
}
~~~

The `always` parameter instructs Nginx to emit the header regardless of status code. This is useful when error responses should also carry a cache policy, such as preventing caching of 404/500 responses in sensitive areas.

Never set `public, max-age=31536000, immutable` with `always` on a broad regex that might return 404. If caches store a 404 for one year, a newly deployed file at that URL may remain invisible to users.

### 9.3. add_header Inheritance

Traditionally, parent-level `add_header` directives are inherited only when the current scope defines no `add_header` directives of its own. Thus, adding one header in a child location drops headers declared at `server`.

Audit all required headers in every location and check your Nginx version before relying on newer inheritance directives. Never assume a server-level security header appears in every location if child locations define their own `add_header`.

### 9.4. Avoid Multiple Sources Generating Cache-Control

Multiple components may emit headers:

- Nginx `expires`.
- `add_header Cache-Control`.
- Upstream `Cache-Control` headers in reverse proxy setups.
- Front-end CDNs or gateways.

Inspect final responses to catch duplicate headers or conflicting policies. Designate one authoritative layer per response group.

## 10. Cache-Control Is Not Nginx proxy_cache

These are two different mechanisms:

| Mechanism | Effect |
| --- | --- |
| Response `Cache-Control` / `Expires` | Instructs browsers, CDNs, and shared caches how to store/revalidate responses |
| Nginx `proxy_cache` | Configures Nginx to store upstream responses in its own local cache |
| Nginx `open_file_cache` | Caches metadata/file descriptors of opened files; not an HTTP response cache |

Adding `Cache-Control: max-age=3600` to a static response does not enable Nginx `proxy_cache`. Conversely, configuring `proxy_cache` does not automatically give browsers the right policy; headers and cache keys must be designed separately.

For static content served directly from disk via the static module, browsers and CDNs are the main downstream caches. Nginx can optimize file opening/metadata separately, which does not replace HTTP caching semantics.

## 11. Content Compression and Vary

When Nginx serves gzip conditionally based on `Accept-Encoding`, intermediate caches must distinguish compressed and uncompressed representations.

~~~nginx
http {
    gzip on;
    gzip_vary on;
    gzip_types text/css application/javascript application/json image/svg+xml;
}
~~~

`gzip_vary on` tells Nginx to emit `Vary: Accept-Encoding` when gzip applies. Caches inspect `Accept-Encoding` when choosing representations, avoiding sending compressed bytes to clients that do not support them or vice versa.

`Vary` is not a cache lifetime; it identifies which request headers influence the representation. With a CDN, verify cache keys and `Vary` handling so variants do not mix.

## 12. Testing Responses and Conditional Requests

### 12.1. Inspecting Headers with curl

~~~bash
curl -sSI https://static.example.test/index.html
curl -sSI https://static.example.test/assets/app.8c31e4ab.js
~~~

Check these headers:

- `Cache-Control`
- `Expires`
- `ETag`
- `Last-Modified`
- `Vary`
- `Content-Type`

### 12.2. Testing If-None-Match

Grab the `ETag` from the first response, then resend that exact value:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "64f8a21c-2b70"' \
  https://static.example.test/assets/app.8c31e4ab.js
~~~

If the validator still matches, the expected response is 304. Change the `ETag` to a different value to observe a 200 response with a body.

### 12.3. Testing If-Modified-Since

Grab `Last-Modified` from the response, then send:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'If-Modified-Since: Sun, 06 Dec 2026 09:30:00 GMT' \
  https://static.example.test/assets/app.8c31e4ab.js
~~~

If the timestamp matches per the `if_modified_since` mode, the server can return 304. Substitute an older timestamp to verify a 200 response.

### 12.4. Differences Between -I and Conditional GET

`curl -I` sends a `HEAD` request without fetching the response body. It is quick for inspecting headers, though it does not always mirror full application `GET` behavior. When testing conditional `GET`, send `GET` with `-D - -o /dev/null` as shown above to observe status and headers without printing the body.

### 12.5. Interpreting 304 Correctly

A 304 response:

- Contains no representation body.
- Indicates the stored copy may be reused.
- May refresh cache metadata such as `Cache-Control`, `Expires`, `ETag`, or `Last-Modified`.

A `304` in logs is not an error. If dashboards count only 2xx as healthy, include 304 as valid cache revalidation traffic.

## 13. Logging for Cache Diagnostics

You can record request validators and response cache headers in HTTP access logs:

~~~nginx
http {
    log_format static_cache
        '$remote_addr "$request" status=$status '
        'bytes=$body_bytes_sent request_time=$request_time '
        'if_none_match="$http_if_none_match" '
        'if_modified_since="$http_if_modified_since" '
        'cache_control="$sent_http_cache_control" '
        'expires="$sent_http_expires" '
        'etag="$sent_http_etag" '
        'last_modified="$sent_http_last_modified"';

    server {
        access_log /var/log/nginx/static-cache.log static_cache;
    }
}
~~~

`$http_*` variables reflect incoming client request headers; `$sent_http_*` variables reflect outgoing response headers sent by Nginx.

Example:

~~~text
status=304 bytes=0
if_none_match="64f8a21c-2b70"
cache_control="public, max-age=3600"
etag="64f8a21c-2b70"
~~~

This confirms the client sent a validator and Nginx returned 304. Zero body bytes are normal for this response.

Never log full cookies, authorization headers, or query strings containing tokens solely for cache debugging. Select minimal fields and protect log files.

## 14. Diagnosing Common Cache Issues

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Users still see old JavaScript after deploy | HTML or asset URL unchanged; TTL too long | Check fingerprints, `Cache-Control`, and HTML references |
| HTML does not reflect new release | HTML cached fresh too long | Use `no-cache` or short TTL for entry points |
| Fingerprinted assets re-downloaded repeatedly | Headers lack freshness or CDN not caching | Check `max-age`, `immutable`, `Vary`, and cache keys |
| Always 200 even when file has not changed | Client omits validators or validators stripped | Check `If-None-Match`, `If-Modified-Since`, `ETag`, `Last-Modified` |
| 304 response yet application errors | Client/cache mishandling validators or cached body | Check prior request body, cache implementation, and response headers |
| Missing `ETag` | `etag off`, different module/handler, or stripped header | Check location config, static response, and upstream headers |
| `ETag` unchanged after file edit | `mtime` and byte size were preserved | Inspect deploy pipeline; use fingerprinted URLs |
| `Cache-Control` appears twice | Both `expires` and `add_header` emit the header | Pick one policy source or check merged headers |
| Security header vanishes in child location | `add_header` inheritance rule | Re-declare full headers in location or check version inheritance |
| CDN serves wrong compression variant | Missing `Vary: Accept-Encoding` or wrong cache key | Enable `gzip_vary` and inspect CDN config |
| 404s cached long-term | Long-TTL policy applied to error status codes | Inspect status, `always`, cache rules, and purge |
| Browser sends no request on reload | Copy still fresh or memory/disk cache hit | Check DevTools and freshness policy |

## 15. Lab Practice: Verifying Cache-Control and Validators

### 15.1. Prepare Static Files

In the lab web root, create:

~~~text
public/
  index.html
  assets/
    app.8c31e4ab.js
    site.73bd90c1.css
    logo.svg
~~~

`index.html` references the two fingerprinted files. These are lab files with no confidential data.

### 15.2. Apply Configuration

Use the configuration from section 8 pointing the web root to `public`. Validate:

~~~bash
nginx -t
nginx -T
~~~

After validation passes, reload Nginx per your environment:

~~~bash
nginx -s reload
~~~

### 15.3. Observe Policies by File Type

~~~bash
curl -sSI http://127.0.0.1/index.html
curl -sSI http://127.0.0.1/assets/app.8c31e4ab.js
curl -sSI http://127.0.0.1/assets/logo.svg
~~~

Expected:

- HTML has `Cache-Control: no-cache` and a past `Expires` date.
- Fingerprinted files have `Cache-Control: public, max-age=31536000, immutable`.
- Unfingerprinted files have `max-age=3600` from `expires 1h`.
- Static responses carry `ETag` and `Last-Modified` if enabled and not overridden by another location/header rule.

### 15.4. Verify 304

1. Request an asset URL and save its `ETag` value.
2. Send a second `GET` request with `If-None-Match` set to that `ETag`.
3. Observe status `304` and confirm there is no body.
4. Modify the file contents so metadata changes; resend the old validator.
5. Observe a `200` response with updated `ETag`/`Last-Modified`.

If content is modified while preserving `mtime` and byte size, Nginx's metadata-based `ETag` may remain unchanged. Use fingerprinted filenames or update metadata cleanly during deployment to avoid stale caches.

### 15.5. Test add_header and Error Statuses

Temporarily create a location returning 404 and test two variants:

~~~nginx
location = /missing-test {
    add_header Cache-Control "no-store";
    return 404;
}
~~~

Then test:

~~~nginx
location = /missing-test {
    add_header Cache-Control "no-store" always;
    return 404;
}
~~~

Compare the response headers. The second variant emits the header even for status 404. Remove the test route after finishing the lab.

## 16. Scenario Exercises and Solutions

### Exercise 1 — HTML Cached for One Year

An application sets `Cache-Control: public, max-age=31536000, immutable` on `/index.html`. After deployment, users still load the old bundle.

**Answer:** HTML is the entry point referencing assets. A one-year cache makes clients retain old HTML. Switch HTML to `no-cache` or short freshness; apply long caching only to fingerprinted assets.

### Exercise 2 — Does no-cache Store the Body?

A response carries `Cache-Control: no-cache`, an `ETag`, and a body. Can the browser store the response?

**Answer:** yes. `no-cache` requires revalidation before reuse, not forbidding storage. `no-store` is the directive that forbids storing.

### Exercise 3 — ETag Unchanged After Deployment

A JS file's contents changed, yet `mtime` and size stayed identical. Nginx keeps emitting the same `ETag`.

**Answer:** Nginx's static `ETag` is derived from file metadata, not a content hash. Deployments must update metadata or use content-hashed fingerprinted URLs.

### Exercise 4 — Why Was the Response 304?

A client sent `If-None-Match` and the server returned `304` with no body.

**Answer:** the validator matched the current representation. The client reuses its cached body and updates freshness metadata from the response; this is a successful revalidation.

### Exercise 5 — Does expires 1h Emit Cache-Control?

An operator sees `expires 1h` in config and assumes it only generates `Expires`.

**Answer:** Nginx emits both `Expires` and the matching `Cache-Control: max-age`. Avoid adding a second `Cache-Control` for the same purpose without inspecting the final response.

### Exercise 6 — Both If-None-Match and If-Modified-Since Present

A client sends both validators. `ETag` does not match, while `Last-Modified` appears unchanged.

**Answer:** `If-None-Match` takes precedence. Do not let `Last-Modified` override a mismatched `ETag`.

### Exercise 7 — CDN Serves Wrong gzip Asset Variant

Client A supports gzip; Client B does not. The CDN serves the wrong representation.

**Answer:** check `Vary: Accept-Encoding`, enable `gzip_vary on`, and configure CDN cache keys to separate variants.

### Exercise 8 — Why Does 404 Also Carry Cache-Control?

A location sets `add_header Cache-Control no-store always` and returns 404.

**Answer:** `always` instructs Nginx to emit the header on all status codes, including 404. This is useful to prevent caching errors, though avoid pairing `always` with long-TTL caching for resources that might not exist yet.

## 17. Pre-Deployment Checklist

### Freshness Policy

- [ ] HTML entry points use `no-cache` or short TTL.
- [ ] Fingerprinted assets use long TTL and `immutable`.
- [ ] Unfingerprinted URLs use TTL matching update frequency.
- [ ] Personalized APIs use `private`/`no-cache` or `no-store` per requirements.
- [ ] Never use `public` on responses containing private data.

### Validators

- [ ] `ETag` and `Last-Modified` verified on static responses.
- [ ] Understood that Nginx static `ETag` relies on file metadata.
- [ ] Deploy pipelines do not inadvertently preserve `mtime`/size when content changes.
- [ ] Conditional `GET` tested with `If-None-Match` and `If-Modified-Since`.
- [ ] `304` responses counted as successful revalidation traffic.

### Nginx Configuration

- [ ] `expires` and `add_header Cache-Control` do not create duplicate policies.
- [ ] `add_header` inheritance audited across locations.
- [ ] `always` used intentionally, especially for 404/5xx.
- [ ] `Vary` checked when gzip or multiple representations are active.
- [ ] Final headers verified via `curl`/DevTools/CDN responses.

### Operations

- [ ] URL versioning or purge strategy exists when invalidation is needed.
- [ ] Old assets retained long enough for previous HTML versions.
- [ ] Status codes, request validators, and response cache headers logged appropriately.
- [ ] No tokens, cookies, or sensitive data logged.
- [ ] Policies tested across both browser cache and shared cache/CDN.

## 18. Conclusion

`Cache-Control` governs how long responses may be stored and reused; Nginx's `expires` generates `Expires` and `max-age`; `ETag` and `Last-Modified` allow clients to validate representations without re-downloading bodies. When validators match, Nginx returns 304 and browsers reuse their stored copies.

Policies should align with resource lifecycles: HTML must revalidate to discover new releases, fingerprinted assets can be cached long-term with `immutable`, and unfingerprinted URLs need shorter TTLs or revalidation. Avoid conflicting `expires` and `add_header` rules, audit header inheritance, and verify actual responses with `curl`.

**Effective caching coordinates URL versioning, freshness, validators, and deployment workflows.** Increasing TTLs without versioning assets simply traps users on stale content longer.

## 19. References

- [Nginx — Module ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `expires`, `add_header`, and `add_header_inherit` directives.
- [Nginx — Module ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `etag`, `if_modified_since`, static file handling, and HTTP variables.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, `Cache-Control`, and cache behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `ETag`, `Last-Modified`, conditional requests, and `304 Not Modified`.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): `immutable` directive.
