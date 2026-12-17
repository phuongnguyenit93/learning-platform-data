# ETag, Last-Modified, and Conditional GET

An integration service calls a partner API to sync a product catalog every 30 seconds. Normally, the JSON representation is 2 MiB yet changes only a few times a day. If the client always sends a full GET, both sides waste bandwidth, CPU, memory, and connection time. Conversely, if the client caches the response without re-checking, stale data may be used after prices or inventory availability change.

HTTP includes a built-in **conditional GET** mechanism: store a representation alongside a validator such as `ETag` or `Last-Modified`, then send `If-None-Match` or `If-Modified-Since`. If the selected copy still matches the validator, the server may return **`304 Not Modified` without a representation body**; the client keeps using the stored body while updating metadata per cache rules. If the copy changed, the server returns `200 OK` with the new representation.

This lesson belongs to the **Cookies and Caching** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, where we build reliable HTTP clients covering URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, and abnormal network testing. Our focus here is not creating a blind cache for every request: we must **ensure we cache the right resource, the right representation variant, and the right principal/account**, then use conditional GET to save bandwidth without sacrificing correctness.

> **Principle:** `304` is a signal to **reuse a stored response already matching the current request**, not empty JSON data or a success carrying a new body. If no valid stored representation can be found, the client must never fabricate content from `304`; it must fetch a full response or report a cache inconsistency.

The `*.example` hostnames, ETags, dates, and limits below are examples. Cache policies must be approved per endpoint, especially when Authorization, cookies, or tenant-specific data are involved.

## 1. The problem: saving bandwidth without mixing versions

Consider this API:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Authorization: Bearer <access-token>
```

First server response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "products-page1-v17"
Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT
Vary: Accept-Encoding

{"items":[{"sku":"SKU-1","price":129000}]}
```

The client stores the body, validator, and metadata. Once the response exceeds freshness per policy, the client checks:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
If-None-Match: "products-page1-v17"
Authorization: Bearer <access-token>
```

If the current copy is unchanged:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 11 Dec 2026 08:02:00 GMT
ETag: "products-page1-v17"
Cache-Control: private, max-age=60
Vary: Accept-Encoding
```

The client retrieves the **stored body** for that exact URL, tenant, and representation variant, and updates metadata/cache lifetime where permitted by RFC 9111. On the next check, if the server updated the catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "products-page1-v18"
Cache-Control: private, max-age=60

{"items":[{"sku":"SKU-1","price":134000}]}
```

The client replaces v17 with v18 after reading/validating the new response within limits. Never append the new body onto the old body, never pair the old ETag with new content, and never serve another tenant's data simply because the URL matches.

### Three separate questions

1. **Which copy?** Which request selected this representation: URI, query, method, `Vary`, and identity/account?
2. **Still fresh?** How long does cache policy allow using the stored copy without hitting the network?
3. **Has it changed?** When revalidating, `ETag`/`Last-Modified` validators let the server choose 304 vs. 200.

**A validator is not freshness**: a response with an ETag and `Cache-Control: no-store` must not be stored merely because it has a validator; a fresh response can be served without conditional GET when policy and semantics allow.

## 2. Representation, validator, and cache entry model

An HTTP resource is identified by a target URI; the server can generate multiple **selected representations** for that resource, for instance:

- Vietnamese or English JSON based on `Accept-Language`.
- JSON vs. CSV based on `Accept`.
- Gzip-encoded vs. identity payload based on `Accept-Encoding`.
- Different catalogs by tenant, workspace, bearer token, or session cookie.
- Paginated results by query string `?page=1&size=100`.

A reliable cache entry must store **body + metadata + representation identity**.

| Component | Example | Role |
| --- | --- | --- |
| Method + canonical target URI | `GET https://catalog.partner.example/v1/products?page=1` | Identifies the resource/request |
| Provider, environment, tenant/account, and authorization scope | `partner-catalog/prod/t-42/account-A` | Prevents mixing data across trust boundaries |
| Selection headers listed in `Vary` | `Accept-Encoding: identity` | Distinguishes representation variants |
| Validated response status and body | `200` + JSON <=2 MiB | Reusable content |
| `ETag` | `"v17"` or `W/"v17"` | Selected representation validator |
| `Last-Modified` | HTTP-date | Modification-time validator |
| `Cache-Control`, `Date`, `Age`, `Expires` | Timing/cache metadata | Computes freshness and revalidation rules |
| Content type/encoding and policy revision | `application/json`, `identity` | Avoids parsing/using wrong formats |
| Stored timestamp and size | Observed metadata | LRU/TTL/quotas; not a validator |
| Integrity/validation result | Schema/hash if contracted | Publish entry only after full read |

Logic flow:

```mermaid
flowchart TD
    A["GET requested"] --> B["Check identity/URI/Vary-aware cache key"]
    B --> C{"Usable stored representation?"}
    C -->|No| D["Unconditional GET"]
    C -->|Yes| E{"Still fresh and policy allows reuse?"}
    E -->|Yes| F["Return stored body"]
    E -->|No| G["Conditional GET using ETag or Last-Modified"]
    G --> H{"Status"}
    H -->|304| I["Update matching cache metadata; return stored body"]
    H -->|200| J["Validate body + headers; atomically replace entry"]
    H -->|Other| K["Error or explicitly permitted stale policy"]
    D --> J
```

An RFC 9111-compliant HTTP cache must check **both** request directives and response directives, Vary, Authorization, and status eligibility. The Java examples below intentionally implement **an application-level private cache for a single endpoint**, not a general-purpose full-RFC HTTP cache.

## 3. What is ETag? How do strong and weak validators differ?

`ETag` is an *entity tag* generated by the origin server to identify a **selected representation**. The value is opaque: clients must not infer its internal structure, strip quotes, or assume it is necessarily SHA-256.

```http
ETag: "product-42-rev7"
```

```http
ETag: W/"catalog-rev7"
```

- **Strong ETag** has no `W/` prefix: used when the server guarantees representations are sufficiently byte-equivalent under strong validator rules.
- **Weak ETag** has the `W/` prefix: the server asserts two representations are equivalent for purposes like cache validation, even though bytes may differ.
- **Opaque tag** inside quotes should not be parsed by the client as a timestamp, database ID, or checksum unless explicitly specified by contract.

### Strong vs. weak comparison per RFC 9110

| ETag A | ETag B | Strong comparison | Weak comparison |
| --- | --- | --- | --- |
| `"x1"` | `"x1"` | Match | Match |
| `W/"x1"` | `"x1"` | No match | Match |
| `W/"x1"` | `W/"x1"` | No match | Match |
| `"x1"` | `"x2"` | No match | No match |

**`If-None-Match` uses weak comparison**, even when the client sends a strong ETag. Hence weak ETags work cleanly for conditional GETs. Conversely, `If-Match` uses strong comparison and `If-Range` must not send weak ETags; those cases demand stricter precision.

### Identical ETags across two resources create no relationship

Two APIs can both return `ETag: "7"` for completely different resources. ETags **do not have global scope** and cannot serve as a standalone cache key. Even on the same endpoint, two tenants can receive the same validator string for different bodies.

Never do this:

```java
// Wrong: ETag is an opaque validator, not a global cache key.
Map<String, byte[]> cacheByEtag = new ConcurrentHashMap<>();
```

Select the cache key using resource URI + representation variant + security context first; ETag is solely metadata used to **revalidate that specific entry**.

### ETag and checksums are different

A provider may use a content hash as its ETag, but APIs do not guarantee this. Especially with object storage and multipart uploads, ETags may not be plain MD5 or SHA-256. If you need to verify a file/report is uncorrupted, use a contract-defined digest/signature rather than assuming ETag is an "expected checksum."

## 4. Last-Modified and If-Modified-Since: strengths and limits

`Last-Modified` holds the timestamp when the server determined the selected representation last changed, formatted as an **HTTP-date**, e.g.:

```http
Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT
```

Without an ETag, a client may send:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
If-Modified-Since: Thu, 10 Dec 2026 08:00:00 GMT
```

If the selected representation is no newer than that timestamp and preconditions apply, the server may return `304 Not Modified` instead of 200 with a body. If modified afterward, it returns 200 with the new representation.

### Drawbacks of time-based validators

1. **One-second resolution**: a representation can change twice within the same second, yet `Last-Modified` cannot express sub-second fractions -> risk of returning 304 despite different bytes if the server relies carelessly on timestamps.
2. **Clock skew**: origin, cache, or CDN clocks may drift; a future timestamp does not prove the resource is immutable.
3. **Deploys/restores**: timestamps may not increase monotonically after backup restores or backend redeployments.
4. **Multiple versions at the same second**: batch exports can regenerate files within the same second.
5. **Representation variants**: a single timestamp may fail to distinguish gzip, language, or access scopes.
6. **APIs may omit Last-Modified**: never fabricate this header from local system time and treat it as a server validator.

HTTP-dates have standardized syntax, commonly IMF-fixdate (GMT). Never compare them lexicographically like `"Thu" > "Fri"`; when parsing, use framework parsers or `DateTimeFormatter.RFC_1123_DATE_TIME` with validity checks.

### Do not assume Last-Modified is a strong validator

RFC 9110 lets `Last-Modified` act as a strong validator only under strict criteria; never assume **any timestamp** is strong enough. For ordinary catalog conditional GETs, `If-Modified-Since` is a valid bandwidth saver; for **resuming downloads via byte ranges**, you need a stronger validator, typically a strong ETag.

## 5. Conditional GET can return 200 or 304, not "304 is empty JSON"

Preferring ETag:

```http
GET /v1/products/42 HTTP/1.1
Host: catalog.partner.example
If-None-Match: "product-42-v3"
Accept: application/json
```

Outcomes:

| Situation | Response | What must the client do? |
| --- | --- | --- |
| Representation still matches validator | `304 Not Modified`, no body | Use **stored body** for exact key; update metadata |
| Representation changed | `200 OK` + new body + new ETag | Validate, atomically store/replace entry, return new body |
| Cache entry evicted yet old validator sent | May receive 304 | No body available; unconditionally re-fetch or fail |
| Resource deleted | `404` or `410` per contract | Never convert to 304; invalidate/update cache properly |
| Server/gateway error | `500/502/503/504` | Handle error; serve stale only if policy allows |
| API ignores conditional headers | May always return 200 | Consume body normally; do not treat as error |
| Redirect to another host | 3xx | Never forward Authorization/cache metadata to foreign host |

### 304 is not 204

- `204 No Content` is the method outcome carrying no representation body and does not mean "keep using the cached copy."
- `304 Not Modified` is the result of conditional GET/HEAD evaluation telling the client/cache it may reuse the matching stored representation.
- `304` is not a `200` with `Content-Length: 0` to parse into `List.of()` or `null`.
- Calling `retrieve().body(Foo.class)` without cache handling on a 304 may return `null` or fail with missing body depending on the API; **never treat that as a fresh Foo**.

### 304 responses carry important metadata

Per RFC 9110/9111, a 304 must include important fields like `Date`, `ETag`, `Cache-Control`, `Expires`, and `Vary` that would have appeared on the corresponding 200. A cache must merge metadata into stored entries **per rules**, rather than keeping old headers frozen forever. For instance, if the server changes `max-age` on 304, the cache updates freshness policy instead of clinging to the old TTL.

**Never** combine entry A's body with entry B's headers/validator. Selecting matching stored entries on 304 follows RFC 9111 rules; application-level implementations should stay strict and simple: update only the exact entry whose validator was sent and whose representation key matches.

### HTTP HEAD and 304

`If-None-Match` applies to `HEAD` too; the server can return 304 when the precondition fails per GET/HEAD semantics. HEAD carries no body even on 200, so HEAD cannot supply JSON content when no representation is stored yet. If using HEAD only to inspect metadata before downloading, beware of races between HEAD and GET; pass conditional headers on the **actual GET** to bind the version being read.

## 6. Precondition precedence: `If-None-Match` vs. `If-Modified-Since`

When the origin emits both ETag and Last-Modified, clients should prefer ETag. Some caches send both for compatibility with older intermediaries:

```http
GET /v1/catalog/products HTTP/1.1
If-None-Match: "cat-v9"
If-Modified-Since: Thu, 10 Dec 2026 08:00:00 GMT
```

**RFC 9110 mandates that recipients ignore `If-Modified-Since` when `If-None-Match` is present.** If the tag changed while `Last-Modified` stayed within the same second, the server must not return 304 just because the timestamp matched.

| Request | Current representation | Result when conditions evaluated |
| --- | --- | --- |
| `If-None-Match: "a"` | Strong ETag `"a"` | 304 on GET/HEAD |
| `If-None-Match: W/"a"` | Strong ETag `"a"` | 304 via weak comparison |
| `If-None-Match: "a"` | ETag `"b"` | 200 with new body |
| Only `If-Modified-Since: t` | Last-Modified <= t | Typically 304 |
| Only `If-Modified-Since: t` | Last-Modified > t | 200 |
| Both, ETag mismatches yet date matches | ETag changed | 200; If-Modified-Since ignored |
| `If-None-Match: *` | Resource exists | 304 on GET/HEAD, or 412 on other methods when precondition evaluated |

Preconditions need not be evaluated when the normal response would already be another error (401, 404, etc.). An unauthorized request cannot turn into a cache hit via a validator. `If-None-Match: *` is also used on write methods to prevent duplicate resource creation; that is a different use case from conditional GET and does not automatically make `POST` idempotent.

### Never confuse `If-Range` and `If-None-Match`

`If-None-Match` avoids re-transferring the **entire** representation when the cache matches; `If-Range` constrains **partial downloads** when `Range` is present. `If-Range` rejects weak ETags; on mismatch, servers normally ignore Range and return a full 200. For syncing a JSON catalog, use `If-None-Match`—no Range needed.

## 7. Freshness and validation: `Cache-Control`, `Expires`, `Date`, and `Age`

Caches use **freshness** to decide when a stored response can be reused without network calls, and **validation** when they must check with the server.

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 09:00:00 GMT
Cache-Control: private, max-age=60
ETag: "catalog-v9"
```

A private cache can serve this copy during the valid RFC freshness window. Once stale, the client sends `If-None-Match: "catalog-v9"` to get 304 or 200.

| Directive | Meaning | Mistake to avoid |
| --- | --- | --- |
| `max-age=60` | 60-second freshness lifetime via age calculation | Counting 60 seconds from last read regardless of Date/Age |
| `no-cache` | May store, but must revalidate successfully **before every reuse** | Confusing with no-store |
| `no-store` | Must not store response/request per directive | Still writing the body into Redis |
| `private` | Shared caches must not store whole response; private caches may | Treating `private` as encryption |
| `public` | Relaxes shared-cache restrictions when other conditions met | Applying to sensitive/user-specific data |
| `must-revalidate` | Once stale, must not reuse without valid revalidation | Serving stale unconditionally during outages |
| `s-maxage` | Freshness policy for shared caches | Applying as private cache's personal TTL |
| `Expires` | Expiration metadata if not overridden by higher-precedence directive | Treating as Last-Modified |
| `Age` | Estimated time the response spent in caches/proxies | Ignoring Age and stretching TTL |

RFC 9111 defines `current_age` and `freshness_lifetime` from `Date`, `Age`, delays, and cases lacking explicit freshness. A simple application cache should not claim compliance if it merely computes `Instant.now().plusSeconds(maxAge)`. You can use a **conservative policy**: always revalidate when a stored validator exists and freshness is required, or adopt a caching library with full HTTP semantics.

### 304 can update cache metadata

Initial request:

```http
HTTP/1.1 200 OK
ETag: "v9"
Cache-Control: private, max-age=30
Date: Fri, 11 Dec 2026 09:00:00 GMT
```

Next check:

```http
HTTP/1.1 304 Not Modified
ETag: "v9"
Cache-Control: private, max-age=120
Date: Fri, 11 Dec 2026 09:00:40 GMT
```

The cache retains body v9 while updating allowed headers from 304, and the new freshness lifetime can change. Never overwrite the stored body with empty content or keep the old TTL while ignoring updated metadata. Under RFC 9111, selecting which stored entries get updated by 304 depends on validators and representation matching—**never** blindly update every entry sharing the URI.

### May stale data be served when origin fails?

Not by default. Some policies/extensions support stale fallbacks (like `stale-if-error` per RFC 5861) within defined bounds. For high-consistency workflows like account balances, outbound warehouse stock, or payments, stale data causes real harm. When fallback is allowed, enforce stale age caps, eligible error codes, stale response labeling, and metrics—never violating security directives or `must-revalidate`.

## 8. `Vary`: same URL does not guarantee same representation

`Vary` lists request headers that influence representation selection. Example:

```http
GET /v1/products/42 HTTP/1.1
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
```

Server:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "p42-vi-json-gzip-v7"
```

If the client switches to `Accept-Language: en`, the cache must not serve the Vietnamese body even though the URI matches.

| Dimension | Example distinction |
| --- | --- |
| Target URI | `/products?page=1` vs. `/products?page=2` |
| `Accept` | JSON vs. CSV |
| `Accept-Language` | Vietnamese vs. English |
| `Accept-Encoding` | gzip vs. identity representation |
| API version header | Schema v1 vs. v2 |
| Account/tenant/grant | Company A's data vs. B's, regardless of missing/wrong Vary |

`Vary: *` means the cache cannot assert a subsequent request selects the same representation solely by matching request headers, so the entry must not be reused via ordinary matching rules.

**Content coding and validators:** strong ETags for gzip bytes and identity bytes are not interchangeable. When an HTTP transport auto-decompresses, code must know whether it caches **compressed representation bytes** or the **decoded object/body**. Never compute an ETag from a decoded body and send it upstream unless the API explicitly defines that validator.

Even when origin emits `Vary: Authorization` or `Vary: Cookie`, applications should still partition caches by security identity rather than trusting `Vary` to replace authorization checks.

## 9. Authorization, cookies, and cross-data cache risks

A gateway calls `GET /v1/profile` for two accounts:

```http
GET /v1/profile HTTP/1.1
Authorization: Bearer <token-account-A>
```

```http
GET /v1/profile HTTP/1.1
Authorization: Bearer <token-account-B>
```

If the cache key is simply `GET:/v1/profile`, account B gets A's data with zero HTTP errors. **Accurate ETag caching cannot rescue a missing security context in the cache key.**

### Shared caches vs. private caches

RFC 9111 restricts **shared caches**: responses to requests with `Authorization` must not be reused unless the response contains an explicit directive permitting shared caching (such as `public`, `s-maxage`, or `must-revalidate`) and all other conditions pass. For sensitive data, applications should enforce even stricter policies.

| Data | Recommended policy |
| --- | --- |
| Non-personalized public catalog | Public cache if origin policy permits |
| Single tenant/account resource | Partitioned private cache or `no-store` |
| Balances, payment commands, credentials/tokens | Usually `no-store` per security policy |
| Cookie-authenticated profile/session data | Never shared-cache; private only if approved with identity isolation |
| Proxy HTML error responses | Never treat as valid cached representations |

`Cache-Control: private` **does not encrypt** entries in Redis/heap; private data still needs ACLs, encryption, retention limits, and cleanup upon revocation/consent changes.

### Cookie jars differ from response caches

- Cookie jars store `Set-Cookie` and attach `Cookie` per domain/path/security policy.
- HTTP caches store representations, validators, and freshness metadata.
- Session cookies are credentials; never share one cookie jar across users/tenants without partitioning.
- The `Set-Cookie` header alone does not always prohibit caching under HTTP semantics; still evaluate `Cache-Control`/privacy.
- In service-to-service calls using OAuth bearer tokens, avoid storing cookies unless required by the provider.

**Internal authorization checks must happen before cache hits.** Once a user/account loses permissions, never serve stale cached bodies simply because the ETag hasn't changed. Invalidate related entries and stop using revoked tokens/cookies.

## 10. Cache key and entry structure for outbound clients

```java
record CacheKey(
        String environment,
        String provider,
        String tenantId,
        String externalAccountId,
        String principalOrGrantId,
        java.net.URI canonicalUri,
        String method,
        String accept,
        String acceptLanguage,
        String acceptEncoding,
        String apiVersion) {}

record CachedBody(
        byte[] body,
        String contentType,
        String etag,
        String lastModified,
        String cacheControl,
        java.time.Instant storedAt) {

    CachedBody {
        body = body.clone(); // Do not retain caller-mutable array.
    }

    @Override
    public byte[] body() {
        return body.clone();
    }
}
```

This is a **simple application-private cache model**, not a full RFC 9111 HTTP cache engine. General-purpose caching also requires status, `Date`, `Age`, `Expires`, `Vary`, and response directives to compute freshness and select entries accurately. Never put raw bearer tokens/cookies inside keys (risking log/metric leaks); use verified identity/authorization context IDs.

Before storing an entry:

1. Caller is authorized for the provider/account, and the cache partition matches tenant/grant.
2. Request/response satisfy `Cache-Control`, method/status eligibility, `Vary`, and security policies.
3. Body was read completely, matches Content-Type, fits within the byte cap, and passes parse/schema validation.
4. Response lacks `no-store` and contains no data barred from storage by compliance.
5. `ETag`/`Last-Modified` are preserved **syntactically verbatim** for that exact selected representation.
6. Entry is published **atomically**, never exposing a half-written body.
7. Memory/disk quotas, TTLs, eviction, and cleanup upon account revocation are enforced.
8. On 304, update only metadata of the matching entry; never store an empty body as a new version.

### Single-flight when multiple callers hit stale simultaneously

Multiple threads can simultaneously observe an expired entry and fire duplicate conditional GETs. Use **per-cache-key single-flight** so one request revalidates while others wait with a timeout. In distributed caches, use generation-based CAS/fencing so slow older responses cannot overwrite newer versions.

Never store exceptions or 503 responses into the same "body slot" as 200 representations. Error caching, if any, needs separate policies, statuses, and lifetimes.

## 11. JDK `HttpClient`: conditional GET with a private cache and body cap

Java `HttpClient` provides HTTP APIs, TLS, timeouts, and connection management; **it does not automatically provide a general-purpose browser-like HTTP response cache**. To use `ETag`, the application must retain body/metadata and decide when to send conditional GETs, or configure a semantically compliant caching layer.

The example below shows **a private cache for one fixed JSON endpoint and one approved account**. It actively revalidates on every call without computing freshness lifetimes; `synchronized` prevents concurrent threads in the same instance from racing on the entry. Multi-instance production deployments need single-flight/distributed CAS if sharing caches.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;

final class JdkConditionalCatalogClient {
    private static final int MAX_JSON_BYTES = 2 * 1024 * 1024;

    private final HttpClient http;
    private final URI approvedUri;
    private Snapshot cache;

    record Snapshot(
            byte[] body, String etag, String lastModified,
            String cacheControl) {
        Snapshot {
            body = body.clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    JdkConditionalCatalogClient(HttpClient http, URI approvedUri) {
        if (!"https".equalsIgnoreCase(approvedUri.getScheme())
                || !"catalog.partner.example".equalsIgnoreCase(
                        approvedUri.getHost())) {
            throw new IllegalArgumentException("Unapproved catalog origin");
        }
        this.http = http;
        this.approvedUri = approvedUri;
    }

    synchronized byte[] fetch() throws IOException, InterruptedException {
        Snapshot previous = cache;

        HttpRequest.Builder builder = HttpRequest.newBuilder(approvedUri)
                .GET()
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(5));

        if (previous != null) {
            if (previous.etag() != null) {
                builder.header("If-None-Match", previous.etag());
            } else if (previous.lastModified() != null) {
                builder.header("If-Modified-Since",
                        previous.lastModified());
            }
        }

        HttpResponse<InputStream> response = http.send(
                builder.build(), HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream input = response.body()) {
            int status = response.statusCode();
            String newCacheControl = response.headers()
                    .firstValue("Cache-Control").orElse("");

            if (status == 304) {
                if (previous == null) {
                    throw new IOException(
                            "304 without a matching stored representation");
                }
                String echoedTag = response.headers()
                        .firstValue("ETag").orElse(null);
                if (echoedTag != null && previous.etag() != null
                        && !echoedTag.equals(previous.etag())) {
                    throw new IOException("304 validator mismatch");
                }
                if (containsDirective(newCacheControl, "no-store")) {
                    cache = null;
                    throw new IOException(
                            "304 forbids continued response storage");
                }
                // Illustrative only: update Cache-Control if present on 304.
                String updatedControl = newCacheControl.isEmpty()
                        ? previous.cacheControl() : newCacheControl;
                cache = new Snapshot(previous.body(),
                        previous.etag(), previous.lastModified(),
                        updatedControl);
                return previous.body();
            }

            if (status != 200) {
                throw new IOException(
                        "Unexpected upstream status: " + status);
            }

            String type = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!type.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IOException("Expected JSON representation");
            }
            String encoding = response.headers()
                    .firstValue("Content-Encoding").orElse("identity");
            if (!"identity".equalsIgnoreCase(encoding)) {
                throw new IOException("Unexpected content coding");
            }

            byte[] bytes = readAtMost(input, MAX_JSON_BYTES);
            String etag = response.headers()
                    .firstValue("ETag").orElse(null);
            String modified = response.headers()
                    .firstValue("Last-Modified").orElse(null);

            if (containsDirective(newCacheControl, "no-store")) {
                cache = null;
            } else {
                cache = new Snapshot(
                        bytes, etag, modified, newCacheControl);
            }
            return bytes;
        }
    }

    private static byte[] readAtMost(InputStream stream, int maximum)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int count;
        while ((count = stream.read(chunk)) != -1) {
            if (count > maximum - output.size()) {
                throw new IOException("Upstream JSON exceeds byte cap");
            }
            output.write(chunk, 0, count);
        }
        return output.toByteArray();
    }

    private static boolean containsDirective(
            String value, String directive) {
        return Arrays.stream(value.split(","))
                .map(String::trim)
                .anyMatch(item -> item.equalsIgnoreCase(directive));
    }
}
```

Example instantiating a shared HTTP transport with automatic redirects disabled to prevent sending Authorization outside the allowlist:

```java
HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

var catalog = new JdkConditionalCatalogClient(
        http, URI.create(
                "https://catalog.partner.example/v1/products?page=1"));

// One catalog instance serves strictly one authorized account.
// Outer layer verifies tenant/caller and attaches Bearer if needed.
byte[] json = catalog.fetch();
```

### Limitations and non-negotiable conditions

- `cache` may only be used when the client instance **belongs to one account and one fixed representation key**. Never reuse the instance across two tenants or arbitrary URIs.
- The example skips full `Vary`, `Date`/`Age`, cacheable statuses, HTTP-date validation, multiple ETags, and RFC 9111 header merging; it **always revalidates** when a cached entry exists and is not a full RFC-compliant HTTP cache.
- `no-cache` responses may still be stored, provided they revalidate every time; the example supports that flow. `no-store` responses must never be stored.
- In production, if `Vary: *`, `Vary: Cookie`, or dynamic headers affect output, **do not cache** unless full key/selection matching is implemented.
- `Last-Modified` must be validated as a proper HTTP-date before sending in headers; the snippet assumes a trusted source per contract. Fail closed or drop malformed validators.
- `HttpRequest.timeout` with `BodyHandlers.ofInputStream()` does not necessarily enforce a **full-body read deadline** while application code reads the stream. Add download/read time/idle/cancellation limits.
- `readAtMost` caps bytes on the stream returned by JDK's API. If a connector auto-decompresses, this caps decoded bytes; otherwise it caps encoded bytes. Test against your stack.
- Commit a body to cache only after full read and schema validation; the snippet only checks byte cap/content type. You can extend it with schema/JSON depth constraints before cache commit.
- A 304 missing its entry due to restart/cache eviction requires a **fresh unconditional GET**, never returning `byte[0]`. The snippet throws `IOException` so the orchestrator can trigger one unconditional retry.

A dedicated HTTP cache must also enforce eviction/quotas, preventing attackers from generating infinite query variations to exhaust entries. For sensitive data, enforce `no-store`/retention contracts even if code is technically capable of storing it.

## 12. Spring `RestClient`: branching `200` and `304` before deserialization

With Spring `RestClient`, use `exchange((request, response) -> ...)` where you need control over metadata and bodies. Never call `retrieve().body(ProductDto.class)` expecting 304 to produce a valid object.

The example below uses a `RestClient` already configured with **baseUrl, TLS, timeouts, proxy, redirects, and account-scoped auth**, using bounded reading similar to section 11:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import org.springframework.web.client.RestClient;

final class SpringConditionalCatalogClient {
    record Entry(byte[] bytes, String etag, String modified) {
        Entry { bytes = bytes.clone(); }
        @Override public byte[] bytes() { return bytes.clone(); }
    }

    private final RestClient restClient;
    private Entry entry;

    SpringConditionalCatalogClient(RestClient restClient) {
        this.restClient = restClient;
    }

    synchronized byte[] fetchCatalog() {
        Entry previous = entry;
        return restClient.get()
                .uri("/v1/products?page=1")
                .headers(headers -> {
                    headers.set("Accept", "application/json");
                    headers.set("Accept-Encoding", "identity");
                    if (previous != null) {
                        if (previous.etag() != null) {
                            headers.set("If-None-Match",
                                    previous.etag());
                        } else if (previous.modified() != null) {
                            headers.set("If-Modified-Since",
                                    previous.modified());
                        }
                    }
                })
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    if (status == 304) {
                        if (previous == null) {
                            throw new IOException(
                                    "304 without cached representation");
                        }
                        String etag = response.getHeaders().getETag();
                        if (etag != null && previous.etag() != null
                                && !etag.equals(previous.etag())) {
                            throw new IOException(
                                    "304 validator mismatch");
                        }
                        return previous.bytes();
                    }

                    if (status != 200) {
                        throw new IOException(
                                "Unexpected HTTP status: " + status);
                    }

                    byte[] bytes;
                    try (InputStream body = response.getBody()) {
                        bytes = bounded(body, 2 * 1024 * 1024);
                    }

                    String control = response.getHeaders()
                            .getFirst("Cache-Control");
                    boolean noStore = control != null
                            && Arrays.stream(control.split(","))
                                    .map(String::trim)
                                    .anyMatch(v ->
                                            v.equalsIgnoreCase("no-store"));

                    if (noStore) {
                        entry = null;
                    } else {
                        entry = new Entry(
                                bytes,
                                response.getHeaders().getETag(),
                                response.getHeaders()
                                        .getFirst("Last-Modified"));
                    }
                    return bytes;
                });
    }

    private static byte[] bounded(InputStream body, int limit)
            throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = body.read(buf)) != -1) {
            if (n > limit - out.size()) {
                throw new IOException("Response too large");
            }
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }
}
```

**Note:** `exchange` does not invoke status handlers configured for `retrieve()` automatically; the callback handles status classification and body reading itself. The snippet closes the stream inside the callback rather than leaking `InputStream` outside the response lifecycle.

This example is **scoped to a single URI/account**, omits merging 304 `Cache-Control`/Date/Age/Vary, and omits checking `no-store` on the 304 branch. In production, reuse a cache-management layer implementing those rules or extend it before shipping. If `Content-Type`, content coding, or `Vary` changes, invalidate the stale entry per contract.

### Do not assume RestClient automatically caches responses

`RestClient` is an HTTP invocation API; whether caching happens depends on the request factory/HTTP transport and configured interceptors/cache layers. An HTTP client pool and an HTTP cache are two separate mechanisms: keep-alive connections only reuse **TCP/TLS connections**, not representation bodies.

## 13. Spring `WebClient`: handling `304` in a reactive pipeline

With `WebClient`, `retrieve()` is convenient for ordinary response bodies. Yet for conditional GET and 304, `exchangeToMono(...)` allows branching on status/headers before reading the body. A true `304` **has no response content**: upon receiving it, return the stored body from the matching cache.

Example using a service-layer private cache keyed by account and URI, with a total byte cap. This snippet assumes the **cached entry does not change while the publisher executes**; concurrent revalidation requires dedicated single-flight/compare-and-swap.

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ReactiveEntry(byte[] body, String etag, String lastModified) {
    ReactiveEntry { body = body.clone(); }
    @Override public byte[] body() { return body.clone(); }
}

final class ReactiveConditionalCatalog {
    private final WebClient client;
    private final AtomicReference<ReactiveEntry> cache =
            new AtomicReference<>();

    ReactiveConditionalCatalog(WebClient client) {
        this.client = client;
    }

    Mono<byte[]> fetch() {
        return Mono.defer(() -> {
            ReactiveEntry snapshot = cache.get();

            return client.get()
                    .uri("/v1/products?page=1")
                    .headers(h -> {
                        h.set("Accept", "application/json");
                        h.set("Accept-Encoding", "identity");
                        if (snapshot != null) {
                            if (snapshot.etag() != null) {
                                h.set("If-None-Match", snapshot.etag());
                            } else if (snapshot.lastModified() != null) {
                                h.set("If-Modified-Since",
                                        snapshot.lastModified());
                            }
                        }
                    })
                    .exchangeToMono(response -> {
                        int status = response.statusCode().value();

                        if (status == 304) {
                            if (snapshot == null) {
                                return Mono.error(new IOException(
                                        "304 without cache entry"));
                            }
                            String etag = response.headers()
                                    .asHttpHeaders().getETag();
                            if (etag != null && snapshot.etag() != null
                                    && !etag.equals(snapshot.etag())) {
                                return Mono.error(new IOException(
                                        "304 with mismatched validator"));
                            }
                            return Mono.just(snapshot.body());
                        }

                        if (status != 200) {
                            return Mono.error(new IOException(
                                    "Unexpected HTTP status " + status));
                        }

                        return DataBufferUtils.join(
                                response.bodyToFlux(DataBuffer.class),
                                2 * 1024 * 1024)
                                .map(joined -> {
                                    byte[] bytes;
                                    try {
                                        bytes = new byte[
                                                joined.readableByteCount()];
                                        joined.read(bytes);
                                    } finally {
                                        DataBufferUtils.release(joined);
                                    }

                                    ReactiveEntry next = new ReactiveEntry(
                                            bytes,
                                            response.headers()
                                                    .asHttpHeaders()
                                                    .getETag(),
                                            response.headers()
                                                    .asHttpHeaders()
                                                    .getFirst(
                                                            "Last-Modified"));
                                    // Prevent stale response from overwriting
                                    // an entry updated mid-fetch.
                                    cache.compareAndSet(snapshot, next);
                                    return bytes;
                                })
                                .doOnDiscard(
                                        DataBuffer.class,
                                        DataBufferUtils::release);
                    });
        });
    }
}
```

**Implementation points to know:**

- `Mono.defer` reads the cache snapshot at subscription time, matching reactive semantics. `AtomicReference` avoids basic races, yet **does not replace** single-flight, lock/grant-based cache keys, freshness policies, and 304 metadata merging.
- When a 200 response has an **empty** body, `DataBufferUtils.join` can complete empty without writing an entry; production code must handle empty JSON per schema/contract.
- The snippet omits `no-store`/`Vary`, content-type checks, JSON parsing, and revalidation metadata. **Never** deploy it as-is as a shared cache for user data.
- `DataBufferUtils.join(..., maxByteCount)` caps bytes delivered by `WebClient` at the DataBuffer layer; do not assume it is an encoded byte cap if the connector auto-decompresses.
- Release pooled `DataBuffer` instances in `finally`. Never call `subscribe()` internally to bypass cancellation/backpressure.
- For statuses outside 200/304, the snippet errors out without reading the body. With `exchangeToMono`, Spring handles releasing unconsumed content per lifecycle; if parsing error bodies, apply a dedicated byte cap.
- Set an overall deadline covering revalidation, body read, and retries if adding `retryWhen`; never retry quota violations or 304 cache mismatches endlessly.

### `WebClient` does not automatically turn 304 into a 200 with a body

A reactive HTTP client only emits network signals. Even if callers expect `Mono<Product>`, 304 carries no product payload. If you want transparent conditional GET caching, build a **cache filter/interceptor honoring HTTP semantics** or a service-layer cache with identity, validators, and metadata as above. Measure cache hits, 304 revalidations, and bytes saved—never silently return `Mono.empty()` as if the product "did not exist."

## 14. Conditional GET in operations: errors, retries, quotas, and observability

A conditional GET is still an HTTP request: it uses DNS, TLS, proxies, connection pools, credentials, and timeouts. 304 saves **response body bytes**, not total network latency or API quotas.

| Event | Handling |
| --- | --- |
| 304 + stored entry matches security context/variant | Serve stored body, merge eligible metadata |
| 304 + entry evicted or lost after restart | Never fabricate empty JSON; send budgeted unconditional GET or error |
| 304 with validator mismatching entry | Do not reuse; investigate/refresh |
| 200 with valid body/schema | Validate then atomically replace entry |
| 200 exceeds byte/codec cap or invalid JSON | Abort; never replace entry with corrupt content |
| 401/403 | Verify grant/permissions; never bypass authorization via cache |
| 404/410 | Invalidate or apply resource-gone policy |
| 429/503 | Bounded retries per Retry-After and deadline; stale only if policy permits |
| 500/502/504 | Never cache error bodies as successful representations |
| Redirect to host outside allowlist | Never forward Bearer/Cookie/cached metadata |
| Caller logout/revocation | Delete/forbid access to matching entry immediately |
| 304 with new Cache-Control/Date/Age/Vary | Merge into matching stored entry per RFC 9111 |

When retrying the same logical GET, preserve provider/account, selected representation headers, and validator snapshot. If you decide to discard the entry because 304 lacked a matching body, the retry request must **strip conditional headers**; otherwise it may receive 304s forever.

### Never turn cache failures into a data leak

- Cap entry counts, bytes per entry, total RAM/disk, TTL, query variations, and cache concurrency.
- Cache only completely read bodies passing Content-Type/coding and schema validation.
- Never log Bearer tokens, session cookies, presigned queries, ETags, or raw URLs into ultra-high-cardinality metric labels.
- When combining `Vary` with users/tenants, isolate partitions explicitly; never rely solely on origin-emitted headers as the sole security boundary.
- When origin fails, stale fallback requires strict policy—never enable it for payments, access permissions, or freshness-critical inventory without approval.

### Metrics to track

| Signal | Meaning |
| --- | --- |
| `cache.hit_fresh` | Served stored body without network call |
| `cache.miss` | No valid entry found |
| `cache.revalidation_304` | Avoided transferring new body |
| `cache.revalidation_200` | Resource/representation changed |
| `cache.eviction` | Entry removed due to TTL/quota/revocation |
| `cache.validator_mismatch` | Unexpected 304/ETag/metadata mismatch |
| `cache.stale_served` | Policy-approved stale fallback |
| `cache.bytes_saved_estimate` | Estimated body bytes saved |
| `cache.cross_tenant_denied` | Denied cross-security-context access |
| `http.client.conditional_get.duration` | Revalidation latency |

Metric names are illustrative for internal instrumentation, not automatic metrics provided by every JDK/Spring client.

## 15. Testing 200/304 and ETag with MockWebServer

Use MockWebServer 4.x and JUnit Jupiter to verify **real requests** and response statuses. Testing only that 304 returned is not enough; caching-layer tests must verify callers receive the **exact account-scoped stored body**, never an empty body.

### JUnit example: 200 then 304

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ConditionalGetTest {
    @Test
    void getReturns304WhenEtagsMatch() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .addHeader("ETag", "\"v17\"")
                    .addHeader("Cache-Control", "private, max-age=0")
                    .setBody("{\"sku\":\"A1\",\"stock\":4}"));
            server.enqueue(new MockResponse()
                    .setResponseCode(304)
                    .addHeader("ETag", "\"v17\"")
                    .addHeader("Cache-Control", "private, max-age=120"));
            server.start();

            var http = HttpClient.newHttpClient();
            var uri = server.url("/v1/products/A1").uri();

            var first = http.send(
                    HttpRequest.newBuilder(uri).GET().build(),
                    HttpResponse.BodyHandlers.ofByteArray());
            assertEquals(200, first.statusCode());
            String etag = first.headers()
                    .firstValue("ETag").orElseThrow();
            byte[] cachedBody = first.body();

            var second = http.send(
                    HttpRequest.newBuilder(uri)
                            .header("If-None-Match", etag)
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(304, second.statusCode());
            assertEquals(0, second.body().length);
            assertEquals("{\"sku\":\"A1\",\"stock\":4}",
                    new String(cachedBody,
                            java.nio.charset.StandardCharsets.UTF_8));
            assertArrayEquals(first.body(), cachedBody);
            assertNull(server.takeRequest()
                    .getHeader("If-None-Match"));
            assertEquals("\"v17\"", server.takeRequest()
                    .getHeader("If-None-Match"));
        }
    }
}
```

Here `BodyHandlers.ofByteArray()` suits small mock bodies only. In production, use bounded streaming, schema validation, and cache management. This test demonstrates wire HTTP behavior; dedicated caching-layer tests must verify 304 **returns `cachedBody`**, updates `Cache-Control` metadata, and never overwrites with `byte[0]`.

### Testing Last-Modified and precedence

- Server returns 200 with `Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT` and no ETag. Second request sends `If-Modified-Since` with that exact HTTP-date; server returns 304 when unchanged.
- Both `If-None-Match` and `If-Modified-Since` present: origin rotates ETag from `"v17"` to `"v18"` within the **same second**. A compliant server must return 200 v18 rather than using the timestamp to return 304.
- With weak tag `W/"v17"`, conditional GET may return 304 because `If-None-Match` uses weak comparison.
- If 304 lacks a validator or has inconsistent metadata, the cache updates only per matching rules; conservative application-private policies can fail closed and re-fetch.

**Important:** MockWebServer using `enqueue(new MockResponse(...))` does not evaluate preconditions itself; it replays queued responses. To test a server implementation, use a `Dispatcher` inspecting request headers and evaluating ETag/Last-Modified per RFC, or test against a real integration server. Never claim a server is compliant solely because a mock was configured to emit 304.

### Complete test matrix

| Scenario | Primary assertion |
| --- | --- |
| 200->304, matching ETag | `If-None-Match` header correct, no new body, stored body returned |
| 200->200, ETag changed | Entry replaced after validation |
| Weak ETag and `If-None-Match` | Revalidated via weak comparison |
| `Last-Modified` fallback | Sends HTTP-date, handles 304/200 properly |
| ETag changes within same second | `If-None-Match` beats `If-Modified-Since` |
| Cache evicted yet server returns 304 | Unconditional re-fetch or reports inconsistency |
| 304 updates `max-age` | Cache metadata updates matching entry |
| 200 with `no-store` | Not stored despite having ETag |
| `no-cache` and `max-age` | Follows proper freshness/revalidation |
| `Vary: Accept-Language` or gzip | Never mixes variants |
| `Vary: *` | Never reused via ordinary matching |
| Same URL/ETag, token A and token B | Cache partitions never leak data |
| Session cookies A/B | Never sends wrong Cookie, never crosses bodies |
| Revoked account | Never receives cache hit |
| 401/403/404/503 | Errors never turn into cached 200s |
| Concurrent revalidations | Older response never overwrites newer |
| Truncated 200 JSON body | Incomplete body never stored |
| Redirect to foreign host | Never forwards credentials |
| Request `no-store`/`private` | Storage policy honored |
| Cached entry exceeds quota | Safe eviction/failure |

For freshness tests, use a fake `Clock` instead of `Thread.sleep(60000)`; mock `Date` and `Age` to test TTLs. After a revalidation failure, run a valid GET to prove the connection pool and cache did not get wedged.

## 16. Case study: same URI, two tenants with different pricing

A wholesale partner integration gateway serves two customers:

```text
GET https://catalog.partner.example/v1/products?page=1
Tenant A: Authorization token-A, SKU-42 price = 100
Tenant B: Authorization token-B, SKU-42 price = 95
```

A developer implements a cache:

```java
// Wrong: cache key contains only URI, missing tenant/account/grant.
Map<String, CachedBody> byUri = new ConcurrentHashMap<>();
```

At 09:00 tenant A GETs, and the gateway stores ETag `"page-17"` and JSON price 100. At 09:01 tenant B GETs the same URI, the gateway sees a fresh entry, and returns price 100 **without calling the provider**. Worse, both tenants' ETags could even look identical if the provider numbers versions per page.

### Where is the bug?

1. The URI does not uniquely identify the resource/selected representation across distinct **authorization contexts**.
2. Serving from cache bypassed tenant permission checks before outbound calls.
3. ETag has no global meaning; it can collide across resources/tenants.
4. `Cache-Control: private` does not automatically partition an application cache by tenant.
5. If a shared cookie jar is also used, provider requests could even carry another tenant's session cookie.

### Redesign

- Before cache lookup, verify the caller has access to the approved external account.
- Build cache keys containing provider, tenant, external account, principal/grant, URI/query, and representation headers.
- Store `ETag`/`Last-Modified` alongside the cached body under that exact key; never use global token or ETag variables.
- A's conditional GET sends A's credentials; B's conditional GET sends B's credentials.
- 304 refreshes only the matching entry; new 200 is validated and replaces atomically; 401/403/revocations are handled separately.
- Enforce `no-store` on sensitive data and enable stale fallback only where policy approves.
- Emit metrics for hit rate, 304/200 ratio, bytes saved, and cross-tenant denials without exposing tokens.

Valid optimization **reduces downloaded bytes within each partition**. A 99% hit rate achieved by serving wrong data across tenants is a security incident, not a performance win.

## 17. Self-check questions

1. Does `ETag` represent the resource or a **selected representation**? Why shouldn't ETag be used as a global cache key?
2. How do strong ETags and weak ETags differ? Why does `If-None-Match: W/"x"` still work for conditional GET?
3. Why must you not assume ETag is SHA-256 unless the provider commits to it in the API contract?
4. When only `Last-Modified` exists, which header should the client send to validate a stored response?
5. What problem can two updates within the same second cause for `If-Modified-Since`?
6. If a request carries both `If-None-Match` and `If-Modified-Since` and ETag changed, which condition must the server prioritize?
7. Does `304 Not Modified` carry a new JSON representation? Where must the caller get the content?
8. A client sent an ETag, yet the entry was evicted before the 304 returned. May it return `byte[0]`?
9. How does `Cache-Control: no-cache` differ from `no-store`?
10. Should a response with an ETag and `Cache-Control: no-store` be stored in a cache waiting for 304?
11. Can a 304 response update `Cache-Control` or `Date` on an old entry? Why must it not update every entry sharing the URI?
12. Does `max-age` mean content is guaranteed immutable for that many seconds, or is it a cache freshness policy?
13. Why must `Age` be accounted for when a response passes through a CDN/shared cache?
14. What does `Vary: Accept-Language` require a cache to check before reusing a response?
15. Does `Vary: *` allow reusing an entry when the URL matches?
16. Two users send the same URI with different Bearer tokens. Why is a URI-only cache key dangerous?
17. How do cookie jars and response caches differ? Should a session cookie be shared across tenants?
18. Should a stale entry keep being served after a user is revoked merely because the ETag hasn't changed?
19. Why is `RestClient.retrieve().body(Foo.class)` insufficient for handling 304 automatically?
20. How must Reactor `WebClient.exchangeToMono(...)` branch between 200 and 304 responses?
21. If WebClient receives an oversized 200 JSON or parser error, may the cache entry be replaced before validation finishes?
22. Does HTTP client connection reuse mean it automatically enabled an HTTP response cache?
23. When origin returns 503, may stale data be served unconditionally?
24. How does `If-Range` differ from `If-None-Match` when resuming file downloads?
25. Beyond hit rate, what tests/metrics are needed to ensure cache efficiency does not leak data?

**Suggested answers:** (1) Selected representation; ETag is meaningful only within a resource/variant context. (2) Strong requires stricter byte-equivalence; `If-None-Match` uses weak comparison. (3) Opaque validator. (4) `If-Modified-Since`. (5) Second-level resolution can miss sub-second updates. (6) `If-None-Match`. (7) No; use matching stored body. (8) No; re-fetch or fail. (9) `no-cache` permits storage yet mandates revalidation before reuse; `no-store` forbids storage. (10) No. (11) Yes, on the exact matching entry per RFC 9111. (12) Freshness lifetime, not an immutability promise. (13) To compute true response age. (14) Compare request variant/language. (15) Not under ordinary matching. (16) Cross-principal/account cache leakage. (17) Cookie jar holds session state, cache holds responses; never share unpartitioned cookies. (18) No. (19) 304 lacks a body and requires stored representations. (20) 200 reads/validates/caches; 304 returns matching stored body. (21) No. (22) No. (23) Only when permitted by policy/HTTP directives. (24) `If-Range` constrains byte ranges; `If-None-Match` handles conditional validation. (25) Cross-tenant isolation tests, validator mismatch metrics, 200/304 ratios, and bytes saved.

## 18. Implementation checklist and references

### Checklist for an HTTP client using conditional GET

- [ ] Clearly defined which endpoints/operations **may be cached**; refuse to store data barred by privacy/compliance.
- [ ] Distinguished **resource URI, selected representation, ETag/Last-Modified validator, and cache freshness**.
- [ ] Never used ETag alone as a cache key; stored alongside URI, selection headers, and security context.
- [ ] Preserved ETag **syntactically verbatim**, including quotes and `W/` prefix; never fabricated hashes as ETags.
- [ ] Used `If-None-Match` when ETag is stored, falling back to `If-Modified-Since` with a valid HTTP-date otherwise.
- [ ] Accounted for **`If-None-Match` taking precedence** over `If-Modified-Since` per RFC 9110.
- [ ] Understood `If-None-Match` uses weak comparison, whereas `If-Match`/`If-Range` have different semantics.
- [ ] On `304`, returned the **matching stored body**; never deserialized 304 as fresh JSON or treated `null` as valid data.
- [ ] If 304 lacks a matching entry due to eviction/crash, runs one unconditional re-fetch or fails; never returns an empty body.
- [ ] Merged 304 metadata (`ETag`, `Date`, `Cache-Control`, `Expires`, `Vary`...) per RFC 9111 matching rules.
- [ ] On `200`, read full body, checked Content-Type/Content-Encoding/schema/byte cap before atomically replacing the cache entry.
- [ ] Never stored `no-store` responses; distinguished `no-cache`, `private`, `public`, `must-revalidate`, and `s-maxage`.
- [ ] Computed freshness from `Date`/`Age`/`Expires` and request/response directives; never used `Last-Modified` as TTL.
- [ ] Enforced `Vary`, including Accept/Accept-Language/Accept-Encoding; never reused `Vary: *` via normal matching.
- [ ] Always authenticated caller and external account **before cache lookup** when personalization or access control applies.
- [ ] Partitioned caches by provider/tenant/principal/grant/account; never shared session cookie jars or caches across users.
- [ ] On logout/revocation/credential rotation, immediately invalidated matching namespaces and stopped serving private cache entries.
- [ ] Never forwarded Authorization, Cookies, or presigned URLs across unapproved redirects.
- [ ] Never assumed JDK HttpClient, RestClient, or WebClient auto-cache HTTP responses solely because they pool connections.
- [ ] Used per-key single-flight and CAS/fencing during concurrent revalidation to avoid stale overwrites.
- [ ] Configured size caps, entry quotas, TTLs, bounded concurrency, read timeouts, total deadlines, and retry budgets.
- [ ] Served stale only per endpoint policy; never masked 401/403 or fail-closed errors.
- [ ] Emitted metrics for hits, misses, 304/200, validator mismatches, bytes saved, and evictions; never logged raw tokens/cookies.
- [ ] Tested 200->304, changing ETags, weak ETags, Last-Modified fallback, precedence, no-store, Vary, cache eviction, and 304 metadata updates.
- [ ] Tested two tenants on the same URI/ETag, separate cookie jars, revocation, 401/403, oversized bodies, and concurrent revalidation.
- [ ] For large file downloads, used Range/If-Range and strong validators per dedicated pattern; never merged 304 bodies into partial files.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — conditional requests, ETag, Last-Modified, weak/strong comparison, If-None-Match, and 304.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache storage, freshness, Vary, Authorization, and updating stored responses from 304.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861) — `stale-while-revalidate` and `stale-if-error`.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265) — Cookie, Set-Cookie, and cookie state.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP client API, connection management, and headers.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — reading bodies and streaming.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, request factories, and `exchange`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — handling `ClientResponse`, headers, HTTP statuses, and reactive bodies.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — buffering and bounded response reads.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — testing request headers and response statuses.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing sessions, caching, and sensitive data in HTTP responses.
