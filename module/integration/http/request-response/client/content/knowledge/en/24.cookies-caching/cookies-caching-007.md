# Handling 304 Not Modified with Stored Data

## 1. Real-world problem: the server says "not modified"—what must the client do?

In the **Cookies and Caching** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, we design reliable HTTP clients for integrating external services: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pools, observability, and network failure testing. When an application repeatedly fetches the same resource—pricing tables, configs, catalogs, images, or documents—it can optimize with **HTTP conditional requests** and reuse **stored data**.

Common scenario:

1. The client sends GET `/v1/catalog`, receiving `200 OK` with JSON and an `ETag`.
2. The client stores that JSON alongside the validator in a cache scoped properly to the user/partner.
3. When it must check the server again, the client sends `If-None-Match`.
4. If the representation hasn't changed, the server returns `304 Not Modified` and **does not resend the JSON body**.
5. The client retrieves the **matching old body** from the cache, updates permitted metadata, and returns it to the business layer.

~~~mermaid
sequenceDiagram
    participant App as Adapter / business service
    participant Cache as Local cache
    participant HTTP as HTTP client
    participant Origin as Catalog upstream
    App->>Cache: Lookup catalog entry
    Cache-->>App: Miss
    App->>HTTP: GET /v1/catalog
    HTTP->>Origin: GET
    Origin-->>HTTP: 200 + ETag "cat-v7" + JSON body
    HTTP-->>App: Status + headers + body
    App->>Cache: Save body and validator
    Note over App,Cache: Later, revalidation is required
    App->>Cache: Lookup matching entry
    Cache-->>App: Stored body + ETag "cat-v7"
    App->>HTTP: GET + If-None-Match: "cat-v7"
    HTTP->>Origin: Conditional GET
    Origin-->>HTTP: 304 + updated cache metadata, no body
    HTTP-->>App: 304 headers
    App->>Cache: Select/update matching stored entry
    Cache-->>App: Original JSON body
    App-->>App: Use cached representation
~~~

**Core rule:** `304` does not mean "empty content" or "failed request." It signals **the matching stored representation may be reused**, provided the exact entry is found and HTTP cache validation rules are followed. If the client **no longer holds the stored body**, `304` alone cannot materialize new data.

### 1.1. Learning outcomes

After this lesson, learners will be able to:

- Interpret `200`, `304`, and other responses in a revalidation flow.
- Distinguish `ETag`, `Last-Modified`, `If-None-Match`, and `If-Modified-Since`.
- Design cache keys accounting for URI, `Vary`, principal, tenant, and authentication scope.
- Know when a body may be reused and which metadata must be updated from `304`.
- Handle cache misses/eviction, invalid validators, concurrent requests, 5xx, timeouts, and redirects.
- Implement JDK `HttpClient`, Spring `RestClient`, and `WebClient` without mistaking `304` for an empty body.
- Distinguish self-managed caches from transparent HTTP caches in OkHttp/Apache or gateways.
- Write tests verifying the old body is never overwritten with empty content and data never leaks between users.

Examples use Java 17+, Spring Framework 6.1+, and RFC 9110/9111; code snippets are bounded to small JSON payloads to keep focus on conditional GET. For large files, combine streaming, checksums, temp files, and atomic publication.

## 2. Exact meaning of HTTP 304 per RFC 9110

According to [RFC 9110, section 15.4.5](https://www.rfc-editor.org/rfc/rfc9110#section-15.4.5), `304 Not Modified` occurs when a server receives a **conditional GET or HEAD** and the stored-copy condition makes resending the representation unnecessary; otherwise, the server would return `200 OK` with that representation.

Illustrative response:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:31:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=120
Vary: Accept-Language

~~~

**There is no HTTP response content after the headers.** RFC 9110 specifies 304 ends right after the header section, with no content or trailers. Never invoke a body decoder expecting resource JSON.

### 2.1. 304 is not a redirect

Even though `304` sits in the 3xx status range, it **does not** tell the client to follow a `Location` header like `301`/`302`/`307`. It is a cache validation signal; automatic redirects and HTTP cache revalidation are two distinct mechanisms.

### 2.2. 304 is not 200 with an empty body

Comparison:

| Response | Body of current HTTP response | What the client should do |
| --- | --- | --- |
| `200 OK` + JSON | Has new body | Replace cached content if eligible |
| `200 OK` + empty body | New body is genuinely empty | Handle per contract; never treat as 304 |
| `204 No Content` | No body | Method-specific outcome; never automatically serve old body |
| `304 Not Modified` | No body | Serve the **exact stored representation** after validation |
| `404 Not Found` | May carry error body | Never serve stale cache if policy forbids |
| `412 Precondition Failed` | Precondition failed | Handle per contract; do not infer "unchanged" |

### 2.3. What metadata can 304 contain?

A server generating 304 must emit essential fields such as `Date`, `ETag`, `Vary`, `Cache-Control`, `Expires`, and `Content-Location` if those fields would appear on the corresponding 200. `Last-Modified` is also helpful when applicable. Yet 304 **carries no new representation** and must not be treated as a full resource response.

The content payload resides in the cache, while metadata is freshened per [RFC 9111, section 4.3.4](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.4).

## 3. Initial full GET: storing body and validators

Initially, the client has no cached representation:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Language: vi
Authorization: Bearer <redacted>
~~~

Server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=120
ETag: "catalog-v7"
Last-Modified: Mon, 09 Nov 2026 14:00:00 GMT
Vary: Accept-Language

{"version":7,"currency":"VND","items":[{"sku":"P17","price":125000}]}
~~~

The application must store more than just JSON:

| Category | Example stored data |
| --- | --- |
| Cache identity | Method GET, origin, path, query, tenant, principal, content variant |
| Representation | Raw bytes/parsed DTO, content type, content encoding |
| Validators | `ETag: "catalog-v7"`, `Last-Modified` |
| Cache policy | `Cache-Control`, `Expires`, `Date`, `Age`, `Vary` |
| Storage metadata | Stored time, integrity check, size, version, TTL/quota |
| Security scope | Service account/authorization context, environment, visibility |

If the server returns `Cache-Control: no-store`, a compliant HTTP cache must not store the response for reuse. Custom caching layers must also respect data/contract constraints; never treat `ETag` as permission to save sensitive data.

### 3.1. Choosing "raw body" or parsed DTO?

- **Raw bytes**: suits a true HTTP cache returning intact representations; must retain Content-Type/Content-Encoding.
- **Parsed DTO**: suits internal domain caches, though schemas must be versioned—never assume a DTO matches old bytes if a new serializer changes.
- **File/storage object**: suits large bodies, saved with metadata, checksums, and atomic storage commits.

For small JSON examples in this lesson, storing UTF-8 strings or immutable DTOs with validators works well to demonstrate 304 handling. For end-user HTTP proxies, prefer full HTTP cache semantics rather than hand-rolling one.

## 4. If-None-Match with ETag: the preferred revalidation path

`ETag` is an **entity tag**, an opaque validator defined by the origin—such as `"catalog-v7"` or `W/"catalog-v7"`. Clients must not assume tags are SHA-256 hashes, sequential version numbers, or derivable from JSON.

Flow:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-v7"
~~~

If the selected representation matches under GET rules:

~~~http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: private, max-age=120
Date: Tue, 10 Nov 2026 09:31:00 GMT
Vary: Accept-Language

~~~

If content changed:

~~~http
HTTP/1.1 200 OK
ETag: "catalog-v8"
Content-Type: application/json
Cache-Control: private, max-age=120
Vary: Accept-Language

{"version":8,"currency":"VND","items":[{"sku":"P17","price":130000}]}
~~~

### 4.1. Strong and weak ETags

| ETag | Kind | Meaning for validation |
| --- | --- | --- |
| `"v7"` | Strong | Validator with strong comparison semantics |
| `W/"v7"` | Weak | Indicates semantically equivalent representations even if bytes differ |
| `"v8"` | Strong, differs from v7 | Does not match by ETag value |
| `v7` without quotes | Invalid syntax | Never add quotes yourself unless contracted |

For GET/HEAD `If-None-Match`, the standard uses **weak comparison**; weak ETags work for cache revalidation. Conversely, `If-Range` in download resumption requires strong validators; never stitch chunks using weak ETags.

### 4.2. Never interpret ETag contents yourself

Wrong:

~~~java
// Do not assume ETag is a version number and increment/decrement it.
int version = Integer.parseInt(etag.replace("\"", ""));
~~~

Right: preserve the ETag value verbatim per header semantics and resend it in `If-None-Match` when the cached entry genuinely matches.

### 4.3. When both ETag and Last-Modified exist

Both conditional headers may be sent for legacy server/proxy compatibility, yet **`If-None-Match` takes precedence**; recipients must ignore `If-Modified-Since` when a valid `If-None-Match` is present per RFC 9110. Simple applications typically send ETag if available and fall back to Last-Modified only when ETag is absent.

## 5. If-Modified-Since with Last-Modified: fallback with different precision

If the initial response omitted ETag yet returned:

~~~http
Last-Modified: Mon, 09 Nov 2026 14:00:00 GMT
~~~

the client may send:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
If-Modified-Since: Mon, 09 Nov 2026 14:00:00 GMT
~~~

The server evaluates when the selected representation was modified. If unmodified after that timestamp, it can return 304; if modified, it returns 200 with new content.

### 5.1. Limitations of timestamp validators

- HTTP-dates normally have one-second granularity; multiple updates within a single second can go undetected.
- Origin/proxy clocks can drift or metadata may be unstable.
- "Last-Modified unchanged" does not prove representations are **byte-for-byte identical**.
- An API might derive Last-Modified from related metadata rather than raw record modification times.
- `If-Modified-Since` expects a standard HTTP-date; never substitute epoch millis or ISO 8601 unless explicitly defined by the upstream.

**Prefer ETag when present** because it is explicitly designed to identify selected representations. Still, validator quality depends on the server; a buggy upstream ETag can cause clients to keep stale bodies wrongly.

## 6. From 200 to 304: two distinct data paths

~~~mermaid
flowchart TD
    A["Need representation"] --> B{"Matching cache entry and still fresh?"}
    B -- "Yes" --> C["Use stored body: cache hit"]
    B -- "No" --> D{"Stored body + validator exist?"}
    D -- "No" --> E["Unconditional GET"]
    D -- "Yes" --> F["Conditional GET with ETag / Last-Modified"]
    E --> G["Receive response"]
    F --> G
    G --> H{"Status?"}
    H -- "200" --> I["Validate/cache new body"]
    H -- "304" --> J{"Exact matching stored entry?"}
    J -- "Yes" --> K["Freshen metadata, reuse stored body"]
    J -- "No" --> L["Contract error / one safe unconditional fetch"]
    H -- "4xx/5xx" --> M["Error policy; stale only if allowed"]
    H -- "redirect" --> N["Origin/redirect policy"]
    I --> O["Serve representation"]
    K --> O
~~~

### 6.1. When still fresh, must you hit the network?

No. If the cache entry remains fresh per `Cache-Control`/freshness policy, the client can serve it immediately, subject to request directives/authorization/application rules. Conditional GET usually occurs once the entry turns **stale**, the request demands revalidation (e.g., `Cache-Control: no-cache`), or business logic requires verification.

### 6.2. 304 is a cache revalidation hit, not a body download

Observability should distinguish:

- `CACHE_HIT_FRESH`: served from cache with zero network calls.
- `CACHE_REVALIDATED_304`: contacted server, reused stored body.
- `CACHE_REPLACED_200`: server delivered a new body.
- `CACHE_MISS_200`: initial download.
- `CACHE_MISSING_ON_304`: matching body vanished, must fail/re-fetch.
- `REVALIDATION_ERROR`: DNS/TLS/timeout/5xx; handle stale per policy.

A high 304 rate does not mean every request is instant: DNS/TCP/TLS, network latency, and server processing still happen.

## 7. Bodyless 304: common client-code bugs

### 7.1. Bug: overwriting the cached body with an empty body

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// Wrong: 304 carries no new JSON body.
cache.put(key, response.body());
~~~

When the server returns 304, `response.body()` can be an empty string, null, or a decoder output lacking a representation, depending on the API. Overwriting the cache with it wipes out data for future requests.

### 7.2. Bug: treating 304 as a 3xx redirect

~~~java
// Wrong: not every 3xx follows Location.
if (status >= 300 && status < 400) {
    redirectTo(response.headers().firstValue("Location"));
}
~~~

`304` has distinct semantics, not redirection. Branch on `304` before any redirect status handling.

### 7.3. Bug: decoding JSON directly from 304

~~~java
// 304 is not defined as a new JSON document.
Catalog catalog = mapper.readValue(
        response.body(), Catalog.class);
~~~

On `304`, retrieve the matching cached DTO/bytes and update only permitted metadata.

### 7.4. Bug: "304 means success, returning null is fine"

With application caches, returning `null` can cause business layers to delete data, emit wrong 204s, or write nulls into databases. Use an explicit result type:

~~~java
sealed interface FetchOutcome {
    record FreshBody(byte[] body) implements FetchOutcome {}
    record ReusedStoredBody(byte[] body) implements FetchOutcome {}
}
~~~

Larger apps can also model `NotFound`, `RateLimited`, `Unavailable`, `CorruptCache`, or metadata `source=NETWORK/CACHE_REVALIDATED`; never overload `null` for multiple states.

## 8. Cache keys: find the exact stored representation before reusing

A cache entry must not be keyed solely by path `/v1/catalog`. HTTP representations can depend on request and authorization parameters.

| Component | Example | Why needed |
| --- | --- | --- |
| Scheme/host/port | `https://catalog.partner.example:443` | Different origins hold different data |
| Method | `GET` | Prevents cross-method reuse |
| Raw path/query | `/v1/catalog?region=vn` | Changing region changes the body |
| Headers listed in Vary | `Accept-Language: vi` | Language-specific representations |
| Principal/tenant | tenant A vs. B | Prevents leaking private data |
| Authorization scope | service account/scope version | Representation may depend on permissions |
| Content coding | identity vs. gzip | Bytes/hashes are not equivalent |
| API/schema version | v1 vs. v2 | Avoids parsing under wrong schema |
| Environment | staging vs. prod | Never mix datasets |

### 8.1. Vary affects the cache key

A server may emit:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

The cache must store the corresponding request header values to distinguish variants when selecting stored responses. If request A used `Accept-Language: vi` while request B asks for `en`, **never reuse A's body** on 304 for request B.

`Vary: *` carries special semantics: a stored response cannot be selected by matching ordinary request headers; an HTTP cache must never treat wildcard Vary as a simple reusable variant.

### 8.2. Authorization and tenant isolation

Even when an upstream omits `Vary: Authorization`, personalized data caches **must** isolate by identity/tenant/scope per application policy. Never put raw Bearer tokens/cookie values into metric labels or logged keys. Use stable internal authenticated principal IDs paired with scope versions and cache access controls.

### 8.3. Never reuse cross-origin

Cached content from `catalog.partner.example` must never satisfy a 304 from `catalog-preview.example` or a redirected endpoint outside allowed origins. HTTP clients behind proxies/CDNs must respect cache-key/redirect/auth trust boundaries.

## 9. Cache-Control: fresh, stale, no-cache, and no-store

Common directives:

| Directive | Summary for private/client caches |
| --- | --- |
| `Cache-Control: max-age=120` | Representation considered fresh for 120s lifetime via age calculation |
| `Cache-Control: no-cache` | Storable, yet must revalidate before reuse per standard rules |
| `Cache-Control: no-store` | Must not store response/request for reuse in HTTP caches |
| `Cache-Control: private` | Shared caches must not store private content; private caches may per rules |
| `Cache-Control: public` | Shared caches may store when conditions match; does not bypass auth policies |
| `Cache-Control: must-revalidate` | Once stale, must not reuse without successful validation unless another rule allows |
| `Cache-Control: stale-while-revalidate` | Permits serving stale temporarily while revalidating asynchronously if supported |
| `Cache-Control: stale-if-error` | May serve stale within a window upon eligible errors if supported |
| `Age` | Reflects estimated response age across the cache chain |
| `Date` / `Expires` | Timing metadata supporting freshness calculations |

### 9.1. Do not simply do "on 304 -> add max-age seconds"

Suppose the new response contains:

~~~http
Date: Tue, 10 Nov 2026 09:31:00 GMT
Age: 30
Cache-Control: max-age=120
~~~

Ignoring minor network transit, estimated remaining freshness upon receipt is around **90 seconds**, not a full 120. Compliant caches compute `current_age` per RFC 9111 accounting for `Date`/`Age` and local/resident time. A `304` carrying new `Date`/`Cache-Control` updates metadata properly rather than blindly setting `expiresAt = now + maxAge`.

### 9.2. 304 never makes a no-store response cacheable

If the original entry was barred from storage by `no-store`, the application must not illegally cache a body just because a 304 later appeared. If 304 updates the policy to `no-store`, enforce admission/eviction per security rules.

### 9.3. Stale-if-error is not a default fallback

When revalidation hits 503 or timeout, the client **must not by default** return old cached data forever. Serving stale requires permission under HTTP caching rules and business contracts, with bounded max stale age, access checks, telemetry, and matching criticality. For balances or access permissions, stale data may be unacceptable.

## 10. 304 revalidates a cached response, never replacing the body

RFC 9111 §4.3.4 dictates that upon receiving 304, the cache must locate a **stored response eligible to be selected for that request**, then update metadata from 304 per §3.2 rules.

Suppose the cache holds:

~~~http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=60
Vary: Accept-Language
Content-Type: application/json

{"version":7,"label":"Hello"}
~~~

Moments later, origin responds:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:02:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=300
Vary: Accept-Language

~~~

**The body remains version 7 JSON.** The cache may update Date, Cache-Control, ETag, and metadata supplied by 304; it must never overwrite the stored representation with 304's empty body.

### 10.1. Validator-based entry selection rules

1. Consider only entries matching cache key/request and `Vary`, ignoring freshness.
2. If 304 carries a strong validator, it must match the stored response's strong validator; on mismatch, do not update.
3. If no strong validator exists yet a weak validator is present, apply rules picking the closest matching stored response.
4. If 304 has no validator at all, update only in narrow RFC 9111-defined cases—never solely because paths match.
5. For the identified entry, update headers per RFC 9111 §3.2; never mix response fields arbitrarily.

A custom domain cache may adopt a **stricter** rule: reject any 304 unless snapshot/validator/Vary match completely. That is safer than reusing a body belonging to another variant or user.

### 10.2. Metadata requiring attention

| Header | What to consider |
| --- | --- |
| `ETag` | Confirms entry; never turn the tag into a content hash |
| `Last-Modified` | Time validator; updatable |
| `Date`/`Age` | Response age and freshness |
| `Cache-Control`/`Expires` | Lifetime, storage permission, serve-stale permission |
| `Vary` | Which variants can be reused |
| `Content-Location` | Representation metadata; do not turn into redirect |
| `Content-Type` | Never decode old body under an incompatible new schema |
| `Set-Cookie` | Managed separately as session state, not as an automatic cache key |

Error-preventing pattern:

~~~java
if (status == 304) {
    CachedEntry selected = findMatchingEntry(request, response);
    if (selected == null || !selected.bodyExists()) {
        throw new CacheValidationException(
                "304 without valid stored representation");
    }
    // Update validated metadata atomically; keep original body.
    return selected.body();
}
~~~

`CachedEntry`, `findMatchingEntry`, and `CacheValidationException` are application abstractions, not built-in JDK/Spring APIs.

## 11. When 304 arrives after the cache lost the content

A common race:

1. Worker A reads the ETag from cache and sends `If-None-Match`.
2. An eviction job or worker B deletes the entry's body.
3. Origin returns 304 because the validator still matches.
4. Worker A holds only the ETag, with no JSON/file left to return to the caller.

You cannot conjure content from 304. Only two options are valid:

- Report `CACHE_MISSING_ON_304` and let the caller retry at the business layer.
- Run **one bounded unconditional GET** (omitting both `If-None-Match` and `If-Modified-Since`), receiving a full 200 body and saving the fresh entry after validation.

~~~mermaid
flowchart TD
    A["Conditional GET -> 304"] --> B{"Body matches cache key/identity?"}
    B -- "Yes" --> C["Update metadata; return stored body"]
    B -- "No" --> D["Invalidate broken entry"]
    D --> E{"Deadline and recovery budget remain?"}
    E -- "Yes" --> F["Unconditional GET without validators"]
    F --> G{"200 + valid body?"}
    G -- "Yes" --> H["Atomic store new entry"]
    G -- "No" --> I["Error, no empty body"]
    E -- "No" --> I
~~~

**Never keep resending the same conditional request**, or the origin will keep returning 304 and the client will remain bodyless.

### 11.1. Distinguishing misses from corruption

- Cache miss: no entry exists.
- Broken entry: metadata exists, yet the blob/file vanished.
- Corrupt entry: blob exists, yet hash/size/storageVersion mismatch.
- Variant mismatch: data exists, yet differs in principal, language, encoding, or Vary.

None of these are **sufficient** to serve content on 304. For disk caches, verify checksums/manifests and commit body+metadata atomically.

## 12. Condition and outcome matrix

| Local state | Request | Server | Decision |
| --- | --- | --- | --- |
| Empty cache | Normal GET | 200 | Validate, store if permitted |
| Body v7 | If-None-Match v7 | 304 v7 | Reuse v7 and freshen metadata |
| Body v7 | If-None-Match v7 | 200 v8 | Replace with v8 |
| Body v7 | If-None-Match v7 | 304 conflicting validator | Reject/re-fetch; never blindly reuse |
| Body just evicted | Conditional GET in flight | 304 | One unconditional GET or fail |
| Body v7 yet principal changed | Stale conditional request | 304 | Never use another identity's entry |
| Cache stale | Conditional GET | 503 | Serve stale only if contract permits |
| Cache stale | Conditional GET | 401/403 | Never bypass authorization via cache |
| Body v7 | Conditional GET | 404/410 | Invalidate/negative-cache per policy |
| Body v7 | Conditional GET | 429 | Retry-After and budget; separate stale policy |
| Cache fresh | No network needed | — | Serve if policy permits |
| Cache lacks body | Normal GET | Unexpected 304 | Protocol failure / unconditioned recovery |
| Cached partial file | If-None-Match | 304 | Never declare partial file complete |
| Stale GET | Conditional GET | 302 | Redirect/origin policy; do not treat as 304 |

## 13. JDK HttpClient: example storing JSON and handling 304

This example is a **simplified business cache** for **one service account** calling a fixed origin with small JSON payloads (64 KiB). It always revalidates, omits RFC Age/freshness calculations, does not serve multiple tenants, and skips general `Vary`. It uses `synchronized` to illustrate avoiding single-instance races; production code should use **per-key single-flight**.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public final class ConditionalCatalogClient {
    private static final int MAX_BYTES = 64 * 1024;

    private record Entry(
            String json, String etag, String lastModified) {}

    private final HttpClient http;
    private final Map<String, Entry> cache = new HashMap<>();

    public ConditionalCatalogClient(HttpClient http) {
        this.http = http;
    }

    public synchronized String get(String region)
            throws IOException, InterruptedException {

        if (region == null || !region.matches("[a-z]{2}")) {
            throw new IllegalArgumentException("Invalid region");
        }

        Entry stored = cache.get(region);
        URI target = URI.create(
                "https://catalog.partner.example/v1/catalog?region="
                        + region);

        HttpRequest.Builder request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .GET();

        if (stored != null && stored.etag() != null) {
            request.header("If-None-Match", stored.etag());
        } else if (stored != null && stored.lastModified() != null) {
            request.header("If-Modified-Since",
                    stored.lastModified());
        }

        HttpResponse<InputStream> response = http.send(
                request.build(),
                HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream stream = response.body()) {
            int code = response.statusCode();

            if (code == 304) {
                if (stored == null) {
                    throw new IOException(
                            "304 without stored JSON body");
                }

                String tag = response.headers()
                        .firstValue("ETag").orElse(null);

                // Conservative policy: reject mismatched tag.
                if (tag != null &&
                        !tag.equals(stored.etag())) {
                    cache.remove(region);
                    throw new IOException(
                            "Unexpected 304 validator");
                }

                String cc = response.headers()
                        .firstValue("Cache-Control")
                        .orElse("")
                        .toLowerCase(Locale.ROOT);
                if (cc.contains("no-store")) {
                    cache.remove(region);
                    throw new IOException(
                            "Cache reuse not permitted");
                }

                // Body reuse only; RFC metadata freshening omitted;
                // production must use a compliant cache layer.
                return stored.json();
            }

            if (code != 200) {
                throw new IOException(
                        "Unexpected HTTP status " + code);
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(coding)) {
                throw new IOException(
                        "Unexpected content coding");
            }

            byte[] data = stream.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IOException("Response is too large");
            }

            String json = new String(
                    data, StandardCharsets.UTF_8);

            String cc = response.headers()
                    .firstValue("Cache-Control")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            String vary = response.headers()
                    .firstValue("Vary").orElse("");

            // Only supports absent Vary or fixed Accept.
            boolean simpleVary =
                    vary.isEmpty() ||
                    vary.equalsIgnoreCase("Accept");

            if (!cc.contains("no-store") && simpleVary) {
                cache.put(region, new Entry(
                        json,
                        response.headers().firstValue("ETag")
                                .orElse(null),
                        response.headers()
                                .firstValue("Last-Modified")
                                .orElse(null)));
            } else {
                cache.remove(region);
            }
            return json;
        }
    }
}
~~~

Creating a shared transport:

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

ConditionalCatalogClient catalog =
        new ConditionalCatalogClient(transport);
~~~

### 13.1. Limitations to note before productionizing

1. Lacks Date/Age/freshness calculations; the 304 branch only demonstrates **body reuse**.
2. Supports only a single trusted principal, fixed request headers, and fixed Accept; never reuse across tenants.
3. `Vary` is narrowly restricted. If the response varies by other headers, it refuses to store.
4. Comparing ETags via strict string equality is stricter than `If-None-Match` weak comparison; may miss valid hits without ever picking wrong content.
5. Lacks per-key single-flight, distributed eviction, or CAS.
6. Skips JSON schema, expected digest, Content-Type, and business identity checks.
7. Respects `no-store`. If the cache loses its body between reads, recovery per section 11 is required.
8. `readNBytes` caps small JSON payloads; large binaries/files require a streaming temp-file pipeline.
9. Must manage full deadlines, connection lifecycles, auth/redirect/error policies, and metrics.
10. Do not treat this illustrative class as a complete RFC 9111 implementation.

**Key takeaway:** status 304 returns `stored.json()`; never overwrite the cache with an empty response body.

## 14. Production cache design: body, validator, and storage version move together

A real cache entry may look like:

~~~java
record CacheKey(
        String upstream,
        String tenantId,
        String authorizationVersion,
        String method,
        String rawPathAndQuery,
        String language,
        String contentCoding) {}

record CachedRepresentation(
        byte[] rawBody,
        String etag,
        String lastModified,
        String contentType,
        Map<String, String> cacheMetadata,
        long storageVersion,
        String sha256Hex) {}
~~~

`CacheKey` must pull tenant/principal from the **authenticated context**, never accepting raw `tenantId` claimed by callers. A `byte[]` inside a record remains mutable; production code needs defensive copies or immutable blob handles.

### 14.1. Atomic publication of body and metadata

If v7 ETag metadata gets saved while the body file fails to write, the client can send conditional GETs and get 304 with zero data to serve. For file/object stores, commit body + metadata + version as an atomic logical unit: temp files, manifests, or transactions.

### 14.2. When multiple requests hit stale simultaneously

Use **per-cache-key single-flight** so 100 callers do not fire 100 conditional GETs and blow upstream quotas. Each caller's deadline must still be honored; cancelling one caller must not abort shared revalidation needed by remaining callers.

### 14.3. Late 304 arriving after a newer 200

Suppose A sends `If-None-Match` v7; B receives 200 v8 and commits first; then A receives 304 for v7. If A updates v8's freshness metadata using v7's response, the cache corrupts. Cache commits require compare-and-swap on `storageVersion`/ETag or re-checking the candidate before updating.

## 15. Spring RestClient: branching 304 inside exchange()

Spring `RestClient.exchange((request, response) -> ...)` lets you inspect status and headers before deciding to serve a stored representation. **Status handlers configured on `retrieve()` do not run inside `exchange()`**, because the callback handles the HTTP response directly.

Example method in a gateway holding a `RestClient` bound to a trusted base URL and a snapshot of that resource:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CachedJson(String json, String etag) {}

String fetchWithRestClient(
        RestClient client,
        String resourceId,
        CachedJson snapshot) {

    if (resourceId == null ||
            !resourceId.matches("[A-Za-z0-9_-]{1,48}")) {
        throw new IllegalArgumentException("Invalid ID");
    }

    return client.get()
            .uri("/v1/config/{id}", resourceId)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> {
                if (snapshot != null && snapshot.etag() != null) {
                    h.setIfNoneMatch(snapshot.etag());
                }
            })
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();

                if (status == 304) {
                    if (snapshot == null) {
                        throw new IOException(
                                "304 without matching cached body");
                    }
                    // Before reusing in production:
                    // verify validator + Vary + storage version.
                    return snapshot.json();
                }

                if (status == 200) {
                    byte[] data = response.getBody()
                            .readNBytes(64 * 1024 + 1);
                    if (data.length > 64 * 1024) {
                        throw new IOException(
                                "Response too large");
                    }
                    return new String(
                            data, StandardCharsets.UTF_8);
                }

                throw new IOException(
                        "Unexpected HTTP status " + status);
            });
}
~~~

`CachedJson` is an application record. The snippet highlights the **branching point**, omitting cache updates after 200 or metadata freshening on 304; the caller/store owner must perform those steps with transaction/version checks.

### 15.1. Using retrieve().toEntity(...)

If using:

~~~java
ResponseEntity<String> entity = client.get()
        .uri("/v1/config/{id}", resourceId)
        .headers(h -> {
            if (etag != null) h.setIfNoneMatch(etag);
        })
        .retrieve()
        .toEntity(String.class);
~~~

Check `entity.getStatusCode().value() == 304` **before** accessing `entity.getBody()`. On 304, the body may be null/absent; never treat it as empty JSON. With `retrieve()`, 4xx/5xx statuses trigger default error handlers.

### 15.2. Response lifecycle

Inside `exchange()`, read the body inside the callback per request factory ownership; never pass `response.getBody()` out to read after the callback completes. For HTTP errors, read bounded error payloads or close/cancel per contract to avoid leaking connections.

### 15.3. Client per upstream and identity

Configure `RestClient` for one trusted upstream with dedicated TLS, redirect policies, and auth. Base URL is not a security boundary if code passes caller-supplied absolute URIs. When running a shared HTTP cache beneath RestClient, you may receive a **logical 200 body** handled by the cache rather than a raw network 304.

## 16. Spring WebClient: exchangeToMono for 304 and response body ownership

With reactive WebClient, `retrieve().bodyToMono(Dto.class)` is convenient yet lacks clarity when distinguishing 200 and 304. Use `exchangeToMono`:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record CachedJson(String json, String etag) {}

Mono<String> fetchWithWebClient(
        WebClient client,
        String resourceId,
        CachedJson snapshot) {

    if (resourceId == null ||
            !resourceId.matches("[A-Za-z0-9_-]{1,48}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid ID"));
    }

    return Mono.defer(() -> client.get()
            .uri("/v1/config/{id}", resourceId)
            .headers(headers -> {
                if (snapshot != null && snapshot.etag() != null) {
                    headers.setIfNoneMatch(snapshot.etag());
                }
            })
            .exchangeToMono(response -> {
                int status = response.statusCode().value();

                if (status == 304) {
                    if (snapshot == null) {
                        return response.releaseBody()
                                .then(Mono.error(
                                    new IllegalStateException(
                                        "No cached representation")));
                    }
                    // Verify cache key, ETag, Vary/version
                    // then freshen metadata atomically.
                    return response.releaseBody()
                            .thenReturn(snapshot.json());
                }

                if (status == 200) {
                    // Use only for small JSON with configured codec cap.
                    return response.bodyToMono(String.class);
                }

                return response.createException()
                        .flatMap(Mono::error);
            }));
}
~~~

**Key points:**

- `exchangeToMono` inspects status 304 before decoding the body.
- `response.releaseBody()` handles lifecycle on the bodyless branch; standard 304 carries no content.
- With `exchangeToMono`, Spring also releases unconsumed content upon publisher completion, though explicit handling aids code review.
- `Mono.empty()` from an empty 200 body does not equal 304; never unconditionally substitute `switchIfEmpty(Mono.just(oldBody))`.
- `bodyToMono(String.class)` fits small payloads only; configure `maxInMemorySize` and response size limits.

### 16.1. Reading snapshots at subscription time

In the snippet above, `snapshot` was passed from outside. When cache state mutates across subscriptions or retries, look up the snapshot inside `Mono.defer`:

~~~java
return Mono.defer(() -> {
    CachedJson current = cacheForAuthorizedUser.get(resourceId);
    return buildConditionalRequestAndHandle(
            resourceId, current);
});
~~~

`cacheForAuthorizedUser` and `buildConditionalRequestAndHandle` are application abstractions. Even when reading the snapshot per subscription, cache updates still require compare-and-swap or single-flight to stop stale 304s from overwriting newer metadata.

### 16.2. Cancellation

If the caller cancels while revalidation is pending, the publisher and HTTP exchange must terminate per connector contract. Never hide a `subscribe()` inside a WebClient gateway to keep running a request that could fetch data after a user logged out. When sharing single-flight work, manage ownership/cancellation so one caller cancelling does not break results for other valid callers.

## 17. Manual domain cache or transparent HTTP cache?

Two distinct operating models exist:

| Caching style | Who stores the body? | Who interprets 304? | What business code sees |
| --- | --- | --- | --- |
| Manual/domain cache | Application code | Application code | Raw 200/304 network statuses |
| Transparent HTTP cache | HTTP caching transport | Cache implementation | May receive body with logical status 200 |
| Shared reverse-proxy/CDN cache | Gateway/CDN | Intermediary cache | Depends on policy/headers |
| No cache | Nobody | Nobody | 304 cannot supply data |

### 17.1. Never mix two owners accidentally

If OkHttp/Apache already runs a caching module, application code should not manually attach `If-None-Match` and handle 304 without understanding the caching layer. Manually set request headers can alter cache strategy. Pick a clear **owner of HTTP revalidation** or design and test the two-layer protocol explicitly.

### 17.2. JDK HttpClient

JDK `java.net.http.HttpClient` does not automatically create a persistent general-purpose RFC 9111 HTTP response cache upon instantiation. It can send conditional headers and return status 304; the caller/cache library decides how to store bodies and metadata. JDK's `CookieManager` stores cookies, **not** response caches.

## 18. OkHttp Cache: network 304 can become logical 200

OkHttp provides `okhttp3.Cache` independently of `CookieJar`. Example using a dedicated disk cache for one trusted service account:

~~~java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

Cache cache = new Cache(
        new File("/var/app/private-cache/catalog"),
        32L * 1024 * 1024);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(cache)
        .followRedirects(false)
        .build();
~~~

Protect filesystem permissions, avoid sharing the cache across incompatible principals, and close resources on shutdown.

Once the caching layer stores a 200 with a body, subsequent revalidation sends a conditional GET and receives **network response 304**; the caching layer merges metadata with the stored body and returns an **effective 200 response** to business code per cache behavior. You can inspect:

~~~java
try (Response response = client.newCall(request).execute()) {
    int visibleStatus = response.code();

    Response cacheSide = response.cacheResponse();
    Response networkSide = response.networkResponse();

    // cacheSide != null: cached response participated.
    // networkSide != null: network exchange occurred.
    // A conditional hit can show:
    //   visibleStatus == 200
    //   networkSide.code() == 304
}
~~~

Never claim "upstream returned 304 yet business code never sees 304 is a bug" when the client uses a transparent HTTP cache. Inspect `cacheResponse()`, `networkResponse()`, and your exact dependency version.

### 18.1. When responses are ineligible for caching

`Cache-Control: no-store`, `Authorization` headers, or other rules can prevent caching. Never force private data into caches solely for high 304 hit rates. Cache misses receive full 200 content (when server succeeds) rather than fabricating 304.

## 19. Apache HttpClient 5 caching differs from CookieStore

Apache HC5 offers a separate `httpclient5-cache` module. A caching client can revalidate stale responses and update metadata; `BasicCookieStore` only holds cookies, not bodies or ETags.

~~~java
import org.apache.hc.client5.http.impl.cache.CachingHttpClients;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

try (CloseableHttpClient client =
             CachingHttpClients.createMemoryBound()) {
    // Execute GET with an appropriate HTTP response handler.
    // The caching layer handles storage and validation per policy.
}
~~~

### 19.1. Shared cache or private cache?

Apache `CacheConfig` provides `sharedCache`: in some versions the caching module defaults to shared, declining to store `Cache-Control: private` responses or `Authorization` requests lacking permitting conditions, unlike private browser caches. If dedicating a cache to a single logical principal, evaluate private cache config **plus** per-principal isolation rather than merely flipping `sharedCache=false` on an app-wide singleton.

### 19.2. Configurations to review

- Cache entry size, max entries, and disk/heap quotas.
- Fresh/stale rules, Date/Age, and validation.
- `Vary`, Authorization, `no-store`/`no-cache`/`private`.
- Async `stale-while-revalidate` if enabled, and ownership of background tasks.
- Cache directory / identity scope and cleanup on logout/rotation.
- Connection pool performance and response body lifecycle.

RestClient backed by an Apache caching request factory may receive logical bodies served by the caching transport rather than raw network 304s.

## 20. Cookies, Authorization, and 304 must never break isolation

A URL-only cache key is **insufficient** when content depends on the user. Example:

~~~http
GET /v1/profile HTTP/1.1
Host: portal.partner.example
Cookie: SID=session-A
If-None-Match: "user-A-v2"
~~~

If tenant B reuses tenant A's ETag/body, a 304 response can serve A's profile to B from cache—a severe security vulnerability even though the cache "worked properly" under a flawed key.

### 20.1. Isolation rules

1. Pull principal/tenant from the authentication layer; never trust arbitrary caller-input `tenantId`.
2. Every private cached representation belongs to a specific identity/scope/version.
3. On logout, role downgrade, or token scope change, invalidate entries no longer authorized.
4. When using `Cookie` sessions, never serve SID A's cached representation to SID B.
5. If an upstream shared cache/CDN sits in front, enforce `Cache-Control: private/no-store`, `Vary`, and shared-cache rules.
6. Never use raw bearer tokens/cookies as metric labels; if credentials must participate in keying, protect secrets and lifecycles carefully.
7. A `304` **does not prove** the caller still holds authorization if an upstream cache/auth layer is flawed; enforce application-side access control before returning cached bodies.

### 20.2. Cache keys and Vary do not replace authorization

Vary indicates which request headers govern representation selection. It **does not replace** permission checks. A server might omit `Vary: Cookie`; the client must still isolate private data per security contract.

## 21. Retries, 5xx, timeouts, and stale data

During revalidation, the network may yield:

- `304`: use stored body if valid.
- `200`: update content.
- `5xx`: upstream failed to complete the request.
- `429`: quota/rate limit.
- DNS/TCP/TLS/timeout: no valid HTTP response received.
- Cancel: caller no longer needs the result.

Stale fallback can help slowly changing data like public catalogs, yet is dangerous for balances, authorization, quotas, policies, and security configs.

| Data type | Stale on error? | Notes |
| --- | --- | --- |
| Public product catalog | Possible, age-capped | Clearly surface last-validated time |
| Public static documentation | Possible per cache policy | Verify content identity |
| Hourly pricing schedules | Depends on SLA/contract | May quote wrong prices if stale |
| Private profile | Only if authorization and policy allow | Protect identity, `no-store` |
| Account balance | Usually no | Causes wrong decisions |
| Permissions/security feature flags | Usually no | Never use stale data to bypass auth |
| Tokens/secrets/revocation lists | No by default | Requires strict freshness |

### 21.1. Never retry 304 endlessly when cached body is missing

If the cache entry vanished, one budgeted unconditional GET makes sense rather than looping conditional requests forever. If a new 200 fails to arrive before the deadline, return failure—never fake empty data.

### 21.2. Total deadline

The logical deadline spans: cache lookup, DNS/connect, GET, response body (on 200), validation, storage commit, and backoff/retries. Never set per-attempt timeouts that allow one logical operation to run indefinitely across retries.

### 21.3. Cancellation and background revalidation

When using background `stale-while-revalidate`, assign clear task ownership, deduplication, concurrency limits, budgets, and cancellation. Never let a WebClient subscription retain a logged-out user's credentials/session simply because a background refresh kept running without scope checks.

## 22. Do not confuse 304 with HEAD, 206, or 412

### 22.1. Conditional HEAD can return 304

`If-None-Match` or `If-Modified-Since` also apply to HEAD under HTTP semantics. HEAD can inspect metadata before committing to a download. However:

- Normal HEAD carries no body, even on status 200.
- HEAD 200 contains no payload to replace a missing GET cache entry.
- 304 on a conditional HEAD is not an empty body to save.
- HTTP caches have rules for freshening GET responses via HEAD (§4.3.5 RFC 9111); never write "HEAD 200 => GET body empty."

If a file was lost, retrieving the full representation requires an actual GET, not just HEAD.

### 22.2. If-Match differs from If-None-Match

| Header | Goal | Typical statuses |
| --- | --- | --- |
| `If-None-Match` on GET | Reuse representation when unchanged | 304 or 200 |
| `If-Modified-Since` on GET | Time-based modification revalidation | 304 or 200 |
| `If-Match` on PUT/PATCH/DELETE | Prevent lost updates via matching strong precondition | 412 on mismatch |
| `If-Unmodified-Since` | Time-based write/delete precondition | 412 on failure |
| `If-Range` with Range | Resume/partial data if validator matches | 206 or 200 |
| `Range` | Request a slice of a representation | 206 if accepted |

Never mistake a write `412 Precondition Failed` for another flavor of `304 Not Modified`. 304 confirms retrieval revalidation; 412 reports a failed method precondition requiring conflict resolution.

### 22.3. Partial files and Content-Range

If you downloaded 20 MiB of an 80 MiB file, a 304 to `If-None-Match` **does not prove the missing 60 MiB sit in your cache**. Resumption requires `Range` requests, strong validators, checking 206/Content-Range/actual byte counts, and verifying the whole file before publishing. Never append a 200 body onto a partial file if the server ignored `Range`.

## 23. Storage consistency: body, metadata, and version must commit together

Caches may live in RAM, disk, databases, Redis, or object stores. Upon receiving 304, preserve **entry identity** consistently:

~~~text
CacheKey (origin + path/query + Vary + principal)
    |
    +-- blob/ref + checksum/size
    +-- ETag / Last-Modified
    +-- Date / Age / Cache-Control / Expires
    +-- Vary request selectors
    +-- storageVersion / validatedAt / access policy
~~~

### 23.1. Transaction update workflow

1. Look up snapshot; verify cache key, principal, and presence of content.
2. Send conditional request using **that snapshot's** validator.
3. Receive 304 and verify validator/variant per RFC/policy.
4. Construct updated metadata from 304 without altering blob contents.
5. Commit metadata via compare-and-swap on `storageVersion`.
6. If CAS fails, read the newer entry; never overwrite a newer representation with stale metadata.
7. If the blob is missing or fails checksum, invalidate the entry and run a budgeted unconditional GET.

### 23.2. The ABA problem

Entry v7 could be deleted and a brand-new entry stored also bearing ETag v7, yet belonging to a different principal/schema. Comparing ETag alone **is insufficient** to prove identity; require matching cache keys and monotonic `storageVersion` or content-addressed object IDs.

### 23.3. Disk caches

Use temp staging + atomic metadata manifests or transactions to prevent:

- Body updated while metadata retains the old ETag.
- Metadata freshened while the blob file was cleaned up.
- Two workers overwriting the same file path.
- A late 304 updating metadata on a newer body.
- Cache corruption serving wrong bytes when 304 lacks checksums.

### 23.4. Eviction and quotas

Entries need bounded size/TTL/quotas. An in-flight revalidation request may hold a blob reference; if eviction removes the blob mid-flight, detect and recover/fail cleanly. Never retain every historical version forever just to prevent misses; unbounded storage growth is also an operational failure.

## 24. Unit tests for the 304 branch: verify rules before the network

Extract body selection into a **pure** testable function before wiring real transports and storage.

~~~java
import java.util.Objects;

record StoredBody(String json, String etag) {}

final class CacheResultSelector {
    static String chooseBody(
            int status,
            String networkBody,
            String networkEtag,
            StoredBody stored) {

        if (status == 200) {
            if (networkBody == null) {
                throw new IllegalStateException(
                        "200 missing expected representation");
            }
            return networkBody;
        }

        if (status == 304) {
            if (stored == null || stored.json() == null) {
                throw new IllegalStateException(
                        "304 but no stored body");
            }
            if (networkEtag != null &&
                    !Objects.equals(
                            networkEtag, stored.etag())) {
                throw new IllegalStateException(
                        "304 validator mismatch");
            }
            return stored.json();
        }

        throw new IllegalStateException(
                "Unexpected status " + status);
    }
}
~~~

This is a **conservative verification policy** for a JSON demo, omitting weak ETag matching, Vary, cache metadata, and full HTTP semantics. Its sole goal is testing body selection.

### 24.1. JUnit 5: never overwrite with empty

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CacheResultSelectorTest {

    @Test
    void notModifiedReusesStoredBody() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        String result = CacheResultSelector.chooseBody(
                304, "", "\"v7\"", saved);

        assertEquals("{\"version\":7}", result);
    }

    @Test
    void new200ReplacesOldBody() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        String result = CacheResultSelector.chooseBody(
                200, "{\"version\":8}", "\"v8\"", saved);

        assertEquals("{\"version\":8}", result);
    }

    @Test
    void noBodyOn304MustNotLookLikeSuccess() {
        assertThrows(IllegalStateException.class, () ->
                CacheResultSelector.chooseBody(
                        304, "", "\"v7\"", null));
    }

    @Test
    void mismatchedValidatorIsRejected() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        assertThrows(IllegalStateException.class, () ->
                CacheResultSelector.chooseBody(
                        304, "", "\"v8\"", saved));
    }
}
~~~

This unit test does not verify whether a caching proxy turns a raw `304` network response into a logical 200; that belongs to transport integration tests.

## 25. HTTP integration test matrix

Use a local HTTP test server such as MockWebServer, WireMock, or `com.sun.net.httpserver.HttpServer`; never hit production providers to trigger synthetic errors.

| Group | Scenario | What to assert |
| --- | --- | --- |
| First fetch | 200 + body v7 + ETag | Store body and validator |
| Revalidate | If-None-Match v7 -> 304 | Serve body v7; body not overwritten by empty |
| Updated | If-None-Match v7 -> 200 v8 | Replace body/validator with v8 |
| Legacy | Last-Modified + If-Modified-Since | 304 handled cleanly when no ETag |
| Both headers | If-None-Match + If-Modified-Since | Precedence per RFC 9110 |
| Weak tag | W/"v7" on GET | Weak validation permitted |
| Strong mismatch | 304 carrying mismatched validator | Wrong entry not updated |
| Eviction | Body deleted between request and 304 | One unconditional GET or failure |
| No conditional | Unexpected 304 | Never return empty body |
| Missing header | 304 missing some metadata | Decide per validator selection rules |
| Vary | Accept-Language vi/en | Never reuse across languages |
| Vary star | Vary: * | Never select stored response as normal variant |
| Auth | User A/B same URL | Never serve A's body to B |
| Authorization changes | Role/token scope updated | Private entry invalidated |
| No-store | 200/no-store or 304 switching to no-store | Not stored/served against policy |
| No-cache | Stored entry must revalidate | Never served stale arbitrarily |
| Age | Varying Date/Age/max-age | Freshness not naively reset |
| 404/410 | Resource removed | Never fake a cache hit |
| 401/403 | Invalid session | Never use cache to bypass auth |
| 429/503 | Revalidation failure | Retry/stale per policy |
| Timeout | No response or truncated body | Old cache entry not corrupted to empty |
| Redirect | 302 to another host | Origin policy; no credential leaks |
| HEAD | Conditional HEAD 304 | Stored GET body preserved |
| Range | Partial file and 304 | Partial not treated as complete |
| Concurrency | A's 304 v7 arrives after B's 200 v8 | v7 metadata never overwrites v8 |
| Corruption | Blob size/checksum mismatch | Reject, repair/re-fetch |
| Cache eviction | Only ETag metadata remains | 304 never treated as success |
| Transparent cache | OkHttp cache 200 + network 304 | Old data and layer-appropriate status |
| Logging | HTTP diagnostics | Never logs tokens/cookies/raw private bodies |

### 25.1. Golden HTTP conversation

A test fixture can specify:

~~~yaml
name: catalog-revalidation
initialResponse:
  status: 200
  etag: '"catalog-v7"'
  cacheControl: 'private, max-age=0'
  body: '{"version":7}'
nextRequest:
  method: GET
  ifNoneMatch: '"catalog-v7"'
validationResponse:
  status: 304
  etag: '"catalog-v7"'
  body: ''
expected:
  logicalBody: '{"version":7}'
  logicalResult: CACHE_REVALIDATED_304
~~~

Golden fixtures alone do not prove full RFC cache behavior; add Vary, Date/Age, and tenant-isolation tests using real transports.

## 26. Testing real connectors rather than only mocking services

### 26.1. Spring RestClient

With `MockRestServiceServer`, you can assert conditional headers are attached, 200/304 branches work, and old bodies are preserved. Yet RestClient-level mocks can skip redirect/cookie/cache behaviors of the underlying JDK/Apache transport; run local real-server tests for those.

### 26.2. WebClient

Use a fake `ExchangeFunction` for unit tests with `ClientResponse` 200/304 and Reactor `StepVerifier` to verify:

- 304 publisher emits the exact cached DTO/body.
- Missing cached entry emits an error, never empty success.
- 200 body updates store under the exact scope.
- Requests cancelled before validation completes never commit invalid metadata.
- Fresh subscriptions pull fresh snapshots/ETags via `Mono.defer`.
- Cache key/tenant are validated before serving stored bodies.

### 26.3. OkHttp and Apache caching

Use a local test server serving 200 + validator then 304. Observe HTTP network requests and logical application responses **separately**. With OkHttp, responses expose `cacheResponse()` and `networkResponse()`; verify both body and cache metadata. With Apache HC5, check private/shared cache config and Authorization/no-store.

### 26.4. Barrier-based concurrency test

Have a fake server delay 304 v7. Meanwhile, another request returns 200 v8 and commits. Release the 304 v7 response and assert storage still holds v8's body and v8's metadata. Code doing `cache.put(key, old.withNewExpiry())` without CAS will fail this test.

## 27. Security: personalized caches and session cookies

### 27.1. Never send validators to the wrong upstream

`If-None-Match` can leak information about previously seen content (tracking/fingerprinting) if sent to an unintended origin. Validate origin/scheme/port before attaching validators. Only use stored metadata belonging to that exact upstream, version, and principal.

### 27.2. Cookies and Authorization

If the server uses `Cookie: SESSION=...` or `Authorization: Bearer ...` to personalize responses, cache keys/permissions must bind to the right identity. Although RFC 9111 restricts shared caches for requests containing `Authorization`, custom domain caches **receive no automatic protection** if built on a Map keyed by URL.

### 27.3. Logout or privilege downgrade

When a user logs out, their session is revoked, or roles change, never keep serving old cached profiles simply because `max-age` hasn't expired. Application policy may require immediate invalidation of all private entries by principal/version to ensure unauthorized data is never served.

### 27.4. Redirects/SSRF

A `302` during revalidation is not `304`. If following redirects manually, re-validate scheme/host/port/IP and auth headers. Never let arbitrary input URLs trigger DNS rebinding or leak conditional headers, cookies, or bearer tokens to out-of-scope origins.

### 27.5. Never store credentials in public logs/cache keys

Cache keys may require auth scope yet must never log raw Cookies or Bearer tokens. Use authenticated internal principal IDs and authorized scope versions alongside storage ACLs and encryption when cached bodies are sensitive.

## 28. Observability: distinguishing network 304 from logical cache hits

Structured event:

~~~json
{
  "dependency": "catalog-partner",
  "operation": "getCatalog",
  "routeTemplate": "/v1/catalog",
  "cacheOutcome": "CACHE_REVALIDATED_304",
  "networkHttpStatus": 304,
  "logicalBodySource": "STORED_RESPONSE",
  "bytesDownloaded": 0,
  "cacheMetadataUpdated": true,
  "elapsedMillis": 74,
  "attemptCount": 1
}
~~~

### 28.1. Recommended metrics

| Metric | Meaning |
| --- | --- |
| `http_cache_lookup_total` | Hit/miss by dependency and scope class |
| `http_cache_revalidation_total` | 304, replaced-200, errors |
| `http_cache_stored_body_bytes` | Disk/heap capacity |
| `http_cache_eviction_total` | Evictions by reason/size |
| `http_cache_missing_on_304_total` | Indicator of races or store corruption |
| `http_cache_validator_mismatch_total` | Protocol/implementation drift |
| `http_cache_stale_served_total` | Policy-governed stale serves |
| `http_cache_revalidation_duration_seconds` | Network validation latency |
| `http_cache_bytes_saved_total` | Estimated bandwidth saved |
| `http_cache_cas_conflicts_total` | Concurrent updates dropped due to version change |

Never put raw URL queries containing PII, random ETag values, session cookies, user IDs, or high-cardinality tenant IDs into metric labels.

### 28.2. Never confuse high 304 rates with correctness

A system can show a high hit rate while serving wrong data across two tenants. Measure validator mismatches, auth denials, cross-talk tests, corruption, and freshness policy compliance too. 304 is only an optimization once correctness holds.

### 28.3. Tracing

A single logical span can encompass cache lookup, revalidation exchange, and metadata commit. With transparent caching, the network span may observe 304 while the business span observes 200. Separate `network.status` from `logical.result` so no one mistakenly assumes the origin sent a fresh body.

## 29. Synthesis exercise: caching catalogs by language and tenant

A gateway calls the Catalog API:

- `GET /v1/catalog?region=vn` with `Accept-Language: vi/en`.
- Each tenant has distinct visibility determined by bearer token/scope.
- Server emits `ETag` and `Cache-Control: private, max-age=120`.
- Over time, revalidation may return 304 or 200.
- Cache resides on disk/Redis with eviction across multiple gateway replicas.
- Network occasionally returns timeouts/429/503.
- Users may log out, switch scopes, or lose permissions.

Implementation requirements:

1. Define `CacheKey` containing region, language, authenticated tenant, scope version, and upstream origin.
2. Define `CachedRepresentation` containing body bytes, ETag, Last-Modified, Date/Age/Cache-Control/Vary, and `storageVersion`.
3. On miss, run unconditional GET then store body+metadata atomically if cache policy permits.
4. While fresh, serve from cache without hitting the network per cache policy.
5. When stale, prefer `If-None-Match`, falling back to `If-Modified-Since`.
6. On 304: validate candidate/validator, keep body intact, freshen metadata per RFC.
7. On new 200: verify content/body, replace using versioning logic.
8. On 304 with lost blob: invalidate and run one unconditional GET within deadline.
9. Test two languages and two tenants sharing the exact raw URL without mixing data.
10. Test late 304 v7 after 200 v8, proving CAS prevents overwrites.
11. Test 401/403 and logout never bypass permissions using cached private data.
12. Test 429/503 with explicit stale policies, avoiding infinite fallbacks.
13. Test transparent OkHttp Cache or Apache caching if chosen, without mixing manual validators.
14. Collect outcome, latency, bytes saved, mismatch, and cleanup metrics.
15. Create runbooks for cache corruption, validator drift, failover, and invalidation.

**Success criteria:** 304 always reuses the **exact** stored body and metadata, never overwrites with empty, never leaks across tenants, never bypasses authorization, and resolves concurrent updates/races deterministically.

## 30. Common mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Treating 304 like 200 with a new body | Overwrites cache with empty data | Reuse existing representation |
| Treating every 3xx as a redirect | Mishandles 304 | Branch 304 separately |
| Deserializing JSON directly from 304 | Parser error/empty DTO | Fetch stored body |
| Returning null on 304 | Data vanishes in business layer | Typed cache result |
| URI-only cache key | Leaks data across tenants/languages | Key + Vary + principal/scope |
| Treating ETag as SHA-256 | Misinterprets validators | Treat as opaque |
| Sending If-Modified-Since instead of ETag when ETag exists | Suboptimal revalidation | Prioritize `If-None-Match` |
| Resetting full max-age after 304 | Age/Date freshness breaks | RFC 9111 age calculation |
| Storing `no-store` entries | Violates cache policy | Reject/evict |
| Using 304 despite evicted body | Unable to build content | Unconditional GET or fail |
| 304 v7 updating v8 entry | Stale metadata race | CAS/`storageVersion` |
| Skipping ETag check on 304 | Can pick wrong entry | Validator selection rules |
| 304 marking partial file "complete" | Corrupt file | Separate Range/206/integrity checks |
| Serving stale after 401/403 | Bypasses access control | Invalidate/deny per policy |
| Confusing caches with cookies | Sessions and cached bodies cross scopes | Separate stores/ownership |
| Mixing transparent cache with untested manual conditional logic | Layers misinterpret statuses | Single owner for revalidation |
| Logging full cached bodies/ETags/tokens | Information disclosure | Redacted metadata |
| No quota on cached files | Disk exhaustion/OOM | Size/TTL/eviction |
| Retrying conditional GET forever on empty cache | 304 loop | Budgeted unconditional recovery |
| Enabling auto-redirects to arbitrary hosts | SSRF and credential leaks | Fixed origin/redirect policy |

## 31. Production checklist

1. Is the data eligible for caching or is `no-store` mandatory?
2. If caching, is the owner a domain service or a transparent HTTP cache?
3. Does the cache key include method, origin, path/query, Vary selectors, and principal/scope?
4. Are private Cookie/Authorization payloads isolated in cache and upon serving?
5. Are fresh hits, revalidated 304s, replaced 200s, and misses tracked distinctly?
6. Is `If-None-Match` used when ETag exists, with `If-Modified-Since` as appropriate fallback?
7. Are strong/weak ETags respected without fabricating tags from bodies?
8. Is status 304 handled as bodyless and non-redirecting?
9. On 304, is the exact matching stored representation verified before reuse?
10. Is 304 metadata merged per RFC 9111 without arbitrarily resetting age?
11. Are `Vary`/`Cache-Control`/`Date`/`Age`/`Expires`/`no-store` handled accurately?
12. If the body was evicted/corrupted, is there one unconditional recovery or explicit failure?
13. Are body + metadata + `storageVersion` committed atomically?
14. Is CAS/single-flight in place for concurrent revalidation?
15. Can a late older 304 overwrite a newer 200?
16. Do login/logout/scope changes invalidate private entries?
17. Are HTTP 401/403 responses ever masked by cached stale fallbacks?
18. Does `stale-if-error` have explicit age bounds, permissions, and contract?
19. Do timeouts/retries/cancellations obey an overall deadline?
20. Do 301/302/307/308 follow redirect/origin policies separate from 304?
21. For large blobs, are streaming, byte caps, checksums, and atomic temp publication implemented?
22. Are OkHttp Cache/Apache caching configured accurately for private vs. shared mode?
23. Do logs/traces/metrics distinguish network 304 from logical 200?
24. Are there tests for 200->304->200, Vary, tenants, eviction, CAS races, and 401/503?
25. Are there runbooks for cache corruption, mismatched validators, and logout invalidation?

## 32. Official standards and API documentation

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, ETag, Last-Modified, 304, 412, Range.
- [RFC 9110 §15.4.5 — 304 Not Modified](https://www.rfc-editor.org/rfc/rfc9110#section-15.4.5): bodyless 304, required headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, Vary, Age, freshness, validation.
- [RFC 9111 §4.3.4 — Freshening Stored Responses](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.4): selecting entries and updating metadata after 304.
- [RFC 9111 §4.3.5 — Freshening via HEAD](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.5): HEAD metadata.
- [RFC 5861 — HTTP Cache-Control Extensions](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate`, `stale-if-error`.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): requests/responses, redirects, and lifecycle.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream` and response bodies.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient.exchange`, status handling, headers.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): `exchangeToMono` and response lifecycles.
- [OkHttp — Caching](https://square.github.io/okhttp/features/caching/): HTTP Cache, conditional requests, `cacheResponse`/`networkResponse`.
- [OkHttp — Cache class](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cache/): cache storage/lifecycle per version.
- [Apache HttpClient 5 — CachingHttpClients](https://hc.apache.org/components/httpcomponents-client-5.1.x/5.1.4/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClients.html): HTTP caching client.
- [Apache HC5 — CacheConfig](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CacheConfig.html): shared/private and revalidation policies.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session cookies, authentication scope, logout.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): preventing cached private data from bypassing access control.

When implementing with libraries, check exact JDK, Spring, OkHttp/Apache, and HTTP proxy versions before assuming default behavior. Illustrative snippets in this lesson **do not replace a fully RFC-compliant HTTP cache implementation**.

## 33. Key takeaways

1. **304 Not Modified carries no new response body.** You must reuse the exact previously stored representation.
2. **200 differs from 304:** 200 can replace the body; 304 only revalidates and freshens metadata.
3. **`If-None-Match` prioritizes ETag**, falling back to `If-Modified-Since` with `Last-Modified` when appropriate.
4. **ETag is an opaque validator**, with strong/weak semantics; never assume it is SHA-256.
5. **Cache keys must include URI, Vary, principal/tenant, and auth scope**; never cache solely by path.
6. **304 can update Date/Age/Cache-Control/ETag/Vary**, never arbitrarily resetting max-age from local time.
7. **Missing body on 304 is an error/inconsistency**, requiring a budgeted unconditional GET or failure.
8. **Metadata and body must commit atomically**, preventing late 304s from overwriting newer 200s via CAS/single-flight.
9. **`no-store`/`private`/`no-cache`/`stale-if-error` each have distinct meanings**; never force everything into cache for hit rates.
10. **JDK HttpClient does not store response caches automatically**; Spring RestClient/WebClient handle statuses when apps manage manual caches.
11. **OkHttp/Apache transparent caches can turn network 304 into different logical bodies/statuses**, so designate one responsible layer.
12. **304 is not a redirect, 204, or 412**, nor does it prove a partial file is complete.
13. **Retries, timeouts, HTTP errors, and stale fallbacks must honor the contract**, never serving stale cache to bypass 401/403.
14. **Test both response selection and real network flows**, especially 200->304->200, Vary, tenant isolation, eviction, and races.
15. **Measure cache correctness before optimizing hit rates**: a hit serving the wrong identity is far worse than a 200 costing extra bandwidth.

A reliable HTTP client does more than send `If-None-Match` and receive `304`. It must **keep the right body paired with its validator and security scope, reuse only verified data, update metadata per HTTP caching rules, and cleanly handle missing caches, concurrent requests, and network failures**. Once verified with tests, `304 Not Modified` becomes a safe bandwidth optimization rather than a source of lost data or cross-session leaks.
