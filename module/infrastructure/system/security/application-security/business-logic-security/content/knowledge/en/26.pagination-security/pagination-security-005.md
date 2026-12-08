# Cross page consistency — Consistency across pages of data

## 1. A list traversal is multiple observations of the system

In the **Pagination Security** chapter of Business Logic Security, cross page consistency means that pages within the same traversal adhere to a unified contract regarding the object set, ordering, data version, and permission scope.

A single request can return accurate data at the moment it runs while the full sequence of pages still produces a wrong result. Users might see an order twice, miss an order, sum values from different points in time, or keep reading with revoked permissions.

For example, an approver opens the list of pending orders, reads the first page, and then reads the next page. In the meantime, an order is added to the top of the list, another is edited changing its position, and another is handed off to someone else. If the API only uses page numbers, the set the approver actually viewed can differ starkly from the set the UI claims was "all viewed".

Within this module's scope, the issue does not stop at list UX. It can affect detecting anomalous orders, confirming prices, separation of duties, or selecting objects for a batch command. Therefore, explicitly define the guaranteed level of consistency, and then test intentional mutations between pages.

## 2. Define the contract before choosing offset or cursor

### 2.1. Four distinct dimensions of consistency

| Dimension | Question to answer | Example bug |
| --- | --- | --- |
| Membership | Which objects belong to this traversal? | A new order unexpectedly appears on a later page of a finalized report |
| Ordering | Does an object come before or after a given anchor? | Editing `updatedAt` makes an unread order jump ahead of the cursor |
| Values | At which version is each object read? | First page uses old price, next page uses new price |
| Permissions | What is the actor allowed to read at which decision point? | Old cursor keeps returning an order whose owner changed |

A unique sort key solves only part of the ordering dimension. A valid cursor does not automatically solve the remaining three dimensions.

### 2.2. Two common contracts

**Live-data list:** each request evaluates the dataset and permissions at that request's read time. Fixed membership across the entire traversal may not be guaranteed. The API must clarify what can change, especially when items enter/leave filters or sort keys are mutable.

**Snapshot list:** fixes an ordered set and values at a data point in time. Pages read the same snapshot until it expires or is invalidated. Permission to continue reading the snapshot is a separate decision, not frozen automatically along with the data.

Not every list needs a snapshot. A continuous monitoring screen can use live data. A reconciliation report or a record of "all N orders reviewed" usually needs stronger guarantees.

### 2.3. Oracle for a fixed snapshot

Let S be the ordered list captured. While snapshot data and read permission for it remain valid, the page sequence must satisfy:

```text
Every page has the same snapshot identifier and query semantics.
Each item carries its captured values, never mixed with live values across pages.
Consecutive slices do not duplicate or skip items of S.
Concatenating all pages in order yields S exactly.
Aggregate metadata is computed from S, not from another live set.
```

For a live list, do not apply this entire oracle verbatim and conclude every membership change is a bug. Tests must match the endpoint's exact promise.

## 3. How does offset shift?

Suppose the list is descending by creation time, with page size 2:

```text
Initial: A, B, C, D, E, F
Page 0 with OFFSET 0: A, B
```

### 3.1. Inserting a row ahead causes duplicates

Before fetching page 1, X is added at the top:

```text
Current: X, A, B, C, D, E, F
Page 1 with OFFSET 2: B, C
```

B appears a second time. If the client sums values across pages without detecting duplicates, totals can be wrong. Deduplicating on the client does not prove the entire initial set was fetched.

### 3.2. Deleting a row ahead causes omissions

Returning to the initial data, after page A, B is read, A is deleted:

```text
Current: B, C, D, E, F
Page 1 with OFFSET 2: D, E
```

C was never returned yet was skipped. Page counts or the absence of duplicate IDs cannot detect this omission bug.

### 3.3. Business security impact

If a workflow treats a client reaching the end of pages as proof that all risky orders were viewed, someone able to create, edit, or move data can influence the actual set viewed. The server should not accept a `reviewedAll=true` flag and infer that the entire object set was thoroughly inspected.

Similarly, approve or cancel operations must still verify the object, version, and state at execution time. A pagination flaw must not become a path to bypass write-command invariants.

## 4. How far do stable ordering and keyset go?

### 4.1. Use a uniquely deterministic ordering

If multiple rows share the same creation time, `ORDER BY created_at DESC` alone does not define their relative order. A unique key can be added:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

PostgreSQL notes that `LIMIT`/`OFFSET` requires a predictable order to pick slices of results deterministically. See [PostgreSQL — LIMIT and OFFSET](https://www.postgresql.org/docs/18/queries-limit.html).

The tie-breaker must have comparison semantics matching the database. If keys have nulls, mixed sort directions, or special types, continuation conditions must accurately reflect that ordering.

### 4.2. Keyset continues from values, not from skipped row counts

With non-null `created_at` and `id`, both descending, a continuation query looks like:

```sql
SELECT o.id, o.reference, o.status, o.created_at, o.version
FROM purchase_order o
WHERE o.tenant_id = :trusted_tenant
  AND o.owner_id = :trusted_actor
  AND o.deleted = false
  AND o.status = :requested_status
  AND (
    o.created_at < :last_created_at
    OR (o.created_at = :last_created_at AND o.id < :last_id)
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :size_plus_one;
```

In the A, B example with X added ahead, anchor B helps the next page find rows after B rather than skipping the first two rows of the new list. This avoids the offset-shift pattern illustrated above.

However, keyset does not automatically guarantee reading an exact fixed set:

- A new row inserted with keys after the anchor can still appear on a later page.
- An unread row that is deleted or no longer matches filters will disappear.
- An unread row whose sort key changes to jump ahead of the anchor can be skipped.
- An already-read row whose key changes to drop after the anchor can reappear.
- Values like amount or status can change even when sort keys do not change.

Choosing immutable keys reduces movement risk, but does not freeze membership or values across the traversal.

### 4.3. A high-water mark is not a snapshot

A design might record the largest key or start timestamp and only fetch data below that mark. It blocks some new records above the boundary, but does not preserve deleted rows or pre-edit values.

`created_at <= startedAt` also does not prove "already existed and was visible at start". Data can be backdated, or a transaction created before the mark can commit after the first read. Similarly, a maximum sequence value is not a global commit version of the dataset.

Therefore, accurately describe what a high-water bound restricts. Do not label it a full snapshot merely because the cursor contains a start timestamp.

## 5. Which membership and values must a snapshot preserve?

### 5.1. Storing only an ID list does not preserve historical content

Suppose a snapshot stores the order A, B, C, D, yet each page loads live entities. The ID set may stay stable while prices or statuses still change. The client is reading a fixed list with live content, not a complete capture.

If the contract requires values as of capture time, one of the following is needed:

- Store the display projection into an immutable snapshot.
- Store references to historical versions the system can reliably re-read.
- Use a data store's snapshot/PIT mechanism with controlled lifecycle and bounds.

Storing `orderVersion = 7` is only useful for re-reading V7 content if the data store actually retains V7. An optimistic locking version field does not automatically retain entity history.

### 5.2. Server-stored snapshot model

An illustrative model for purchase orders:

```text
ListSnapshot
  snapshotId
  tenantId, actorId, endpointKind
  normalizedQueryFingerprint, sortVersion
  capturedAt, expiresAt
  authorizationRevision
  itemCount
  state: BUILDING | READY | EXPIRED

ListSnapshotItem
  snapshotId, ordinal
  orderId, sourceVersion
  reference, status, amount, currency
  permitted projection fields to capture
```

Unique constraints can be placed on `(snapshotId, ordinal)` and `(snapshotId, orderId)` if each order may appear only once. `ordinal` defines position in the capture and must not be recomputed against live data on every page.

`sourceVersion` identifies at which version the object was observed. It is not a license to apply commands against that version after the underlying data has changed.

### 5.3. Keep snapshots immutable once published

Do not edit READY item contents to "keep them fresh" while keeping the same snapshot ID. If data needs refreshing, create another traversal per contract.

Clearly separate data snapshot fields from operational fields such as last access time, expiration state, or audit. Operational metadata can change without turning historical projections into live data.

## 6. Capture consistently right at snapshot creation

### 6.1. Do not build a snapshot using unprotected live pages

If a worker reads the first 1,000 rows, commits, and then reads the next 1,000 rows from a mutating set, it may capture duplicates or omissions before the snapshot becomes READY. Saving that result into an immutable table merely freezes a broken set.

For a small snapshot in the same database, the creation flow can be:

1. Authenticate actor, tenant, and permission to create that list type.
2. Normalize filters, sort, and permitted projection scope.
3. Open a transaction with an appropriate consistency level to capture source data and relevant permission revision.
4. Create BUILDING metadata and read the valid set in deterministic order, with row/cost limits.
5. Store projections along with ordinal, count, and capture metadata.
6. Transition to READY within the same appropriate commit boundary.
7. Only after successful commit provide the handle/cursor used to read the snapshot.

If limits are exceeded, roll back or switch to a dedicated export process. Never silently truncate data and report a complete capture.

### 6.2. Database isolation does not automatically span multiple requests

In PostgreSQL Read Committed, consecutive SELECT statements can see different commits. Repeatable Read keeps one snapshot for its transaction. Two HTTP requests opening two separate transactions do not automatically share a snapshot, even if both declare Repeatable Read or Serializable. See [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Thus, `@Transactional` on the single-page fetch method is insufficient to keep an entire traversal static. It is only a tool for the scope of the transaction actually opened.

PostgreSQL has snapshot export/import mechanisms, yet an exported snapshot remains usable for import only while the exporting transaction stays open. Details are in [PostgreSQL — Snapshot Synchronization Functions](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-SNAPSHOT-SYNCHRONIZATION).

For user flows that may pause for minutes between pages, avoid holding transactions/connections open across the entire browsing session by default. Consider materialized captures, snapshot-capable data stores with proper lifecycles, or explicit live contracts.

### 6.3. Multiple data sources need coordinated marks

A SQL snapshot does not freeze prices from another API or state from a search index. If a response merges multiple sources, identify what data is captured, how used values are stored, and what timestamps mean.

In Elasticsearch, pagination documentation notes that refreshes between `search_after` calls can cause inconsistent results, and PIT helps preserve index state across a series of queries. See [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results).

An index PIT is not automatically a business database snapshot. If fetching IDs from a PIT and then loading live prices from SQL, document those as two distinct observation layers or persist a consistent projection per design.

## 7. Data snapshots do not freeze read permissions

### 7.1. Choose policy when permissions change

Suppose Lan creates a snapshot containing order O-101, and later the order is handed off to Minh. There are at least two explicit design directions:

| Direction | Behavior when read scope changes | What must be preserved |
| --- | --- | --- |
| Continue with current permissions | Exclude or handle objects no longer permitted per contract | Metadata, cursor, and missing-item possibilities must have appropriate semantics |
| Invalidate traversal | Require creating a new snapshot | Do not keep returning stale data or silently switch to a new set |

In this lesson's strict snapshot example, the application chooses to **invalidate the traversal if the relevant permission scope changes**. While still valid, pages preserve S verbatim. When no longer valid, the request terminates with an error requiring a restart, rather than filtering per page while still advertising the old total as if nothing happened.

A system may allow viewing historical reports under a separate permission. That capability must be explicitly granted; never infer it from the caller previously holding a valid cursor.

### 7.2. Permission revision must reflect all policy inputs

For instance, `authorizationRevision` can be stored in the snapshot and re-checked upon read. For this to be valid, every change affecting relevant permissions must update the revision through a consistent mechanism:

```text
membership or account status
owner, grants, assignment relationships
roles and policies
field-level view permissions
status/soft-delete if those attributes govern read permission
```

A revision that increments only on role edits will miss an order changing owner. Permission revisions also differ from data revisions: adding a new order does not necessarily change read permissions on captured items, whereas changing an old item's owner can make the snapshot invalid to continue.

A conservatively incremented tenant revision can simplify things, though it may invalidate many snapshots frequently. Finer-grained revisions are an optimization choice, provided they still cover all relevant permission relationships.

If a revision cannot be proven to cover the full policy, re-check permissions via another mechanism or do not claim the corresponding guarantee. Do not use an arbitrary version number as proof that all permissions remain intact.

### 7.3. Define the request decision point

Permission checking and page fetching must follow a defined observation point/coordination mechanism. For example, read the revision and metadata together in one consistent transaction at request start. Permission changes committed after that point are handled under the published concurrency policy; do not promise recalling data already sent earlier.

Permission caches and job states must adhere to the same commitment. A TTL longer than the required revocation window does not satisfy the commitment merely because the token hasn't expired.

## 8. Tokens, metadata, and caches must belong to the same traversal

### 8.1. Bind query semantics

The snapshot design's continuation token can reference:

```text
snapshotId
position after the last returned ordinal
token format version
identifier/hash of query and sort
expiration and necessary context bindings
```

The server stores actor, tenant, and permission scope metadata for the snapshot. On each request, match the current caller against that scope and check permission to continue reading.

Google AIP-158 states that a page token only describes the continuation position and does not grant resource access. See [AIP-158 — Pagination](https://google.aip.dev/158).

Do not alter filter state or sort mid-traversal and reuse the same anchor without explicit rules. Filters must be semantically normalized before computing fingerprints; two URL strings with differently ordered parameters can represent the same query.

### 8.2. Malformed or expired tokens must not silently restart

If a cursor is invalid, the snapshot expired, or the query mismatches, return an error per contract. Do not drop the cursor and return the live first page: the client could append the new first page to old pages and produce duplicates, omissions, or mixed values.

Similarly, when a client retries the same valid token on an immutable snapshot with unchanged permissions, it must receive the same semantically identical slice of data. Cursors should represent position, not silently be "consumed" so retries jump to another page in this read API.

Returned token strings may differ in nonces or encoding. What tests should compare are snapshot, position, and data, not necessarily byte-for-byte tokens.

### 8.3. Metadata and caches must not mix snapshots

`totalElements`, total amounts, or status breakdowns must come from the same snapshot/projection per contract. Do not use a live count for a snapshot page and present them as simultaneous.

Cache keys must distinguish at least the factors altering results: snapshot vs. live mode, tenant, actor/permission scope, query, sort, and read position. Caches must never serve data from an invalidated snapshot simply because the cache entry's TTL hasn't expired.

If the product allows changing page size between requests, the ordinal must still continue from the last returned row and size must remain bounded. If the product locks size for a traversal, bind and validate it. Both require a clear contract rather than letting each layer interpret independently.

## 9. Java illustration: reading pages from an immutable snapshot

The snippet below illustrates continuation reads after a snapshot has been created and committed. Domain types, repositories, cursor codec, and policy are components to implement yourself; this is not a class to copy into any project and run directly.

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.REPEATABLE_READ,
    propagation = Propagation.REQUIRES_NEW
)
public SnapshotPage nextPage(
        ListOrdersQuery request, String token, int size) {
    if (size < 1 || size > 100) {
        throw new InvalidPageRequestException();
    }

    Actor actor = currentActor.requireActiveTenantActor();
    Cursor cursor = cursorCodec.verifyAndDecode(token, clock.instant());
    ListSnapshot snapshot = snapshots.find(cursor.snapshotId())
        .orElseThrow(SnapshotUnavailableException::new);

    authorization.requireSnapshotReader(actor, snapshot);
    snapshot.requireReadyAndUnexpired(clock.instant());

    NormalizedQuery query = queryNormalizer.normalize(request);
    snapshot.requireQuery(query.fingerprint());
    cursor.requireMatches(snapshot, query);
    cursor.requirePositionBetween(0, snapshot.itemCount());

    long currentRevision = authorization.requireCurrentReadScope(actor).revision();
    if (currentRevision != snapshot.authorizationRevision()) {
        throw new RestartListingRequiredException();
    }

    List<SnapshotItem> window = items.findAfterOrdinal(
        snapshot.id(), cursor.afterOrdinal(), size + 1);
    boolean hasNext = window.size() > size;
    List<SnapshotItem> returned = List.copyOf(
        window.subList(0, Math.min(size, window.size())));

    String nextToken = null;
    if (hasNext) {
        long after = returned.get(returned.size() - 1).ordinal();
        nextToken = cursorCodec.encodeNext(snapshot, query, after);
    }

    return new SnapshotPage(
        snapshot.id(),
        snapshot.capturedAt(),
        snapshot.itemCount(),
        returned.stream().map(SnapshotItem::view).toList(),
        nextToken
    );
}
```

Item queries can rely on the fixed ordinal:

```sql
SELECT ordinal, order_id, source_version,
       reference, status, amount, currency
FROM list_snapshot_item
WHERE snapshot_id = :authorized_snapshot_id
  AND ordinal > :after_ordinal
ORDER BY ordinal ASC
LIMIT :size_plus_one;
```

Conditions for the example to hold the contract:

1. All display fields were captured; `view()` returns an immutable DTO from the snapshot item, never re-loading live entities.
2. The READY header, items, and totals were published consistently. Items of a READY snapshot are not partially modified/deleted while still being served.
3. `requireSnapshotReader` checks actor, tenant, and permission to use the list type before returning metadata in the response. Unpredictable IDs do not replace this check.
4. `requireCurrentReadScope` actually checks current permissions and the revision covers all policy inputs as noted earlier. The example assumes necessary state is read/coordinated consistently with this transaction.
5. `cursorCodec` bounds input size, validates format, integrity or server-side reference, and expiration. Never trust actor/tenant fields declared by an unverified token.
6. The extra row is used solely to determine more data exists. Next token starts from the ordinal of the last returned row, avoiding skipping the extra row.
7. Expiration, query mismatch, or permission changes map to clear API errors; never catch exceptions and fall back to a live query.

The `isolation` and `propagation` attributes belong to Spring's annotation. The method must be invoked through the actual transaction mechanism; self-invocation in proxy mode does not trigger the interceptor automatically. See [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

This read transaction maintains the request's observation point, not cross-request snapshot creation. Cross-page guarantees come from the previously created immutable snapshot data and the validated continuation protocol.

## 10. Do not use a traversal as proof for write commands

A pending-orders list snapshot may hold the historical PENDING status of O-101 even after the order has been approved. That is accurate for a point-in-time report if historical read permission remains valid. It does not permit approving O-101 again.

When a user sends a command from viewed items, the server must re-verify:

- Permission to execute the action on the current object.
- Tenant, owner, assignment, and no self-approval rules.
- Allowable state and version transitions.
- Authoritative prices/limits and group-wide invariants if batched.
- Command idempotency and side effects on resubmission.

If the requirement is "approve the exact viewed set", bind the command to a manifest containing IDs and source versions. When a version no longer matches, handle conflict per contract. Never silently substitute different live data and still record that the approver accepted the old content.

Reaching the end of a cursor also does not prove a person read or understood the content. If proof of approval is needed, that is a separate business decision carrying subject, scope, and approved data.

## 11. Testing with coordinated changes between pages

### 11.1. Build oracles from fixture data

For strict snapshots, prepare set S with deterministic IDs, order, versions, and projections. Oracles must not be computed using the pagination function under test.

Baseline assertions:

```text
every page has the same snapshotId and capturedAt per contract
IDs on each page are in order, no duplicates across consecutive slices
concatenating all pages equals S exactly while snapshot and permissions remain valid
each item's values equal the captured projection
count and aggregates match snapshot data
read requests do not create approval decisions or new business side effects
```

For live lists, write an oracle matching the actual guarantees present. For example, keyset on immutable keys can verify avoiding duplicates from prepended rows, but cannot claim to preserve deleted rows or all old values.

### 11.2. Scenario matrix

| Scenario between two pages | What to prove |
| --- | --- |
| Insert new row before anchor | Live keyset avoids offset-style duplicates; snapshot adds no new members |
| Insert backdated row after anchor | Distinguish high-water/keyset limits from true snapshots |
| Delete row before offset | Test catches offset-induced omissions if the endpoint promised a fixed set |
| Edit sort key of unread row | Do not claim guarantees stronger than the algorithm; snapshot keeps ordinal |
| Edit price/status while snapshot read permission stays intact | Snapshot returns old projection consistently, no mixing live values |
| Change revoking read permission | Behavior matches policy: invalidate or defined live handling |
| Multiple rows with identical timestamp | Tie-breaker produces unique order on static data |
| Change filter/sort with old token | Handled per contract, never silently stitches two sets |
| Retry same valid token | Semantically identical data slice when snapshot/permissions unchanged |
| Expired token | Explicit error, no fallback to live first page |
| Cache old page then create new snapshot | No mixing pages/metadata across two snapshots |
| Use token of another actor/tenant | Not granted the token creator's scope |
| Error during capture before READY | Does not serve incomplete snapshot or wrong total |
| Export worker runs multiple chunks | Chunks use snapshot mechanism properly, never falling back to live pages |

For deletes, define the historical read policy beforehand. If deletion revokes permission per policy, the test must expect invalidation. Do not simultaneously demand returning a historical copy and instantly revoking that exact copy without a precedence rule.

### 11.3. Coordinate changes rather than guessing timing

An integration scenario can run as follows:

```text
Create fixture and commit.
Start traversal, fetch first page, and save token.
Wait for test harness confirmation that the first page completed.
In another transaction: insert/update/delete or change permissions; commit.
Use the saved token to fetch the next page.
Read results and data via an appropriate independent transaction/observer.
Compare against the live or snapshot mode oracle.
```

Do not use `Thread.sleep()` and conclude a specific race occurred. For mutations during snapshot creation, use barriers/latches or fault injection at controlled points so you know which transactions committed before capture.

Persistence tests need a real database and query path appropriate to the goal. A mock returning a pre-built immutable list does not prove application isolation, cursors, or caches are correct.

## 12. Operations and interpreting guarantees accurately

### 12.1. Snapshot resource limits

Bound active snapshots per actor/tenant, item count, projection size, TTL, and creation cost. Snapshots can contain sensitive data, so read permissions and deletion mechanisms must apply to both snapshot storage and any export files.

Cleanup needs an explicit protocol: expired snapshots are rejected consistently, never leaving a READY header alive while items are partially deleted and returning an empty page as a valid end. For concurrent cleanup, use proper coordination so in-flight serving requests do not observe half-deleted state.

Do not log full tokens, sensitive projections, or forbidden order details. Snapshot IDs, query fingerprints, positions, returned counts, and termination reason codes can be logged per audit policy.

### 12.2. Reports should state mode and observation point clearly

```text
Case: UPDATE-UNSEEN-ORDER-BETWEEN-PAGES
Mode: materialized snapshot, permission change requires restart
Snapshot: S-17, state READY
Initial set: A, B, C, D
Page size: 2
Page 1: A, B
Mutation: update amount of C; historical read permission unchanged; commit
Expected page 2: C, D with captured projections in S-17
Observed: C used live amount, D used captured amount
Result: FAIL — mixed value sources within the same snapshot
```

Reporting an offset drift in live mode should not be labeled a snapshot violation if the endpoint never made that commitment. Conversely, an endpoint used for reconciliation cannot simply be renamed to cursor-based and consider omissions or mixed versions solved.

In CI, separate static data tests, mutating data tests, permission change tests, and cache/infrastructure tests. Each group verifies a specific promise; passing assertions in one group do not substitute for the others.

## 13. Practice exercise

A pending-orders API has the following design:

```text
- ORDER BY updatedAt DESC, pageSize = 20.
- Token contains only the next page number and startedAt.
- Each request opens its own Repeatable Read transaction.
- totalElements is fetched from a live per-tenant cache.
- When the token expires, the server automatically returns the first page.
- Client sums amounts across pages and sends reviewedAll=true.
```

Perform the following design steps:

1. Clearly choose whether this is a live list or a snapshot list for inspecting a fixed set.
2. Construct an interleaved schedule of inserts, deletes, and `updatedAt` updates to demonstrate potential duplicates or omissions.
3. Explain why `startedAt` and per-request Repeatable Read fail to preserve the same set/values.
4. Design cursors and metadata sharing the same query semantics, without silent restarts on error.
5. Choose how to handle an order changing owner after the first page and identify all inputs to track for that choice.
6. If a snapshot is needed, specify how membership, values, ordinals, and totals are captured before publishing READY.
7. Redesign the confirmation/approval command to verify current permissions, versions, and statuses instead of trusting the `reviewedAll` flag.

Cross-page consistency is achieved when the application honors its contract on dataset, ordering, values, and permissions across the entire traversal, while clearly detecting when that contract can no longer be upheld.
