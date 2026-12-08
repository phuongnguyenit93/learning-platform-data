# Pagination behavior when items are deleted (Deleted item behavior)

A list can change between two page loads. An already-read item is deleted, the next item disappears, or access permissions are revoked. If an API assumes the dataset is always fixed, it can skip records, return duplicates, break cursors, or fall back to a branch that drops authorization conditions.

This is not merely a UX issue. Parameters for viewing deleted data, tombstones, totals, caches, and historical snapshots can all leak information or retain read permissions longer than policy permits.

This lesson belongs to the **Pagination Security** chapter in business logic security. The focus is defining what deletion means for each page, designing resilient cursors where appropriate, and preserving tenant boundaries, scopes, and access validity.

The running example is a purchase request list that the user is permitted to view.

## 1. Distinguish deleted, hidden, and no longer permitted

An item may not appear on a page for several reasons:

| Case | Meaning |
| --- | --- |
| Hard delete | The source record no longer exists per the corresponding storage mechanism |
| Soft delete | The record exists but is marked excluded from the active view |
| Archived | May still be viewable through a separate view or permission |
| Owner transfer or share revocation | The caller is no longer within the readable scope |
| Status or filter change | The item no longer matches the query set |
| Stale projection or cache | Read sources do not yet reflect the same point in time |

Do not return the details of these causes to someone who is not permitted to know the item exists.

In the example's active view, returned data must satisfy:

```text
correct tenant
AND permitted to read per scope
AND not deleted from this view
AND matches filters
AND after cursor boundary if present
```

A missing condition cannot be compensated by the fact that the item appeared on a previous page.

### 1.1. Read permission at which point in time?

Determine which point in time a page reflects and under which policy permissions are evaluated.

A query that already read an item before a delete took effect may hold a different data image than a query running afterward. If blocking at a stronger boundary is required, a corresponding coordination mechanism is needed.

Do not promise that bytes already in flight will vanish immediately once a delete transaction commits. The system must state realistic guarantees regarding read sources, caches, replicas, and data emission points.

### 1.2. Active view differs from historical view

A soft-deleted record may need retention for auditing. That does not mean regular list endpoints are permitted to return it.

Historical views need separate actions and scopes. An `includeDeleted` parameter only expresses a request, not self-granted permission to read deleted data.

If that mode is unsupported for the caller, do not drop the deleted condition and proceed.

## 2. Why can offset change meaning after deletion?

Suppose the current ordering is:

```text
A, B, C, D, E, F
pageSize = 2

First page:
    A, B
```

Then A is deleted. The current list is:

```text
B, C, D, E, F
```

If the next page fetches offset 2, the result can be D, E. C is skipped because positions shifted.

### 2.1. This is not by itself proof of privilege escalation

Skips or duplicates can be a data-consistency consequence of live pagination. They do not automatically prove an out-of-tenant row was read.

However, if the API uses lists for inventory, building batches, or asserting "all seen", omissions can corrupt business workflows.

Publish either a live or snapshot contract, rather than interpreting the first page's total as a guarantee that subsequent offsets will traverse the exact initial set.

### 2.2. Inserts and restores can also shift positions

If a new item is inserted ahead of the read position, the next offset may return an old item again.

An item restored with its old sort key can also land ahead of the already-traversed portion. Live APIs must state how users see such data, such as starting a new read traversal.

Do not infer that switching to cursors automatically creates a fixed snapshot of every item from start to finish.

### 2.3. Do not drop filters as a way to fill gaps

When a page has fewer elements due to deletions or permission changes, do not widen scope, drop tenant, include deleted data, or pull another owner's items to reach `pageSize`.

`PageSize` is a page ceiling per contract, not a right to receive that exact count of items from arbitrary sources.

If few valid items remain, a short or empty page can be the correct result.

## 3. Cursors based on sort boundaries

One continuation approach is holding the last returned sort key instead of a numerical ordinal position.

Suppose the view sorts by:

```text
createdAt descending, then id descending
```

In the example, `createdAt` is non-null and immutable, and `id` is unique within the tenant. Both fields establish a deterministic boundary when multiple items share the same timestamp.

### 3.1. A deleted anchor does not necessarily break the boundary

The first page returns A, B. The cursor stores B's key.

Even if B is deleted, the server can still query items after that key if the cursor was issued and verified per contract.

It is not strictly necessary to reload record B to continue. B's key is an issued boundary, not proof B still exists or the caller can still read B.

### 3.2. Illustrative query

For a personal view containing only requests owned by the caller:

```sql
SELECT id,
       created_at,
       state,
       purpose
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND owner_subject_id = :authorized_subject_id
  AND deleted_at IS NULL
  AND (
        created_at < :last_created_at
        OR (
             created_at = :last_created_at
             AND id < :last_id
           )
      )
ORDER BY created_at DESC, id DESC;
```

This is the next-page condition. The repository applies a controlled row limit appropriate to the actual database.

Placeholders are bound parameters. The first page uses the exact same scope and ordering without the continuation boundary.

If the view allows other relationships, replace the owner predicate with the appropriate policy; never drop scope just because the anchor wasn't found.

### 3.3. Tiebreaker, precision, and comparison types

Using `createdAt` alone can skip or duplicate items with identical timestamps. A secondary key is needed to make the ordering deterministic enough.

Cursors must preserve the exact precision and types used by the query. Do not round timestamps or convert IDs to an incompatible comparison type and then use a non-equivalent boundary.

If nulls or mutable sort fields are supported, dedicated rules are needed. Do not assume the sample query pattern above remains valid for every sort type.

### 3.4. Cursors storing only anchorId need a different plan

If a cursor holds only an ID and must load the anchor to discover sort keys, a hard delete can leave missing data.

You can use server-side cursor state, minimal data still permitted to retain, or choose a token carrying full boundaries per design.

If valid continuation is impossible, return an unusable-cursor error or require restarting per contract. Never silently reset to the first page, use offset 0, or query the anchor globally across tenants.

Tombstones are not always mandatory for every cursor style. Nor do they automatically grant permission to read deleted data.

## 4. Cursors are bound navigation data

A cursor must bind to sufficient context to prevent misuse:

```text
cursor version
dataset or view
verified tenant
subject or sharing scope per contract
normalized filters
sort order
active or historical data mode
key boundary or server-side state reference
expiration and necessary permission version if applicable
```

Do not let the caller change tenant or `includeDeleted` while reusing an old cursor as a broader grant.

### 4.1. Integrity protection does not replace current permissions

A token can be protected to detect tampering. However, a cursor issued before permission revocation does not retain that permission forever.

Check current permissions and scope, or an explicitly granted snapshot permission model. Sort keys are not an access control list.

An encoding-only representation does not automatically conceal content. If a cursor holds sensitive details, the design must protect or minimize them appropriately.

### 4.2. Do not tie every live read to anchor existence

A live cursor can remain valid even if the anchor was deleted or the caller can no longer read that specific anchor. Continuation conditions still rely on the newly permitted scope and verified boundary.

If policy requires invalidating the entire read traversal when scope changes, follow that contract. Do not confuse checking a permission epoch with requiring every anchor to retain prior visibility.

A policy or scope epoch differs from a per-item epoch. Incrementing or checking the wrong type of epoch can make every normal deletion break pagination continuation.

## 5. Java illustration: continuing without reloading the anchor

The pseudocode below illustrates a live view. It returns data per the source's read point and consistency policy, without claiming a delete occurring after the query will retroactively alter the response being sent.

```java
Page<PurchaseRequestSummary> list(
        PageQuery query,
        VerifiedRequest verifiedRequest) {

    ActorContext actor =
            actorContexts.fromVerifiedRequest(verifiedRequest);

    PageInput input = pageInputs.decodeAndValidate(query);

    VisibilityReadPlan plan = visibilityPolicy.resolve(
            actor,
            input.filters(),
            input.requestedView());

    CursorBoundary boundary = cursorVerifier.verifyAndBind(
            input.cursor(),
            plan.cursorContext(),
            input.sort());

    int pageSize = input.pageSize();

    List<SummaryRow> rows = repository.readVisibleAfter(
            plan, boundary, pageSize + 1);

    boolean hasNext = rows.size() > pageSize;

    List<SummaryRow> returnedRows = rows.stream()
            .limit(pageSize)
            .toList();

    String nextCursor = null;

    if (hasNext) {
        SummaryRow lastReturned = returnedRows.get(
                returnedRows.size() - 1);

        nextCursor = cursorIssuer.issue(
                plan.cursorContext(),
                lastReturned.sortKey());
    }

    return Page.of(
            summaryMapper.allowedFields(returnedRows, plan),
            hasNext,
            nextCursor);
}
```

These classes are abstract ports, not a specific framework's APIs. Contracts to preserve:

- `VerifiedRequest` must only be constructed from verified authentication sources.
- `PageSize` must be positive and safely bounded before adding 1.
- `VisibilityPolicy` verifies tenant, action, scope, and permission to use deleted-data views if any.
- `CursorVerifier` handles first page or valid cursors per contract; never defaults a malformed token to the first page.
- `ReadVisibleAfter` applies full scope, visibility, filters, and boundaries before row limits.
- Sort keys originate from the source and are encoded with exact types and precision.
- `SummaryMapper` does not add out-of-permission data via labels, extra fields, or unchecked joins.
- No global anchor lookup occurs merely because the cursor carries an ID.
- Stale permission or data results are never used beyond the system's chosen consistency guarantee.

### 5.1. New cursor must point to the last returned item

Suppose lookahead fetches A, B, C with `pageSize` 2. The response returns A, B.

The next cursor must use B's key in this model. Using C's key can make the next page skip C even though it was never returned.

If C is deleted before the next page, the query after B simply skips C per visibility and continues. Do not change scope to compensate for the lost item.

### 5.2. `hasNext` only reflects the read point

Having a valid extra item at query time does not guarantee it still exists or remains readable on the next request.

If all items after the cursor are deleted or lose permissions before the next page, an empty page can be the correct live-view result.

Do not treat that situation as a data error and reset the cursor, re-return the old page, or display out-of-policy tombstones.

### 5.3. When supplemental filtering is needed outside the source

Sometimes a search source only returns candidates and the system must verify visibility at an authoritative source.

Then reading `pageSize + 1` candidates once is not enough to conclude `hasNext` of the permitted set. Bounded progress mechanisms, bounded over-fetching, and matching result contracts are needed.

Do not use hidden candidate counts to disclose how many deleted or unauthorized items exist. If an internal checkpoint is needed to skip past candidates, it must be protected without leaking sensitive keys or becoming permission to read them.

This approach is more complex than queries holding full predicates. Never permit broader queries just to fill out a page.

## 6. Live views, snapshots, and deletion effect

### 6.1. Choose the contract first

| Model | What is preserved |
| --- | --- |
| Live pagination | Each page evaluates dataset and permissions at the published read point |
| Data snapshot | Content is read at a fixed image or version |
| ID-set snapshot | Fixes the objects to consider, while values may be re-read or re-checked per contract |

The three models do not share the same behavior when an item is deleted.

A timestamp inside a cursor does not create a snapshot on its own. Sources, versions, or mechanisms capable of reconstructing the exact set and values are required.

### 6.2. Snapshots may contain subsequently deleted data

A data image taken before a delete may still hold the item. That can fit an authorized historical view, yet does not automatically fit a view requiring post-delete blocking.

If permissions must be current, an appropriate check layer or invalidation mechanism is needed. When an overlay strips items from a snapshot, the result is no longer the full original image in the intact sense.

State this choice explicitly. Never simultaneously promise a complete snapshot and always remove all subsequently deleted data without modeling the distinction.

### 6.3. Do not switch models mid-traversal

If a snapshot expires or version sources become unavailable, return a cannot-continue cursor result per contract.

Do not serve the first page from a snapshot and silently fetch the next page from live data. Items can duplicate, vanish, or change values while the client still believes it is traversing a fixed image.

Similarly, never automatically switch to a historical view to recover a deleted anchor when the caller is only allowed the active view.

### 6.4. ID-set snapshots need outcomes for items no longer usable

A batch or export may have locked IDs. When processing each ID, an item may have been deleted or lost permissions.

Apply the downstream action's contract: reject, skip with safe recording, or require re-scoping. Do not treat an ID's presence in a manifest as permission to bypass current lifecycle rules.

Specific messages saying an ID was deleted must only be returned if the caller is allowed to know that fact. Do not create an existence-probing oracle for historical records via pagination results.

## 7. Soft deletes, tombstones, child relationships, and restores

### 7.1. Soft delete must be applied across all corresponding views

A `deletedAt` column fails if some queries forget the predicate, raw queries drop scope, or caches still return data under stale contracts.

List paths, searches, aggregations, and document downloads must all use the right policy. Do not protect only one repository method and assume all read paths are safe.

`deletedAt` also does not replace business state machines. Removing from a list does not automatically cancel payments, revoke grants, or erase approval grounds. If the business requires those effects, the delete command needs an appropriate workflow of its own.

### 7.2. Tombstones are protected data

Tombstones may hold tenant, ID, generation, delete timestamp, or keys needed per requirements. They do not necessarily need the full old payload.

Having a tombstone does not permit public APIs to return "item used to exist" to someone out of scope. Historical view permissions and existence hiding must still be preserved.

Tombstone and cursor lifecycles must align. If data needed for continuation has been purged per policy, do not invent boundaries or fall back to defaults.

Do not retain all sensitive data indefinitely just to keep one convenient cursor style working. Choose navigation designs needing less retained data or an explicit expiration contract.

### 7.3. Deleted parent does not open read permission to children

If attachments inherit permissions and visibility from a request, child endpoints must evaluate the corresponding parent.

Knowing `attachmentId` or holding an old cursor does not grant permission to read children when policy has excluded the parent from view.

If children have independent lifecycles, explicit separate policies are required. Do not use the owner or tenant of a different caller-selected parent to authorize access to the actual child.

### 7.4. Joins and child counts must share semantics

A list may display the number of active attachments. Then the count needs the same scope and visibility conditions, never counting deleted children if the view must not know about them.

With optional relationships, placing child conditions in the wrong clause can drop parents that have no children. Preserve exact query semantics when designing joins and aggregations.

A one-to-many join can also multiply rows. If limiting by joined rows before deduplicating parents, `pageSize` and `hasNext` may no longer reflect the items advertised by the API.

Paginate valid parents first and then load scoped child data, or use an appropriate one-row-per-parent representation. Any secondary read steps still need corresponding consistency contracts.

### 7.5. Restore does not automatically restore all old permissions

Restoring can make the same ID reappear with its original sort key. It does not automatically turn an old cursor into a new read grant or write command.

If restored data sits ahead of an already-traversed boundary, a live traversal may not see it until restarting. Document this accurately instead of promising live cursors are a complete change stream.

Restores require authority and decisions on owner, sharing, state, and evidence. Do not automatically reactivate every previously revoked permission or every decision from an old business cycle.

Visibility or object generations can help permissions and commands tied to a specific cycle. However, do not force every live cursor to match current anchor visibility if the goal is continuing after anchor deletion.

## 8. Totals, caches, and lagging read sources

### 8.1. Count must share scope and visibility

If the response returns `total`, counting must use the same tenant, permissions, mode, and meaningful filters as the list.

Never count the whole table and filter only `items`. Users might not see rows of another tenant yet still learn quantities, deleted item counts, or activity levels of an unpermitted group.

Similarly, `totalIncludingDeleted` or `deletedCount` is separately permissioned data. It is not automatically permitted merely because an endpoint paginates.

### 8.2. Count and page can reflect two points in time

If count runs before a delete and the page query runs afterward, `total` and actual row count may differ.

The API must choose consistency level and presentation. It may omit `total`, return a value with appropriate semantics, or use a consistent read image if required.

Never promise a strictly fixed total across a live traversal and then fill missing rows with out-of-scope data.

A missing ID in a sequence also does not prove an item was deleted. Do not use ID-gap inference as public historical statistics.

### 8.3. Stale caches can retain hidden payloads

A query with proper `deletedAt` fails to help if responses come straight from a cache holding pre-delete data.

Caches need proper scoping, including tenant, subject or sharing policy, dataset, filters, view, sort, and relevant validity data. An active page must never reuse a historical view's entry.

If deletion or revocation must take effect at a tight boundary, refresh, invalidation, or verification mechanisms meeting that boundary are needed. Setting a TTL alone does not prove data disappears immediately after commit.

Data cache versions can change when items are deleted while live cursors still continue. Caches hold read results; cursors hold navigation boundaries. They do not have to use the same version or invalidation rules.

### 8.4. Replicas, search indexes, and projections

Read sources may not yet have received a delete or permission change. Know the freshness required by the contract.

If sourcing candidates from a lagging source, visibility checks at an authoritative source may be needed before returning results. Over-fetching to fill pages must be bounded and preserve scope.

If verification fails, never fall back to returning broader data. Also never pretend the checked set is empty when the permission or visibility source itself errored.

A row vanishing normally differs from the system lacking sufficient evidence to decide which rows may be returned.

## 9. Paginated lists and subsequent actions

### 9.1. Being seen on a prior page is not current write permission

A client can save an ID and version and send an approve command later. The item may have been deleted, transferred to another owner, or changed state.

The write action handler must reload and re-check tenant, permissions, lifecycle, and preconditions. Old cursors or page results are never a grant to skip those conditions.

In models disallowing regular operations on deleted items, omitting them from the list is insufficient. Single-ID endpoints must also maintain corresponding guards.

If the business permits a separate historical action, define a separate action and scope rather than accidentally reusing the active handler.

### 9.2. Completing a live traversal does not prove the entire initial set was processed

A workflow might do:

```text
read page
    → take IDs
    → execute batch
    → read next page
```

Meanwhile, items can be deleted, added, restored, or change scope.

If the requirement is processing all objects of a set at time T, an authoritative snapshot or manifest is needed alongside execution checks. Do not infer from the final `hasNext` being false that every item from a past set was inspected.

If the goal is merely a mutable live pass, results must accurately describe that level of guarantee.

### 9.3. Do not auto-restore to keep an operation running

An unavailable item must not be recreated, have its deleted flag cleared, or be reset to DRAFT so an old command succeeds.

Restoring and reopening workflows are actions requiring permissions, versions, and auditing per policy.

If a batch or job locked items, results may need an unavailable status per contract. Details that an item was deleted, who owns it, or where it moved must only be returned if the caller is permitted to know.

### 9.4. Same ID after restore needs proper semantics

A system may keep IDs upon restore, yet commands or links bound to an earlier object cycle may no longer be valid.

If policy uses generations or epochs for those permissions, endpoints must validate them properly. Do not treat matching IDs as proof content and permissions haven't changed.

Conversely, a live cursor's sort boundary is not necessarily a permission tied to an owner cycle. Distinguish both purposes so navigation is not broken unintentionally.

## 10. Error responses must not create an existence-probing service for deleted items

Internal classification can separate:

| Situation | Behavior per contract |
| --- | --- |
| Valid cursor with full boundary, anchor deleted | Can continue querying with exact scope |
| Cursor requires server state or snapshot past lifecycle | Report unable to continue, require restart |
| Tampered cursor or mismatched tenant, view, sort | Reject per verification mechanism |
| Valid cursor with no remaining permitted rows | Empty page and appropriate continuation status |
| Permission or visibility source error | System error per contract, never pretend verified empty set |
| Caller requests deleted view without permission | Never widen predicate or fall back to historical data |

Public error codes must suffice for client handling without distinguishing out-of-scope objects in ways that leak existence.

### 10.1. Do not perform global lookups to explain failures

When an anchor isn't found, do not search across all tenants and reply "this item was deleted in tenant B".

A validly issued token may allow knowing certain navigation details per contract. Forged or out-of-context tokens have no such privilege.

Generic messages like invalid or unusable cursor can be safer than disclosing the status of a caller-supplied ID.

### 10.2. Clients need to distinguish empty pages from restart-required errors

A valid empty page does not mean the cursor is broken. An expired cursor should also not be masked with an empty response making the client think no data remains.

If restarting is required, clients can follow an explicit flow. Never automatically load the first page and append it to old pages as if continuing.

On filter, sort, or view changes, a new cursor per contract is required, avoiding mixing results from two different sets.

### 10.3. Do not reflect arbitrary anchor data

Error messages should not return old payloads, owners, or deleted item names to explain why continuation failed.

Caller-controlled error paths, tokens, and field names must be bounded and safely formatted. Never serialize raw cursor structures or exceptions externally.

## 11. Cursor lifecycles, bounds, and observability

Cursors may depend on server-side resources like snapshots, checkpoints, or navigation state. Bound retention duration and volume per policy.

An old cursor must not force the system to retain sensitive data or unbounded resources. When required sources expire, emit a clear termination result instead of falling back to another model.

### 11.1. Bound `pageSize` and over-fetching

`PageSize`, over-fetch iterations, navigation depth, or candidate volumes must have appropriate caps.

When encountering many deleted or unauthorized candidates, never loop infinitely, jump scopes, or drop checks just to fill a page.

If a source cannot determine `hasNext` accurately within the read budget, a contract expressing that limitation is needed instead of fabricating a definitive boolean.

### 11.2. Do not let read steps trigger surprising business side effects

Fetching a page must not automatically restore items, confirm approvals, or create new operations simply because a historical record was encountered.

Access metrics if present must be kept distinct from business state. Retrying a page read must not automatically count as processing another item.

If single-use cursors or consumable checkpoints exist, define them explicitly. Never assume normal read traversals carry command-execution semantics.

### 11.3. Keep trails at a safe level

Log authoritative tenant, actor, dataset, view, cursor error type, policy version, read source, and correlationId.

Do not log raw tokens or full deleted-item payloads merely for debugging. Cursors can contain sensitive data or protected references.

An increased empty-page rate after a delete wave is not necessarily an attack. Repeated tenant, view, or invalid-token probes should be evaluated in context.

Audits for historical reads or `includeDeleted`, if policy requires, must pull actual actor and permissions from authoritative sources, never from self-declared query claims.

## 12. Testing behavior when items vanish

### 12.1. Verifiable pagination fixture

Prepare ordered items:

```text
A, B, C, D, E, F
pageSize = 2
first page returns A, B
```

With a cursor on last key B and immutable sort as in the example:

| Mutation before next-page query | Expectation per illustrative live view |
| --- | --- |
| Delete A | Continues after B, does not skip C due to arithmetic shift |
| Delete B | Continues cleanly if cursor holds full boundary |
| Delete C | Does not return C; fetches valid items afterward |
| Delete everything after B | Empty page, never pulls out-of-scope data to pad |
| Restore item ahead of B | Does not promise current traversal goes back to fetch it |
| Item after B loses read permission | Not returned even though cursor ordering remains valid |

If using offsets, tests must reflect shifting possibilities and the corresponding contract. Do not equate differing behaviors of two designs with a complete guarantee the API never made.

### 12.2. Safety matrix

| Scenario | Outcome to verify |
| --- | --- |
| Soft-deleted anchor | Does not need anchor returned to continue validly |
| Hard-deleted anchor and cursor has full keys | Does not reset or drop predicates |
| ID-only cursor with lost boundary source | Terminates with cannot-continue behavior per contract |
| Tenant A cursor used in tenant B | Does not receive data outside binding |
| Personal cursor of U used by V | Does not widen scope outside defined sharing policy |
| Change `includeDeleted` or view mid-traversal | Checks permissions and cursor context, never elevates privileges |
| Tampered key or sort in token | Never trusts unverified boundaries |
| Shared `createdAt` across multiple items | Tiebreaker maintains exact order per contract |
| Truncated cursor timestamp precision | Does not skip or duplicate outside chosen guarantees |
| Source has many deleted candidates | Never uses candidate count as `hasNext` of permitted set |
| Short page below size | Never pulls another owner's or tenant's items |
| Deleted parent with remaining children | Inherited visibility policy stays enforced |
| Count or aggregates with deleted items | Never leaks out-of-view data |
| Cache holds stale payload | Meets published deletion effective boundary |
| Lagging search or replica | Never treats slow-source predicate as sufficient for stronger guarantees |
| Pre-delete snapshot still contains item | Only returns per appropriate historical view and permissions |
| Expired snapshot | Never silently switches to live |
| Restore with same ID | Never reactivates old grants or commands |
| User invokes action with previously seen ID | Re-checks permissions, state, and visibility appropriately |
| Permission source failure | Never pretends verified empty page or widens permissions |

### 12.3. Deletions at different points in time

Distinguish at least:

1. Item deleted before query begins.
2. Anchor deleted after first page but before next page.
3. Item read by query and then deleted.
4. Cache populated before delete and used after delete.
5. Candidate in search source not yet updated.
6. Permission revoked between pages.
7. Restore occurring while a live pass is still traversing.

Each case requires expectations matching the chosen consistency boundary. A pre-delete query and post-delete response cannot be evaluated as if the source read post-delete.

If policy requires blocking at a stronger boundary, tests must prove that coordination mechanism rather than only checking `deletedAt` exists in the query.

### 12.4. Inspect the entire response, not just `items`

Inspect all of:

```text
items and returned fields
hasNext along with nextCursor
total and statistics if present
labels, child counts, and joined data
error messages
files or exports if using the same read traversal
cache keys and reused data
access trails within appropriate scope
```

A response without unauthorized items can still leak quantities or names via metadata.

For cursors, verify encoded content or references do not carry excessive details and cannot switch contexts outside the contract. Encoding does not substitute for data protection.

### 12.5. Invariants that must never occur

After an item is excluded from view per effective boundary:

```text
never return it via an out-of-contract query or cache
never drop tenant or scope to locate an anchor
never use historical views as an ungranted fallback
never create public tombstones outside permissions
never silently reset cursor and stitch old pages with new pages
never use a previously seen item as permission to execute new commands
never auto-restore or reset state so a job continues
never log or return deleted payloads via diagnostic errors
```

Data already received at an earlier valid point is a separate lifecycle concern. Do not describe deletion as a mechanism retroactively recalling all client-side data.

### 12.6. Testing business-driven traversals

If the list feeds a batch, test:

```text
read first page
    → delete or change scope of an item
    → read next page
    → submit batch based on collected data
```

Verify that concluding "finished reading" is not turned into proof that a complete set at a past point in time was captured. Batches must still use manifests and preconditions matching their requirements.

Also test old cursors after filter, sort, or view changes, and the case where an item is restored ahead of the already-read boundary.

## 13. Applied exercise

Design a purchase request list API with soft delete, sorted by `createdAt` and `id`, owner-based read permissions, and a separate historical view.

1. Choose a live, data-snapshot, or ID-set-snapshot contract for each need.
2. Describe what happens when a pre-page item, anchor, or next item is deleted.
3. Write the tenant, scope, visibility, and key-boundary predicates.
4. Design cursor bindings to actor, view, filters, and sort.
5. Define `hasNext`, `total`, and handling for short or empty pages.
6. Describe how caches, replicas, or search sources meet the deletion effective boundary.
7. Select tombstone data to retain and behavior when cursors expire.
8. Handle children, restores, and commands based on IDs read from old pages.
9. Write tests for deleted anchors, multiple items with identical timestamps, and unauthorized `includeDeleted`.
10. Show how to avoid using a live traversal as completeness proof for a batch at time T.

A proper design continues or terminates traversals per contract without widening permissions to compensate for missing items. Navigation boundaries, visibility, and access permissions must stay distinct yet work together consistently so deletes, restores, or scope changes neither produce unauthorized data nor cause erroneous business conclusions.
