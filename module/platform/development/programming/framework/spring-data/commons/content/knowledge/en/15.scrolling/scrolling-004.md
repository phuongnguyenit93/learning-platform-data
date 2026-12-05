# KeysetScrollPosition and Query Continuation Keysets

When scrolling through a large dataset, an application does not necessarily have to say "skip 100,000 records and then fetch more". With keyset scrolling, the application describes a boundary using already-seen values, such as: "continue after the order with this creation timestamp and id, in the exact selected order".

`KeysetScrollPosition` in Spring Data Commons represents that kind of position. It carries a set of key values and a scroll direction. The store module must be able to translate this position into an appropriate query condition.

A position is not a complete query on its own: it does not replace filters, access control, ordering, mapping, or data source configuration.

After this lesson, you should be able to:

- Explain a continuation keyset and its relationship to query ordering.
- Distinguish keyset position, offset, and per-fetch limit.
- Read multi-key comparison conditions in lexicographical order.
- Continue from `Window.positionAt(...)` without duplicating or skipping boundaries due to API misuse.
- Design projections and restoration tokens that preserve exact key names, types, and precision.
- Recognize limitations regarding nulls, indexes, data updates, and checkpoints.

## 1. Keyset position represents a boundary, not a page number

Compare two ways of describing how to fetch the next chunk:

| Approach | Continuation info | Meaning |
|---|---|---|
| Offset | A number of elements to skip | Start after a counted position in the result set |
| Keyset | Values of the sort properties at the boundary | Find elements that come after the boundary in the defined order |

For example, with the ordering:

```text
createdAt DESC, id DESC
```

a keyset might carry:

```text
createdAt = 2026-04-10T11:00:00Z
id        = 503
```

It does not mean "the 503rd element", nor does it mean an offset equal to 503.

IDs may have gaps, be assigned by another mechanism, or be only one component of an identifier. Continuation semantics come from the full ordering, not from whether an id looks like a sequence number.

### 1.1. Three pieces of information to distinguish

- **Filter:** determines which objects belong to the set being traversed.
- **Sort:** determines the before/after ordering relationship.
- **Keyset position:** determines the current boundary within that ordering relationship.

The per-fetch limit is yet another piece of information, such as 3 or 100 elements. Position is not a `PageRequest` and does not provide total element counts or page counts.

### 1.2. The initial position is not a fake key

Use the Commons factory:

```java
import org.springframework.data.domain.KeysetScrollPosition;
import org.springframework.data.domain.ScrollPosition;

KeysetScrollPosition initial = ScrollPosition.keyset();
```

The initial position does not yet hold the values of a seen record. It represents starting the scroll, not "after id 0", "after the smallest timestamp", or a special row.

Do not invent a synthetic key yourself if real data could fall outside that assumption.

## 2. Why is a deterministic, tie-breaking order needed?

Suppose orders belong to the same tenant and status, sorted by:

```text
createdAt DESC, id DESC
```

Data:

| id | createdAt |
|---:|---|
| 505 | 11:00 |
| 504 | 11:00 |
| 503 | 11:00 |
| 502 | 11:00 |
| 501 | 10:59 |
| 500 | 10:58 |
| 499 | 10:58 |

A single fetch of at most 3 elements returns:

```text
[505, 504, 503]
```

The last keyset is `(11:00, 503)`. The next fetch needs to receive:

```text
[502, 501, 500]
```

If only `createdAt = 11:00` is stored and you request `createdAt < 11:00`, order 502 is skipped. If you use `createdAt <= 11:00`, already-read orders may appear again.

The id key clarifies position within the group sharing the same timestamp.

### 2.1. Sort keys and identifiers are not always the same

A continuation keyset may consist of:

- Business properties used for sorting, such as `createdAt`, `priority`, `score`.
- Identifier components needed for unique tie-breaking.

In modules supporting keyset filtering, the framework may append the identifier to the sort to guarantee uniqueness. Examples in this lesson still declare id explicitly to keep the contract easy to read.

If the domain uses a composite id, multiple identifier components may be required. Do not assume every keyset is simply `Map.of("id", ...)`.

### 2.2. Values must travel with the right Sort

A key map does not by itself state which property is the primary criterion or which criterion is descending. Key order in a JSON object or map iteration does not replace a sort specification.

With the same `createdAt` and `id` values, changing from `createdAt DESC, id DESC` to `id ASC` changes the ordering relation. Do not reuse the position and expect the framework to infer the old meaning.

## 3. Continuation condition is a lexicographical comparison

With sort:

```text
createdAt DESC, id DESC
```

and boundary `(lastCreatedAt, lastId)`, the condition to move forward in this order is:

```text
createdAt < lastCreatedAt
OR
(createdAt = lastCreatedAt AND id < lastId)
```

The first criterion is evaluated first. Only on equality is the next criterion compared.

### 3.1. Illustration with relational SQL

This SQL illustrates the meaning in a database system supporting the corresponding syntax; it is not a generic Commons query language:

```sql
SELECT id, tenant_id, status, created_at
FROM purchase_order
WHERE tenant_id = :tenantId
  AND status = :status
  AND (
       created_at < :lastCreatedAt
       OR (
            created_at = :lastCreatedAt
            AND id < :lastId
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT :batchSize
```

The keyset condition group must be wrapped in proper parentheses so that both branches remain within the chosen tenant/status.

A misplaced parenthesis can allow the `OR` branch to escape the filter. A keyset position does not protect data scope on its own when an application writes an incorrect custom query.

On the first call when no boundary exists yet, the query starts from the beginning of the filtered set according to the sort. There is no need to plug a fake timestamp/id into the condition above.

### 3.2. Multiple criteria with different directions

Suppose the sort is:

```text
priority DESC, createdAt ASC, id ASC
```

Continuing in that order has the logical form:

```text
priority < lastPriority

OR (
  priority = lastPriority
  AND createdAt > lastCreatedAt
)

OR (
  priority = lastPriority
  AND createdAt = lastCreatedAt
  AND id > lastId
)
```

You cannot replace this with a single condition `id > lastId` when id is not the primary criterion.

Nor can you use the same comparison operator for all keys: each property's ASC/DESC direction determines its comparison.

### 3.3. Scroll direction differs from individual property sort directions

`KeysetScrollPosition` also has a scroll direction, such as moving forward or backward relative to the query ordering.

- A `DESC` sort does not mean the position must have a backward direction.
- Moving forward along `createdAt DESC` progresses toward smaller timestamps.
- Moving backward searches ahead of the boundary within the chosen ordering relation.

Moving backward also requires choosing the right boundary, usually involving the first element of the current window. Do not just flip one comparison operator in a multi-key query and keep all other logic unchanged.

Backward traversal capability and how window ordering is presented must be verified on the module in use. The execution examples below focus on forward scrolling.

## 4. Repository example returning Window within supported scope

The example is set in Spring Data JPA with derived queries and keyset scrolling supported by the module/version in use. Assume the `PurchaseOrder` entity has:

- `id`: `Long` identifier, unique and non-null.
- `tenantId`, `status`: properties used for filtering.
- `createdAt`: `Instant` creation timestamp, non-null.

Mapping, connectivity, and repository scanning are already configured.

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderScrollRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Window<PurchaseOrder>
    findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId,
        String status,
        ScrollPosition position
    );
}
```

In the signature:

- `First3` limits the window size according to the mechanism supported by the module.
- Tenant and status define the set to read.
- `OrderByCreatedAtDescIdDesc` defines the ordering.
- `ScrollPosition` is the parameter controlling continuation.
- `Window` carries the content, whether a next window exists, and the ability to obtain a position at an element.

The example uses the general `ScrollPosition` parameter type, yet the underlying traversal session always starts and continues with a keyset position. Do not switch position types mid-session without redesigning the contract.

### 4.1. Fetching the first window

```java
ScrollPosition position = ScrollPosition.keyset();

Window<PurchaseOrder> window =
    repository
        .findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
            tenantId,
            status,
            position
        );
```

With the data from the beginning of the lesson, the initial content is `[505, 504, 503]`.

The initial position does not add an already-processed key boundary. The query still includes tenant, status, sort, and limit.

### 4.2. Obtaining a position from a valid last element

```java
if (!window.isEmpty() && window.hasNext()) {
    ScrollPosition next =
        window.positionAt(window.size() - 1);

    Window<PurchaseOrder> following =
        repository
            .findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
                tenantId,
                status,
                next
            );
}
```

The position taken at the last element describes the boundary to continue after that element. When continuing forward according to the contract, the boundary element is not returned again as the first element of the next window.

Valid indices belong to the window's content. Do not use `window.size()` as an index and do not call `positionAt(-1)` when the window is empty.

### 4.3. Forward loop

```java
ScrollPosition position = ScrollPosition.keyset();

while (true) {
    Window<PurchaseOrder> window =
        repository
            .findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
                tenantId,
                status,
                position
            );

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

`process(order)` is the application's business work, not a method provided by Commons.

This loop keeps the filter and sort unchanged. It only updates the boundary after the current window's content has been processed.

There is no need to run a count query to learn total pages before traversing. Likewise, `Window` does not provide an exact total merely because the application has traversed several windows.

### 4.4. HasNext is window metadata

The module may need to fetch extra data to determine whether a next window exists under its mechanism. Callers should use `window.hasNext()` instead of guessing "there are exactly 3 elements so there must be more".

A final window can still be completely full. Looking at content length alone is not enough to know the end has been reached.

## 5. Inspecting the keyset from KeysetScrollPosition

For a non-empty window:

```java
import java.util.Map;

import org.springframework.data.domain.KeysetScrollPosition;
import org.springframework.data.domain.ScrollPosition;

ScrollPosition continuation =
    window.positionAt(window.size() - 1);

if (continuation instanceof KeysetScrollPosition keyset) {
    Map<String, Object> values = keyset.getKeys();
    ScrollPosition.Direction direction = keyset.getDirection();

    boolean initial = keyset.isInitial();
}
```

Pattern matching examples in this lesson assume Java 17 or newer.

Meaning:

| Info | Role |
|---|---|
| `getKeys()` | Property values needed for the keyset boundary |
| `getDirection()` | Scroll direction relative to the sort |
| `isInitial()` | Whether there is no data-derived boundary yet or one exists |

With the flat model stated above, the position after order 503 can contain entries for `createdAt` and `id`.

Key names must match how the module describes the properties. Do not take a SQL column name and rename the key yourself just because the column is stored as `created_at`.

### 5.1. The keyset is not just an id value

When the sort has `createdAt` before id, storing only id loses the data needed to build the time-based comparison condition.

Conversely, storing only the timestamp loses the position within the same-timestamp group. You must retain all values required by the module's keyset process.

With different sorts, projections, or composite ids, the keyset may differ from the example. Prefer obtaining the position from the result provided by the module instead of guessing key names and component counts.

### 5.2. Position does not hold the entire query context

The keyset does not automatically guarantee:

- Current tenant still matches the tenant when the position was created.
- Status filter has not changed.
- Caller still has the same access permissions.
- Sort still has the same order and direction.
- Mapping or collation rules remain compatible.
- Content is read at the same snapshot.

The application must preserve or verify those conditions when restoring a traversal session.

### 5.3. Do not use Map order as comparison order

Even if printing a map shows id before createdAt, the query's sort remains the source determining comparison order.

JSON parsers, map implementations, or serialization methods can change entry order. Do not reconstruct a sort by iterating over entries and treating encounter order as the contract.

## 6. Restoring a position with known keys

Factories on `ScrollPosition` can create a position with the corresponding keyset and direction. Forward example matching the model under study:

```java
import java.time.Instant;
import java.util.Map;

Instant lastCreatedAt =
    Instant.parse("2026-04-10T11:00:00Z");
Long lastId = 503L;

Map<String, Object> keys = Map.of(
    "createdAt", lastCreatedAt,
    "id", lastId
);

KeysetScrollPosition restored =
    ScrollPosition.forward(keys);
```

This object only carries metadata. Being able to construct it does not prove the keys are sufficient, the types are right, or the current query is compatible.

Before calling the repository, the application must verify that:

- The keyset genuinely belongs to an allowed sort/query.
- Values have the right domain types.
- Direction is allowed by the API.
- Tenant and filter context still match.

The backward factory expresses a different direction; it does not turn a forward token into a full "previous page" operation without choosing the right boundary.

### 6.1. No need to reload the boundary record just to know the keys

If sufficient values have already been retained, the continuation condition can be built from them even if the boundary record has been deleted.

Storing only id and relying on looking up the record again to read createdAt introduces an extra dependency: that record might no longer exist or its property may have been modified.

This does not make keyset a snapshot. It simply shows why you should retain the boundary's value set rather than treating a position as a reminder to "go re-fetch the old entity".

## 7. Conditions for keyset filtering to work properly

### 7.1. Key properties need to be non-null

Keyset filtering relies on greater-than/less-than and equality comparisons. Null does not participate in those comparisons as an ordinary value.

In the Spring Data keyset filtering mechanism under consideration, properties participating in the keyset need to be non-null. Do not assume adding a `nullsLast()` hint solves continuing past null rows.

You must check all of:

- Domain constraints.
- Actual mapping and schema.
- Existing data.
- Whether projection results actually supply non-null values.

A non-null annotation on the API does not prove the database contains no nulls.

If the use case has missing values, choose an appropriate representation or query model supported by the store/module. Do not invent a substitute sentinel value in the token and reapply it against the original column.

### 7.2. All keys must be extractable from the result

To construct a position at an element, the infrastructure must be able to read the required values of that element.

For example, if a query returns only a DTO containing `total` while the sort needs `createdAt` and id, the module does not have enough data to extract the boundary under the keyset contract.

A suitable internal projection for this model might include:

```java
import java.time.Instant;

public interface OrderCursorView {
    Long getId();

    Instant getCreatedAt();
}
```

Actual projections may also carry other business fields. Properties used for sorting and tie-breaking need to be present in the result as required by the module's mechanism.

This is a query/projection-layer requirement. Do not merely edit the JSON response to add an empty field and treat the key data as present.

### 7.3. Public DTOs can differ from internal results

The application can:

```text
Fetch Window containing complete keys
      ↓
Extract position from valid content
      ↓
Transform content to public DTO
      ↓
Return DTO together with designed next cursor
```

Thus the API does not have to expose every field used for scrolling as a visible display property.

What matters is not discarding keys before the point where the infrastructure needs to extract them. A query returning a projection missing keys is different from a service fetching complete data and intentionally selecting a smaller DTO afterwards.

### 7.4. The store must support that query path

Commons provides the position types. The module's query creator performs the interpretation.

Do not infer from the JPA example that:

- Every module supports keyset scrolling.
- String-declared queries or native queries have the same support.
- The same mechanism can be used with arbitrary joins, groups, projections, or sort expressions.
- An engine having comparison operators is enough for the repository to provide the full contract automatically.

You must check the actual module, version, query type, and mapping. If implementing a custom fragment, the application bears full responsibility for boundary logic and returned metadata.

## 8. Indexes and query cost

Keyset can avoid the cost of skipping a large offset when the store has a suitable access path. However, it does not guarantee every query will be fast or constant-cost.

With the relational example:

```text
filter: tenantId, status
sort:   createdAt DESC, id DESC
```

index design must consider both filter conditions and ordering. Details depend on the database system, data, and execution plan.

You need to observe:

- Can the store seek to the boundary region using an index?
- Does it have to read many rows and filter them out before filling a window?
- Does sorting still have to process a large intermediate set?
- Do joins or computed expressions alter the cost?
- Does the projection increase the amount of data that must be read/transferred?

Do not construct a keyset by hand and treat that as proof the query already uses an index.

### 8.1. Batch size is a work limit, not a position

Batch size affects data volume per read, memory, and processing time. It is not a comparison key component merely because it is used alongside position.

You can design an API that allows changing the window size within permitted bounds while keeping the same boundary, if supported by the contract and module. Do not confuse the requirement to preserve sort/filter with a rule forcing every call to have the exact same batch size.

In the `First3` example, the size was fixed on the method to keep learning simpler.

## 9. Designing continuation tokens for APIs

`KeysetScrollPosition` is an internal Java type. An arbitrary serialization of that object should not be treated as a stable API protocol.

An application-managed token schema might represent:

```json
{
  "version": 1,
  "query": "paid-orders-created-desc-id-desc-v1",
  "scope": "tenant-42",
  "direction": "FORWARD",
  "keys": {
    "createdAt": "2026-04-10T11:00:00.123456Z",
    "id": "503"
  }
}
```

This is an illustrative structure, not a mandatory Commons format. In a real API, the payload may be encoded into an opaque token or stored as server-side state.

### 9.1. Why are query/version needed?

If the API changes the sort from `createdAt DESC, id DESC` to `total DESC, id DESC`, old tokens no longer have enough keys or the right meaning.

Version/query identifiers help identify a known contract instead of letting the client dictate:

- Property list.
- Criterion order.
- ASC/DESC direction.
- Fixed filters.
- Type conversion rules.

When the contract changes incompatibly, reject or migrate tokens under an explicit policy; do not silently reapply old keys to a new query.

### 9.2. Preserving types and precision

Common error-prone areas:

| Key type | Risk during serialization/restoration |
|---|---|
| `Instant`/timestamp | Rounding away fractional seconds or changing time zone/interpretation |
| `Long` | Passing through a numeric type that does not preserve all large values accurately |
| `BigDecimal` | Converting to floating-point loses comparison precision |
| UUID/enum | Restoring as a string that does not match the domain/converter type |
| Composite id | Dropping a component or renaming a key |

In the illustrative schema, id is written as a string so the application can preserve exact values when passing through clients with integer precision limits. The Java side still has to parse it back into the proper `Long` type.

Example restoring validated values:

```java
Instant createdAt = Instant.parse(cursorCreatedAt);
Long id = Long.valueOf(cursorId);

KeysetScrollPosition restored = ScrollPosition.forward(
    Map.of(
        "createdAt", createdAt,
        "id", id
    )
);
```

Do not pass a raw `Map<String, Object>` from JSON into the factory and expect every type to be fixed automatically. A store's converter may support some conversions, yet the API protocol still needs a clear contract.

### 9.3. Do not round boundary timestamps

If the actual key is:

```text
2026-04-10T11:00:00.123456Z
```

but the token only keeps:

```text
2026-04-10T11:00:00Z
```

the continuation condition uses a different boundary. A group of records may be duplicated or skipped.

You must keep values at the precision actually used by the query/mapping. Do not take a display-formatted timestamp string as a key if it has already lost information.

### 9.4. A token is not proof of access rights

When receiving a cursor, the server must determine the tenant/scope from the authenticated context and verify token compatibility. The `scope` field in the payload does not grant permission to read that tenant on its own.

Also do not accept arbitrary sort property names from a token map and feed them directly into a query. Use a known query contract and permitted key names.

If clients can tamper with tokens, the application can use integrity protection or a token referencing server-side state. Base64 only changes representation; it does not protect the payload from modification.

The keyset may contain data you do not want to expose publicly, such as names or emails if they participate in sorting. In such cases, choose an appropriate token representation rather than considering parseability alone.

### 9.5. Starting and ending a session

An API may define the convention:

- No input cursor: use `ScrollPosition.keyset()`.
- Valid input cursor: restore keyset and direction per the contract.
- `hasNext = false`: do not return a next cursor as if more data remained.

For internal jobs needing checkpoints, you may still save the position of the last processed element along with completion status. Job checkpoints and public next cursors serve different purposes.

## 10. Checkpoints and data mutations during scrolling

### 10.1. Save the position after successfully processed work

A windowed job may need to save checkpoints. Do not save the end-of-window boundary before the corresponding elements have been successfully processed.

If a job reads 3 elements, processes 1, and fails, yet already saved the 3rd element's position, a rerun may skip 2 unprocessed elements.

If per-element checkpointing is needed, the position at the processed index can provide the corresponding boundary. Still, checkpoint persistence and business side effects must be designed together.

### 10.2. Keyset does not provide exactly-once for work

What can happen:

```text
Business processing succeeds
      ↓
Process stops before writing checkpoint
      ↓
Re-run from old checkpoint
      ↓
Part of the work is executed again
```

The fact that keyset conditions do not re-return the boundary element does not solve failures between processing and saving state. The job may need idempotency or an appropriate transaction mechanism.

Do not conflate "not repeating records due to continuation condition" with "never re-executing business side effects".

### 10.3. Keyset does not freeze the dataset

During a traversal session, the following can occur:

- New records are inserted ahead of the boundary, so the current forward session does not read them.
- An unread record has its sort key modified and moves behind the already-traversed boundary, so it may be missed.
- An already-read record has its sort key modified and moves ahead into the unread side, so it may appear again.
- Deleted records reduce the number of remaining elements.

If `createdAt` is an immutable value and id is stable, some drift risks decrease. Yet that still does not create a snapshot for the entire filter or business data.

### 10.4. Watermarks require their own contract

A job can add a condition such as "only read data belonging to the range established at start time" using a watermark or data version. That condition must be maintained across continuations.

A single timestamp does not automatically freeze all updates, deletions, or backdated record imports. If you need an exact point-in-time set, choose a snapshot/versioning/consistency mechanism supported by the source.

A keyset position is only one part of the read protocol, not a replacement for overall consistency design.

## 11. Diagnosing typical errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Skipping some records with the same timestamp | Keeping only createdAt, missing tie-breaker key | Complete keyset and sort |
| Boundary record appears again | Condition does not exclude boundary in custom query | Comparison operators and equality branch |
| Windows overlap heavily | Continuing from the first element instead of the last processed element | Index passed to `positionAt` |
| Error when obtaining position | Empty window or index equal to size | Content check and valid index |
| Cannot extract keyset | Projection missing property or key is null | Result data and mapping |
| Token parses but query fails | Wrong key type or property name | Conversion from protocol to domain type |
| Data after token changes order | Sort/query version changed | Contract bound to the cursor |
| Data outside expected scope appears | Filter changed or OR branch escaped scope | Context and condition grouping |
| Scrolling remains slow on large data | Unsuitable index/access path | Actual query and execution plan |
| Job rerun repeats side effects | Checkpoint not atomic with work | Idempotency and processing design |
| Data duplicated/lost during updates | Sort keys or filtered set changing | Snapshot and immutability requirements |

### 11.1. Position construction errors differ from execution errors

`ScrollPosition.forward(keys)` constructing an object does not prove:

- The repository supports keyset.
- Key names exist in the domain.
- The projection can produce a corresponding position for the next window.
- The sort has full tie-breaking.
- An index can serve the query.

You must observe actual results and queries produced by the module in the project.

### 11.2. Do not use position as an absolute display ordinal

Counting "read 3 windows" can be useful for internal progress, yet keyset does not inherently provide absolute rank or the ability to jump to "page 100" when the boundary there is unknown.

If the UI requires total page counts and random jumping by page number, evaluate a different pagination contract or a suitable boundary-caching design.

## 12. Verification expectations with sample data

With the stated sort and data, and window size 3:

| Read | Input position | Expected content | Has next |
|---|---|---|---|
| 1 | Initial keyset | 505, 504, 503 | true |
| 2 | After `(11:00, 503)` | 502, 501, 500 | true |
| 3 | After `(10:58, 500)` | 499 | false |

Additional scenarios to verify in a real project:

1. Empty dataset: do not call positionAt on empty content.
2. Total elements equal to window size: do not infer hasNext from length alone.
3. More than one window sharing the same primary sort value: do not drop elements with the same timestamp.
4. Restoring tokens preserves exact types and precision.
5. Boundary record deleted while full keyset remains intact.
6. Projection missing a key: detect the error rather than producing a wrong token.
7. Null key in data: identify violation of usage preconditions.
8. Token belonging to a different sort/filter/tenant: handled under an appropriate rejection policy.
9. Updating sort keys during traversal: evaluate behavior against consistency requirements.
10. Job stops mid-processing and saves checkpoint: verify rerun capability.

A mock repository returning pre-built `Window` instances does not prove the query creator builds the right keyset condition. It can be helpful for loop logic, yet key-based filtering must be verified against the corresponding infrastructure.

There is no need to run a count query to confirm position types. Verifications for totals and verifications for boundaries are two separate goals.

## 13. Applied exercises

### Exercise 1: Keyset with timestamp only

The first window has ids 505, 504, 503, all with createdAt equal to 11:00. Id 502 still exists at the same timestamp. Why is using only `createdAt < 11:00` wrong?

**Solution hint:** That condition skips id 502. You need a keyset with a tie-breaker criterion and an equality branch on createdAt followed by comparing id in the corresponding direction.

### Exercise 2: Do not replace lexicographical comparison with a simple AND

Someone writes:

```text
createdAt < lastCreatedAt AND id < lastId
```

Why is this not equivalent to continuing along `createdAt DESC, id DESC`?

**Solution hint:** Once createdAt is already smaller, the record comes after the boundary regardless of whether id is greater or smaller than lastId. The AND condition mistakenly excludes records with older timestamps but larger ids. You must compare the first criterion first, and only check id when timestamps are equal.

### Exercise 3: Choosing the index for position

A window has 3 elements. To continue after all processed elements, should you use index 0, 2, or 3?

**Solution hint:** Use 2, i.e., `size() - 1`. Index 0 continues after the first element and may re-read the remaining already-processed items; index 3 is out of bounds.

### Exercise 4: Is DESC backward?

The query sorts `createdAt DESC`. The application wants to read from newest to oldest in the exact query order. Is it mandatory to create a backward position?

**Solution hint:** No. That is forward along a descending sort. Position direction is distinct from a property's ASC/DESC direction.

### Exercise 5: Converting key types on restore

A token has id as the string `"503"` and createdAt as an ISO timestamp. Should the raw JSON map be passed into the query without validation?

**Solution hint:** No. You must restore proper domain types, validate key names against the known query, preserve precision, and verify the token belongs to the right context.

### Exercise 6: Boundary record deleted

You retained the full `createdAt` and id of the last record. That record is deleted before the next read. Is it mandatory to reload the record to continue?

**Solution hint:** Not merely to learn the boundary values, since you already retained them. The query can compare from those values. However, the overall dataset can still change and there is no snapshot from keyset alone.

### Exercise 7: Projection with only total amount

The sort needs createdAt and id, but the query projection only contains total. Can a valid position be created from that projection alone?

**Solution hint:** It lacks the values needed for the infrastructure to extract the keyset. The internal query/projection must supply all required properties per module requirements; public DTOs can be built after the position has been properly obtained.

## 14. Key takeaways

- `KeysetScrollPosition` represents a boundary value set and direction, not an offset or page number.
- Queries need deterministic, tie-breaking sorts; the keyset must cover the components needed for that ordering.
- Multi-key continuation is lexicographical comparison, with equality branches for preceding criteria.
- Use the position provided by `Window` at a valid element; check for empty and hasNext.
- Forward/backward direction is not synonymous with ASC/DESC direction.
- Keys must be non-null and extractable from the result/projection within module-supported scope.
- Tokens must preserve exact types, precision, and query context; metadata does not grant access rights on its own.
- Keyset does not create a snapshot and does not guarantee exactly-once; checkpoints and consistency require separate design.
