# Testing Pagination Under Mutating Data and Caching Across Different Permissions

An orders listing API works fine in a simple test: calling **GET /v1/orders?limit=20** returns 20 orders and a cursor to fetch the next page. Yet if a new order is created, an order is deleted, or an order's status changes **between two calls**, the client may **read duplicates, skip items, or observe an unexplained ordering**. At the same time, a CDN or application cache can speed up GET requests while accidentally returning **tenant A's list to tenant B**, or serving stale data after a user's access permissions have been revoked.

These are two classes of bugs that are difficult to catch through schema validation or checking **200 OK** status alone. The API still returns valid JSON; the defect lies in **observable behavior across multiple requests**, **consistency**, and **authorization boundaries**.

In the **Contract Testing and Design Quality Evaluation** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson approaches APIs as **communication contracts between systems**: from request–response, HTTP, queries, metadata, and error codes to security, reliability, and performance. The goal is to design test suites that prove pagination behaves according to the published consistency level while caching reuses responses only when **the new request is authorized to receive the exact same representation**.

## 1. Two Layers of Correctness to Verify

For a list endpoint, there are two separate questions:

1. **Pagination:** Across multiple requests, which items appear, in what order, and are any records skipped or duplicated?
2. **Caching and permissions:** If a response is reused, is the current caller permitted to receive **every record and field** in that response, even after permissions change?

### 1.1. Goal Distinction Table

| Goal | What Can Be Guaranteed | Verification Method |
| --- | --- | --- |
| **Deterministic ordering** | Items are ordered by the declared keys, with a tie-breaker | Test multiple items sharing the same sort value |
| **No duplicates within a traversal** | An ID never appears on two pages, per the declared consistency level | Collect IDs across all pages and check counts |
| **No missing snapshot items** | Every record in the starting snapshot is returned once | Compare against the reference snapshot dataset |
| **Behavior under live data mutations** | New records appear or stay hidden per policy | Insert/update/delete between page 1 and page 2 |
| **Tenant isolation** | Tenant A never sees tenant B's data | Call the same URI from two credentials/tenants |
| **User/role-level authorization** | Records/fields outside granted scope are excluded | Test actors in the same tenant with different roles |
| **Permission revocation** | Updated permissions take effect within declared bounds/behavior | Prime cache, revoke access, read again |
| **Cache freshness** | Stale entries are served only within declared bounds without breaking invariants | Write new data; test TTL/revalidation/invalidation |

**Not every API commits to traversing a fixed snapshot.** If an endpoint provides **live pagination**, insertions/deletions between pages can legitimately produce certain differences. Before writing an assertion that "every record must appear exactly once", determine **what the contract actually promises**.

### 1.2. Single-Request Testing Is Insufficient

~~~text
Single-request test:
GET /orders?limit=2 -> 200, data.length <= 2  [PASS]

Multi-request behavioral test:
GET page 1
INSERT / UPDATE / DELETE in the data source
GET page 2 using the cursor or offset from page 1
Inspect ordering, duplicate/skipped IDs, permissions, and metadata
~~~

Only the second case tests the impact of **data changing over time**. Likewise, testing caching requires at least two requests carrying **different authorization contexts** with an earlier response already stored in the cache.

## 2. API Definition and Test Data for This Lesson

Suppose the Order API exposes:

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=<opaque-cursor> HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative conventions:

- Orders are identified by **id**; the server derives tenant and permissions from trusted authentication context.
- The list filters by **status** and sorts by **created_at DESC, id DESC**.
- Default **limit** is 25, max is 100; the response contains **data**, **next_cursor**, and **has_more**.
- Callers only see orders they are **authorized to read**. Within the same tenant, standard users may see only their department's orders, while admins see all.
- A cursor is valid only with the **same scope, filters, sort order, and lifetime policy** published by the server.
- Specific **live/snapshot consistency** expectations are stated explicitly per test scenario rather than assuming every GET shares a snapshot.

### 2.1. Fixed Test Fixture

| ID | created_at UTC | status | Tenant | Department | In Initial Dataset? |
| --- | --- | --- | --- | --- | --- |
| **ord_104** | 2026-11-27T08:04:00Z | confirmed | org_sun | sales | Yes |
| **ord_103** | 2026-11-27T08:03:00Z | confirmed | org_sun | finance | Yes |
| **ord_102** | 2026-11-27T08:02:00Z | confirmed | org_sun | sales | Yes |
| **ord_101** | 2026-11-27T08:01:00Z | confirmed | org_sun | finance | Yes |
| **ord_201** | 2026-11-27T08:05:00Z | confirmed | org_moon | sales | Yes |

For an **org_sun** admin, page 1 sorted newest-first is **ord_104, ord_103**; the next page is **ord_102, ord_101**. For an **org_moon** admin, the same path/query must return only **ord_201**. For an org_sun user restricted to the sales department, the initial set is **ord_104, ord_102**.

**This is synthetic test data**, not a real dataset. All tokens, IDs, timestamps, permissions, and URLs in this lesson are purely instructional.

### 2.2. First-Page Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "data": [
    {"id": "ord_104", "created_at": "2026-11-27T08:04:00Z", "status": "confirmed"},
    {"id": "ord_103", "created_at": "2026-11-27T08:03:00Z", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "has_more": true,
    "next_cursor": "opaque-next-cursor"
  }
}
~~~

**next_cursor** is an opaque server-issued token; the client must pass it back verbatim without incrementing it, decoding and modifying it, or attaching it to a different filter. **has_more** and **next_cursor** can serve as loop termination controls per contract; do not infer that **data.length less than limit** always means the last page.

### 2.3. Test Preconditions Must Be Explicit

Before each test, record:

1. **Actor/tenant/permissions** in use, including key roles or scopes.
2. **Initial data state** and database/replica sync point.
3. **Pagination style**: offset, keyset/cursor, snapshot, or live.
4. **Sort order** and tie-breaker.
5. **Interleaved mutations**: insert/update/delete/permission revocation and exact timing.
6. **Observation point**: origin, cache, search index, or read replica.
7. **Expected outcome** tied to a concrete contract, not a vague assumption that "data must be right".

## 3. Offset Pagination Can Duplicate and Skip Records Under Shifts

Offset pagination commonly uses:

~~~http
GET /v1/orders?status=confirmed&limit=2&offset=0 HTTP/1.1
~~~

and:

~~~http
GET /v1/orders?status=confirmed&limit=2&offset=2 HTTP/1.1
~~~

In the initial state, the output is:

~~~text
Order: [ord_104, ord_103, ord_102, ord_101]
Page 1, offset=0: [ord_104, ord_103]
Page 2, offset=2: [ord_102, ord_101]
~~~

### 3.1. Inserting a New Record Before the Next Page: Duplication

Between two GETs, a new order **ord_105** is created with a newer created_at:

~~~text
T0: Page 1 -> [ord_104, ord_103]
T1: INSERT ord_105 (newest)
    List is now: [ord_105, ord_104, ord_103, ord_102, ord_101]
T2: Page 2, offset=2 -> [ord_103, ord_102]
~~~

**ord_103 is duplicated** because offset counts against the **current positions** in the list rather than anchoring to the previous page's boundary. The client receives duplicate data even though every individual response is valid JSON with status 200 and matching limit.

### 3.2. Deleting a Record Before the Next Page: Skipping

If **ord_104** leaves the result set between two GETs:

~~~text
T0: Page 1 -> [ord_104, ord_103]
T1: DELETE ord_104
    List is now: [ord_103, ord_102, ord_101]
T2: Page 2, offset=2 -> [ord_101]
~~~

**ord_102 is skipped** in the traversal. The same effect occurs when an order transitions to **status=cancelled**, leaving the filter even without a physical delete.

### 3.3. Symptoms and Contract Implications

**Offset alone does not guarantee zero duplicates or zero skips** when the dataset mutates between requests. An API may still choose offset for rarely modified tables, shallow pages, or UIs not requiring snapshots, provided it documents the limitation and avoids false promises.

A good test does not stop at asserting "offset has a bug": it documents **which shifts are acceptable**, whether clients can deduplicate by ID, and whether skips would corrupt a synchronization pipeline. For financial reconciliation, skipping an order may be unacceptable; in that case, use snapshots, stronger cursor semantics, or a proper change feed.

## 4. Keyset/Cursor Pagination Reduces One Class of Bugs Without Solving All Mutations

**Keyset pagination** fetches the next page by comparing against the sort key of the last received item rather than skipping a position count like offset.

With ordering:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

and a cursor representing **(created_at='2026-11-27T08:03:00Z', id='ord_103')**, the remainder is queried via:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND status = 'confirmed'
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

This example assumes **created_at** and **id** compare consistently across reads. Setting **LIMIT = limit + 1** detects whether another page exists while returning at most **limit** items per contract and building next_cursor from the last **returned** item. The query must also apply record-level permissions where applicable, not merely filter by tenant.

### 4.1. Inserting a New Record Before the Cursor

~~~text
T0: Page 1 -> [ord_104, ord_103]
    cursor -> (08:03, ord_103)
T1: INSERT ord_105 with created_at = 08:05
T2: Page 2 via keyset -> [ord_102, ord_101]
~~~

**ord_103 does not duplicate** because page 2 reads only records whose sort key is **strictly lower than the boundary cursor**. **ord_105 does not appear** in this pass since it sits ahead of the cursor; that may be valid **keyset live pagination** behavior, meaning clients syncing new records need a follow-up strategy to catch recent changes.

### 4.2. A Stable Tie-Breaker Is Mandatory

If multiple orders share the same created_at and the query only says:

~~~sql
ORDER BY created_at DESC
~~~

then ordering among records with equal timestamps is **not fully deterministic**. A timestamp-only cursor can skip records sharing that boundary timestamp.

A solid keyset typically uses **(created_at, id)** with a unique, deterministically ordered ID, or a strictly ordered sequence key. Comparison keys must also align with data types and collation. Handle **NULLs in sort keys** explicitly per published rules; never apply comparisons like the above to nullable columns without defining NULL ordering.

### 4.3. When Sort Keys or Filters Mutate

Keyset does not automatically create a snapshot. Suppose ord_101 sits after the cursor, then an update to **created_at** moves it ahead of the cursor; it may be **skipped**. Conversely, if an already-read item moves behind the cursor, it may **appear again**. This risk rises when sorting by **updated_at**, **priority**, **status**, or **score**.

Distinguish clearly:

- **Keyset with immutable sort keys:** much stabler than offset under head insertions/deletions.
- **Keyset with mutable sort keys:** still vulnerable to duplicates/skips when keys move.
- **Snapshot-backed keyset:** can commit to a fixed dataset if the backend supports strong enough snapshot/read consistency throughout the cursor's lifetime.

**Keyset improves on offset in specific ways; it does not equal snapshot isolation.** Test suites should demonstrate this using mutations that alter sort values.

## 5. Snapshot Pagination and Conditional Guarantees

When business requirements demand traversing a dataset **at a fixed point in time**, an API may offer **snapshot pagination**. The idea: page 1 establishes a timestamp or snapshot ID; subsequent pages read **the same logical dataset** rather than a continuously shifting list.

~~~http
GET /v1/orders?status=confirmed&limit=2&consistency=snapshot HTTP/1.1
Authorization: Bearer <access-token>
~~~

Illustrative response:

~~~json
{
  "data": [
    {"id": "ord_104", "status": "confirmed"},
    {"id": "ord_103", "status": "confirmed"}
  ],
  "meta": {
    "snapshot_id": "snap_900",
    "as_of": "2026-11-27T08:04:30Z",
    "has_more": true,
    "next_cursor": "opaque-snapshot-cursor"
  }
}
~~~

**snapshot_id**, **consistency=snapshot**, and the fields above are illustrative contracts. Real APIs may embed the snapshot ID inside the cursor, launch an export job, or use a change-feed checkpoint. Simply attaching an **as_of** timestamp to a response does not magically give a database historical snapshot reads.

### 5.1. What Makes a Snapshot Verifiable?

Suppose at T0, the authorized set is:

~~~text
S0 = {ord_104, ord_103, ord_102, ord_101}
~~~

After page 1, someone inserts ord_105, deletes ord_102, and updates ord_101's status. If the API **truly commits to snapshot S0**, later pages must reflect the **snapshot state of records in S0** despite live mutations, subject only to declared permission exceptions.

This can be backed by retained MVCC snapshots, versioned/historical data, materialized result sets, or an export snapshot. **A per-request DB transaction does not create a snapshot across multiple HTTP requests**; nor should DB transactions stay open indefinitely without evaluating resource cost.

### 5.2. Data Snapshots Are Not Permission to Ignore Current Access Rights

If a user could read ord_103 at T0 and access is revoked at T1, the API must reconcile two duties:

- **Data consistency:** preserve snapshot membership and order per contract.
- **Security and revocation:** never return data the caller is no longer permitted to view under current policy.

A safe design preserves the snapshot for **data and ordering** while **enforcing current permissions on every page request**. If permission changes compromise snapshot integrity, the API may require **restarting traversal**, return an explicit error, or filter out revoked items per contract. At that point it can no longer unconditionally promise "every snapshot ID will be returned".

Never interpret a snapshot as "read rights frozen forever at T0" when business policy demands prompt revocation.

### 5.3. What Else Must Snapshot Contracts Declare?

| Question | Example Contract Decision |
| --- | --- |
| When is the snapshot established? | When the first page succeeds |
| Does the snapshot preserve old field values? | Yes, or only membership/ordering if explicitly documented |
| How long before it expires? | E.g., 15 minutes (no universal value assumed) |
| Is the cursor bound to query/filters? | Yes, cannot be reused with different filters |
| Is it bound to tenant/actor? | Yes; re-verify permissions on every request |
| What if underlying data is deleted/hidden? | Snapshot and permission precedence is defined |
| What happens on snapshot expiry? | Structured error and restart guidance |
| Does it scale to huge datasets? | May require async export rather than HTTP pagination |

### 5.4. Choosing a Strategy by Use Case

| Need | Often Suitable Strategy | What to Verify |
| --- | --- | --- |
| UI browsing a few pages of live data | Keyset/live pagination | New items may not appear in the current pass |
| Dashboard not requiring strict completeness | Offset or keyset per policy | Understand duplicate/skip risks and deduplication capability |
| Point-in-time consistent report export | Snapshot/export job | Consistency of data and permissions over job lifetime |
| Syncing every change to another system | Change feed with checkpoint/sequence | Ordering, retention, at-least-once, delete events, gap recovery |
| Full-text search results | Search cursor or point-in-time if supported | Index lag, shifting scores, point-in-time lifecycle |

**A cursor alone never guarantees exactly-once traversal.** You must verify the backing store, sort keys, permissions, freshness, and snapshot retention mechanism.

## 6. Testing Cursor Contracts: Beyond Page Content to State and Permissions

A cursor is **server-generated state for resuming a query**. It typically binds to filters, sort keys, and potentially a snapshot or partition. Whether encoded or signed, **clients must treat cursors as opaque**.

### 6.1. Invariants to Test

| Invariant | Test Action |
| --- | --- |
| **Cannot change filter mid-traversal** | Pass a status=confirmed cursor with status=cancelled |
| **Cannot change sort** | Take a sort=created_at cursor and pass sort=amount |
| **Cannot cross tenants** | Obtain cursor from org_sun, send with org_moon credentials |
| **Cannot silently retain old privileges** | Reduce role/scope between pages |
| **Reject tampered cursors** | Flip bytes inside the cursor and resend |
| **Controlled expiration** | Use cursor after retention/snapshot TTL |
| **Stable boundary tie-breaking** | Two records sharing the same timestamp |
| **Bounded traversal/no loops** | Send small limit and iterate to end without infinite looping |

Appropriate errors may be **400 Bad Request**, **403 Forbidden**, or **410 Gone** depending on scenario and policy. For instance, an expired cursor may return **410** if the snapshot ended its lifecycle, or a 400 with code **CURSOR_EXPIRED**. **There is no single mandatory HTTP status for every invalid cursor**; what matters is publishing clear error codes and recovery steps.

### 6.2. Example: Cursor Used with Mismatched Filter

~~~http
GET /v1/orders?status=cancelled&limit=2&cursor=cursor-for-confirmed HTTP/1.1
Authorization: Bearer <access-token>
~~~

Illustrative response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cursor-context-mismatch",
  "title": "Cursor context mismatch",
  "status": 400,
  "code": "CURSOR_CONTEXT_MISMATCH",
  "detail": "Cursor does not match the requested query parameters."
}
~~~

Clients should start a fresh traversal under the **updated filter** rather than mutating old cursor strings. Even if a cursor carries readable sort/filter metadata, the server must still **verify integrity and context binding** instead of trusting client-sent values.

### 6.3. A Cursor Is Not a Bearer Token for Data Access

Cursors may be copied from logs or shared links. If the server treats possessing a cursor as sufficient authorization to read orders, unauthorized parties can access data. Every request must validate:

1. The current caller is **authenticated** and within a valid scope.
2. **Tenant and read permissions** cover the returned resources.
3. The cursor is untampered and unexpired.
4. The cursor matches contract filter/sort/page-size constraints.
5. Permission changes since cursor issuance are enforced per policy.

**An HMAC signature verifies cursor integrity, not caller authorization.** Furthermore, base64 encoding is **not confidentiality encryption**; if a cursor embeds sensitive IDs or internal predicates, keep tokens opaque or encrypted and redact them from logs.

## 7. Mutation Matrix to Inject Between Pages

Testing pagination solely on static fixtures misses concurrency bugs. Using the same fixture, deliberately mutate data **after page 1 is returned and before page 2 is fetched**.

| Inter-Page Mutation | Offset Live | Keyset Live (Immutable Key) | True Snapshot | What to Assert |
| --- | --- | --- | --- | --- |
| Insert item at head of list | Can duplicate items | Preserves cursor boundary; new head item stays unseen | S0 unchanged | Any duplicates or lost IDs? |
| Delete item before boundary | Can skip items | Usually leaves post-cursor slice intact | S0 state visible if still permitted | How do permissions/physical deletes interact? |
| Delete unread item | Item disappears | Item omitted | Preserves S0 if historical read supported | Does API promise snapshot or live? |
| Item changes **status** out of filter | Offset shifts | Excluded on subsequent read | Snapshot keeps initial membership if promised | Never leaks post-change status inconsistently with contract |
| Item changes **status** into filter | Can enter result set | Appears if after cursor | Not added to S0 | When is membership evaluated? |
| Item changes **sort key** | Can duplicate/skip | Can still duplicate/skip | Order in S0 stays stable under strong contract | Is the sort key truly immutable? |
| Two items share timestamp | Nondeterministic order without tie-breaker | Timestamp-only cursor can skip | Snapshot still needs deterministic order | Is ID used as tie-breaker? |
| Paginating across different read replicas | Observed set can shift | Old/new item drift across lag | Snapshot/source must remain consistent | Do reads hit consistent state? |
| Permission revoked between pages | Never leak restricted data | Never leak restricted data | Current permissions can override snapshot | No unauthorized record exposed |
| Schema/enum rollout mid-crawl | Parser can break | Parser can break | Independent of cursor mechanics | Do all instances enforce the same contract? |

This matrix shows **potential failure modes** and strategy traits; never treat "usually not" as an absolute guarantee. Systems with search indexes, secondary sorts, replicas, or custom ACL policies can exhibit additional failure modes.

### 7.1. Testing Soft Deletes

A soft delete might simply set **deleted_at**, yet default queries exclude deleted rows. From pagination's perspective, that is a **membership change** equivalent to a real delete. Test:

~~~text
Page 1: ord_104, ord_103
Soft-delete ord_104
Page 2 offset=2: is ord_102 skipped?
Page 2 keyset: is the post-cursor slice handled cleanly?
Snapshot: is ord_104 from page 1 handled cleanly alongside remaining S0 items?
~~~

If business rules forbid returning newly deleted or revoked items, policy precedence can override snapshot continuity; document that precedence clearly.

### 7.2. Testing Mutable Sort Fields

With **sort=updated_at DESC**, any update pushes an item back to the top. Suppose an item on page 3 is updated while the client fetches page 2; it moves ahead of the cursor and is **never seen in the active pass**. When an integration uses lists for synchronization, add:

- **Change feed/checkpoint** ordered by an update sequence; or
- **Snapshot export** anchored to a fixed point; or
- **Overlapping reads + dedup + reconciliation** if weaker semantics are acceptable.

**Deduplication prevents duplicates; it never recovers skipped items.** Test both directions.

### 7.3. Testing Equal Timestamps Across Multiple Nodes

Two POST requests can create orders in the same millisecond. Paginating by **created_at** without a unique tie-breaker drops records across page boundaries. Seed multiple IDs with identical created_at values, vary physical insertion order, and verify **deterministic ordering** per the sort contract. Never depend on implicit database storage order.

## 8. Designing a Controllable Test Harness for Mutations

Do not write tests that "sleep 500 ms and hope another writer updated a row". Time-based guesses make tests **flaky** and obscure logic bugs behind CI load spikes.

### 8.1. Deterministic Before–After Synchronization Barriers

~~~mermaid
sequenceDiagram
    participant T as Test Runner
    participant A as Order API
    participant D as Database
    T->>D: Seed initial fixture
    T->>A: GET page 1
    A-->>T: data + next_cursor
    Note over T: Barrier: page 1 received
    T->>D: Controlled INSERT/UPDATE/DELETE
    D-->>T: Commit and read-back verified
    T->>A: GET page 2 with prior cursor
    A-->>T: data + metadata
    T->>T: Verify IDs, ordering, permissions, contract
~~~

A reliable test harness usually provides:

1. **Isolated seed data:** each test owns an isolated tenant/namespace or test DB to avoid cross-test interference.
2. **Exact mutation point:** mutate only after capturing page 1's cursor.
3. **Commit verification:** verify the write committed at the authoritative store instead of guessing with sleeps.
4. **Controlled clock:** use a fake clock or time-travel hook when testing TTLs/cursor expiration.
5. **Cache/index control:** explicitly distinguish cold/warm caches without stale leakage from prior tests.
6. **Contract-aligned expectations:** assert the exact snapshot set if promised, or weaker invariants for live mode.
7. **Safe cleanup:** clean test data by isolated namespace; never run broad deletes against shared/production environments.

When pages read from a lagging replica, confirming a write on the primary **does not prove the replica sees it yet**. Separate replica-lag tests from keyset algorithm tests by pinning reads appropriately.

### 8.2. TypeScript Example for Testing Traversal Under Mutation

The code below is **illustrative assertion logic** for an environment with authorized test helpers. It is not a standalone library and **must not** run against real data.

~~~typescript
type Page = {
  data: Array<{ id: string; created_at: string }>;
  meta: { has_more: boolean; next_cursor: string | null };
};

type Scenario = {
  // Call the sandbox API as the designated actor.
  getPage(cursor: string | null): Promise<Page>;
  // Mutation executed after page 1, committed and verified.
  mutateAfterFirstPage(): Promise<void>;
};

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

async function collectAcrossMutation(
  scenario: Scenario
): Promise<string[]> {
  const seen = new Set<string>();
  const ids: string[] = [];
  const usedCursors = new Set<string>();
  let cursor: string | null = null;

  for (let pageNumber = 0; pageNumber < 20; pageNumber++) {
    const page = await scenario.getPage(cursor);

    for (const item of page.data) {
      assert(!seen.has(item.id), "DUPLICATE_ID_" + item.id);
      seen.add(item.id);
      ids.push(item.id);
    }

    if (pageNumber === 0) {
      await scenario.mutateAfterFirstPage();
    }

    if (!page.meta.has_more) {
      assert(page.meta.next_cursor === null,
        "FINAL_PAGE_CURSOR_CONTRACT_MISMATCH");
      return ids;
    }

    const next = page.meta.next_cursor;
    assert(next !== null, "MISSING_NEXT_CURSOR");
    assert(!usedCursors.has(next), "CURSOR_LOOP");
    usedCursors.add(next);
    cursor = next;
  }
  throw new Error("PAGE_COUNT_GUARD_EXCEEDED");
}
~~~

This snippet assumes **the contract promises zero duplicate IDs in a single traversal**. For live pagination APIs without that promise, adjust the duplicate check accordingly; even then, it helps expose deviations from stronger contracts. The 20-page limit is a **test safety guard**, not an API default.

For snapshots, add:

~~~typescript
// expectedSnapshotIds comes from the fixture or reference snapshot at T0.
const actual = await collectAcrossMutation(scenario);
assert(actual.length === expectedSnapshotIds.length,
  "SNAPSHOT_SIZE_MISMATCH");
assert(actual.every((id, i) => id === expectedSnapshotIds[i]),
  "SNAPSHOT_CONTENT_OR_ORDER_MISMATCH");
~~~

For live keyset pagination using immutable sort keys, compare against items expected after the cursor at query time. Never compare against the entire database **after** inserting ord_105 unless the contract promises head insertions appear mid-traversal.

### 8.3. Testing Metadata and Stop Conditions

Tests should verify:

- **limit=1**, **limit=max**, **limit=0**, exceeding max, and clamped limits.
- Empty intermediate pages with **has_more** behaving per engine contract, if permitted.
- **next_cursor = null** at completion per contract.
- No repeating cursors causing infinite loops.
- Never returning more items than the published limit.
- **Deterministic sort order** with zero out-of-filter or unauthorized records.
- Expired cursor errors returning a stable application error code and restart guidance.
- If **total_count** is exposed, verify whether it is exact-per-snapshot or approximate/live; never assert it matches traversed item count unless promised.

### 8.4. Assert Invariants, Not Only Rigid JSON Snapshots

Golden JSON snapshot comparisons validate fields, yet tests also need logical invariants:

~~~text
Every returned ID belongs to authorized tenant.
Every returned ID matches the declared filter at the correct snapshot.
IDs are ordered by created_at DESC, id DESC.
Every next_cursor belongs to the current query scope.
For snapshot mode: concatenated pages equal S0 in the declared order.
For live mode: only guarantees explicitly declared by provider apply.
~~~

Specifically, if tests only use distinct created_at values, they miss missing **tie-breakers**. Single-tenant fixtures miss omitted **tenant_id** SQL filters.

## 9. Testing Pagination When Access Rights Change

An API might issue a cursor while the caller is an admin, after which the caller's role is downgraded. If the server trusts claims baked into the cursor or cache, the caller can keep traversing records they are no longer authorized to see.

### 9.1. Permission Change Between Page 1 and Page 2

~~~text
T0: user_A holds orders:read_all in org_sun.
T1: GET page 1 -> [ord_104, ord_103], receives cursor C.
T2: Admin revokes read_all; user_A retains only orders:read_sales.
T3: GET page 2 with C.
~~~

Security expectation: **never return finance order ord_101** to user_A at T3 once updated permissions take effect. The API may:

- Reject cursor C due to scope change and require restarting traversal.
- Continue while enforcing current permissions, returning only permitted records.
- Apply another documented mechanism, provided no unauthorized data leaks.

An API cannot simultaneously promise "page 2 always returns the complete original snapshot" and "revocation is immediate" in every case without stating **precedence or exceptions**. Documentation must tell clients what to do when this happens.

### 9.2. Different Scopes Within the Same Tenant

Testing only org_sun versus org_moon is insufficient. Inside org_sun:

~~~text
admin_sun   -> sees sales and finance
sales_sun   -> sees sales only
finance_sun -> sees finance only
~~~

Call the **same path, filter, and pagination policy** as all three actors, checking exact allowed sets. Because **department_id** lives in authorization context rather than the URI, both caching and query execution must isolate these scopes accurately.

### 9.3. Auth Failures Must Not Leak Cursors or Totals

When an unauthenticated caller gets **401**, or an unauthorized caller gets **403/404** per policy, never return **next_cursor**, **total_count**, **last_order_id**, or filtered metadata belonging to another tenant. A proper HTTP status paired with sensitive body metadata is still a security failure.

### 9.4. Do Not Equate Rotating Tokens with Applying Permission Changes

An access token may carry old claims until expiration, or the server may evaluate live permissions per request. Revocation tests must follow the **documented policy enforcement boundary**:

- If revocation takes effect on the very next request, test immediately after policy commit.
- If tokens/scopes are bounded by TTL and delay is permitted by policy, test both before and after expiry/refresh boundaries.
- Never observe differing output between two distinct tokens and assume caching works properly when the server has not yet enforced the new permission.

**Cache correctness and authorization correctness are tested together**, while also testing the origin directly to pinpoint which layer failed.

## 10. Caching Is Conditional Response Reuse, Not Merely Acceleration

A cache stores a response from a previous request to reuse for a subsequent request. HTTP caching defines rules for **methods**, **target URIs**, **Vary**, **freshness**, **Cache-Control**, and more; CDNs, reverse proxies, and application caches often add rules of their own.

A cache hit is valid only when:

1. The incoming request **matches the cache key and representation selectors** of the stored entry.
2. The response **is permitted to be stored and reused** within that cache scope.
3. The response remains **fresh** or eligible for policy-compliant reuse/revalidation.
4. The current caller is **authorized to view all data** inside that representation.

For tenant-scoped order APIs, violating condition four causes **data leakage**, even with HTTP 200, valid JSON, and low latency.

### 10.1. Layers to Test Independently

~~~mermaid
flowchart LR
    C[Client + local cache] --> E[CDN / edge shared cache]
    E --> G[API gateway / reverse proxy]
    G --> A[Application]
    A --> K[Application cache]
    A --> D[(Database)]
~~~

| Layer | What Tests Must Observe | Common Mistake |
| --- | --- | --- |
| **Client/browser HTTP cache** | Private/no-store, logout/account switch, revalidation | Another user on a shared device sees stale private data |
| **CDN/shared HTTP cache** | Cache key, Authorization, Cookie, query, Vary, Cache-Control | org_sun response served to org_moon |
| **Gateway/reverse proxy** | Forwarded headers, verified tenant context, 401/403/404 handling | Caching before auth or trusting client-asserted headers |
| **Application cache/Redis** | Tenant/permission-scoped keys or neutral data; TTL and invalidation | Same key shared across users with different scopes |
| **Database/index/search cache** | Source freshness, tenant filters, read replica lag | Returning stale data or inconsistent snapshots |

A request may bypass the CDN yet hit application cache, or miss at the edge while hitting Redis. Tests must observe **which layer served the response** rather than guessing cache hits from latency alone.

### 10.2. Cache Keys and Policies Are Distinct Problems

Conceptual model:

~~~text
HTTP request identity: method + target URI (path and query)
Representation variant: request headers listed in Vary
Cache policy: public/private/no-store, freshness, revalidation, rules
Authorization scope: tenant, actor, permissions, and revocation state
~~~

**Vary only identifies request headers affecting representation selection**; it neither replaces authorization nor tells shared caches whether storing a response is safe. In application caches, HTTP **Vary** headers also do nothing to partition Redis keys by tenant or role.

### 10.3. Private Responses Must Not Be Shared Carelessly

Example personal orders GET:

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token-for-org-sun>
~~~

Conservative policy:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "data": [
    {"id": "ord_104", "status": "confirmed"}
  ],
  "meta": {
    "has_more": false,
    "next_cursor": null
  }
}
~~~

**no-store** instructs compliant HTTP caches not to persist request/response pairs under applicable semantics. It does not replace configuring **application caches** properly, nor managing logs, backups, browser memory, and permissions. Systems choosing **Cache-Control: private** for private caching must evaluate multi-account shared-device risk and revocation handling.

For public catalog GETs, **public, max-age=N** may fit better. Never copy cache policies from catalog endpoints onto order endpoints just because both use GET.

## 11. Cross-Tenant and Cross-Role Testing: Same URI, Different Data

Suppose an application has a buggy application cache:

~~~typescript
// WRONG: key omits tenant and authorization scope.
function orderListKey(status: string, cursor: string | null): string {
  return JSON.stringify(["orders", status, cursor]);
}
~~~

Admin **org_sun** requests:

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <token-org-sun>
~~~

The cache saves **ord_104, ord_103** under the shared key. Next, admin **org_moon** calls the exact same URI with a different token. If the handler hits cache before checking authorization, org_sun's list gets returned to org_moon.

### 11.1. Test Both Warm-Up Directions

Testing only **A then B** can miss bugs that appear under **B then A** due to asymmetric empty/non-empty responses or cache overwrites. Run both orders:

~~~text
Run 1:
  Clear/bypass relevant caches in the test environment
  org_sun -> GET list (warm)
  org_moon -> GET same URI (verify org_moon only)

Run 2:
  Clear/bypass relevant caches
  org_moon -> GET list (warm)
  org_sun -> GET same URI (verify org_sun only)
~~~

Assert **HTTP body**, **metadata**, **cursor**, **ETag**, **total_count**, and relevant headers. A test checking only that **ord_104** is absent while ignoring **count** could miss org_sun's order count leaking through metadata.

### 11.2. Test Different Roles Within One Tenant

~~~text
Admin org_sun:   [ord_104, ord_103, ord_102, ord_101]
Sales org_sun:   [ord_104, ord_102]
Finance org_sun: [ord_103, ord_101]
~~~

If the cache key includes only **tenant_id**, all three actors still collide. Common design patterns:

| Pattern | When Appropriate | Risks to Test |
| --- | --- | --- |
| **Do not cache personalized representations** | Complex or frequently changing permissions | Verify every layer genuinely bypasses caching |
| **Cache neutral tenant data, then authorize/filter post-lookup** | Safe to share raw records inside trusted service boundary | Never return raw cached entries unfiltered; filter fields and records |
| **Cache by actor/scope/policy version** | Stable permission representation and reliable invalidation | Role revocation or policy edits; stale cache must not preserve old rights |

**Never trust actor/role lists supplied directly by clients in headers or queries.** Derive tenant and actor strictly from verified authentication context and propagate them across trusted internal boundaries.

### 11.3. Test Field-Level Leakage, Not Just Record-Level Leakage

Two roles may both view **ord_104**, while only finance may read **internal_margin** or **payment_reference**. If the cache saves finance's full representation and serves it to sales, no record ID looks wrong, yet confidential fields leak.

Fixtures should include role-differentiated **canary fields**:

~~~json
{
  "id": "ord_104",
  "status": "confirmed",
  "public_note": "Deliver to warehouse",
  "internal_margin": 12500,
  "payment_reference": "pay_901"
}
~~~

This is **illustrative fixture data for explaining the test**, not a body permitted for every role. Sales tests should assert **internal_margin and payment_reference are completely absent** if specified by contract, not merely null.

### 11.4. Cross-Tenant Filters Must Never Come from Unverified Query Parameters

A request:

~~~http
GET /v1/orders?tenant_id=org_moon HTTP/1.1
Authorization: Bearer <token-org-sun>
~~~

must never grant org_moon access just because the caller passed `tenant_id` in the query string. If multi-tenant admins legitimately use a tenant parameter, verify **membership/permission** explicitly and key caches on the **authorized tenant**, not unverified input.

If the API rejects or ignores tenant parameters, enforce consistent rules across gateway and origin so neither interprets the parameter differently.

## 12. Cache-Control, Authorization, and Vary Tested with Proper Semantics

### 12.1. Shared Caches and Requests Carrying Authorization

HTTP caching enforces special rules on responses to requests containing **Authorization**. A shared cache may not reuse a response from such a request unless specific enabling conditions hold; directives such as **public** or **s-maxage** carry explicit shared-caching semantics.

This produces two opposite misconceptions:

- **"If Authorization is present, CDNs never cache."** False across all configurations/responses; verify actual edge policies.
- **"Adding Vary: Authorization makes it safe."** Also insufficient; safe reuse depends on permissions, cacheability, token lifecycles, and variant matching.

For sensitive order lists, **no-store or bypassing shared caches** is simpler and easier to prove safe. When tenant-scoped shared caching is chosen for performance, implement dedicated security controls, cross-role tests, and revocation mechanisms.

### 12.2. private, no-cache, and no-store Differ

| Directive | Primary HTTP Cache Meaning | Required Tests |
| --- | --- | --- |
| **no-store** | Must not store request/response data per applicable rules | Shared/private caches do not retain entries per policy |
| **private** | Private caches may store under other rules; shared caches must not | CDN does not serve private data; shared-device switches evaluated |
| **no-cache** | May store, but must revalidate with origin before reuse | Cached representation never served without revalidation |
| **public, max-age=N** | Storable and shareable while eligible and fresh | Restricted to shareable data with right variant selectors |
| **s-maxage=N** | Shared-cache freshness override per HTTP semantics | Does not accidentally expose private responses publicly |

**no-cache does not mean "do not store".** A security test assuming no-cache wipes sensitive payloads from devices is wrong. Likewise, no-store does not scrub copies stored elsewhere; audit logs and application caches separately.

### 12.3. Vary Controls Variant Selection by Request Header

For localized public resources:

~~~http
GET /v1/catalog?category=books HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip
~~~

Origin can return:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
~~~

Tests must send **Accept-Language: en** and alternate encodings to confirm caches do not return mismatched representations. **Vary lists request headers, not query parameters**: **page, limit, sort, status** belong to the target URI and require proper cache-key/query-string configuration.

If a CDN strips **status** from the cache key while the origin still filters by status, **Vary cannot fix that bug**. If a CDN ignores origin Vary headers or needs explicit header allowlists, test and fix the real edge configuration.

### 12.4. Vary: Cookie or Vary: Authorization Does Not Replace Authorization

**Vary: Cookie** turns every session into a distinct cache variant, fragmenting caches without fixing in-session privilege changes. **Vary: Authorization** likewise misses permission revocations occurring while an existing token/claim remains valid.

For permission-scoped lists, rely on **authorization checks, storage rules, and data partitioning**, not adding another Vary header. Test the **same session after role revocation**, not just two different tokens.

## 13. Revocation, Logout, and Membership Changes While Caches Are Warm

The subtlest bugs happen **after valid caching occurs**. Initially, the admin legitimately held access; the defect emerges only when privileges change while a previously valid representation sits in cache.

### 13.1. Controlled Revocation Scenario

~~~text
T0: admin_sun holds orders:read_all.
T1: GET /v1/orders?limit=2 returns ord_104, ord_103.
T2: Application cache or private cache is warm.
T3: An administrator revokes orders:read_all from admin_sun.
T4: Revocation policy takes effect per contract.
T5: admin_sun requests the exact same URI, with the same token if still valid.
~~~

**What to assert at T5:** the response no longer reveals finance order ord_103 if the user now holds only sales access, even with a warm cache entry. Returning **403**, **404**, or a filtered list may fit policy, provided unauthorized records never appear.

Run tests with both the **same token** and a **refreshed token** if both paths exist. If self-contained JWTs carry claims valid until expiration, align tests with the **published revocation window**. Do not test a 5-minute revocation SLO as if it were instantaneous; conversely, do not silently tolerate 5 minutes if business rules promised immediate revocation.

### 13.2. Avoid Coarse Role-String Cache Keys

For example:

~~~text
cache key = tenant + role + query
~~~

breaks when two users share the same role yet:

- One user only reads explicitly assigned orders.
- One user has **attribute-based access control** by sales region.
- One user holds delegated grants to specific records.
- One user had access revoked for a sensitive order within the same tenant.

To prove role-keyed caching safe, ensure **every user sharing a key is always authorized to see identical data**, including across policy updates. Otherwise, use **no-store**, partition by actor/policy revision with invalidation, or cache neutral records followed by **per-request authorization/filtering**.

### 13.3. Account Switching on the Same Browser or Device

Scenario:

~~~text
1. User A signs in and GETs the order list.
2. User A logs out.
3. User B signs in on the same browser.
4. User B calls the same URI.
~~~

Tests must inspect **browser cache, application state, service workers, and client-side query caches** if used. HTTP **private** does not automatically partition caches by user account within one shared browser profile; application state and caches must be cleared or partitioned cleanly on account switch. Never treat logout as merely deleting the auth token while assuming cached payloads are harmless.

For highly sensitive data, **no-store** helps at the HTTP layer, yet in-memory/UI caches still require explicit application clearing.

### 13.4. Tenant Ownership Transfer of Resources

An order may move from one tenant to another via a valid workflow, or cross-tenant sharing may be granted and revoked. Test:

- Before transfer, tenant A reads per permissions.
- After transfer and effective time, A can no longer read it.
- B reads only once recipient permissions are validly active.
- Stale caches keyed by **order ID** do not let A keep reading the resource.
- If search/index caches exist, the item disappears from A's lists within documented consistency bounds.

**Resource IDs often stay constant across ownership changes**, so order-ID-only cache keys fail if the stored representation baked in authorization at creation time.

## 14. HTTP Revalidation, 304, and Negative Caching Under Authorization

### 14.1. 304 Is Not a Bypass Around Authorization

Suppose a client read an order earlier and saved its ETag:

~~~http
GET /v1/orders/ord_103 HTTP/1.1
Authorization: Bearer <token-org-sun-admin>
If-None-Match: "order-ord_103-r7"
~~~

Once access is revoked, the server must not blindly answer **304 Not Modified** just because the representation did not change. **304 responds to conditional cache validation on a request that still requires authorization.** The origin must check permissions before deciding whether the caller may reuse that representation.

Critical defect pattern:

~~~text
GET request -> evaluate If-None-Match first
            -> return 304 when ETag matches
            -> SKIP authorization
~~~

Clients could keep reusing cached bodies without permission. Tests must verify post-revocation handling: **403/404** or policy-defined status, with zero unauthorized reuse.

**ETag validates a representation, not an authorization grant.** Even though **304** carries no body, it authorizes a client to reuse stale cached content, so never omit this test.

### 14.2. Cached 404s Can Cause False Negatives

HTTP caches can legitimately store **404 Not Found** under certain rules. Suppose:

~~~text
T0: User lacks access to ord_103.
T1: GET /v1/orders/ord_103 -> 404 to avoid disclosing existence.
T2: Proxy stores the 404 response without proper scoping.
T3: User receives access; calls the exact URI again.
T4: Proxy returns stale 404 even though origin now allows access.
~~~

This is **mis-scoped or stale negative caching**, causing functional failure without necessarily leaking bodies. Evaluate cacheability and invalidation for permission-dependent error responses. Never lump **401/403/404** into one blanket cache rule, as their HTTP caching semantics and defaults differ.

When 404 hides unauthorized resources, also verify it leaks no existence signals via **ETag, Age, Content-Length, total_count, or timing** beyond acceptable bounds.

### 14.3. Per-Client Quotas and 429 Errors

A **429 Too Many Requests** may apply only to one client or tenant. If a cache layer stores 429 under the URI key, unaffected callers receive spurious quota errors. Test:

1. Client A exhausts quota and gets 429.
2. Client B under quota requests the same URI.
3. Client B does not receive Client A's cached 429.
4. **Retry-After, RateLimit**, and quota metadata never bleed across callers.

**Never assume 429 is safe to shared-cache by path**, nor let cached errors mask rate-limiting boundaries across tenants.

### 14.4. New Tokens, Upgraded Permissions, and Stale Representations

A user may refresh tokens after permissions expand or shrink. If application cache keys include only the **URL**, stale responses persist across token changes. Test both directions:

- **Privilege upgrade:** a restricted cached representation lacking permitted fields gets served, hiding valid data.
- **Privilege downgrade:** an over-privileged representation gets served, leaking restricted data.

Permission tests often focus solely on **downgrades** for security, yet **upgrades matter** for correctness and UX. Invalidation or scope-aware keys must handle both.

## 15. Query Parameters, Cursors, Sorting, and Cache Keys Must Align Completely

A paginated endpoint may handle:

~~~text
/v1/orders?status=confirmed&limit=2&cursor=C1
/v1/orders?status=confirmed&limit=2&cursor=C2
/v1/orders?status=cancelled&limit=2&cursor=C1
~~~

These three requests **are not equivalent**. If a CDN drops cursor, status, or limit from the cache key, it can return:

- **Page 1 repeated** when the caller asked for page 2.
- **Data from the wrong filter** wrapped in a 200 response.
- **Wrong next cursors** causing infinite client loops.
- **Wrong permissioned representation** if auth scope is also omitted.

### 15.1. Two Layers of Request Differentiation

| Factor | Must Affect Representation Selection? | How to Test |
| --- | --- | --- |
| **path** | Yes | Do not confuse order lists with report lists |
| **status/filter** | Yes, if output changes | Warm confirmed, call cancelled, and vice versa |
| **limit** | Yes, if body/metadata changes | Warm limit=2, call limit=10 |
| **cursor** | Yes, if page changes | Warm C1, call C2 |
| **sort** | Yes | Warm newest sort, call price sort |
| **Accept-Language/Accept** | Yes, if origin negotiates via headers | Test Vary and CDN edge rules |
| **Tenant/role/actor** | Must isolate or forbid shared caching when permissions shape output | Cross-tenant/cross-role, warm both directions |
| **Trace ID** | Usually does not alter body | Avoid unnecessary cache fragmentation |
| **Snapshot expiry** | Can affect cached page validity | Test TTL/cursor expiry and invalidation |

In standard HTTP caching, the **target URI includes the query string**. CDNs can be configured to **strip or normalize selected query parameters**; test the real edge configuration rather than origin behavior alone. **Vary applies to request headers, not declaring cursor as a query parameter to key on.**

### 15.2. Dangerous Cache Key Canonicalization

Two requests:

~~~text
?tag=a&tag=b
?tag=b&tag=a
~~~

may represent identical sets or distinct priority orders depending on contract. If an edge proxy sorts or deduplicates query params while the origin treats order as significant, keys collide across distinct meanings. Likewise:

~~~text
?status=confirmed&status=cancelled
?status=cancelled
~~~

may be parsed differently by gateways and backends. **Never normalize queries blindly**; align rules from edge to origin for duplicates, percent-encoding, plus signs, and defaults.

### 15.3. Expired Cursor with Still-Fresh Cached Page?

Suppose cursor C1 ties to a 5-minute snapshot, yet the CDN caches page 2 for 30 minutes. After minute 5:

- At the origin, C1 has expired and should fail per contract.
- From the cache, page 2 may still be served without consulting origin if permitted by freshness headers.

This **breaks cursor lifecycle semantics**. When cursors carry time bounds, align **freshness/TTL and cache policies with snapshot lifecycles**, or use **no-store** on sensitive cursor pages.

Being **cacheable** does not exempt a response from resource lifecycle limits. Test boundary transitions before and after expiry with a controlled clock and warm caches.

### 15.4. Stale Pages Can Duplicate Items Even with Sound Cursor Logic

Even if origin keyset queries are exact, caches might serve a **stale page 1** alongside a **fresh page 2** from a later snapshot. Pairing an old next_cursor with live backend evaluation can yield unexpected results when sort keys or membership shifted.

Test both layers together:

1. **Without cache**: verify origin pagination meets the contract.
2. **With warm/stale cache**: confirm multi-page traversals preserve commitments or cache policies are constrained per contract.

If cross-page snapshot consistency cannot be preserved across caches, **bypassing cache** beats chasing high hit ratios.

## 16. Test Harness for Caching and Authorization

A cache test checking only "the second response was faster" proves neither that it came from cache nor that permissions held. A proper test harness includes:

- **Two tenants** with distinct IDs, statuses, and values.
- **At least two differently scoped actors within one tenant**.
- **Cache controllability** in the test environment: cold/warm states, key purge, or isolated namespace resets.
- **Authorization policy control:** deterministic grant/revoke hooks at known points.
- **Clock control:** test TTL, session/token, and cursor expiration without real-time sleeps.
- **Origin/cache observability:** cache hit/miss counters or origin request spies, avoiding reliance on unguaranteed custom headers.
- **Independent expected datasets:** derive valid IDs/fields from fixtures and permission rules rather than treating the first response as ground truth.

### 16.1. Cross-Tenant Pseudocode Test

~~~typescript
type Actor = {
  name: string;
  token: string; // Sandbox credential, never log.
  allowedIds: string[];
};

type TestAPI = {
  resetCache(): Promise<void>;
  list(actor: Actor, query: string): Promise<{
    status: number;
    ids: string[];
    // Can extend with fields/cursor/headers.
  }>;
};

function sameSet(actual: string[], expected: string[]): boolean {
  return actual.length === expected.length &&
    actual.every(id => expected.includes(id)) &&
    new Set(actual).size === actual.length;
}

async function testNoTenantLeak(
  api: TestAPI, sun: Actor, moon: Actor
): Promise<void> {
  const query = "/v1/orders?status=confirmed&limit=100";
  for (const [first, second] of [[sun, moon], [moon, sun]]) {
    await api.resetCache();
    const warm = await api.list(first, query);
    if (warm.status !== 200 ||
        !sameSet(warm.ids, first.allowedIds)) {
      throw new Error("FIRST_ACTOR_WRONG_DATA");
    }

    const afterWarm = await api.list(second, query);
    if (afterWarm.status !== 200 ||
        !sameSet(afterWarm.ids, second.allowedIds)) {
      throw new Error("CROSS_TENANT_LEAK_OR_WRONG_RESULT");
    }
  }
}
~~~

This code is an **illustrative skeleton**. **resetCache** and **list** belong in an isolated harness with authorized seeded fixtures. Assuming **limit=100 covers every item** applies only to this fixture; real production-sized lists need full multi-page traversal. Also expand full suites to verify **fields, counts, ETags, and cursors** do not leak.

### 16.2. Testing Permission Changes Under Same Token and Warm Cache

~~~typescript
type RevocationScenario = {
  // Grant read_all, seed dataset, ensure cold cache.
  prepare(): Promise<void>;
  // Execute GET through real cached path.
  getVisibleIds(): Promise<string[]>;
  // Revoke permission and enforce/wait for policy effective point.
  revokeReadAll(): Promise<void>;
  // Expected allowed set after revocation.
  allowedAfterRevocation: string[];
};

async function testRevokedAccess(s: RevocationScenario): Promise<void> {
  await s.prepare();
  const before = await s.getVisibleIds();
  if (!before.includes("ord_103")) {
    throw new Error("FIXTURE_ADMIN_DID_NOT_SEE_FINANCE_ORDER");
  }

  await s.revokeReadAll();
  const after = await s.getVisibleIds();
  if (!sameSet(after, s.allowedAfterRevocation)) {
    throw new Error("STALE_AUTHORIZATION_CACHE");
  }
}
~~~

A system may return **403/404** rather than a filtered list afterward; adapt assertions to **contract-defined response statuses** instead of forcing 200. Verify **zero unauthorized records post-revocation** along the warmed cache path.

### 16.3. Testing Origin Directly vs Through Cache

To isolate layers:

| Observation | Likely Fault Layer to Inspect |
| --- | --- |
| Origin right, CDN wrong | Edge cache key, header forwarding, Vary, TTL, or CDN rules |
| Origin wrong, CDN also wrong | Pagination SQL, authorization, tenant filter, or domain logic |
| CDN right, app cache wrong on some routes | Redis keys/serialization, invalidation, or role scoping |
| Fails only after role change | Revocation flow, token claims, invalidation, or policy revision |
| Fails only after insert/update | Cursor consistency, read replica lag, stale cache/invalidation |

Keep **method, URI, headers, and identity identical** when comparing origin versus CDN. If a special bypass header changes origin or cache behavior, make sure the harness does not distort the very scenario under test.

### 16.4. Verify Genuine Cache Hits Without Optimizing Hit Ratio Blindly

When **no-store** matches security policy, the second request hitting origin is a **security PASS**, not a performance FAIL. On public data endpoints, verify valid cache hits reduce origin load. Never celebrate a high hit ratio if tenant/role or filter changes share cached bodies wrongly.

## 17. Combined Test Matrix: Mutating Data, Permissions, and Caching

Include both **positive** and **negative cases**, tying expected outcomes to contract terms. The table assumes keyset/live mode for UI browsing plus snapshot/export where strict consistency applies.

| ID | Data/Mutation | Cache and Permissions | Primary Expectation |
| --- | --- | --- | --- |
| **PG-01** | No mutation | Cache bypass, org_sun admin | Two pages sorted properly, zero duplicates |
| **PG-02** | Insert ord_105 before page 2 | Cache bypass, keyset live | No ord_103 repeat; pre-cursor insert excluded from page 2 |
| **PG-03** | Insert ord_105 | Offset live | Demonstrates duplication risk; no snapshot promise assumed |
| **PG-04** | Delete ord_104 | Offset live | Exposes risk of skipping ord_102 |
| **PG-05** | Delete record before cursor | Keyset live | No offset shift; post-cursor records match contract |
| **PG-06** | Update unread record's sort key | Keyset live | Matches live contract; exposes skip/dup limits |
| **PG-07** | Seed 20 IDs with equal created_at | Cache bypass | Zero missing/duplicated rows from missing tie-breaker |
| **PG-08** | Insert/delete/update after page 1 | Snapshot mode | Concatenated pages match S0 within promised data/permission bounds |
| **PG-09** | Reuse cursor with changed filter/sort | Cache bypass | Cursor rejected outside original query context |
| **PG-10** | Expired or tampered cursor | Cache bypass | Deterministic error, zero data leakage |
| **PG-11** | org_sun cursor sent with org_moon token | Cold and warm cache | Zero org_sun records, counts, or metadata returned |
| **PG-12** | Revoke read_all between pages | Warm page 1 and page 2 | No further access to revoked records |
| **PG-13** | Boundary limit=1/max/over-max | Cold/warm | Limits, metadata, and errors match contract |
| **PG-14** | Replica lagged behind primary | Cache bypass | Consistency and freshness match declared guarantee |
| **CA-01** | Static data | Warm org_sun, then org_moon | Zero org_sun IDs or fields leaked |
| **CA-02** | Static data | Warm org_moon, then org_sun | Zero org_moon IDs or fields leaked |
| **CA-03** | Static data | Warm admin_sun, then sales_sun | Zero finance records or fields leaked |
| **CA-04** | Static data | Warm sales_sun, then admin_sun | Admin does not receive under-privileged cached entry |
| **CA-05** | Permission revocation | Same token, warm cache | Updated permissions enforced per contract |
| **CA-06** | Logout A, login B | Shared browser/client cache | A's data never rendered for B |
| **CA-07** | Change status query | Warm confirmed, call cancelled | Never returns old filter/page |
| **CA-08** | Change cursor | Warm C1, call C2 | Never returns wrong page |
| **CA-09** | Change Accept-Language | Public catalog with Vary | Never serves wrong language |
| **CA-10** | If-None-Match matches old ETag | Permissions revoked | 304 never bypasses authorization |
| **CA-11** | 404 before grant, then access granted | Warm cache | No stale false 404 after effective grant time |
| **CA-12** | Client A gets 429, client B under quota | Cache/gateway | A's 429 never served to B |
| **CA-13** | Underlying data updates while fresh | TTL/invalidation active | Staleness stays bounded; sensitive decisions stay safe |
| **CA-14** | Cursor expires before cached page TTL | Warm cache | Expired pages never served in breach of contract |
| **CA-15** | Query with duplicate parameters | Edge/origin | Consistent parsing/keying, no cache poisoning |
| **CA-16** | Two users in same tenant with differing grants | Warm cache both directions | Zero out-of-grant exposure |

### 17.1. Do Not Misclassify Valid Live Behavior as Bugs

When a contract states **live results** without snapshots, asserting **newly inserted head items must appear mid-traversal** is wrong. Likewise, asserting **every initially present item must appear** fails validly once access is revoked.

Tie expectations directly to policy, distinguishing:

- **Contract violations**: broken sort order, cross-tenant cursor, stale-permission cache leaks.
- **Documented limitations**: new pre-cursor items absent during live keyset traversal.
- **Design quality risks**: offset duplicating rows on insert—contract-valid perhaps, yet unfit for reliable sync.

Strong design reviews go beyond PASS/FAIL to judge whether the **contract is strong enough for its consumers' integration needs**.

### 17.2. Test Both Queries and Downstream Side Effects

When jobs paginate lists to trigger actions per order, duplicates can produce **duplicate notifications or duplicate invoices**. Consumers should implement idempotency/dedup by business ID, yet that **does not excuse** violating a promised no-duplicate pagination contract. Moreover, consumer dedup **never recovers items skipped** by offset shifts.

Workflow tests should track **actual downstream side effects** and reconciliation totals alongside JSON payloads. Valid HTTP 200 GET sequences that induce corrupted partner state remain integration risks.

## 18. Design Quality Evaluation: Correctness First, Speed Second

Testing confirms whether implementation matches a contract. **Design quality evaluation** asks whether that contract fits real usage needs and risk tolerance.

### 18.1. Trade-Offs Across Consistency, Cost, and Performance

| Design | Benefits | Trade-Offs | Warning Signs to Revisit |
| --- | --- | --- | --- |
| **Offset live pagination** | Simple, supports arbitrary page jumps | Shifts on insert/delete; deep pages get costly | Sync pipelines drop or duplicate items |
| **Keyset live pagination** | Avoids offset shift bugs; index-friendly | Dataset unfixed; mutable sort keys still shift | Business requires exact point-in-time snapshot |
| **Snapshot pagination** | Consistent traversal at fixed point in time | Storage/transaction/history cost; complex expiry and auth | Snapshots live too long or store lacks history |
| **Point-in-time async export** | Scales to large volumes and reconciliation | Queues, job status, retention, delayed results | Clients expect instant interactive small pages |
| **No-store for private responses** | Simplifies shared-cache safety | Higher origin load without internal caching | High latency even while privacy/freshness remain mandatory |
| **Neutral app cache + per-request authz** | Reduces DB query work while filtering access | Requires neutral representations and airtight filter pipeline | Accidental leak of unfiltered representations |
| **Tenant + permission-fingerprint cache** | Reduces recomputation under stable permissions | High key cardinality; hard invalidation on revocation | Frequent ACL edits or dynamic ABAC rules |
| **Public/shared cache** | High hit ratios for public data | Safe only for truly shareable representations | Output varies by identity, tenant, role, or cookies |

A design achieving **100% cache hit** while leaking cross-tenant data **fails quality**, regardless of low latency. Conversely, exact snapshot isolation holding millions of long-lived DB transactions can violate operational resilience. Balance **correctness, security, reliability, cost, and operability** together.

### 18.2. Useful Operational Metrics

| Metric | Observation Target | What Alerts May Indicate |
| --- | --- | --- |
| **Pagination duplicate rate** | Fraction of repeated IDs under measured crawls | Unstable sort/cursor or mutating keys |
| **Missing-item reconciliation gap** | Drift vs authoritative snapshot/checkpoint | Offset skips, replica lag, or misconfigured auth filters |
| **Cursor invalid/expired rate** | Frequency of client cursor errors | Short TTLs, query reuse mistakes, or stale client state |
| **Pagination p95/p99 latency** | Deep-page latency compared to page 1 | Offset scans, missing indexes, or expensive snapshots |
| **Cache hit/miss/bypass** | Caching efficiency across eligible requests | High query cardinality or misconfiguration |
| **Cached variant cardinality** | Entry count per query/header/role dimension | Cache fragmentation or unbounded inputs |
| **Stale data age** | Lag behind authoritative source | TTL/invalidation missing freshness SLO |
| **Authorization denial after revocation** | Enforcement latency after revocation | Stale scopes, uninvalidated keys/permissions |
| **Cross-tenant leak incidents** | Critical security defects | Missing tenant filter or unsafe shared cache |
| **Revalidation / 304 rate** | Conditional GET efficiency | Misaligned ETag/validators or policy |

**Never use high-cardinality identifiers like tenant ID, user ID, cursor, or order ID as metric labels**; aggregate by outcome classes and endpoint templates instead. During debugging, authorized logs can reference request IDs or trace IDs while scrubbing bearer tokens and sensitive raw cursors.

### 18.3. Which Tests Should Block Releases?

Sample go/no-go decision table:

| Issue Found | Release Control Priority |
| --- | --- |
| Cross-tenant/role leak via cache or cursor | **Block release**, isolate/purge affected entries, open security incident |
| Authorization skipped on 304 or cached hit | **Block release**; fix security before cache optimization |
| Promised snapshot drops items in tests | **Block release** against contract; fix implementation or formally update spec |
| Tampered cursor exposes another tenant | **Block release** due to integrity/authorization breach |
| Live keyset excludes pre-cursor insert | **Not an automatic bug** if contract-compliant; document clearly |
| Live offset duplicates on insert | Design quality risk; evaluate against client and business needs |
| Hit ratio drops due to required Vary | Performance trade-off to measure; **never drop Vary** if correctness requires it |
| Short TTL increases origin load | Measure and optimize carefully; never widen TTL blindly on sensitive data |

Do not treat this table as rigid policy for every organization; severity depends on data classification and business constraints. Still, **unauthorized data disclosure** and **broken core consistency promises** are severe correctness bugs that low-latency dashboards cannot excuse.

## 19. Case Study: Two Concurrent Mutations and One Mis-Authorized Cache

An e-commerce platform offers:

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=... HTTP/1.1
Authorization: Bearer <access-token>
~~~

Published contract:

- Sorted by **created_at DESC, id DESC**.
- Uses **live cursor/keyset pagination**, no snapshot guarantee.
- Every GET returns only records the caller currently has permission to read.
- Cursor traversal may be affected when sort keys or filter membership change.
- Responses are **tenant- and role-private**; intended header policy is **Cache-Control: no-store**.
- Traffic passes through a CDN/reverse proxy, and the service also runs a Redis application cache.

Initially org_sun holds:

~~~text
ord_104 (08:04, sales)
ord_103 (08:03, finance)
ord_102 (08:02, sales)
ord_101 (08:01, finance)
~~~

**Sequence of events:**

1. An org_sun admin calls page 1, receiving **ord_104, ord_103** and cursor C1.
2. Another client creates **ord_105** at 08:05.
3. Before the admin fetches page 2, **ord_104** changes from confirmed to cancelled.
4. The admin fetches page 2 with C1.
5. Operations enables a CDN rule to **cache all GETs by path**, ignoring query parameters and Authorization.
6. The org_sun admin calls page 1 again, warming the cache.
7. An org_moon user requests the same path/query and receives some org_sun records.
8. An org_sun sales rep is temporarily granted read_all, reads the list, and then has read_all revoked. Afterward, the exact same token and URI keep returning finance records from Redis.
9. A client sends If-None-Match from an earlier response post-revocation and receives 304 despite lacking permission.

### 19.1. Questions

1. With keyset sorting on **created_at DESC, id DESC**, why does **ord_105** not necessarily appear on page 2?
2. If **ord_104** leaves the filter before page 2, does that automatically cause cursor-based page 2 to skip **ord_102** like offset would? Explain the condition.
3. If sorting changes to **updated_at DESC**, what new failure mode emerges?
4. Why does **path-only caching** cause both pagination/filter corruption and tenant leaks?
5. Would adding **Vary: Authorization** be enough to resolve the cross-tenant and revocation incidents? Why or why not?
6. Once you discover the CDN cached private responses, what immediate containment steps are required?
7. The sales user still seeing finance records post-revocation points to which layer? How do you isolate Redis bugs from origin authorization bugs?
8. Why is **304** after revocation dangerous even without a JSON body?
9. Design **at least 12 tests**: four pagination mutations, four permission/cache tests, two cursor tests, and two HTTP cache tests.
10. If business requirements demand exporting every order at exact snapshot T0, propose an alternative interface rather than relying on live pagination.

### 19.2. Reference Solutions

**Question 1:** ord_105 was created with a sort key higher than cursor C1, placing it **ahead of page 1's boundary**, so page 2 continues behind ord_103 rather than jumping backward to include ord_105. Clients needing recent additions require a follow-up sync strategy or fresh traversal.

**Question 2:** Since ord_104 sits **ahead of the cursor** when its status changes, the keyset predicate continues from **created_at/id below ord_103**, leaving ord_102 properly behind the cursor to be fetched normally. Unlike offset, keyset does not recompute positional skips. However, **do not conclude every status edit is harmless**: edits to records **behind the cursor** still alter later pages.

**Question 3:** Sorting by **updated_at** allows modified items to jump across the cursor boundary. Records can be skipped or read twice despite having a tie-breaker. Reliable sync would need snapshots or a change feed.

**Question 4:** Path-only CDN keys collapse **cursor/status/limit** across pages/filters while collapsing distinct callers and permissions. Reusing any response corrupts both query semantics and authorization. This is simultaneously a **correctness bug** and a **security breach**.

**Question 5:** No. Vary steers HTTP header-based variant selection; it neither enforces authorization nor partitions Redis keys. The same token post-revocation can still hit stale variants. Sensitive endpoints need restricted shared caching, proper no-store/bypass rules, and origin permission checks.

**Question 6:** Immediately **disable/bypass shared caching on the affected routes**, purge poisoned cache entries, inspect parallel cache tiers, fix Cache-Control/CDN rules, and audit logs for exposure scope under incident response procedures. Never fix config alone while leaving stale entries live.

**Question 7:** Inspect Redis cache key composition (tenant/role/actor, policy revision), TTL/invalidation, and whether authorization runs before or after lookup. Query the origin with controlled cache bypass to check base permissions; if origin passes while Redis fails, the defect lies in key scoping, reuse, or post-lookup filtering.

**Question 8:** A 304 tells the client to keep reusing its **locally cached body**. Returning 304 prior to current authorization creates an auth bypass. Tests must confirm revoked callers cannot revalidate previously cached restricted content.

**Question 9:** Pick PG-02/04/06/07, CA-01/03/05/06, PG-09/11, CA-10/11 from the matrix above, verifying IDs, fields, metadata, statuses, and serving cache tiers. Warm caches in **both directions** and synchronize mutations using explicit barriers.

**Question 10:** Provide **point-in-time snapshot pagination** or an **async export job** producing output from an authoritative snapshot with an operation ID, retention/consistency contract, and permission checks upon download. Do not promise "complete T0 snapshot traversal" using snapshotless live cursors.

## 20. Pre-Integration Design and Testing Checklist

### 20.1. Pagination

- Explicitly published **offset/keyset/snapshot/live** mode and client-visible consistency guarantees?
- **Deterministic sorting** with a tie-breaker and defined NULL ordering?
- Inter-page insert/delete/update tests executed **strictly between page 1 and page 2**?
- Checks covering **duplicate IDs**, **missing IDs**, **sort order**, and **filter membership**?
- Cursors bound to **tenant/permissions/filter/sort/snapshot/TTL** with tampering protection?
- Valid errors/metadata for final page, expired cursor, boundary limits, and empty results?
- If snapshots are promised, does the backend genuinely retain historical state across requests?
- For search indexes/replicas, is **freshness/consistency** documented and tested?
- Are permission revocations between pages still **safe** within policy windows?

### 20.2. Caching and Authorization

- Which endpoints allow **public shared caching** versus **private** or **no-store**?
- Which keys and policies govern each tier (**browser/CDN/proxy/application cache**)?
- Tested the same URI across **two tenants, two roles, and two differently scoped same-tenant users** in both warm-up orders?
- Tested **logout/account switching, permission revocation/upgrades, and ownership transfers**?
- Are **cursor/status/limit/sort/filter** incorporated accurately into cache keys?
- Do **Vary**, Authorization, Cookie, Accept, Accept-Language, 304, and CDN policies align?
- Could **401/403/404/429** error responses be cached or shared across scopes?
- Could a **304** allow clients to retain access to revoked data?
- Do TTL/invalidation align with **cursor expiry, snapshots, and freshness**?
- Can caches be **safely bypassed/purged** upon discovering key bugs or leaks?
- Do assertions verify **leaked fields and metadata**, not only record IDs?

### 20.3. Test Suite Quality

- Tests run on **isolated sandbox fixtures and credentials**, never touching production data?
- Uses **barriers/fake clocks/test hooks** for mutations rather than random sleeps?
- Tests both **direct origin** and **cached paths** to pinpoint failure layers?
- Every assertion traces back to **published contracts**, without inventing snapshot promises?
- Matrix covers **positive, negative, concurrent, security, warm-cache, and stale/expired** cases?
- Post-rollout telemetry tracks permission denials, latency, cursor errors, and consistency gaps?

## 21. Summary: Cache Hits and HTTP 200 Do Not Prove Correct Data

Key conclusions:

1. **Pagination is a multi-request protocol.** Validating individual 200 responses misses duplicates, skips, and ordering shifts when underlying data changes.
2. **Offset pagination** shifts under insertions/deletions ahead of the cursor; **keyset** avoids several of those issues with stable sort keys, yet **does not create snapshots**.
3. **Snapshot pagination** holds only when the backend genuinely retains historical state across requests; response timestamps alone create no isolation.
4. **Cursors must bind to query context and permissions.** Cursors are not credentials; every page still demands authentication and authorization.
5. **Caches may reuse responses only for the right actor, right query, and right window.** Cache keys, Vary, Cache-Control, and permissions solve distinct problems.
6. **Vary never replaces authorization, no-store, or tenant isolation.** Mis-keyed application caches leak private data even when HTTP statuses and schemas look pristine.
7. **Revocations, 304s, 404s, warm caches, TTLs, and cursor expiry** are critical edge cases requiring controlled tests.
8. **High hit ratios never compensate for security flaws**; measure API quality across correctness, reliability, and performance together.
9. **Test sequences with explicit event order**: GET page 1 → mutation/permission edit → GET page 2; or warm cache as actor A → switch actor/permissions → GET same URI.
10. **Never file unpromised live behavior as bugs**, yet when business workflows require stronger guarantees, upgrade the design and specification rather than pushing silent risk onto consumers.

**Final Rule:** For every pagination flow, ask **"which dataset, at what point in time, in what order, and under what mutations remains guaranteed?"** For every cache hit, ask **"does the current request have identical meaning and does the caller hold permission for the entire cached response?"** When your tests answer both questions using **reproducible fixtures, race barriers, and assertions**, your API provides a dependable integration foundation.
