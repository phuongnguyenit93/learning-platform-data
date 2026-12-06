# 304 for Cache Revalidation and Unchanged Content

> **Module:** INTEGRATION_API_REST — designing REST APIs around resources, URIs, HTTP methods, and status codes; building clear data contracts, practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.  
> **Chapter:** Status Codes.  
> **Lesson focus:** HTTP `304 Not Modified` is used for **cache revalidation** using HTTP conditional requests; knowing when to return `200 OK`, `304 Not Modified`, or `412 Precondition Failed` and implementing it accurately in REST APIs.

## 1. Problem: Reading a Resource Repeatedly When Content Rarely Changes

A web application calls:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

The server returns an article with title, content, author, and update timestamp. Over the next few minutes, the user reopens the same article several times. If the server repeatedly sends the entire JSON payload, the system wastes bandwidth, processing resources, and latency even though the article has not changed.

HTTP provides a mechanism for a client or intermediate cache to ask:

> "I am holding this version of the resource. Is that version still valid to use?"

If the check shows that the **selected representation** of the resource has not changed according to the validator, the server can return `304 Not Modified` **with no body**. The client uses its stored copy to display.

Learning objectives:

1. Explain the exact meaning of `304` in a REST request/response protocol.
2. Distinguish **cache freshness** from **cache revalidation**.
3. Design and read `ETag`, `Last-Modified`, `If-None-Match`, `If-Modified-Since`, and `Cache-Control` headers.
4. Know validator precedence rules, proper responses for GET/HEAD, and modification preconditions.
5. Implement conditional GET with Java/Spring and test both modified and unmodified branches.
6. Avoid accidentally caching personal data, returning false 304s, or leaving the frontend with no body to display.

## 2. Exact Meaning of HTTP 304

**`304 Not Modified`** is a 3xx status code indicating that the conditions on a `GET` or `HEAD` request were evaluated and the server does not need to retransmit previously stored content. It serves **cache revalidation**.

Key points to remember:

- `304` **carries no message body**. Never send JSON like `{"message":"Not modified"}` in a 304 response.
- `304` **is not a redirect** to another URI like `301`/`302`. The client is still working with the same resource.
- `304` is useful when the client or intermediate cache **already holds a suitable stored representation** to reuse.
- The server must not use `304` as a generic "operation succeeded with no data" notice. That case calls for `204 No Content` or another status depending on business semantics.
- If the resource changed according to the validator or the request does not satisfy the conditions for 304, a normal `GET` returns `200 OK` with the new representation.
- `304` does not mean the resource never changes. It states that **the revalidation condition at evaluation time** does not require resending the representation.

A resource is the logical object bound to a URI, whereas a **representation** is the concrete content returned after *content negotiation* (e.g., JSON in language `vi` or `en`, different formats/encodings). Validators must be managed consistently with the selected representation.

### 2.1. Where Does 304 Sit in the Cache Lifecycle?

```mermaid
sequenceDiagram
    participant C as Client / Browser
    participant S as REST API
    C->>S: GET /api/articles/42
    S-->>C: 200 OK + ETag + JSON body
    Note over C: Store body along with ETag and cache metadata
    Note over C: When stored entry needs revalidation
    C->>S: GET /api/articles/42 + If-None-Match
    alt Representation unchanged
        S-->>C: 304 Not Modified + headers, no body
        Note over C: Reuse stored body
    else Representation changed
        S-->>C: 200 OK + new ETag + new JSON
        Note over C: Replace stored entry
    end
```

This mechanism serves two distinct goals:

- **Freshness:** while a cached entry is still *fresh* under policy, the client can reuse it immediately **without calling the server**.
- **Revalidation:** when checking is needed, the client sends a conditional request. Receiving 304 reuses the old body, though it still pays the cost of one header exchange and network round trip.

Thus, `304` saves **body bandwidth** and can reduce transfer overhead; it is not necessarily faster than a cache hit served completely inside the browser.

## 3. Two Important Validators: ETag and Last-Modified

A **validator** is metadata enabling determination of whether a stored representation is still suitable.

| Validator | Response Header | Accompanying Request Header | Characteristics |
|---|---|---|---|
| **Entity Tag (ETag)** | `ETag: "article-42-rev7"` | `If-None-Match: "article-42-rev7"` | Opaque string to the client, issued by the server, usually reflecting version/representation |
| **Last modification time** | `Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT` | `If-Modified-Since: Tue, 17 Nov 2026 08:00:00 GMT` | Based on modification timestamp, subject to precision limits and clock dependencies |

The server can send both. When the client sends `If-None-Match`, the server **gives precedence to the ETag condition**; for `GET`/`HEAD`, it does not use `If-Modified-Since` to override that result.

### 3.1. What Is an ETag?

`ETag` is a value the server attaches to a **resource representation**; clients must treat it as an *opaque* string. The server can generate it from a revision, record version, content fingerprint, or custom scheme, provided any change affecting the representation is managed consistently.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: "article-42-rev7"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
Date: Wed, 18 Nov 2026 09:15:00 GMT

{"id":42,"title":"HTTP caching","revision":7}
```

`"article-42-rev7"` is an illustrative **strong ETag**. Strong validators are appropriate only when representations sharing the same strong ETag are truly byte-for-byte equivalent per HTTP semantics. If the server transforms content across encodings or variants with differing bytes, ensure the corresponding validator is not misused.

**Weak ETags** have the `W/` prefix:

```http
ETag: W/"article-42-rev7"
```

A weak ETag lets two representations be considered **semantically equivalent** even if not byte-for-byte identical. For `If-None-Match` on GET/HEAD, HTTP uses **weak comparison**: the same opaque tag can match even when one side is weak. For `If-Match` protecting updates, **strong comparison** rules apply; weak ETags cannot substitute for strong validators for that concurrency-control purpose.

**An ETag does not have to be a cryptographic hash.** Do not require clients to decode its value. Do not embed raw emails, sensitive identifiers, secrets, or private content directly in ETags.

### 3.2. Last-Modified and Time Precision Limits

`Last-Modified` states when the server believes the representation was last modified, formatted as an HTTP-date in GMT.

Example:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=0, must-revalidate

{"id":42,"title":"HTTP caching"}
```

Next time:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-Modified-Since: Tue, 17 Nov 2026 08:00:00 GMT
```

If the selected representation **was not modified after the time stated in the header**, the server can return 304. If it was modified after that mark, return the new representation with 200.

**Limitations:** HTTP-date commonly has one-second resolution. Two rapid edits within the same second may not be distinguished by Last-Modified alone; clock skew across nodes also poses risks. Hence ETag fits better when an API updates frequently or needs strict version control.

### 3.3. When Should a New ETag Be Generated?

For the same URI and response variant, change the ETag whenever the content may have changed under the chosen validator criteria.

Examples:

| Scenario | How Should ETag Be Handled? |
|---|---|
| Article title changes, returned JSON changes | Generate a new value |
| Only an internal update occurs that does not affect the API representation | Can keep a weak validator if representation semantics are unchanged |
| Adding a field to the returned JSON body | Ensure the validator reflects the change |
| API runs on multiple servers | The same representation must have a deterministic ETag rule across instances |
| `Accept-Language` variants exist | Separate variants and manage corresponding ETags with proper `Vary` |
| Returning both compressed and uncompressed bodies | Do not reuse the same strong ETag across different representation bytes caused by content coding |

Do not generate a random ETag on every request: every revalidation would see a "new" version, negating cache benefits. Conversely, using only the resource ID without changing on representation updates causes **false 304s** after edits.

## 4. Full Protocol Flow: 200 -> 304 -> 200

Consider the public resource `/api/articles/42`. Initially the server has revision 7.

### Step 1 — Initial Fetch: 200 with Content

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 09:15:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-rev7"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT

{"id":42,"title":"API Testing","revision":7}
```

The client stores the body, URL, ETag, and necessary cache metadata if policy allows. During the 60 seconds while still *fresh*, the cache can reuse it directly without sending a new request.

### Step 2 — When Revalidation Is Needed: Send If-None-Match

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
If-None-Match: W/"article-42-rev7"
```

The server checks the current representation. If still at revision 7:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 09:17:00 GMT
ETag: W/"article-42-rev7"
Cache-Control: public, max-age=60, must-revalidate
```

No JSON lines follow the response headers. **The cache uses the body from the stored 200 response**, updates metadata per HTTP caching rules, and serves the content to the application.

### Step 3 — Resource Moves to Revision 8

Suppose the author edits the title. The client still sends the revision 7 ETag:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-None-Match: W/"article-42-rev7"
```

The server sees the validator does not match and returns:

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 09:25:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-rev8"
Last-Modified: Wed, 18 Nov 2026 09:20:00 GMT

{"id":42,"title":"REST API Testing","revision":8}
```

The client stores the new body and validator. The next revalidation uses `W/"article-42-rev8"`.

### Step 4 — No Cached Copy Available to Reuse

If the cache was cleared or the app only knows an ETag but **no longer has the body**, `304` provides no content to display. The client must request the full copy again (e.g., a GET without validators). This is why conditional GET and cache storage must work together.

## 5. HTTP Status Selection Algorithm

A practical flow for a GET endpoint:

```mermaid
flowchart TD
    A["GET/HEAD resource"] --> B{"Resource exists<br/>and caller authorized?"}
    B -->|No| X["404 or 401/403 per contract"]
    B -->|Yes| C["Select representation by URI,<br/>language, media type..."]
    C --> D{"Has If-None-Match?"}
    D -->|Yes| E{"Current ETag matches<br/>weak comparison?"}
    E -->|Yes| F["304 Not Modified<br/>No body"]
    E -->|No| G["200 OK + current body<br/>(GET)"]
    D -->|No| H{"Has valid<br/>If-Modified-Since?"}
    H -->|No| G
    H -->|Yes| I{"Representation modified<br/>after that time?"}
    I -->|Yes| G
    I -->|No| F
```

*This diagram focuses on GET. For HEAD, the response branch sends no body even when status is 200; other HTTP preconditions such as If-Match/If-Unmodified-Since follow separate evaluation order.*

### 5.1. Core Scenario Table

| Request | Resource/Validator State | Recommended Response |
|---|---|---|
| Unconditional `GET` | Read permission granted, resource exists | Normally `200 OK` + body |
| `GET` + matching `If-None-Match` | Current representation matches tag sent by client | `304 Not Modified`, no body |
| `GET` + non-matching `If-None-Match` | Representation has changed | `200 OK` + new body and ETag |
| `HEAD` + matching cache condition | No need to send representation | `304` no body |
| `GET` + valid `If-Modified-Since`, content not newer | No `If-None-Match` and timestamp still valid | `304` |
| `GET` with both `If-None-Match` and `If-Modified-Since` | Two values disagree | `If-None-Match` takes precedence; do not use timestamp to override ETag result |
| `GET` non-existent resource | No representation to validate | `404 Not Found` per API contract |
| `GET` access-denied resource | Insufficient permission | `401` or `403` per auth semantics/policy; never use 304 to bypass auth checks |
| `PUT` + mismatched `If-Match` | User updating against stale version | `412 Precondition Failed` |
| `PUT` + matching `If-None-Match` | "Must not exist/match" condition failed | `412 Precondition Failed`, never return 304 |

HTTP preconditions are evaluated **after** normal request checks such as authentication, authorization, and resource lookup. Never return 304 just because an ETag seems to match when the resource must be hidden from an unauthorized caller.

### 5.2. Precedence Between If-None-Match and If-Modified-Since

Example request sending both:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-None-Match: W/"article-42-rev6"
If-Modified-Since: Wed, 18 Nov 2026 09:30:00 GMT
```

Assuming the current version is revision 7, even though the date header suggests the resource is no newer than the given timestamp, **the ETag does not match**, so a normal GET returns **200** with revision 7. For GET/HEAD, `If-Modified-Since` is ignored when `If-None-Match` is present.

If the client wants to validate multiple cached tags, HTTP supports a list:

```http
If-None-Match: "article-v5", "article-v6", "article-v7"
```

The server checks whether **any tag** matches the current representation under `If-None-Match` rules. The syntax `If-None-Match: *` has a special meaning regarding existence of any current representation, not checking a specific revision.

### 5.3. 304 and 412: Two Different Purposes

**`If-None-Match` with GET/HEAD** is typically used to avoid re-downloading content: condition matches -> 304.

**`If-Match` with PUT/PATCH/DELETE** is typically used to prevent **lost updates** in optimistic concurrency control: condition fails -> 412.

Example:

```http
PUT /api/articles/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "article-42-rev7"

{"title":"Revised version"}
```

If the resource is already `"article-42-rev8"`, the server must not overwrite based on the old version; an appropriate response is:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Failed","status":412,"detail":"The resource version has changed."}
```

Do not use `304` here because this is a resource modification operation. `409 Conflict` also has a role in some business conflicts, yet a **failed HTTP precondition** is represented by `412`. When using `If-Match` to guard updates, an appropriate **strong ETag** is required.

## 6. Cache-Control: When Is Revalidation Needed?

ETag defines **how to check**; `Cache-Control` helps decide **when caches can reuse entries** and where they may be stored.

| Directive | Practical Meaning | Relation to 304 |
|---|---|---|
| `public` | Shared caches may store if other HTTP conditions allow | Suits truly public content |
| `private` | Must not store in shared caches; client's private cache may store | Can revalidate with ETag in browser |
| `max-age=60` | Representation is considered fresh for the specified duration per cache rules | Only needs revalidation when stale or client forces validation |
| `max-age=0` | Stored entry usually becomes stale immediately | Encourages revalidation before reuse |
| `no-cache` | **Allowed to store**, but must revalidate with origin before reuse | 304 is the common revalidation outcome |
| `no-store` | Instructs caches **not to store** request/response per applicable directive | Should not expect body reuse via 304 |
| `must-revalidate` | Once stale, cache must not reuse without successful revalidation per rules | Reduces serving stale data when revalidation fails |
| `s-maxage=300` | Sets freshness lifetime for shared caches | Lets CDN use a different policy than browsers |
| `immutable` | Fresh resource is considered unchanged at that URL | Suits hashed assets; typically reduces revalidation |

**Two common misconceptions:**

- `no-cache` **does not mean** "do not store in cache." It requires revalidating before reuse; it can lead to 304.
- `no-store` differs from `no-cache`: when the body is not stored, clients usually have no old content to combine with 304.

### 6.1. Example Policies by Endpoint Type

| Resource | Illustrative Header | Reason |
|---|---|---|
| Public `GET /api/articles/42` | `Cache-Control: public, max-age=60, must-revalidate` + ETag | Balances freshness and request volume |
| Public `GET /api/catalog` | `public, max-age=30, s-maxage=120` + ETag | CDN can hold longer than browsers if business allows |
| User data `GET /api/me` | `private, no-cache` + ETag if risk allows | Private cache only and must revalidate |
| Sensitive `GET /api/bank-accounts` | `no-store` | Do not store content; do not design 304 flows relying on cached bodies |
| Asset with content-hashed name | `public, max-age=31536000, immutable` | URL changes when content changes, allowing long caching |

TTLs are illustrative only. Choosing TTLs must reflect business requirements, mutability, staleness risk, cost, and client/CDN behavior.

### 6.2. Browser Cache vs. CDN Cache

```mermaid
flowchart LR
    B["Browser cache"] -->|"Conditional GET when needed"| E["CDN / shared cache"]
    E -->|"If CDN needs revalidation"| O["Origin REST API"]
    O -->|"304 or 200"| E
    E -->|"Can return 200 body from cache"| B
```

For example, the CDN sends `If-None-Match` to origin, receives 304, then combines the **body stored at the CDN** with updated metadata to return **200 with body** to the browser. Therefore, origin logging 304 **does not mean** the browser sees 304 in every case.

Conversely, the browser can also receive 304 directly from the CDN if the browser sends conditions, the CDN has enough info to evaluate them, and the resulting response is valid.

When a cache receives 304, it follows HTTP caching rules to **update metadata of the matching stored entry**. Headers such as `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location`, and `Vary` should be provided consistently with the corresponding 200 response where applicable. Never send a JSON body in a 304 response.

## 7. Vary, Content Negotiation, and Cache Key Design

REST APIs can return different representations of the same resource:

- JSON or XML depending on `Accept`.
- Vietnamese or English content depending on `Accept-Language`.
- Compressed or uncompressed representations depending on `Accept-Encoding`.

Example with an article supporting two languages:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Vary: Accept-Language
ETag: W/"article-42-vi-rev7"
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"title":"Giới thiệu REST API"}
```

Another request:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept-Language: en
```

```http
HTTP/1.1 200 OK
Vary: Accept-Language
ETag: W/"article-42-en-rev7"
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"title":"Introduction to REST APIs"}
```

If a cache ignores language, it may return a Vietnamese title to a client requesting English. `Vary` tells caches which request headers must be considered when selecting a stored response. CDNs may also have a **cache key policy**; align that policy with the variants the server actually returns.

Special care: for per-user/per-tenant private content, **never** enable shared caching just because an ETag exists. Cache decisions must consider authorization scope, `Cache-Control: private` or `no-store` depending on sensitivity, and never mix accounts under one cache key.

## 8. Implementation in Java/Spring MVC

Example of a public REST endpoint returning an article. Persistence and DTOs are assumed to exist; focus is conditional checking and setting headers. Code illustrates Spring MVC, `WebRequest.checkNotModified(...)`, and `ResponseEntity`.

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public class ArticleController {
    private final ArticleService articleService;

    public ArticleController(ArticleService articleService) {
        this.articleService = articleService;
    }

    @GetMapping(
        path = "/api/articles/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<ArticleDto> findById(
            @PathVariable long id,
            WebRequest request,
            HttpServletResponse response) {

        // Return only published articles; verify auth/state before checking ETag.
        ArticleDto article = articleService.getPublishedArticle(id);

        // Revision increments whenever returned representation changes.
        // Weak ETag suits semantic revalidation on GET/HEAD.
        String etag = "W/\"article-" + article.id()
                + "-rev" + article.revision() + "\"";

        long lastModifiedMillis = article.updatedAt().toEpochMilli();

        response.setHeader(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, must-revalidate"
        );

        // Spring evaluates HTTP preconditions and sets status/headers accordingly.
        // Can return 304 for GET/HEAD or 412 for other preconditions.
        if (request.checkNotModified(etag, lastModifiedMillis)) {
            return null; // Response already prepared by Spring; do not write body.
        }

        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModifiedMillis)
                .body(article);
    }
}
```

**Assumptions in this snippet:**

1. `ArticleService` and `ArticleDto` are project-defined types; the example assumes the DTO exposes `id()`, `revision()`, and `updatedAt()` (e.g., a Java record). Standard getters work too.
2. The endpoint serves **public content** with no differences by user, tenant, or negotiated headers. If language/format variants exist, select the matching representation and ETag for that variant, along with `Vary`.
3. `getPublishedArticle(id)` must return 404 appropriately if missing or unpublished; for private APIs, authenticate and authorize **before** checking cache conditions.
4. Revision must increment whenever representation content changes. If body changes occur without bumping revision, false 304s risk occurring; when needed, compute the validator over the normalized representation.
5. `WebRequest.checkNotModified` is Spring's API for evaluating HTTP conditions per framework semantics. Never hand-roll string checks like `if (header.equals(etag))`, which break easily on weak tags, tag lists, header precedence, and other HTTP preconditions.
6. `return null` is the pattern when Spring has already set the response status; do not replace it with `ResponseEntity.ok().body(null)`, which could return 200 with an empty body.
7. The example outlines only the HTTP and cache contract; production code also needs observability, authorization checks, serialization handling, service errors, and integration tests.

### 8.1. Why Use a Weak ETag in the Example?

The API describes article data revisions without promising that **every JSON byte** across all content coding variants is identical. A weak ETag expresses checking whether semantic content changed. If you need a strong ETag for `If-Match` when editing resources, design a consistent strong validator on the write path rather than emitting weak ETags on reads and treating them as strong.

### 8.2. Can We Optimize to Avoid Building the Full Body?

In the example, the service loaded ArticleDto before checking validators. For large resources or expensive serialization, you can:

1. Read lightweight metadata such as version/timestamp and verify authorization.
2. Compute the valid validator for the selected representation.
3. If the cache matches, return 304 without building the body.
4. Otherwise, load/serialize the body and return 200.

Ensure **no race** causes the ETag and body to come from two different revisions. Read via a consistent snapshot, appropriate transaction, or version checks. If metadata and payload disagree, a 200/304 response can poison caches.

## 9. Testing the API with curl and MockMvc

### 9.1. Manual Verification with curl

First fetch to get the ETag:

```bash
curl -i https://api.example.com/api/articles/42
```

Suppose the response contains:

```http
HTTP/2 200
etag: W/"article-42-rev7"
cache-control: public, max-age=60, must-revalidate
content-type: application/json

{"id":42,"title":"API Testing","revision":7}
```

Send conditional GET:

```bash
curl -i \
  -H 'If-None-Match: W/"article-42-rev7"' \
  https://api.example.com/api/articles/42
```

Expected result when there are no updates:

```http
HTTP/2 304
etag: W/"article-42-rev7"
cache-control: public, max-age=60, must-revalidate
```

If the article moved to revision 8, the expected response is **200 with the new body and ETag**. Never assume 304 simply because the client sent `If-None-Match`.

**Note on curl:** `curl` simply sends requests/prints responses per chosen flags and does not automatically maintain a full HTTP cache like a browser. These commands observe the **protocol**; combining 304 with an old body requires a cache/client with storage.

### 9.2. Testing 200 and 304 Branches with MockMvc

Illustrative test snippet assuming article `42` fixture data is at revision 7 with dependencies and Spring test config set up:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ArticleCacheIntegrationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void firstGetReturnsBodyAndValidator() throws Exception {
        mockMvc.perform(get("/api/articles/42"))
                .andExpect(status().isOk())
                .andExpect(header().exists(HttpHeaders.ETAG))
                .andExpect(jsonPath("$.id").value(42));
    }

    @Test
    void matchingEtagReturns304WithoutBody() throws Exception {
        mockMvc.perform(
                get("/api/articles/42")
                    .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-rev7\"")
            )
            .andExpect(status().isNotModified())
            .andExpect(content().string(""));
    }

    @Test
    void staleEtagReturnsCurrentRepresentation() throws Exception {
        mockMvc.perform(
                get("/api/articles/42")
                    .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-rev6\"")
            )
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.ETAG,
                    "W/\"article-42-rev7\""))
            .andExpect(jsonPath("$.revision").value(7));
    }
}
```

This is a **sample test using assumed fixtures**. Running it requires `ArticleService`, `ArticleDto`, test data, and Spring Boot/Spring MVC configured accordingly; never treat snippets as proof of executed tests.

### 9.3. A More Complete Test Matrix

| Test ID | Setup | Request | Expected Outcome |
|---|---|---|---|
| T-304-01 | Resource exists | Unconditional GET | 200, body, ETag, cache policy |
| T-304-02 | Client holds current ETag | GET + matching `If-None-Match` | 304, no body, required headers |
| T-304-03 | Resource has new revision | GET + stale ETag | 200, new body and ETag |
| T-304-04 | Has Last-Modified | GET + valid `If-Modified-Since`, unmodified since | 304 if no higher-precedence condition applies |
| T-304-05 | Both validators present | Stale ETag but timestamp yields "unmodified" | 200 per ETag condition |
| T-304-06 | Resource missing | GET + any ETag | 404, no bogus 304 |
| T-304-07 | Caller lacks permission | GET private resource + known ETag | No leak of content or cache state beyond authorization |
| T-304-08 | Two language variants | GET per `Accept-Language` | `Vary` and ETag prevent serving wrong language |
| T-304-09 | PUT with failing precondition | Stale `If-Match` or matching `If-None-Match` | 412, data not overwritten |
| T-304-10 | Cache lost its body | Unconditional GET after purging stored entry | 200, full body |
| T-304-11 | Multiple instances, same revision | Conditional GET across nodes | No random ETag changes across nodes |
| T-304-12 | HEAD on resource | HEAD + valid validator | Proper conditional response, no body |

Test **headers and body together**. A test suite that only asserts `status().isNotModified()` without checking an empty body or proper validator can still miss bugs.

## 10. Declaring in OpenAPI

At the contract level, API docs must tell consumers that the endpoint supports conditional requests and when 304 occurs.

Illustrative OpenAPI example:

```yaml
openapi: 3.0.3
info:
  title: Article API
  version: 1.0.0
paths:
  /api/articles/{id}:
    get:
      summary: View article by ID, supporting cache revalidation
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
        - name: If-None-Match
          in: header
          required: false
          description: ETag of the cached representation
          schema:
            type: string
        - name: If-Modified-Since
          in: header
          required: false
          description: Last modification date of the cached representation
          schema:
            type: string
      responses:
        '200':
          description: Returns current representation
          headers:
            ETag:
              schema:
                type: string
            Last-Modified:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: integer
                  title:
                    type: string
        '304':
          description: Validator matches; client reuses cached copy, no body
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '404':
          description: Resource not found
```

**Important note:** the `304` response declares no `content`, because it has no body. Never require clients to parse JSON on every protocol-level success response, since 304 must be handled through cache logic.

Some automated client generators do not fully support cache revalidation. In that case, the application must use an HTTP client or cache implementation capable of handling 304, or explicitly manage storing the body + validator and merging results.

## 11. Common Design Mistakes

### 11.1. Returning a JSON Body in a 304 Response

**Wrong:**

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"message":"Data unchanged"}
```

`304` must not carry a body. If you want to return a business message, choose another response per contract. For conditional GET, return only appropriate headers and end the message.

### 11.2. Using 304 to Report "No Data Found"

A search query returning an empty list can still be a **200** response with `[]` if defined by the contract. `404` fits when the target resource does not exist. `304` is only used when **revalidation conditions** match, never as a substitute for empty results.

### 11.3. ETag Does Not Change After Body Changes

If the version only increments on title edits while the API also returns tags, permissions, or other fields edited separately, the ETag goes stale. Clients will keep reusing cached JSON and miss updates. Validators must cover **the representation and variant being checked**, not just one convenient database column.

### 11.4. Attaching a Random ETag to Every Response

Generating a new tag on every GET means no revalidation ever matches. In multi-instance systems, use a deterministic versioning rule independent of process startup time.

### 11.5. Ignoring If-None-Match When If-Modified-Since Is Present

`If-None-Match` takes precedence over `If-Modified-Since` in typical conditional GETs. Hand-coding timestamp checks first can produce false 304s when the ETag has already changed.

### 11.6. Letting Shared Caches Store Private Resources

ETags are not access control. Caching `GET /api/me` by URL in a shared CDN can mix data across accounts. Use `private` or `no-store` depending on sensitivity, enforce authorization before cache conditions, and design cache keys/`Vary` per contract.

### 11.7. Returning 304 When the Client Has No Stored Entry

An app manually sets `If-None-Match` after purging its cached body, then fails to handle 304 to refetch the full copy. Manage body and validator lifecycles consistently; on a true cache miss, send an unconditional GET.

### 11.8. Trying to Protect PUT with a Weak ETag

Weak comparison works for `If-None-Match` on GET/HEAD; `If-Match` uses strong comparison. Using weak tags for optimistic locking without understanding the difference can cause unexpected 412s or broken preconditions.

### 11.9. Misinterpreting HEAD and Intermediate Cache Statuses

HEAD has no body; 304 also has no body. When a CDN revalidates with origin and receives 304, it can serve its cached body under a 200 response to another client. Analyze the exact **layer emitting the status** instead of guessing from a single log.

### 11.10. Treating 304 as a Cure-All for Performance

304 still costs a round trip; generating validators may require database queries and auth checks. For large or rarely updated resources, proper freshness policies, ETags from stable metadata, and CDNs help. Yet if an API runs expensive DB queries before comparing ETags, CPU savings may disappoint.

## 12. Designing Cache and 304 Decisions

When reviewing a REST endpoint, answer in order:

1. **Is the resource cacheable?** Public content, personalized, tenant-scoped, or sensitive data?
2. **How fresh must it be?** Can users tolerate seconds/minutes of staleness or must every access revalidate?
3. **What varies the representation?** URI, query, language, Accept, content coding, user?
4. **Where does a reliable validator come from?** Revision/updatedAt, snapshot, body fingerprint, cross-node consistency?
5. **Who holds the cache?** Browser, mobile app, proxy, CDN; are `Vary` and cache keys aligned?
6. **Is returning 304 safe?** Were authorization and resource existence/state checked first?
7. **What happens when the version changes?** Are body, ETag, and metadata returned consistently?
8. **How is effectiveness measured?** Cache hit/revalidation rate, bandwidth saved, origin load, p95 latency, stale data rate, and auth errors.

Example decisions for a public documentation API:

| Decision | Sample Option | Reason / Trade-off |
|---|---|---|
| Cache policy | `public, max-age=60, must-revalidate` | Fast re-reads while still revalidating after 60 seconds |
| Validator | Weak ETag from content revision + locale | Independent of compression bytes; requires proper revision tracking |
| Fallback validator | Last-Modified | Compatible with older clients, less accurate for rapid edits |
| Cache key | URL + language matching `Vary` | Prevents serving the wrong language |
| Security | Only published articles in shared cache | Keeps sensitive data out of CDN |
| Verification | 200 -> 304 -> 200 after update | Verifies body, headers, and consistency |
| Monitoring | 304 rate, origin bandwidth, error rate | Evaluates real gains; high 304 rate alone does not guarantee optimal latency |

## 13. Comprehensive Practice

### Exercise A — Analyzing a Response Sequence

A client receives:

```http
HTTP/1.1 200 OK
ETag: "product-7-v3"
Cache-Control: max-age=0, must-revalidate
Content-Type: application/json

{"id":7,"price":120000}
```

Then sends:

```http
GET /api/products/7 HTTP/1.1
If-None-Match: "product-7-v3"
```

Explain:

1. While the product stays at version 3, what should the server return and is there a body?
2. If the price changes to 125000 but the server keeps the old ETag, what bug does the client experience?
3. If the product is deleted, should the server return 304?
4. If the resource belongs privately to one tenant, how must the cache policy and authorization change?

### Exercise B — Condition Precedence

Suppose a resource has current ETag `W/"news-v9"` and `Last-Modified` at 08:00 GMT. The client sends `If-None-Match: W/"news-v8"` together with `If-Modified-Since` at 09:00 GMT on the same day.

Determine what status to return for GET and explain **why the timestamp condition is not used to return 304**.

### Exercise C — Designing a Spring Endpoint

Design `GET /api/catalog/items/{id}`:

- Public cache for 30 seconds.
- Each representation has a revision and Last-Modified.
- GET with matching `If-None-Match` returns 304.
- GET with stale ETag returns 200 with new JSON.
- Users lacking permission to read internal catalog items must not learn version details of that resource.

Write controller/service pseudocode, OpenAPI responses, and at least six test cases, including a test ensuring 304 **has no body**.

### Exercise D — CDN and Observability

A CDN sends a conditional GET to origin and receives 304, yet a user in a browser sees 200 with JSON. Diagram the data flow and answer:

1. On which network segment did the 304 occur?
2. Where did the JSON come from?
3. Which header determines whether the cache is still fresh?
4. When content is user-specific, what must change to avoid shared caching?

## 14. Review Checklist for Status Code 304

- [ ] Use 304 only for conditional GET/HEAD when HTTP conditions match.
- [ ] 304 responses have no body, never masquerading as JSON or a redirect.
- [ ] 200 includes body, ETag/Last-Modified, and Cache-Control when the API supports caching.
- [ ] When both If-None-Match and If-Modified-Since are present, precedence is handled properly.
- [ ] Strong/weak ETags are used for their intended purposes, especially compared with If-Match.
- [ ] Validators change when the corresponding representation changes; never randomized across instances.
- [ ] Cache keys and Vary match all header/query variants the server actually returns.
- [ ] Resource existence, authentication, and authorization are checked before deciding 304.
- [ ] Personal/sensitive data is never stored in shared caches beyond permitted policies.
- [ ] Clients only reuse 304 when holding a valid cached entry; if the body is lost, refetch 200.
- [ ] Test 200 -> 304 -> 200 after update, 404, 412, and HEAD where applicable.
- [ ] Logs/metrics track caching behavior without leaking tokens, sensitive ETags, or personal data.

## 15. Key Takeaways

**HTTP 304 Not Modified** returns no new content: it confirms that the representation the client/cache already holds **can still be reused** under the submitted conditions. The mechanism relies on `ETag`/`Last-Modified` and `If-None-Match`/`If-Modified-Since`; `Cache-Control` governs when revalidation is needed and which caches may store entries.

When designing REST APIs, distinguish 304 from 200, 204, and 412, ensure ETags match representations/variants, enforce access control before conditional responses, and test both body and headers. A solid implementation cuts unnecessary bandwidth while preserving **data correctness, security, and a clear HTTP contract**.
