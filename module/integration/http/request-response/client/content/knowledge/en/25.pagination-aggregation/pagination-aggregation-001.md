# Offset Pagination, Cursor Pagination, and the Link Header

An integration application needs to sync 100,000 orders from a partner API into a data warehouse. The API returns at most 100 orders per request. If you only fetch the first page and assume syncing is done, the system misses data; if you keep incrementing **offset** over a mutating dataset, an order may be read twice or skipped. If the API returns **nextCursor** yet the client increments pages as if using offset, the sync breaks. If the API returns the next-page URL in the **Link header**, the client must read, parse, and validate that URL before calling it, avoiding wrong link relations, token leaks, or SSRF.

**Pagination** is the practice of splitting a result set into bounded-size units. **Aggregation** is how the application consumes and combines those pages into a logical outcome: a list, summary metrics, records fed into a pipeline, or checkpointed updates. Pagination is not merely swapping page numbers; it directly involves **stable ordering, data consistency, memory, timeouts, retries, rate limits, tenant identity, and network safety**.

This lesson belongs to the **Pagination and Aggregation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on building reliable Java HTTP clients—URIs, headers, methods and responses, authentication, timeouts, retries, connection pooling, observability, and testing abnormal networks—using JDK HttpClient and Spring RestClient/WebClient. This lesson dives into **offset pagination, cursor pagination, and the Link header**; examples use illustrative JSON APIs and clearly distinguish what HTTP standards specify from what partner APIs define themselves.

After this lesson, you will be able to:

1. Distinguish **offset/limit**, **page/size**, **cursor/token**, and **hypermedia Link rel=next**.
2. Explain why offset does not guarantee zero duplicates or omissions if data is inserted/deleted during traversal.
3. Apply **stable ordering**, **unique tie-breakers**, snapshots/watermarks, and cursor/keyset pagination in the right context.
4. Read the **Link header** per RFC 8288, distinguish link relations, and avoid parsing via blind comma splitting.
5. Build a JDK HttpClient loop with page caps, deadlines, body-size caps, rate limits, and next-page validation.
6. Implement controlled pagination with **Spring RestClient/WebClient**, streaming, and backpressure.
7. Design **bounded-memory** aggregation, deduplication/idempotency, checkpoints, and resume.
8. Distinguish **HTTP errors** from **end-of-pages**, handling 429/Retry-After, 5xx, and expired tokens/cursors.
9. Test pagination using MockWebServer/WireMock, including mutating data, empty pages, cursor loops, and invalid-host Link headers.

> **Scope and assumptions:** Java 17+; Spring Framework 6.x in Spring examples; Jackson 2.x for JSON where used; certain APIs or headers depend on HTTP transport version. Hosts such as **api.example.com** are illustrative domains. **offset, page, limit, nextCursor, hasMore** are not mandatory HTTP JSON/query names: always check the actual contract of each upstream. Never log access tokens, cursors, or URLs containing secrets.

## 1. Pagination Is a Data Contract, Not Just an HTTP Loop

An API might return:

~~~http
GET /v1/orders?limit=3&offset=0 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"o1"},{"id":"o2"},{"id":"o3"}],"total":15}
~~~

This is only the **first page**. The client must know how to obtain the next page, when to stop, and whether the results are consistent.

### 1.1. Four Easily Confused Concepts

| Concept | Example | Who Defines It? |
| --- | --- | --- |
| **Page size** | limit=100 or size=100 | API contract; may have a max size. |
| **Page position** | offset=200, page=3 | API offset/page contract. |
| **Continuation token** | nextCursor=opaque-token | Server-issued; client usually just sends it back. |
| **Next link** | Link: ...; rel="next" | HTTP link representation per RFC 8288; URL/semantics defined by API. |

These mechanisms **can coexist**: one server returns a Link header whose URL contains **cursor=...**; another API returns **nextCursor** in the JSON body without Link. Never assume an endpoint supports every pagination style just because it supports HTTP GET.

### 1.2. Mandatory Questions Before Coding

1. Is pagination **zero-based or one-based** (`page=0` or `page=1`)?
2. Does offset represent **skipped record count** or page index?
3. Does the server enforce a **max limit** and can it return fewer than limit?
4. Is the **ORDER BY** order stable and unique?
5. When is traversal considered finished: empty items, `hasMore=false`, `nextCursor=null`, missing `Link rel=next`, or `total`?
6. Is there **snapshot consistency** or only a live view?
7. Can responses change between calls? Are there idempotency, dedup keys, and update timestamps?
8. Does the cursor/Link have expiration, tenant/scope binding, or retry permission?
9. Are there rate limits/`Retry-After`, quotas, a max-page cap, and an overall deadline?
10. If the job is interrupted, what checkpoint suffices to resume without losing or duplicating data?

### 1.3. Defining Correctness

In a sync job, "iterating all pages" is not enough. You must define:

- **Completeness:** every record belonging to the target snapshot/sync point was retrieved.
- **Uniqueness:** no unintended duplicate business side effects.
- **Ordering:** results follow the contract's required order, if needed by business logic.
- **Consistency:** do you know **which point in time** the data represents?
- **Resumability:** if page 37 fails, can you resume safely from a checkpoint?
- **Bounded resources:** memory, requests, time, and concurrency are all capped.

Live pagination APIs without snapshots may **not guarantee absolute completeness under concurrent writes**. The client must reflect this limitation rather than writing comments claiming "exactly-once guaranteed" just because all pages were looped.

## 2. Offset Pagination: limit, offset, and page/size

**Offset pagination** lets the client request skipping the first N elements in the server's chosen order and returning L elements:

~~~text
GET /v1/orders?limit=50&offset=0    -> items 1..50
GET /v1/orders?limit=50&offset=50   -> items 51..100
GET /v1/orders?limit=50&offset=100  -> items 101..150
~~~

An equivalent API might use **page=0&size=50** or **page=1&size=50**. Always verify the index base: `offset=page*size` **applies only to zero-based pages**; one-based uses `offset=(page-1)*size` per contract.

### 2.1. Equivalent SQL and Mandatory ORDER BY

~~~sql
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

Without an explicit **ORDER BY**, row ordering is not guaranteed by SQL; offsets across separate requests can return unstable sets even if data barely changed. **ORDER BY created_at DESC** alone is also insufficient when multiple orders share the same `created_at`: add unique **id** as a tie-breaker.

For an HTTP client, you cannot force SQL `ORDER BY` if the API does not support it. Rely on the endpoint's contract guaranteeing sort order, or pass **sort=createdAt:desc,id:desc** using the API's syntax when supported.

### 2.2. Advantages of Offset

- Easy to understand, implement, and debug.
- Supports **random access** to page n if supported by the server.
- Suits small, rarely changing result tables or **locked snapshots**.
- Easy to display "page 2/20" if `total` is trustworthy and pagination targets a UI.

### 2.3. Performance Drawbacks with Large Offsets

In SQL queries, **OFFSET 1,000,000 LIMIT 100** may force the database to scan, sort, or skip huge numbers of rows before returning 100 rows, depending on query/index/engine. Cost typically grows with deep offsets; do not assume every database slows down identically, so benchmark in practice.

If an API offers only offset, you can:

- Cap page size at the contract maximum.
- Run incremental sync via **updatedSince** or API-provided time windows.
- Split the dataset by fixed partitions if supported by upstream.
- Use snapshot or export jobs for large bulk downloads.
- Stop when hitting budgets instead of pulling millions of pages indefinitely.

### 2.4. Offset Can Skip or Duplicate Data

Suppose results are ordered **newest first**, `limit=3`:

<text strong size="sm">At page 1</text>

~~~text
Offset 0: [F, E, D]  | Remaining records: [C, B, A]
~~~

Immediately afterward, the server inserts **G** at the head:

~~~text
Full list: [G, F, E, D, C, B, A]
Offset 3: [D, C, B]   => D is read twice; G may remain unread.
~~~

If a record is deleted or reordered between pages, the client can also **skip** elements. Post-download deduplication cleans up duplicate output, yet **cannot recover records missed** due to a shifting window.

### 2.5. Offset Stop Conditions

Common contracts:

~~~text
Body:
  items = [...]
  total = 1560
  offset = 100
  limit = 100
~~~

You can stop when:

- The API explicitly provides **hasMore=false**.
- The API returns **nextOffset=null** per contract.
- A stable snapshot exists and **offset + count >= total** under snapshot total semantics.
- The API specifies that an empty page marks the end.

Never assume **items.size() < requestedLimit** always means the last page if the API uses **server-side throttling, post-pagination filtering, or page caps** that make intermediate pages shorter. Use that condition only when explicitly stated by contract. Conversely, when an API states "short page is final," avoid making a redundant request for an empty page.

### 2.6. Overflow and Size-Mismatch Risks

Offset and limit are non-negative numbers with upper bounds. Avoid:

~~~java
int offset = page * pageSize; // overflows if page is very large
~~~

Use **long** and **Math.multiplyExact()**; also cap the job's **max pages/records**. When the server caps limit below `requestedLimit`, the client must use the **contract-defined next offset**, typically based on returned row count or server-provided `nextOffset`, rather than jumping over data on wrong assumptions.

## 3. Cursor Pagination: Continuation Tokens Instead of Skipped Rows

**Cursor pagination** requires the client to send a server-provided token to retrieve the next page. Illustrative response:

~~~http
GET /v1/orders?limit=3 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [{"id":"F"},{"id":"E"},{"id":"D"}],
  "nextCursor": "opaque-page-token-1"
}
~~~

Next request:

~~~http
GET /v1/orders?limit=3&cursor=opaque-page-token-1 HTTP/1.1
Host: api.example.com
~~~

**Cursors are opaque to the client** unless the provider officially defines an interpretation. Do not Base64-decode and edit sort keys, do not increment cursor values yourself, and do not assume it is a page index. APIs may encode UUIDs, signed tokens, snapshot bookmarks, encoded offsets, or keyset markers as cursors.

### 3.1. Keyset Pagination Often Backs Cursors

A common cursor implementation uses the **sort key values** of the last item. Given `ORDER BY created_at DESC, id DESC`:

~~~sql
-- First page:
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;

-- Next page, marker is (last_created_at, last_id):
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

The **less-than** condition fits **DESC** ordering for non-null values and sort keys like this example; for `ASC` sorting, nullable fields, or different collations, design the predicate accordingly. DBs supporting **row value comparisons** can use tuple predicates, provided ordering, tie-breakers, null behavior, and indexes are tested.

An index aligned with the tenant filter and sort keys can make cursor seeking faster than deep offsets, depending on the database and query plan.

### 3.2. Cursors and New Inserts

After page 1 `[F,E,D]`, the cursor marks **after D**. If the server inserts a new G before F, the next keyset page still fetches `[C,B,A]` (assuming older data/ordering keys stay unchanged), avoiding the duplicate D caused by offset shifting. However, the new G will **not appear in the current scan chain**. This is not necessarily a bug: a cursor scan can represent a directional traversal from a starting point.

If rows are updated to change their sort keys, deleted, or backfilled, **cursor pagination does not automatically guarantee snapshot-consistent exactly-once**. Complete syncing requires snapshot tokens or fixed cutoffs, change feeds, versioning, or contract-appropriate reconciliation.

### 3.3. Cursors Must Be Bound to Query Context

A valid cursor can depend on:

- Tenant/user/principal and authorization scope.
- Endpoint resource collection.
- Filters such as `status`, `updatedSince`, date range.
- Sort order and unique tie-breaker.
- Page size or server configuration.
- Snapshot ID / consistency level.
- Expiration, key rotation, and server state.

**Never take tenant A's cursor and send it in tenant B's request**, regardless of whether the API returns data or a 400 error. A secure server should validate cursor scope, signature/encoding, and permissions; the client must still manage checkpoints in the right context.

### 3.4. Do Not Treat Cursors as Non-Sensitive Data

A cursor may contain or allow inferring internal information, identifiers, snapshot references, or act as a **bearer-like capability**. Never log raw cursors, put them in metric labels, or paste them into public support tickets. If a URL includes a cursor in the query, request URL logs/traces must redact the query. When correlation is needed, generate an opaque short identifier in the application rather than hashing cursors casually without a security review.

### 3.5. Expired Cursors

An API may reject a continuation token with **400 invalid_cursor**, **410 Gone**, or another contract-defined code. Do not automatically "fix" this by restarting from page 1 and **appending everything** to old output; that easily creates duplicates and missing data. Instead:

1. Classify cursor expiration/invalidation per the API error schema.
2. Stop the current scan or start a **new versioned scan** per business policy.
3. Reconcile already-processed records via stable IDs/versions and idempotent upserts.
4. If the API supports checkpoints/snapshots, resume using the appropriate token.
5. Record status **partial/incomplete**; never falsely report scan completion.

### 3.6. Cursors Do Not Necessarily Support Jumping to Arbitrary Pages

Offset/page numbering fits random-access UIs. Cursors may only allow **next/previous** chaining without knowing total page counts or arbitrary positions. UIs backed by cursors should render "Next/Previous" using received tokens rather than fabricating nonexistent `page=999` links.

## 4. HTTP Link Header: Navigating via Link Relations

**Link** is an HTTP response header describing **links** related to the response, specified by **RFC 8288 — Web Linking**. Pagination APIs may return one or more links with relations **next**, **prev**, **first**, and **last**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?limit=50&cursor=next-opaque>; rel="next"
Link: </v1/orders?limit=50&cursor=prev-opaque>; rel="prev"

{"items":[{"id":"o50"}]}
~~~

**The Link header is not exclusively a pagination header**. It is also used for relations like `canonical`, `describedby`, `alternate`, or others. The client must look specifically for **rel="next"** and follow it only when permitted by the API contract.

### 4.1. Structure of a link-value

~~~text
Link: <URI-reference>; rel="next"; type="application/json"
      |             | |        |
      link target    | relation target attribute
                     parameter separator
~~~

- **URI-reference** is enclosed in angle brackets **<...>**, and can be an absolute or relative URI.
- **rel** is the relation type, and may contain a space-separated list of relation types inside the quoted rel value.
- **type** and other link parameters are metadata only; they do not guarantee the response always carries that Content-Type.
- One Link header field may hold multiple comma-separated link-values per header syntax.
- A response may contain **multiple Link header field lines**; HTTP header APIs may return multiple values or a combined value.

Combined example:

~~~http
Link: <https://api.example.com/v1/orders?offset=50>; rel="next", <https://api.example.com/v1/orders?offset=0>; rel="first"
~~~

### 4.2. Never Parse by Splitting on Commas

A URL or quoted parameter can contain commas; a header can contain escaping and multiple parameters:

~~~http
Link: </v1/orders?tags=a,b>; rel="next"; title="Orders, continued"
~~~

If code uses **header.split(",")**, it can split inside both the URI and the quoted string, corrupting the URL. Parse using an RFC 8288-compliant library or a lexer/state machine aware of **angle brackets**, **quoted strings**, escapes, and separators. Never assume every comma ends a link.

### 4.3. Resolve Relative URIs Against the Response URI

Suppose the current request is:

~~~text
https://api.example.com/v1/orders?limit=50&offset=0
~~~

And it receives:

~~~http
Link: <?limit=50&offset=50>; rel="next"
~~~

The client must resolve the target against the **effective context URI** determined by Link and request semantics. For links without a special **anchor**, typically resolve **relative to the current response's URL**, not against the **initial base URL of the entire job** and never via raw string concatenation.

~~~java
URI current = URI.create(
        "https://api.example.com/v1/orders?limit=50&offset=0");
URI resolved = current.resolve(
        URI.create("?limit=50&offset=50"));
~~~

If the server changed paths on a prior hop, use the response's actual context. Never hardcode the first page's URL as the base for all relative Links.

### 4.4. `rel` Is a Relation, Not a Fixed Position

Do not grab the **first link** as `next`, because link-value order is not guaranteed:

~~~http
Link: </orders?cursor=start>; rel="first", </orders?cursor=z>; rel="next"
~~~

Search for the **next relation** after parsing, verify there is **exactly one** `next` per API contract, and then validate the target. If two conflicting `next` Links appear or unsupported anchors/contexts appear, **fail closed** instead of picking arbitrarily.

### 4.5. What Does Missing rel=next Mean?

If the API contract states **no Link rel=next when pages end**, absence is a stop condition. However, **absence of Link is not a universal guarantee** of complete results: some APIs put `nextCursor` in the JSON body, proxies may strip headers, or an endpoint may return a single page on a bad query. Succeed and stop only when contract, status, body, and pagination metadata align.

### 4.6. Link Header vs. HTTP Location

| Header | Typical Semantics | Does HTTP Client Auto-Follow? |
| --- | --- | --- |
| **Location** in 301/302/303/307/308 | Redirects request to a new URI. | Possibly, depending on `followRedirects` policy. |
| **Link rel=next** in 200 | Related next page; client explicitly fetches. | Normally **not auto-followed** like a redirect. |
| **Content-Location** | Identifier related to representation, not next page. | Not used as next. |

Do not enable **automatic HTTP redirects** expecting the HTTP client to walk **Link** headers; Link navigation is **application logic** requiring its own security policy.

## 5. Comparing Offset, Cursor, and Link

| Criterion | Offset/Page | Cursor/Keyset | Link rel=next |
| --- | --- | --- | --- |
| **Page addressing** | Integer/page index. | Continuation token. | Server-provided URI target. |
| **Client computes next position?** | Yes, if specified by contract. | Usually **no**, must use server token. | **Never fabricate**, follow issued and validated URL. |
| **Jump to page N** | Usually supported. | Usually not. | Depends on link relations/contract. |
| **Cost at deep pages** | May grow due to large `OFFSET`. | Keyset can seek efficiently with index. | Depends on whether backend uses offset or cursor. |
| **Data changes between requests** | Prone to duplicates/skips from window shift. | Keyset more stable under inserts before marker, still has limits. | Depends on underlying mechanism behind Link. |
| **Total count** | Common, though optional. | Often absent or expensive. | Link does not define totals. |
| **Termination** | `total`/empty/`hasMore` per API. | Null/absent `nextCursor` or `hasMore=false` per API. | Absence of `rel=next` if specified by contract. |
| **Specific security risks** | Huge offsets overloading DB; query injection. | Token leak/expiry/wrong tenant. | Cross-origin next URL / SSRF / credential leakage. |
| **Crash resume** | Offset checkpoint; drifts on live data. | Cursor checkpoint while still valid. | Next-URL checkpoint while still valid and permitted. |

**Link is not mutually exclusive with cursor**: an API can return `Link rel=next` carrying query **cursor=opaque-token**. Saying "the API supports Link pagination" still leaves open whether it traverses via offset, cursor, snapshot, or something else.

## 6. Consistency and Sort Keys: Prerequisites for Accurate Aggregation

### 6.1. Stable Ordering Is Not a Snapshot

An endpoint with `ORDER BY created_at DESC, id DESC` gives results a **deterministic order** at a given instant. However, if data changes during the scan, two requests can still see two different versions of the set. **Stable sorting does not create a transaction snapshot across HTTP requests.**

For example, a server might provide:

~~~text
GET /v1/orders?snapshot=2026-12-01T00:00:00Z&limit=100
GET /v1/orders?snapshot=2026-12-01T00:00:00Z&cursor=...
~~~

This is an **illustrative hypothetical contract**, not standard syntax. If a provider offers snapshot tokens/consistent reads, pass the same snapshot across all pages and retain it until completion. If unsupported, accept consistency semantics and reconcile.

### 6.2. High-Watermark for Incremental Sync

One strategy locks an **upper bound** at job start:

~~~text
Start:
  watermark = latest committed updatedAt/sequence at server

Scan:
  WHERE updatedAt <= watermark
  ORDER BY updatedAt ASC, id ASC
  Cursor = (lastUpdatedAt, lastId)

Next run:
  scan changes newer than previous completed watermark
~~~

A **server-issued** mark is more trustworthy than reading the local wall clock and treating it as a transaction snapshot. If backdated updates, clock skew, or delayed writes can happen, timestamp upper bounds alone do not guarantee completeness; use overlap windows, stable sequences/change feeds, or reconciliation per API semantics.

### 6.3. Deduplication Does Not Fix Every Consistency Bug

Deduplicating by **order.id** prevents saving the same order twice, yet if an order appears across pages with updated content, you must decide which version wins. Typically:

~~~text
record identity: tenantId + orderId
record version: updateSequence or updatedAt + reliable tie-breaker
write mode: upsert-if-newer or compare-and-set
~~~

Using only a `HashSet` of IDs causes the client to **ignore newer updates** for a record seen on an earlier page. Deduplication must match business requirements: exactly-once side effects differ from latest-state upserts.

### 6.4. "Exactly Once" Rarely Comes for Free

HTTP page GETs can be retried; the client can crash **after writing data yet before committing the checkpoint**. Upon restart, the same page is read again. Thus practical designs usually target:

- **At-least-once delivery** from API pagination/worker.
- **Idempotent upsert** at the destination by stable identity/version.
- **Atomic checkpointing** with processed state when infrastructure supports it.
- **Reconciliation** for missed updates and deleted records.

If an API offers a snapshot or change feed with its own exactly-once contract, leverage it while proving end-to-end conditions—not merely because it is named "cursor."

### 6.5. Snapshots Exclude Records Created After the Cutoff

A consistent snapshot at time T prevents window shifting during the scan, yet **excludes** new records created after T. This is expected when the job means "sync state as of T"; another run or change feed handles subsequent updates. Never equate "not seeing post-T data" with a pagination bug.

## 7. Sample API Contracts for Implementing a Safe Page Reader

To keep Java code free of mixed assumptions, we define two **explicitly illustrative** APIs without claiming every partner returns identical JSON.

**Offset API:**

~~~http
GET /v1/orders?limit=2&offset=0 HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-token

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "A", "amountCents": 1500},
    {"id": "B", "amountCents": 3200}
  ],
  "nextOffset": 2
}
~~~

The last page has **nextOffset:null**. Assume **nextOffset is server-computed and strictly increasing**, rather than client-computed when filters apply. An empty response whose `nextOffset` still advances can be valid if the server filters items; the server contract must specify whether that occurs.

**Cursor API:**

~~~http
GET /v1/orders?limit=2 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [{"id":"A","amountCents":1500}],
  "nextCursor": "cursor-for-page-two",
  "hasMore": true
}
~~~

The last page has **hasMore:false** and **nextCursor:null**. Token consistency, tenant binding, and expiry must be published by the server.

### 7.1. Separating Three Responsibilities in Code

~~~mermaid
flowchart LR
    A["Page transport: HTTP, TLS, headers, timeout"] --> B["Page decoder: JSON schema and validation"]
    B --> C["Paginator: next offset/cursor/link, limits"]
    C --> D["Aggregation sink: upsert, checkpoint, dedup"]
    C --> A
~~~

- **Transport** sends only one GET to an approved URI, reads bounded responses, and classifies statuses.
- **Paginator** decides next-page tokens/URIs, max pages, repeated positions, and overall deadlines.
- **Aggregation sink** processes items/pages, deduplicates or upserts, and commits checkpoints.

Never build one giant method that parses Link headers, retries endlessly, holds 100,000 records in a List, and mints Bearer credentials. Separating responsibilities lets you test each boundary.

### 7.2. A Shared JDK HTTP Transport Rejecting Oversized Bodies

Example depends on **Jackson databind** and uses **JDK HttpClient** with automatic redirects disabled:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PageHttp {
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private final ObjectMapper json = new ObjectMapper();

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public <T> T getJson(
            URI uri, String token, Class<T> type, Duration budget)
            throws Exception {
        // Address built from approved API base URL
        // or validated by outbound URL policy.
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || !"api.example.com".equalsIgnoreCase(
                        uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null) {
            throw new SecurityException("Page origin denied");
        }
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("No time budget");
        }
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(budget)
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                // 3xx, 401, 403, 429, 5xx...:
                // do not parse HTML login/error into a Page.
                throw new IllegalStateException(
                        "Page HTTP status " + response.statusCode());
            }
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(java.util.Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IllegalStateException(
                        "Unexpected content type");
            }
            byte[] payload = body.readNBytes(MAX_BODY_BYTES + 1);
            if (payload.length > MAX_BODY_BYTES) {
                throw new IllegalStateException(
                        "Page response too large");
            }
            return json.readValue(payload, type);
        }
    }
}
~~~

**Important limitation:** `readNBytes` bounds RAM usage in this example, and **try-with-resources** closes the stream even on abnormal HTTP statuses. However, **`HttpRequest.timeout` with `BodyHandlers.ofInputStream()` does not guarantee that reading the body after `send` returns the `InputStream` will be aborted on the overall deadline**. Production code needs an additional **read/response timeout or watchdog/cancellation covering full body consumption**, connection/pool timeouts, header size limits, and JSON decoder limits. Never write "just setting `request.timeout` guarantees bodies never hang."

`ObjectMapper` here assumes a fixed JSON schema; if the API has polymorphism, extra record fields, or Java time types, configure Jackson accordingly. **Never** include raw error bodies or Bearer tokens in exceptions or logs. For HTTP 429/503, a higher layer must apply `Retry-After`/backoff/budgets; this helper intentionally **omits retries** to prevent double retries.

### 7.3. Page DTO Records

~~~java
import java.util.List;

public record Order(String id, long amountCents) {}

public record OffsetOrderPage(
        List<Order> items, Long nextOffset) {}

public record CursorOrderPage(
        List<Order> items, String nextCursor, Boolean hasMore) {}
~~~

The example assumes each record's **id** is non-null and unique per tenant, and **nextOffset/nextCursor** follow the stated null semantics. Java records do not enforce business constraints; the paginator must still reject null/blank IDs, duplicate positions, non-progress, and abnormal responses.

**Note when placing into a Java project:** The three **public record** declarations above illustrate three DTOs; place each public record in **its own `.java` file** in the same package (or adjust visibility to match your source structure). With `nextOffset=null` signaling the end, a JSON schema validator must distinguish **a field actually returned as null** from **a field omitted due to a malformed response** if the contract requires the key's presence. Never rely on Jackson's default null to silently treat a response missing metadata as the final page.

## 8. JDK HttpClient: Bounded Offset Loop

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

public final class OffsetOrderReader {
    private static final int LIMIT = 100;
    private static final int MAX_PAGES = 500;
    private static final int MAX_RECORDS = 50_000;
    private final PageHttp pageHttp;

    public OffsetOrderReader(PageHttp pageHttp) {
        this.pageHttp = pageHttp;
    }

    public void scan(String token, Consumer<Order> sink)
            throws Exception {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();
        long offset = 0L;
        long count = 0L;
        Set<Long> visited = new HashSet<>();

        for (int page = 0; page < MAX_PAGES; page++) {
            if (!visited.add(offset)) {
                throw new IllegalStateException(
                        "Offset cycle or non-progress");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }

            URI uri = URI.create(
                    "https://api.example.com/v1/orders?limit="
                    + LIMIT + "&offset=" + offset);
            OffsetOrderPage response = pageHttp.getJson(
                    uri, token, OffsetOrderPage.class,
                    Duration.ofNanos(remaining));

            List<Order> items = response.items();
            if (items == null || items.size() > LIMIT) {
                throw new IllegalStateException(
                        "Invalid page item count");
            }
            for (Order item : items) {
                if (item == null || item.id() == null
                        || item.id().isBlank()) {
                    throw new IllegalStateException(
                            "Invalid order identity");
                }
                if (++count > MAX_RECORDS) {
                    throw new IllegalStateException(
                            "Record budget exceeded");
                }
                sink.accept(item); // e.g., idempotent upsert
            }

            Long next = response.nextOffset();
            if (next == null) {
                return; // API contract: null means last page
            }
            if (next <= offset) {
                throw new IllegalStateException(
                        "Non-monotonic nextOffset");
            }
            offset = next;
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 8.1. Why a Sink Instead of Collecting Everything into a List?

~~~java
reader.scan(token, order -> repository.upsertIfNewer(order));
~~~

**repository** is an application component assumed to expose an upsert API designed for business identity/version. With **Consumer<Order> sink**, the scanner does not accumulate every record; memory depends mainly on **one page's size**, Jackson payloads, and downstream buffers. If the sink is an unbounded `List::add`, it turns back into unbounded aggregation—the bug lies in the consumer, not just the scanner.

### 8.2. When Does the Code Stop?

Only when **nextOffset==null** per the specific contract. It **does not rely on** `items.size()` being less than `LIMIT`. Returning `nextOffset=offset` or repeating an offset is treated as an error, preventing infinite loops. If the server returns an increasing `nextOffset` with an empty page, this example continues; a production policy can add **max consecutive empty pages** if the API lacks liveness guarantees.

### 8.3. When Not to Use This Offset Loop?

Do not copy this as-is when the API only uses **page=1** without `nextOffset`, or returns snapshot totals. In those cases redefine page positioning and stop conditions; also avoid using **offset** as a durable checkpoint if data continuously mutates without a snapshot.

### 8.4. Error and Deadline Management

The example distinguishes **scan deadline** from HTTP status errors. However, the overall deadline is only checked **before each send**; if stream body reading or the sink is slow, bounding that requires an **orchestrator-level deadline/watchdog**. For DB-writing sinks, give each batch its own timeout and transaction scope; never stretch one database transaction across all 500 HTTP requests.

## 9. JDK HttpClient: Opaque Cursors and Cycle Checks

Using the same `PageHttp` and `Order` DTO:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

public final class CursorOrderReader {
    private final PageHttp http;
    private static final int MAX_PAGES = 500;
    private static final int LIMIT = 100;

    public CursorOrderReader(PageHttp http) {
        this.http = http;
    }

    public void scan(String token, Consumer<Order> sink)
            throws Exception {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();
        String cursor = null;
        Set<String> observedCursors = new HashSet<>();

        for (int page = 0; page < MAX_PAGES; page++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }

            String query = "?limit=" + LIMIT;
            if (cursor != null) {
                query += "&cursor=" + URLEncoder.encode(
                        cursor, StandardCharsets.UTF_8);
            }
            URI uri = URI.create(
                    "https://api.example.com/v1/orders" + query);
            CursorOrderPage response = http.getJson(
                    uri, token, CursorOrderPage.class,
                    Duration.ofNanos(remaining));

            List<Order> items = response.items();
            if (items == null || items.size() > LIMIT) {
                throw new IllegalStateException(
                        "Invalid page item count");
            }
            for (Order item : items) {
                if (item == null || item.id() == null
                        || item.id().isBlank()) {
                    throw new IllegalStateException(
                            "Invalid order identity");
                }
                sink.accept(item);
            }

            if (response.hasMore() == null) {
                throw new IllegalStateException(
                        "Missing hasMore metadata");
            }
            if (!response.hasMore()) {
                if (response.nextCursor() != null) {
                    throw new IllegalStateException(
                            "Conflicting end-of-pagination metadata");
                }
                return;
            }

            String next = response.nextCursor();
            if (next == null || next.isBlank()
                    || !observedCursors.add(next)) {
                throw new IllegalStateException(
                        "Missing or repeated continuation cursor");
            }
            cursor = next;
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 9.1. Tokens and Cursors Need Different Encoding

**Authorization Bearer** is an HTTP header handled by the HTTP library; **cursor** is a query parameter and must be **encoded exactly once per the API contract**. **URLEncoder** applies form-style encoding compatible with many query parsers (space becomes **+**), though not every API shares the same semantics. For opaque tokens containing **+**, **/**, **=**, and Unicode, test the query builder/URI encoding against the real provider to avoid double encoding or corrupting tokens.

If the API returns a **nextLink** containing an already-encoded cursor, parse/validate the link and use the exact URL; never decode and re-encode arbitrarily. Never print cursors to logs on HTTP 400.

### 9.2. Memory Footprint of `observedCursors`

`HashSet` stores at most **MAX_PAGES** tokens in this example, bounding its cost. Tokens must never reach logs. If cursors contain secrets/capabilities, holding them in RAM also requires managing crash dumps and scope. For multi-day jobs, use **checkpoint tokens** in a secret-protected store instead of an unbounded HashSet.

### 9.3. When `hasMore=true` Yet `items` Is Empty

Do not stop by default just because `items` is empty, since API filtering/snapshot semantics may permit intermediate empty pages. However, enforce a **progress guarantee**: the new cursor differs from the old cursor, max page budget, max consecutive empties, and deadline. Without these, a stream of empty pages with fresh cursors could run uselessly until `MAX_PAGES`.

### 9.4. Enforcing a Total Record Budget

The cursor example focuses on continuation tokens and **does not yet enforce a total record cap** beyond `MAX_PAGES * LIMIT` (50,000 per config). In production, declare an explicit record budget, as in the offset example, so it stays independent when `LIMIT` or max pages changes. Ensure the sink does not retain all items unboundedly.

## 10. Java: Reading `Link rel=next` and Blocking Off-Origin Traversal

There are two separate concerns:

1. **Parse the Link header structurally** and locate the **next** relation.
2. **Authorize the target URI** before the client uses the server-supplied URL.

**Do not validate only the first page's URL**. Even an authenticated API can be misconfigured or vulnerable to open redirects, returning a Link to another host. A client automatically attaching `Authorization` to every next Link leaks Bearer tokens if the Link points to an out-of-scope origin.

### 10.1. Example Strict Parser for a Subset of RFC 8288

Below is **a conservative parser for a subset of RFC 8288**, sufficient to demonstrate avoiding naive comma splits, handling multiple header values, parsing `rel` tokens, and blocking anchor/context overrides. It **does not claim full support for every RFC 8288 extension syntax and quoted-pair construct**. For APIs with complex Link parameters/URIs outside this subset, pick a battle-tested RFC 8288 parser library or extend this parser and its test suite; **fail closed** instead of guessing.

~~~java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public final class StrictNextLink {
    private static final int MAX_CHARS = 16_384;
    private static final int MAX_LINKS = 32;

    public static Optional<URI> next(
            URI responseUri, List<String> linkFields) {
        if (linkFields == null || linkFields.isEmpty()) {
            return Optional.empty();
        }
        int chars = 0;
        int count = 0;
        URI result = null;
        for (String field : linkFields) {
            if (field == null) {
                throw new SecurityException("Null Link field");
            }
            chars = Math.addExact(chars, field.length());
            if (chars > MAX_CHARS) {
                throw new SecurityException("Oversized Link headers");
            }

            for (String value : splitOutside(field, ',', true)) {
                if (++count > MAX_LINKS) {
                    throw new SecurityException("Too many Link values");
                }
                if (value.isBlank() || value.charAt(0) != '<') {
                    throw new SecurityException("Malformed Link value");
                }
                int closing = value.indexOf('>');
                if (closing < 2) {
                    throw new SecurityException("Invalid Link target");
                }

                String target = value.substring(1, closing);
                String parameters = value.substring(closing + 1);
                if (!parameters.isBlank()
                        && !parameters.stripLeading().startsWith(";")) {
                    throw new SecurityException("Invalid Link params");
                }

                String rel = null;
                for (String part :
                        splitOutside(parameters, ';', false)) {
                    if (part.isBlank()) {
                        continue;
                    }
                    int equal = part.indexOf('=');
                    if (equal < 1) {
                        throw new SecurityException(
                                "Invalid Link parameter");
                    }
                    String name = part.substring(0, equal).trim();
                    String raw = part.substring(equal + 1).trim();

                    // Anchor overrides are not supported in this policy.
                    if (name.equalsIgnoreCase("anchor")) {
                        throw new SecurityException(
                                "Link anchor is not supported");
                    }
                    if (name.equalsIgnoreCase("rel")) {
                        if (rel != null) {
                            throw new SecurityException(
                                    "Duplicate rel parameter");
                        }
                        rel = simpleValue(raw);
                    }
                }

                if (rel == null) {
                    continue;
                }
                boolean isNext = false;
                for (String relation : rel.split("\\s+")) {
                    if (relation.equalsIgnoreCase("next")) {
                        isNext = true;
                    }
                }
                if (!isNext) {
                    continue;
                }
                URI resolved;
                try {
                    resolved = responseUri.resolve(URI.create(target));
                } catch (IllegalArgumentException ex) {
                    throw new SecurityException(
                            "Malformed next Link URI", ex);
                }
                validateNextUri(resolved);
                if (result != null) {
                    throw new SecurityException(
                            "Multiple next links");
                }
                result = resolved;
            }
        }
        return Optional.ofNullable(result);
    }

    private static String simpleValue(String raw) {
        if (raw.length() >= 2 && raw.startsWith("\"")
                && raw.endsWith("\"")) {
            String value = raw.substring(1, raw.length() - 1);
            if (value.contains("\\")) {
                throw new SecurityException(
                        "Unsupported quoted-pair in rel");
            }
            return value;
        }
        if (raw.isBlank() || raw.contains("\"")) {
            throw new SecurityException("Invalid rel");
        }
        return raw;
    }

    private static List<String> splitOutside(
            String text, char separator, boolean angles) {
        List<String> parts = new ArrayList<>();
        StringBuilder part = new StringBuilder();
        boolean quoted = false;
        boolean escaped = false;
        boolean angle = false;

        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (escaped) {
                part.append(ch);
                escaped = false;
                continue;
            }
            if (quoted && ch == '\\') {
                part.append(ch);
                escaped = true;
                continue;
            }
            if (ch == '"' && !angle) {
                quoted = !quoted;
                part.append(ch);
                continue;
            }
            if (angles && ch == '<' && !quoted) {
                if (angle) {
                    throw new SecurityException("Nested Link target");
                }
                angle = true;
            } else if (angles && ch == '>' && !quoted) {
                if (!angle) {
                    throw new SecurityException("Stray >");
                }
                angle = false;
            }
            if (ch == separator && !quoted && !angle) {
                parts.add(part.toString().trim());
                part.setLength(0);
            } else {
                part.append(ch);
            }
        }
        if (quoted || escaped || angle) {
            throw new SecurityException("Unclosed Link syntax");
        }
        parts.add(part.toString().trim());
        return parts;
    }

    private static void validateNextUri(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || !"api.example.com".equalsIgnoreCase(
                        uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || !"/v1/orders".equals(uri.getPath())) {
            throw new SecurityException("Next page URL denied");
        }
    }
}
~~~

### 10.2. This Is a Fail-Closed Parser, Not a Complete Web Linking Parser

The code supports multiple **Link header fields**, multiple comma-separated values **outside URI <...>** and **outside quoted strings**, and multi-token `rel` attributes. It rejects duplicate `next`, anchor overrides, wrong host/port/scheme URIs, and different paths. It **deliberately omits quoted-pairs in `rel`, complex extension parameters, and certain RFC-equivalent syntax variants**; partner integrations using those must adopt a full standard parser.

If a header has **title="Orders, continued"**, `splitOutside` does not split on the comma inside quotes. If a URL has **?tags=a,b** inside **<...>**, that comma is not treated as a separator. **Never** use `split(",")` or a single-line regex as a general parser.

### 10.3. Why Is Network Security Still Required After Host Matching?

**validateNextUri** checks only URI syntax, origin, and path. It **does not prove the actual IP the transport connects to** is permitted: DNS rebinding, CNAMEs, forward proxies, and service meshes can alter routing. For URLs or Links influenced by untrusted sources, add **egress controls**, DNS/connection policies, and per-hop redirect validation. **followRedirects(NEVER)** only stops HTTP 3xx from auto-issuing requests elsewhere; it does not block DNS rebinding.

### 10.4. Links Can Contain Unauthorized Query Parameters

The code permits any query sharing the exact origin and path, fitting an **illustrative model**. Production may require:

- Permitting only **limit, cursor, sort, filter** matching the chosen schema.
- Preserving the original **tenant/status filter** so a new Link cannot alter it.
- Preventing the server from raising **limit** past caps.
- Preventing signed URLs or unexpected queries containing secrets from entering logs.
- Checking URL canonicalization per backend semantics.

In particular, a **Link rel=next** could alter the filter or tenant while keeping the same host and path. If the app does not validate query context, it could fetch **out-of-scope data** even when origin validation passes. Bind query context to job configuration and server-side authorization.

### 10.5. Minimal Link Parser Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class StrictNextLinkTest {
    private final URI page = URI.create(
            "https://api.example.com/v1/orders?limit=50&offset=0");

    @Test
    void findsNextAmongMultipleLinksAndQuotedCommas() {
        URI next = StrictNextLink.next(
                page,
                List.of(
                        "</v1/orders?offset=0>; rel=\"first\", "
                        + "</v1/orders?offset=50&tags=a,b>; "
                        + "rel=\"next\"; title=\"Orders, more\""))
                .orElseThrow();
        assertEquals("api.example.com", next.getHost());
        assertTrue(next.toString().contains("offset=50"));
    }

    @Test
    void rejectsCrossOriginAndDuplicateNext() {
        assertThrows(SecurityException.class, () ->
                StrictNextLink.next(page, List.of(
                        "<https://other.example.net/x>; rel=\"next\"")));

        assertThrows(SecurityException.class, () ->
                StrictNextLink.next(page, List.of(
                        "</v1/orders?offset=50>; rel=next, "
                        + "</v1/orders?offset=100>; rel=next")));
    }

    @Test
    void noNextRelationMeansEndByThisApiContract() {
        assertTrue(StrictNextLink.next(
                page,
                List.of("</v1/orders?offset=0>; rel=\"first\""))
                .isEmpty());
    }
}
~~~

These are **parser/unit tests**. To prove zero requests reach a denied host, also write **two-origin HTTP integration tests** and egress tests checking actual destination IPs. A Link missing `rel=next` indicates end of scan only when the API contract specifies so.

## 11. JDK HttpClient: Traversing Pages via the Link Header

The JSON body holds **items**; each response's Link header supplies the **next-page URI**. The loop uses **StrictNextLink.next** and verifies status, Content-Type, body size, page count, and visited URLs before calling the next hop.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

record LinkOrderPage(List<Order> items) {}

public final class LinkOrderReader {
    private static final int MAX_PAGES = 200;
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private final ObjectMapper json = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public void scan(String bearerToken, Consumer<Order> sink)
            throws Exception {
        URI current = URI.create(
                "https://api.example.com/v1/orders?limit=100");
        Set<URI> visited = new HashSet<>();
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();

        for (int page = 0; page < MAX_PAGES; page++) {
            // Same URL policy as StrictNextLink, including first page.
            if (!visited.add(current)) {
                throw new IllegalStateException("Repeated page URL");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }
            HttpRequest request = HttpRequest.newBuilder(current)
                    .header("Accept", "application/json")
                    .header("Authorization",
                            "Bearer " + bearerToken)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
            LinkOrderPage pageData;
            try (InputStream body = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IllegalStateException(
                            "Unexpected page HTTP status "
                            + response.statusCode());
                }
                String type = response.headers()
                        .firstValue("Content-Type").orElse("");
                if (!type.toLowerCase(java.util.Locale.ROOT)
                        .startsWith("application/json")) {
                    throw new IllegalStateException(
                            "Non-JSON pagination response");
                }
                byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
                if (bytes.length > MAX_BODY_BYTES) {
                    throw new IllegalStateException(
                            "Oversized pagination page");
                }
                pageData = json.readValue(
                        bytes, LinkOrderPage.class);
            }

            if (pageData.items() == null) {
                throw new IllegalStateException("Missing items");
            }
            for (Order order : pageData.items()) {
                sink.accept(order);
            }

            var next = StrictNextLink.next(
                    response.uri(),
                    response.headers().allValues("Link"));
            if (next.isEmpty()) {
                return; // Contract: no rel=next => finished.
            }
            current = next.orElseThrow(); // URI is already validated.
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 11.1. Safety Properties of the Loop

- **HttpClient.Redirect.NEVER** prevents a 302 response from dragging the client to another host. 3xx here is an error, not Link pagination.
- **StrictNextLink.next** validates targets against the current page's URI, never trusting foreign hosts just because the previous page was valid.
- **Visited set** and **MAX_PAGES** stop repeating URLs or endless link chains.
- **Response body** is read with a byte cap and closed before the next request.
- **Consumer<Order>** prevents the scanner from gathering the whole dataset in a List.
- **Time budget** is computed across the full scan before each hop, not multiplied by page count.

### 11.2. Additional Production Safeguards Needed

The example **does not yet guarantee an overall watchdog wrapping `InputStream` body reads**, as noted in Section 7. In addition:

- Verify **query context, tenant, sort, and limit** on the new Link, not just host/path.
- Bound **items per page** and **total records**.
- Validate **Order identity**, idempotent sinks, and checkpoints.
- Scope Bearer tokens to the proper audience/origin; manage token expiry and 401s.
- Enforce DNS/actual-connect/egress policies when hostnames are untrusted.
- Select response-cache policies matching authorization and sensitivity.
- Retry 429/503 within total budget rather than blindly retrying every exception.

On HTTP 429, upstream may send **Retry-After** without a next link; the client must classify/throttle instead of declaring scan completion.

## 12. Spring RestClient: Reading Both Page Body and Link Header

RestClient is a convenient blocking abstraction for sequential page traversal, while redirects, pooling, TLS, and timeouts depend on the underlying **ClientHttpRequestFactory**.

### 12.1. Configuring JDK Transport Without Auto-Redirect

~~~java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();
~~~

Do not assume every RestClient across projects uses JDK transport; Apache/Jetty on the classpath or a custom request factory can change behavior. Select transport explicitly and test actual behavior.

### 12.2. Retrieving Both Body and Link Header

~~~java
import java.net.URI;
import java.util.List;
import org.springframework.http.ResponseEntity;

URI pageUri = URI.create(
        "https://api.example.com/v1/orders?limit=100");

ResponseEntity<LinkOrderPage> response =
        restClient.get()
                .uri(pageUri)
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .toEntity(LinkOrderPage.class);

if (response.getStatusCode().value() != 200) {
    throw new IllegalStateException("Unexpected page status");
}

LinkOrderPage page = response.getBody();
if (page == null || page.items() == null) {
    throw new IllegalStateException("Missing items");
}

List<String> values = response.getHeaders().get("Link");
List<String> linkHeaders =
        values == null ? List.of() : values;
var next = StrictNextLink.next(pageUri, linkHeaders);
~~~

**accessToken** comes from the application's auth provider. In production, ensure the Link target is validated before issuing the next hop; this snippet illustrates **a single hop** and must be paired with `maxPages`, a visited set, and an overall deadline. `RestClient.retrieve()` has default status handlers for 4xx/5xx, so classify 401/403, 429/`Retry-After`, and 503 rather than treating errors as empty pages.

`RestClient.toEntity` reads the body into a DTO: enforce response size limits and JSON nesting limits against untrusted sources. Never assume message converters ship with limits suited to every workload.

### 12.3. Offset/Page Parameters via UriBuilder

~~~java
ResponseEntity<OffsetOrderPage> result =
        restClient.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("limit", 100)
                        .queryParam("offset", offset)
                        .build())
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .toEntity(OffsetOrderPage.class);
~~~

**offset** is a validated non-negative integer/long. `UriBuilder` constructs structured queries; for opaque cursors, still test URI encoding against the provider contract to prevent double encoding or converting `+` into spaces.

### 12.4. Never Use Catch-All Exceptions to Stop Pagination

A 404/429/503 from upstream is an HTTP response, not an automatic end-of-pages signal. If an API specifies a non-200 termination, handle it **strictly per schema/status contract**. Never `catch (Exception)` and `return emptyList()`, which hides token expiry, DNS, TLS, parser errors, and incomplete data.

## 13. Spring WebClient: Sequential Reactive Pipelines

**WebClient** fits when HTTP transport, processing, and downstream sinks all support non-blocking I/O. However, a cursor chain has a **data dependency**: page N must be read to obtain `nextCursor` for page N+1. You cannot use **flatMap concurrency=100** to guess 100 unknown cursors upfront.

### 13.1. Configuring WebClient Transport, Codecs, and Redirects Explicitly

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(4));

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .exchangeStrategies(strategies)
        .build();
~~~

**maxInMemorySize** bounds codec memory buffering across many response decoding scenarios, though it does not replace limits on item count, JSON nesting, header size, or streaming sinks. Configure DNS/connect/pool acquisition and overall deadlines per SLA.

### 13.2. Ordered Cursor Flux Without Buffering All Pages

Using the **CursorOrderPage** DTO from Section 7 and keeping **per-subscription seen cursors**:

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCursorOrders {
    private static final int LIMIT = 100;
    private static final int MAX_PAGES = 500;
    private final WebClient webClient;

    public ReactiveCursorOrders(WebClient webClient) {
        this.webClient = webClient;
    }

    public Flux<Order> scan(String accessToken) {
        return Flux.defer(() -> {
            long deadline = System.nanoTime()
                    + Duration.ofSeconds(30).toNanos();
            return fetchPage(
                    null, 0, new HashSet<>(),
                    accessToken, deadline);
        });
    }

    private Flux<Order> fetchPage(
            String cursor, int pageNumber,
            Set<String> seen, String token,
            long deadline) {
        return Flux.defer(() -> {
            if (pageNumber >= MAX_PAGES) {
                return Flux.error(
                        new IllegalStateException("Max pages exceeded"));
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                return Flux.error(
                        new IllegalStateException("Scan deadline"));
            }

            Mono<CursorOrderPage> pageMono = webClient.get()
                    .uri(builder -> {
                        var b = builder.path("/v1/orders")
                                .queryParam("limit", LIMIT);
                        if (cursor != null) {
                            b.queryParam("cursor", cursor);
                        }
                        return b.build();
                    })
                    .headers(h -> h.setBearerAuth(token))
                    .exchangeToMono(response -> {
                        if (response.statusCode().value() != 200) {
                            return response.createException()
                                    .flatMap(Mono::error);
                        }
                        return response.bodyToMono(
                                CursorOrderPage.class);
                    })
                    .timeout(Duration.ofNanos(remaining));

            return pageMono.flatMapMany(page -> {
                List<Order> items = page.items();
                if (items == null || items.size() > LIMIT
                        || page.hasMore() == null) {
                    return Flux.error(
                            new IllegalStateException(
                                    "Invalid page metadata"));
                }
                Flux<Order> current = Flux.fromIterable(items);
                if (!page.hasMore()) {
                    if (page.nextCursor() != null) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Conflicting final cursor"));
                    }
                    return current;
                }
                String next = page.nextCursor();
                if (next == null || next.isBlank()
                        || !seen.add(next)) {
                    return Flux.error(
                            new IllegalStateException(
                                    "Missing/repeated cursor"));
                }
                // Next page subscribes only after current page emits.
                return current.concatWith(
                        Flux.defer(() -> fetchPage(
                                next, pageNumber + 1,
                                seen, token, deadline)));
            });
        });
    }
}
~~~

### 13.3. Advantages and Limits of the Pipeline

- **Flux.defer()** creates `observed` cursors and `deadline` per subscription; avoids a global mutable `HashSet`.
- **concatWith** preserves order, subscribing to the next page only after downstream consumes the current page's items.
- **exchangeToMono** rejects non-200 HTTP statuses instead of turning 302 login or 429 into an empty Flux.
- Never calls **block()** on the Netty event loop for HTTP, token providers, or databases.
- On subscriber cancellation, the reactive chain cancels in-flight requests and cleans up resources per connector semantics.

**Limitation:** the timeout on **pageMono** bounds each request using the **remaining deadline at the start of the page**. It does not interrupt a hung subscriber/sink while consuming items from the final page. For a hard end-to-end deadline, add an **external job watchdog/supervisor** capable of cancelling both subscription and sink, and disallowing commits past deadline.

### 13.4. Backpressure Does Not Prevent Running Out of Memory

The Flux still decodes one JSON page into **`List<Order>`**; an oversized response can cause memory pressure before emitting the first item. Bound page size, codec `maxInMemorySize`, response bytes, record size, and JSON nesting. If the API supports NDJSON/export streaming, use a contract-aligned streaming model instead of buffering giant page JSON payloads.

If the downstream repository is blocking, never call `save` on the Netty event loop. Use a reactive repository or isolate blocking work on **`boundedElastic`/a bounded worker pool**, with backpressure and idempotent writes.

### 13.5. When Can You Parallelize?

Cursor chains must read per-page metadata **sequentially**. You can process records **within one page** in parallel if the sink is idempotent and ordering is unnecessary, or run **independent partitions** with separate cursors/checkpoints. For offset pagination with an **immutable snapshot** and random access, you can fetch a window of pages concurrently while merging in page order and bounding concurrency and quotas. Never parallelize offset pages over live mutable data and assume no duplicates or omissions.

## 14. Aggregation: You Do Not Have to Collect Every Record into a List

After fetching each page, the application typically produces one of these outcomes:

| Goal | Suitable Aggregation | Risk |
| --- | --- | --- |
| **Paginated UI display** | Hold one page and next/prev metadata. | No need to load whole collection. |
| **Data synchronization** | Stream/batch upsert to DB, checkpoint. | Duplicates/partial commits and token expiry. |
| **Totals/counts** | Bounded online aggregation. | Double counting from duplicates, overflow. |
| **Export** | Stream to file/object store with bounded buffers. | Partial artifacts, disk pressure, and timeouts. |
| **Multi-API join** | Bounded join by stable IDs or external store. | Fan-out/N+1 and rate limits. |

### 14.1. Page-by-Page Bounded-Memory Aggregation

~~~text
Page 1 -> validate -> transform -> write batch -> commit -> checkpoint
Page 2 -> validate -> transform -> write batch -> commit -> checkpoint
Page 3 -> validate -> transform -> write batch -> commit -> checkpoint
...
~~~

Avoid doing this with an unbounded collection:

~~~java
List<Order> all = new ArrayList<>();
while (hasNext) {
    all.addAll(downloadNextPage());
}
repository.saveAll(all);
~~~

Instead, write/upsert page by page or in bounded batches. **`Consumer<Order>`** only keeps the scanner from retaining every item; if the consumer keeps calling **`all.add(order)`** on an unbounded List, memory still grows.

### 14.2. Arithmetic Aggregation: Overflow and Duplicates

~~~java
long totalCents = 0L;
long count = 0L;
for (Order order : page.items()) {
    totalCents = Math.addExact(
            totalCents, order.amountCents());
    count = Math.addExact(count, 1L);
}
~~~

**Math.addExact** catches overflow instead of wrapping negative, yet if the same Order repeats across pages, the sum is still wrong. For money, use **minor units (`long`) or `BigDecimal`** per contract/rounding policy; avoid `float`/`double` for exact amounts.

If summing over **unique order IDs**, deduplicating with a `HashSet` fits only small datasets with a record budget. For large datasets, use a temporary DB table/unique index, idempotent upserts, and aggregate from the normalized table, or a state store with business-appropriate TTL/partitioning.

### 14.3. Checkpoints Must Tie to Durable Writes

Suppose page P was read and returned `nextCursor` C:

~~~text
Unsafe:
  persist checkpoint C
  write items of P
  crash mid-way -> lose unwritten items

Safer:
  begin transaction
  upsert items of P idempotently
  persist checkpoint C for same scan identity
  commit
~~~

If the sink database and checkpoint store **do not share a transaction**, never pretend atomicity. Use an outbox/idempotent writes, durable queue/ack semantics, or reconciliation. If a crash occurs **after writing the page yet before checkpointing**, the worker replays page P; idempotent upserts keep replays safe.

### 14.4. A Sufficiently Informative Checkpoint

~~~text
jobId: catalog-sync-2026-12
upstream: catalog-api
tenantScope: tenant-A
queryFingerprint: digest of normalized filter/sort/policy
strategy: CURSOR
continuationToken: [encrypted-protected-value]
snapshotId: optional
completedPages: 37
completedItems: 3650
schemaVersion: 1
lastDurableCommit: 2026-12-11T00:30:00Z
~~~

This is an **illustrative schema**, not an instruction to write raw cursors to public files. Tokens can be sensitive and must follow secret policies. Never resume with a cursor from a different **tenant/query/sort** or an expired one. **completedItems** is a metric only, not a replacement for transactional checkpoints.

### 14.5. Multi-Source Joins and N+1 Calls

If each Order requires `GET /customer/{id}`, fetching 10,000 orders can trigger 10,000 extra calls. Use batch endpoints, server-side expansion, bounded local caches, request coalescing, concurrency limits, and quota controls if supported by upstream. Pagination shrinks page size; it **does not automatically solve fan-out**.

### 14.6. Split Batches into Bounded Transactions

Never hold one database transaction open across hundreds of HTTP requests: it raises lock contention, timeouts, and rollback costs. Usually commit per page or bounded batch. For strong consistency, use snapshots/versions/change feeds and reconciliation instead of a long-lived DB transaction spanning network calls.

### 14.7. When Results Cannot Be Represented by a Single Scan

A business report requires "exact December revenue up to cutoff time," yet the API offers only a live cursor, data mutates mid-scan, and no snapshot exists. **Never label summing across pages as authoritative**. Use a provider-side snapshot export, ledger/sequence reconciliation, or a strong change feed; if unavailable, explicitly document the report's consistency limitations.

## 15. Timeouts, Retries, Rate Limiting, and Mid-Page Errors

A scan can fail on page 1, 37, or 500. Retries and checkpoints enable recovery, yet must preserve **snapshot/cursor context** without amplifying requests endlessly.

### 15.1. Distinguishing Timeout Types

~~~mermaid
flowchart LR
    A["Logical scan"] --> B["Page N"]
    B --> C["Pool acquisition"]
    C --> D["DNS, TCP, TLS"]
    D --> E["Response headers"]
    E --> F["Response body"]
    F --> G["Downstream sink + checkpoint"]
    G --> H["Page N+1"]
~~~

| Limit | What Does It Protect? |
| --- | --- |
| **Pool acquire timeout** | Waiting for connection/stream capacity on client. |
| **DNS/connect/TLS timeout** | Network transport setup. |
| **Response timeout** | Waiting for response headers or read inactivity per HTTP library. |
| **Body size/time limit** | Preventing oversized pages or endless streams. |
| **Per-page deadline** | Preventing a single page from hanging indefinitely. |
| **Overall scan deadline** | Preventing 500 pages × 5 seconds from exceeding job SLA. |
| **Sink/database timeout** | Preventing writes/checkpoints from hanging. |
| **Queue/worker deadline** | Preventing background work after caller cancellation or lease expiry. |

A 5-second request timeout **does not automatically cap a 500-page scan at 5 seconds**. Hard deadlines must cover **network, body, processing, and sink**. With JDK `BodyHandlers.ofInputStream`, reading the body after `send` returns the `InputStream` needs extra timeout/cancellation boundaries.

### 15.2. 429 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Rate limit exceeded"}
~~~

**Retry-After** can be **delta-seconds** or an **HTTP date**. Parsers must handle RFC semantics; on invalid values, apply a bounded fallback policy. Never sleep indefinitely or honor an unbounded `Retry-After` past the job deadline. Retry attempts must also pass through the **rate limiter**, not add unchecked traffic.

With multiple workers sharing an API key or tenant quota, bounding concurrency per worker is insufficient. Use a shared/distributed quota or coordinator when upstream rate-limits per account.

### 15.3. When to Retry a GET Page?

A page GET is **usually safe regarding HTTP side effects** to retry, though page contents may differ on a live dataset. Distinguish:

- Retrying the same **snapshot/cursor token** while valid: generally appropriate when the provider guarantees stable views/replays.
- Retrying **offset** on a live collection: may receive a shifted page due to inserts/deletes; idempotent sinks and reconciliation remain essential.
- Retrying after **429/503**: use backoff/jitter, honoring `Retry-After` and deadlines.
- Retrying after **connection reset**: GET may be retried per policy, without assuming a "consistent scan."
- **401 invalid_token**: conditionally reacquire tokens and retry GET finitely when registration/audience matches; **403 insufficient_scope** is not solved by retrying with the same token.
- **400 invalid_cursor** or **410 cursor expired**: **do not retry endlessly** with the same token; mark the scan incomplete.

Never retry **every `RuntimeException`**. JSON decoder failures, malformed Links, repeated cursors, security policy rejections, and invalid authorization can all be **permanent errors**.

### 15.4. Retry Budget and Page Budget Are Separate Clocks

Example:

~~~text
Max logical pages = 200
Max HTTP attempts total = 230
Max retries per page = 2
Max overall wall time = 60 seconds
Max simultaneous in-flight page reads = 1 (cursor chain)
~~~

Even if each page permits up to three attempts, the worst case must not become an uncontrolled 600 requests. Maintain a **total attempts budget** alongside per-page max retries. If exhausted, the outcome must be **partial/failed**, never "no more pages."

### 15.5. HTTP Error Bodies Are Not Empty Pages

A server may return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html>Sign in to continue...</html>
~~~

or:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"maintenance"}
~~~

If a decoder or filter turns every error into **items=[]**, the job can stop early and report full sync. Always verify **status + content type + schema + pagination metadata** before deciding to retry or stop. An HTTP 200 carrying an HTML login page **is not** a valid JSON page.

### 15.6. Page Count, Payload Size, and Decompression

Limits do not substitute for one another:

- **MAX_PAGES** stops excessive small requests.
- **MAX_RECORDS** bounds processed items.
- **MAX_PAGE_BYTES** blocks a single huge JSON response.
- **MAX_JSON_DEPTH** and string length limits curb parser/heap pressure.
- **MAX_DECOMPRESSED_BYTES** matters when servers send gzip/br; `Content-Length` may reflect compressed size or be absent.
- **MAX_TOTAL_BYTES** caps cumulative data volume.

Never trust the **Content-Length** header alone to cap bodies; responses can use chunked transfer or HTTP/2 DATA frames. Enforce caps on actual bytes read, decompressed, and decoded at transport.

### 15.7. HTTP/2 Multiplexing Does Not Bypass Quotas

HTTP/2 can carry many streams over one TCP connection. **`maxConnections=4` does not mean at most four concurrent page GETs**. For a cursor chain, page concurrency stays 1 by dependency; for partitions, enforce concurrency limits and respect upstream **SETTINGS_MAX_CONCURRENT_STREAMS**, HTTP 429s, and flow-control pressure.

### 15.8. Cancellation and Partial Output

If the caller cancels the scan after page 25:

1. Do not initiate page 26.
2. Cancel/close in-flight HTTP streams and release pool resources.
3. Finish or roll back the in-progress batch write per transaction policy.
4. Persist checkpoints **only up to committed pages**.
5. Mark the job **cancelled/partial** instead of completed.
6. Do not wipe already-written data if the pipeline supports safe resume, unless the business contract requires transaction-like rollback.

## 16. Securing URLs, Links, Cursors, and Credentials

**Pagination** must never bypass outbound HTTP security guardrails. A next Link or cursor from upstream is untrusted input to the application. Enforce URL policies before every request and bind credentials to resource origins/audiences.

### 16.1. Off-Origin Next Link Scenario

~~~http
HTTP/1.1 200 OK
Link: <https://untrusted.example.org/collect?x=1>; rel="next"
Content-Type: application/json

{"items":[{"id":"order-42"}]}
~~~

If the client copies **Authorization: Bearer INVENTORY_TOKEN** to that host, the token leaks. Correct sequence:

~~~text
Parse Link -> resolve URI -> validate scheme/host/port/path
-> validate network destination and tenant/query scope
-> select credentials for approved origin
-> send ONE HTTP request
~~~

**Never** build a URL from Link and send it before validating; and never validate only the first page's URL.

### 16.2. Target Patterns to Inspect

| Link Target / Cursor URL | Risk |
| --- | --- |
| **http://api.example.com/...** | HTTPS downgrade, plaintext credentials. |
| **https://api.example.com:8443/...** | Effective port and origin change. |
| **https://api.example.com.evil.test/...** | Spoofed hostname via prefix/suffix. |
| **https://api.example.com@evil.test/...** | `api.example.com` is just userinfo; real host is `evil.test`. |
| **https://127.0.0.1/...** or **https://[::1]/...** | Loopback SSRF. |
| **https://api.example.com/admin/...** | Same-origin yet outside granted route. |
| **?tenant=other&cursor=...** | Can switch tenant/filter within the same origin. |
| **//cdn.example.net/...** | Network-path reference changing host. |
| **?cursor=secret-value** | Secret may leak into URL logs/traces/history. |

**Exact-origin validation alone is still insufficient** if an allowlisted DNS hostname resolves to an internal IP or a proxy resolves differently from the JVM. For potentially attacker-influenced URLs, enforce **actual-connect/egress network controls** blocking loopback/private/link-local/metadata IPs per contract, while keeping TLS SNI and hostname verification enabled.

### 16.3. Server Cursors Must Be Authenticated

On the server, cursors may hold encoded last keys, filters, or snapshot IDs. Never treat **Base64 as a signature**: attackers can tamper with data unless the server validates signatures/MACs or server-side state. For signed cursors:

- Bind tenant/principal/authorization and filters/sorts.
- Include expiry/version so old cursors do not live forever.
- Maintain HMAC/signature validation and key rotation per policy.
- If tokens hold sensitive data, **signing is not encryption**; consider encryption or opaque references.
- Verify decoded cursors cannot widen results beyond authorization.

On the client, cursors are opaque; do not attempt to verify proprietary token signatures unless the API supplies a contract/key. The client should keep tokens secure and pass them verbatim per URI encoding policy.

### 16.4. User-Supplied Offsets and Resource Abuse

Offset is not a credential, yet an attacker sending **huge offsets, huge limits, or negative pages** can strain DB/CPU. The backend must clamp/validate bounds, enforce max pagination size/depth, rate limit, and apply query timeouts. A client should never reach `page=999999999` for arbitrary users via an unbounded parameter.

### 16.5. Redirects Differ from Link Navigation, Yet Both Need Validation

An API might do:

~~~text
GET /v1/orders?cursor=A
  -> HTTP 302 Location: /new-api/orders?cursor=A
  -> HTTP 200 Link: <...cursor=B>; rel=next
~~~

**HTTP redirects** and **Link next** are distinct mechanisms. Enabling automatic redirects can strip the application of control over intermediate `Location` checks. For strict clients, disable auto-follow and enforce **per-hop policies** on 3xx before handling 200 Link headers; or use a verified transport pre-connect hook.

### 16.6. Cookies, Caching, and Tenant Isolation

Never attach a global Cookie/Authorization across a multi-tenant HTTP client. When collection APIs depend on user sessions:

- Partition cookie jars per user/tenant; never share session state.
- Partition cached page JSON and `nextCursor` by security context.
- Set **Cache-Control: private/no-store** based on sensitivity; never assume Link/ETag isolates caches automatically.
- Ensure **Vary** and HTTP cache semantics align with auth; never store personalized responses in shared caches.

Never cache pagination results keyed solely by URL if the body depends on Authorization, Cookie, tenant, or snapshot. A next Link can carry a sensitive cursor; never emit raw Links into metrics.

## 17. Observability, Caching, and Performance Evaluation

Pagination can spawn hundreds of HTTP exchanges for a single logical business operation. A trace recording only **`GET /v1/orders = 200`** hides whether the job finished, hit 429 on page 37, or looped on the same cursor.

### 17.1. Metrics per Logical Scan and per Page

| Metric or Attribute | Meaning | Notes |
| --- | --- | --- |
| **scan.status** | completed, partial, cancelled, failed. | Must match checkpoint state. |
| **scan.pages_fetched** | Pages received successfully. | Not identical to pages committed. |
| **scan.pages_committed** | Pages durably acknowledged by sink. | Critical for resume. |
| **scan.records_seen** | Total records in responses. | May include duplicates. |
| **scan.records_written** | Records successfully written/upserted. | Can differ from `records_seen`. |
| **scan.duplicate_count** | Duplicates by stable identity/version. | Diagnoses snapshot/offset shifting. |
| **scan.duration** | Total time from start to finish/cancel. | Includes retries/backoff/sink. |
| **page.http.duration p95/p99** | Per-request latency. | Separate network and body decoding when possible. |
| **page.size_items / size_bytes** | Page size distribution. | Detects response caps and size anomalies. |
| **pagination.strategy** | offset, cursor, link. | Low cardinality. |
| **pagination.no_progress** | Repeated offset/cursor/Link, empty stalls. | Signals API bug or replay loop. |
| **pagination.next_url_rejected** | URL policy blocked next Link. | Measures security boundary. |
| **http.status / retry_reason** | 200, 401, 429, 503, timeout, invalid_cursor. | Do not lump into one generic 5xx. |
| **rate_limit.delay** | Time spent waiting on `Retry-After`/quotas. | Never log raw credentials. |
| **checkpoint.age / resume_count** | Progress freshness and recovery health. | Never put raw cursors in labels. |

These names are an **illustrative metrics model**, not metrics automatically emitted verbatim by Spring/Netty/OkHttp. Pick low-cardinality labels: upstream group, route template, approved tenant tier, strategy, failure kind. Never put **cursors, huge raw offsets, order IDs, Link URLs, bearer tokens, or full queries** in metric labels.

### 17.2. Tracing a Multi-Page Scan

~~~text
span: catalog-sync
  strategy=cursor
  snapshot_mode=server-token
  pages_fetched=12
  pages_committed=11
  items_committed=1080
  status=partial
  last_failure=retry_budget_exhausted
  child spans:
    http GET /v1/orders (page 10): 200
    db upsert page 10: committed
    http GET /v1/orders (page 11): 429
    rate-limit delay: 2.0s
    http GET /v1/orders (page 11): 503
~~~

This models the **logical operation** and per-page attempts; trace IDs link layers without exposing continuation tokens. For multi-partition jobs, add a low-cardinality/protected partition ID rather than putting raw tenant IDs or customer IDs in shared telemetry.

### 17.3. Logging Enough to Investigate Without Leaking Tokens

Log:

~~~text
upstream=catalog
route=/v1/orders
strategy=LINK
page_index=14
page_size=100
has_next=true
next_origin_allowed=true
http_status=200
elapsed_ms=83
~~~

Do not log:

~~~text
Authorization: Bearer <secret>
Link: <https://api.example.com/v1/orders?cursor=<secret>>; rel=next
full customer data or signed export URL
~~~

**Cursors are not harmless UUIDs by default.** They can carry identifiers or signed/encrypted tokens. If fingerprints are needed to correlate logs, follow a security policy using secret-safe keyed hashing and retention, and keep fingerprints out of public metric labels.

### 17.4. Caching and Pagination

HTTP responses are subject to **Cache-Control, ETag, Last-Modified, Vary**, yet caching one page accurately does not guarantee a collection snapshot. Note:

- A GET offset page of a public immutable catalog can be cached per policy, but if the server inserts/deletes records, cached pages from different timestamps can create an **inconsistent scan**.
- Cursor URLs containing query tokens can be sensitive and require protection; never cache in a public CDN if bodies are personalized.
- A **304 Not Modified** carries no new representation body; an HTTP cache client may reuse its cached representation, whereas a manual paginator expecting 200 JSON must not treat 304 as an **empty page**.
- **Vary: Authorization** or **Vary: Cookie** does not replace `Cache-Control: private/no-store` and application identity isolation.
- A response carrying a **Link header** can be cached along with its representation; cached next Link targets still require outbound URL policy checks before requesting.

When a **consistent full export** is required, a snapshot/export endpoint is much easier to control than caching multiple live pages and stitching them into a pseudo-snapshot.

### 17.5. Tuning Page Size and Throughput

| Page Size | Pros | Cons |
| --- | --- | --- |
| **Small (10-25)** | Small bodies, errors impact few records, snappy UI. | More HTTP round trips, higher overhead/429 risk. |
| **Medium (50-200)** | Balances throughput/latency for many APIs. | Must benchmark on real payloads. |
| **Large (1000+)** | Fewer requests if supported by API. | Large body decode, GC/memory, heavier timeouts and page replays. |

Never assert 100 is universally optimal. Tune against **payload size distribution, server max limits, p95/p99, network RTT, DB write throughput, and rate limits**. With huge JSON items, `limit=100` may already exceed `maxInMemorySize`; with tiny items, `limit=100` may be under-efficient.

### 17.6. Estimating Request Counts

For N items with at most L items per page, ideal page count is roughly:

\[
\left\lceil \frac{N}{L} \right\rceil
\]

For instance, 10,000 items with `limit=100` typically takes about **100 pages** if the server returns full pages under a stable snapshot. Actual counts can vary due to server caps, filtering, empty intermediate pages, retries, or partial windows. With a quota of 60 requests/minute, a job needs at least ~100 seconds just for request slots, before body/DB work; pick realistic deadlines.

### 17.7. One HTTP/2 Connection Has Many Streams, Yet Cursors Stay Sequential

HTTP/2 multiplexing improves throughput for **independent** requests; it does not make a single cursor chain parallelizable. A user-facing UI can fetch **orders** and **customers** concurrently across two independent endpoints, whereas page N+1 of a cursor scan depends on page N's token. Respect dependencies so accidental concurrency never breaks ordering or authorization.

## 18. Testing Offset, Cursor, and Link Over HTTP Sockets

A test mocking only **`PageRepository.findNext()`** does not prove JDK/RestClient/WebClient actually encodes cursors, reads Link headers, keeps `Authorization` scoped to approved origins, or closes HTTP response bodies. **MockWebServer** and **WireMock** verify HTTP wire behavior over controlled loopback sockets; database consistency needs its own tests.

### 18.1. JUnit 5 + MockWebServer: Accurate Cursor Replay

Example using **MockWebServer 4.x**, **Jackson databind**, **JDK HttpClient**, and **JUnit 5**. Plaintext HTTP on loopback is strictly for tests with synthetic credentials; production must enforce HTTPS and explicit outbound policies.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.HashSet;
import java.util.concurrent.TimeUnit;
import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class CursorOverHttpTest {
    record WirePage(
            List<String> items, String nextCursor, Boolean hasMore) {}

    @Test
    void encodesCursorAndStopsOnExplicitFinalPage()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[\"A\",\"B\"],"
                            + "\"nextCursor\":\"c+1/=\","
                            + "\"hasMore\":true}"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[\"C\"],"
                            + "\"nextCursor\":null,"
                            + "\"hasMore\":false}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            ObjectMapper mapper = new ObjectMapper();
            String cursor = null;
            Set<String> seen = new HashSet<>();
            List<String> items = new ArrayList<>();

            for (int page = 0; page < 3; page++) {
                HttpUrl.Builder url = server.url("/v1/orders")
                        .newBuilder()
                        .addQueryParameter("limit", "2");
                if (cursor != null) {
                    url.addQueryParameter("cursor", cursor);
                }
                HttpRequest request = HttpRequest.newBuilder()
                        .uri(url.build().uri())
                        .header("Authorization",
                                "Bearer synthetic-test-token")
                        .GET()
                        .build();
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());
                assertEquals(200, response.statusCode());
                WirePage data = mapper.readValue(
                        response.body(), WirePage.class);
                assertNotNull(data.items());
                assertNotNull(data.hasMore());
                items.addAll(data.items());

                if (!data.hasMore()) {
                    assertNull(data.nextCursor());
                    break;
                }
                cursor = data.nextCursor();
                assertNotNull(cursor);
                assertTrue(seen.add(cursor));
            }
            assertEquals(List.of("A", "B", "C"), items);
            assertEquals(2, server.getRequestCount());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertNull(first.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("c+1/=", second.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("Bearer synthetic-test-token",
                    first.getHeader("Authorization"));
            assertEquals("Bearer synthetic-test-token",
                    second.getHeader("Authorization"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Why use `HttpUrl.Builder` in the test?** To test query-parameter encoding with an opaque cursor containing **+**, **/**, and **=** without concatenating strings and botching form encoding. In production, the URI builder must match the provider contract; the test asserts the **decoded** parameter from the actual wire request.

This is a **wire-behavior test with small controlled responses**, so it uses **`BodyHandlers.ofString()`** for simplicity. It lacks a body byte limit; **never copy it as-is** to endpoints allowing unbounded responses. Production code in Sections 7–11 uses byte-bounded streams and requires a body-reading watchdog.

### 18.2. Testing That Off-Origin Next Links Receive Zero Requests

A security test must prove **denied destinations receive no network request at all**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class LinkExfiltrationTest {
    @Test
    void deniedNextOriginDoesNotReceiveRequest()
            throws Exception {
        MockWebServer source = new MockWebServer();
        MockWebServer denied = new MockWebServer();
        source.start();
        denied.start();
        try {
            source.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setHeader("Link",
                            "<" + denied.url("/collect")
                                    + ">; rel=\"next\"")
                    .setBody("{\"items\":[]}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(source.url("/v1/orders").uri())
                    .header("Authorization",
                            "Bearer synthetic-test-token")
                    .GET()
                    .build();
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertThrows(SecurityException.class, () ->
                    StrictNextLink.next(
                            response.uri(),
                            response.headers().allValues("Link")));
            assertEquals(1, source.getRequestCount());
            assertEquals(0, denied.getRequestCount());
        } finally {
            source.shutdown();
            denied.shutdown();
        }
    }
}
~~~

This test uses **localhost HTTP** to illustrate a **Link target rejected by `StrictNextLink`**. Rejection happens because scheme/host/path all fall outside the strict allowlist (as intended), and the application test deliberately **never calls next** after the parser throws. To test the paginator end-to-end against an allowed origin, **inject the approved base URI and URL policy** in an HTTPS fixture with test certificates; never hardcode a bypass of production hostname validation. Add a test verifying a **valid next link is followed once** and inspect actual requests and headers.

### 18.3. MockWebServer Cannot Replace Database Consistency Tests

A mock server can script responses:

~~~text
Page 0 offset=0 returns [F,E,D]
Insert G before next request
Page 1 offset=3 returns [D,C,B]
~~~

This test demonstrates **duplicate D**. It does not prove a backend using snapshot isolation returns accurate results or that an index supports keyset seeks. You need DB integration tests covering concurrent writes, `ORDER BY` ties, deletions, and cursor predicates against the real DB engine and collation.

### 18.4. Edge-Case Tests for Tokens and Statuses

Create fixtures to test:

- **Blank/repeating `nextCursor`**, `hasMore=true` with null cursor, `hasMore=false` with remaining cursor.
- **Negative/non-increasing `nextOffset`**, page index exceeding max, payload exceeding `MAX_PAGE_BYTES`.
- **Link with two `next` values**, relations other than `next`, quoted titles with commas, relative targets, and cross-origin Links.
- **401/403/429/503** with JSON/error Content-Type; **200 HTML login**.
- Timeouts on response headers and body; gzip responses exceeding bounds after decompression.
- Cursor expiring mid-job with API returning 400/410 per contract.
- Job cancelled between DB commit and checkpoint.
- Concurrent dataset modifications during an offset scan.

All tests must enforce finite timeouts and shut down servers, response bodies, sockets, and custom reactors/connection providers.

### 18.5. Pagination and Aggregation Test Matrix

| # | Scenario | What Must Be Proven |
| --- | --- | --- |
| 1 | Offset 0, limit 100 | URL/query matches contract. |
| 2 | One-based vs zero-based page | Does not skip or double-fetch first page. |
| 3 | Large offset | Overflow blocked; deep pagination budget bounded. |
| 4 | Server returns `nextOffset` != `offset+limit` | Uses `nextOffset` per contract instead of skipping records. |
| 5 | `nextOffset` unchanged or decreasing | Stops with non-progress error. |
| 6 | Empty `items` with valid `nextOffset` | Follows API semantics rather than stopping prematurely. |
| 7 | Short page while `hasMore=true` | Does not assume last page unless specified by contract. |
| 8 | Total count changes | Does not treat live total as an absolute snapshot. |
| 9 | `ORDER BY` without unique tie-breaker | Tests duplicates/skips when sort keys tie. |
| 10 | Insert before offset between 2 pages | Demonstrates duplicates/skips can occur. |
| 11 | Delete before offset between 2 pages | Verifies records can be missed. |
| 12 | Keyset `(timestamp,id) DESC` | Next predicate and unique ordering work correctly. |
| 13 | Opaque cursor with `+ / =` | Query encode/decode preserves token verbatim. |
| 14 | Another tenant's cursor | Resource server rejects; client never reuses wrong checkpoint. |
| 15 | Expired cursor | Stops/restarts/reconciles per policy; never skips. |
| 16 | Repeating cursor | Detects cycle before issuing next request. |
| 17 | `hasMore=true`, cursor null | Reports invalid metadata. |
| 18 | `hasMore=false`, cursor present | Reports contradictory metadata. |
| 19 | Empty page with fresh `nextCursor` | Bounded empty/page limits and valid progress. |
| 20 | Missing `hasMore` | Never defaults to Boolean false and stops silently. |
| 21 | Same-origin `Link rel=next` | Parses and follows exact URL. |
| 22 | `Link rel=first` before `next` | Does not pick first link as next. |
| 23 | Link containing URL with commas | Does not mis-split inside `<...>`. |
| 24 | Quoted Link title with commas | Does not split quoted parameter. |
| 25 | Multiple Link field lines | Parser collects all header values. |
| 26 | `Link rel="next prev"` | Matches `next` token inside relation list. |
| 27 | Duplicate `rel=next` | Fails closed instead of picking arbitrarily. |
| 28 | Link anchor override | Supported only if allowed by context policy; strict example rejects. |
| 29 | Next Link to non-allowlisted host | Zero network requests/tokens sent. |
| 30 | Next Link via HTTP downgrade | Rejected before connect. |
| 31 | Same-origin Link altering tenant/filter | Does not widen job scope. |
| 32 | DNS rebinding or proxy resolving private IP | Egress policy blocks actual destination. |
| 33 | 302 `Location` instead of 200 `Link` | Never auto-follows past policy. |
| 34 | 200 HTML login page | Never parsed as page; classified as session failure. |
| 35 | 401 `invalid_token` | Reacquires per policy without infinite loop. |
| 36 | 403 `insufficient_scope` | Not retried like 429/503. |
| 37 | 429 `Retry-After` | Bounded delay, shared quota respected. |
| 38 | 503 then recovery | Backoff/jitter and total retry budget enforced. |
| 39 | 304 cache revalidation | Empty body not mistaken for pagination EOF. |
| 40 | JSON page exceeding byte/item cap | Fails bounded-memory, cleans up body. |
| 41 | Crash after DB commit before checkpoint | Idempotent replay, no duplicate effects. |
| 42 | Crash after checkpoint before record writes | Atomicity design prevents lost records. |
| 43 | User A/B or tenant A/B running concurrently | Cursors, bearers, caches, and checkpoints stay isolated. |
| 44 | Slow downstream sink | Backpressure, bounded queues, no unbounded accumulation. |
| 45 | HTTP/2 across multiple partitions | Stream concurrency capped; no 429 storm. |
| 46 | Cancellation mid-body read | Cancels/closes stream; never commits bad checkpoint. |
| 47 | API returning `206 Partial Content` | Does not confuse Range/`Content-Range` with page APIs. |
| 48 | Cached page stale relative to snapshot | Reports inconsistent output or uses snapshot-specific caching. |

### 18.6. You Do Not Need All 48 Checks in One Unit Test

Split across layers:

- **Unit tests:** `nextOffset`/`nextCursor` progression, Link lexer/parser, URL allowlists, deadlines/attempt budgets, and checkpoint state machines.
- **HTTP integration tests:** real JDK/RestClient/WebClient over sockets; statuses, bodies, headers, redirects, encoding, multiple Link fields, and cleanup.
- **DB integration tests:** stable tie-breakers, keyset predicates, concurrent inserts/updates/deletes, idempotent writes, and transactional checkpoints.
- **Security tests:** wrong-tenant cursors, Link SSRF, TLS/credential scoping, log redaction, and egress IP blocks.
- **Load/soak tests:** large datasets, memory bounds, per-page latency, rate limiting, HTTP/2/connection pooling, and recovery.

A test asserting only **`pagesFetched=100`** does not prove data is **complete and unique**. Business verification must assert stable IDs/versions, expected snapshot records, absence of duplicate effects, and job status.

## 19. Five Real-World Integration Scenarios

### 19.1. Admin UI Showing 25 Records at a Time

Suppose an admin UI opens page 5 of 1,000 customers, where data mutates infrequently over short windows. **Offset/page pagination** is typically suitable:

~~~text
GET /v1/customers?page=5&size=25&sort=createdAt,desc
~~~

Still verify **whether `page=5` is one-based or zero-based**, server size caps, stable sort tie-breakers, and whether total count reflects a live view. The UI should display **page 5 as of fetch time**, not promise a record stays on the exact same page when data mutates.

**Do not fetch all 1,000 customers** just to render 25; ensure the app does not prefetch page N+1 eagerly before the user asks.

### 19.2. Syncing 10 Million Events by Cursor

An audit service syncs new event logs ordered by **sequence ASC, eventId ASC**. Cursor/keyset pagination fits better than deep offsets:

~~~text
GET /v1/events?limit=500&cursor=<opaque>
200 items=[...], nextCursor=...

Worker:
  validate response
  write events idempotently
  commit checkpoint per batch
  continue until snapshot/watermark boundary
~~~

Questions to answer:

- Does the cursor represent a **snapshot** or only a position on a live view?
- If records arrive late, does the provider guarantee a stable sequence?
- Does the cursor expire? Can it resume after 12 hours of downtime?
- Can you create **partitions by tenant/date** with independent cursors?
- Does the audit sink enforce a unique index **(tenant,eventId)** and versioning rules?

An audit system with strict completeness requirements generally needs a **change feed/CDC, transaction log, or snapshot export**, rather than relying solely on opaque cursors from an arbitrary endpoint.

### 19.3. SaaS CRM Returning Link Header with `rel=next`

An API returns:

~~~http
HTTP/1.1 200 OK
Link: <https://api.example.com/v1/contacts?limit=50&cursor=C2>; rel="next"
Content-Type: application/json

{"items":[{"id":"c1"}]}
~~~

The client should:

1. Read **Link** from headers rather than guessing from body counts.
2. Parse the exact **next relation** among Link values.
3. Resolve relative URIs if needed.
4. Check **scheme/host/port/path**, filter/tenant context, and actual egress destination.
5. Attach tokens only when the resource origin/audience is permitted.
6. Verify status, body size, and record IDs, continuing until no `rel=next` remains per contract.
7. Enforce `maxPages`/deadlines/attempts and checkpoint after durable writes.

If a Link target points to a CDN for file downloads, policy may permit cross-origin access **with separate credentials**; never grant every external URL access to CRM tokens simply because it appeared while parsing `Link next`.

### 19.4. Syncing Financial Invoices with Snapshots and Reconciliation

For payment data, "exact total revenue" requires a reliable **snapshot/watermark**. For example, a provider supports:

~~~text
POST /v1/reports  -> 202 Accepted + reportId
GET /v1/reports/{reportId} -> status=ready, snapshotId=S
GET /v1/reports/{reportId}/rows?cursor=... -> pages
~~~

This is a **hypothetical API** illustrating snapshot exports; report creation may be a POST with an idempotency key per provider contract. The client must **poll job status with deadlines/backoff**, pull pages bound to snapshot S, persist records/versions, and reconcile total counts/amounts against report metadata if available.

Never sum live offset pages fetched over 30 minutes and label it "settlement report as of time T" without a snapshot. For financial data, every duplicate/missing record requires a reconciliation workflow.

### 19.5. An Aggregator Calling Three Upstreams for a Dashboard

~~~mermaid
flowchart TD
    U["Dashboard request"] --> G["Aggregator service"]
    G --> A["Orders API: paginated"]
    G --> B["Inventory API: paginated"]
    G --> C["Pricing API: batch lookup"]
    A --> D["Merge by stable IDs with bounds"]
    B --> D
    C --> D
    D --> R["Dashboard summary"]
~~~

If the frontend SLA is 1 second while Orders API takes 200 pages, **do not traverse the entire collection inside a synchronous request**. Use precomputed summaries, materialized views, incremental sync, or server-side aggregate endpoints. HTTP/2 or parallelization does not bypass total latency budgets and backend quotas.

For a dashboard needing only **order counts by status**, ask the API for **aggregate counts** or maintain a verified cache/state rather than pulling every page just to count.

### 19.6. When a Page Fails Mid-Way

Suppose a job runs up to page 37:

~~~text
Pages 0..36: fetched and committed
Page 37: 429, Retry-After: 3
After bounded retry: 503
Overall deadline exhausted
~~~

Correct state:

~~~text
jobStatus = PARTIAL
lastCommittedPage = 36
checkpoint = continuation after page 36
failureKind = retry_budget_exhausted
nextAction = resume when schedule/owner policy allows
~~~

Never report **COMPLETED** just because 3,700 records were processed; nor delete the checkpoint and restart an uncontrolled live-offset scan. On resume, validate cursor validity, query fingerprint, tenant/snapshot, and idempotent sink behavior.

### 19.7. When Upstream Returns a Total Count Different from Traversed Items

Suppose `total=100` on page 1, yet the job receives 104 items after redirects/updates. This may happen because `total` is an **estimate**, lacks a snapshot, contains duplicates, changed filters, or reflects a server bug. Never simply **truncate** to 100 and declare accuracy.

Record the discrepancy, check `total` documentation, compare unique records and snapshot IDs, and choose to:

- Accept a **live total estimate** if permitted by contract.
- Require a snapshot/export when exact counts are needed.
- Run reconciliation/incremental scans when interleaved updates happen.
- Report **inconsistent/partial** if divergence exceeds thresholds unacceptable to the business.

### 19.8. Multi-Tenant Pagination

A worker serving multiple tenants needs a **dedicated job context** per tenant: Bearer registration, filters, cursor/checkpoint, limits, quotas, and sink keys. Never use a shared global **currentCursor** or URL-only page cache across tenant A and tenant B.

When tenants share a connection pool, HTTP/2 connection reuse **never authorizes** sharing bearer tokens, cookies, or pagination state. Attach tokens and queries per HTTP request rather than storing them as default headers on a cross-tenant shared client.

## 20. Common Misconceptions and Anti-Patterns

| Misconception | Consequence | Fix |
| --- | --- | --- |
| **API returned 100 items, so that is the whole collection.** | Processes only page 1. | Follow `next`/`hasMore`/Link/total per contract. |
| **Offset and page are the same number.** | Skips or duplicates pages. | Know page base and offset formula. |
| **`offset += requestedLimit` is always right.** | Skips items if server caps/filters differently. | Use `nextOffset` or exact contract. |
| **`items.size() < limit` always means the last page.** | Stops early when server returns partial pages. | Use documented termination metadata. |
| **`items=[]` always means the end.** | Stops while valid next cursor/link remains. | Distinguish intermediate empty vs terminal per API. |
| **HTTP 404/429/503 means end of pages.** | False completion reports. | Classify statuses/errors and retry appropriately. |
| **Offset is stable even without ORDER BY.** | Rows reorder across requests. | Stable sort, unique tie-breaker. |
| **ORDER BY created_at is unique.** | Ties cause duplicates/skips. | Add `id` or a unique stable key. |
| **Offset scans are unaffected by inserts.** | Window shifts duplicate/skip items. | Snapshots, keyset/cursor, reconciliation. |
| **Cursors always guarantee snapshots.** | Updated/deleted records still affect scans. | Check provider's consistency level. |
| **A cursor is a Base64-encoded page index.** | Editing tokens corrupts state/signatures. | Treat cursors as opaque. |
| **Still follow `nextCursor` even when `hasMore=false`.** | Traverses out of contract or loops. | Validate metadata consistency. |
| **Null cursor means server error.** | May be normal termination. | Check `hasMore`/contract. |
| **No limit on cursors/pages.** | Infinite loops, quota exhaustion. | Max pages, repeated token detection, deadlines. |
| **First Link header is always next.** | Follows `first`/`prev`/`canonical` by mistake. | Parse `rel=next` properly. |
| **Split Link by raw commas.** | Corrupts URIs/queries/quoted titles. | RFC 8288 parser or valid lexer. |
| **`rel=next` is an HTTP redirect.** | Expects auto-follow or skips security checks. | Application explicitly follows Link. |
| **Links from a trusted host are always trusted.** | SSRF or Authorization leakage. | Validate every target before connecting. |
| **Same-origin Link guarantees same tenant.** | Query filter tampered, data leaked. | Bind query context + server authorization. |
| **Send immediately after parsing Link.** | Token goes cross-origin or downgrades to HTTP. | Origin/path/egress/credential policy. |
| **Valid TLS hostname stops DNS rebinding.** | May connect to wrong network destination. | Actual-connect/egress policy and TLS identity. |
| **Per-page timeout equals overall deadline.** | Full scan runs minutes or hours. | Global watchdog + per-page remaining budget. |
| **Retrying GET makes aggregation exactly-once.** | Pages may be read/written multiple times. | Idempotent sinks and durable checkpoints. |
| **Retry every exception.** | Invalid cursors/Links/403s retried endlessly. | Retry classification, attempts cap. |
| **HTTP/2 lets you fetch all cursor pages in parallel.** | Next token is unknown; breaks dependency. | Sequential chain; parallelize independent partitions. |
| **`flatMap` with high concurrency always speeds up.** | 429 quotas, memory pressure, out-of-order sinks. | Quota-aligned backpressure/bulkheads. |
| **Collect all items into a List before saving.** | OOM on large datasets. | Bounded streaming/batch writes. |
| **`Mono.cache()` builds a safe HTTP snapshot.** | Shares pages/cursors across users/tenants. | Dedicated cache strategy with identity keys/TTLs. |
| **Logging cursors is fine because they are opaque.** | Tokens can carry secrets/PII/snapshot capabilities. | Redact tokens and Link queries. |
| **Checkpoint before writing page.** | Crashes permanently lose data. | Write durably then commit checkpoint atomically where possible. |
| **After a crash, just reset offset to 0 and append.** | Duplicate effects, inconsistent live scans. | Idempotent upserts + resume/reconciliation. |
| **Initial total count never changes.** | Wrong stop condition on live data. | Understand live estimate vs snapshot semantics. |
| **HTTP 200 guarantees a valid JSON page.** | HTML login/error schemas still return 200. | Content-Type, schema, metadata validation. |
| **Determine response size from Content-Length.** | Body may be huge/decompressed. | Enforce actual byte and decode bounds. |
| **Skip closing body on non-200 status.** | Connection pool leaks/starvation. | Try-with-resources / `releaseBody`. |
| **Vary/ETag alone isolates per-user caches.** | Personalized data leaks. | Auth-sensitive cache directives and identity isolation. |
| **Success means fetching all pages, no sink checkpoint needed.** | Uncommitted data can be lost. | Distinguish fetched, committed, and completed. |
| **Share one global token/cursor across tenants.** | Auth/data leaks across users. | Per-identity scan contexts and checkpoints. |

### 20.1. Signs You Must Stop the Scan Immediately

Do not push forward when:

- A Link target is blocked by URL/egress policy.
- A cursor repeats, `nextOffset` stops advancing, or page count exceeds cap.
- Status is 200 yet schema, items, or required pagination metadata are missing/contradictory.
- 401/403 cannot be resolved under token policy.
- Cursor belongs to a different tenant/filter/snapshot or expired without a recovery strategy.
- Record IDs/versions are invalid enough that idempotent sink behavior cannot be guaranteed.
- Overall deadline/attempt/byte/record budgets are exceeded.
- Checkpoints cannot commit safely.

A job stopping for these reasons must record a categorized **FAILED or PARTIAL** status—never silently returning an empty List to produce a false completion report.

### 20.2. When Duplicate Data Appears, What to Ask First?

1. Does the API use live offsets or cursors/snapshots?
2. Does the sort order include a **unique tie-breaker**?
3. Was data inserted, deleted, or updated during the scan?
4. Was a cursor/page retried or re-read after a crash?
5. Can the same order ID have multiple valid **versions**?
6. Does the sink enforce unique keys and idempotent upserts?
7. Are multiple workers processing the same partition or checkpoint concurrently?

**Duplicate records** and **duplicate side effects** are distinct issues. Re-reading a record can be normal in an at-least-once system, provided sinks are idempotent and business metrics do not double-count.

### 20.3. When Data Appears Missing

Do not check only total request counts. Reconcile stable record IDs/versions against snapshots/exports or authoritative provider counts. Inspect query filters/tenants, offset arithmetic, 1-based vs 0-based indexing, redirect/Link contexts, swallowed 429s, total count semantics, and whether checkpoints committed before sink writes finished.

If the API lacks strong consistency contracts, you may need **overlapping incremental windows and reconciliation**, not raising `maxPages` indefinitely.

## 21. Production Deployment Checklist and Self-Check Exercises

### 21.1. Pre-Deployment Checklist for Paginated HTTP Clients

1. **Identify the official pagination strategy:** offset/page, cursor, or Link; never guess from endpoint names.
2. **Verify page base and limit semantics:** `page=0` vs `1`, offset as row count vs page index, max page size, and server caps.
3. **Define exact termination conditions:** `nextOffset=null`, `nextCursor=null`, `hasMore=false`, absent `rel=next`, or `total` per contract.
4. **Never use empty or short pages as EOF** unless explicitly guaranteed by the API.
5. **Use stable sorting with a unique tie-breaker**, or confirm the server enforces matching ordering.
6. **Know the consistency level:** live read, keyset, snapshot token, watermark, or export.
7. **Never claim exactly-once** without idempotent sinks, checkpoint atomicity, and matching data consistency.
8. **Keep cursors opaque**; never decode, edit, or increment tokens yourself.
9. **Bind cursors/checkpoints to tenant, filter, sort, snapshot, API version, and authorization context.**
10. **Parse Link per RFC 8288**, handling multiple field lines, quoted strings/commas, `rel=next`, and duplicate/ambiguous links.
11. **Never confuse `Link rel=next` with HTTP `Location` redirects**; govern both with explicit policies.
12. **Validate every next URL before making a new request:** scheme, exact origin, port, path, query context, and actual egress destination.
13. **Never copy Authorization, Cookie, or API keys to other hosts** when Links or redirects change origins.
14. **Block HTTP downgrades and SSRF** using URL policies combined with network/egress controls.
15. **Cap page counts, records, bytes, empty pages, Link headers, and repeated cursors/URLs.**
16. **Enforce an overall scan deadline and per-phase timeouts**, including body reads and sinks.
17. **Enforce a total retry budget, per-page max attempts, backoff/jitter, and `Retry-After` policies.**
18. **Distinguish 401/403/429/503/invalid_cursor/TLS/URL rejections** instead of swallowing errors into empty pages.
19. **Never parallelize dependent cursor chains**; parallelize partitions/pages only when consistency allows.
20. **Use bounded-memory aggregation** or streaming/batch writes; avoid unbounded dataset accumulation.
21. **Use stable IDs/versions for deduplication/upserts** rather than assuming every page is unique.
22. **Commit checkpoints after durable writes**, transactionally where possible, with a resume/reconcile strategy.
23. **Never cache personalized pages/cursors by URL alone**; apply `Cache-Control`, `Vary`/ETag, and identity isolation properly.
24. **Measure pages fetched/committed, records seen/written, duplicates, latency, retries, rate-limit waits, and partial failures.**
25. **Never log raw cursors, Link URL queries, Bearer tokens, or personal data** in logs, traces, or metrics.
26. **Test against real HTTP sockets** for query encoding, Link headers, redirect handling, status/body checks, and cleanup.
27. **Test DB consistency** with concurrent inserts/deletes/updates, sort ties, and cursor predicates.
28. **Test mid-job failures:** 429, 503, expired cursors, malformed JSON, oversized bodies, network resets, and cancellation.
29. **Test zero network requests** to Link targets denied by origin/egress policies.
30. **Prepare runbooks** for incomplete scans, checkpoint recovery, upstream schema changes, and export fallbacks.

### 21.2. Decision Tree: Choosing a Pagination Strategy

~~~mermaid
flowchart TD
    A["Need to read many records over HTTP?"] --> B{"Goal?"}
    B -->|"UI jump to page N"| C{"Small/stable dataset or snapshot?"}
    C -->|Yes| D["Offset/page with stable sort"]
    C -->|No| E["Live offsets carry risk; consider cursor UI"]
    B -->|"Long-running sync/export"| F{"Provider supports snapshot/change feed?"}
    F -->|Yes| G["Snapshot/change feed + cursor/checkpoint"]
    F -->|No| H{"API has cursor/Link next?"}
    H -->|Yes| I["Follow server continuation with validation"]
    H -->|No| J["Offset incremental windows + reconciliation"]
    I --> K["Bounded sink + idempotent upsert"]
    J --> K
    G --> K
~~~

No single option fits every API. **Offset** suits random access and stable sets, **cursor/keyset** suits deep sequential traversal, and **Link** is how a server expresses HTTP navigation and can wrap either offset or cursor. Regardless of choice, honor **server contracts, consistency, and security boundaries**.

### 21.3. Hands-On Exercises

**Exercise A — Offset:** Build a mock server returning three pages with `nextOffset` 0 → 50 → 100 → null. Add a response where `nextOffset` fails to advance on page 2; the client must raise a **non-progress** error and never send a fourth request. Attach `maxPages` and a deadline.

**Exercise B — Cursor:** Mock a server returning token **abc+def/==**, then another token, and finally `hasMore=false`. Inspect recorded requests to verify query encoding neither turns plus into space nor decodes the cursor. Then return a repeating token to verify cycle detection.

**Exercise C — Link:** Return a Link header containing `first`, `prev`, and `next` with a comma inside a quoted title. The parser must select `rel=next` accurately and resolve the URI against the current page. Test a Link to another host: **zero network requests** may reach that target.

**Exercise D — Concurrency:** Use a test database with multiple rows sharing `created_at`; compare an offset scan under concurrent inserts/deletes against a keyset sort on **(created_at, id)**. Count duplicate/missing items relative to the initial snapshot. Note that cursors can still hit issues if sort keys mutate.

**Exercise E — Recovery:** Simulate a crash right after committing page 3 yet before writing the checkpoint. Resuming re-reads page 3. Use unique keys / idempotent upserts to avoid duplicate side effects; then test writing the checkpoint before items to observe data loss risk.

### 21.4. Self-Check Questions

1. How do `page=3` and `offset=3` differ? When is a page zero-based vs one-based?
2. Why is `ORDER BY created_at` alone insufficient for stable pagination?
3. With `limit=3`, how does inserting a record at the head between two offset pages create a duplicate?
4. If the server returns 80 items when `limit=100` while `hasMore=true`, what should the client do?
5. May an opaque cursor be decoded to extract an offset and incremented manually?
6. For keyset `DESC` on **(created_at, id)**, what comparison predicate fetches the next page?
7. Does keyset guarantee a snapshot if records modify their sort keys between requests?
8. Is **`nextCursor=null`** always an error or can it mean termination? Based on what contract?
9. How should **`hasMore=true`** with a missing `nextCursor` be handled?
10. When a cursor expires, why shouldn't you silently reset to page 1 and append?
11. Which RFC defines the Link header? How does `rel=next` differ from HTTP `Location`?
12. Why shouldn't you split a Link header on commas?
13. Given two links `rel=first` and `rel=next`, can you simply take the first URI?
14. Which page URI should a relative Link URI be resolved against?
15. When a next Link has a spoofed hostname or changed port, when must the client check it?
16. Is a same-origin Link that changes the `tenant` query parameter safe?
17. Why doesn't **`HttpRequest.timeout`** guarantee a total deadline across hundreds of pages and body processing?
18. Does a page GET returning 429 mean data has ended?
19. When can retrying a page GET return different results due to live data?
20. Why does TCP connection count differ from HTTP request count under HTTP/2?
21. Can you call 10 next cursors concurrently before receiving the tokens from the server?
22. How do `pagesFetched` and `pagesCommitted` differ when a job crashes?
23. Why can checkpointing before a DB write cause lost records?
24. Does a `HashSet` of order IDs guarantee receiving the latest update when a record appears twice?
25. Do `Vary: Cookie` or `ETag` automatically isolate cached data by tenant?
26. How do you prove a denied Link target receives zero network requests?
27. When should you use a snapshot export instead of live pages?
28. If an API returns a 200 HTML login page, why must it not be treated as an empty page?
29. With 10,000 items and `limit=100`, can you always assert exactly 100 requests will occur?
30. What data must a cursor checkpoint protect, and what context must it bind to?

**Conclusion:** **Offset pagination** locates pages arithmetically—easy to use, yet costly at deep offsets and prone to duplicates/skips on live sets. **Cursor pagination** uses server-issued tokens, typically fitting deep sequential reads and often backed by keyset seeks, yet **does not create snapshots** unless guaranteed by the provider. The **Link header** per RFC 8288 expresses navigation relations without dictating whether the backend uses offsets or cursors, and **next-page URLs must never be trusted blindly**. A reliable Java HTTP client understands the exact contract, **validates every continuation**, protects tokens, enforces budgets and bounded retries, aggregates with **bounded memory**, checkpoints after durable writes, and reconciles mutating data.

### References

- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) — Link field, target/context, relation types, and link parameters.
- [RFC 5988 — Web Linking (obsoleted by RFC 8288)](https://www.rfc-editor.org/rfc/rfc5988) — Link header history.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI references, relative resolution, and authority.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — GET, methods, statuses, `Retry-After`, redirects, and representation metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — `Cache-Control`, `ETag`, `Vary`, and shared/private caches.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — protecting access tokens in HTTP requests.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlists/egress controls for externally supplied URLs.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2, redirects, timeouts, and connections.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — status, URI, headers, and response body.
- [Java SE 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html) — reading multiple Link header values.
- [Java SE 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — `URI.resolve` and parsing.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, request factories, and `ResponseEntity`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP clients, status/response handling, and codecs.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — redirects, pooling, TLS, timeouts, and HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Flux/Mono, concat, backpressure, error handling, and cancellation.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON parsing and data binding for Java DTOs/records.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — testing HTTP pagination/statuses/headers over sockets.
