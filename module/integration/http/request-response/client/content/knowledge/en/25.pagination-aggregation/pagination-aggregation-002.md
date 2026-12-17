# Termination Conditions, Empty Pages, and Maximum Page Limits

An integration system needs to fetch all orders from a partner API. The first request returns 100 orders, and the second request returns an **empty list**, yet the response still includes `hasNext: true` and `nextCursor`. If the client stops immediately on the empty page, the report will miss data. Conversely, if the client simply waits for an empty page while the server keeps returning **the same cursor**, the loop can make infinite HTTP calls, exhausting the connection pool and quota.

This lesson belongs to the **Pagination and Aggregation** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, aligned with designing reliable HTTP clients on **Java 21**, **JDK HttpClient**, **Spring Framework 6.1 / Spring Boot 3.3 RestClient**, and **Spring WebClient / Reactor Netty**. The focus is on **when data actually ends, when an empty page is still valid, when to stop due to guards**, how to report complete vs incomplete results, and handling retries, timeouts, response errors, connection pooling, memory bounds, and abnormal network testing.

**Principle:** An empty page does not automatically mean the last page. A page shorter than the page size does not automatically mean the last page. Hitting `maxPages` does not prove all data was read. Only a termination condition defined by the **pagination contract** proves EOF; other guards only ensure execution does not exceed limits.

## 1. Three Questions to Answer Before Writing the Loop

1. **What indicates another page exists?** `hasNext`, `nextCursor`, `Link: rel="next"`, `totalPages`, `nextOffset`, or an item-count rule guaranteed by the API?
2. **What does an empty page mean?** Last page, valid page where all records were filtered out, a shard with no items, or inconsistent metadata?
3. **What are the safety guards?** Maximum page count, total items, bytes, operation deadline, cursor cycle detection, retry count, and cancellation?

### 1.1. Natural Termination vs. Guard-Induced Stop

| Termination | Evidence | Reported Status |
|---|---|---|
| **COMPLETE** | API contract proves no next page exists | Data complete within snapshot/contract scope |
| **PAGE_LIMIT** | Processed maximum pages while next still exists | Incomplete |
| **ITEM_LIMIT** | Adding items would exceed budget | Incomplete |
| **DEADLINE** | Overall time budget expired | Incomplete |
| **CURSOR_CYCLE** | Next token equals current or previously seen token | Protocol error, incomplete |
| **HTTP_FAILURE** | 429/503/timeout/retries exhausted | Incomplete |
| **CANCELLED** | Caller stopped the job | Incomplete |
| **CONTRACT_ERROR** | Missing or contradictory metadata | Cannot conclude EOF |

If `maxPages=10` and page 10 still returns `hasNext=true`, you **must not** record `complete=true`. Either throw a typed exception or return a partial result with `complete=false` and a clear stop reason; never silently return a List as if it were complete.

### 1.2. Page Item Count Can Differ from Requested Size

A page may return 0, 1, 50, or 100 items even when requesting `size=100` because:

- The API enforces a lower maximum page size.
- Access-control filters are applied after pagination.
- A shard/partition currently holds no items.
- Data mutated between requests.
- The API uses cursors and next tokens without guaranteeing full pages.
- The server intentionally returns partial pages for load shedding.

**Never infer EOF from item count unless the contract guarantees it.**

## 2. Pagination Models and Proper Stop Conditions

| Method | Request | Preferred Stop Signal | Pitfalls |
|---|---|---|---|
| Page number + totalPages | `?page=0&size=100` | Current page is the last page per metadata | Wrong 0/1-based index, `totalPages` changes |
| Page number + hasNext | `?page=1&size=100` | `hasNext=false` | Stopping prematurely on empty/short page |
| Offset + limit | `?offset=100&limit=100` | Next offset / `hasMore` / `totalCount` per contract | Inserts/deletes cause skips/duplicates |
| Opaque cursor | `?cursor=opaque-token` | No valid cursor left or `hasMore=false` | Repeated/cycling/expired token |
| Keyset | `?afterId=id-42` | No next key per contract | Non-unique sort key |
| Link header | `Link: <...>; rel="next"` | No next link per contract | Link cycle, SSRF, redirects |
| Short page | `?page=N&size=100` | `items.size()<100` **only if guaranteed** | Filtering/size caps produce mid-stream short pages |
| Empty page | `?offset=N` | `items=[]` **only if guaranteed** | Nonterminal empty page mistaken for EOF |

An API may combine multiple signals: `totalPages`, `hasNext`, `nextCursor`. When they disagree, **do not pick whichever signal is most convenient** to stop; define precedence according to partner documentation and report a protocol anomaly if the contract requires them to match.

## 3. An Empty Page Is Not Necessarily the Last Page

### 3.1. Empty Page With Next Still Present

```json
{
  "items": [],
  "page": 2,
  "pageSize": 100,
  "totalPages": 5,
  "hasNext": true
}
```

If the API confirms `totalPages`/`hasNext` as valid navigation signals, the client processes page 2 (with 0 items) and **continues to page 3** if budget remains.

Cursor API:

```json
{
  "items": [],
  "nextCursor": "c-103",
  "hasMore": true
}
```

This may be stepping across an empty shard or filtering window. The new cursor is proof of navigation progress; `itemCount=0` is not sufficient to stop.

### 3.2. Non-Empty Page That Is Already the Last Page

```json
{
  "items": [{"id":"o-91"},{"id":"o-92"}],
  "nextCursor": null,
  "hasMore": false
}
```

The client must **include those two items in the result and then finish**. There is no need to fetch an extra empty page just because sample code followed offset habits.

### 3.3. Metadata Decision Table

| Items | hasMore | nextCursor | Interpretation Under a Strict-Consistency Contract |
|---:|---|---|---|
| 20 | false | null | Last page, process 20 items |
| 0 | false | null | Empty last page |
| 0 | true | new token | Continue |
| 50 | true | new token | Continue despite short page |
| 0 | true | null | Erroneous or missing metadata |
| 20 | false | new token | Contradiction if contract requires null at EOF |
| 20 | true | current token | Non-progress |
| 20 | true | previously used token | Cycle |

**Note:** This table uses an illustrative contract with both `hasMore` and `nextCursor`. Real APIs may only expose one field; some APIs still return a next token even when the flag is false. Always follow the actual contract rather than applying this table blindly.

### 3.4. Missing Metadata Is Not False

```json
{
  "items": [{"id":"o-12"}]
}
```

If `hasMore` is a required field, you must not deserialize a missing field into a primitive `boolean` defaulting to false and treat it as EOF. Use a nullable type and validation to distinguish **true false** from **missing**. If the API lacks `hasMore`, identify the alternative guaranteed signal.

### 3.5. Types of Empty Pages

| Type | Signal | Handling |
|---|---|---|
| Empty terminal | `items=[]` and confirmed EOF | COMPLETE |
| Empty nonterminal | `items=[]`, valid next | CONTINUE |
| Empty dataset | Initial page empty, `totalPages=0` | COMPLETE per contract |
| Filtered empty | Items failed permission/filter checks | CONTINUE if next exists |
| Shard empty | Partition contains no data | Follow next/snapshot |
| Unexpected empty | Contract forbids empty nonterminal pages | Contract error |
| HTTP error converted to empty | `503` caught and returned as `List.of()` | **Wrong**; preserve HTTP error |

## 4. Termination Conditions per API Style

### 4.1. 0-Based Page Index

With `totalPages=3`, that means **page count**, not the last page index:

```text
pageIndex 0 → 1 → 2 → EOF
totalPages=3, last pageIndex=2
```

After processing the current page:

\[
\text{isLast} \iff \text{pageIndex} + 1 \geq \text{totalPages}
\]

Verify that the response `pageIndex` matches the requested index, `totalPages>=0`, and consistency holds. If `totalPages=0`, the contract must define how an empty dataset is returned; do not issue endless requests looking for a final page.

### 4.2. 1-Based Page Number

With request `page=1` as the first page and `totalPages=3`:

```text
pageNumber 1 → 2 → 3 → EOF
```

After processing the current page, stop when `pageNumber>=totalPages`, with empty-dataset special cases handled per contract. Do not switch 0-based code to 1-based without updating both the initial request and the stop predicate.

### 4.3. Cursor-Based Pagination

```json
{
  "data": [{"id":"o-20"},{"id":"o-21"}],
  "hasMore": true,
  "nextCursor": "eyJhZnRlciI6Im8tMjEifQ"
}
```

The token is **opaque**: do not parse, edit, or decode it unless specified by the partner. Under the illustrative contract:

- `hasMore=false` and next null → EOF.
- `hasMore=true` and valid new next token → continue, even if `data=[]`.
- `hasMore=true` but next missing/blank → contract error.
- Next equals current/seen token → abort cycle.
- Cursor expired / HTTP 400/410 → distinct error, never called EOF.

### 4.4. Link rel=next

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: <https://api.partner.example/v1/orders?cursor=c2>; rel="next"
```

When an API guarantees that the absence of `rel=next` means end of pages, that is the stop predicate. Parse per HTTP Link semantics (RFC 8288); do not split headers naively, because a single response can contain multiple link values and quoted parameters.

**Next URLs are untrusted data**: only accept an HTTPS origin/port/path allowlist, protecting against SSRF, redirects, and leaking Authorization/Cookie headers to foreign hosts. If a link matches an already-requested URL, abort as a cycle.

### 4.5. Short/Empty Page Only

Some legacy APIs have no metadata. For example, every page before the last is **guaranteed full** with 100 items:

```text
page 0 = 100
page 1 = 100
page 2 = 37  → EOF under this contract
```

Only with such an explicit guarantee may you stop when `items.size()<pageSize`. If the server filters after pagination, returns fewer items than requested, or exhibits eventual consistency, this condition can drop data.

For APIs that only guarantee "empty page = end", the loop can stop on an empty page, **but still enforce `maxPages`/deadline** and handle HTTP errors separately.

## 5. Never Swallow HTTP Errors into an Empty Page

Wrong:

```java
try {
    return fetchPage(page);
} catch (Exception ignored) {
    return List.of(); // Wrong: creates a fake EOF when network/API fails.
}
```

A page receiving HTTP 429, 503, timeout, TLS failure, decode error, or malformed schema **is not a page with `items=[]`**. Classify errors, retry within limits when safe, or fail with a structured error.

### 5.1. Consecutive Empty Pages

Suppose an API allows:

```text
page 10: items=[] next=11
page 11: items=[] next=12
page 12: items=[] next=13
...
```

You can set `maxConsecutiveEmptyPages` to detect abnormal streaks, but hitting the guard must report **EMPTY_STREAK_ABORT**, not COMPLETE. For APIs that legitimately have many empty pages, this guard can trigger false positives; `maxPages`/deadline are more general safety bounds.

### 5.2. Do Not Rely Solely on Item Count to Detect Progress

A cursor can advance across many empty pages and still represent valid navigation progress. Conversely, a server might return **the exact same 100 items** every time while `nextCursor` still changes; diagnosing data quality also requires checking record IDs/snapshots, though item duplication by itself does not prove an infinite loop. Do not reject valid repeated records if the contract permits repeated events; track cursor cycle tokens and guards first.

## 6. Page Limits Are Guardrails, Not EOF

A pagination loop must have a finite budget. If a limit is hit while metadata still indicates more data exists, **never return a List as if the scan completed**.

| Guard | Protects Against | When EOF Not Reached |
|---|---|---|
| `maxPages` | Infinite loops, request amplification | PAGE_LIMIT, incomplete |
| `maxItems` | Unbounded aggregate, heap pressure | ITEM_LIMIT |
| `maxBytes` | Oversized body/decoded data | BYTE_LIMIT |
| `deadline` | Total operation exceeding time SLA | DEADLINE/cancellation |
| `maxAttemptsPerPage` | Retry storms on a single page | RETRY_BUDGET |
| `maxConsecutiveEmptyPages` | Abnormal streak of empty pages | EMPTY_STREAK, not EOF |
| `maxCursorLength` | Malicious tokens, log/memory amplification | CONTRACT_ERROR |
| `maxInFlightPages` | Pool starvation/fan-out | Bounded concurrency |
| `maxPageSize` | Upstream unable to handle large pages | Validate per contract |

**Off-by-one trap:** with `maxPages=10`, the client may process at most 10 pages. If page 10 says `hasMore=false`, that is **COMPLETE**. If page 10 says `hasMore=true`, that is **PAGE_LIMIT**. Do not fetch page 11 just to "check."

### 6.1. Never Truncate Data Silently

Wrong pattern:

```java
for (int page = 0; page < maxPages; page++) {
    all.addAll(fetch(page).items());
}
return all; // Unknown whether EOF was reached.
```

Appropriate model if business allows partial results:

```java
public enum StopReason {
    EOF, PAGE_LIMIT, ITEM_LIMIT, BYTE_LIMIT,
    DEADLINE, CURSOR_CYCLE, CONTRACT_ERROR,
    HTTP_FAILURE, CANCELLED
}

public record ScanResult<T>(
        java.util.List<T> items,
        int pagesFetched,
        boolean complete,
        StopReason reason,
        String checkpointReference) {}
```

Only `reason=EOF` may set `complete=true` per contract. If the business requires "the complete list," **throw a typed exception** when hitting a guard rather than returning a partial list that can be misunderstood. Checkpoint tokens/URLs can be sensitive; store them in protected vault/job metadata and never log them raw.

### 6.2. Sizing Budgets from Quotas and SLOs

Suppose you need 50,000 items with requested page size 250. Theoretical page count:

\[
P=\left\lceil\frac{50000}{250}\right\rceil=200
\]

However, effective page size may be smaller, and empty nonterminal pages may occur. Setting `maxPages=200` does not guarantee fetching all 50,000 items. Account for quotas, retry budgets, deadlines, item sizes, and data mutations.

Do not pre-create millions of tasks just because upstream reports a huge `totalPages`; always enforce safe caps and decide whether to partition work by snapshot.

## 7. Preventing Repeating Cursors, Looping Links, and Non-Progress

Cycle example:

```text
cursor=null -> next=A
cursor=A    -> next=B
cursor=B    -> next=A   (already seen)
```

Self-loop example:

```text
cursor=K -> next=K
```

If you only check that next is non-null, the client can run forever. Guards must check:

1. Valid token, non-null and non-blank when `hasMore=true`.
2. Token length/encoding within contract bounds.
3. Next token differs from the currently sent token.
4. Next token has not appeared in any prior request.
5. `maxPages` and deadline even when every token is fresh.
6. Never decode/modify opaque cursors unless required by the API.
7. Never log raw cursors or credentials embedded in queries.
8. Expired cursor (HTTP 400/410 per API) is an error, never called EOF.

### 7.1. The Seen-Token Set Must Also Be Bounded

A `HashSet<String>` of used tokens takes O(pages) memory, but `maxPages` bounds the number of entries. Also enforce a max cursor length. For streams running continuously for months, use a different checkpoint/window detection strategy; never keep an unboundedly growing HashSet.

### 7.2. Link rel=next Is Untrusted Data

```http
Link: <https://api.partner.example/v1/orders?cursor=A>; rel="next"
```

Check for duplicate/repeated URLs to detect cycles. If the server returns a next URL pointing to `http://169.254.169.254/latest/meta-data/`, reject it: allow only an HTTPS host/port/path allowlist, inspect redirects/DNS routes, and never forward Authorization/Cookie headers to out-of-scope hosts. Parse Link headers per RFC 8288, not naive splits or regexes.

## 8. Java 21: Cursor Paginator with EOF, Cycle Guard, and Budget

Assume the partner's illustrative contract:

- First request uses `cursor=null`.
- Response has non-null `items` list and `hasMore` boolean.
- `hasMore=false` pairs with `nextCursor=null`.
- `hasMore=true` pairs with a new non-blank token.
- The HTTP adapter ensures valid status/body and bounded per-page size.

The following Java code returns **complete data or throws an error**, never returning partial data as success.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class CursorPager {
    private CursorPager() {}

    public record Page<T>(
            List<T> items, String nextCursor, boolean hasMore) {
        public Page {
            items = List.copyOf(Objects.requireNonNull(items));
        }
    }

    public record Policy(
            int maxPages, int maxItems, Duration deadline) {
        public Policy {
            if (maxPages <= 0 || maxItems <= 0) {
                throw new IllegalArgumentException(
                        "Budgets must be positive");
            }
            Objects.requireNonNull(deadline);
            if (deadline.isNegative() || deadline.isZero()) {
                throw new IllegalArgumentException(
                        "Deadline must be positive");
            }
        }
    }

    @FunctionalInterface
    public interface Fetcher<T> {
        Page<T> fetch(
                String cursor, Duration remainingBudget)
                throws Exception;
    }

    public static <T> List<T> collect(
            Fetcher<T> fetch, Policy policy) throws Exception {

        long startedAt = System.nanoTime();
        long deadlineNanos = policy.deadline().toNanos();

        int pagesFetched = 0;
        String cursor = null;
        Set<String> requestedTokens = new HashSet<>();
        List<T> output = new ArrayList<>();

        while (true) {
            long elapsed = System.nanoTime() - startedAt;

            if (elapsed >= deadlineNanos) {
                throw new ScanException("DEADLINE");
            }
            if (pagesFetched >= policy.maxPages()) {
                throw new ScanException("PAGE_LIMIT");
            }
            if (cursor != null &&
                    !requestedTokens.add(cursor)) {
                throw new ScanException("CURSOR_CYCLE");
            }

            Duration remaining =
                    Duration.ofNanos(deadlineNanos - elapsed);

            Page<T> page = Objects.requireNonNull(
                    fetch.fetch(cursor, remaining));

            pagesFetched++;

            if (page.items().size()
                    > policy.maxItems() - output.size()) {
                throw new ScanException("ITEM_LIMIT");
            }
            output.addAll(page.items());

            if (!page.hasMore()) {
                if (page.nextCursor() != null) {
                    throw new ScanException(
                            "CONFLICTING_END_METADATA");
                }
                return List.copyOf(output); // Natural EOF.
            }

            String next = page.nextCursor();
            if (next == null || next.isBlank()
                    || next.length() > 4096) {
                throw new ScanException("INVALID_NEXT_CURSOR");
            }
            if (next.equals(cursor)
                    || requestedTokens.contains(next)) {
                throw new ScanException("CURSOR_CYCLE");
            }

            cursor = next;
        }
    }

    public static final class ScanException
            extends RuntimeException {
        public ScanException(String reason) {
            super(reason);
        }
    }
}
```

**Key points to understand:**

- An empty page with a valid next token still **continues and counts as a fetched page**.
- Items on the last page are appended to `output` before returning.
- If the last page is page `maxPages`, the result is still COMPLETE.
- If page `maxPages` still has a next token, the next iteration stops **before sending an extra request**.
- `maxItems` caps the number of records in `output`, **not bytes or the memory cost of each item**. The HTTP adapter must enforce max response bytes and per-page counts.
- `remainingBudget` only helps if the fetcher actually enforces timeouts/deadlines/cancellation across HTTP calls, retries, and decoding.
- The example omits retries. If adding retries, place them inside the fetcher without exceeding the overall budget.
- Validate config durations with an upper bound to avoid `Duration.toNanos()` overflow.
- The example contract requires `nextCursor=null` at EOF. If a real API uses different rules, adapt validation to match that contract.
- If a real API needs partial results, define a different return type with `complete=false` and a checkpoint; never use `catch (Exception) return output`.

### 8.1. Sequence Example with an Empty Page

```text
Initial:  [A, B], hasMore=true,  next=X
Cursor X: [],     hasMore=true,  next=Y
Cursor Y: [C],    hasMore=false, next=null
```

The complete result is `[A,B,C]`, with **3 pages** fetched, not 2. If the budget is `maxPages=2`, it must report `PAGE_LIMIT` rather than returning `[A,B]` as if complete.

### 8.2. Do Not Force Repeated Records into "Non-Progressing Cursor"

A new cursor may repeat an item due to API eventual consistency, deduplication, or event streams. You can record a `duplicate_item_count` metric and deduplicate by stable ID if the domain permits, but **cycle guards** should rely on cursor/navigation metadata. Deduplication does not recover skipped records.

## 9. Page Number: totalPages, totalCount, and Off-by-One Bugs

With response:

```json
{
  "page": 0,
  "size": 100,
  "totalPages": 3,
  "totalCount": 245,
  "items": [{"id": "order-1"}]
}
```

For a 0-indexed API, the last page has index 2. For a 1-indexed API, the last page has `pageNumber=3`. Never confuse `totalPages` (page count) with `lastPageIndex` or `totalCount` (record count).

### 9.1. 0-Based Page-Number Scanner with maxPages

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntFunction;

public final class NumberedPager {
    public record Page<T>(
            int index, int totalPages, List<T> items) {}

    public static <T> List<T> collect(
            IntFunction<Page<T>> fetch,
            int maxPages, int maxItems) {

        if (maxPages <= 0 || maxItems <= 0) {
            throw new IllegalArgumentException(
                    "Invalid pagination budgets");
        }

        List<T> output = new ArrayList<>();

        for (int index = 0; index < maxPages; index++) {
            Page<T> page = fetch.apply(index);

            if (page == null || page.items() == null
                    || page.index() != index
                    || page.totalPages() < 0) {
                throw new IllegalStateException(
                        "Invalid page metadata");
            }

            if (page.totalPages() == 0) {
                if (index == 0 && page.items().isEmpty()) {
                    return List.of(); // Empty dataset by contract.
                }
                throw new IllegalStateException(
                        "Conflicting totalPages=0");
            }

            if (index >= page.totalPages()) {
                throw new IllegalStateException(
                        "Page index outside totalPages");
            }

            if (page.items().size()
                    > maxItems - output.size()) {
                throw new IllegalStateException("ITEM_LIMIT");
            }

            output.addAll(page.items());

            if (index + 1 >= page.totalPages()) {
                return List.copyOf(output);
            }
            // Empty/short page is not EOF here.
        }

        throw new IllegalStateException(
                "PAGE_LIMIT: more pages may remain");
    }
}
```

This pattern preserves `items` from the last page, does not stop on empty pages, and never calls beyond `maxPages`. It does not yet include request timeouts, overall deadlines, HTTP failures, total response bytes, or snapshot semantics: those belong in the HTTP adapter and policy.

`IntFunction` does not declare checked exceptions; production code can use an interface `fetch(index) throws IOException/InterruptedException` or an appropriate wrapper.

### 9.2. The totalPages Formula

With `totalCount=245` and `effectivePageSize=100`, if guaranteed by contract:

\[
\text{totalPages}=\left\lceil\frac{245}{100}\right\rceil=3
\]

However, an API might cap page size, filter records after pagination, or compute `totalCount` from a different snapshot. Never derive `totalPages` from `requestedPageSize` without knowing the effective size and contract.

### 9.3. Metadata Changing Between Requests

If page 0 reports `totalPages=10` and page 1 reports `totalPages=9` due to data mutations, a loop relying on the new value can skip items. If the API guarantees a stable snapshot, treat the change as a contract error; if the API provides live totals, document weak consistency and apply checkpoints/backfill. Never spawn millions of tasks just because `totalPages` metadata is huge.

## 10. Offset Pagination Under Mutating Data

Offsets rely on position within a sorted set. Consider:

```text
t0: [D, C, B, A]
GET offset=0&limit=2 -> [D, C]

Insert E at the head of the list between the two fetches.

t1: [E, D, C, B, A]
GET offset=2&limit=2 -> [C, B]

C is read twice; A may be skipped depending on the stop condition.
```

**Terminating cleanly per the response does not mean the full dataset is consistent** if the collection is mutating. Mitigations:

- Point-in-time snapshot / consistent snapshot token if supported by upstream.
- Cursor/keyset with a stable, unique sort key, adding ID as a tie-breaker for identical timestamps.
- Fixed watermark cutoff across the scan when appropriate for the domain.
- Deduplicating stable IDs reduces duplicates, though **it does not recover missing items**.
- Checkpoints, reconciliation, and backfilling regions that may have drifted.
- Never change query sort/filter parameters between pages.

### 10.1. Guarding Offset Arithmetic

\[
\text{offset}=\text{pageIndex}\times\text{pageSize}
\]

Java should compute this using checked `long` arithmetic:

```java
long offset = Math.multiplyExact(
        (long) pageIndex, (long) pageSize);

if (offset > MAX_ALLOWED_OFFSET) {
    throw new IllegalArgumentException(
            "Offset exceeds upstream limit");
}
```

An API may cap maximum offset or process deep offsets very slowly. Never raise `maxPages` unboundedly to bypass upstream design limits.

## 11. Java 21 JDK HttpClient: Fetching Exactly One Page Over HTTP

The HTTP adapter layer should make URI encoding, status checks, TLS, timeouts, and JSON decoding explicit. The pagination layer decides EOF and guards. Example response:

```json
{
  "items": [
    {"id":"o-1","amount":1000}
  ],
  "hasMore": true,
  "nextCursor": "opaque+token/with=special"
}
```

Java 21 example with Jackson:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

public final class OrderPageHttpAdapter {
    public record OrderDto(String id, long amount) {}

    public record RemotePage(
            List<OrderDto> items,
            Boolean hasMore,
            String nextCursor) {}

    private final HttpClient client;
    private final ObjectMapper mapper;
    private static final String BASE =
            "https://api.partner.example/v1/orders?limit=100";

    public OrderPageHttpAdapter(
            HttpClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public CursorPager.Page<OrderDto> fetch(
            String cursor, Duration remaining)
            throws IOException, InterruptedException {

        String url = BASE;
        if (cursor != null) {
            // Encode one query value according to partner URI contract.
            url += "&cursor=" + URLEncoder.encode(
                    cursor, StandardCharsets.UTF_8);
        }

        long timeoutMillis = Math.max(1L, remaining.toMillis());

        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofMillis(timeoutMillis))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Partner HTTP " + response.statusCode());
        }

        RemotePage parsed = mapper.readValue(
                response.body(), RemotePage.class);

        if (parsed == null || parsed.items() == null
                || parsed.hasMore() == null) {
            throw new IOException("Missing page metadata");
        }
        if (parsed.items().size() > 100) {
            throw new IOException(
                    "Unexpected page item count");
        }

        return new CursorPager.Page<>(
                parsed.items(),
                parsed.nextCursor(),
                parsed.hasMore());
    }
}
```

Usage:

```java
CursorPager.Policy policy = new CursorPager.Policy(
        200, 50_000, Duration.ofSeconds(30));

List<OrderPageHttpAdapter.OrderDto> orders =
        CursorPager.collect(adapter::fetch, policy);
```

**Limitations to understand:**

- `BodyHandlers.ofString()` buffers the whole body before returning; it works for small JSON pages, but **you need max response bytes** (e.g., a custom bounded stream/BodyHandler) if upstream is untrusted. Max items alone does not protect against a single massive item.
- `URLEncoder` applies form-style encoding for query values. If the API uses different URI encoding, apply the proper URI builder/contract; never append raw cursors containing `+`, `&`, or `=` to the URL.
- Host/port in `BASE` must come from an allowlisted config; never use arbitrary next URLs to prevent SSRF.
- JDK request timeout does not replace an overall deadline across pages, retries, and decoding.
- If HTTP 429/503 includes `Retry-After`, retry in the adapter when safe and budget allows; never turn errors into `items=[]`.
- HTTP 204/404/410 can mean EOF **only if the contract states so**, not as a universal rule.
- TLS trust/hostname verification, proxy auth, and user/session credentials must be handled properly; never share one credential jar across users.
- The example lacks full-byte counting or business-level cancellation; add them in production.

## 12. Spring RestClient: Page DTO, HTTP Statuses, and Encoded Cursors

Spring Framework 6.1 `RestClient.retrieve()` by default reports HTTP 4xx/5xx errors via exceptions (unless using a custom handler), while DNS/TCP/TLS/timeout failures may surface through `ResourceAccessException` or its cause chain. Never convert these errors into an empty page.

Model metadata with `Boolean` instead of primitive `boolean` to **detect missing fields**:

```java
import java.util.List;

public record PartnerPage(
        List<OrderDto> items,
        Boolean hasMore,
        String nextCursor) {}
```

Sample adapter:

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class PartnerRestGateway {
    private final RestClient rest;

    public PartnerRestGateway(RestClient rest) {
        this.rest = rest;
    }

    public CursorPager.Page<OrderDto> fetchPage(String cursor) {
        try {
            PartnerPage page = (cursor == null)
                    ? rest.get()
                        .uri("/v1/orders?limit=100")
                        .retrieve()
                        .body(PartnerPage.class)
                    : rest.get()
                        .uri("/v1/orders?limit=100&cursor={c}", cursor)
                        .retrieve()
                        .body(PartnerPage.class);

            if (page == null || page.items() == null
                    || page.hasMore() == null) {
                throw new IllegalStateException(
                        "Invalid pagination response");
            }

            return new CursorPager.Page<>(
                    page.items(),
                    page.nextCursor(),
                    page.hasMore());

        } catch (RestClientResponseException ex) {
            throw new PartnerHttpFailure(
                    ex.getStatusCode().value(), ex);
        } catch (ResourceAccessException ex) {
            throw new PartnerTransportFailure(ex);
        }
    }
}
```

`OrderDto`, `PartnerHttpFailure`, and `PartnerTransportFailure` are application-defined classes; import them per your project and configure `RestClient` with an allowlisted HTTPS base URL.

**Production readiness checklist for this code:**

- URI variables are properly encoded, avoiding raw cursor concatenation in queries.
- Client transport has appropriate connect/response/pool acquisition timeouts, plus an **overall deadline** for the full scan.
- Response body bytes, JSON depth, and per-page item counts are bounded.
- Never instantiate a new RestClient or connection pool per page.
- Tokens/cookies in headers match the service/user/tenant; never reuse a global user session.
- 429/503 errors are handled conditionally; never blanket-retry `RestClientResponseException`.
- `exchange(...)` differs from `retrieve()`: when using an exchange callback, handle status and response lifecycle yourself.
- Validate `nextCursor` and page metadata in the pagination layer right after decoding.
- If response Content-Type is wrong or the body is invalid, report a decode/contract error, not EOF.

### 12.1. HTTP Statuses Are Not Automatic Stop Conditions

| Case | Primary Classification | Automatically Treat as EOF? |
|---|---|---|
| `200` + valid page | Page data | Per metadata |
| `204 No Content` | No response body | **Only if contract defines EOF as 204** |
| `206 Partial Content` | HTTP Range semantics or custom contract | Do not assume remaining pages |
| `304 Not Modified` | Conditional cache response | Not a fresh empty page |
| `400` cursor malformed | HTTP client/contract | No |
| `401/403` | Auth/authorization | No |
| `404` | Not found | Do not assume out-of-range |
| `410 Gone` | Possibly expired cursor/snapshot | No; follow contract/restart policy |
| `416` | Range Not Satisfiable | Not a general pagination EOF |
| `429` | Rate limit | `Retry-After` and deadline when safe |
| `500/502/503/504` | Server/gateway HTTP errors | Conditional retry |
| `HttpTimeoutException` | Local JDK timeout | No fabricated HTTP status |
| `SSLHandshakeException` | TLS trust/identity/protocol | Do not retry and treat as empty page |

A 5xx error is not proof that the dataset ended; a 404 when requesting past the last page **is EOF only if explicitly documented by the API**. Never translate gateway status 504 into a local network timeout, or vice versa.

## 13. WebClient: Handling Reactive Page Chains Without Silent Truncation

WebClient/Reactor Netty can fetch pages via `Mono<Page>` and emit items via `Flux<Item>`. However, streaming does not automatically ensure proper termination.

### 13.1. The `expand` + `take(maxPages)` Trap

```java
Flux<PartnerPage> pages = fetchPage(null)
        .expand(page -> page.hasMore()
                ? fetchPage(page.nextCursor())
                : Mono.empty())
        .take(100);
```

This pattern has issues:

- `take(100)` can **complete normally** after emitting 100 pages even though the API still has more.
- If the caller attaches `collectList()`, the result looks complete while silently truncated.
- No protection against repeating tokens, looping URLs, or invalid metadata.
- No `maxItems`, deadline, or max response bytes.
- Depending on operator scheduling, the next page request may already be created before the guard notices.
- If `hasMore` is nullable, the code can throw NPE or mis-map.

A pagination runner must **explicitly raise a `PAGE_LIMIT` error when next still exists**, never using `take(maxPages)` as proof of EOF.

### 13.2. Sequential Walk Example with Lazy Next Fetch

```java
import java.util.HashSet;
import java.util.Set;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCursorPager {
    private final int maxPages = 100;

    // Real HTTP adapter implements status/timeout/body limits.
    private Mono<PartnerPage> fetchPage(String cursor) {
        throw new UnsupportedOperationException(
                "Implement using WebClient");
    }

    public Flux<OrderDto> items() {
        // Fresh state per subscription.
        return Flux.defer(() ->
                walk(null, 0, new HashSet<>()));
    }

    private Flux<OrderDto> walk(
            String cursor, int pagesFetched,
            Set<String> seenNextTokens) {

        if (pagesFetched >= maxPages) {
            return Flux.error(
                    new IllegalStateException("PAGE_LIMIT"));
        }

        return fetchPage(cursor)
                .flatMapMany(page -> {
                    if (page == null || page.items() == null
                            || page.hasMore() == null) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Invalid page"));
                    }

                    Flux<OrderDto> current =
                            Flux.fromIterable(page.items());

                    if (!page.hasMore()) {
                        if (page.nextCursor() != null) {
                            return Flux.error(
                                    new IllegalStateException(
                                        "Conflicting EOF"));
                        }
                        return current; // EOF.
                    }

                    String next = page.nextCursor();
                    if (next == null || next.isBlank()
                            || next.length() > 4096
                            || next.equals(cursor)
                            || !seenNextTokens.add(next)) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Cursor cycle/malformed"));
                    }

                    return current.concatWith(
                            Flux.defer(() ->
                                    walk(next,
                                            pagesFetched + 1,
                                            seenNextTokens)));
                });
    }
}
```

**Limitations and lifecycle of this example:**

- Each page is processed sequentially; the next fetch starts only once `current` finishes emitting per downstream demand.
- The Set is scoped to a single subscription; `Flux.defer` prevents multiple users from sharing one mutable set.
- Empty nonterminal pages emit 0 items and still move to the next request.
- If page 100 says more data remains, `walk(next,100,...)` emits an error **before issuing request 101**.
- If the consumer already received items from earlier pages and a later page errors, that is a **partial stream before `onError`**. Never commit non-rollbackable state as if complete; use a staged sink, transaction/checkpoint, or explicit completion.
- Add `maxItems`/bytes, cancellation, auth context, overall deadline, rate limiting, and retry policy.
- `Flux.timeout(Duration)` limits signal wait intervals, **not necessarily the total job deadline**. For a total deadline, manage an absolute budget or enforce it at the job layer.
- For concurrency/fan-out, never change this to `flatMap(fetchPage, unboundedConcurrency)`; cursors depend on previous pages, and budgets/rate limits must hold.

### 13.3. WebClient Adapter for One Page

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<PartnerPage> fetchPartnerPage(
        WebClient client, String cursor) {

    WebClient.RequestHeadersSpec<?> request =
            (cursor == null)
                    ? client.get().uri("/v1/orders?limit=100")
                    : client.get().uri(
                            "/v1/orders?limit=100&cursor={c}", cursor);

    return request.retrieve()
            .bodyToMono(PartnerPage.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                            "Missing page body")));
}
```

`retrieve()` by default converts HTTP 4xx/5xx into `WebClientResponseException`. DNS/TCP/TLS/timeout failures surface as request/transport exceptions. Never catch all errors into `Mono.just(new PartnerPage(List.of(), false, null))`.

Codec `maxInMemorySize` bounds buffering per JSON value in many cases; total pages still require `maxPages`/`maxItems`. For large responses, consider a streaming decoder/`Flux<DataBuffer>` and a bounded item sink.

## 14. Retries, Timeouts, and "Never Advance Before Success"

A resilient pagination runner must bind each HTTP attempt to the **request key** currently being scanned.

```mermaid
sequenceDiagram
    participant C as Paginator
    participant H as HTTP client
    participant P as Partner API
    C->>H: Fetch cursor=C7
    H->>P: GET /orders?cursor=C7
    P--xH: Connection reset / 503
    H-->>C: Typed failure
    Note over C: Keep C7, do not advance to next
    C->>C: Retry policy / backoff / deadline
    C->>H: Retry cursor=C7
    H->>P: GET /orders?cursor=C7
    P-->>H: 200 items + next=C8
    H-->>C: Validated Page
    C->>C: Process/commit page per policy
    C->>C: Advance cursor=C8
```

**Invariant:** advance the cursor only after the page has been received and validated successfully; if data must be persisted, define clearly whether "commit items/page and checkpoint" is atomic or relies on replay/dedup if mid-way failure occurs.

### 14.1. Retry Statuses per Contract

| Error | Retry GET Page? | Notes |
|---|---|---|
| 400 cursor malformed | No | Bad request/token |
| 401/403 | Not blindly | Auth policy; bounded refresh under the right identity |
| 404/410 cursor expired | Only per restart policy | May need a new snapshot; do not call EOF |
| 429 | Possibly | Honor `Retry-After`, rate quota, and deadline |
| 502/503/504 | Possibly | Backoff+jitter, cap attempts, deadline |
| Connect reset/timeout | Possibly | Do not advance cursor; retry same params |
| TLS PKIX/hostname failure | No | Fix security configuration |
| JSON decode/metadata conflict | Usually no | Contract/schema issue |
| Local cancellation | No | Caller stopped |
| Partial page processing failure | Depends on checkpoint/sink | Avoid creating duplicates/side effects |

### 14.2. Retry-After, maxAttempts, and Deadlines

- `maxAttempts` must clarify whether the initial attempt counts.
- Every retry preserves the exact same cursor, filters, sort, and snapshot token.
- Honor `Retry-After` on 429/503, with max backoff and jitter.
- If remaining deadline is insufficient to wait and retry, stop with `DEADLINE`.
- Enforce a total retry budget across the entire job, not just per page: 200 pages × 4 attempts can total 800 HTTP calls.
- Never retry user-specific pages using another user's cookie or token.

### 14.3. Multi-Layer Timeouts

A page can wait on connection pool acquire, TCP connect, proxy CONNECT/TLS, response headers, and body decoding. **Per-request timeout** does not cover the entire multi-page scan or sink persistence. Track an overall deadline from operation start and pass the remaining budget to the fetcher; when the deadline expires, cancel decisively and report incomplete.

### 14.4. When a Response Is Lost After the Server Processed It

GET generally has safe semantics for retries, though you should not assume an HTTP exchange is guaranteed side-effect-free outside the contract. For POST-based search/pagination endpoints or APIs creating cursor sessions, each retry can allocate server state; require an idempotency/operation ID per contract and clean up snapshot/cursor resources on completion.

## 15. Bounded Aggregation and Page-by-Page Streaming

There are two output modes:

**A. Aggregate all items in memory** — suitable when record counts are small, `maxItems` is enforced, and each item's size is bounded.

**B. Process page-by-page / item-by-item** — suitable for large datasets, writing to files/DBs/queues in chunks; requires checkpoints and explicit partial-effect semantics.

```mermaid
flowchart TD
    A["Fetch page"] --> B{"Response valid?"}
    B -->|"No"| X["Retry / fail, no advance"]
    B -->|"Yes"| C["Process items bounded"]
    C --> D["Persist/commit + checkpoint if required"]
    D --> E{"EOF by metadata?"}
    E -->|"Yes"| F["COMPLETE"]
    E -->|"No"| G{"Pages/items/deadline budget?"}
    G -->|"Exceeded"| H["ABORTED / PARTIAL, never complete"]
    G -->|"Available"| I["Next cursor/page"]
    I --> A
```

### 15.1. Why maxPages Alone Does Not Guarantee Bounded Memory

100 pages × 10,000 items/page = 1 million objects, and each object can hold multi-MB JSON fields. `maxPages` only caps HTTP round trips. Add `maxItems`, per-page item counts, max serialized/decoded bytes, JSON depth, overall deadlines, and output storage quotas.

A `Flux<OrderDto>` can stream item-by-item, yet `collectList()` re-aggregates; an oversized JDBC batch or unbounded cache also breaks memory budgets. End-to-end streaming requires a bounded sink, backpressure, and proper lifecycle management.

### 15.2. Idempotent Sinks and Checkpoints

Suppose a job writes to a DB:

```text
page C7:
  data A,B,C written
  process crashes before saving checkpoint C8

Restart:
  re-fetch page C7
  data A,B,C may repeat
```

Solutions:

- Upsert/dedup by stable key and snapshot/version.
- Combine data commit and checkpoint in one transaction if in the same DB and allowed by contract.
- Outbox/at-least-once processing when going through queues.
- Never advance the stored cursor before item writes succeed.
- Scope checkpoints to tenant/filter/snapshot and expiry.
- For expired cursors, define a restart/backfill policy rather than resuming indefinitely with stale tokens.

Persist checkpoints only after page validation and sink acceptance. If returning partial results, expose clear status to the caller.

## 16. Completeness Within a Single Scan: Snapshots, Sorting, and Filters

A job that reads through all pages per metadata can still miss or duplicate records if upstream mutates between requests. Distinguish:

- **Pagination completeness:** reached EOF per navigation metadata.
- **Snapshot consistency:** pages belong to a consistent dataset version/view.
- **Business completeness:** all items within business scope were processed/committed.
- **Transport success:** every request completed and its response decoded.

Satisfying only one does not guarantee the other three.

### 16.1. Query Invariants Across Pages

Keep stable:

- Tenant/user identity and authorization scope.
- Filters such as `createdAfter`, `status`, `region`.
- Sort order, tie-breaker, and page size if required by contract.
- Snapshot/cutoff time, currency/timezone/locale if they affect items.
- Upstream hostname and API version.
- HTTP headers affecting representation, such as `Accept` or language.
- Client session/cookies if the API paginates per session.
- Request correlation/job ID and snapshot token when present.

If page 0 fetches `status=PAID` orders and page 1 accidentally switches to `status=ALL`, even valid next cursors do not preserve the intended dataset.

### 16.2. totalCount Is an Observation, Not Always "Truth"

An API might return:

```json
{
  "items": [{"id":"o-1"}],
  "totalCount": 12000,
  "totalCountApproximate": true,
  "nextCursor": "opaque-next"
}
```

`totalCount` may be an estimate or live count. Never stop solely because `aggregatedItems.size()==totalCount` unless permitted by contract; deduplication, filtering, deletions, and mutations can invalidate the count.

If total records require auditing, log `reportedTotal`, `observedCount`, `uniqueCount`, and snapshot/cutoff version **as separate figures** instead of forcing them to match across all models.

### 16.3. Non-Unique Sort Keys

Keyset pagination on `createdAt` can skip records sharing the same timestamp if the next filter only uses `createdAt > lastCreatedAt`. Require a unique sort key such as `(createdAt,id)` and compare tuples under committed ordering. Never invent single-key tokens if the upstream issues opaque cursors with internal logic.

### 16.4. Live Feeds Differ from Snapshot Exports

An event feed may never have an EOF. If the API is a **long-running stream**, do not reuse "fetch until empty page then complete" logic for a subscription job. Instead, use bounded polling windows, watermarks, or batch cutoffs, reporting "window processed" rather than "all data forever."

## 17. Security of URIs, Cursors, Auth, and Page Caching

Pagination parameters and next links are often treated as benign data, yet they can contain:

- Signed cursors scoped to a tenant/session.
- Snapshot tokens or continuation secrets.
- Resource identifiers/PII in query strings.
- URLs pointing to foreign hosts (SSRF vector).
- Huge `limit` parameters causing DoS.
- Filters allowing cross-tenant reads if authorization is missing.

### 17.1. Next Links Need an Allowlist

Given response:

```http
Link: <https://api.partner.example/v1/orders?cursor=A>; rel="next"
```

The validator must enforce allowed hostname and port, HTTPS, endpoint-owned path, no userinfo, matching tenant/snapshot scope if declared in tokens, and no unexpected filter shifts. If redirects occur, validate every `Location`. Never forward Authorization or Cookie headers to unauthorized origins.

### 17.2. Never Log Raw Cursors

An opaque cursor can hold query state or signatures, sometimes acting as a capability token. In logs/metrics, replace with:

- `cursor.present=true/false`.
- `cursor.length` if permitted.
- An approved HMAC/opaque fingerprint for correlation that cannot replay the token.
- `page_index`, `next_present`, `stop_reason`.

Never put raw cursors, URI queries, or Authorization headers into metric labels, trace baggage, or error messages. If checkpoints must be stored for resume, keep them in storage with tenant/job access controls and expiry.

### 17.3. Auth/Cookie Context Must Remain Fixed

A multi-user backend can share a thread-safe HTTP transport, **but must never share user-session `CookieManager` instances**. Alice's pagination job must use Alice's credentials/cookies across every page and retry. If the session expires mid-job, never fall back to a service admin cookie or Bob's session.

### 17.4. Page Caching Must Be Keyed by Identity and Query

An application cache keyed only by `page=0` or `cursor=null` can serve Alice's items to Bob. When caching personalized pages, keys must include tenant, principal, authorization scope, filters, sort, snapshot, cursor, and API version, with contract-compliant TTL/invalidation. For sensitive data, **not caching** may be safer. HTTP `Cache-Control` does not automatically govern custom Redis/Caffeine/Spring caches.

### 17.5. Response Body Memory Protection

Even with `maxPages=5`, a malicious server can send a 10 GB JSON page. Bound:

- Per-request `Content-Length` if present, though never trust the header alone.
- Actual bytes read and decoded bytes.
- JSON depth, field count, and string size.
- Items per page and total items.
- Error body previews; never log entire bodies.
- Stream/file sinks with quotas for large payloads.

Keep TLS certificate and hostname verification enabled; never disable TLS checks to retry pagination.

## 18. Observability: Know Why It Stopped and How Much Was Read

A scan should be able to answer:

1. Which page/cursor did the request start from?
2. How many pages were fetched (including empty ones)?
3. How many items were received, and how many were unique?
4. Why did it stop: EOF, budget, cursor cycle, HTTP 5xx, or deadline?
5. Are any streams or requests still unclosed/uncancelled?
6. How many retries occurred, and what were per-page/total durations?
7. Which snapshot and tenant scope were used, in safe metadata form?

### 18.1. Suggested Metrics and Tracing

| Field/Metric | Example | Meaning |
|---|---|---|
| `pagination.operation` | orders-sync | Logical name, low cardinality |
| `downstream.service` | partner-orders | Upstream |
| `pagination.scheme` | cursor / offset / page | Policy debugging |
| `pagination.pages_fetched` | 17 | Includes empty pages |
| `pagination.empty_pages` | 2 | Anomaly tracking |
| `pagination.items_received` | 1650 | Total items before dedup |
| `pagination.items_unique` | 1648 | Duplication level |
| `pagination.has_next` | true/false | Metadata observed on last page |
| `pagination.stop_reason` | EOF/PAGE_LIMIT/CYCLE | Completeness assessment |
| `pagination.complete` | true/false | Unambiguous flag |
| `pagination.retry_attempts` | 3 | Retry amplification |
| `pagination.http_status` | 200/429/503 | Actual status |
| `pagination.duration_ms` | 2100 | Total operation time |
| `pagination.page_latency_ms` | 110 | Per request |
| `pagination.cursor_invalid_count` | 0 | Contract anomalies |
| `pagination.snapshot_ref` | opaque safe reference | Consistency |
| `http.client.pool.pending` | 2 | Connection acquire pressure |

Field names are illustrative; do not assume JDK/Spring/Micrometer emits them verbatim. Use **low-cardinality service, operation, scheme, and stop-reason tags**. Never put raw cursors, user IDs, full URLs, or tenant secrets in metric labels.

### 18.2. Operational Alerts

- Sudden rise in `PAGE_LIMIT`: page size changed, dataset grew, or server returns infinite next tokens.
- `CURSOR_CYCLE` appears: upstream bug, misconfigured proxy cache, or unchanged request query.
- `EMPTY_STREAK` climbs: anomalous filter logic/server shard; does not mean end-of-data.
- Frequent 429/503: need rate limits/backoff, not blind concurrency increases.
- Long job duration with very low item count: many empty pages or slow pages.
- Rising pool pending counts: too many pagination jobs or unclosed response streams.
- Complete rate drops after deploy: regression in stop predicate or DTO deserialization.

### 18.3. Safe Diagnostic Event Template

```text
operation=partnerOrders.scan
scheme=cursor
requested_page_index=27
items_in_page=0
next_present=true
stop_reason=CONTINUE
total_pages_fetched=28
elapsed_ms=4200
http_status=200
retry_attempts=0
cursor_value=[REDACTED]
```

When the job stops due to `maxPages`:

```text
operation=partnerOrders.scan
pages_fetched=100
last_has_more=true
complete=false
stop_reason=PAGE_LIMIT
cursor_value=[REDACTED]
```

Never record `complete=true` or fake status codes to make dashboards look "green."

## 19. Stop-Condition and Empty-Page Test Matrix

Tests must use a **mock HTTP server or controlled fake page fetcher**, not just assert the final List size.

| Test | Sequence/Response | Expected |
|---|---|---|
| Empty dataset | First page `items=[]`, EOF=true | COMPLETE, 1 page if contract specifies |
| Last page has items | `[A,B]`, `hasMore=false` | COMPLETE, retains A and B |
| Empty nonterminal | `[A]`, next=X; `[]`, next=Y; `[B]`, EOF | COMPLETE, A+B, 3 pages |
| Short nonterminal | Page 20/100 items, next present | CONTINUE |
| 0/1-based pages | Correspondingly numbered API | No skipped first/last page |
| `totalPages=0` | Initial empty per contract | COMPLETE, no loop |
| Missing metadata | `hasMore` null | CONTRACT_ERROR, not false |
| Contradictory metadata | `hasMore=true`, `next=null` | CONTRACT_ERROR |
| Contradictory EOF metadata | `hasMore=false`, `next=token` | CONTRACT_ERROR per sample contract |
| Cursor self-loop | A→A | CURSOR_CYCLE |
| Cursor cycle | A→B→A | CURSOR_CYCLE |
| Oversized cursor | `>maxCursorLength` | CONTRACT_ERROR before request |
| Opaque token with special chars | plus/slash/equals | Correct URI query encoding |
| `maxPages=1`, EOF on page 1 | One request, no next | COMPLETE |
| `maxPages=1`, next remains | One request, next still present | PAGE_LIMIT, no 2nd request |
| Exact `maxPages=N` | EOF on page N | COMPLETE |
| `maxItems` equals item count | Exact items, EOF | COMPLETE |
| `maxItems` smaller than page data | Page exceeds budget | ITEM_LIMIT |
| `maxItems` met with next remaining | Next page has more items | ITEM_LIMIT/limit policy, not COMPLETE |
| Deadline expires before fetch | Zero remaining | DEADLINE, no request |
| Deadline expires mid-page | Slow server | Cancel/stop incomplete |
| 429 + `Retry-After` | 429 then 200 with same cursor | Bounded retry, no skip |
| 503 mid-chain | 503 then 200 with same cursor | Do not advance before success |
| TLS handshake failure | Invalid test cert | TLS error, no fake EOF |
| Proxy 407 | CONNECT auth failure | Proxy error, not EOF |
| HTTP 204 | No body | EOF **only per contract** |
| HTTP 404 | Unknown page | Do not default to EOF |
| HTTP 410 | Cursor expired | Recovery policy, not default EOF |
| Invalid JSON body | Malformed metadata | Decode/contract error |
| Offset concurrent insert | Data added between pages | Detect duplicate/consistency warning |
| Offset concurrent delete | Data deleted | Possible miss; needs snapshot/backfill |
| Repeated items, new token | Legit duplicate events | Do not classify as cursor cycle |
| Link next to another host | Malicious next URL | SSRF protection |
| Repeating Link next | Same normalized URL | Cycle error |
| Redirect with Authorization | Host changed | No credential leak |
| User session changes mid-pages | Another user's token | Reject/context isolation |
| Custom cache key page-index only | Two tenants/users | No cross-user response |
| Cancel mid-scan | Consumer disposes | Stop requests, clean up resources |
| Large response despite small `maxPages` | 1 page > byte limit | BYTE_LIMIT, no OOM |
| Continuous empty pages | 20 empty pages, changing next | Guard per contract, do not report EOF |
| HTTP/2 multiplexing | Multiple concurrent jobs | Bounded pool/streams/concurrency |

### 19.1. Verify HTTP Request Count Too

With `maxPages=5`, asserting only the `PAGE_LIMIT` exception is not enough. The mock server must assert **no 6th request arrived**. For a cursor cycle A→B→A, HTTP calls should stop before requesting token A a second time whenever detectable from the response.

### 19.2. Tests Without Relying on Thread.sleep

Use fake fetchers/clocks, `CountDownLatch`, or controlled mock server responses to simulate:

- Empty nonterminal pages.
- 503 followed by successful retry.
- Slow response exceeding deadline.
- Data mutation between page 0 and page 1.
- Cancellation while waiting for body.
- Upstream returning the same cursor consecutively.

Do not use `Thread.sleep(100)` to "hope" a race happens; deterministic tests make regression checks reliable.

## 20. Java 21 Unit Tests for Stop Conditions and Page Limits

Most of `CursorPager`'s logic can be tested **without network calls** using a fake fetcher that returns `Page<T>` values sequentially. Unit tests should verify both **result contents** and **actual fetch counts**.

### 20.1. Empty Intermediate Pages Must Continue

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CursorPagerTest {
    private static CursorPager.Policy policy(
            int pages, int items) {
        return new CursorPager.Policy(
                pages, items, Duration.ofSeconds(5));
    }

    @Test
    void emptyNonterminalPageDoesNotStop() throws Exception {
        AtomicInteger requests = new AtomicInteger();

        List<String> collected = CursorPager.collect(
                (cursor, remaining) -> {
                    requests.incrementAndGet();

                    if (cursor == null) {
                        return new CursorPager.Page<>(
                                List.of("A"), "X", true);
                    }
                    if (cursor.equals("X")) {
                        return new CursorPager.Page<>(
                                List.of(), "Y", true);
                    }
                    if (cursor.equals("Y")) {
                        return new CursorPager.Page<>(
                                List.of("B"), null, false);
                    }
                    throw new AssertionError("Unexpected cursor");
                },
                policy(5, 10));

        assertEquals(List.of("A", "B"), collected);
        assertEquals(3, requests.get());
    }

    @Test
    void lastPageAtExactBudgetIsComplete() throws Exception {
        AtomicInteger requests = new AtomicInteger();

        List<String> collected = CursorPager.collect(
                (cursor, remaining) -> {
                    requests.incrementAndGet();
                    return cursor == null
                            ? new CursorPager.Page<>(
                                    List.of("A"), "X", true)
                            : new CursorPager.Page<>(
                                    List.of("B"), null, false);
                },
                policy(2, 10));

        assertEquals(List.of("A", "B"), collected);
        assertEquals(2, requests.get());
    }

    @Test
    void pageLimitStopsBeforeExtraHttpCall() {
        AtomicInteger requests = new AtomicInteger();

        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) -> {
                            int n = requests.incrementAndGet();
                            return new CursorPager.Page<>(
                                    List.of("item-" + n),
                                    "next-" + n, true);
                        },
                        policy(2, 10)));

        assertEquals("PAGE_LIMIT", error.getMessage());
        assertEquals(2, requests.get());
    }

    @Test
    void repeatedCursorFailsWithoutInfiniteLoop() {
        AtomicInteger requests = new AtomicInteger();

        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) -> {
                            requests.incrementAndGet();
                            return new CursorPager.Page<>(
                                    List.of(),
                                    "X", true);
                        },
                        policy(10, 10)));

        assertEquals("CURSOR_CYCLE", error.getMessage());
        assertEquals(2, requests.get());
    }

    @Test
    void metadataConflictIsNotTreatedAsEof() {
        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) ->
                                new CursorPager.Page<>(
                                        List.of("A"),
                                        "unexpected",
                                        false),
                        policy(3, 10)));

        assertEquals(
                "CONFLICTING_END_METADATA",
                error.getMessage());
    }

    @Test
    void itemBudgetIsCheckedBeforeAppending() {
        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) ->
                                new CursorPager.Page<>(
                                        List.of(1, 2, 3),
                                        null, false),
                        policy(3, 2)));

        assertEquals("ITEM_LIMIT", error.getMessage());
    }
}
```

These tests verify stop/guard logic, not HTTP status decoding, URI encoding, or TLS/proxy behavior. Write separate integration tests with an HTTP mock server for 429, 503, timeouts, malformed JSON, malicious Link headers, empty responses, cursor loops, and connection resets.

### 20.2. Testing with a Fake Clock Instead of Sleep

To test deadlines deterministically, production runners should inject a monotonic `Clock/Ticker` abstraction, or use Reactor's test scheduler. Do not write tests depending on `Thread.sleep(100)` as they are flaky and load-sensitive.

### 20.3. Testing Fresh Cursors with Repeated Items

A fake fetcher returns:

```text
cursor=null -> items=[A, B] next=X
cursor=X    -> items=[B, C] next=null
```

The scanner can return `[A,B,B,C]`. If the domain requires unique order IDs, the sink deduplicates to `[A,B,C]` while counting duplicates. **Do not treat duplicate item B as a cursor cycle**. Conversely, a cursor cycle can occur even when items differ on every page, so test both cases separately.

## 21. Pagination Incident Review and Troubleshooting Workflow

When a sync job misses data or runs forever:

1. **Identify the pagination contract:** page/offset/cursor/Link, index origin, and stop predicate.
2. **Inspect the last observed page response:** item count, `hasMore`, `nextCursor`, `totalPages`, and HTTP status.
3. **Separate EOF from budgets:** were stop reason and `complete` recorded accurately?
4. **Check empty pages:** are empty nonterminal pages valid? Did logic stop wrongly on `items=[]`?
5. **Check request counts:** did it accidentally issue request `maxPages+1` or repeat the same token?
6. **Check metadata anomalies:** missing `hasMore`, changing `totalPages`, duplicate next links, blank cursors.
7. **Check API errors:** did any code catch 429/503/timeouts and return an empty list?
8. **Check consistency:** dataset mutations, unstable sort keys, missing snapshots/cutoffs.
9. **Check identity/caching:** did tokens/cookies/tenants change across pages or leak via page caching?
10. **Check resilience:** do retries preserve the same cursor, deadline, and `Retry-After`?
11. **Check resources:** unclosed response streams, growing pool pending counts, or JSON bodies exceeding limits?
12. **Reproduce with tests:** fake sequences/HTTP mocks for empty, cycle, `maxPages`, 503, and cancellation.
13. **Mark COMPLETE only after valid EOF:** if aborted, save partial/checkpoint state per contract.
14. **Monitor after fixing:** completion rate, total pages, empty rate, retries, latency, and duplicate count.

### 21.1. Incident Report Template

```text
Job: partnerOrders.export
Pagination: cursor, snapshot=2026-12-11T02:00Z
Pages fetched: 100
Items received: 9,460
Last page: items=[], hasMore=true, nextCursor present
Stop reason: PAGE_LIMIT
Complete: false
HTTP status of last page: 200
Retry attempts: 4 total
Hypothesis: unexpected empty pages + page size below expectation
Action: inspect upstream metadata contract, snapshot and quotas
Do not: mark export complete or hide PAGE_LIMIT
```

This is illustrative data, not a real incident. Cursors must be redacted; distinguish observed figures from hypotheses.

## 22. End-to-End Scenario: OrderSync Scanning Multiple Partner Pages

Suppose a Spring Boot 3.3 service on Java 21 syncs Orders from a partner over HTTPS:

- Endpoint uses an opaque cursor and `hasMore`.
- Page size 100; token expires after 15 minutes.
- Job has an overall 60-second deadline.
- Policy: `maxPages=200`, `maxItems=18,000`, `maxAttemptsPerPage=3`.
- Retries 429/503 with backoff and `Retry-After`; never retries PKIX errors.
- Storage must prevent duplicate orders on job restart.
- The partner serves multiple tenants, so tokens/cookies and caches must remain tenant-isolated.

Simulated sequence:

```text
Page 1  cursor=null: [100 items], next=A
Page 2  cursor=A:    []         , next=B
Page 3  cursor=B:    [80 items] , next=C
Page 4  cursor=C:    HTTP 503   , no page parsed
Retry   cursor=C:    [20 items] , next=null
```

**Correct outcome:**

- Total **successful** pages: 4; HTTP attempts: 5 (due to one retry).
- Items received: 200.
- Empty pages: 1.
- Never jump from C to another next token when page C returns 503.
- Terminates because page 4 has `next=null` and a valid stop flag.
- `complete=true` once page data has been processed/committed per contract.

### 22.1. Variant A — Cursor Cycle

```text
Page 1 -> next=A
Page 2 cursor=A -> next=B
Page 3 cursor=B -> next=A
```

**Outcome:** abort with `CURSOR_CYCLE`, do not request cursor A a second time, and do not mark the job complete. Preserve the checkpoint up to the last safely committed page for reconciliation.

### 22.2. Variant B — Reaching the Exact Page Limit

```text
maxPages=3
Page 1 next=A
Page 2 next=B
Page 3 next=C
```

**Outcome:** stop with `PAGE_LIMIT` while next still exists; do not fetch page 4 and do not return a fake complete List. May produce a partial export labeled "incomplete" if business accepts it.

### 22.3. Variant C — Data Mutation

During an offset scan, one new order is inserted and one old order is deleted. Even though all pages return 200 and the loop reaches EOF, counts may miss or duplicate records. Switch to cursor/snapshot or watermark/backfill; never treat EOF alone as guaranteeing completeness of a mutating dataset.

### 22.4. Variant D — Two Tenants

Tenants T1 and T2 share a Java HttpClient pool but have distinct cookies or access tokens. T1's pagination job must carry T1's context on **every request, retry, and checkpoint**. Never share a cookie jar or cache page keys by cursor alone. Next links to non-allowlisted hosts must be blocked.

### 22.5. End-to-End Architecture

```mermaid
flowchart TB
    S["OrderSync job with tenant/snapshot context"] --> P["Pagination runner"]
    P --> G["HTTP page gateway: JDK/RestClient/WebClient"]
    G --> H["Shared connection pool, request-local auth"]
    H --> API["Partner Orders API"]
    G --> C["Validate status/body/page metadata"]
    C --> P
    P --> B["Bounded sink: upsert + checkpoint"]
    B --> DB["Orders database"]
    P -.-> M["maxPages, maxItems, bytes, deadline"]
    P -.-> R["retry budget, 429/503 backoff"]
    P -.-> O["complete/partial + stop_reason metrics"]
```

Protect **the entire pipeline**, not just the while loop: URI/headers, TLS/auth, HTTP status, codecs, page metadata, checkpoints, connection pools, and output stores.

## 23. Termination Condition Design Checklist

- [ ] Know whether the API uses page number, offset, cursor, or `Link rel=next`.
- [ ] Verified whether page index starts at 0 or 1.
- [ ] Distinguished `totalCount`, `totalPages`, `lastPageIndex`, and effective `pageSize`.
- [ ] Defined a stop predicate **guaranteed by the API contract**.
- [ ] Never blindly treat empty pages or short pages as EOF.
- [ ] Used `hasMore`/`nextCursor` with proper semantics, distinguishing missing/null/false.
- [ ] Defined a clear contract-error policy for contradictory metadata.
- [ ] Never convert HTTP 429/503/timeout/decode failures into `items=[]`.
- [ ] Enforced a finite `maxPages` checked before dispatching the next request.
- [ ] Never returned `COMPLETE` when hitting `maxPages` with next still present.
- [ ] Enforced `maxItems` and per-page bytes/decoded-byte budgets.
- [ ] Enforced overall deadlines, rate limits, and bounded retries.
- [ ] Added cycle guards for self-loops and previously seen cursors/links.
- [ ] Validated token length/format without arbitrarily altering opaque tokens.
- [ ] Enforced HTTPS origin/port/path allowlists for next URLs and controlled redirects.
- [ ] Kept cursors, Authorization, Cookie, and user identifiers out of logs and metrics.
- [ ] Kept auth/tenant/snapshot/filter/sort unchanged across pages.
- [ ] Avoided sharing user-session `CookieManager` across jobs.
- [ ] Distinguished pagination EOF from snapshot consistency.
- [ ] Used stable sorting/snapshots/watermarks/backfill when data mutates.
- [ ] Preserved the same cursor across retries until the page succeeds.
- [ ] Advanced checkpoints only after the sink accepted the page per policy.
- [ ] Avoided silently truncating a `Flux` via `take(maxPages)`.
- [ ] Avoided fanning out cursor pages when next depends on the previous response.
- [ ] Tested empty nonterminal pages, non-empty EOF, and page-limit off-by-one cases.
- [ ] Tested missing metadata, token cycles, malformed next links, and retries.
- [ ] Tested cancellation, body size limits, server 503s, and network resets.
- [ ] Exposed `complete=false` + `stop_reason` for aborted/partial jobs.
- [ ] Instrumented metrics for pages/empty/items/retries/duration/pool pressure.
- [ ] Published "complete" reports only after verifying EOF and commits.

## 24. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Stopping on `items.isEmpty()` for every API | Missing data after empty nonterminal pages | Prioritize contract metadata |
| Stopping on `items.size()<limit` for every API | Missing pages after short pages | Use only if contract guarantees |
| Missing `hasMore` decoded as false | Fake EOF | Nullable field + validation |
| Using `totalCount` instead of `totalPages` | Wrong stop and page counts | Distinguish semantics |
| Confusing page 0 and page 1 | Skipping first/last page | Verify index origin |
| `while (next!=null)` loop without guards | Infinite cursor cycle | Seen tokens + `maxPages`/deadline |
| Unbounded cursor length | Memory/log abuse | Bounded token validation |
| Hitting `maxPages` and returning List | Silent truncation | Exception or explicit partial |
| Sending request `maxPages+1` | Quota violation | Check guard before next fetch |
| Stopping solely on many empty pages | May cut off valid data | Empty streak is an anomaly guard, not EOF |
| Catching 503 and returning empty list | Data loss and hidden upstream errors | Typed HTTP failure/retry |
| Retrying with a new cursor before success | Skips a page | Retry the same cursor |
| Treating 404/410 as default EOF | Ignores invalid/expired cursors | Follow API contract |
| Treating HTTP 504 as an empty page | Misclassification and missing data | HTTP gateway error |
| Skipping TLS/hostname verification on retry | Credential leak risk | Fix trust/certs, fail closed |
| Following arbitrary next URLs | SSRF/token exfiltration | URI origin allowlist |
| Logging raw cursors | Continuation token leak | Redact/appropriate fingerprint |
| Caching pages keyed only by cursor null | Cross-user/tenant responses | Identity-aware keys or no-cache |
| Using another tenant's cursor | Out-of-scope data | Fixed context per job |
| Unbounded aggregation | OOM | Max items/bytes or streaming sink |
| Thinking dedup fixes missing items | False completeness | Snapshot/backfill |
| Offsets on mutating data | Skips/duplicates | Cursor/keyset/snapshot |
| Continuing after snapshot token expires | Contract violation | Restart/reconcile policy |
| Reactive `expand().take(100)` | Completes as if full | Explicit `PAGE_LIMIT` error |
| Treating `Flux.timeout` as total deadline | Slow streams can drag on | Separate overall deadline |
| Checkpointing before DB commit | Record loss on crash | Atomic commit/checkpoint |
| Not closing responses between retries | Pool starvation | Consume/close/cancel |
| Testing only HTTP 200 | Misses empty/cycle/off-by-one bugs | Fault injection + fake fetchers |

## 25. Self-Check Questions

1. Why is an empty page not always the last page?
2. When is it valid to use `items.size()<pageSize` to stop?
3. How does `totalPages` differ from `totalCount` and `lastPageIndex`?
4. With 0-based indexing and `totalPages=3`, what is the index of the last page?
5. With 1-based page numbering and `totalPages=3`, what is the first request?
6. Why can a response containing items still be the last page?
7. If `hasMore=true` and `nextCursor=null`, how should it be handled?
8. If `hasMore` is missing while the DTO uses primitive `boolean`, what is the risk?
9. How can an empty dataset be represented using `totalPages=0`?
10. Why should HTTP 503 never be swallowed and returned as `List.of()`?
11. How does `maxPages` differ from the EOF stop predicate?
12. If page `maxPages` has `hasMore=false`, can the scan be marked complete?
13. If page `maxPages` has `hasMore=true`, may the next page be requested?
14. Why doesn't an item cap replace a byte-size cap?
15. How are cursor self-loops and A→B→A cycles detected?
16. Why shouldn't opaque cursors be parsed or edited manually?
17. Why are max token length and a seen set needed?
18. What security checks are needed before calling `Link rel=next`?
19. Can SSRF occur from a `next` URL in a response?
20. Why shouldn't raw cursors be placed in logs or metric labels?
21. How can newly inserted data cause offset pagination to duplicate or skip records?
22. Does deduplicating by ID fix missing items?
23. Why do stable sort keys need an ID tie-breaker?
24. How does snapshot consistency differ from pagination EOF?
25. If `totalPages` changes between pages, how should it be handled?
26. If the API uses an effective page size lower than requested, is the short-page rule reliable?
27. Why doesn't `HttpRequest.timeout` replace an overall scan deadline?
28. How should 429/503 errors be retried without skipping a cursor?
29. Does an expired cursor HTTP 410 automatically mean EOF?
30. Why isn't `206 Partial Content` automatically a pagination next indicator?
31. In RestClient, how do HTTP status exceptions differ from `ResourceAccessException`?
32. Why can WebClient `expand().take(100)` silently truncate?
33. Can a reactive `Flux` emit partial items before `onError`?
34. When persisting to a DB, should the checkpoint be written before or after committing the page?
35. If a job crashes after writing items but before checkpointing, how do you prevent duplicate effects?
36. How can total request attempts exceed pages fetched?
37. What test proves `maxPages=2` does not send a third request?
38. What test detects empty nonterminal pages without truncating data?
39. Why must retries preserve auth/tenant/snapshot/query context?
40. To report an export as complete, what conditions must be verified?

## 26. Technical References

- **RFC 8288 — Web Linking:** [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288), syntax and relation types for HTTP Link, including `rel=next` navigation.
- **RFC 9110 — HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), method semantics, HTTP statuses, Retry-After, and request/response behavior.
- **RFC 9111 — HTTP Caching:** [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111), considerations for personalized pages and cache keys.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) covering RestClient/WebClient, status handling, URI templates, and message converters.
- **Spring Framework 6.1:** [WebClient](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.html), [RestClient](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.html).
- **Project Reactor:** [Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html), covering `expand`, `concatWith`, `defer`, `timeout`, backpressure, and cancellation.
- **Spring Data:** Pagination and sorting abstractions like `Page`/`Slice` when applied at the persistence layer; note that Spring Data APIs do not automatically define external pagination contracts.

Examples in this lesson use the context of **Java 21, Spring Framework 6.1, Spring Boot 3.3**, and illustrative API contracts. Always verify page indexing, stop metadata, cursor formats, snapshot semantics, URI encoding, and timeout/retry policies **against the actual upstream** before implementation. Completing the STEP 4 file write does not mean the STEP 6 Content QA pass has run.

**Remember:** **Terminate naturally only when the API contract confirms EOF.** Empty pages or short pages can be valid intermediate steps. Rely on `hasNext`/`hasMore`, `nextCursor`, `totalPages`, or `Link rel=next` **strictly per contract**; detect repeating tokens/links and missing/contradictory metadata; and always enforce `maxPages`, `maxItems`, byte budgets, deadlines, and retry budgets. When hitting a limit, **never report COMPLETE**. Keep auth/tenant/snapshot/query consistent, advance cursors only after page success, protect checkpoints/sinks against partial effects, and test empty nonterminal pages, off-by-one bounds, cycles, 429/503, timeouts, cancellation, and mutating data. A reliable paginated HTTP client not only knows how to move to the next page, but also knows how to **prove why it stopped**.
