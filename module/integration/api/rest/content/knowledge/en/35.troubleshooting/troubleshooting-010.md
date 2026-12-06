# Missing or Duplicate Items Due to Unstable Pagination

A customer opens their order list, loads page 1 containing **A, B, C**, scrolls down, and sees **C appear again**. Another customer reports order **D never appears**, even though direct lookup by ID finds it. The bug is often blamed on frontend append logic, yet the root cause can equally lie in **an `ORDER BY` lacking a tie-breaker, `OFFSET` shifting due to new writes, a broken cursor, a mutable sort key, mixed page caches, or reading replicas at different points in time**. Increasing page size or clearing caches arbitrarily will not fix it.

This lesson belongs to the **Troubleshooting** chapter of module **INTEGRATION_API_REST**: it investigates through HTTP resources/URIs, JSON/`Link` contracts, SQL, Java/Spring, per-tenant authorization, and concurrency testing. The goal is not to claim every pagination style guarantees a frozen snapshot; rather, we compare **what contract was promised to the client** against **actual behavior** and choose the right fix.

## 1. Identify Symptoms Before Editing Code

### 1.1. Commonly Confused Phenomena

| Client symptom | Possible cause | Evidence to collect |
|---|---|---|
| Last item on page 1 repeats at start of page 2 | `OFFSET` drift, inclusive cursor predicate, mutable sort key | Two responses in chronological order, SQL/page tokens |
| Existing item skipped during traversal | `OFFSET` drift, missing tie-breaker, rounded cursor timestamp, filter change | Snapshot of IDs by sort key, cursor boundaries |
| Page 2 returns empty while page 3 has items | Replica lag, broken cursor/filter, bad cache key, new inserts | Replica routing, cache HIT/MISS, request queries |
| Page 2 contains another tenant's item | Missing tenant predicate, unbound cursor, shared cache | Query plan, principal/tenant scope, cache policy |
| Calling same cursor twice yields different results | Paginating over a **live dataset**, status/sort changed, different replica | Commit timeline, documented semantics |
| Page 1 has fewer than page size despite remaining items | Post-`LIMIT` filtering/authorization, N+1 filtering, bad scan | Executed SQL and where filters apply |
| `hasMore=true` yet next page is always empty | Wrong lookahead row, out-of-sync count, mutated dataset | `limit+1` logic, `nextCursor`/`Link`, and last-page tests |

**Duplicate IDs across two pages are not always the same bug.** If request 1 uses filter A and request 2 uses filter B, two distinct lists can legitimately contain the same item. If the client refreshes page 1 while appending an older page 2, the UI creates duplicates even though both server sequences are valid. Always verify whether **both requests belong to the same pagination session**.

### 1.2. Collect Minimal Incident Data

Ask the reporter for **UTC timestamps, environment, route template, sort/filter/page size, HTTP status, request/trace IDs**, two consecutive responses, and how the client constructed the next link. For personal data, record only **pseudonymized IDs or test fixtures** in tickets—never ask for JWTs, cookies, access tokens, or raw sensitive bodies.

~~~http
GET /v1/orders?status=OPEN&limit=3 HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Link: </v1/orders?status=OPEN&limit=3&cursor=sample-opaque-token>; rel="next"

{
  "items": [
    {"id":"A","createdAt":"2026-11-18T09:06:00Z"},
    {"id":"B","createdAt":"2026-11-18T09:05:00Z"},
    {"id":"C","createdAt":"2026-11-18T09:04:00Z"}
  ],
  "nextCursor":"sample-opaque-token",
  "hasMore":true
}
~~~

This is an **illustrative example**; `sample-opaque-token` is not a signed cursor. In public APIs, **cursors are opaque and must be URL-encoded as needed**—never embed placeholders in real requests. A UI screenshot alone without requests/responses cannot prove whether the frontend, proxy, or DB failed.

### 1.3. Separate Two Kinds of "Stability" During Triage

- **Live feed:** each page reads currently qualifying data continuing past a key boundary. Deleted or status-changed items may drop out. Keyset pagination stays stable across inserts at the *head*, yet does not freeze a snapshot.
- **Snapshot / export:** the exact list at a logical point in time must be traversed **completely with zero duplicates**, even as live data changes. Requires materialized snapshots, temporal versions, or equivalent; a `lastId` cursor alone is insufficient.

Ask the product owner: "Do users need to scroll a live feed, or do they need an exact list for auditing/exporting?" That is a **business contract question**, not merely SQL tuning.

## 2. Rapid Diagnosis with Three Questions

~~~mermaid
flowchart TD
    A["Duplicate or skipped IDs during pagination"] --> B{"Same tenant/filter/sort/limit on both requests?"}
    B -->|No| C["Fix client state/cache key, separate pagination chains"]
    B -->|Yes| D{"Does ORDER BY have a unique tie-breaker?"}
    D -->|No| E["Add total order, test timestamp ties"]
    D -->|Yes| F{"Paginating with OFFSET?"}
    F -->|Yes| G["Reproduce insert/delete between pages 1 & 2"]
    F -->|No| H{"Are keyset predicate & cursor correct?"}
    H -->|No| I["Fix boundary, precision, validation"]
    H -->|Yes| J["Check sort/filter mutations, replica, cache"]
    J --> K{"Does contract require a snapshot?"}
    K -->|Yes| L["Materialized/temporal snapshot"]
    K -->|No| M["Document live semantics and test"]
~~~

Short initial investigation runbook:

1. **Confirm same chain:** record normalized full query (**never log Bearer tokens**), API version, verified tenant scope, and cursor/page index; verify the app did not reset filters while still appending.
2. **Compare responses:** list IDs from page 1 and page 2, identifying exact duplicates and skipped items against the underlying dataset.
3. **Inspect executed SQL/ORM queries:** verify `ORDER BY`, `WHERE`, `LIMIT`/`OFFSET`, or tuple comparators—never trust repository method names blindly.
4. **Build commit timeline:** record inserts, deletes, and status/sort updates occurring between the two GETs; do not equate Java object creation timestamps with DB `COMMIT` time.
5. **Check routing:** primary vs. read replica, cache/CDN, gateway path/query rewrites, and token scopes.
6. **Pick fix per contract:** live keyset or snapshot, backed by regression tests. Never "fix" by deduplicating in the UI and declaring data complete.

## 3. Mistake #1: OFFSET/LIMIT Shifted by New Writes

Suppose data starts ordered by `created_at` descending:

| Position | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| ID | A | B | C | D | E | F |

**Page 1:** `LIMIT 3 OFFSET 0` returns **A, B, C**.

### 3.1. Head Insert Causes Duplicate Item

Before the client fetches page 2, another transaction COMMITs a new order **X** at the top. The list is now **X, A, B, C, D, E, F**. **`LIMIT 3 OFFSET 3`** returns **C, D, E** → **C repeats**. No SQL error occurs and both GETs return 200.

### 3.2. Pre-Offset Delete Causes Skipped Item

From the initial dataset, **B** is deleted after page 1. The list becomes **A, C, D, E, F**. **`LIMIT 3 OFFSET 3`** returns **E, F**; **D is skipped** even though D still exists. If the service returns only the last ID or total count, the frontend cannot detect the skip merely from the next page's item count.

~~~sql
-- OFFSET is not anchored to the list version seen on the prior call.
SELECT id, created_at
  FROM orders
 WHERE tenant_id = :tenant_id
 ORDER BY created_at DESC, id DESC
 LIMIT 3 OFFSET 3;
~~~

**A complete `ORDER BY` does not prevent `OFFSET` drift**; it only eliminates arbitrary ordering among ties. Offset pagination still works for small/rarely changing datasets or UX where arbitrary page jumps and refreshes are acceptable. The mistake is **promising stable multi-request snapshot traversal** without snapshot backing.

### 3.3. Reproduce with Tests Before Fixing

~~~text
Fixture: A(600), B(500), C(400), D(300), E(200), F(100).
T1: GET ?limit=3&offset=0       -> A,B,C.
T2: INSERT X(700), COMMIT.
T3: GET ?limit=3&offset=3       -> C,D,E.   [C repeats]

Reset fixture.
T1: GET ?limit=3&offset=0       -> A,B,C.
T2: DELETE B, COMMIT.
T3: GET ?limit=3&offset=3       -> E,F.     [D skipped]
~~~

This is a **negative test** reproducing the bug, not an assertion that a keyset fix must keep. When switching to cursors, add matching tests for head inserts proving neither C repeats nor D skips, while explicitly defining whether items **inserted behind the cursor** appear in the feed.

## 4. Mistake #2: `ORDER BY` Fails to Establish a Total Order

With **`ORDER BY created_at DESC`** and page size 2, if three orders share the same timestamp, the DB is free to reorder them between queries. This happens **even with zero inserts or deletes**, because relational tables have no inherent ordering for tied rows.

~~~sql
-- Wrong if created_at is not unique:
SELECT id FROM orders
 WHERE tenant_id = :tenant_id
 ORDER BY created_at DESC
 LIMIT :limit OFFSET :offset;

-- Pick a unique, stable tie-breaker:
SELECT id FROM orders
 WHERE tenant_id = :tenant_id
 ORDER BY created_at DESC, id DESC
 LIMIT :limit OFFSET :offset;
~~~

For example, at **`09:00`** we have **c3, c2, c1**, followed by **b9** at 08:59. A deterministic sequence under `(created_at DESC, id DESC)` is **c3, c2, c1, b9**. If a cursor stores **only `created_at`** with predicate `created_at < 09:00`, `c1` is skipped after page 1 `[c3, c2]`. Using `<= 09:00` repeats `c3`/`c2`. Store **both `created_at` and `id`** in the cursor.

**Verify:** all `ORDER BY` columns have deterministic **collation, null ordering, and timezone/precision**; the tie-breaker is unique within the filtered scope; and the backend uses identical sort directions when generating cursors and querying subsequent pages. If the API allows dynamic sorts like price/name/priority, each sort needs its own cursor logic tested for **`NULLS FIRST/LAST`**. Never treat arbitrary UUIDs as "timestamp proxies": UUIDs compare deterministically yet do not inherently encode creation time unless specifically designed (e.g., UUIDv7).

## 5. Mistake #3: Wrong Keyset Boundary or Cursor Derived from Wrong Row

Keyset/cursor pagination avoids offset drift only when the query enforces the exact ordering encoded in the cursor. For `created_at DESC, id DESC`, after item `(t, id)` you must fetch **strictly smaller tuples**, excluding that item itself:

~~~sql
-- PostgreSQL, created_at and id NOT NULL.
SELECT id, created_at, status
  FROM orders
 WHERE tenant_id = :tenant_id
   AND status = :status
   AND (created_at, id) < (:last_created_at, :last_id)
 ORDER BY created_at DESC, id DESC
 LIMIT :requested_size_plus_one;
~~~

For databases lacking equivalent row-value comparators, the logical predicate is:

~~~sql
AND (
     created_at < :last_created_at
     OR (created_at = :last_created_at AND id < :last_id)
)
~~~

**This predicate assumes both keys are `DESC`.** For mixed directions like `created_at DESC, id ASC`, never copy the tuple comparator verbatim; write **`created_at < t OR (created_at = t AND id > lastId)`**. If sort keys are nullable, match `NULLS FIRST/LAST`; SQL comparisons against `NULL` evaluate to `UNKNOWN`, dropping rows.

### 5.1. Wrong Comparison Operators

| `ORDER BY` | Cursor at B | Correct predicate for next page |
|---|---|---|
| `created_at DESC, id DESC` | `(t, B)` | `(created_at, id)` **less than** `(t, B)` |
| `created_at ASC, id ASC` | `(t, B)` | `(created_at, id)` **greater than** `(t, B)` |
| `created_at DESC, id ASC` | `(t, B)` | `created_at < t` **OR** `(created_at = t AND id > B)` |

Using **`<=`** or **`>=`** repeats the previous page's last row; comparing `created_at` without `id` drops tied rows. Always test **identical timestamps, same day, and microsecond differences**, not just synthetic rows spaced an hour apart.

### 5.2. Using the Lookahead Row Drops an Item

To detect a next page, query **`limit + 1`** and return **`limit`** items. Using the **`limit+1`th row** as the cursor drops that row from the sequence:

~~~text
Dataset DESC: A, B, C, D, E.
Client requests limit=2; SQL reads [A, B, C].
RIGHT: body=[A,B], nextCursor=key(B), hasMore=true.
WRONG: body=[A,B], nextCursor=key(C) -> page 2 [D,E], C skipped.
~~~

Even on static data, if the query returns exactly `limit` rows, never infer `hasMore=true` just because the page is "full"—it may be the final page. Use the `limit+1`th row to set `hasMore`. On the final page, **`nextCursor=null` and omit `Link rel=next`**. Avoid generating a cursor from the last item when `hasMore=false`, which forces clients to make a pointless empty-page request.

### 5.3. Truncated Timestamps or Lost Timezones

PostgreSQL **`timestamptz`** stores microsecond precision. If the backend serializes `createdAt` to the client at **millisecond** precision and then builds the next cursor from that rounded value, boundary rounding can push a row onto the wrong side of the comparator. Never build `lastCreatedAt` from **rounded JSON values**; build cursors from exact DB keys using codecs that preserve precision and timezone. Check driver/DB serialization for `Instant`/`OffsetDateTime`, and test pairs differing by **just a few microseconds**.

Do not equate **`created_at`** with **commit timestamp**. A transaction creating a row early and committing late can insert a new row *behind the cursor* after the user already fetched page 1. Watermarks based on `MAX(id)` or `MAX(created_at)` cannot prove a clean snapshot under backfills or out-of-order commits.

## 6. Mistake #4: Sort Keys or Filter Criteria Mutate Mid-Traversal

Keyset pagination is not a snapshot. Suppose results sort by **`score DESC, id DESC`** with A=100, B=90, C=80, D=70; client receives **`A, B`** and cursor `B=90`.

| Mutation before page 2 | Possible outcome |
|---|---|
| Insert X=110 at head | X does not appear in current traversal, yet A/B do not repeat |
| Insert X=75 behind B | X may appear on page 2 despite not existing during page 1 |
| **Update A: 100 → 60** | A can **repeat** on page 2 because it jumped past the cursor |
| **Update D: 70 → 95** | D can **be skipped** because it moved ahead of the unread cursor |
| Delete C before page 2 | C disappears; live feeds do not promise retaining deleted rows |

Even with immutable **`created_at`**, a filter like **`status=OPEN`** can mutate:

- Item C moves from `OPEN` → `CLOSED` after page 1: C vanishes from subsequent pages.
- Item D moves `CLOSED` → `OPEN` behind the cursor: D appears "new".
- Actor's read permission is revoked: the item must vanish or the request must fail—**never preserve stale permissions just because the cursor is signed**.

**Never fix mutating-data quirks by disabling authorization.** If product requirements demand traversing **the exact `OPEN` set at the initial timestamp**, switch the contract/implementation to a **snapshot backed by persisted IDs + versions/representations** or temporal queries. If a live feed suffices, clearly document that newly arriving/mutated items may shift and require a refresh.

### 6.1. Three Approaches Based on Business Needs

1. **Live feed with immutable keys:** sort by immutable **`created_at`/`id`** using keyset. Mutable fields like `status`/`score` can be displayed without participating in `ORDER BY` if UX permits.
2. **Snapshot ID list:** on page 1 GET, mint a `snapshotId` and persist the matching ID list at that logical point; subsequent pages read from that list. If old field values are also needed, store **representations/versions** or use temporal history—an ID list alone cannot resurrect deleted rows.
3. **Async report/export:** `POST` creates a durable job returning **`202 Accepted`** with `Location`; a worker materializes the result with a TTL, and the client downloads snapshot pages. Use idempotency and quotas rather than holding DB transactions open across minutes of user scrolling.

**`REPEATABLE READ` inside one HTTP GET** does not span multiple GETs: each HTTP request normally runs its own transaction. Keeping a DB transaction/snapshot open across an entire user browsing session risks connection exhaustion and vacuum/bloat issues; when strong consistency is needed, design explicit lifecycle-managed snapshot resources.

## 7. Mistake #5: Cursors, Caching, or Replicas Alter Scope

### 7.1. A Cursor Is Not an Access Credential

A cursor may encode **`lastCreatedAt`, `lastId`, `sort`, `status`, `pageSize`, `tenant scope`, `expiry`, and `version`**. Public API clients must treat it as **opaque**; the backend verifies integrity with HMAC/AEAD or server-side state, checking current scope and TTL. **HMAC does not encrypt payloads**: never pack JWTs, raw emails, phone numbers, user profiles, or secrets into cursor tokens.

If a client sends a cursor from **`status=OPEN`** on a request for **`status=CLOSED`**, the key pair may look syntactically valid yet produce wrong results. Reject with **`400` Problem Details** or require restarting per contract—never silently apply new filters against an old boundary. A cursor from tenant A presented with tenant B's JWT must be rejected **before querying**, preventing leakage of tenant A's IDs or existence; every SQL query must also enforce tenant/owner predicates independently of cursor validation.

| Cursor bug | Symptom | How to verify |
| --- | --- | --- |
| Unbound tenant/filter/sort/page size | Repeats/skips when client changes query | Decode safely server-side, compare against policy/scope |
| Unsigned or trusts base64 JSON | Client forges `lastId` to probe unauthorized data | Fuzz MAC, tenant, `lastId` |
| Codec truncates timestamps | Skips adjacent rows | DB precision tests |
| Expired token falls back to page 1 | A/B/C repeat "randomly" | Test expired token → `400`/`410`, no silent reset |
| Cursor built from lookahead row | Drops one row per page | Test N+1 and last-emitted-row cursor |
| Unversioned codec | Old tokens fail decoding after deploy | Compatibility tests/expiry/migration |

### 7.2. Cache Keys, `Link` Headers, and Query Parameters

If a gateway/CDN caches page 2 by **path while ignoring `cursor` or `status` query params**, one user's response gets served to another. That causes both duplicates/skips and **cross-tenant data leaks**. For sensitive collections, start with **`Cache-Control: private, no-store`**; if caching is used, audit **`Authorization`, `Cookie`, `Vary`, tenant scope, query strings, and TTLs** rather than assuming shared caching is safe.

Some UIs grab a new cursor while keeping **stale `sort`/`limit` params**, or concatenate query strings wrongly so the cursor undergoes **double URL encoding**. Both **`Link rel="next"`** and body **`nextCursor`**, if published together, must agree on route, filters, limit, and token. Frontends must reset/lock pagination state when filters change instead of appending stale pages onto a new list.

### 7.3. Read Replica Lag and Consistency Windows

Page 1 may hit primary after a commit while page 2 hits a lagging replica (or vice versa). With the exact same cursor, two replicas see different datasets, masquerading as a SQL bug:

~~~text
T1: Primary commits order X.
T2: GET page 1 on primary -> sees X.
T3: GET page 2 on lagging replica -> older snapshot.
T4: Replica catches up; repeat GET page 2 -> different results.
~~~

If the contract promises **monotonic reads or read-your-writes**, route sensitive sessions to primary or pass a consistency watermark/LSN token waiting for the replica to catch up—**never `sleep(500ms)`** hoping replication finishes. Note that even primary reads **do not create a snapshot** while concurrent writers mutate rows. Instrument replica lag, cache HIT/MISS, and deployment version in traces for correlation.

### 7.4. HTTP Status for Invalid Cursors or Expired Snapshots

~~~http
GET /v1/orders?status=OPEN&limit=20&cursor=corrupted HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
~~~

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Invalid pagination cursor",
  "status": 400,
  "code": "INVALID_CURSOR"
}
~~~

For an **expired/deleted TTL snapshot**, the API may return **`410 Gone`** with code **`SNAPSHOT_EXPIRED`** per contract, guiding the client to start a new query. Never treat a corrupted cursor as page 1 returning `200`, which both duplicates items and hides tampering. **`401`/`403`/`404`** are for auth/permissions and must not turn into `400` simply because a cursor is also invalid; check order must prevent leaking another tenant's data. DB/proxy failures must return appropriate `5xx`, never **`200 + items=[]`**.

## 8. Reference Fix: PostgreSQL Keyset + Java/Spring MVC

Suppose product locks in a **live feed of `OPEN` orders within a tenant**. Orders have immutable `created_at` and unique UUID `id`. Clients only traverse **`created_at DESC, id DESC`** with no jump-to-page-N requirement. This fixes **`OFFSET` drift** and timestamp ties, without turning `status=OPEN` into a frozen snapshot.

### 8.1. Matching Schema and Index

~~~sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    owner_id uuid NOT NULL,
    status varchar(24) NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE INDEX ix_orders_tenant_owner_status_created_id
  ON orders (tenant_id, owner_id, status, created_at DESC, id DESC);
~~~

This DDL is **illustrative for schema migrations**, not executed per HTTP request. If API permissions allow an admin to view an entire tenant, admin queries and indexes differ from normal per-owner queries; **never arbitrarily drop `owner_id`** just to speed up pagination. Seed test databases with duplicate timestamps, multiple tenants, and varied statuses to test indexes and filters.

### 8.2. Cursor Contract and Query Service

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

record Actor(UUID tenantId, UUID userId) {}
record OrderItem(UUID id, Instant createdAt, String status) {}
record OrderPage(List<OrderItem> items, String nextCursor,
                 boolean hasMore) {}
record PageCursor(UUID tenantId, UUID userId, String status,
                  int limit, Instant lastTime, UUID lastId,
                  Instant expiresAt) {}

interface SignedCursorCodec {
    // Verify HMAC/AEAD, expiry, tenant/user, filter, limit, and version.
    PageCursor decode(String token, Actor actor, String status, int limit);
    String encode(PageCursor cursor);
}

@Service
class OrderPaginationService {
    private final NamedParameterJdbcTemplate jdbc;
    private final SignedCursorCodec cursors;
    private final Clock clock;

    OrderPaginationService(NamedParameterJdbcTemplate jdbc,
                           SignedCursorCodec cursors, Clock clock) {
        this.jdbc = jdbc;
        this.cursors = cursors;
        this.clock = clock;
    }

    OrderPage list(Actor actor, String status, int limit, String token) {
        if (limit < 1 || limit > 100
                || !("OPEN".equals(status) || "CLOSED".equals(status))) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid pagination params");
        }
        if (token != null && token.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Empty cursor");
        }

        PageCursor after = token == null ? null
                : cursors.decode(token, actor, status, limit);
        var args = new MapSqlParameterSource()
                .addValue("tenant", actor.tenantId())
                .addValue("owner", actor.userId())
                .addValue("status", status)
                .addValue("limitPlusOne", limit + 1);
        String query = """
                SELECT id, created_at, status
                  FROM orders
                 WHERE tenant_id = :tenant
                   AND owner_id = :owner
                   AND status = :status
                """;
        if (after != null) {
            query += """
                   AND (created_at, id) < (:lastTime, :lastId)
                """;
            args.addValue("lastTime",
                         OffsetDateTime.ofInstant(
                             after.lastTime(), ZoneOffset.UTC))
                .addValue("lastId", after.lastId());
        }
        query += """
                 ORDER BY created_at DESC, id DESC
                 LIMIT :limitPlusOne
                """;

        List<OrderItem> rows = jdbc.query(query, args,
            (rs, rowNum) -> new OrderItem(
                rs.getObject("id", UUID.class),
                rs.getObject("created_at",
                             OffsetDateTime.class).toInstant(),
                rs.getString("status")));

        boolean hasMore = rows.size() > limit;
        List<OrderItem> items = List.copyOf(
            rows.subList(0, Math.min(limit, rows.size())));
        String next = null;
        if (hasMore) {
            OrderItem last = items.get(items.size() - 1);
            next = cursors.encode(new PageCursor(
                actor.tenantId(), actor.userId(), status, limit,
                last.createdAt(), last.id(),
                clock.instant().plus(Duration.ofMinutes(10))));
        }
        return new OrderPage(items, next, hasMore);
    }
}
~~~

Key fixes:

- **`WHERE tenant_id` and `owner_id`** apply directly in SQL—never filter permissions post-`LIMIT`. For complex policies, push conditions into SQL/RLS or account for them before computing page boundaries.
- **`ORDER BY` and cursor comparator** align; **`id`** breaks `created_at` ties. Cursor derives from the **last returned row**, never the lookahead row.
- **Timestamps come directly from DB** via `Instant`/`OffsetDateTime` without rounding through JSON responses.
- **`SignedCursorCodec`** is an interface requiring an implementation with **HMAC/AEAD, version, TTL, strict parsing, and scope binding**—never a stub returning data on invalid tokens.
- SQL clauses come from constants; **never concatenate client-supplied tokens or sort expressions**. Select sort fields from an allowlist.

When **`hasMore=false`**, JSON emits `nextCursor=null` and HTTP omits `Link` next. Having exactly `limit` rows with no `limit+1`th row is still the final page. Run tests against a production-compatible database engine to verify PostgreSQL UUID ordering and timestamp precision; sorting an in-memory JVM mock list is insufficient.

### 8.3. Controller Preserving Consistent HTTP Contract

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.util.UriComponentsBuilder;

interface VerifiedActorResolver {
    // Extract tenant/owner from verified JWT and permitted membership.
    Actor resolve(Jwt jwt);
}

@RestController
class OrderPaginationController {
    private final OrderPaginationService pages;
    private final VerifiedActorResolver actors;

    OrderPaginationController(OrderPaginationService pages,
                              VerifiedActorResolver actors) {
        this.pages = pages;
        this.actors = actors;
    }

    @GetMapping(value = "/v1/orders",
                produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderPage> list(
        @AuthenticationPrincipal Jwt jwt,
        @RequestParam(defaultValue = "OPEN") String status,
        @RequestParam(defaultValue = "20") int limit,
        @RequestParam(required = false) String cursor) {
        Actor actor = actors.resolve(jwt);
        OrderPage result = pages.list(actor, status, limit, cursor);
        var response = ResponseEntity.ok()
            .cacheControl(CacheControl.noStore());
        if (result.nextCursor() != null) {
            String next = UriComponentsBuilder.fromPath("/v1/orders")
                .queryParam("status", status)
                .queryParam("limit", limit)
                .queryParam("cursor", result.nextCursor())
                .build().encode().toUriString();
            response.header(HttpHeaders.LINK,
                            "<" + next + ">; rel=\"next\"");
        }
        return response.body(result);
    }
}
~~~

The backend must configure **OAuth2 Resource Server** validating signature/issuer/audience/lifetime and scopes; this controller assumes JWTs passed security filters. **Route-level scopes do not replace per-tenant/owner queries.** Relative `Link` URIs avoid echoing untrusted `Host`/`X-Forwarded-Host` headers when ingress lacks strict sanitization. Also test proxy prefixes and URL encoding if the public path differs from `/v1/orders`.

### 8.4. Never Rely on Client-Side Deduplication Alone

A frontend can use a `Map`/`Set` keyed by ID to **hide duplicates**, yet it cannot recover skipped rows. If sort keys mutate or snapshots drift, "filtering C out of page 2" leaves only two items on the page and may lose D permanently. UI deduplication is a **defensive UX layer**, not proof of a sound SQL contract. Whenever sort/filter changes, the client must **reset list + cursor + in-flight requests**, discarding late stale responses to keep one coherent logical page chain.

## 9. Regression Testing: From SQL to HTTP Across Two Pages

A test calling GET page 1 then GET page 2 **with no concurrent writer** only validates static data. Real pagination bugs require **committing mutations between HTTP calls** against a production-compatible DB/driver to exercise timestamp precision, isolation, and tuple comparisons.

| Test case | Setup | Correct expectation |
|---|---|---|
| 0, 1, N−1, N, N+1 items | Page size N | No next when exhausted; next when more remain |
| Identical timestamps | 3 items sharing `created_at` | No repeats/skips; `id` breaks ties |
| Head insert after page 1 | Commit X with key > cursor | Page 2 does not repeat already-emitted items |
| Delete emitted item | Commit `DELETE B` after page 1 | Cursor boundary unaffected; continues with subsequent rows |
| Insert behind cursor | Backfill X with key < cursor | X may appear in live feed; not claimed as snapshot |
| Update sort key across cursor | Lower A's score and raise D's | Illustrates live keyset limits without asserting snapshot |
| Update status | `OPEN` → `CLOSED` behind cursor | Item drops out of filtered feed |
| Microsecond cursor precision | Two rows differing by microseconds | Query uses exact DB key; no skip |
| Tenant B's cursor | Token/actor belongs to tenant A | `400`/`403` per contract; zero leakage of B |
| Mutated limit/sort/filter | Reuse old cursor | `400`; no silent reset to page 1 |
| Tampered/expired cursor | Invalid MAC, old TTL | `400` or `410` per contract; no full scan |
| Replica lag / cache collision | Route via lagging replica / bad cache key | Meets consistency policy or `no-store` |
| Client changes filter mid-flight | Out-of-order HTTP responses | UI discards stale page without appending to new chain |

### 9.1. Sample Integration Test with MockMvc

The JUnit snippet below is a **test skeleton**: provide real PostgreSQL write fixtures and matching test actor/JWT setups. Seed A/B/C/D with **distinct `created_at` timestamps all older than X's insert timestamp**, under matching tenant/owner:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.List;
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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPaginationIncidentIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void insertBeforeCursorDoesNotRepeatOrSkipOldRows()
            throws Exception {
        UUID tenant = UUID.randomUUID();
        UUID owner = UUID.randomUUID();
        List<UUID> oldIds = seedFourOpenOrdersInDescendingOrder(
                tenant, owner); // fixture COMMITs A,B,C,D.

        var first = mvc.perform(get("/v1/orders")
                .with(jwt().jwt(t -> t.subject(owner.toString())
                    .claim("tenant_id", tenant.toString()))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read")))
                .param("status", "OPEN")
                .param("limit", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(2))
            .andExpect(jsonPath("$.hasMore").value(true))
            .andReturn();
        JsonNode page1 = json.readTree(
            first.getResponse().getContentAsString());
        assertEquals(oldIds.get(0).toString(),
            page1.path("items").get(0).path("id").asText());
        String token = page1.path("nextCursor").asText();

        insertCommittedOpenOrder(tenant, owner,
            Instant.parse("2026-11-18T12:00:00Z"));

        var second = mvc.perform(get("/v1/orders")
                .with(jwt().jwt(t -> t.subject(owner.toString())
                    .claim("tenant_id", tenant.toString()))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read")))
                .param("status", "OPEN")
                .param("limit", "2")
                .param("cursor", token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.hasMore").value(false))
            .andReturn();
        JsonNode page2 = json.readTree(
            second.getResponse().getContentAsString());
        assertEquals(oldIds.get(2).toString(),
            page2.path("items").get(0).path("id").asText());
        assertEquals(oldIds.get(3).toString(),
            page2.path("items").get(1).path("id").asText());
        assertTrue(page2.path("nextCursor").isNull());
    }
}
~~~

**Limitations:** fixture methods are pseudocode; you need a migrated/seeded test database, `SignedCursorCodec`, `Clock`, JWT claim mapping, and `SecurityFilterChain`. **`jwt()` mocks authentication** without verifying signatures, issuer, or audience; add separate integration tests with test JWKS/tokens for those boundaries. Never wrap the entire test method in an outer **`@Transactional`** that prevents HTTP/fixture transactions from seeing committed rows.

### 9.2. Controlled Concurrency Testing

~~~text
Client thread: GET page 1 -> save nextCursor -> signal page1Done.
Writer thread: wait page1Done -> INSERT/DELETE/UPDATE -> COMMIT.
Writer thread: signal mutationCommitted.
Client thread: wait mutationCommitted -> GET page 2 -> assert IDs.
~~~

Use **`CountDownLatch`/`CyclicBarrier`** or futures, ensuring the writer uses a **separate transaction/connection**. Never use `Thread.sleep(500)` assuming commit finished. For snapshots, assert **set equality and representation versions** as of snapshot creation. For live keysets, assert **monotonic key boundaries and no duplicates from head inserts**, rather than expecting deleted or status-changed rows to remain.

### 9.3. Property-Based Testing and Fault Injection

Generate randomized datasets with tied timestamps, interleaved statuses/tenants, concurrent inserts/deletes/updates, and page sizes from `1` to max. Log random seeds, commit ordering, and cursor boundaries on failure for deterministic replay. Invariants without mutations: full traversal returns exact IDs in total order, zero duplicates, zero skips, `next` strictly advances toward smaller keys, and traversal terminates. **With concurrent mutations**, the test oracle must model visibility at each `SELECT` instead of comparing a live feed against the initial snapshot.

For replicas/caches, inject **controlled lag, stale cache hits, or query-stripping CDNs**, verifying responses preserve isolation or enforce **`no-store`/primary routing** per contract. Test outages returning proper `5xx` rather than fake empty lists. At the gateway, verify **query parameters remain preserved and URL-encoded** when clients follow `Link rel=next`.

## 10. Runbook to Mitigate Impact During an Active Bug

| Step | Safe action | What to avoid |
|---|---|---|
| **1. Classify impact** | Separate UI duplicates from API skips; bound affected routes, tenants, deploys | Assuming every 404/duplicate shares one cause |
| **2. Gather evidence** | Request IDs, two pages, cursor hash, SQL shape, commit timeline, replica/cache state | Logging raw JWTs, PII cursors, or full payloads |
| **3. Check deployment** | Diff sort/query/cursor versions, feature flags, migrations, query plans | Blindly rolling back incompatible schemas/token formats |
| **4. Stop data risk** | For exact exports, temporarily route to snapshot jobs/primary or restrict feature | Letting truncated exports report success |
| **5. Improve UX safely** | Allow refresh/restart cursor chain, warn that feed is live | Deduplicating in UI and treating skips as fixed |
| **6. Fix and test** | Regression tests for offset drift, ties, `limit+1`, tenants, cache/replicas | Testing only static data or unit mocks |
| **7. Confirm recovery** | Reconcile IDs against source per contract, track duplicates/skips and 4xx/5xx | Closing incident on RPS/CPU alone |

If an exported report went out **incomplete** with business impact, mark affected outputs, **reconcile against the source of truth**, and consider idempotent re-generation. Never "patch missing rows" by firing a brand-new `POST` export key if that spawns duplicate jobs or charges. For live feeds, advise users to **refresh from page 1** once fixed; for snapshot exports, provide **reproducible snapshot versions**.

Operational telemetry should track **page request rate, p95/p99 latency, deep-page query times, rows scanned, invalid/expired cursors, cache HIT/MISS, replica lag, user refresh rates**, and where supported by reconciliation, **duplicate/skipped IDs** on test cohorts. Metrics must never carry raw cursors, `orderId`, JWTs, URLs with tokens, or `userId` as labels. Use access-controlled traces/sampled logs rather than logging every customer row just to catch pagination bugs.

## 11. Diagnostic Exercise: Order Feed and Revenue Export

An Orders API runs four Spring Boot replicas, PostgreSQL primary with two read replicas, Redis cache, and a gateway. **`GET /v1/orders?status=OPEN&limit=3`** uses `OFFSET`, sorted by **`updated_at DESC`** where many rows share identical timestamps. One customer reports **B repeats** in the feed; a partner exporting all orders for reconciliation finds **D missing**. During traversal, staff regularly move orders from `OPEN` to `CLOSED`, and workers backfill records.

Work through these steps in order:

1. Write **two HTTP requests/responses** with filters, limit, cursor/offset, and IDs; reproduce a duplicate via `INSERT` and a skip via `DELETE`/status change.
2. Show why **`ORDER BY updated_at DESC`** is unstable; add a tie-breaker and explain why that **does not fix `OFFSET` drift**.
3. Write keyset SQL **`created_at DESC, id DESC`** for the live feed, including tenant/owner filters and **`limit+1`** logic; test tied timestamps.
4. Predict outcomes when A's `updated_at` moves from newer to older after page 1 or D transitions to `CLOSED`; why can keyset still repeat/skip when sort keys/filters mutate?
5. Design a **snapshot-backed export** returning the exact order set at request time, covering snapshot ID, TTL, job URI, representations/versions, and deleted rows.
6. Test tenant A's cursor with tenant B's JWT, changing `status` while reusing a cursor, and corrupting the MAC; specify HTTP codes and non-leakage guards.
7. Inspect **Redis cache keys** and primary/replica routing; propose a read-consistency strategy and metrics distinguishing lag from SQL bugs.
8. Build at least **eight automated tests**, covering a writer committing between two GETs, microsecond timestamps, N+1 lookahead, end-of-cursor, and gateway `Link` encoding.
9. Write a **one-page on-call runbook**: impact, evidence, rollback guards, mitigating incomplete exports, and closure criteria.

**Hints:** feeds use keyset pagination on immutable sort keys with a refresh policy; exports need **reproducible** snapshots. Never use `MAX(id)` as a commit watermark if sequences allocate before `COMMIT`. If a snapshot stores IDs only and rows are deleted/mutated, the API needs a policy or versioned representations to honor its promise. Never drop tenant filters or turn `404` into `200` to "clean up" metrics. Client-side deduplication only hides duplicates—it **never restores skipped data**.

## 12. Post-Fix Checklist and References

- [ ] Separated **live feed** and **snapshot/export** into two explicit contracts.
- [ ] Captured two HTTP requests/responses with identical tenant/filter/sort/limit plus `COMMIT` timeline.
- [ ] **`ORDER BY`** defines a total order with unique tie-breaker, explicit null ordering, and collation.
- [ ] Stopped claiming `OFFSET` is stable across concurrent inserts/deletes.
- [ ] Keyset predicate matches sort directions, uses the **full key tuple**, and preserves timestamp precision.
- [ ] **`nextCursor` comes from the last emitted row**, never lookahead; no `next` on the final page.
- [ ] Tenant/owner filters run **before `LIMIT`**, authz runs on every request, and cursors carry MAC, expiry, version, and scope binding.
- [ ] Defined policies for sort/filter mutations, replica lag, cache keys, query encoding, and frontend filter resets.
- [ ] Tested against real/production-compatible PostgreSQL, separate writer transactions, N/N+1 boundaries, and barrier-synchronized mutations.
- [ ] Prepared runbooks, conditional rollbacks, export reconciliation, and safe telemetry.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 8288 Web Linking**, https://www.rfc-editor.org/rfc/rfc8288.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **PostgreSQL SELECT/ORDER BY/LIMIT/OFFSET**, https://www.postgresql.org/docs/current/sql-select.html; **PostgreSQL Transaction Isolation**, https://www.postgresql.org/docs/current/transaction-iso.html; **Spring Data JDBC**, https://docs.spring.io/spring-framework/reference/data-access/jdbc.html; **Spring MVC Testing (MockMvc)**, https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html; **Testcontainers PostgreSQL**, https://java.testcontainers.org/modules/databases/postgres/.

**Conclusion:** Missing or duplicate items have no single root cause. Start from **the data contract at a point in time**, reproduce with **requests and committed transactions**, and distinguish **`OFFSET` drift, non-total ordering, cursor boundaries, sort/filter mutations, and replica/cache issues**. Choose **keyset for live feeds** and **snapshots for reproducible datasets**, preserve per-tenant authorization, and verify with regression tests rather than masking symptoms in the UI.
