# Stable Ordering, Tie-Breaker Keys, and Traversal Direction

Scrolling is not merely about fetching another group of records. Each continuation must answer accurately: from which marker, in which direction, and based on which ordering? If multiple records share the same sort value while the cursor holds only that value, the application can skip the rest of the group or re-read already-processed records.

In the **Scrolling** chapter of **SPRING_DATA_COMMONS**, this lesson focuses on keysets that sufficiently disambiguate results, keyset comparison operations, and the difference between sort direction and traversal direction. Abstractions such as `Sort`, `ScrollPosition`, and `Window` form the shared foundation; execution support for each type of scrolling still belongs to the specific module and store.

## 1. Three concepts that must be kept separate

| Concept | Question answered | Example |
| --- | --- | --- |
| Display order or canonical order | How is the entire result arranged? | `createdAt DESC, id DESC` |
| Tie-breaker key | How do you distinguish two results equal on preceding keys? | Unique `id` as the final key |
| Traversal direction | Are we looking after or before a marker in canonical order? | Move forward from the end of a window, or move backward from the start of a window |

`DESC` does not mean "traverse backward". For a newest-first list, moving forward from beginning to end usually causes timestamps and ids to decrease.

Similarly, traversing backward does not necessarily mean changing the order the UI publishes. An application may always display newest first, whether the request is fetching the window before or after the current window.

In this lesson, **canonical order** is the order the application contract intends to return to the caller. Steps that invert the sort when fetching data in reverse are an algorithmic detail that the adapter/module must handle properly.

## 2. Why is a single timestamp key usually insufficient?

Suppose two properties of an order are:

```text
createdAt: creation timestamp
id: unique identifier
```

Many orders can share the same `createdAt` because:

- They were created within a very short interval.
- They were assigned the same timestamp in a single business operation.
- The store persists timestamps with lower precision than the original Java object.
- Data was imported or synchronized under a shared timestamp.

Sorting solely by `createdAt DESC` orders the timestamp groups, yet does not establish an order within each group.

If the cursor only holds the last timestamp and the next query runs with `createdAt < lastCreatedAt`, all remaining records with the same timestamp can be skipped. Changing to `<=` can re-fetch already-read records.

A keyset such as:

```text
createdAt DESC, id DESC
```

resolves that ambiguity if id is non-null, unique within the result unit, and ordered appropriately by the store.

The id key does not replace the business meaning of time. It only disambiguates records that the timestamp alone cannot separate. A larger id also does not automatically prove a record was committed later under every id-generation mechanism.

## 3. Running dataset throughout the lesson

Suppose the `PurchaseOrder` domain type has `id: Long`, `tenantId: String`, `status: OrderStatus`, `createdAt: Instant`. All key values in the persisted data are non-null; the predicate selects a single tenant and status `PAID`.

Canonical order is `createdAt DESC, id DESC`:

| Position in canonical order | id | createdAt |
| --- | --- | --- |
| `0` | `108` | `2026-11-25T10:05:00Z` |
| `1` | `107` | `2026-11-25T10:05:00Z` |
| `2` | `106` | `2026-11-25T10:00:00Z` |
| `3` | `105` | `2026-11-25T10:00:00Z` |
| `4` | `104` | `2026-11-25T10:00:00Z` |
| `5` | `103` | `2026-11-25T09:55:00Z` |
| `6` | `102` | `2026-11-25T09:50:00Z` |
| `7` | `101` | `2026-11-25T09:50:00Z` |

With a window size of `3`, on immutable data:

```text
Window 1: 108, 107, 106
Window 2: 105, 104, 103
Window 3: 102, 101
```

The `10:00` timestamp group crosses a window boundary. This is an important fixture because it exposes a cursor bug that only stores the timestamp.

## 4. Keyset comparison is lexicographical comparison

With the keyset `(createdAt, id)`, compare `createdAt` first; only on equality do you compare id. Do not use a condition requiring both properties to be simultaneously smaller as a substitute.

### 4.1. Forward traversal with two descending keys

After the first window, the last marker is:

```text
lastCreatedAt = 2026-11-25T10:00:00Z
lastId        = 106
```

With `createdAt DESC, id DESC`, the logical condition selecting items after the marker is:

```text
createdAt < lastCreatedAt
OR (createdAt = lastCreatedAt AND id < lastId)
```

Combined completely with the scope:

```text
tenantId = target tenant
AND status = PAID
AND (
    createdAt < lastCreatedAt
    OR (createdAt = lastCreatedAt AND id < lastId)
)
```

The next query uses canonical order and takes at most three results, thus receiving `105, 104, 103`.

This is a logical model, not a syntax snippet to copy verbatim into every query language. A module supporting keyset will translate the position and sort into a condition appropriate for the store.

### 4.2. Common wrong formulas

Using only:

```text
createdAt < lastCreatedAt
```

skips `105` and `104` because they have the same timestamp as marker `106`.

Using:

```text
createdAt <= lastCreatedAt
```

can re-fetch `106` and already-read records from the same group.

Using:

```text
createdAt < lastCreatedAt AND id < lastId
```

adds an invalid constraint for other timestamp groups. An older record still belongs after the marker even if its id is not smaller than the marker, should the id scheme and data allow that case.

## 5. Each Order's direction determines the comparison operator

For a single key:

| Canonical sort direction | After marker when moving forward | Before marker when moving backward |
| --- | --- | --- |
| `ASC` | Values greater than marker | Values less than marker |
| `DESC` | Values less than marker | Values greater than marker |

For two keys `a`, `b`, the **after marker** condition is:

| Canonical sort | Logical condition |
| --- | --- |
| `a ASC, b ASC` | `a > A OR (a = A AND b > B)` |
| `a DESC, b DESC` | `a < A OR (a = A AND b < B)` |
| `a DESC, b ASC` | `a < A OR (a = A AND b > B)` |
| `a ASC, b DESC` | `a > A OR (a = A AND b < B)` |

You cannot look at the first key being DESC and flip all comparison operators in the same direction if subsequent keys have a different direction.

For example, `createdAt DESC, id ASC` can still be a total ordering, yet the continuation condition within the same-timestamp group must be `id > lastId`. That differs from this lesson's primary example.

When adding more keys, the rule extends across branches: preceding keys must be equal before considering the next key. Use the module's keyset mechanism or a verified implementation rather than piecing operators together by intuition.

## 6. Continuation marker is exclusive, not an element to re-read

After returning `108, 107, 106`, the last marker `106` represents what was already read. The next pass must look after it, without including it in the content again on unchanged data.

Using strict comparisons over the keyset expresses that. The exclusive-marker concept also affects how `ScrollPosition` is chosen: the position of an already-read element differs from the initial state before reading any element.

With keyset, the initial position can be created via:

```java
ScrollPosition initial = ScrollPosition.keyset();
```

It does not yet hold the value set of any last entity. Do not use the current timestamp or id `0` yourself to fake an initial position unless the contract defines that condition.

The marker should come from data returned after the store's mapping/precision rules, rather than being reconstructed with a fresh timestamp or a different rounding rule.

## 7. Forward traversal example with Window

The example uses **Spring Data JPA** with a version set, derived query, and mapping confirmed to support keyset scrolling. `OrderStatus` is a business enum; full persistence configuration and entity details are omitted.

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Window<PurchaseOrder> findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
            String tenantId,
            OrderStatus status,
            ScrollPosition position);
}
```

Illustrative traversal loop:

```java
ScrollPosition position = ScrollPosition.keyset();

while (true) {
    Window<PurchaseOrder> window = repository
            .findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
                    tenantId,
                    OrderStatus.PAID,
                    position);

    if (window.isEmpty()) {
        break;
    }

    for (PurchaseOrder order : window) {
        process(order);
    }

    if (!window.hasNext()) {
        break;
    }

    position = window.positionAt(window.size() - 1);
}
```

`process(...)` is an illustrative business step. The continuation position is taken at the last element actually returned and processed, not from a value guessed by id.

Check for an empty window before taking index `size() - 1`. Do not recreate `ScrollPosition.keyset()` inside every iteration, as that would re-read from the start.

This example demonstrates the forward traversal path. Do not infer from a module accepting that signature that every query declaration style, every store, or every traversal direction has the same level of support.

## 8. Backward traversal requires the first marker of the current window

With canonical order:

```text
108, 107, 106 | 105, 104, 103 | 102, 101
```

If currently on window `105, 104, 103`:

- Moving forward uses the last marker `103` to find what comes after.
- Moving backward uses the first marker `105` to find what comes before.

Taking the last marker and only flipping a direction flag can select the wrong region or re-fetch part of the current window. Marker and direction must be decided together.

With sort `createdAt DESC, id DESC`, the region before marker `(anchorCreatedAt, anchorId)` has the logical condition:

```text
createdAt > anchorCreatedAt
OR (createdAt = anchorCreatedAt AND id > anchorId)
```

That only defines **the region of records before the marker**. To fetch the nearest adjacent window in that region, you also need to pick the right data-fetching direction.

## 9. Finding the nearest preceding window is not taking the head of the entire prior region

Suppose you are at the last window `102, 101` and want to move backward one window. The first marker is `102`, timestamp `09:50`.

The region before the marker in canonical order consists of:

```text
108, 107, 106, 105, 104, 103
```

If you take the first three elements of this region in the current DESC sort, the result is `108, 107, 106`: the application jumps back to the very first window, skipping the adjacent window.

A reverse-fetching algorithm typically does:

1. Select records lying before the marker.
2. Invert each key's direction to retrieve records closest to the marker first.
3. Limit the number of items to fetch.
4. Normalize the content back to the order published by the display contract.

In the example, querying in the reversed fetching direction `createdAt ASC, id ASC` receives the nearest items to the marker:

```text
103, 104, 105
```

Putting that content back into newest-first canonical order yields:

```text
105, 104, 103
```

This is the adjacent window being sought.

### Separating the illustrative algorithm from module behavior

A module supporting backward keyset may already invert conditions, sorts, and normalize content inside its implementation. Do not apply another `reverse` merely because you read the algorithm above.

Verify the API and output ordering of the module/version in use. If the application writes a custom adapter, the adapter must explicitly document whether returned content is always in canonical order or in the data-fetching direction.

Backward traversal is a capability that must be verified separately; having `Window` and `ScrollPosition` does not prove every backend or query source supports both directions.

## 10. Extra lookahead element for continuation check is not a returned marker

An implementation may fetch `N + 1` results to know whether more chunks follow, then publish only N content elements.

If four entities are fetched for a window of size three, the extra element has not been returned to the caller. Using it as the continuation marker can cause the next call to skip that unread entity itself.

The continuation marker must correspond to the boundary of **published content**, according to the corresponding contract direction and order.

For a custom reverse-fetching adapter, the order of steps also matters:

```text
Fetch N + 1 elements near the marker in the reversed query direction
        |
        v
Determine whether more data exists in that direction
        |
        v
Keep N elements near the marker as the content
        |
        v
Normalize the N elements back to canonical display order
```

Reversing all N + 1 and trimming from the wrong side can pick a different set than the desired adjacent window.

A window's `hasNext` flag must be understood within the traversal context the module is currently performing. When mapping to "Next" and "Previous" buttons in canonical order, do not copy flags or tokens while ignoring the current direction.

## 11. Tie-breaker keys must match the scope and result unit

### 11.1. Local uniqueness may not suffice for the whole query

A `localNumber` that is unique only within each tenant can disambiguate well when the query fixes a single tenant. If querying across multiple tenants, you need to include tenant or an appropriate global key.

If using a composite id, the effective keyset must have enough components to disambiguate results per the mapping. Do not pick just one convenient component and assume the whole id is represented.

### 11.2. Entity id can repeat across joined results

If a query returns individual order line items, multiple rows share the same `order.id`. Appending order id at the end does not disambiguate those rows.

You must identify the scrolling unit:

- Each result is one order: query and deduplication must align with the root entity.
- Each result is one line item: you need the line item's key or an equivalent keyset.
- Each result is an aggregate group: you need keys disambiguating the groups.

Distinct, grouping, and projections affect the result unit. Do not apply a root-entity cursor formula to a different row set without checking.

### 11.3. Auto-appended keys must still be understood

Some implementations may append identifier keys to complete a sort for keyset. Even so, the designer needs to know what the **effective** keyset contains in order to understand positions and projections.

Do not rely on a blanket assumption that every module automatically adds id, or serialize a cursor keeping only timestamp while the actual implementation uses multiple properties.

## 12. Projections, nulls, and comparison rules

### 12.1. Projections must have enough keys to extract positions

If sorting by `createdAt` and `id`, a direct projection must supply the properties needed for the module to extract the keyset. A result containing only customer name does not provide enough information for that marker.

The application does not necessarily have to display every key on screen, yet the cursor-building layer must have a valid way to obtain and retain them.

Transforming content from an already-valid Window to a DTO via a container map operation differs from querying a projection missing keys from the start. Preserve position metadata instead of trying to rebuild a cursor from stripped-out information.

### 12.2. Nulls must be handled per keyset mechanism capabilities

The formulas in this lesson assume non-null keys. In SQL, ordinary comparisons and equality against null do not share the same semantics as ordinary values.

Spring Data JPA keyset requires non-null on the sort properties being used. Do not treat null ordering hints in `Sort` as a way that automatically removes that limitation.

Other stores may have their own semantics for null or missing fields. To support those cases, you need a mechanism supported and verified by the module, not just adding an unclear OR clause.

### 12.3. Token values must preserve exact types and precision

A marker read as an `Instant` at storage precision must be restored accordingly. Rounding to seconds in a token can drop the position into a different group.

Numeric ids must also not be compared as strings simply because they are passed over JSON. Lexicographical order of strings `"100"` and `"99"` differs from numeric order.

For strings, collation or case-insensitive comparisons may treat different source values as equal. The final key must genuinely disambiguate under the store's comparator rules, not merely how Java prints values.

## 13. A continuation token is bound to the entire traversal context

At the design level, a continuation position must be understood alongside the following information:

| Component | Role |
| --- | --- |
| Boundary key value set | Defines the continuation marker |
| Order and direction of each key | Defines comparison operators |
| Traversal direction | Selects before or after the marker |
| Filter and tenant scope | Keeps the same logical dataset |
| Contract version if any | Interprets tokens after the application changes rules |

You do not necessarily have to embed all information as plaintext inside the token; the application may manage part of it in other context. What matters is never accepting a token as if it were independent of the query that produced it.

For example, a request switching from newest sort to highest total amount must start a new traversal pass. Changing tenant or status should also not continue from an old marker by keeping the same token.

`ScrollPosition` is an internal Commons abstraction and does not define a stable API cursor format for every application. A cursor from another backend cannot be turned into a repository keyset simply by a cast either.

In keyset terms, a marker is a set of comparison values. If the original entity is deleted, the stored value set can still suffice to describe the logical boundary; actual continuation capability still depends on whether the adapter needs to look up the entity again. A token holding only id and relying on a lookup can behave differently from a token holding the full keyset.

## 14. Stable ordering does not guarantee an immutable history

A complete keyset determines ordering on the same data. It does not freeze the result set across requests.

For example, while moving forward:

- A new entity placed before the marker will not appear in the continuation.
- An unread entity whose sort key changes to move before the marker may be skipped in that pass.
- An already-read entity whose sort key changes to move after the marker may belong to a later fetched chunk.
- Status changes move an entity into or out of the predicate even if sort keys remain unchanged.

Therefore, moving backward and then forward does not automatically guarantee returning the exact content seen earlier when data has changed. If the product requires exact window history, it may need to retain content, snapshots, or an appropriate versioning mechanism.

Auditing infrastructure can record creation/update timestamps, yet does not automatically make them unique, immutable under all business operations, or a snapshot of the entire query.

For processing tasks, appropriate checkpoints and rerun policies are also needed. Saving a cursor alone does not prove every business side effect was committed exactly once.

## 15. The store determines implementation and cost

A logically sound keyset still needs a query and infrastructure capable of executing it:

| Aspect | What to confirm |
| --- | --- |
| Scrolling type | Whether offset or keyset is actually used |
| Query source | Whether derived queries, string queries, native queries, or custom APIs support it |
| Direction | Forward, backward, and how output order is normalized |
| Mapping | Whether all keys exist, have the right types, and are non-null as required |
| Indexes | Whether predicate and sort can be served efficiently |
| Resources | Window size, materialization, and transactions |

Do not assume a query with keyset is always cheap. The store may still have to process costly filters, sorts, or joins if query shape and indexes do not align.

Conversely, using `Window` with offset does not automatically share the same access benefits as keyset. Commons describes the result and position contract, while the actual algorithm must be verified in the module.

The JPA examples in this lesson do not apply verbatim to MongoDB, JDBC, R2DBC, or a search engine. Reactive/coroutine APIs also require checking result shape and consumption lifecycle per module, not just swapping Java wrappers.

## 16. Testing ordering, keys, and bidirectional traversal

### 16.1. Data must create ties across window boundaries

Using the dataset in section 3 with size three helps verify:

```text
Forward: 108,107,106 -> 105,104,103 -> 102,101
Backward from last window: 102,101 -> 105,104,103
```

Do not generate only distinct timestamps; without ties, a cursor missing id could still pass every test.

### 16.2. Assert sequences, not just sets

Assert the ordered content of each window and the concatenated sequence on unchanged data. A Set comparison discards the exact information the test needs to prove.

If ids are generated by the store, expected results must use the fixture's real identifiers. Do not force theoretical example ids into an assumption about the backend's id generation algorithm.

### 16.3. Important edge cases

| Case | What to prove |
| --- | --- |
| Initial position | Does not drop the first element, does not use a fake marker |
| Continuing from end of window | Does not duplicate marker and does not drop the rest of a tie group |
| Empty Window | Does not call `positionAt(-1)` |
| Short final window | Stops cleanly after the last element |
| Total is an exact multiple of size | Does not infer more data merely because content fills size |
| Mixed ASC/DESC sort | Each key uses the right operator when continuing |
| Stepping back from third window | Receives adjacent window, does not jump to start of whole prior region |
| Projection | Has enough keys to build position |
| Token with different filter or sort | Handled per initialization/contract-validation policy |
| Mutating data | Behavior matches the documented consistency level |

If testing N + 1, verify the extra element is not used as the processed boundary. If the module already normalizes backward content, check that the adapter does not reverse it again.

Testing a real repository proves query/mapping/position are resolved by the module. Mocks can serve API policy tests, yet do not prove the store executes keyset properly or supports backward traversal.

## 17. Common mistakes and fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Drops orders sharing the last marker's timestamp | Cursor or predicate has only timestamp | Use complete tie-breaking keyset |
| Repeats entity at start of next window | Condition includes already-read marker | Keep appropriate exclusive semantics |
| Mixed sort gives wrong results | Flips all operators in a single direction | Build comparisons per each Order's direction |
| Backward traversal repeats part of current window | Uses last marker instead of appropriate first marker | Pick anchor aligned with traversal direction |
| Backward traversal jumps to first window | Selects head of entire prior region in canonical sort | Fetch near marker with proper reverse algorithm |
| Backward returns unexpectedly reversed content | Adapter reverses again after module already normalized | Confirm output ordering contract |
| Skips an unshown entity | Uses N + 1 lookahead element as cursor | Take marker from published content |
| Cannot create keyset | Missing key, null, or unsuitable mapping | Check projection and module requirements |
| Well-formed token produces wrong results | Changed filter, tenant, sort, or key type | Retain and validate traversal context |

## 18. Analysis exercises

### Exercise 1: Timestamp-only cursor

The first window has ids 108, 107, 106, with last timestamp `10:00`. The next query uses `createdAt < 10:00`.

**Analysis:** `105` and `104` at the same timestamp are dropped. You need keyset `(createdAt, id)` and an id comparison branch when timestamps are equal.

### Exercise 2: Forward in descending order

A newest-first list uses `createdAt DESC, id DESC`. Should forward traversal increase or decrease key values?

**Analysis:** Items after the marker have smaller timestamps, or the same timestamp and smaller ids. Forward is the direction along canonical order, not increasing numeric values.

### Exercise 3: Mixed sort

The sort changes to `createdAt DESC, id ASC`.

**Hint:** The forward condition is `createdAt < T OR (createdAt = T AND id > I)`. Do not reuse the `id < I` branch from the two-descending-keys example.

### Exercise 4: Nearest preceding window

Currently at `102, 101`, the region before the marker has six entities. If you sort DESC and take the first three elements, do you get the adjacent window?

**Analysis:** No; you will get `108, 107, 106`. You must fetch near the marker in reverse direction and normalize the order to get `105, 104, 103`, or use a backward mechanism supported and verified by the module.

### Exercise 5: Does going backward restore exact history?

An entity changes its sort timestamp after the caller advances to the next window and then goes back.

**Analysis:** Cursors and full ordering do not retain old history on their own. If the product requires returning to exact previously seen content, add an appropriate mechanism rather than promising snapshots from keyset alone.

## 19. Key takeaways

- Scrolling requires a complete ordering, a marker with sufficient keys, and a clear traversal direction; a timestamp alone is usually not enough.
- ASC/DESC is the direction of each key, whereas forward/backward is the before/after relation relative to a marker in canonical order.
- Forward traversal usually uses the last boundary, backward traversal uses the first boundary; selecting the prior region also requires fetching the part closest to the marker.
- Cursors must be based on returned content, preserving types and precision, without using lookahead elements to skip unread data.
- Projections, nulls, collation, result unit, and module capabilities determine whether a keyset is usable.
- Stable ordering and keyset do not create a snapshot on their own; data mutations and continuation policies must be designed separately.
