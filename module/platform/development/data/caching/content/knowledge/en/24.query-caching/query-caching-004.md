# Invalidating Query Results When Membership Changes

> **Module:** DATA_CACHING · **Chapter:** Query Caching

An online learning platform exposes `GET /api/public/courses?category=42&sort=popular&page=0&size=20`. Results are cached in Redis and Caffeine to reduce PostgreSQL query latency. When an admin **adds a course to category 42**, the service updates the database and deletes the cache entry for the **edited course**. The course-detail endpoint is accurate, yet the category listing still misses the new course; total count stays unchanged, and later pages can shift out of alignment. Conversely, when a course **leaves** a category, it keeps appearing in cached lists and users still see an ineligible item.

This is not a bug where "Redis failed to delete a key," but a **dependency identification** failure. Query results depend on **set membership**, **filter predicates**, **ordering**, **pagination**, **projection**, **visibility permissions**, and **origin data version**. A single mutation can invalidate many query results even when the mutated record **was never present in any of those cached results**.

In the **DATA_CACHING** module, we design caches to reduce latency and origin load while controlling correctness, freshness, and capacity. This lesson focuses on **invalidating query-result caches when member data changes**: determining before/after membership, choosing exact-key invalidation versus group generations, handling pages/counts/searches, publishing post-DB-commit events, preventing stale fills, and testing with Spring Cache, Caffeine, and Redis.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **object caches** from **query-result caches**; explain why evicting an object key is insufficient for lists.
2. Identify which queries have their **membership, sort position, projection, count, and aggregates** altered by a mutation.
3. Use **before and after** states to select the right query groups for invalidation.
4. Design canonical query cache keys covering tenant, filters, sort, page/cursor, locale, permission scope, and schema version.
5. Compare exact-key eviction, dependency indexes, group-wide invalidation, generation/versioned keys, and TTLs.
6. Explain the blind spot of reverse indexes that track only **rows currently present in results**.
7. Design after-commit invalidation using transactional outboxes, handling duplicate/late events and stale loaders.
8. Apply Spring Cache, Redis, and Caffeine without abusing `@CacheEvict(allEntries=true)` or extending data age in L1.
9. Measure invalidation lag, stale results, and origin QPS, and test category/pagination mutations across multiple JVMs.

## 2. How Does a Query Differ from an Object Lookup?

A detail query by ID:

~~~sql
SELECT id, title, status
FROM courses
WHERE tenant_id = :tenantId
  AND id = :courseId;
~~~

usually has a **clear dependency**: one specific course and one projection/permission policy. A list query, however:

~~~sql
SELECT id, title, popularity_score
FROM courses
WHERE tenant_id = :tenantId
  AND category_id = :categoryId
  AND status = 'PUBLISHED'
ORDER BY popularity_score DESC, id DESC
LIMIT :pageSize OFFSET :offset;
~~~

depends on both all **eligible records** and their relative ordering. A row absent from page 0 can be published, gain popularity, or switch categories and **insert itself at the head of the list**, shifting other rows onto later pages.

### 2.1. Related cache forms

| Form | Example key | Primary dependency |
| --- | --- | --- |
| Object cache | `course-public:v3:t17:735` | Projection of course 735 |
| Filtered list | `course-list:v3:t17:c42:published` | Set of courses in category |
| Sorted page | `course-page:v3:t17:c42:popular:p0:s20` | Membership **and** order |
| Count | `course-count:v3:t17:c42:published` | Number of rows matching predicate |
| Aggregate | `course-avg-rating:v2:t17:c42` | Value across the entire group |
| Search result | `course-search:v4:t17:filtersHash:page0` | Multiple attributes/filters, index |
| Permission-scoped list | `my-courses:v2:t17:viewerScope:...` | Viewer's enrollment/permissions |

**Mutating a row does not only invalidate entries containing that row.** A count entry holds no row list yet still depends on membership. A cached page 2 can become wrong even if the mutated row only lands on page 0 after the change.

### 2.2. Why is invalidation harder than read-time caching?

On reads, the query supplies all parameters to build the key. On writes, the writer only knows "course 735 moved from category 41 to 42"—it may not know which `filter + sort + page + locale` combinations are currently cached. You need **mutation → query-family mapping rules** or a sufficiently broad version/generation mechanism to avoid missed invalidations.

## 3. Modeling Membership, Projection, and Ordering

Let a query be \(Q=(T,F,S,P,L,A,V)\), where:

- \(T\): tenant and data partition.
- \(F\): filters (category, published, rating, tags, price, etc.).
- \(S\): sort order and tie-breaker rules.
- \(P\): page/size or cursor.
- \(L\): locale/projection.
- \(A\): audience/authorization scope.
- \(V\): schema/generation version.

Let \(M_Q(x)\) be the predicate "record \(x\) belongs to Q's candidate set prior to pagination." Q's output also depends on projection function \(P_Q(x)\) and ordering \(S_Q(x)\).

A mutation from \(x_{old}\) to \(x_{new}\) can:

1. Change **membership**: \(M_Q(x_{old}) \ne M_Q(x_{new})\).
2. Preserve membership yet change **sort position**: sort key changes.
3. Preserve membership/order yet change **projection**: displayed title or label changes.
4. Change **aggregation**: rating, sum, count, min/max depending on formula.
5. Change **permission scope**: row still exists, but the viewer loses access.

### 3.1. Conceptual invalidation rule

~~~text
affected(Q, mutation):
    oldMember = matches(Q.filter, mutation.before)
    newMember = matches(Q.filter, mutation.after)

    if oldMember != newMember:
        return true  # membership gained/lost

    if oldMember and newMember:
        if relevantSortFieldChanged(Q, before, after):
            return true
        if relevantProjectedFieldChanged(Q, before, after):
            return true
        if relevantAggregateInputChanged(Q, before, after):
            return true
        if relevantAccessScopeChanged(Q, before, after):
            return true

    return false
~~~

This condition is **conservative**: a sort-field edit might not shift the row out of its cached page, yet invalidating remains safe. Optimizing to evict fewer entries requires proving specific pages/aggregates did not change, and that proof is usually very expensive under concurrent writes.

### 3.2. Total membership and page membership are not the same

A row may stay inside `category=42 AND status=PUBLISHED`, yet climb from rank 50 to rank 3 when `popularity_score` rises. Membership of **the entire query** did not change; membership of **page 0, page 1, and page 2** did. Therefore, you cannot check filter predicates alone and conclude invalidation is unnecessary.

## 4. Mutation → Affected Query Result Matrix

| Mutation | Object cache | Filter/list | Sorted page | Count | Aggregate |
| --- | --- | --- | --- | --- | --- |
| CREATE published course in category 42 | New entry | **Adds member** | Can shift multiple pages | **+1** | Depends on aggregation |
| DELETE course in category 42 | Delete object | **Removes member** | Can shift multiple pages | **−1** | Depends on aggregation |
| MOVE category 41 → 42 | Update object | **Removes from 41, adds to 42** | Both groups | −1 in 41, +1 in 42 | Both groups |
| DRAFT → PUBLISHED | Update object | Added to public queries | Shifts pages | +1 in matching groups | May change |
| PUBLISHED → DRAFT | Update object | Removed from public queries | Shifts pages | −1 | May change |
| Change `popularity_score` | Update object | Membership unchanged | **Can change order/pages** | Unchanged if `COUNT(*)` only | May change if dependent on score |
| Change `title` | Update object | If searching by title: **can change membership** | Can change if sorted by title | Usually unchanged if filter unchanged | Depends on aggregate |
| Change `description` | Update object | Full-text search can change membership | Search rank may change | May change | Depends |
| Add tag | Update object | Old/new tag-filtered queries | May change | May change | May change |
| Change enrollment permission | Public object may stay same | **User-specific lists** | User-specific pages | Enrolled course count | Progress/permission aggregates |
| UPDATE unrelated audit field | Depends on projection | May stay unchanged | May stay unchanged | Unchanged | Unchanged |

**Do not blindly wipe the entire query cache on every UPDATE.** That easily triggers origin load storms. Equally, never assume "updating one row only deletes its object key"; base decisions on **the fields each query actually depends on**.

### 4.1. "Membership change" is broader than INSERT/DELETE

At the database layer, a row may keep existing with the same primary key, yet transitioning `status=DRAFT` to `status=PUBLISHED` creates a **new member of the public set**. Updating tags, categories, active flags, start/end timestamps, soft deletes, and ACL memberships all behave the same way.

### 4.2. Time itself changes membership

If a query includes `publish_at <= NOW()` or `expires_at > NOW()`, membership changes **with zero DB UPDATEs at that instant**. Relying solely on DB change events is insufficient: you need boundary-aligned TTLs, scheduled transition events, time-bucket keys, or re-querying. Align clocks/UTC and clock-skew handling with the contract.

## 5. Walkthrough Example: Moving a Course from Category 41 to 42

Before mutation:

~~~text
Course 735:
  tenantId       = 17
  categoryId     = 41
  status         = PUBLISHED
  popularity     = 920

Cache:
  category-page:t17:c41:popular:p0:s20 -> contains course 735
  category-count:t17:c41              -> 83
  category-page:t17:c42:popular:p0:s20 -> lacks 735
  category-count:t17:c42              -> 120
~~~

After transaction:

~~~text
Course 735:
  categoryId     = 42
  status         = PUBLISHED
  popularity     = 920
~~~

Groups to consider:

~~~mermaid
flowchart LR
    W["UPDATE course 735: c41 -> c42"] --> Object["Evict object 735"]
    W --> Old["Invalidate query group c41"]
    W --> New["Invalidate query group c42"]
    Old --> OldPage["List / sorted pages / count c41"]
    New --> NewPage["List / sorted pages / count c42"]
    W -.-> Search["Search / tag / permission scopes if dependent"]
~~~

Deleting only `course:735` may fix object lookups while `category-page:c41` still shows 735, `category-page:c42` still omits 735, and both counts are wrong. Invalidating only **category 42** leaves category 41 wrong. You need **before and after** states to cover both sides.

### 5.1. Not just the page holding the row

Suppose category 42 has 120 results, page size 20, sorted by popularity. Inserting course 735 at position 3:

~~~text
Before:
  page0 = [A, B, C, D, ..., T]
  page1 = [U, V, ..., AN]

After:
  page0 = [A, B, 735, C, ..., S]
  page1 = [T, U, V, ..., AM]
~~~

Boundary rows get pushed to the next page. Deleting page 0 **is not enough** if page 1 stays cached. With offset pagination, an insert/delete near the front can affect **every subsequent page**. A simpler, more accurate approach is usually **invalidating the category's entire query family/generation**, rather than hunting for "the page containing course 735."

### 5.2. Counts and the last page

Adding one item changes `COUNT(*)`, can increase total pages, or flip `hasNext`. A cached last page reporting `hasNext=false` is also membership-dependent; array items are not the only data needing invalidation.

## 6. Key Identity of a Query Result

The cache key must represent **every parameter affecting the result**:

~~~text
course-page:v4:
  tenant=17:
  category=42:
  status=published:
  locale=vi:
  sort=popularity-desc,id-desc:
  page=0:
  size=20:
  audience=public
~~~

Line breaks above are for readability; the actual Redis key is a canonicalized string/binary value. Normalized filters/sorts may be hashed, while keeping namespace/tenant/schema clear.

### 6.1. Inputs requiring normalization

- `tenantId`, region, audience, and permission scope.
- Filters: status, category, tag IDs (does ID set order matter or not?), ranges, search terms.
- Sort: fields, directions, tie-breakers, null ordering, collation.
- Page: page index/size or cursor, plus snapshot token if used.
- Locale, timezone, currency, projection, and schema version.
- Visibility flags, such as `includeDrafts` restricted to admins.

### 6.2. Example of two equivalent filters

~~~text
?tags=3,7&status=PUBLISHED
?status=PUBLISHED&tags=7,3
~~~

If `tags` is an **unordered set**, both requests should canonicalize to the same query identity. If it is an ordered full-text query string or carries distinct operators, tokens must not be sorted arbitrarily. Normalization is a **query contract**, not mere string manipulation.

### 6.3. Do not use raw SQL as a default cache key

Raw SQL can vary in whitespace, bind-parameter order, or formatting despite identical semantics, and may embed sensitive data. An SQL hash does not guarantee inclusion of tenant/role/locale. Prefer a **typed query DTO + canonical key factory**, versioned when the contract changes.

### 6.4. Keys and invalidation groups must align

If read keys include `tenant=17:category=42` while invalidation events carry only `category=42`, group-level deletion without tenant risks cross-tenant wipes or ambiguity. Every group/dependency token must carry full **tenant and query family**.

## 7. Common Invalidation Strategies

| Strategy | Idea | Pros | Cons |
| --- | --- | --- | --- |
| Exact-key eviction | Delete known query keys | Minimal over-eviction | Writers rarely know all cached pages/filters/queries |
| Reverse dependency index | Row/group → dependent keys | Targeted | Index needs maintenance, has races, misses queries that didn't previously match the row |
| Group-wide eviction | Delete all queries in a group | Easier to get right | May require `SCAN`/mass deletes, cold misses |
| Group generation | Bump group version; new keys carry new generation | No hot mass-purge needed | Old keys occupy RAM until TTL; generation distribution/consistency |
| TTL-only | Let entries expire naturally | Simple | No immediate freshness guarantee; stale up to TTL |
| Event-driven targeted invalidation | Mutation events compute affected groups | Domain-explicit, async scalable | Late/duplicate/lost events if non-durable |
| Write-through materialized view | Update derived data on the write path | Fast reads | Atomicity, sort/page/index complexity |

No single strategy is universally optimal. Commonly:

1. **Exact-key** for object caches or queries with narrow dependencies.
2. **Generation per group** for lists/pages/counts with many filter/sort parameters.
3. **Fallback TTL** to bound age and clean old-namespace clutter.
4. **Outbox/events** for reliable cross-instance invalidation.

## 8. Exact-Key Eviction: Effective When Keys Are Known

Example:

~~~text
Evict course-public:v4:t17:id735
Evict course-count:v3:t17:category41
Evict course-count:v3:t17:category42
~~~

If a query has only one count key per category and the writer knows old/new categories, this is simple. With:

~~~text
category-page:t17:c42:sort=popular:p0:s20
category-page:t17:c42:sort=newest:p0:s20
category-page:t17:c42:sort=popular:p1:s20
category-page:t17:c42:status=published:tag=7:p0
...
~~~

the writer cannot easily enumerate **which filter/page combinations are cached**. Maintaining a separate index of active query keys is possible, at the cost of index storage, expiry/updates, and registration-vs.-invalidation races.

### 8.1. Eviction is not query re-evaluation

`DEL key` or `Cache.evict(key)` only removes a cached copy. It does not recompute the query or ensure subsequent reads see a fresh enough snapshot. You need an origin consistency policy, especially with lagging read replicas.

### 8.2. Over-broad eviction has a price too

If every course title edit clears all query caches across every category and tenant, Redis hit ratios plummet and PostgreSQL absorbs waves of `SELECT`s. **Correct yet overly broad** invalidation can breach latency/cost SLOs; measure affected keys/groups to tune scope.

## 9. Why a Row → Cached Query Keys Reverse Index Is Not Always Enough

One design:

~~~text
query result Q1 = [course 1, course 2, course 3]
index:course:1 = {Q1}
index:course:2 = {Q1}
index:course:3 = {Q1}
~~~

When course 2 changes, looking up `index:course:2` finds `Q1` to invalidate. Yet when **course 4—not previously in Q1—** is updated to match Q1's filter, `index:course:4` **does not contain Q1**, even though Q1 must change because course 4 **will become a member**.

### 9.1. The "new member invisible to reverse index" trap

~~~text
Q: status=PUBLISHED AND category=42
Cached Q: [A, B, C]
Course X currently has status=DRAFT, category=42 so it is absent from Q.
Index row X -> Q: does not exist.
X flips DRAFT -> PUBLISHED.
Q becomes stale, yet the row-to-result index fails to locate Q.
~~~

**Consequence:** tracking only rows appearing in results fails to catch rows **newly becoming members**. You need **predicate/filter-group dependencies**, a query registry, or appropriate generations.

### 9.2. Two complementary approaches

1. **Predicate registration:** cached queries register under groups/attributes mutations can impact (category, status, tag, tenant). Requires modeling positive/negative membership and exact invalidation.
2. **Scope generation:** every query in category 42 includes category 42's generation. Flipping a row from DRAFT to PUBLISHED bumps the generation; both queries that held the row and those that never did switch to new keys.

### 9.3. Reverse indexes also suffer TTLs and races

If a query value expires by TTL while its index entry remains, the index accumulates garbage. If the index expires before the query, invalidation misses it. If a loader registers a dependency **after** a writer invalidates, the loader can put stale data. Registration, puts, and version checks need a proper protocol; never treat a Redis Set as an inherently consistent dependency graph just because it lives in Redis.

### 9.4. Do not build an unbounded index

A row appearing in 100,000 search/page variants can inflate the index beyond the cache itself. Bound cardinality, TTLs, and query families, and consider group generations when variant counts become unmanageable.

## 10. Group Generation: Invalidate Without Immediate Deletion

For category 42 listings, maintain a **generation token** for the scope:

~~~text
group-generation:course-public:t17:category42 -> 19
~~~

Query keys embed the generation:

~~~text
course-page:v4:t17:c42:g19:popular:p0:s20
course-count:v4:t17:c42:g19
~~~

When category 42 membership changes, bump the generation to 20. New readers fetch the current generation and only query `g20` keys; `g19` keys become **orphaned, unreachable**, and expire by TTL.

~~~mermaid
sequenceDiagram
    participant W as Writer / event consumer
    participant G as Generation store
    participant R as Query reader
    participant Cache as Redis/Caffeine result cache
    W->>G: bump category 42 generation: 19 -> 20
    R->>G: get current generation
    G-->>R: 20
    R->>Cache: GET query:t17:c42:g20:...
    Cache-->>R: MISS
    R->>R: Execute query from appropriate source
    R->>Cache: PUT new result under g20, TTL bounded
~~~

### 10.1. Why do generations fit pages and filters?

You do not need to track which pages, sorts, or sub-filters are cached **as long as every query depending on that group embeds its generation**. When the group changes, all stale entries lose lookup reachability at once.

### 10.2. Generations must genuinely be consulted on every read

If a JVM caches `generation=19` in Caffeine L1 for 60 seconds, after a writer bumps g20 in Redis, that JVM still reads g19 keys. Generation lookups/fan-out must satisfy the freshness contract: do not blindly cache generations longer than allowed staleness.

### 10.3. Generation tokens must never accidentally "wrap back"

If Redis loses the generation key and the system reinitializes it to `1`, old `g1` result keys still within TTL can resurrect. You need:

- Durable monotonic epochs/versions or non-colliding new-generation tokens.
- Restore/failover/reseed procedures that never reuse past generations.
- Independent namespace/schema versions when deployments alter query contracts.
- Generation visibility aligned with consistency requirements.

Redis `INCR` gives atomic per-node bumps, yet **does not turn Redis into a durable transaction log of DB mutations** or solve delayed events. For strong correctness, generations may need anchoring to authoritative DB versions/transaction sequences.

### 10.4. Old keys still consume capacity

Versioned keys do not erase `g19` immediately, requiring **bounded TTLs**, memory budgets, admission/eviction policies, and monitoring of namespace churn. If hot categories bump generations too rapidly, continuous churn turns the cache into **perpetual misses**; tune group granularity or selectivity.

## 11. Choosing Generation Granularity

### 11.1. Too coarse: one generation for the whole tenant

~~~text
generation:all-courses:tenant17
~~~

Any course edit forces **every course query for tenant 17** to miss, even unrelated categories. Correct against staleness, yet liable to wreck hit rates and costs under heavy writes.

### 11.2. Too narrow: only a single course's version

~~~text
generation:course:735
~~~

A query about to include course 735 **does not yet know ID 735**, so it cannot embed 735's generation in Q's key. A `[1,2,3]` result misses mutations bringing row 735 into the set. Per-object versions cannot represent **set-wide membership**.

### 11.3. Balanced: by tenant + category + query family

~~~text
generation:course-public:t17:category42
generation:course-search:t17:tag7
generation:my-courses:t17:userScopeXX
~~~

However, if a search combines `category=42 AND tag=7`, determine which generations represent changes across **both dimensions**. You can embed both category and tag generations, or use a broader guaranteed-covering group. Verify the dependency graph **for both before and after mutations**.

### 11.4. Queries spanning multiple groups

A `category IN (41,42)` query may depend on both generations:

~~~text
Q key = hash(normalizedFilter, sort, page,
             gen(category41), gen(category42))
~~~

If the group count grows too high, reading hundreds of generations per GET erases cache gains. Fall back to a **broader generation** per tenant/query family, or use a query registry/materialized view sized appropriately. Never optimize invalidation granularity while ignoring Redis round trips.

## 12. Before and After: Identifying Old and New Groups

A bare `CourseUpdated(id=735)` event lacks the old category. Writers must capture **before state and after state** or emit a transaction event with sufficient dependency fields.

~~~json
{
  "eventId": "evt-7291",
  "tenantId": 17,
  "courseId": 735,
  "old": {
    "categoryId": 41,
    "status": "PUBLISHED",
    "tags": [3, 7],
    "popularity": 920
  },
  "new": {
    "categoryId": 42,
    "status": "PUBLISHED",
    "tags": [3, 7],
    "popularity": 920
  },
  "sourceVersion": 43
}
~~~

This event drives invalidation for both category 41 **and** 42. The payload is illustrative; real systems must avoid exposing sensitive fields, maintain schema versioning, ensure sequence/dedup, and send only dependency-relevant fields.

### 12.1. CREATE and DELETE

~~~text
CREATE:
    before = absent
    after  = new row
    invalidate groups matching after

DELETE:
    before = old row
    after  = absent
    invalidate groups matching before

UPDATE:
    before = old row
    after  = new row
    invalidate union of affected old/new groups
~~~

### 12.2. Soft delete and hidden statuses

Changing `deleted_at` from null to a timestamp acts like DELETE **for queries returning only active rows**, even though the DB row stays. Switching permissions from public to private must evict the row from public queries; evaluate sensitivity before letting TTL handle it.

### 12.3. Do not compute events solely from request payloads

`PATCH categoryId=42` does not reveal that the previous category was 41 unless supplied. Obtain old state inside the transaction from the authoritative source or via DB CDC with full before/after semantics. If concurrent writes desynchronize before/after, events can bump the wrong groups.

### 12.4. Avoid TOCTOU when reading old state

~~~text
T0 Writer A SELECTs category=41, no lock/version.
T1 Writer B UPDATEs category=43 and commits.
T2 Writer A UPDATEs category=42 and commits.
~~~

If A's event relies on snapshot 41 read before B set 43, invalidation for category 43 may be missed. To emit accurate ordered before/after pairs, use transaction isolation/row locking or optimistic versioning/CAS and emit events from the actual committed mutation state.

## 13. Algorithm for Computing Affected Groups

Before implementing, enumerate **supported query families** rather than trying to interpret arbitrary dynamic SQL uncontrollably.

~~~text
affectedScopes(change):
    scopes = set()

    for snapshot in [change.before, change.after]:
        if snapshot exists:
            scopes.add(("course-object", snapshot.tenantId, snapshot.id))

            if snapshot.status == PUBLISHED:
                scopes.add(("public-category", snapshot.tenantId, snapshot.categoryId))
                for tag in snapshot.tags:
                    scopes.add(("public-tag", snapshot.tenantId, tag))

            if snapshot.ownerId exists:
                scopes.add(("owner-courses", snapshot.tenantId, snapshot.ownerId))

    if sortFieldsChanged(change):
        scopes.addAll(sortDependentScopes(change.before, change.after))

    if projectionFieldsChanged(change):
        scopes.addAll(projectionDependentScopes(change.before, change.after))

    if permissionFieldsChanged(change):
        scopes.addAll(permissionDependentScopes(change.before, change.after))

    return deduplicate(scopes)
~~~

This pseudocode illustrates **conservative union computation**. Production systems need:

1. Distinct query families by status, filters, search index, time, and audience.
2. Coverage for combined-filter queries (category + tag + price).
3. Zero group scopes missing tenant/region.
4. Monitoring of scopes emitted per event and fan-out caps.
5. Broader fallback groups when dependencies are underspecified.

### 13.1. False positives vs. false negatives

- **False positive invalidation:** evicting a query that did not actually change → lowers hits, increases DB QPS.
- **False negative invalidation:** keeping a query that is now wrong → staleness / correctness violation.

For eventual public data, minor false positives are acceptable to prevent false negatives. For permissions, finances, or availability-critical data, false negatives cause security or business bugs. Design first to **never miss affected groups**, then refine via measurements.

## 14. Sort, Pagination, and Aggregates: Why Deleting One Page Usually Fails

### 14.1. Offset pagination

~~~sql
SELECT id
FROM courses
WHERE category_id = 42 AND status = 'PUBLISHED'
ORDER BY popularity DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

This is page 2 (zero-based) at offset 40. Inserting a row at position 5 shifts indexes from position 5 onward; page 2 changes even though the new row never sits directly on page 2. Invalidation based on "finding which cached page contains the mutated row" misses it.

### 14.2. Keyset/cursor pagination

Keyset pagination:

~~~sql
SELECT id, popularity
FROM courses
WHERE category_id = 42
  AND status = 'PUBLISHED'
  AND (popularity, id) < (:cursorPopularity, :cursorId)
ORDER BY popularity DESC, id DESC
LIMIT 20;
~~~

is generally more stable than offset under head inserts, yet **is not immune to invalidation**: rows can cross cursor boundaries, sort scores shift, and membership changes within result windows. Query keys need cursor/order and correctness policies. If cross-page snapshots are required, use snapshot tokens/MVCC or matching API contracts—not TTL alone.

### 14.3. Deterministic ordering

If `ORDER BY popularity DESC` has ties in popularity without a tie-breaker, re-querying can return rows in varying orders across pages. Adding `id DESC` stabilizes ordering, yet **does not prevent membership changes** or replace invalidation.

### 14.4. Count, `hasNext`, and facets

JSON output:

~~~json
{
  "items": ["courseA", "courseB"],
  "total": 83,
  "hasNext": true,
  "facetCounts": {"tag7": 31, "tag8": 12}
}
~~~

Every field can depend on membership. Deleting only the `items` cache while keeping `total/facetCounts` cached yields a self-contradictory response. Apply dependencies/invalidation to the **entire envelope** or manage components under coherent versions/snapshots.

### 14.5. Aggregates do not always change only with count

Changing a course's `rating` leaves `COUNT(*)` unchanged while changing `AVG(rating)`, `SUM(rating)`, or rating sorts. Invalidation must track **all input fields of an aggregate**, not just added/removed events.

## 15. Transaction Boundary: Invalidate After DB Commit

A broken sequence:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant Redis as Query cache
    participant R as Reader
    W->>Redis: DEL query category 42 before commit
    R->>Redis: MISS
    R->>DB: SELECT (sees old state)
    DB-->>R: Old members
    R->>Redis: Cache old result
    W->>DB: COMMIT new state
    Note over Redis: Query cache holds old result until TTL
~~~

**Pre-commit eviction** lets a reader cache the old result right before the writer commits, turning the newly cached value stale. Even with post-commit eviction, another loader that read an older snapshot can still cause a **stale fill**.

### 15.1. Transactional outbox

~~~text
BEGIN DB TRANSACTION
  SELECT old row/version with appropriate isolation/locking
  UPDATE courses ... -> new row/version
  INSERT outbox CourseChanged(eventId, before, after, sourceVersion)
COMMIT

Outbox publisher reads COMMITted event
  -> publish to invalidation consumers
  -> bump affected group generations / evict exact keys
  -> invalidate Caffeine L1 across instances
  -> log ack, retry, dedup, reconcile on failures
~~~

The intent to publish is recorded **in the same DB transaction** as the update, so if the writer crashes after commit, the publisher still delivers it. Even so, events can arrive **late**, duplicated, or out of order. Outboxes **do not eliminate the staleness window** between commit and invalidation; measure lag and satisfy freshness contracts.

### 15.2. `@TransactionalEventListener` `AFTER_COMMIT`

Spring provides `@TransactionalEventListener(phase = AFTER_COMMIT)` to run callbacks post-commit in appropriate configurations. It is convenient for local or best-effort invalidation, yet in-JVM callbacks **lack transactional outbox durability** if the process crashes post-commit before publishing. When durability and multi-instance delivery matter, use outbox/CDC or mechanisms with retries and idempotency.

### 15.3. `@CacheEvict` after-method is not after-commit

`@CacheEvict(beforeInvocation=false)` typically evicts after the method returns per the interceptor. When wrapped by `@Transactional`, Spring interceptor ordering can execute eviction **before the transaction commits**. Never equate "after method" with "after commit"; write integration tests and design explicit transaction boundaries.

## 16. Event Delivery: Idempotence, Ordering, and Gaps

Suppose category 42 sees multiple mutations:

~~~text
Event E101: add course A
Event E102: delete course B
Event E103: change popularity of course C
~~~

With **generation bumps**, duplicate event processing often only causes extra cache misses, though it can raise QPS; with explicit version tracking, duplicates should be deduplicated.

### 16.1. Event deduplication

~~~text
eventId = stable UUID/transaction id
consumer:
    if alreadyProcessed(eventId):
        ack
    else:
        applyInvalidation(event)
        persistDedupOrAdvanceWatermark(eventId)
        ack
~~~

Running "check processed" and "bump generation" across two systems without atomicity still leaves a **crash window**. Design practical idempotent protocols (e.g., events carry monotonic target versions, Redis script atomically max-updates + deduplicates per scope) or accept bounded duplicate bumps alongside TTLs and metrics.

### 16.2. Bump using `sourceVersion` instead of unbounded counting

One option uses a **per-group monotonic revision** from an authoritative DB or event stream:

~~~text
current group version = 105
late event.version=104 arrives -> do not lower version
event.version=106              -> advance to 106
~~~

Never run `SET version=104` after already processing 105; if readers start hitting old `g104` keys, stale resurrection occurs. When event sequences are only **per-row** rather than **per-group**, you cannot treat different rows' versions as a category total order: design explicit group revisions/epochs or event ordering protocols.

### 16.3. Redis `INCR` and durable truth

~~~redis
INCR query-gen:course-public:t17:category42
~~~

`INCR` is atomic in Redis for that key and works when consistency policies permit. However, if DB commit succeeds and Redis/consumer fails, the generation stays unchanged; if Redis loses state or fails over, you need restore/replay/reseed policies. Never treat `INCR` as sharing a transaction with PostgreSQL.

### 16.4. Outbox backlog and repair

When queues back up, query caches can keep serving stale results. You need:

- Lag metrics/alerts by `sourceVersion`/commit timestamp.
- Fallback TTLs matching freshness SLOs.
- Temporary cache bypass for overly dirty scopes if reliably detectable.
- Idempotent event replay and reconciliation against DB revisions.
- Never "ack success" merely because a task was enqueued without ensuring recoverability.

## 17. Stale Fill: Old Loader Appears After Invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as DB / replica
    participant W as Writer W
    participant G as Generation store
    participant Cache as Result cache
    A->>G: GET generation 19
    G-->>A: 19
    A->>DB: SELECT old query result (pre-commit snapshot)
    W->>DB: COMMIT new membership
    W->>G: bump generation 20
    DB-->>A: Old result
    A->>Cache: SET result under key g19
    Note over Cache: If readers only use g20, g19 is never reused
~~~

In a versioned-key architecture, if **all readers fetch the new generation** before looking up results and reject older generations, loader A writing under `g19` creates an orphan entry that **cannot pollute `g20`**. That is a strength of generations, with caveats.

### 17.1. Never publish to the new generation using an old-snapshot result

A bug:

~~~text
Loader A starts under g19, reads old result.
Writer bumps g20.
Loader A re-reads generation g20 and PUTs old result under key g20.
=> Stale fill into the new generation.
~~~

Readers/loaders must **bind results to the generation used to initiate the load**, and verify snapshot/source revision freshness before writing. Never grab "the latest generation at put time" for a previously computed result.

### 17.2. Double-checking generation

Pseudocode:

~~~text
gBefore = readCurrentGeneration(scope)
result, sourceSnapshotVersion = executeQuery()
gAfter = readCurrentGeneration(scope)

if gBefore != gAfter:
    doNotPublishOldResult()
    retryOrReturnAccordingToConsistencyPolicy()
else:
    publishUnderGeneration(gBefore, result, sourceSnapshotVersion)
~~~

**This is not an atomic consistency guarantee**: a writer can bump generation **after `gAfter` is read yet before `put`**; writing under `gBefore` remains safe only if readers insist on the new generation, though readers holding `gBefore` could still hit it. Furthermore, invalidation events can arrive late after DB commit; `gBefore == gAfter` **does not prove** the origin result caught up with the commit.

### 17.3. Use source watermarks when business needs strong reads

If a request carries `requiredMinVersion=43` or permissions were just revoked, verify `sourceVersion`/commit watermarks at the authoritative path; eventual Redis generations do not replace security or read-your-writes. Bypass the cache or accept envelopes only if they meet the required revision.

### 17.4. Caffeine L1 boundaries

If JVM A caches `generation=19` for 60 seconds while JVM B bumps g20, A may still look up g19. Fan-out, short generation TTLs, origin/authoritative version checks, or stricter policies must align with freshness SLOs. Redis `DEL`/`INCR` does not automatically clear Caffeine L1.

## 18. TTL, Freshness, and Memory Budget

TTL is a **fallback safety net**:

~~~text
source commit change
  -> after-commit invalidation/group bump expected promptly
  -> if events are late/lost, TTL caps staleness per policy
  -> old generations expire naturally rather than occupying RAM forever
~~~

TTL alone is not **fast enough** for every contract. For revocation-, financial-, or authorization-sensitive queries, even seconds of staleness may be unacceptable; check current permissions/versions or disable caching for those responses.

### 18.1. TTL by query family

| Query family | Illustrative hypothetical TTL | Reason |
| --- | --- | --- |
| Public category page | 60 seconds | Eventual consistency |
| Public search result | 20 seconds | Rankings shift quickly |
| Course counts/facets | 15 seconds | Hit by many mutations |
| Admin draft list | 5 seconds or bypass | Needs near-immediate updates |
| Enrollment/permission list | Uncached or very tight | Security freshness |
| Old generation result | Bounded value TTL | Passive cleanup |

**Do not treat example numbers as default SLOs.** Measure shared reuse, origin QPS, query cost, and freshness requirements.

### 18.2. TTL jitter

If 10,000 query keys share an exact 60-second TTL from batch warm-up, they expire together and hammer the DB. Small jitter spreads expirations without fixing broken invalidation dependencies. Never let jitter extend TTL past the **hard freshness deadline**.

### 18.3. Version churn causing cache misses

If category 42 sees 50 updates per second and every update bumps generation, category query keys become obsolete before getting any hits. Measure `generation_bumps/s`, writes/s, hit rate, and origin load. Consider coarse TTLs, batching/coalescing invalidations within an **allowed staleness window**, or materialized read models instead of continuously hammering the DB.

### 18.4. Hard deadlines across L2/L1

A Redis result loaded at T0 hard-expires at T0+60s. Caffeine L1 reading from Redis at T0+55s must not grant another 30s and serve until T0+85s. Carry `loadedAt`/`hardExpiresAt` or cap remaining TTL and validate on hits where required.

## 19. Spring Cache: What It Can and Cannot Do

A simple query facade example:

~~~java
@Service
public class CourseQueryFacade {
    private final CourseQuerySource source;

    @Cacheable(
        cacheNames = "coursePagesV4",
        key = "@queryKeyFactory.canonicalPageKey(#request)",
        unless = "#result == null"
    )
    public CoursePage findPublic(CoursePageRequest request) {
        return source.loadPage(request);
    }
}
~~~

`@Cacheable` works well when:

- Canonical cache keys cover every input affecting the response.
- Freshness contracts are simple and provider TTLs suffice.
- Exact-key or group invalidation mechanisms exist outside the annotation.
- Calls route through the Spring proxy and results are genuinely cacheable.

### 19.1. Exact-key `@CacheEvict` does not discover all query keys

~~~java
@CacheEvict(
    cacheNames = "coursePagesV4",
    key = "@queryKeyFactory.canonicalPageKey(#request)"
)
public void evictOnePage(CoursePageRequest request) { }
~~~

This annotation evicts **a single key** from a pre-known request. When a course switches groups, writers rarely know every cached filter/sort/page; exact-key eviction without a registry or group generation misses entries.

### 19.2. `@CacheEvict(allEntries=true)` can be too broad

~~~java
@CacheEvict(cacheNames = "coursePagesV4", allEntries = true)
public void clearAllCoursePages() { }
~~~

In Redis, clearing an entire cache name may scan/delete vast keys depending on `CacheManager`/`RedisCacheWriter` configuration; providers may use `KEYS` or `SCAN` depending on strategy and version. Even with `SCAN`, mass purges can overload Redis/DB. Never run `allEntries=true` on every single course UPDATE.

### 19.3. `condition`/`unless` do not replace membership invalidation

`condition` governs lookup before the method; `unless` vetoes put after a result. A cache hit **skips method execution**, so `unless` never inspects cached results. Neither knows that list membership changed after a DB transaction.

### 19.4. Spring proxy / self-invocation

~~~java
public CoursePage fromSameBean(CoursePageRequest request) {
    return this.findPublic(request); // Spring proxy mode: typically bypasses @Cacheable
}
~~~

Self-invocation skips the annotation; hit/miss tests must invoke via the Spring bean/proxy. With a dedicated query cache service, explicit control flow is often clearer.

### 19.5. `CompositeCacheManager` does not automatically create L1/L2

`CompositeCacheManager` picks one `Cache` by name across managers; it **does not automatically** perform Caffeine L1 miss → Redis L2 hit → fill L1. For two-tier pipelines, build a decorator/adapter or specialized cache implementation and verify TTL/eviction/invalidation across both layers.

## 20. An Explicit Query Cache Service Design

When generations and `sourceVersion` are required, an explicit service is clearer than stuffing logic into SpEL.

~~~java
public record CoursePageRequest(
    long tenantId,
    long categoryId,
    String status,
    String sort,
    int page,
    int size,
    String locale
) {}

public record QueryEnvelope(
    CoursePage page,
    long groupGeneration,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

public interface QueryGenerationPort {
    long current(long tenantId, long categoryId);
}

public interface CoursePageCachePort {
    Optional<QueryEnvelope> get(String canonicalKey);
    void put(String canonicalKey, QueryEnvelope entry, Duration ttl);
}

public interface CoursePageSourcePort {
    QuerySnapshot<CoursePage> load(CoursePageRequest request);
}
~~~

`QuerySnapshot<CoursePage>` is an illustrative DTO containing the page and source revision/snapshot metadata; define it for real projects. Never define revision as `MAX(course.sourceVersion)`, since newly inserted rows **were absent from prior results**; revisions must reflect changes to the **entire dependency set/query scope**, not just returned rows.

### 20.1. Read-path pseudocode

~~~text
getPage(request, caller):
    authenticateAndAuthorize(caller, request.tenantId)
    normalized = canonicalize(request)
    scope = groupScope(normalized)

    if requiresStrongFreshness(caller, normalized):
        return queryAuthoritativeSource(normalized)

    generation = generationStore.current(scope)
    key = queryKey(normalized, generation)

    entry = resultCache.get(key)
    if entry != null
       and entry.groupGeneration == generation
       and notHardExpired(entry)
       and meetsRequiredSourceRevision(entry, caller):
        return entry.page

    # Use single-flight/bulkhead to limit duplicate loads.
    snapshot = source.load(normalized)
    nowGeneration = generationStore.current(scope)

    if nowGeneration != generation:
        doNotPublish(snapshot, oldGeneration=generation)
        return retryOrFailAccordingToFreshnessPolicy()

    if snapshot.revisionIsTooOldFor(normalized, caller):
        return CONSISTENCY_NOT_SATISFIED

    envelope = new QueryEnvelope(
        snapshot.page, generation, snapshot.scopeRevision,
        snapshot.loadedAt, hardDeadline(snapshot))

    cache.put(key, envelope, remainingAllowedTtl(envelope))
    return envelope.page
~~~

**Note:** double-checking generation does not replace transactional consistency: invalidation events can trail commits, and concurrent writers can mutate between check and put. Combine generation-key isolation with reliable group revisions; for strong reads, bypass or validate against the authoritative origin. `remainingAllowedTtl` must also be bounded by configured TTL and the hard deadline.

### 20.2. Never key only by page index while omitting sort

~~~text
Wrong: course-page:t17:category42:page0
Right: course-page:v4:t17:category42:published:popular-desc,id-desc:g20:p0:s20:vi
~~~

Even an accurate key is not enough: when category membership changes, all `g19` keys must stop being used.

### 20.3. Java/Redis implementations belong in adapters

Application logic need not call `StringRedisTemplate.opsForValue()` inline in every branch. A Redis adapter handles `GET`/`SET ... EX`, codecs/schemas, key prefixes, timeouts, version/generation checks, and observability. A Caffeine adapter handles `maxSize`/TTLs, local coalescing, and fan-out.

## 21. Distinguishing Source of Truth, Read Replicas, and Query Snapshots

A cached page of 20 courses may load from a single database snapshot transaction. If an API fetches `items` from one query and `count` from another at unsynchronized moments, the response can contradict itself.

### 21.1. Consistent reads within one response

When business requires `items` and `total` to agree:

- Run both queries inside an appropriate read transaction/snapshot.
- Or use a query/window/derived read model designed for consistency.
- Or explicitly expose eventual consistency without promising snapshot-matched counts and pages.

Cache envelopes should record the appropriate snapshot/source revision, not merely the timestamp when the app received the response.

### 21.2. Replica lag prolongs cache staleness

~~~text
T0 Writer COMMITs course move c41 -> c42 on primary.
T1 Invalidation bumps g20.
T2 Loader g20 reads replica still at pre-T0 snapshot.
T3 Loader caches old-members page under key g20, TTL 60s.
~~~

This is a **stale fill inside the new generation** even though the loader did not mistakenly write to `g19`. Bumping generations does not instantly update replicas. Solutions require source revision watermarks/minimum replay positions or primary reads for post-commit data; cache fills can be deferred until replicas catch up. Otherwise, fail or bypass caching per the consistency contract.

### 21.3. A row's source version differs from a group's revision

`MAX(version)` over 20 returned rows **fails to detect** a newly published course missing from the result due to replica lag; revisions should cover **membership changes of the group/query family**, not just present rows. Without group revisions, define acceptable lag via TTL/eventual semantics and never claim strong freshness guarantees.

## 22. Caffeine L1, Redis L2, and Post-Invalidation Stampedes

~~~mermaid
flowchart LR
    API["Spring Boot instances"] --> L1["Caffeine L1"]
    L1 -->|"Miss"| L2["Redis L2"]
    L2 -->|"Miss"| DB["PostgreSQL"]
    Event["MembershipChanged event"] --> Gen["Bump group generation"]
    Gen --> L1
    Gen --> L2
~~~

Bumping `c42`'s generation can cause hundreds of query variants to miss Redis and Caffeine simultaneously. On a hot filter/page receiving 5,000 req/s, multiple JVMs can hammer the DB concurrently.

### 22.1. Protecting the origin

- **Local single-flight** via Caffeine `Cache.get(key, loader)` or `AsyncLoadingCache`.
- **Bounded concurrency** for DB/Elasticsearch/read models, with timeouts and bulkheads.
- **Distributed coordination** for hot keys when truly needed; leases/locks require owner tokens, expiry, and fencing without causing deadlocks or overload.
- **Prewarming** hot queries post-cutover if origin has capacity and snapshots are fresh enough.
- **Jitter** on TTLs, without stretching past business hard age.
- **Stale-while-revalidate** strictly for public data with a stale budget; never serve stale permissions.

### 22.2. A local lock is not distributed single-flight

If 8 JVMs each hold one local loader lock on the same key, **8 origin queries** still run on a Redis miss. Measure actual origin QPS rather than extrapolating fleet load from one instance's Caffeine hit rate.

### 22.3. Invalidation fan-out

Changing Redis generation does not automatically clear Caffeine entries like `currentGeneration:t17:c42=19`. Choose event fan-out, ultra-short L1 TTLs, or authoritative generation checks on serve per freshness policy. Eventual data tolerates slight lag; sensitive permissions need stronger guarantees.

## 23. Monitoring: Accurate, Fresh, and Worth the Cost

| Logical metric | Meaning | How to interpret |
| --- | --- | --- |
| `query_cache_hit_total` | Hits by family/tier | Never include bypasses in hit denominator |
| `query_cache_miss_total` | Misses by family | Watch for cold storms post-bump |
| `query_cache_load_duration_seconds` | p95/p99 origin query time | Optimize real latency |
| `query_cache_result_bytes` | Value size | Guard against big keys / heap pressure |
| `query_cache_invalidation_total` | Invalidated scopes/keys | Detect over- or under-invalidation |
| `query_generation_bump_total` | Group revision churn rate | Too-frequent bumps kill hits |
| `query_generation_old_key_bytes` | RAM held by old generations | Size TTL/eviction budgets |
| `query_invalidation_lag_seconds` | DB commit until readers stop using old results | Freshness SLO |
| `query_stale_result_detected_total` | Stale membership/version found in sampled audits | Correctness |
| `query_stale_fill_rejected_total` | Old loaders blocked from publishing | Race signal |
| `query_dependency_fanout` | Groups touched per mutation | Over-invalidation |
| `query_dirty_scope_total` | Scopes awaiting invalidation | Backlog |
| `query_cache_source_reads_total` | DB queries/s, pool waits | Verify effectiveness |
| `api_request_duration_seconds` | Endpoint p95/p99 | Real user experience |
| `redis_command_latency_seconds` | L2 latency | Distinguish Redis from DB |
| `caffeine_eviction_total` | L1 cache pressure | Local capacity |
| `outbox_event_lag_seconds` | Pipeline latency | Detect stuck events |

Metric names are illustrative; Redis/Caffeine/Spring do not emit all of them automatically. For correctness, sample query results against the origin by tenant/route in authorized environments, while **never logging full keys or PII** into labels. Use cache family, low-cardinality tenant class/region, result size bucket, and outcome.

### 23.1. Example origin-load math

~~~text
10,000 GET/s, 95% hit ratio -> roughly 500 origin reads/s
10,000 GET/s, 50% hit ratio -> roughly 5,000 origin reads/s
~~~

If over-broad invalidation drops hit ratio from 95% to 50%, origin reads can jump **10×** under a simple one-read-per-miss model. Real systems include L1/L2, coalescing, negative caching, and retries; always measure DB QPS and connection pools directly.

### 23.2. Alert on freshness and impact

Do not alert solely on high Redis memory. Alert on:

- Invalidation lag breaching contract.
- Query correctness canaries catching stale membership.
- Outbox backlog / consumer failures.
- Spikes in Redis L1/L2 misses following group bumps.
- DB pool waits, timeouts, and API p99 breaching SLOs.
- Excessive generation churn or old-key bytes exceeding budget.

## 24. Practical Rollout Workflow

### Phase A — Inventory query families

List endpoints:

~~~text
/api/public/courses?category=...
/api/public/courses?tag=...
/api/search/courses?q=...&filters=...
/api/my/courses?status=...
/api/admin/courses?status=draft...
~~~

Document predicates, sorts, pagination, counts/facets, permission scopes, key schemas, source revisions, and freshness SLOs. **Never guess from endpoint names**; inspect actual query semantics and projections.

### Phase B — Build the mutation → affected scopes table

~~~text
CourseCreated/Deleted:
  category groups, tag groups, search index, counts

CourseMovedCategory:
  old category + new category

CoursePublished/Unpublished:
  public category/tag/search groups

PopularityChanged:
  popular-sorted pages; average/sum if dependent

EnrollmentChanged:
  my-courses for specific user/tenant; permission checks
~~~

Examine unenumerable filter combinations; where exact dependencies cannot be guaranteed, pick a sufficiently broad generation group.

### Phase C — Pick the invalidation protocol

1. Exact-key when the key set is bounded and known.
2. Group generation when many page/filter variants exist.
3. Durable transactional outbox or CDC to publish post-commit events.
4. Fallback TTL aligned with freshness SLO; bound old-generation lifespans.
5. Source revisions/fencing and L1 fan-out matching consistency requirements.

### Phase D — Canary and observe

Test on low-traffic tenants/categories, verifying accurate before/after events, zero out-of-scope invalidations, read-your-writes, and stale-fill tests. Monitor hit rate, DB QPS, Redis memory, origin p99, and invalidation lag. Keep feature flags/bypass and rollback ready.

### Phase E — Key schema migration

When adding `generation` to query keys, introduce a new namespace version; never mix old and new keys. If old entries lack TTLs, run scoped, rate-limited, dry-run-verified, approved cleanups; never run `KEYS *`/`FLUSHALL` to clear a single query family.

## 25. Membership-Change Test Matrix

| Case | Setup | Expected |
| --- | --- | --- |
| CREATE published | New row enters category 42 | List/page/count for c42 refreshes |
| CREATE draft | New non-public row | Public queries remain unaffected |
| DELETE | Row leaves category 42 | List/page/count drops the row |
| MOVE category 41 → 42 | Before/after groups differ | Invalidates **both 41 and 42** |
| PUBLISH | DRAFT → PUBLISHED | Public pages receive new member |
| UNPUBLISH | PUBLISHED → DRAFT | Public pages drop old member |
| SOFT DELETE | `deletedAt` updated | Active queries drop member |
| Sort score increases | Same category | Pages 0, 1, … re-evaluated |
| Title changes | Filter ignores title | Only projection/relevant queries |
| Search term match | Title edit now matches | Queries previously lacking row invalidate |
| New member invisible | Q=[A,B], X absent then added | Reverse index does not miss Q |
| Offset pagination | Insert at position 1 | Later pages do not keep stale indexes |
| Cursor pagination | Row sort crosses cursor | Affected query segments handled |
| Count/facet | Add tag7 | Count and `facetCounts` update |
| Tenant isolation | T17 updates, T18 cached | No cross-tenant invalidation or serving |
| Permission revocation | Viewer loses access | No stale serve beyond security SLO |
| Wrong before-snapshot | Concurrent writers | Old/new events locked accurately to transaction |
| Duplicate event | Outbox redelivery | No version regression, correct output |
| Event reordering | E105 arrives before E104 | Generation does not roll back |
| Lost event | Consumer crashes post-commit | Replay/repair/TTL fallback works |
| Redis unavailable | Bump fails | Does not silently claim consistency |
| Generation reset | Redis restore/reseed | Old `g1` keys are never reused |
| Stale loader | Loader g19 finishes after g20 bump | Does not write old result into g20 |
| Replica lag | G20, replica holds old rows | Source watermark / primary read handles it |
| Stale Caffeine L1 | Redis bumps, JVM holds g19 | Fan-out/TTL/validation responds per policy |
| Cache stampede | 100 concurrent misses on hot page | Origin QPS stays within budget |
| Outbox lag | Delayed events | Lag alert / bypass / TTL works |
| Spring proxy | Bean invocation vs. self-invocation | Annotation behavior verified |
| Composite `CacheManager` | L1 and L2 configured | Not mistaken for auto read-through |
| Old namespace | v3 → v4 key migration | Old value schemas not reused |

### 25.1. Stale-fill barrier test

~~~text
1. Cache category42 query group at generation g19.
2. Loader A grabs g19, queries old snapshot, pauses before put.
3. Writer updates course 735, DB COMMITs, bumps generation g20.
4. Reader B grabs g20, queries fresh origin, puts new result.
5. Release Loader A.
ASSERT:
    - A does not write old snapshot into g20.
    - Readers reading current g20 do not get old g19 page.
    - Caffeine L1 stops serving g19 per policy.
    - If request requires minVersion, origin result satisfies it.
~~~

Never rely on random `Thread.sleep` calls as concurrency proof. Use barriers/latches and real Redis/DB integration tests to control ordering; fake caches test policy only, not Redis atomicity or replication semantics.

### 25.2. Before/after test under concurrent updates

~~~text
Course 735: category 41.
Writer B moves 41 -> 43, commits.
Writer A moves 43 -> 42, commits.

Expectation:
  Categories 41, 43, and 42 all receive appropriate invalidation
  matching the exact committed mutation sequence.
~~~

If A's event declares `old=41` from an early read, category 43 stays stale. Use optimistic locking/versions or transaction-aware change capture.

### 25.3. Test for queries not yet holding the new row

~~~text
Q = PUBLISHED category42 AND tag7
Cache Q = [A,B], lacks course X.
Course X changes from DRAFT tag7 to PUBLISHED tag7.
ASSERT next query Q sees X within freshness contract.
~~~

This directly catches reverse indexes tracking only "rows currently in the result."

## 26. Case Study: Categories and Search in a Learning Platform

System setup:

- 8 Spring Boot instances; each has Caffeine L1, with Redis Cluster as L2.
- PostgreSQL primary and a read replica lagging up to several seconds under high load.
- 2 million courses, 500 categories, many tags.
- Public category and search page queries sorted by popular/newest, sizes 20/50.
- Page cache 120 seconds; count/facet cache 60 seconds.
- Admins publish/unpublish, move categories, and edit tags and popularity.
- Current query keys contain only `categoryId:page`, lacking tenant/locale/sort.
- Writers only run `@CacheEvict(key="#courseId")` on the object cache.
- A row→query reverse index stores only queries already containing that row.
- Outbox emits `CourseUpdated(id)` without before/after state or group versions.

Incidents:

1. Course 735 moves from category 41 to 42; c41 still shows 735, c42 still lacks 735.
2. Course 901 moves DRAFT → PUBLISHED, yet c42's query cache lacks 901 and the reverse index finds no queries to evict.
3. A course's popularity rises and offset pages return duplicate rows while paging forward.
4. After writer commit, Redis is evicted; a loader reads the lagging replica and caches the stale result for a fresh TTL.

**Questions:**

1. Why does evicting `course:735` not fix query caches?
2. Which mutations change **membership**, and which change only **sort/projection**?
3. What minimal before/after data must the course-change event carry?
4. Why does a reverse index on present rows fail to detect course 901 being published?
5. Propose a query cache key for tenant 17, category 42, status published, sort popular, page 0, size 20, locale vi.
6. Under offset pagination, why is deleting only page 0 insufficient when a new course rises to the top?
7. Should you pick exact-key eviction, group generation, or clear-all for these query variants? Why?
8. What does Redis `INCR` solve, and what does it **not** solve?
9. Design transactions/outbox to capture before and after without missing intermediate categories under concurrent writes.
10. Loader A gets generation 19 while writer bumps 20; how do you prevent A from writing old results into generation 20?
11. Why, after bumping g20, can a loader reading a replica still cache stale results into g20?
12. If 10,000 GET/s at 95% hit drops to 50%, how does hypothetical DB/origin load change?
13. Propose metrics, tests, and a rollout plan to prevent recurrence.

### 26.1. Reference Solutions

**1.** Object keys serve only by-ID course lookups; category/search pages, counts, and facets have set-membership dependencies, requiring invalidation of affected query scopes.

**2.** CREATE/DELETE/MOVE/PUBLISH/UNPUBLISH/soft-delete/tag changes alter membership. Popularity scores alter sorted pages even when group membership holds steady; title changes projection, and also search membership if filtering by title.

**3.** Tenant, course ID, old/new group fields (category, status, tags/visibility), relevant sort/projection fields, source revision/event ID. Payloads should be minimal and privacy-aware; old/new must match the committed mutation.

**4.** Course 901 did not appear in old Q so it wasn't in `row→Q`; when it becomes a member, Q must be invalidated via predicate group/category/status/tag.

**5.** Example: `course-page:v4:t17:c42:published:popular-desc,id-desc:g20:p0:s20:locale=vi` using normalized filters and standard key encoding.

**6.** Inserting at the head shifts boundaries for pages 0, 1, 2, …; cached pages can omit or duplicate entries when clients traverse pages across times. Needs query-family generation or matching snapshot/cursor contracts.

**7.** Group generation per tenant/category/public query family is usually practical when many sort/page/filter variants exist; exact-key works only when all query keys are known. Avoid tenant-wide clear-all per mutation when scope can be narrowed; broader groups cause more misses.

**8.** `INCR` atomically bumps generation keys in Redis; it is not transactional with DB commit, does not guarantee event delivery, read replica freshness, or Caffeine L1 sync; needs outbox, source revisions, and reset/restore policies.

**9.** Transaction reads old row with locking/versioning, updates, writes outbox event with old/new + revision, commits. Consumers replay/dedup and bump affected scopes. Optimistic concurrency blocks events built on stale snapshots.

**10.** Bind the load to its initial generation g19 rather than promoting old results to g20; re-check generation after loading, skip put/retry, and rely on generation-key isolation. Strong consistency also requires publish fencing/source watermarks.

**11.** Redis g20 only signals invalidation was issued; if the replica hasn't applied the commit, origin queries still return old pages. Wait/read replicas at sufficient watermarks, read primary, or skip caching for strong-read requests.

**12.** Under one-origin-call-per-miss: before ~500/s, after ~5,000/s—a 10× increase. Real L1, coalescing, and retries change the exact figure; measure origin queries/s.

**13.** Metrics: L1/L2 hits/misses, invalidation lag, group bumps/s, old-generation bytes, origin QPS/pool waits, sampled stale results, rejected stale fills, event backlog, API p99. Tests: move old/new, publish row never previously in results, offset page shifts, tag/filter combos, duplicate/late events, replica lag, stale Caffeine generations, stale-fill barriers, permission revocation, Redis outage, key schema migration. Roll out via category/tenant canary, verify event payloads, cap origin load, set abort thresholds and bypass feature flags.

## 27. Query Result Invalidation Checklist on Membership Changes

~~~text
Have object, list, sorted page, count, facet, and search caches been separated?
Do query keys cover tenant, audience, filters, sort, page/cursor, locale, schema?
Do filters and sorts have deterministic canonicalization?
Do queries include a deterministic tie-breaker for pagination?
Is the membership predicate defined per query family?
Do CREATE/DELETE/UPDATE carry complete old and new states?
Are soft deletes, publish schedules, and permission changes treated as membership?
Are queries invalidated when a new row enters even if it never matched before?
Does any reverse index depend solely on rows currently returned?
Do title/text/tag edits impact search membership?
Do sort score changes shift page boundaries?
Are pages 1, 2, ... invalidated on inserts at page 0?
Do count/hasNext/facetCounts share the same dependency contract?
Are tenant/permission scopes isolated within invalidation groups?
On category moves, are both old and new groups invalidated?
For multi-group filter queries, do generations cover all dimensions?
Does exact-key eviction truly know every existing cache key?
Does group generation avoid touching unrelated tenants/categories?
Can group version resets / Redis failovers resurrect old keys?
Do bounded TTLs clean up old generations within the memory budget?
Can high write/s cause generation churn leading to perpetual misses?
Is outbox intent written inside the DB transaction before COMMIT?
Do event consumers have retries, dedup, ordering/revision, and lag alerts?
Are concurrent writers' before/after states locked to actual mutations?
Is after-method @CacheEvict being mistaken for after-DB-commit?
Can a loader reading g19 publish old results into key g20?
Can replica lag cause a g20 loader to cache an old snapshot?
Does sourceVersion represent group membership rather than just MAX(row.version)?
Do strong reads / permission revocations bypass or validate against authority?
Does Caffeine L1 have generation fan-out/TTLs aligned with freshness SLOs?
Can L2 -> L1 TTL reset stretch past the hard freshness deadline?
Are hot queries post-bump protected by single-flight/bulkheads?
Have Spring proxy/self-invocation and multi-cache managers been tested?
Are widespread @CacheEvict(allEntries=true) and prod KEYS/FLUSHALL avoided?
Do metrics cover hits/misses, invalidation lag, event backlog, DB QPS, API p99?
Do tests cover CREATE/DELETE/MOVE/PUBLISH, search/tags, sort/page/count?
Do tests cover newly eligible rows absent from prior cached results?
Do tests cover duplicate/out-of-order events, stale fills, replica lag, Redis outages?
Does rollout include canary, origin capacity budget, rollback, namespace migration?
~~~

**Takeaway:** **Query results depend on set membership, not merely the rows visible in the response.** Adding, deleting, moving, publishing/unpublishing, re-tagging, or reordering a course can invalidate **multiple pages, counts, facets, and search results**, including cached queries that never previously held that course. For accurate invalidation, model **before/after membership and sort/projection fields**, pick **exact-key or group generation** per query dependencies, publish events **after DB commit using durable mechanisms**, defend against **stale fills and replica lag**, and keep Redis L2/Caffeine L1 coherent. Finally, measure **stale results, invalidation lag, hit rates, origin QPS, and p95/p99** so caching stays fast, accurate, and safe against overload when data changes.
