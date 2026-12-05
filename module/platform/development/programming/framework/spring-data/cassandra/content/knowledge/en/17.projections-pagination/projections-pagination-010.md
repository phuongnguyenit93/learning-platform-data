# Designing Cursor APIs and Protecting Pagination Tokens

When building a REST API on **Apache Cassandra** with **Spring Data Cassandra**, a common question is: *"How do we return the 25 newest events and let clients fetch the next page without rescanning everything?"* The page-number and offset pagination familiar from some relational databases does not align with Cassandra's **partition key** and **clustering columns** storage layout.

A **cursor**-based API returns the current page's data alongside a **continuation token** so clients can request the next page. Cassandra's Java Driver provides **paging state** to resume executing a CQL query, yet paging state is not proof of authorization and **must never be returned raw as a trusted token**. The application must bind it to the exact query, user, tenant scope, and expiration, and protect token integrity.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_CASSANDRA** module. It focuses on API contract design, extracting paging state, choosing projections, HMAC/AES-GCM, authentication/authorization, handling data mutations between pages, and paginating across multiple partitions. Examples use Java Driver 4.x and compatible Spring Boot/Spring Data Cassandra; check exact API signatures against the version you are running.

## 1. Why use cursors instead of page numbers?

In relational systems, an API sometimes accepts:

~~~text
GET /orders?page=200&size=25
~~~

and translates it into a `LIMIT`/`OFFSET` query. Cassandra does not provide a **random-jump operation to row 5,001** with the same model and predictable cost. Rows are stored by partition; to continue reading, the driver relies on a **paging state** returned by Cassandra.

A better-fitting contract:

~~~text
GET /v1/events?day=2026-11-25&limit=25
GET /v1/events?cursor=<next-page-token>
~~~

| Mechanism | Meaning | Trade-offs to consider |
| --- | --- | --- |
| Page number / offset | Client directly requests page N | Cassandra lacks relational-style random offsets |
| **Cursor / paging state** | Continues from prior query state | Must keep query/parameters compatible and protect the token |
| Keyset / seek pagination | Continues after the last returned sort key | Requires a unique sort key and valid CQL range predicates |
| Multi-partition pagination | App coordinates multiple sources/sub-pages | Must cap fan-out, merge order, and track continuation state |

**A cursor is not a transactional snapshot.** If inserts, deletes, or TTL expirations occur between two requests, pages may not reflect an immutable snapshot of the dataset. Cursors simply support **resuming reads according to deterministic rules**.

## 2. Design the table before designing the cursor

Suppose the API displays **the newest events for a tenant on a given day**, with up to roughly 25 rows per page. The Cassandra table is structured specifically for this query:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    status      text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
~~~

Where:

- `(tenant_id, event_day)` is the **composite partition key**. The API must supply both values to read a single partition.
- `occurred_at` and `event_id` are **clustering columns**, giving newest-first ordering and preventing key collisions for simultaneous events.
- `payload` may be large, whereas the list screen only needs code, type, and status. This motivates choosing a **projection** instead of `SELECT *`.

This example assumes a datacenter named `dc1` and replication factor 3; match topology/replication to your real cluster. Production schemas should be managed via migrations rather than relying on each instance's startup.

List query:

~~~sql
SELECT occurred_at, event_id, event_type, status
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?;
~~~

This CQL omits a fixed `LIMIT` in the driver-paging example: the app sets page size to fetch data in batches and continues via paging state. If you add `LIMIT 100`, understand that the entire query will **never return more than 100 rows**, even if the client keeps asking for additional pages.

**Caution:** page size does not make a giant partition small. If one tenant/day accumulates too many events, evaluate partition size, traffic, and TTL/tombstones, and consider adding an hourly bucket or shard to the partition key.

## 3. Projections and query stability

On the same table, these two queries carry different read costs and payloads:

~~~sql
-- List page: small payload, fixed required columns.
SELECT occurred_at, event_id, event_type, status
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?;

-- Detail view: payload may be large, read by full primary key.
SELECT occurred_at, event_id, event_type, status, payload
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

Projections reduce network traffic and Java decoding cost for list views. In Spring Data Cassandra, projections can use DTOs/interfaces or explicit column queries via `CassandraTemplate`/repositories; when **explicit paging state** is needed, the Java Driver is a direct option.

However, **a list query's paging state cannot be reused arbitrarily for a detail query**. Changing the projection, predicates, ordering, keyspace, bindings, or CQL structure can invalidate continuation. Treat each stable CQL pattern as a **query contract version** for the cursor.

| Query component | Changeable when reusing an old cursor? | Reason |
| --- | --- | --- |
| Tenant, event day | **No** | Changes the queried partition |
| Filters and bound values | **No** | Produces a different result set |
| Projection / `SELECT` columns | **No** | Alters the CQL and result decoding |
| Ordering / clustering | **No** | Continuation position loses the same meaning |
| Page size | Keep fixed within a cursor | Stabilizes API contract and simplifies enforcement |
| Query/schema version | Must stay compatible | Migrations can invalidate older paging state |

Therefore, rather than letting clients alter filters on page 2, the API issues a **cursor bound to the initial predicates**. If the client wants new filters, start a fresh first-page query.

## 4. Cursor-based REST API contract

A clean design:

~~~http
GET /v1/events?day=2026-11-25&limit=25
Authorization: Bearer <access-token>
~~~

The server **derives the tenant from the authenticated identity/permissions** rather than letting clients edit tenants inside a cursor. Response:

~~~json
{
  "data": [
    {
      "eventId": "550e8400-e29b-41d4-a716-446655440000",
      "occurredAt": "2026-11-25T08:30:00Z",
      "eventType": "ORDER_PAID",
      "status": "PROCESSED"
    }
  ],
  "page": {
    "limit": 25,
    "nextCursor": "v1.k1.eyJ2IjoxLC4uLn0.ZGVtbw",
    "hasMore": true
  }
}
~~~

Here `nextCursor` is only a **format mockup**, not a valid signed token. In a real system, it is built from the returned paging state, query metadata, and signature/encryption.

Next page:

~~~http
GET /v1/events?cursor=<opaque-next-cursor>
Authorization: Bearer <access-token>
~~~

The server verifies the token, checks current identity/permissions, restores query parameters, and resumes. When data is exhausted:

~~~json
{
  "data": [],
  "page": {
    "limit": 25,
    "nextCursor": null,
    "hasMore": false
  }
}
~~~

**Recommended conventions:**

1. Clients treat `nextCursor` as an **opaque string**: never parse, modify, or infer its contents.
2. Do not pass a cursor alongside conflicting new filters. If both are permitted, the server must verify an exact match.
3. Clamp `limit` server-side—for example, default 25 and allowed 1 to 100—never accepting unbounded values.
4. The final page returns `nextCursor: null` instead of re-emitting an old cursor.
5. An API may return fewer items than `limit` in some cases; **never infer exhaustion solely from returned row count**—rely on continuation state instead.
6. Give tokens a short lifetime, such as 15 minutes, matching product needs and typical browsing sessions; this is an application policy, not a fixed Cassandra limit.

## 5. Paging state in Java Driver 4.x

The Java Driver supports page size and paging state for a prepared CQL statement. Reading within one partition typically follows this flow:

~~~text
First HTTP request
      |
      v
PreparedStatement + bind(tenant, day) + pageSize
      |
      v
Cassandra returns page A + paging state A
      |
      v
Application returns data A + protected cursor

Next HTTP request + cursor
      |
      v
Verify cursor, restore exact tenant/day/query
      |
      v
BoundStatement + paging state A
      |
      v
Cassandra returns page B + paging state B (or exhausted)
~~~

**Paging state is not a row index.** It is continuation data meaningful to the query, driver, and server; never edit bytes inside it, compare two states as offsets, or pass query A's token to query B.

### Java code reading a single page via the async driver API

Java 17 example with `CqlSession` and `AsyncResultSet`; this code focuses purely on the Cassandra query, **without controller auth checks or token signing**:

~~~java
import java.nio.ByteBuffer;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public record EventSummary(
        UUID eventId, Instant occurredAt,
        String eventType, String status) {}

public record RawPage(
        List<EventSummary> items, ByteBuffer nextState) {}

public final class EventPageReader {
    private final CqlSession session;
    private final PreparedStatement query;

    public EventPageReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT occurred_at, event_id, event_type, status
            FROM activity_ks.events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            """);
    }

    public CompletionStage<RawPage> readOnePage(
            UUID tenantId,
            LocalDate day,
            int pageSize,
            ByteBuffer previousState) {

        BoundStatementBuilder statement = query.boundStatementBuilder()
                .setUuid(0, tenantId)
                .setLocalDate(1, day)
                .setPageSize(pageSize);

        if (previousState != null) {
            statement.setPagingState(previousState.asReadOnlyBuffer());
        }

        return session.executeAsync(statement.build())
                .thenApply(page -> {
                    List<EventSummary> events = new ArrayList<>();
                    for (Row row : page.currentPage()) {
                        events.add(new EventSummary(
                            row.getUuid("event_id"),
                            row.getInstant("occurred_at"),
                            row.getString("event_type"),
                            row.getString("status")
                        ));
                    }

                    ByteBuffer nextState = null;
                    if (page.hasMorePages()) {
                        ByteBuffer state =
                            page.getExecutionInfo().getPagingState();
                        if (state != null) {
                            nextState = state.asReadOnlyBuffer();
                        }
                    }
                    return new RawPage(events, nextState);
                });
    }
}
~~~

Implementation notes:

- The `record` declarations are shown together for readability; in real source code, place each public type in its own file.
- Reuse a fixed `PreparedStatement` per query template; never call `prepare()` on every HTTP request.
- `currentPage()` iterates only the **current page**; do not call `fetchNextPage()` when each HTTP request is meant to return one page.
- When `hasMorePages()` is false, `nextState` must be `null` and the API returns `nextCursor: null`.
- `ByteBuffer` holds binary data; when packing a token, copy its remaining bytes and encode with Base64URL rather than treating the buffer as UTF-8 text.
- Verify exact method names for getting and binding paging state against your Driver 4.x release; never interpret state bytes in business logic.
- This snippet omits page-size validation, authorization, error handling, and token protection: those belong in the outer API layer.

Example copying the state without mutating the original buffer's position:

~~~java
ByteBuffer view = rawPage.nextState().asReadOnlyBuffer();
byte[] stateBytes = new byte[view.remaining()];
view.get(stateBytes);
String encoded = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(stateBytes);
~~~

Execute this only when `nextState() != null`. A Base64URL-encoded state is **not safe to hand to clients unprotected**: Base64 is an encoding, not a signature or encryption.

## 6. Why shouldn't you return raw paging state directly?

Some online examples grab the driver state, Base64URL-encode it, and send it out:

~~~text
nextCursor = base64url(driverPagingState)
~~~

This skips **API contract protection**. Clients can send arbitrary strings, swap someone else's token, or reuse a token against another query. Even if the driver rejects an invalid paging state, **the driver does not replace application authentication and authorization**.

Requirements to satisfy:

| Risk | Protection mechanism |
| --- | --- |
| Client edits paging state, filter, or tenant | HMAC signature or authenticated encryption over the entire payload |
| Using someone else's cursor | Bind cursor to identity/tenant and **re-verify after authenticating the request** |
| Using cursor for a different query | Bind query ID, projection, filters, sort order, and page size |
| Cursor lives too long | Include `issuedAt`/`expiresAt` and enforce application TTL |
| Oversized token or corrupt input | Cap input byte length, validate format/version, reject before heavy decoding |
| Token leaked via logs/analytics | Never log full values; avoid exposing sensitive tokens in URLs, proxies, or telemetry |
| Signing secret leaked/rotated | Key ID, rotation, and storing keys in a secret manager |
| User's permissions revoked | Re-check authorization **every time** a cursor is used; never rely solely on old claims |

**Rule of thumb:** signatures prevent **token tampering**, not **reading** the payload. If a cursor holds sensitive IDs, paging state, or filter details that must stay confidential, use **authenticated encryption** such as AES-GCM rather than HMAC alone.

## 7. What data should be packed inside a cursor?

Illustrative logical payload:

~~~json
{
  "v": 1,
  "queryId": "events-by-tenant-day-summary-v1",
  "subject": "principal-opaque-id",
  "tenantId": "550e8400-e29b-41d4-a716-446655440000",
  "eventDay": "2026-11-25",
  "filtersHash": "base64url-sha256-of-canonical-filters",
  "pageSize": 25,
  "pagingState": "base64url-driver-paging-state",
  "issuedAt": 1795590000,
  "expiresAt": 1795590900
}
~~~

The timestamps shown here are **Unix epoch seconds** for cursor metadata, not Cassandra write timestamps. In real implementations, compute `issuedAt`/`expiresAt` from the server clock with a bounded lifetime. With HMAC alone, Base64URL-encoded JSON is **not confidential**.

Field breakdown:

| Field | Purpose |
| --- | --- |
| `v` | Token structure version so parsers know how to decode it |
| `queryId` | Fixed version identifier for the CQL template and projection |
| `subject` | Bound to the authenticated principal; use an opaque identifier, avoiding unnecessary PII |
| `tenantId` | Scopes the partition/tenant boundary |
| `eventDay` | Preserves the exact day bucket queried |
| `filtersHash` | Detects changes to filters, sort, or options affecting the result set |
| `pageSize` | Prevents clients from bumping page size on later pages or altering query settings |
| `pagingState` | Encoded driver state bytes for transport |
| `issuedAt`, `expiresAt` | Bounds continuation lifetime |

Not every token must embed every parameter inline. It can instead carry a **query fingerprint** and a lookup key pointing to a server-side state record; the trade-off is maintaining TTL-backed storage, cross-instance access, and cleanup.

### Filter canonicalization

When an API accepts filters for event type, date, status, or sort order, derive the hash from a **canonicalized, versioned representation**:

~~~text
queryId: events-by-tenant-day-summary-v1
tenant: 550e8400-e29b-41d4-a716-446655440000
day: 2026-11-25
eventTypes: [ORDER_PAID, ORDER_SHIPPED] (sorted)
sort: occurred_at_desc,event_id_desc
projection: summary_v1
pageSize: 25
~~~

Filter set ordering, field names, date formatting, locale, and types must follow strict rules so **two equivalent requests yield the exact same fingerprint**. If filter validity depends on user, tenant, or role, still re-validate the current request.

## 8. Signing cursors with HMAC-SHA256

A common way to protect **integrity** is formatting:

~~~text
v1.<key-id>.<base64url(payload-json)>.<base64url(hmac-sha256)>
~~~

The signature must cover **version, key ID, and the entire encoded payload**—not just the paging state. The key ID looks up the matching secret from an allowed keyring while also being covered by the signature.

Illustrative Java snippet for **signing and integrity verification**; JSON serialization is handled separately beforehand and **parsed only after verification succeeds**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CursorHmac {
    private static final Base64.Encoder ENC =
        Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC =
        Base64.getUrlDecoder();

    private CursorHmac() {}

    public static String sign(
            byte[] payloadJson, String keyId, byte[] secret)
            throws GeneralSecurityException {
        String body = "v1." + keyId + "." +
            ENC.encodeToString(payloadJson);
        return body + "." + ENC.encodeToString(mac(body, secret));
    }

    public static byte[] verify(
            String token, Map<String, byte[]> keyring)
            throws GeneralSecurityException {
        if (token == null || token.length() > 8192) {
            throw new SecurityException("Invalid cursor");
        }
        String[] parts = token.split("\\.", -1);
        if (parts.length != 4 || !"v1".equals(parts[0])) {
            throw new SecurityException("Invalid cursor");
        }

        byte[] secret = keyring.get(parts[1]);
        if (secret == null) {
            throw new SecurityException("Invalid cursor");
        }

        String body = parts[0] + "." + parts[1] + "." + parts[2];
        byte[] actual = DEC.decode(parts[3]);
        byte[] expected = mac(body, secret);
        if (!MessageDigest.isEqual(actual, expected)) {
            throw new SecurityException("Invalid cursor");
        }
        return DEC.decode(parts[2]);
    }

    private static byte[] mac(String body, byte[] secret)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(
            body.getBytes(StandardCharsets.US_ASCII));
    }
}
~~~

This illustrates **only the signature check**, not a full production cursor decoder. In production, also validate decoded field lengths, JSON schema, `issuedAt`/`expiresAt`, query ID, filter fingerprint, page size, issuer/audience if needed, subject/tenant, and current authorization. Catch Base64 `IllegalArgumentException` and return a generic API error without leaking stack traces or payloads.

**Protecting secret keys:** never hardcode secrets in source code or store them alongside tokens. Load strong HMAC keys from a secret manager/KMS or controlled environment configuration with strict access controls. Keep `keyId` restricted to an **allowlist**; never turn it into a filesystem path or URL to fetch external keys dynamically.

### How does HMAC differ from AES-GCM?

| Approach | Tamper protection | Hides payload contents | When appropriate |
| --- | --- | --- | --- |
| Plain Base64URL | **No** | No | Internal encoding only; never a trusted token |
| HMAC-SHA256 | **Yes** when implemented properly | **No** | Cursor carries no confidential details |
| AES-GCM with unique nonce | **Yes** via authentication tag | **Yes** | Cursor holds sensitive paging or filter metadata |
| Random ID looking up server state | Depends on ID entropy + storage/auth | Exposes no payload directly | When easy revocation and centralized state control are needed |

When using **AES-GCM**, generate a fresh nonce for every encryption via a secure RNG and never reuse a nonce with the same key; bind version/key ID in associated data (AAD) and verify the authentication tag before parsing contents. Never invent custom cryptography or use unauthenticated AES-CBC.

## 9. Cursor verification pipeline on every request

Upon receiving a cursor, the server should execute in order:

1. **Authenticate the HTTP request**; retrieve current subject/tenant and permissions from the auth system.
2. **Bound token string length**, segment count, and decoded byte size before expensive parsing.
3. Read minimal version/key ID, look up the key from an **allowed keyring**, and verify HMAC or perform authenticated AES-GCM decryption.
4. **Only after verifying integrity**, parse the payload against a length- and type-bounded schema.
5. Verify the token is not expired, not used before `issuedAt`, and its query version is still supported.
6. Match subject/tenant against the authenticated identity and **re-check authorization**. A valid signature does not mean the user still holds access.
7. Verify limit, projection, sort, filter fingerprint, bucket, and all required query parameters.
8. Decode paging state from Base64URL within byte bounds, bind it to **the CQL template matching `queryId`**, and execute.
9. Read the current page, build a new cursor from the next paging state, sign/encrypt it, and return it.

Never take a tenant ID from the payload and let it **override** the authenticated user's tenant. Payload values can serve as protected request state, yet **execution scope** must always be constrained by the active principal and permissions.

Reasonable HTTP error responses:

| Scenario | Error response |
| --- | --- |
| Malformed token / invalid signature | `400 Bad Request` with generic app error code; never leak secrets |
| Expired token or retired `queryId` | `400`/`410` per API contract; instruct client to reload from page 1 |
| Tenant access revoked | `403 Forbidden` (or `404` per resource-hiding policy) |
| Cassandra timeout/unavailable | `503` or appropriate infra error; never return a bogus cursor |
| Query/paging state invalid after schema change | Return cursor-invalid error prompting a restart |

Avoid uninformative `500` responses for client errors, while never exposing paging state internals, internal key IDs, or sensitive CQL values in error messages.

## 10. Key rotation, replay, and revocation

A valid cursor can normally be **replayed** before expiration to re-read the same position. HMAC does not make a token single-use. This is acceptable for read APIs provided authentication, authorization, and resource limits are enforced.

Still, make explicit decisions on:

- **Replay:** allow cursor reuse or require one-time use? One-time requires server-side consumed state; HMAC alone cannot enforce it.
- **Expiration:** shorter than the window during which query/schema compatibility is guaranteed; never default to "infinite".
- **Key rotation:** sign new tokens with the active key ID, retain older verification keys until existing tokens expire, then retire them.
- **Immediate revocation:** if you must invalidate all tokens for a session/user before expiry, add a server-side check like a revocation epoch or session lookup beyond standard authorization.
- **Multiple instances:** all instances must verify the same tokens identically; distribute keyrings consistently and manage clock skew.
- **Rate limiting:** cap pages/second, concurrent requests, and buckets scanned, even for validly signed tokens.

Never rely on the unpredictability of paging state as a security control. A cursor is a **query-continuation capability**, not a replacement for access tokens or data permissions.

## 11. Can mutating data between pages cause duplicates or gaps?

Yes. Consider events ordered by `occurred_at DESC, event_id DESC`:

~~~text
Page 1 (at T1): E9 E8 E7 E6
                         ^ continuation position

Between T1 and T2:
  - A new event E10 is inserted;
  - E7 is deleted or hits TTL;
  - A late event arrives sorted before/after the cursor.

Page 2 (at T2): reads against the mutated data
~~~

Paging state **does not lock rows, create a multi-request transactional snapshot**, or block writes, deletes, and TTLs. Depending on mutations, a client can observe duplicated items or miss newly arriving items during traversal.

Mitigations:

1. **Unique, stable sort keys:** use `(occurred_at, event_id)` instead of a timestamp alone that can collide.
2. **Upper time bound:** on page 1, capture an `upperBound`/as-of timestamp and filter events at or below it (when CQL, clustering, and business rules allow).
3. **Client/service idempotency:** deduplicate by `eventId` if required by the UI, balancing memory and correctness.
4. **Short cursor lifetimes:** shrink the window during which data shifts.
5. **Immutable events or dedicated snapshots:** for static reports, build a dedicated snapshot/export mechanism rather than promising snapshots from Cassandra paging state.

Even with an `upperBound`, **deletes/TTLs and late writes** can affect completeness. If an API requires a strict "every row once as of a single instant" guarantee, specify stronger consistency and a dedicated architecture; ordinary cursors do not provide that guarantee.

## 12. Paginating across multiple days or partitions

`events_by_tenant_day` partitions by day. An API reading "the newest 30 days of history" touches **multiple partitions**. A driver paging state generated for:

~~~text
tenant=A, event_day=2026-11-25
~~~

cannot be reused for:

~~~text
tenant=A, event_day=2026-11-24
~~~

because the query parameters changed. The application must coordinate this in the service layer.

A simple pattern when walking days newest-to-oldest:

~~~text
Day sequence: Nov 25 -> Nov 24 -> Nov 23 -> ...

Currently reading Nov 25:
  - If Nov 25 still has paging state, continue that same day.
  - If exhausted, move to Nov 24 and start with empty state.
  - Repeat until requested row count is reached or date range ends.
~~~

The application cursor can then hold:

~~~json
{
  "v": 2,
  "queryId": "events-multi-day-v1",
  "tenantId": "550e8400-e29b-41d4-a716-446655440000",
  "fromDay": "2026-11-01",
  "toDay": "2026-11-25",
  "currentDay": "2026-11-24",
  "currentPartitionState": "base64url-or-null",
  "pageSize": 25,
  "expiresAt": 1795590900
}
~~~

This payload must still be signed/encrypted and bound to access permissions. If multiple shards run in parallel or require **global ordering merge**, the cursor must track per-source progress and buffered items—or store state server-side. That is substantially more complex than wrapping a single paging state.

**Cost limits:** cap the maximum days/partitions/shards touched, request deadlines, concurrency, page size, and total rows. Never let a valid but overly broad cursor trigger unbounded fan-out.

### Keyset pagination is an alternative, not raw paging state

If you want cursors independent of driver state bytes, you can store the last row's key:

~~~text
lastOccurredAt = 2026-11-25T08:30:00Z
lastEventId    = 550e8400-e29b-41d4-a716-446655440000
~~~

Then read rows **after** that key in exact clustering order using CQL range/tuple conditions supported by your Cassandra version. Never rewrite a key pair into a SQL-style `OR` clause without verifying CQL support. For matching timestamps, include `event_id` as a tie-breaker.

**Pros:** tokens can be smaller and easier to reason about, especially across buckets. **Limits:** requires stable sort keys, valid CQL predicates, explicit partition transitions, and handling late arrivals. Tokens must still be signed/encrypted and authorization-checked just like paging-state cursors.

## 13. Spring Data Repository, CassandraTemplate, and projections

In Spring Data Cassandra, you have several access layers:

| Need | Tool |
| --- | --- |
| Simple key-based CRUD and queries | `CassandraRepository` |
| Column selection / predicates with entity mapping | `CassandraTemplate`, `@Query`, or projections |
| Reactive pipelines | `ReactiveCassandraRepository`, `ReactiveCassandraTemplate` |
| Fine-grained driver paging state control for APIs | `CqlSession` with prepared/bound statements and driver paging APIs |

Example repository selecting explicit columns:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT tenant_id, event_day, occurred_at, event_id,
               event_type, status
        FROM events_by_tenant_day
        WHERE tenant_id = ?0 AND event_day = ?1
        """)
    List<EventRow> findSummaries(
        UUID tenantId, LocalDate eventDay
    );
}
~~~

This snippet illustrates **CQL-level projection**, not a production pagination strategy for large partitions: returning `List` can materialize huge row counts. When using interface/DTO projections, choose return types and mappings compatible with your Spring Data version; selecting partial columns while mapping to a full entity can leave fields unpopulated.

**Page/Slice/Pageable do not mean SQL offsets:** some Spring Data APIs support paging or slicing via driver paging state depending on version, yet never assume `PageRequest.of(1000, 25)` jumps straight to page 1000 without scanning earlier pages. If a public API needs opaque tokens, check how the framework exposes and restores state; sometimes integrating with the Java Driver directly is simpler.

Whether using `@Query`, `CassandraTemplate`, or the driver, `WHERE` predicates must still satisfy partition/clustering keys. Projections and cursors **cannot fix** cluster-wide scans or hot partitions.

## 14. Common security and operational mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Returning `Base64URL(raw paging state)` | Lacks integrity protection and API scope binding | Wrap metadata and sign or authenticated-encrypt |
| Trusting `tenantId` in cursor while skipping auth | Cross-tenant data exposure | Re-authenticate and re-authorize on every request |
| Signing only `pagingState`, omitting filter/limit | Conditions can be altered undetected | Sign every parameter affecting the query |
| Using HMAC and assuming contents are hidden | Base64URL payload remains readable | Use AES-GCM when confidentiality is required |
| No cap on token size | Memory/CPU DoS from huge inputs | Reject oversized tokens before decoding/parsing |
| Cursors without expiration | Long-lived tokens complicate revocation/migrations | Enforce TTL and key rotation |
| Logging full cursors | Leaks query metadata or internal state | Redact tokens; log request IDs and metrics |
| Reusing raw state across partitions | Errors, wrong results, or driver rejection | Bind query/parameters and reset state on partition change |
| Fetching full `List` and slicing 25 rows | Wastes network and heap; no real server paging | Fetch one driver page and emit a cursor |
| Promising an "immutable snapshot" | Writes, deletes, and TTLs alter pages | Document eventual/live semantics clearly |
| Treating `LIMIT` and page size as identical | Pages stop unexpectedly after total `LIMIT` | Design `LIMIT` and fetch size separately |
| Querying multiple days with one raw state | Single state cannot represent merged partitions | Build an app-level cursor tracking each bucket/shard |

### Implementation checklist

- [ ] Schema has partition key, clustering key, and ordering tailored to the API.
- [ ] List query selects only needed columns; large payloads stay on detail endpoints.
- [ ] Prepared CQL and bound parameters remain stable across continuations.
- [ ] Server bounds page size, buckets/partitions, concurrency, and processing time.
- [ ] Cursor includes query/version, identity/tenant scope, filter fingerprint, paging state, and expiry.
- [ ] Integrity protected with HMAC or AES-GCM; confidentiality added if needed.
- [ ] Every request authenticates and re-checks authorization.
- [ ] Explicit policies exist for key rotation, revocation, replay, and log redaction.
- [ ] Tests cover tampered tokens, expired tokens, tenant/filter changes, and mutating data during paging.
- [ ] Multi-day/shard queries use application-level cursors and fan-out caps.

## 15. End-to-end cursor API testing

Execute these scenarios in a test environment running real Cassandra and your exact Spring Data/Java Driver versions:

1. **First page:** insert more than 25 events for the same tenant/day; call `limit=25`. Verify row count, ordering, and `nextCursor`.
2. **Next page:** call the API with the returned cursor; verify zero duplicate items on **static data** and exact continuation.
3. **Final page:** iterate to the end; `hasMore=false` and `nextCursor=null`.
4. **Tampered cursor:** flip a single character in the payload, key ID, or signature; server must reject before querying Cassandra.
5. **Switched principal/tenant:** replay A's cursor in B's session; must be rejected even with a valid signature.
6. **Changed filter, projection, or limit:** request must be rejected or forced to restart from page 1 per contract.
7. **Expired token:** send a token past `expiresAt`; server returns a structured error without passing stale raw paging state.
8. **Oversized/non-Base64 token:** server rejects quickly without CPU spikes or unhandled infra failures.
9. **Mutations between pages:** test inserts, deletes, and TTLs; confirm behavior matches documented API semantics without assuming snapshots.
10. **Schema/version change:** replay a cursor from an older query version; verify compatibility handling or reload-from-start error.
11. **Multiple days:** seed data across a UTC day boundary; verify cursor transitions cleanly to the next partition without reusing paging state.
12. **High load:** measure p95/p99, requests/replica, error rates, and token size; bound concurrent cursor requests.

Operational metrics to monitor **without logging raw tokens**:

| Metric | Meaning |
| --- | --- |
| `cursor_valid_total` / `cursor_invalid_total` | Input quality and potential abuse signals |
| `cursor_expired_total` | Whether token lifetimes match user behavior |
| `cursor_page_latency_ms` | Query latency per page |
| `cursor_page_rows` | Actual rows returned |
| `cursor_token_bytes` | Cursor byte size and risk of exceeding URL limits |
| `cursor_partition_fanout` | Number of partitions/shards read per request |

## 16. Self-check questions

**Question 1.** Why shouldn't you expose raw Base64URL-encoded paging state directly as a public cursor?

**Answer:** Base64URL neither prevents tampering nor binds the token to a user, tenant, or filter. You must wrap metadata, sign or authenticated-encrypt it, and check authorization on every request.

**Question 2.** If a client takes Tenant A's cursor and sends it for Tenant B, what should the server do?

**Answer:** Reject the request or require starting over; never apply A's state to B, and verify the authenticated principal's permissions.

**Question 3.** Can you reuse paging state from `event_day=2026-11-25` for a query on `event_day=2026-11-24`?

**Answer:** No. Paging state is bound to the CQL statement and parameters; switching buckets requires starting fresh state for the new bucket.

**Question 4.** Does HMAC-SHA256 hide `tenantId` and filter info from someone holding the token?

**Answer:** No. HMAC protects integrity while the Base64URL payload stays readable; to hide contents, use authenticated encryption like AES-GCM or a server-side opaque ID.

**Question 5.** Does calling `setPageSize(25)` mean the query reads at most 25 rows across its entire lifecycle?

**Answer:** No. It configures fetch/page size; the query can have subsequent pages, and it does not alter partition size.

**Question 6.** Does a cursor create an immutable snapshot between calls?

**Answer:** No. New writes, deletes, TTLs, and late arrivals can alter results. If exact snapshots are required, build a dedicated snapshot/export architecture.

**Question 7.** An API needs 30 days of history. Can it store only one raw driver paging state and swap `event_day` when a day finishes?

**Answer:** No. An application-level cursor must track the current day, that partition's state, and the date range; moving to another partition starts fresh state. With concurrent sources, it must also track merging and per-source state.

---

**Takeaway:** A solid cursor API on **Spring Data Cassandra** starts with **partition-keyed tables and queries**, narrow projections, per-page driver reads, and paging state applied **strictly to the same CQL and parameters**. Public cursors must be **signed or authenticated-encrypted**, bound to subject/tenant, filters, projection, page size, and expiry, with authorization enforced on every call. Cursors advance queries efficiently—they are **not snapshots, not access tokens, and not a substitute for sound distributed data modeling**.
