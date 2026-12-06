# Testing Stable Pagination Under Changing Data

An application calls **GET /v1/orders?limit=3**, receives the three newest orders, and follows the next-page link. While the user scrolls, a new order is created, an old order is deleted, and another order's status changes. The result: the same order appears on two pages, another order is skipped, or the client observes a mismatched total count. Unit tests with static data still pass; the bug surfaces only when **the dataset mutates between two HTTP requests**.

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module: designing REST APIs with resources, URIs, HTTP statuses, and data contracts, and practicing pagination, caching, idempotency, authorization, and testing with Java/Spring or equivalent stacks. We will define **the kind of stability the API promises**, choose an appropriate pagination mechanism, and verify it using HTTP integration tests, a real database, and interleaved writes.

## 1. Learning Outcomes and Defining “Stability”

After this lesson, you will be able to:

1. Reproduce **duplicates** and **missing items** in OFFSET/LIMIT when inserts/deletes occur in the already-read region.
2. Design **total ordering** with a tie-breaker and **keyset/cursor pagination** for multi-column sorting.
3. Distinguish **deterministic pagination**, **live data traversal**, and **cross-request snapshot consistency**.
4. Verify behavior when **sort keys or filter membership change**, records are deleted, or read replicas/caches lag.
5. Test contracts for **nextCursor, Link, page size, error statuses, expiry, and binding to tenant/filters**.
6. Write **MockMvc + PostgreSQL/Testcontainers** tests, barrier-synchronized concurrency tests, and property-based tests.
7. Formulate strong invariants without falsely claiming that “cursors always guarantee zero gaps/duplicates” in all scenarios.

In this lesson, there are three distinct guarantee levels:

| Guarantee Level | Meaning | Common Mechanism |
|---|---|---|
| **Deterministic ordering** | Same dataset at a single point in time yields a consistent order without arbitrary ties | Complete **ORDER BY** with a unique tie-breaker |
| **Relatively stable live traversal** | Subsequent pages resume from a key boundary; inserts at the top do not shift offsets | **Keyset/cursor** with immutable sort keys |
| **Snapshot consistency** | Traverses the exact qualifying set at a logical point in time even as live data later changes | **Materialized snapshot**, versioned/temporal reads, or cross-request snapshot |

**Keysets alone do not promise snapshots.** When a record is deleted, subsequent pages cannot return lost data without historical copies. When a record changes its sort key or status, it can cross the cursor boundary. Therefore, tests must derive from the **product contract**, not merely assert item counts per page.

### 1.1. Contract Example to Agree Upon Before Testing

Consider a tenant-scoped orders API sorted by **createdAt DESC, id DESC**:

~~~http
GET /v1/orders?status=OPEN&limit=3 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Link: </v1/orders?status=OPEN&limit=3&cursor=opaque-signed-token>; rel="next"

{
  "items": [
    {"id":"00000000-0000-0000-0000-000000000105","createdAt":"2026-11-18T09:05:00Z","status":"OPEN"},
    {"id":"00000000-0000-0000-0000-000000000104","createdAt":"2026-11-18T09:04:00Z","status":"OPEN"},
    {"id":"00000000-0000-0000-0000-000000000103","createdAt":"2026-11-18T09:03:00Z","status":"OPEN"}
  ],
  "nextCursor":"opaque-signed-token",
  "hasMore":true
}
~~~

From the client's perspective, **nextCursor is opaque**: clients pass it back verbatim without parsing or synthesizing new cursors. The **Link** header and JSON **nextCursor** must point to the exact same next step if the API exposes both. The response may omit **totalElements** because live totals fluctuate between requests.

## 2. Proving OFFSET/LIMIT Can Skip or Duplicate Items

Initially there are six orders in descending order:

| Position | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| ID | A | B | C | D | E | F |

The client fetches page 1 with **LIMIT 3 OFFSET 0**, receiving **A, B, C**. Before page 2, a new order **X** is inserted at the top:

| New Position | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| ID | X | A | B | C | D | E | F |

Page 2 with **LIMIT 3 OFFSET 3** returns **C, D, E**. **C is duplicated**, and F shifts to the next page. If instead **B is deleted** before page 2, the order becomes **A, C, D, E, F**; OFFSET 3 returns **E, F**, and **D is skipped** even though it still exists.

~~~sql
SELECT id, created_at
  FROM orders
 WHERE tenant_id = :tenant
 ORDER BY created_at DESC, id DESC
 LIMIT 3 OFFSET 3;
~~~

**A complete ORDER BY still does not fix position shifts caused by inserts/deletes.** It only fixes missing tie-breakers; it does not freeze offsets across versions of the list. Offsets have the advantage of jumping directly to page N and being simple to express, making them suitable for small lists, rarely changing data, or UX tolerant of drift. Tests must reflect those limits rather than assuming snapshot guarantees.

### 2.1. Missing ORDER BY or Tie-Breaker Fails Even on Static Data

~~~sql
-- Insufficient: multiple orders share the same creation timestamp.
SELECT id FROM orders
 WHERE tenant_id = :tenant
 ORDER BY created_at DESC
 LIMIT :limit OFFSET :offset;

-- Better: unique, stable tie-breaker.
SELECT id FROM orders
 WHERE tenant_id = :tenant
 ORDER BY created_at DESC, id DESC
 LIMIT :limit OFFSET :offset;
~~~

When two rows share the same **created_at**, the DB may return them in different orders across runs without a tie-breaker. Use **id** when it is unique and consistently comparable in the database—do not assume UUIDs encode creation time. When sorting by **score**, **priority**, or nullable fields, explicitly define tie-breakers, **NULLS FIRST/LAST**, DB collation/case folding, and expected test outcomes.

### 2.2. Minimal Test Reproducing Offset Drift

~~~text
Given: seed A,B,C,D,E,F, page size=3, newest first.
When:  GET page 1 -> [A,B,C].
And:   another transaction commits X at the top.
And:   GET page 2 with OFFSET 3 -> [C,D,E].
Then:  assert C is duplicated, proving snapshot semantics are not met.

Given: reset seed A,B,C,D,E,F.
When:  GET page 1 -> [A,B,C].
And:   another transaction commits DELETE B.
And:   GET page 2 OFFSET 3 -> [E,F].
Then:  assert D is skipped.
~~~

This is a **negative/regression demonstration**, not a test expecting offset to “always work”. If you intentionally keep offset pagination, tests can document the accepted contract behavior or require client deduplication/refresh—never mask the phenomenon by asserting only that each page has at most three items.

## 3. Keyset/Cursor: Boundary by Value, Not Row Position

With order **created_at DESC, id DESC**, the cursor after page 1 records **the key tuple of the last returned item**, e.g., **(2026-11-18T09:03:00Z, o-103)**. The next page fetches rows whose key pair is **strictly less than** that pair:

~~~sql
SELECT id, created_at, status
  FROM orders
 WHERE tenant_id = :tenant_id
   AND status = :status
   AND (created_at, id) < (:last_created_at, :last_id)
 ORDER BY created_at DESC, id DESC
 LIMIT :page_size_plus_one;
~~~

Row-value comparison syntax here fits **PostgreSQL** and **NOT NULL** comparable columns. For other databases, rewrite as the equivalent predicate:

~~~sql
AND (created_at < :last_created_at
     OR (created_at = :last_created_at AND id < :last_id))
~~~

**Fetch limit + 1**, return at most limit items, and use the extra row solely to determine whether a next page exists. **nextCursor must be built from the actual last returned item**, not from the (limit+1)th “lookahead” row; using the lookahead row as the boundary skips that row on the next page. The final page returns **nextCursor=null, hasMore=false**, never emitting a pointless token.

### 3.1. Why Keysets Do Not Duplicate on Top Inserts

Suppose page 1 receives A, B, C; the cursor marks C. A new row X with a key greater than A is inserted at the top. The next page still queries **key < C**, returning D, E, F; **C is never duplicated** due to offset shifts. This is a valuable keyset guarantee when:

- **Sort keys** remain immutable after row creation;
- Every page uses the **same filter and sort direction**;
- Tie-breaker keys are unique with a total ordering;
- Read scope stays consistent with policy and rows are not deleted/hidden mid-traversal.

If X is inserted at the top **after page 1**, X **does not appear** in the ongoing traversal. That fits live infinite-scroll feeds: users can **refresh from the top** to see newer data. Do not simultaneously demand “never miss newly added rows” and use a live keyset without a snapshot contract.

### 3.2. Equal Timestamps Must Test the Secondary Key

Given these rows:

| created_at | id | DESC Order |
|---|---|---|
| 09:03:00Z | c3 | 1 |
| 09:03:00Z | c2 | 2 |
| 09:03:00Z | c1 | 3 |
| 09:02:00Z | b9 | 4 |

With page size 2, page 1 returns **c3, c2** and cursor **(09:03, c2)**. Page 2 must return **c1, b9**. If the cursor stores only the timestamp and queries **created_at < 09:03**, **c1 is skipped**. If it uses **<= timestamp**, c3/c2 can duplicate. Equal-timestamp tests are **mandatory**, not rare edge cases: batch imports and finite clock resolution create timestamp ties constantly.

### 3.3. Keysets Have Crucial Limits Under Mutations

Consider data sorted DESC: A=100, B=90, C=80, D=70, E=60. Client receives page 1 **A,B**; cursor is **90**.

| Mutation Between Pages | Effect on Live Keyset |
|---|---|
| Insert X=110 (ahead of cursor) | X is omitted from the current chain; B is not duplicated |
| Insert X=65 (behind cursor) | X **may appear** even though absent at page 1 |
| Delete D before it is read | D disappears; cannot guarantee the initial set |
| Update A from 100 down to 50 | A may appear **a second time** on a later page |
| Update D from 70 up to 95 | D may **be skipped** after crossing the boundary |
| Change C's status to CLOSED | C disappears from the OPEN filter on later pages |

**Keysets cannot prevent rank changes caused by updates.** Even with immutable **created_at**, filter changes like **status=OPEN**, soft deletes, authorization changes, or visibility shifts still matter. A test asserting “zero duplicates/zero skips under all mutations” is wrong if the API promises live traversal rather than snapshots.

## 4. Live Pagination, Snapshots, and Watermarks: Choosing the Right Promise

A **live keyset** contract states: “Each page returns rows currently qualifying at query time after the last returned key; newer items ahead of the cursor require refreshing.” This suits feeds/timelines and avoids holding locks across requests.

A **snapshot** contract is stronger: “The client traverses the exact set of items qualifying at a logical point in time; nothing is skipped or duplicated even if live data later changes.” If resources can be deleted or filters change, returning the **representation at snapshot time** requires historical versions or copied snapshots, not just IDs.

~~~mermaid
flowchart TD
    A["GET collection page 1"] --> B{"Contract?"}
    B -->|Live| C["Immutable sort key + keyset"]
    C --> D["Continue over current live data"]
    B -->|Snapshot| E["Create snapshot ID / version / as-of"]
    E --> F["Persist membership or query historical version"]
    F --> G["Bind cursor to snapshot + tenant + filter"]
    D --> H["Test mutations per live semantics"]
    G --> I["Test full snapshot set even as live changes"]
~~~

### 4.1. Valid Snapshot Strategies

| Strategy | Implementation | Trade-Offs / Required Tests |
|---|---|---|
| **Materialized ID list** | Page 1 writes sorted IDs to a TTL store; pages slice by position | Memory/storage, TTL, handling deletes/revoked access, dedupe |
| **Snapshot storing representations** | Stores JSON/versioned copies at capture time | Higher storage; fits reproducible reports/exports |
| **Temporal/as-of queries** | Each page queries row versions at a trusted commit timestamp/version | Historical schema, indexing, retention, commit-order accuracy |
| **Asynchronous export job** | POST creates job, 202 + Location; job builds fixed output for paginated download | Snapshot cost, lifecycle, quotas, and timeouts |
| **Long-lived DB snapshot transaction** | Holds DB snapshot/transaction open | Usually unsuitable for internet REST: pins connections, hurts vacuum, timeouts, scale |

**REPEATABLE READ inside one transaction** freezes a snapshot only for **the lifetime of that transaction**. Each HTTP GET is normally a separate transaction, so enabling REPEATABLE READ per GET does not make an API “snapshot stable”. Keeping a DB transaction open across minutes of user scrolling is expensive and fragile.

A **materialized ID list** fixes membership/order, yet reading current JSON from the orders table on page 2 can show modified values or missing deleted IDs. If the contract promises **values at capture time**, store versioned representations or use temporal queries. If it only promises the “initial ID list”, define explicitly how deleted items behave (tombstone, skip, or 410).

### 4.2. High-Watermarks Help but Do Not Automatically Equal Snapshots

On **append-only** tables with immutable sort keys and a sequence reflecting **trusted commit/visibility order**, page 1 can record a high-watermark and bound subsequent pages by **sequence <= highWatermark** plus keyset. This blocks newly committed higher-sequence records from entering the traversal even when backfilled with older created_at timestamps.

Be very careful: **PostgreSQL sequences/IDENTITY allocate numbers before COMMIT, not in COMMIT order.** A transaction holding sequence 90 that commits after page 1 read highWatermark=100 can become visible later even though sequence <= 100. Hence **MAX(id), MAX(created_at), or MAX(sequence)** does not automatically yield a strict snapshot. True snapshots require a **proven commit-order watermark**, materialization, or historical versioning.

Even a valid upper bound **does not solve deletes or updates** of older rows. Never document that **created_at <= page-1 timestamp** alone guarantees exact subsequent pages: backdated inserts, timestamp precision, multi-node clocks, and late commits all break that assumption.

### 4.3. Read Replicas, Caching, and Pagination

Paginating across **different read replicas** can expose different replication points. Page 2 on a lagging replica might miss rows already seen on page 1 from the primary; a cached page 1 might be stale relative to page 2. If the contract promises **monotonic reads / read-your-writes**, use appropriate routing, version/LSN tokens, or replica catch-up waits—never **Thread.sleep(500)** hoping replication caught up.

Cache keys must include tenant/identity scope, filters, sorting, and cursor per policy; never publicly cache private user collections. For fast-changing lists with sensitive data, start with **Cache-Control: private, no-store** for predictable semantics, adding controlled caching only when genuinely justified.

## 5. Cursors as HTTP Contracts and Untrusted Input

A cursor payload might look like:

~~~json
{
  "v": 1,
  "tenant": "00000000-0000-0000-0000-000000000017",
  "status": "OPEN",
  "limit": 20,
  "sort": "createdAt_desc_id_desc",
  "lastCreatedAt": "2026-11-18T09:03:00Z",
  "lastId": "00000000-0000-0000-0000-000000000103",
  "expiresAt": "2026-11-18T09:13:00Z"
}
~~~

The JSON above **illustrates the payload before signing**; never send plain JSON to clients and trust it back. External tokens can take the form **base64url(payload).base64url(HMAC)** with version/kid for key rotation. Cursors are **untrusted client input** that can be modified, replayed, shared, or submitted endlessly.

Requirements:

- **Integrity:** verify MAC/signature and size limits before parsing; never trust client-selected keys.
- **Binding:** bind the cursor to **tenant/principal or data scope**, status/filter/sort/page size, and snapshot ID if present. Changing filters mid-cursor must be rejected or require restarting.
- **Expiration:** expired tokens return a stable error; if a snapshot was purged, **410 Gone** can fit the contract. Non-snapshot cursors should also carry a reasonable TTL to limit legacy contract/version retention.
- **Confidentiality:** HMAC prevents tampering, **not reading**. Never embed JWTs, session IDs, emails, PII, or internal URLs in cursors; use opaque IDs pointing to server-side state or authenticated encryption if payload confidentiality is needed.
- **Authorization:** even with a valid MAC, every request must authenticate and enforce **tenant/owner/row visibility**. HMAC is not authorization.
- **DoS protection:** cap **limit**, cursor length, query key count, token parsing, request rates, and query duration; malformed tokens must never trigger full table scans.

| Scenario | Expected Outcome in Illustrative Contract |
|---|---|
| limit = 0, negative, above max, or invalid filter | **400 Bad Request** |
| Malformed cursor, bad MAC, mismatched filter/sort/tenant | **400** or **403** per consistent policy; never leak another tenant |
| Expired/missing snapshot ID | **410 Gone** with code **SNAPSHOT_EXPIRED** |
| Unauthenticated | **401 Unauthorized** |
| Unauthorized to read collection/resource | **403** or **404** if hiding existence |
| No remaining rows after cursor | **200**, empty items, hasMore=false, no nextCursor |
| Upstream/DB temporarily unavailable | **503** or appropriate 5xx, **never pretend an empty page** |

**Absent or null cursor** typically means start from page 1; **empty string cursor**, missing token segments, or invalid base64 require explicit policies rather than silently falling back to page 1. The **Link rel="next"** header and body nextCursor must disappear together on the last page.

## 6. Java/Spring Example: Keyset Pagination with PostgreSQL

Scenario: **GET /v1/orders?status=OPEN&limit=20&cursor=...** reads orders in the user's tenant. The contract is **live pagination**, sorted by **created_at DESC, id DESC**; **created_at and id are immutable**. Because status can change, the API only promises each page reflects orders currently OPEN after the cursor—**not** a complete initial snapshot of OPEN orders.

Examples assume **Spring Boot 3, Java 17, Spring MVC, Spring Security OAuth2 Resource Server, Spring JDBC, and PostgreSQL**. Snippets reference named DTOs/interfaces ready to wire into a project with migrations, JSON providers, and real JWT validators; they are not a standalone copy-paste project.

### 6.1. Schema and Index Must Match ORDER BY

~~~sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    status varchar(24) NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE INDEX ix_orders_tenant_status_created_id
    ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

**The index** lets the DB scan efficiently by tenant/status and order; having an index does not turn a live contract into a snapshot. **created_at** must be generated consistently and never updated if keyset stability relies on it. Sorting by **updated_at** requires accepting rank-shift risks or using snapshot/versioned data.

### 6.2. Contract DTOs and Cursor State

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record VerifiedActor(UUID tenantId, UUID userId) {}
record OrderItem(UUID id, Instant createdAt, String status) {}
record OrderSlice(List<OrderItem> items, String nextCursor,
                  boolean hasMore) {}

record CursorState(
        UUID tenantId,
        String status,
        int pageSize,
        Instant lastCreatedAt,
        UUID lastId,
        Instant expiresAt) {}

interface CursorCodec {
    // Verify signature, expiry, version, tenant, filter, sort and size.
    CursorState decodeAndValidate(
            String encoded, UUID tenantId, String status, int pageSize);
    String encode(CursorState state);
}
~~~

**CursorState** holds the **last returned key tuple**, not a page number. If the API adds other sort orders, payloads and validators need versioning, sort identifiers, and matching validation. Never store raw access tokens in cursors or accept user input as tenantId.

### 6.3. Service Querying by Keyset and Fetching One Extra Row

~~~java
import java.sql.ResultSet;
import java.time.Clock;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@Service
class OrderPageService {
    private final NamedParameterJdbcTemplate jdbc;
    private final CursorCodec cursors;
    private final Clock clock;

    OrderPageService(NamedParameterJdbcTemplate jdbc,
                     CursorCodec cursors, Clock clock) {
        this.jdbc = jdbc;
        this.cursors = cursors;
        this.clock = clock;
    }

    OrderSlice list(VerifiedActor actor, String status,
                    int limit, String cursorToken) {
        if (limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid limit");
        }
        if (!("OPEN".equals(status) || "CLOSED".equals(status))) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Unsupported status");
        }

        CursorState after = cursorToken == null ? null
                : cursors.decodeAndValidate(cursorToken,
                        actor.tenantId(), status, limit);

        String sql = """
                SELECT id, created_at, status
                  FROM orders
                 WHERE tenant_id = :tenant
                   AND status = :status
                """;
        var params = new MapSqlParameterSource()
                .addValue("tenant", actor.tenantId())
                .addValue("status", status)
                .addValue("fetchSize", limit + 1);
        if (after != null) {
            sql += """
                 AND (created_at, id) < (:lastTime, :lastId)
                """;
            params.addValue("lastTime",
                    OffsetDateTime.ofInstant(
                            after.lastCreatedAt(),
                            java.time.ZoneOffset.UTC))
                  .addValue("lastId", after.lastId());
        }
        sql += """
                 ORDER BY created_at DESC, id DESC
                 LIMIT :fetchSize
                """;

        List<OrderItem> fetched = jdbc.query(sql, params,
                (ResultSet rs, int index) -> new OrderItem(
                        rs.getObject("id", UUID.class),
                        rs.getObject("created_at",
                                OffsetDateTime.class).toInstant(),
                        rs.getString("status")));

        boolean hasMore = fetched.size() > limit;
        List<OrderItem> items = List.copyOf(
                fetched.subList(0, Math.min(limit, fetched.size())));
        String next = null;
        if (hasMore) {
            OrderItem last = items.get(items.size() - 1);
            next = cursors.encode(new CursorState(
                    actor.tenantId(), status, limit,
                    last.createdAt(), last.id(),
                    clock.instant().plus(Duration.ofMinutes(10))));
        }
        return new OrderSlice(items, next, hasMore);
    }
}
~~~

Why **limit+1**? When a client requests 20 items, we read up to 21. Only if row 21 exists is **hasMore=true**. The key pair of **row 20** goes into nextCursor; row 21 will be returned on the next page. Querying only limit rows cannot tell whether an exact 20-item page is the final page, leading to spurious next links.

**Timestamps:** PostgreSQL stores timestamptz at database precision, so cursors must preserve the exact **Instant read from the DB**; avoid rounding to milliseconds and re-querying, which causes duplicates/skips. OffsetDateTime converts to UTC Instant in the code. SQL construction appends only **constant SQL clauses** based on decoded state, never interpolating raw cursors/statuses; all data values use bound parameters.

**Database dialects:** this example uses PostgreSQL tuple comparison on UUIDs. For other engines with different collation/null ordering or lacking tuple-comparison support, write the equivalent OR condition and test directly against the production engine. When filtering by **owner_id** in addition to tenant, include it in every query and matching index; **security filters are only the first layer—SQL must enforce row-level visibility**.

### 6.4. Controller Returning HTTP Contract and Link

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.util.UriComponentsBuilder;

interface VerifiedActorResolver {
    VerifiedActor fromValidatedJwt(Jwt jwt);
}

@RestController
@RequestMapping("/v1/orders")
class OrderPageController {
    private final OrderPageService pages;
    private final VerifiedActorResolver actors;

    OrderPageController(OrderPageService pages,
                        VerifiedActorResolver actors) {
        this.pages = pages;
        this.actors = actors;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderSlice> list(
            @RequestParam(defaultValue = "OPEN") String status,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String cursor,
            @AuthenticationPrincipal Jwt jwt) {
        VerifiedActor actor = actors.fromValidatedJwt(jwt);
        OrderSlice result = pages.list(actor, status, limit, cursor);
        var response = ResponseEntity.ok()
                .cacheControl(CacheControl.noStore());

        if (result.nextCursor() != null) {
            String nextUri = UriComponentsBuilder
                    .fromPath("/v1/orders")
                    .queryParam("status", status)
                    .queryParam("limit", limit)
                    .queryParam("cursor", result.nextCursor())
                    .build().encode().toUriString();
            response.header("Link", "<" + nextUri + ">; rel=\"next\"");
        }
        return response.body(result);
    }
}
~~~

This example emits a **relative Link URI** to avoid trusting client-supplied Host/X-Forwarded-Host headers. If the frontend requires absolute URIs, construct the public origin from configuration or a trusted proxy. JWT APIs must validate **issuer, audience, signature, lifetime, and SCOPE_orders:read** in Spring Security; queries must still filter by tenant/owner. Never use a client-supplied cursor to replace the authenticated actor.

**Reading live OPEN data:** an item transitioning to CLOSED between pages disappears; that is valid under this contract. If the product requires **the exact OPEN set as of page 1**, replace the service above with a **snapshot-backed query** instead of adjusting tests to hide the difference.

## 7. Designing a Test Suite Aligned with Guarantee Levels

**The most important unit of testing is a GET sequence with interleaved writes**, not two isolated assertions for page 1 and page 2. Tests must verify **ID lists, ordering, boundary points, next links, extra/missing rows**, and **tenant scope**.

| Data / Scenario | How to Construct the Test | Expected Behavior for Live Keyset |
|---|---|---|
| 0, 1, N-1, N, N+1 items | N is page size | No lost items; next only when more rows truly exist |
| Equal timestamps | 3+ rows sharing created_at | Tie-breaker id dictates exact order |
| Insert at top after page 1 | Commit row with key > cursor | No repeated already-seen rows; new row requires refresh |
| Insert behind cursor | Backfill row with key < cursor | May appear on later pages per live semantics |
| Delete row **before** cursor | Delete already-returned row | Does not shift queue like OFFSET |
| Delete row **after** cursor | Delete unread row | Deleted row omitted; no snapshot promised |
| Update field **outside sort/filter** | Edit order note | Position stays intact; content may reflect update |
| Update sort field or status filter | Change created_at/status between pages | Rows may skip/duplicate/vanish; test must document contract |
| Client changes filter, sort, or limit | Reuse old cursor | Rejected or restarts cleanly per contract |
| Send another tenant's cursor | Tenant B JWT with tenant A cursor | Zero tenant A rows returned, no internal IDs leaked |
| Tampered byte, bad MAC, oversized, expired | Fuzz input | Appropriate 400/410, no full scan/5xx |
| Client replays same cursor repeatedly | Repeated GET | Deterministic when DB static; zero side effects |
| GET across lagging read replica | Control visibility/version | Read-after-write/snapshot policy not violated |
| Permissions revoked after page 1 | Revoke scope/resource permission | Next page blocked even if cursor token stays valid |

**Conditional expectations:** with zero mutations and unique keys, full cursor traversal must return **the exact ID set, in exact order, each ID once**. With inserts **only ahead of the cursor**, remaining older rows behind the cursor must still be read completely without offset-induced duplicates. When **deletes, sort-key edits, or filter-membership changes** occur, do not assert snapshot completeness if the contract is live.

### 7.1. Layering Tests to Reduce False Confidence

- **Unit tests** for comparators, cursor encoding/decoding, validation, and response mapping; fixed clocks and fake codecs are fine here.
- **Service integration with real PostgreSQL** checking tuple comparison, timestamp precision, indexes/collation, transaction visibility, inserts/deletes/updates, and SQL tenant filtering.
- **HTTP integration (MockMvc/WebTestClient)** checking JSON, headers, 401/403/400/410, paging links, and URL parsing.
- **Concurrency/fault tests** committing interleaved writes from separate connections, multiple writers, and replicas/caches/gateways if used.
- **Property-based/model tests** generating row sets and operation sequences, comparing algorithm output against an invariant-appropriate oracle.

H2 or an in-memory fake repository does not prove PostgreSQL tuple comparisons, timestamptz precision, or production isolation. Use **Testcontainers PostgreSQL** or a test DB matching the primary engine/version. **Do not wrap the entire integration test in @Transactional** if HTTP transactions/connections must observe committed data; seed data with committed transactions.

### 7.2. MockMvc Test with Mutation Between Two Pages

The snippet below illustrates test structure, assuming helpers **seedFourOpenOrders and insertOpenOrder** commit directly to test PostgreSQL, and JWT test principals are wired to VerifiedActorResolver:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPageHttpIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void insertAheadDoesNotRepeatTheLastItem() throws Exception {
        UUID tenant = UUID.randomUUID();
        UUID[] original = seedFourOpenOrders(tenant);
        // Fixture commits order A > B > C > D.

        var auth = jwt()
                .jwt(t -> t.subject("00000000-0000-0000-0000-000000000001")
                        .claim("tenant_id", tenant.toString()))
                .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders:read"));
        var first = mvc.perform(get("/v1/orders")
                .param("status", "OPEN").param("limit", "2")
                .with(auth))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items.length()").value(2))
                .andExpect(header().exists("Link"))
                .andReturn();
        JsonNode firstJson = mapper.readTree(
                first.getResponse().getContentAsString());
        assertEquals(original[0].toString(),
                firstJson.path("items").get(0).path("id").asText());
        String cursor = firstJson.path("nextCursor").asText();

        insertOpenOrder(tenant, Instant.parse("2026-11-18T10:00:00Z"));
        var second = mvc.perform(get("/v1/orders")
                .param("status", "OPEN").param("limit", "2")
                .param("cursor", cursor).with(jwt()
                    .jwt(t -> t.subject("00000000-0000-0000-0000-000000000001")
                            .claim("tenant_id", tenant.toString()))
                    .authorities(
                            new SimpleGrantedAuthority("SCOPE_orders:read"))))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode secondJson = mapper.readTree(
                second.getResponse().getContentAsString());
        assertEquals(original[2].toString(),
                secondJson.path("items").get(0).path("id").asText());
        assertEquals(original[3].toString(),
                secondJson.path("items").get(1).path("id").asText());
        assertTrue(secondJson.path("nextCursor").isNull());
    }
}
~~~

The snippet above **does not run standalone** until fixture helpers and the Spring/test-DB project are supplied. Seeding must ensure **timestamps of A/B/C/D are all earlier than 10:00Z** in asserted order, with each row scoped to its own tenant. The test uses no **sleep()** to fake mutations: the helper commits its transaction before the next request, making interleaving deterministic.

**Spring Security test jwt()** synthesizes an Authentication **without checking real token signatures/issuers/audiences**. Resource-server tests with forged signatures or wrong audiences require separate integration tests rather than treating mock JWTs as cryptographic proof.

### 7.3. Testing Boundary Sizes and Equal Timestamps

With **limit=2**, test both body and Link for every boundary:

~~~text
0 rows      -> items=[], nextCursor=null, hasMore=false
1 row       -> 1 item, nextCursor=null
2 rows      -> 2 items, nextCursor=null
3 rows      -> 2 items, non-null nextCursor, page 2 has exactly 1 item

Rows: (t,c3), (t,c2), (t,c1), (t-1s,b9)
Page 1     -> c3,c2; cursor=(t,c2)
Page 2     -> c1,b9; no repeated c2, no skipped c1
~~~

Run against PostgreSQL to verify **timestamp precision, UUID ordering, and SQL tuple comparisons**. When a page holds exact limit rows with nothing left, **emit no next link**. When rows after the cursor are deleted, the final page may return fewer than limit items while still honoring live semantics.

## 8. Testing Cursor Security and Integrity

Never trust an unsigned base64 JSON cursor for **tenantId, lastId, or timestamp** sent by a client. The example below illustrates **HMAC-SHA256** verification for a serialized JSON payload; this class **handles byte integrity only**, while **CursorCodec** parses the schema and validates version, expiry, tenant, status, limit, and allowlisted sort.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

class InvalidCursor extends RuntimeException {}

final class HmacCursorSigner {
    private final SecretKey key;

    // SecretKey comes from a secret manager/safe config, never hardcoded.
    HmacCursorSigner(SecretKey key) {
        this.key = key;
    }

    private byte[] mac(byte[] data) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            return mac.doFinal(data);
        } catch (Exception ex) {
            throw new IllegalStateException("Cursor signer unavailable", ex);
        }
    }

    String seal(String jsonPayload) {
        byte[] payload = jsonPayload.getBytes(StandardCharsets.UTF_8);
        String encoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(payload);
        String signature = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(mac(payload));
        return encoded + "." + signature;
    }

    String openVerified(String cursor) {
        if (cursor == null || cursor.length() > 4096) {
            throw new InvalidCursor();
        }
        String[] parts = cursor.split("\\.", -1);
        if (parts.length != 2) {
            throw new InvalidCursor();
        }
        try {
            byte[] payload = Base64.getUrlDecoder().decode(parts[0]);
            byte[] signature = Base64.getUrlDecoder().decode(parts[1]);
            if (!MessageDigest.isEqual(mac(payload), signature)) {
                throw new InvalidCursor();
            }
            return new String(payload, StandardCharsets.UTF_8);
        } catch (IllegalArgumentException ex) {
            throw new InvalidCursor();
        }
    }
}
~~~

Pair this signer with a strict JSON parser inside **CursorCodec**: restrict fields, reject unsupported versions, check identity against verified claims, match request filter/sort/limit, check time with an injected **Clock**, and map **InvalidCursor → 400 Problem Details**. If a snapshot expired or its store was purged, **410** may fit, distinct from a bad MAC. Secrets need **key rotation/kid with bounded overlap**; HMAC **does not hide JSON content**, so avoid PII. Never log full tokens on parser errors.

### 8.1. Mandatory Tampering Scenarios

1. Send tenant A's cursor with tenant B's JWT: **zero tenant A rows** returned, even if order IDs look similar.
2. Keep the cursor while changing **status=OPEN → CLOSED** or **limit=20 → 100**: rejected per contract, never reusing keys across queries.
3. Flip one payload byte, drop the separator, send invalid base64, oversized string, or empty signature: return **400**, never 500 and never page 1.
4. Create an expired cursor using a fixed Clock: return the documented expiration error without sleeping 10 real minutes in tests.
5. Revoke order read permission between two pages: return **403/404** per policy, never treating a signed token as an authorization bypass ticket.
6. Flood malformed cursors: requests must be **rate limited**, bounded in parse/size, and trigger zero expensive DB queries.

Pure signer unit tests can mutate a single payload byte and assert InvalidCursor. HTTP tests must assert status, Problem Details, and **zero SQL queries executed** on bad MACs (via metrics/spy repository), plus confirm path/status/limit match the signed scope.

## 9. Testing Concurrent Mutations and Oracles

A test with **Thread.sleep** after INSERT hoping the database “finished updating” is flaky. In integration tests, use **CountDownLatch, CyclicBarrier, or CompletableFuture** to control ordering:

~~~text
Client thread:
    GET page1 -> record IDs + nextCursor
    signal page1Done
    wait mutationCommitted
    GET page2 -> assert contract

Writer thread (separate transaction):
    wait page1Done
    INSERT/DELETE/UPDATE target row
    COMMIT
    signal mutationCommitted
~~~

This guarantees **the committed mutation lands strictly between the two HTTP GETs**. Other tests should run two competing writers—say writer A inserting ahead of the cursor while writer B deletes behind it—verifying results against **observed commit order**. To test a page executing concurrently with an in-flight write, define the SELECT isolation level and place barriers before/after commit rather than relying on random thread scheduling.

### 9.1. Building the Right Oracle for Each Contract Type

**No mutations:** fetch the full ID list from a complete ORDER BY query and compare against concatenated pages. Assert **set equality + ordered equality + zero duplicates**; traversal must terminate without looping on the same cursor.

**Inserts ahead of cursor only:** preserve order and completeness of surviving older rows behind the cursor without repeating already-returned rows. New rows at the top appear only on refresh.

**Live with deletes/status mutations:** the oracle must model each page at query time with its cursor boundary; **do not** assert equality against the initial snapshot. Record the test's commit event sequence and compute expected SELECT results at each page's state.

**Materialized snapshot:** the oracle is the **ID list and representation/version at capture time**. After live inserts/deletes/updates, every page still returns the original set/order; if only the ID list is frozen, missing items or tombstones follow their own contract. Test snapshot TTL expiry, permission revocation, store outages, full traversal, and vanished snapshots.

### 9.2. Property-Based / Model-Based Testing

Randomly generate rows with **potential timestamp ties**, mixed tenants/statuses, limits from 1 to max, and published sort directions; generate sequences of insert/delete/update events and paginate along the recorded timeline. Suitable properties:

- **No mutation:** exact total order and zero gaps/duplicates.
- **Cursor monotonicity:** every item after page 1 has a key tuple **smaller than** the previous page's last key, when sort and row keys are immutable.
- **Tenant isolation:** zero items from other tenants ever appear, even when cursors/IDs are tampered with.
- **Pagination termination:** given finite data without unbounded appends behind the cursor, traversal terminates.
- **Next-link coherence:** extra row present implies next exists; no extra row implies no next; decoded token matches last item's key.
- **Snapshot set equality:** assert only when the implementation genuinely supports snapshots.

Log **random seed, operation list, commit timestamps, and policy version** on failure so tests remain reproducible. Avoid assertions tied to wall-clock time or uncontrolled thread interleavings. Property-based tests of Java comparators still require **PostgreSQL integration** because null ordering, collation, and precision can differ.

## 10. Performance, Observability, and Go/No-Go Criteria

Keysets avoid skipping millions of rows like large OFFSETs, yet **do not automatically guarantee fast queries**. Run **EXPLAIN (ANALYZE, BUFFERS)** on production-like data and confirm index usage across **tenant + filter + sort key**. Queries using patterns like “ignore cursor when null” or complex optional filters can confuse planners; split query branches for with/without cursor and measure both.

Track p95/p99 by **page size, sort/filter, cursor presence**, DB rows scanned, cache hits, replica lag, 400/410 cursor rates, average pages per client, and expired-cursor occurrences. Label metrics by **route template and status**—never attach raw cursors, raw orderIds, userIds, or JWTs (cardinality explosion and data leaks).

**Go/no-go for replacing OFFSET with keyset** must be grounded in the contract: fewer duplicates/skips on top inserts/deletes, accuracy on timestamp ties, zero tenant leaks, improved deep-page latency, and a migration plan for legacy clients needing jump-to-page-N. Keysets generally **do not support “jump straight to page 527”** without auxiliary indexes/anchors. If the product requires true snapshots, never claim completion merely by switching offset to cursor.

## 11. Exercise: Testing a Changing Orders List

An API backed by PostgreSQL exposes **GET /v1/orders?status=OPEN&limit=3&cursor=...**. Each tenant holds up to 100,000 orders, many sharing timestamps. While clients scroll, staff may flip statuses to CLOSED, workers may backfill older orders, and a read replica serves GETs. The product owner states two requirements: the management feed needs a **live feed without duplicates from top inserts**, while the report export needs **the exact full list at export request time**.

Complete the following:

1. **Classify the contracts** for feed vs export; explain why one generic “stable pagination” promise cannot serve both.
2. Sketch the **created_at DESC, id DESC** ordering, write the SQL keyset predicate, and list cursor fields.
3. Prove via two OFFSET scenarios: **inserting X at the top duplicates C** and **deleting B skips D** at page size 3.
4. For keyset, predict outcomes when **A's sort key drops past the cursor** or **D's status changes to CLOSED**; state which tests must pass and which guarantees cannot be promised.
5. Design a **snapshot-backed export** with job/operation IDs, TTL, representation/versioning, and handling revoked permissions mid-download.
6. Write **PostgreSQL/Testcontainers + MockMvc** tests including at least one timestamp-tie case, one committed INSERT between two GETs, and one cross-tenant cursor case.
7. Test **limit=3** with 2, 3, and 4 rows; check nextCursor, Link, item counts, and termination.
8. Define **SLOs and alerts** for deep-page latency, 410 snapshot expired, replica lag, and SQL scans.

**Guidance answers:** the feed uses live keyset with immutable sort keys and asks clients to refresh for newer top items; the export uses snapshots/temporal versions or TTL-backed materialized representations. In the feed, status changes may drop items without breaking contract; in the export, live edits **must not alter snapshot results**. Every page still checks tenant/permissions rather than trusting signed cursors. In tests, ensure mutations commit strictly between page 1 and page 2 without relying on arbitrary sleeps.

## 12. Checklist and References

- [ ] Contract distinguishes **deterministic order, live keyset, and snapshot**; avoids vague “stable” wording.
- [ ] ORDER BY has a **unique tie-breaker**, with ordering/nulls/collation aligned with the cursor predicate.
- [ ] Next page uses the **last returned key**, fetches **limit+1**, and never drops the lookahead row.
- [ ] Tests cover **inserts, deletes, sort-key updates, filter updates, and equal timestamps** between pages.
- [ ] Tests check **empty / exact N / N+1** pages, no next on final page, and consistent Link and body.
- [ ] Cursors carry signature/MAC, TTL, version, and tenant/filter/sort/size binding; permissions are rechecked every call.
- [ ] Snapshots genuinely pin **membership and representation/version** if required; high-watermarks have proven commit-order guarantees.
- [ ] Tested on production-compatible DB with mutations committed from a separate connection, barriers/fixed clocks, and replica/cache scenarios if used.
- [ ] Deep-page latency, rows scanned, false 400/410s, invalid-cursor floods, tenant isolation, and auth revocation are measured/tested.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 8288 Web Linking**, https://www.rfc-editor.org/rfc/rfc8288.html; **Spring MVC Testing (MockMvc)**, https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html; **Spring JDBC NamedParameterJdbcTemplate**, https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html; **PostgreSQL SELECT/ORDER BY**, https://www.postgresql.org/docs/current/sql-select.html; **PostgreSQL Transaction Isolation**, https://www.postgresql.org/docs/current/transaction-iso.html; **Testcontainers Java PostgreSQL**, https://java.testcontainers.org/modules/databases/postgres/.

**Conclusion:** Testing stable pagination is not just checking LIMIT and OFFSET; it is verifying **a promise about order, data scope, and observation time** under concurrent writes. **Keysets solve offset shifts and tie-breakers solve nondeterministic ordering**, yet **only true snapshots guarantee an immutable dataset at a fixed point in time**. Choose the contract first, write tests matching its guarantee level, and enforce tenant authorization and cursor integrity on every single page.
