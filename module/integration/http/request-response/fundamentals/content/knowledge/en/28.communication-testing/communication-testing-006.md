# Testing Caching, Vary, and Conditional Requests

When a client calls `GET /articles/42`, the data does not necessarily come directly from the origin server. A browser, proxy, or CDN might return a stored representation, send a revalidation request using `If-None-Match`, or select a different stored copy depending on `Accept-Language` and `Accept-Encoding`. Simply verifying that the final result is `200 OK` with valid JSON is not enough: the system could still serve stale content, the wrong language, leak data across users, or cause lost concurrent updates.

This lesson belongs to the **Communication Testing** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module's goal is to understand the complete HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and to practice reading messages, analyzing caching, redirects, content negotiation, and transport errors so that client–server communication is semantically accurate. Here, the focus is on **HTTP caching**, **`Vary`**, **validators**, and **conditional requests**.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish cache hit, cache miss, fresh, stale, and revalidation using actual request traces received at the origin.
2. Analyze `Cache-Control`, `Date`, `Age`, and `Expires`; distinguish `no-cache` from `no-store`, `private` from `public`, and `max-age` from `s-maxage`.
3. Test variant selection using `Vary: Accept-Language`, `Vary: Accept-Encoding`, `Vary: Accept`, and `Vary: *`.
4. Use `ETag`, `Last-Modified`, and conditions `If-None-Match`, `If-Modified-Since`, `If-Match`, and `If-Unmodified-Since` for their intended purposes.
5. Distinguish `200 OK`, `304 Not Modified`, `412 Precondition Failed`, and `428 Precondition Required`.
6. Write repeatable tests using fixtures, controllable clocks, `curl`, and Java `HttpClient`/JUnit 5.

## 2. Where Does Caching Sit in the Request–Response Journey?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin
    C->>K: GET /articles/42
    Note over K: No stored copy yet (miss)
    K->>O: GET /articles/42
    O-->>K: 200 + JSON + ETag + Cache-Control
    K-->>C: 200 + JSON
    C->>K: GET /articles/42
    Note over K: Stored copy is still fresh
    K-->>C: 200 + JSON (origin not called)
    Note over K: After stored copy becomes stale
    C->>K: GET /articles/42
    K->>O: GET + If-None-Match
    O-->>K: 304 Not Modified (no body)
    Note over K: Keep old body, update metadata
    K-->>C: 200 + stored JSON
~~~

The diagram depicts an intermediary proxy/cache configured to revalidate and not using exceptions that allow serving stale data. If a **client sends a conditional GET directly** to the origin, it can receive 304. If an **intermediary cache** sends the condition while the client sends only a regular GET, the cache may receive 304 from the origin yet return 200 with the stored body to the client.

| Concept | Meaning | Signal to measure |
| --- | --- | --- |
| **Cache miss** | Cache finds no suitable stored response | Origin typically receives a new request |
| **Cache hit** | Cache serves a stored response | May avoid sending a request to the origin |
| **Fresh** | Stored copy is within its freshness lifetime | Can be served without revalidation |
| **Stale** | Freshness lifetime has expired | Must obey stale-serving rules or revalidate |
| **Revalidation** | Cache verifies stored copy with the origin | Conditional request, usually with ETag or Last-Modified |
| **Cache key** | Information used to select stored copy | Method, target URI, and request fields specified by `Vary` |
| **Validator** | Version comparison metadata | `ETag` or `Last-Modified` |

**Do not conclude a cache hit just because the client received 200.** The origin may have just returned a fresh 200. Collect **origin request counts**, proxy/CDN logs, or network captures to verify. Non-standard headers like `X-Cache` can aid diagnostics if emitted by the infrastructure, though not every cache emits them.

## 3. Rules for Storing Responses and Freshness

### 3.1. Private Caches and Shared Caches

- **Private caches** serve a single user or specific client context, such as a browser cache.
- **Shared caches** can serve multiple users, such as reverse proxies or CDNs. They must respect the `private` directive, rules governing `Authorization`, and HTTP storage conditions.
- **Application caches** or Service Workers may implement additional custom logic; do not equate how they store data with how all HTTP caches behave.

GET/HEAD are the methods most commonly cached. Other methods are cached only under special conditions; do not assume POST is cached like GET. Even for GET 200, a response is stored/reused only if corresponding cache conditions are met. Conversely, some eligible responses may be cached with **heuristic freshness** even when `max-age` is absent, so "no Cache-Control" is not enough to conclude "not cached".

### 3.2. Key Directives

| Response directive | Meaning | What tests should verify |
| --- | --- | --- |
| `public` | Allows shared caches to store when other conditions are met | Usable via shared cache per contract |
| `private` | Response intended for private cache; shared cache must not store whole response | Never served across users |
| `no-store` | Caches must not store this response | Subsequent requests do not reuse forbidden entry |
| `no-cache` | **May be stored**, but must revalidate before reuse | Second request triggers revalidation |
| `max-age=60` | 60-second freshness lifetime per HTTP age calculation | Hit while fresh; stale at threshold |
| `s-maxage=120` | Freshness directive for shared caches, taking precedence over `max-age` and `Expires` at shared caches | Private/shared caches behave accordingly |
| `must-revalidate` | Once stale, must not be reused without successful revalidation | When origin is down, never serve stale illegally |
| `immutable` | While fresh, can avoid unnecessary revalidation where supported | No redundant origin calls on ordinary reloads |
| `stale-while-revalidate=30` | Permits serving stale within an appropriate window while revalidating | Bounded stale serving, followed by update |
| `stale-if-error=60` | Permits serving stale within policy limits when an error occurs | Do not serve stale beyond allowed duration |

Common point of confusion:

**`no-cache` does not mean "do not store".** The response may be stored, but it must be revalidated before reuse. **`no-store`** is the directive that forbids storing the response. **`max-age=0`** makes the response immediately stale with respect to freshness, yet it can still be stored for revalidation; it is not synonymous with `no-store`.

Requests can also carry `Cache-Control`. For example, `Cache-Control: no-cache` asks caches to revalidate before returning a stored response. `Cache-Control: no-store` on a request governs not storing the request and response of that exchange; **it does not delete previously stored entries**. Tests need an actual way to purge caches or vary cache keys, rather than assuming sending a header resets the cache.

### 3.3. Age, Date, and Expires

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=120
ETag: "article-v1"
Content-Type: application/json

{"id":42,"title":"HTTP cache"}
~~~

If a cache just received the response and transit/storage time was small, the response can remain fresh for roughly two minutes. However, the HTTP cache **current age** formula accounts for `Date`, `Age`, transmission delay, and cache residence time. Do not rely solely on `now - Date` to decide precisely whether every response is fresh.

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Age: 45
Cache-Control: public, max-age=120
Content-Type: application/json

{"id":42,"title":"HTTP cache"}
~~~

`Age: 45` indicates the cache's estimated age of the response in seconds, not server processing time or cache hit count. `Expires` is an absolute expiration timestamp, though appropriate `max-age`/`s-maxage` directives take precedence in freshness calculations. Test these boundaries with **fake clocks or controllable cache time**, avoiding tests that `sleep(61)` because they are slow and flaky.

## 4. Vary: Same URL, Multiple Representations

### 4.1. Language Example

Two requests to the same URI with different selection headers:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language
ETag: "article-v1-vi"

{"id":42,"title":"Giới thiệu HTTP"}
~~~

A request with `Accept-Language: en` may receive:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=120
Vary: Accept-Language
ETag: "article-v1-en"

{"id":42,"title":"Introduction to HTTP"}
~~~

`Vary: Accept-Language` instructs the cache to consider the request's `Accept-Language` header when selecting a stored response. Cache keys are typically modeled by method and target URI alongside the variant-selecting fields listed in `Vary`:

~~~text
GET /articles/42 + Accept-Language: vi -> Vietnamese version
GET /articles/42 + Accept-Language: en -> English version
~~~

Compliant caches may normalize certain request field values during matching where permitted. Therefore, tests should assert **the correct representation and reasonable origin hit counts**, rather than rigidly comparing raw header strings.

### 4.2. Variants to Watch

| Request field determining response | Two example forms | Typical `Vary` | Risk if wrong |
| --- | --- | --- | --- |
| `Accept-Language` | `vi` / `en` | `Vary: Accept-Language` | Returning wrong language |
| `Accept-Encoding` | `gzip` / `identity` | `Vary: Accept-Encoding` | Serving compressed bytes to an unsupported client |
| `Accept` | `application/json` / `text/html` | `Vary: Accept` | Returning wrong media type |
| Multiple fields combined | `Accept` and `Accept-Language` | `Vary: Accept, Accept-Language` | Mixing multiple variants |

`Content-Encoding: gzip` is a **content coding**, not a charset. HTTP clients may automatically decompress responses before passing the body to the application; when testing gzip/identity, inspect both `Content-Encoding` and bytes at the proper protocol layer.

`Vary: *` informs caches that matching request fields cannot confirm a stored response fits a new request. A response with `Vary: *` cannot satisfy subsequent requests via ordinary cache matching. However, `Vary` **is not the sole protection for sensitive data**: also verify `private`, `no-store`, authentication, and shared cache storage policies.

### 4.3. Vary Test Cases

1. Cache stores the `vi` copy. Client requests `en`: must receive English body and `Content-Language`, not reuse the `vi` copy.
2. Client requests `vi` a second time while `vi` is fresh: cache may serve the stored `vi` copy without an extra origin hit.
3. Cache stores gzip. Client only accepts identity: must not return misdeclared gzip bytes or un-decodable data.
4. Server actually changes body based on `Accept` yet forgets `Vary: Accept`: tests must detect the missing header and broken cache behavior.
5. Response has `Vary: *`: subsequent requests must not treat that stored entry as an ordinary cache hit.
6. Per-user responses for two users: use distinct principals to verify no body leakage, even if `Vary` is present.

## 5. Strong/Weak ETags and Last-Modified

Validators allow clients/caches to ask the origin whether a held representation still matches the current version.

| Validator | Example | Practical meaning | What to test |
| --- | --- | --- | --- |
| **Strong ETag** | `ETag: "article-v3"` | Version under strong comparison rules | Changes whenever the representation changes per strong validator requirements |
| **Weak ETag** | `ETag: W/"article-v3"` | Two representations may be semantically equivalent even if bytes differ | Distinguish weak vs strong comparison |
| **Last-Modified** | `Last-Modified: Sun, 29 Nov 2026 10:00:00 GMT` | Timestamp when resource was last modified | Resolution is typically one second; two rapid changes |

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json
ETag: "article-v3"
Last-Modified: Sun, 29 Nov 2026 10:00:00 GMT

{"id":42,"title":"Bản mới"}
~~~

**ETag is a validator for the selected representation.** If the same resource has variants by language, encoding, or media type, coordinate validators with `Vary` properly. Do not assume every representation of the same resource ID shares the same strong ETag.

- `If-None-Match` uses **weak comparison**. A strong tag and weak tag sharing the same opaque tag can match under this condition.
- `If-Match` uses **strong comparison**. `W/"v3"` does not strong-match `"v3"`, even with the same opaque tag.
- ETags are protocol values: preserve the surrounding double quotes and any `W/` prefix when sending them in conditional headers; do not strip them.
- `Last-Modified` has coarser time resolution than ETag and is subject to HTTP date rules; fixtures need clearly separated timestamps.

## 6. Conditional GET and 304 Responses

### 6.1. Revalidating with If-None-Match

First GET:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "article-v1-vi"
Content-Type: application/json

{"id":42,"title":"Giới thiệu HTTP"}
~~~

When revalidation is needed:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
If-None-Match: "article-v1-vi"

HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "article-v1-vi"

~~~

**304 has no response content** and must not send a body or trailers. The cache updates relevant metadata from 304 and continues using its stored body. If a client sends a conditional GET directly without a stored copy, the 304 response alone is insufficient to construct the resource; the client needs a valid stored copy or an unconditional GET retry.

If the representation changes to v2, a request carrying the old ETag receives an appropriate response, usually `200 OK` with the new body and new ETag:

~~~http
HTTP/1.1 200 OK
ETag: "article-v2-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language
Content-Type: application/json

{"id":42,"title":"Nội dung đã cập nhật"}
~~~

**Note on `Content-Length` on 304:** This header is permitted on a 304 answering a conditional GET **only if** it equals the content length that the corresponding 200 would have. That value does not mean 304 carries a body. Do not blindly assert `Content-Length: 0` just because the client reads 0 bytes.

### 6.2. Conditional GET with If-Modified-Since

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sun, 29 Nov 2026 10:00:00 GMT
~~~

If the selected representation's modification time is not newer than the applicable timestamp, the origin may return 304; if changed, it returns the new representation. For reliable tests, fixtures should use timestamps separated by multiple seconds rather than depending on CI clocks.

If a request contains **both** `If-None-Match` and `If-Modified-Since`, **`If-None-Match` takes precedence** and the server ignores `If-Modified-Since`. Trap test:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "old-version"
If-Modified-Since: Wed, 31 Dec 2099 00:00:00 GMT
~~~

When the current ETag is `"new-version"`, the server must not return 304 simply because the future date makes the resource appear unmodified. It must honor ETag precedence and return the new representation when appropriate.

For requests other than GET/HEAD, an unmet `If-None-Match` can yield **412 Precondition Failed**; 304 must never be used as a success code for POST/PUT updates.

## 7. Conditional Writes: If-Match and Preventing Lost Updates

Clients A and B both GET a resource at version v5:

~~~http
HTTP/1.1 200 OK
ETag: "article-v5"
Content-Type: application/json

{"id":42,"title":"Ban đầu"}
~~~

A updates first:

~~~http
PUT /articles/42 HTTP/1.1
Host: api.example.test
If-Match: "article-v5"
Content-Type: application/json

{"id":42,"title":"Bản sửa của A"}

HTTP/1.1 204 No Content
ETag: "article-v6"

~~~

B still uses the old ETag:

~~~http
PUT /articles/42 HTTP/1.1
Host: api.example.test
If-Match: "article-v5"
Content-Type: application/json

{"id":42,"title":"Bản sửa của B"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412}
~~~

When the precondition fails, the new version must not be overwritten. `412` indicates the request's precondition failed; `409 Conflict` may be used for other state conflicts. If the API **requires** clients to include a conditional header on updates, a request missing `If-Match` may receive **428 Precondition Required** per endpoint policy; HTTP does not mandate 428 for every headerless PUT.

Other conditions:

- `If-None-Match: *` is useful to **create a resource only if it does not already exist**. If a selected representation already exists, the precondition fails and state-changing requests typically receive 412.
- `If-Match: *` checks that a representation exists, but does not lock onto a specific version, so it does not replace versioned ETags in optimistic locking.
- `If-Unmodified-Since` checks the modification timestamp; if `If-Match` is present, `If-Unmodified-Since` is ignored per precedence rules.
- `If-Range` pairs with `Range` to continue fetching partial data while the validator still matches. It belongs to partial content handling, not an alternative way to produce 304.

Do not use conditional headers to bypass authorization: before evaluating applicable conditions, the server must still follow request validation flows, including authentication and access control.

## 8. Precondition Evaluation Order

For requests eligible for processing, the important order per HTTP Semantics is:

1. If `If-Match` is present, evaluate using **strong comparison**; failure typically returns 412.
2. If `If-Match` is **absent**, evaluate `If-Unmodified-Since` when applicable; failure typically returns 412.
3. If `If-None-Match` is present, evaluate using **weak comparison**; when the condition fails, GET/HEAD return 304, while other methods return 412.
4. If `If-None-Match` is **absent**, GET/HEAD may evaluate `If-Modified-Since`; if unchanged, 304.
5. `If-Range` is evaluated during `Range` processing when appropriate; it does not replace the conditions above.

Servers must not evaluate all of these headers as an arbitrary logical AND. Two test cases that quickly catch implementation bugs are (a) a stale `If-None-Match` paired with a future `If-Modified-Since` date, and (b) `If-Match: W/"v5"` when the current ETag is `"v5"`. Case (b) does not strong-match.

## 9. Fixture Design: Inspecting Both Cache and Origin

Independent components should include:

| Component | Required configuration | Evidence collected |
| --- | --- | --- |
| Version-controllable origin | `GET /articles/42` returns JSON v1/v2, stable ETag and Last-Modified | Request count, method, conditional headers, status |
| Test cache or proxy | Supports Cache-Control, Vary, revalidation | Hit/miss, cache key, origin requests, Age |
| Controllable clock | Advance t=0, t=10s, t=61s | Exact fresh/stale boundary without real waiting |
| Variant-supporting origin | vi/en, gzip/identity, JSON/HTML per contract | Body, Content-Language, Content-Encoding, Vary |
| Conditional write endpoint | PUT requiring If-Match and updating version | 204/412, no lost updates |
| Request recorder | Captures each hop with credentials scrubbed | Proves whether requests reached origin |

A standard scenario:

~~~text
T0: Empty cache
    GET -> origin 200 v1, ETag "v1", max-age=60
    Origin count = 1

T0 + 10s: GET same URI, same variant
    Cache serves fresh copy v1
    Origin count remains = 1

T0 + 61s: GET, cache stale
    Cache sends If-None-Match: "v1"
    Origin returns 304, no body
    Cache reuses v1 body, updates metadata

Then origin updates to v2; cache transitions to needing revalidation
    Cache sends If-None-Match: "v1"
    Origin returns 200 v2, ETag "v2"
    Cache replaces stored entry; client receives v2
~~~

Reset cache, version, clock, and counters before each test. When testing revalidation, keep `Accept-Language` and `Accept-Encoding` consistent; if you change them between GETs, you may end up testing `Vary` instead of validators.

## 10. Recommended Test Matrix

Default fixture: `GET /articles/42` has JSON, `ETag`, `Last-Modified`, and `Cache-Control`; body depends on `Accept-Language`. `PUT /articles/42` requires `If-Match`. The exact statuses below belong to the **fixture contract**, not defaults for every API.

| ID | Condition / action | Expected | Bug detected |
| --- | --- | --- | --- |
| CA01 | Empty cache, GET | Origin receives GET, returns 200 v1 | Not calling origin on miss |
| CA02 | Repeated GET within max-age | Origin count stays unchanged | Missing cache hit |
| CA03 | Stale, origin still v1 | Cache revalidates, origin 304, client gets v1 body | Using 304's empty body |
| CA04 | Stale, origin updated to v2 | Origin 200 v2, cache replaces body/ETag | Serving old version |
| CA05 | `Cache-Control: no-cache` | Revalidate before reuse | Confusing no-cache/no-store |
| CA06 | `Cache-Control: no-store` | Cache does not store response | Storing forbidden data |
| CA07 | `private` through shared cache | Never serve private response to another user | Data leak |
| CA08 | `s-maxage=120` and `max-age=60` | Shared cache applies s-maxage when appropriate | Wrong shared cache TTL |
| CA09 | `Expires` conflicts with `max-age` | `max-age` takes precedence | Wrong expiry selection |
| CA10 | `Age` across multiple hops | Age increases properly per implementation | Broken simple TTL math |
| CA11 | Origin down, stale + `must-revalidate` | Must not serve stale when forbidden | Freshness policy violation |
| CA12 | `stale-if-error`/`stale-while-revalidate` | Stale only served within policy window | Serving stale past expiry |
| CA13 | `vi` then `en`, Vary language | Receives both proper bodies/languages | Wrong cache key |
| CA14 | Repeated `vi` while fresh | May serve stored `vi` copy | Missed hit |
| CA15 | `gzip` then `identity` | Content coding matches each client | Serving compressed bytes wrongly |
| CA16 | JSON then HTML per `Accept` | Right media type and `Vary: Accept` | Wrong variant |
| CA17 | `Vary: *` | Never reuse stored entry via matching | Illegal cache reuse |
| CA18 | Body varies by language but lacks `Vary` | Test catches missing header / wrong hit | Undeclared cache key |
| CA19 | `If-None-Match` matches ETag | 304, no body | Returning extra body |
| CA20 | Stale `If-None-Match` | 200 v2, new ETag | Wrongly returning 304 |
| CA21 | Equivalent weak tag in If-None-Match | 304 per weak comparison | Overly strict comparison |
| CA22 | Valid `If-Modified-Since` | 304/200 per modification time | Broken date logic |
| CA23 | Old If-None-Match + future date | ETag wins, returns 200 when different | Wrong condition precedence |
| CA24 | 304 with Content-Length | Value describes corresponding 200, no body | Using 304 body length |
| CA25 | PUT with current strong If-Match | Update succeeds, ETag changes | Ignoring precondition |
| CA26 | PUT using stale If-Match | 412, no overwrite | Lost update |
| CA27 | PUT using weak If-Match | Does not strong-match, 412 per fixture | Wrongly using weak comparison |
| CA28 | PUT missing If-Match on requiring API | 428 per contract | Unconditional overwrite |
| CA29 | Create-new with If-None-Match * | Creates only if absent | Overwriting existing resource |
| CA30 | Two users through shared cache | Does not leak response with Authorization | Data leak |
| CA31 | Request with Range/If-Range | Right 206/200 per condition; no broken merges | Serving part as full body |
| CA32 | Direct client with no cache | Requests reach origin despite max-age | Mistakenly assuming client has a cache |

For each case, collect three sets of evidence: **the response the client received**, **the request the origin received**, and **the cache/fixture state**. For example, CA03 is not passed just because the client received JSON v1: the origin might have just returned a full 200 v1, whereas the test is verifying the 304 mechanism.

## 11. Practicing with curl

Assume the fixture runs at `http://localhost:8080`, providing GET and PUT for article 42. Commands follow POSIX shell; the sample ETag `"article-v1-vi"` must be **replaced with the value read from an actual GET** when used against a real project.

~~~bash
BASE=http://localhost:8080

# 1. Read GET metadata and body.
curl -sS -i "$BASE/articles/42" -H 'Accept-Language: vi'

# 2. Conditional GET: returns 304 if unchanged.
curl -sS -i "$BASE/articles/42" \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-v1-vi"'

# 3. Ask cache to revalidate.
curl -sS -i "$BASE/articles/42" \
  -H 'Accept-Language: vi' \
  -H 'Cache-Control: no-cache'

# 4. Switch language variant, inspect Content-Language and Vary.
curl -sS -i "$BASE/articles/42" -H 'Accept-Language: en'

# 5. Test precedence of ETag vs Last-Modified.
curl -sS -i "$BASE/articles/42" \
  -H 'If-None-Match: "old-version"' \
  -H 'If-Modified-Since: Wed, 31 Dec 2099 00:00:00 GMT'

# 6. PUT with current ETag (replace with actual ETag when running).
curl -sS -i -X PUT "$BASE/articles/42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "article-v1-vi"' \
  --data-binary '{"id":42,"title":"Bản mới"}'

# 7. Retry old ETag after success: expect 412.
curl -sS -i -X PUT "$BASE/articles/42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "article-v1-vi"' \
  --data-binary '{"id":42,"title":"Bản cũ"}'
~~~

Ordinary `curl` **does not persist an HTTP cache like a browser across separate command invocations**. Receiving 200 on two direct origin calls does not prove cache headers are wrong. To test hits/misses, point at a running proxy/cache, observe the origin recorder, and have a way to reset the cache.

Example against a preconfigured proxy at `http://localhost:8081`:

~~~bash
CACHE_BASE=http://localhost:8081

curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: vi'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: vi'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: en'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: en'
~~~

Expectation when the cache is empty and responses are storable: first `vi` misses, second `vi` can hit; first `en` must select or fetch the `en` copy, second `en` can hit. **Count origin requests** to prove it rather than merely comparing status codes. For compressed variants, `curl --compressed` may auto-decompress; when you need to inspect raw `gzip` bytes on the wire, use an appropriate protocol-layer capture.

## 12. Integration Tests with Java HttpClient/JUnit 5

The JDK 17+ and JUnit Jupiter 5 example below assumes:

- `GET /articles/42` returns 200, an ETag, and distinct `vi`/`en` representations with `Vary: Accept-Language`.
- Conditional GET with matching `If-None-Match` returns 304 with no body.
- `PUT /articles/42` accepts JSON and requires `If-Match`; a successful update returns 204 and changes the ETag; using an old ETag receives 412.

**Java `HttpClient` does not act as a browser cache.** The tests below only verify conditional requests and origin metadata; to verify cache hits, freshness, and Vary matching, add a caching proxy and an origin request counter as in Sections 9–11.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConditionalCacheTest {
    private static final URI ARTICLE =
            URI.create("http://localhost:8080/articles/42");
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private HttpResponse<byte[]> send(HttpRequest req) throws Exception {
        return client.send(req, HttpResponse.BodyHandlers.ofByteArray());
    }

    private static HttpRequest.Builder request(String lang) {
        return HttpRequest.newBuilder(ARTICLE)
                .timeout(Duration.ofSeconds(5))
                .header("Accept-Language", lang);
    }

    @Test
    void sameEtagReturns304WithNoBody() throws Exception {
        var get = send(request("vi").GET().build());
        assertEquals(200, get.statusCode());
        assertTrue(get.body().length > 0);
        String etag = get.headers().firstValue("ETag").orElseThrow();

        var revalidate = send(request("vi")
                .header("If-None-Match", etag).GET().build());
        assertEquals(304, revalidate.statusCode());
        assertEquals(0, revalidate.body().length);
        assertEquals(etag,
                revalidate.headers().firstValue("ETag").orElseThrow());
        revalidate.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(get.body().length, Long.parseLong(length)));
    }

    @Test
    void originAdvertisesAndServesLanguageVariants() throws Exception {
        var vi = send(request("vi").GET().build());
        var en = send(request("en").GET().build());

        assertEquals(200, vi.statusCode());
        assertEquals(200, en.statusCode());
        assertEquals("vi",
                vi.headers().firstValue("Content-Language").orElseThrow());
        assertEquals("en",
                en.headers().firstValue("Content-Language").orElseThrow());
        assertTrue(vi.headers().allValues("Vary").stream()
                .flatMap(value -> Arrays.stream(value.split(",")))
                .anyMatch(value ->
                        value.trim().equalsIgnoreCase("Accept-Language")));
        assertFalse(Arrays.equals(vi.body(), en.body()));
    }

    @Test
    void staleIfMatchDoesNotOverwriteUpdatedResource() throws Exception {
        // Use a dedicated fixture so another test does not edit article 42 concurrently.
        var first = send(request("vi").GET().build());
        assertEquals(200, first.statusCode());
        String oldEtag = first.headers().firstValue("ETag").orElseThrow();

        var updated = send(request("vi")
                .header("If-Match", oldEtag)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        "{\"id\":42,\"title\":\"Bản mới\"}",
                        StandardCharsets.UTF_8))
                .build());
        assertEquals(204, updated.statusCode());

        var stale = send(request("vi")
                .header("If-Match", oldEtag)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        "{\"id\":42,\"title\":\"Ghi đè\"}",
                        StandardCharsets.UTF_8))
                .build());
        assertEquals(412, stale.statusCode());
    }
}
~~~

When adapting to a project:

- GET/304 tests need stable resources; PUT tests must reset or provision separate resources per test.
- If `Content-Length` appears on 304, compare against the GET 200 of the **same variant**, keeping in mind the client layer may decompress responses automatically.
- `204` can carry an ETag, but must have no body and must not have `Content-Length`; include a dedicated protocol test.
- The `Vary` test here only proves the origin **advertises and serves distinct variants**, not that a shared cache actually picks the right entry. Test via a cache with an origin counter.
- Vietnamese/English fixture bodies must differ for byte comparison to be meaningful; in a real application, parse JSON and check fields per the contract.

## 13. Data Safety and Hard-to-Diagnose Bugs

### 13.1. Per-User Data

A shared cache must be careful with responses to requests carrying `Authorization`. RFC 9111 specifies default restrictions and conditions under which storage/reuse is permitted with appropriate directives; never serve user A's response to user B merely because the URL matches.

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"userId":101,"name":"Người dùng A"}
~~~

A safe fixture should have two principals A and B call `GET /me` through the same shared cache, confirming A sees only A's data and B sees only B's data. Upon logout or token expiration, the cache must never turn an old response into new access. `Vary: Authorization` or `Vary: Cookie` **does not replace** storage policies and access control.

### 13.2. Symptoms and Causes

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| Switching vi→en still shows Vietnamese | Missing Vary or wrong matching | Inspect cache key and origin recorder |
| Deployed v2, yet CDN serves v1 | Long TTL or invalidation hasn't propagated | Inspect Age, freshness, purge |
| Origin returns 304, UI goes blank | Client uses 304's empty body instead of stored copy | Inspect cache reuse |
| Has max-age, yet origin receives every request | Cache not storing, bypassed, or no-cache | Inspect response headers, policy logs |
| Has no-cache, yet browser still stores copy | Misunderstanding no-cache as no-store | Adjust cache contract appropriately |
| Origin fails, yet cache serves stale | stale-if-error policy or misconfiguration | Check stale window and must-revalidate |
| B's PUT overwrites A's | Ignoring If-Match or wrong weak comparison | Test two writers with same stale ETag |
| Right ETag, wrong language | Mixing metadata/body from different variants | Check Vary + per-variant validators |
| Two curl runs both hit origin | Standalone curl does not maintain a browser cache | Test through a proxy with a counter |

## 14. Repeatable Testing Workflow

1. **Define the contract:** endpoint, method, status, headers, validator, variants, private/shared scope.
2. **Isolate fixtures:** each test has stable versions, bodies, timestamps, and counters; reset state before/after tests.
3. **Isolate caches:** purge or initialize fresh; actively control time rather than using long sleeps.
4. **Observe both sides:** response received by client and request actually received by origin; record intermediate 304 statuses when verifying revalidation.
5. **Change one factor at a time:** time, ETag, language, encoding, or user identity.
6. **Test boundaries:** just before/after stale, weak/strong ETag, missing Vary header, origin timeout, concurrent conditional writes.
7. **Collect evidence:** hop/request counts, Age, cache keys, validators, and actual body bytes, with credentials scrubbed.
8. **Clean up:** restore data, cache, and clocks so other tests are unaffected.

## 15. Self-Check Questions

1. Does `Cache-Control: no-cache` forbid storing? **No.** It requires revalidation before reuse.
2. Can the same URL with different `Accept-Language` values produce separate stored entries? **Yes.** `Vary: Accept-Language` guides caches to select the right variant.
3. Origin returns 304 to a proxy; must a browser sending a regular GET see 304? **No.** The proxy can return 200 with the stored body.
4. Sending both a stale `If-None-Match` and a future `If-Modified-Since` date, which header takes precedence? **`If-None-Match`**.
5. Does `If-Match: W/"v5"` strong-match `ETag: "v5"`? **No.**
6. May a `304` carry `Content-Length`? **Possibly**, if equal to the content length of the corresponding 200; 304 itself carries no body.
7. A PUT sent without `If-Match` to an API requiring a precondition can return which code? **428 Precondition Required**.
8. What happens to a PUT using a stale ETag? **412 Precondition Failed** when the precondition fails; the server must not overwrite the newer version.
9. Do two `curl` runs both hitting the origin prove the cache is broken? **No.** An actual cache and origin request trace are required.
10. Is `Vary: Authorization` enough to prevent data leaks on a shared cache? **No.** Proper private/no-store policies, access control, and shared cache rules are needed.

**Standards references:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (validators, conditional requests, Vary, 304, 412); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (storage, freshness, Age, cache keys, revalidation); [RFC 6585 – Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html) (428 Precondition Required); [RFC 5861 – HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html) (stale-while-revalidate and stale-if-error).
