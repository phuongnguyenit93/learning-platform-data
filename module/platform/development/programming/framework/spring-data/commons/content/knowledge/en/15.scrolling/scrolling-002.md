# OffsetScrollPosition and the Meaning of Starting Position

In Spring Data's offset scrolling, a position usually represents the point already passed, not the next element to return. Therefore, `ScrollPosition.offset()` and `ScrollPosition.offset(0)` are two different states.

If you confuse these two states, an initial read may skip the first element, or a subsequent read may duplicate or omit elements at the window boundary.

In the **Scrolling** chapter of the `SPRING_DATA_COMMONS` module, this lesson explains the contract of `OffsetScrollPosition`, how to start and continue a scroll pass, and the limitations of offsets on a mutable dataset. Repository examples require a store module and version with corresponding scrolling support; declaring Commons types alone does not make every store support the same query mechanism.

## 1. Placing OffsetScrollPosition on the scrolling map

A scrolling pass usually has three components:

| Component | Role |
| --- | --- |
| Query ordering | Determines the sequence of elements in the result set |
| `ScrollPosition` | Position used to start or continue reading |
| `Window<T>` | A window of results together with continuation metadata |

`OffsetScrollPosition` is a form of `ScrollPosition` based on a numeric position within an ordered result set. It differs from keyset position, which describes the continuation point using sort key values according to the mechanism supported by the store.

Types used in this lesson:

```java
import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
```

Do not interpret the name "position" as an entity ID. If the element at index 2 has ID 9000, offset position 2 is still position 2 in the query result, not a request to find ID equal to 2 or 9000.

## 2. Two states: initial and a specific offset

### 2.1. Initial: no element has been passed yet

```java
OffsetScrollPosition start = ScrollPosition.offset();
```

This is the starting position, which you can picture as sitting before the first element of the result set.

```java
boolean initial = start.isInitial(); // true
```

An offset scrolling query starting at the initial position begins fetching from the first element, if present.

### 2.2. Specific offset: continue after the element at that position

```java
OffsetScrollPosition afterFirst = ScrollPosition.offset(0);
```

This is a specific position, not initial:

```java
boolean initial = afterFirst.isInitial(); // false
long offset = afterFirst.getOffset();     // 0
```

Scrolling has semantics of continuing **after** the given position. Therefore, offset 0 means the element at index 0 is already before the continuation boundary; the next window starts from index 1.

```text
Initial:
  | [0] [1] [2] [3] ...
  ↑ start fetching from here

Offset 0:
    [0] | [1] [2] [3] ...
        ↑ continue after element 0
```

### 2.3. Initial is not a hidden offset 0

The two objects have different meanings:

| Creation method | `isInitial()` | Where does the read start? |
| --- | --- | --- |
| `ScrollPosition.offset()` | true | First element, index 0 |
| `ScrollPosition.offset(0)` | false | After element at index 0, i.e., from index 1 |
| `ScrollPosition.offset(2)` | false | After element at index 2, i.e., from index 3 |

Do not replace the no-argument factory with a factory taking 0 when initializing a loop.

## 3. getOffset is only used when there is a specific offset

For a specific position:

```java
OffsetScrollPosition position = ScrollPosition.offset(5);
long lastIndex = position.getOffset(); // 5
```

For initial, there is no specific offset to read under this contract. Calling `getOffset()` on initial is rejected with an `IllegalStateException`.

You need to check the state:

```java
OffsetScrollPosition position = ScrollPosition.offset();

if (position.isInitial()) {
    System.out.println("Starting before the first element");
} else {
    System.out.println("Continuing after index " + position.getOffset());
}
```

When logging or serializing a checkpoint, do not call `getOffset()` unconditionally and assume initial returns 0.

### 3.1. Do not use a negative number to represent initial

The factory accepting a specific offset requires a non-negative value. Do not use:

```java
ScrollPosition.offset(-1);
```

to stand in for the starting position. Use the explicitly meaningful `ScrollPosition.offset()` factory instead of relying on an assumption about an internal sentinel.

What matters at the API level is the `isInitial()` state, not how an implementation stores that state in a field.

## 4. Example with an explicitly ordered result set

Suppose a query finds active customers ordered by `id ASC`, and at the time of observation the data is:

| Index in query result | Customer ID |
| --- | --- |
| 0 | 10 |
| 1 | 20 |
| 2 | 30 |
| 3 | 40 |
| 4 | 50 |
| 5 | 60 |
| 6 | 70 |
| 7 | 80 |

The index is the position in the **filtered and ordered result**, not the physical row number in the database and not the ID.

Suppose each window fetches at most 3 elements:

| Input position | Starting fetch index | IDs in next window |
| --- | --- | --- |
| Initial | 0 | 10, 20, 30 |
| Offset 0 | 1 | 20, 30, 40 |
| Offset 2 | 3 | 40, 50, 60 |
| Offset 5 | 6 | 70, 80 |
| Offset 7 | 8 | Empty in this dataset |

If the first call uses offset 0, customer ID 10 is skipped. There is no required exception to warn about that intent: requesting offset 0 is a valid continuation request, just not an initial request.

### 4.1. Formula distinguishing boundary and next index

In the forward offset scrolling model:

```text
Initial:
  starting fetch index = 0

Offset k, with k >= 0:
  starting fetch index = k + 1
```

This formula explains the position semantics. At execution time, the store may have its own representation limits and costs; do not treat every large long value as a request supported by the backend or executable efficiently.

### 4.2. Position belongs to the query, not the entity itself

The same customer ID 40 may be at index 3 when filtering active customers by ID, yet at a different index when filtering by city or sorting by creation date.

Therefore, do not take an offset from one query, reuse it with another query, and expect to continue from the same entity. Filters and ordering are part of the position's context.

## 5. Obtaining the continuation position from Window

An illustrative repository:

```java
import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    Window<Customer> findFirst3ByActiveTrueOrderByIdAsc(
        OffsetScrollPosition position
    );
}
```

Assume `Customer` is a domain type with `id` and `active`, mapped appropriately by the module. The method uses a limit of 3, an active filter, and ascending ID order. The module and version must support derived queries returning `Window` with offset scrolling.

First read:

```java
Window<Customer> first = repository
    .findFirst3ByActiveTrueOrderByIdAsc(ScrollPosition.offset());
```

If the content is IDs 10, 20, 30, the last element's position is obtained with:

```java
ScrollPosition boundary = first.positionAt(first.size() - 1);
```

`positionAt` returns the general `ScrollPosition` contract. In the example's offset flow, the expected position is an `OffsetScrollPosition` with offset 2.

### 5.1. The index passed to positionAt is a local index

`positionAt(2)` refers to the third element **within the current Window**, and does not mean it always produces a global offset of 2.

| Window | Content | Local index of last item | Offset of last item |
| --- | --- | --- | --- |
| First | 10, 20, 30 | 2 | 2 |
| Second | 40, 50, 60 | 2 | 5 |
| Third | 70, 80 | 1 | 7 |

Window holds the mechanism linking an element to its position in the query. Using `positionAt` avoids recalculating manually from the window number and expected size.

### 5.2. Do not get the last position of an empty Window

When `window.size()` is 0, `window.size() - 1` is -1 and is not a valid element index.

Check for emptiness before calling `positionAt`. Also do not use an index equal to `window.size()` to ask for "the position after the window"; the API takes the index of an element that has a position, not an index outside the content.

### 5.3. Use the right ScrollPosition type

If the repository accepts `OffsetScrollPosition`, you need to narrow the general position to the exact type defined for the flow. Example with a type check in Java 17:

```java
ScrollPosition boundary = window.positionAt(window.size() - 1);

if (!(boundary instanceof OffsetScrollPosition next)) {
    throw new IllegalStateException(
        "Offset flow received an incompatible ScrollPosition type"
    );
}

Window<Customer> following = repository
    .findFirst3ByActiveTrueOrderByIdAsc(next);
```

This snippet is not a keyset-to-offset conversion. It verifies that the result belongs to the exact scrolling mechanism the application is using.

## 6. Loop for reading each Window

The example below uses `Consumer` to represent the processing step for each customer:

```java
import java.util.function.Consumer;

import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

static void scan(
    CustomerRepository repository,
    Consumer<Customer> handler
) {
    OffsetScrollPosition position = ScrollPosition.offset();

    while (true) {
        Window<Customer> window = repository
            .findFirst3ByActiveTrueOrderByIdAsc(position);

        if (window.isEmpty()) {
            return;
        }

        for (Customer customer : window) {
            handler.accept(customer);
        }

        if (!window.hasNext()) {
            return;
        }

        ScrollPosition boundary = window.positionAt(window.size() - 1);
        if (!(boundary instanceof OffsetScrollPosition next)) {
            throw new IllegalStateException(
                "An offset position is required to continue"
            );
        }

        position = next;
    }
}
```

Place the method in an appropriate class when implementing. The example assumes the filter and ordering stay unchanged, and that processing does not shift the result set in a way that breaks offset assumptions; such mutations are analyzed later.

### 6.1. Three decision points of the loop

1. **Start with initial**, not with offset 0.
2. **Process the content, then use the Window's continuation info**, instead of guessing that every window with 3 items still has more data.
3. **Obtain the position of the last element**, instead of manually adding a fixed number to the position.

With the eight-customer dataset, the flow is:

```text
Initial
  -> [10, 20, 30]
     continue after offset 2
  -> [40, 50, 60]
     continue after offset 5
  -> [70, 80]
     no next Window according to received metadata
```

`hasNext()` is navigation metadata of the Window. It is not the total element count of the entire dataset and does not guarantee the dataset has not changed after the window was read.

### 6.2. Do not use size equal to limit as proof of more data

If the result set has exactly 6 elements with a limit of 3, the second window still has all 3 items yet may already be the last window.

A module may fetch extra data to determine continuation capability in its own way. Callers should use the `hasNext()` contract instead of replacing it with a `window.size() == 3` comparison.

### 6.3. Window is not a Page with a total count

Window helps process data in chunks and continue from a position. It does not publish `totalElements` like Page and is not a request to compute total page counts.

Do not use the item count of the current Window as the total dataset count. Nor is there a need to load all Windows just to know the continuation position of the current window.

## 7. Checkpoints must reflect successfully processed elements

The loop example above processes the whole Window before reading further. For a process with persistent checkpoints, you must clearly define what the checkpoint means.

Suppose the first Window is:

```text
Local index:        0   1   2
ID:               10  20  30
Offset:            0   1   2
```

If only IDs 10 and 20 were successfully processed, the appropriate continuation position given a stable query state is the position of ID 20:

```java
ScrollPosition checkpoint = window.positionAt(1);
```

The corresponding offset is 1. The next read starts from index 2 and can return IDs 30, 40, 50.

If you immediately save the end of the Window (offset 2) while ID 30 has not finished processing, the continuation will start after ID 30. Having read an element does not automatically mean processing that element is complete.

### 7.1. Read position and completion position can differ

| Concept | Meaning |
| --- | --- |
| Last loaded Window position | How far data has been received |
| Last successfully processed position | How far work has been completed |
| Saved checkpoint | The point that recovery will rely on |

The three positions may coincide in a simple workflow, but should not be assumed to always coincide.

### 7.2. OffsetScrollPosition does not provide exactly-once

If saving processing results and saving the checkpoint are two non-atomic operations, a failure between them can lead to duplicate processing or skipped items depending on how the process is structured.

Transactions, idempotency, and recovery strategies belong to the application's processing design. A position object only describes a continuation point; it does not inherently guarantee each entity is processed exactly once.

Even a checkpoint based on the last successful item requires the result set to have suitable stability assumptions. If items before the checkpoint are added or deleted, the numeric position may point to a different boundary.

## 8. Comparison with rows to skip and page numbers

An "offset" value in another API may represent **the number of rows to skip**. `OffsetScrollPosition` specifically represents **the last index lying before the continuation boundary**.

To start at index s:

```text
s = 0  -> initial
s > 0  -> ScrollPosition.offset(s - 1)
```

Example helper converting according to that semantics:

```java
static OffsetScrollPosition positionForRowsToSkip(long rowsToSkip) {
    if (rowsToSkip < 0) {
        throw new IllegalArgumentException(
            "Number of rows to skip must not be negative"
        );
    }

    return rowsToSkip == 0
        ? ScrollPosition.offset()
        : ScrollPosition.offset(rowsToSkip - 1);
}
```

The helper only converts the numeric semantics; it does not solve backend limitations or costs.

### 8.1. Example when starting from PageRequest conventions

With zero-based page index and size 3:

| Page index | Rows to skip | Corresponding scrolling position | Expected first element in example data |
| --- | --- | --- | --- |
| 0 | 0 | Initial | ID 10 |
| 1 | 3 | Offset 2 | ID 40 |
| 2 | 6 | Offset 5 | ID 70 |

If you take rows to skip as 3 and pass it straight to `ScrollPosition.offset(3)`, the read starts from index 4, which is ID 50. One extra element has been skipped compared to the intent.

If your stack version provides conversion APIs between pagination and scrolling abstractions, use the exact contract of those APIs and verify boundaries. Do not assume any value called "offset" can be copied back and forth verbatim.

### 8.2. Three numbers that should be named differently

```text
pageNumber        = page number
rowsToSkip        = number of elements to skip before starting to fetch
lastConsumedIndex = index already passed in offset position semantics
```

Naming variables such as `lastConsumedIndex` or `rowsToSkip` when appropriate helps readers clearly see the required conversion. A generic variable named `offset` easily hides the off-by-one difference.

## 9. Representing the starting position in requests or checkpoints

If exposing the position outside the process, you must preserve the distinction between initial and offset 0.

An illustrative contract might use two explicit states:

```json
{
  "mode": "offset",
  "initial": true
}
```

And:

```json
{
  "mode": "offset",
  "initial": false,
  "lastIndex": 0
}
```

This is an application-designed format, not a mandatory JSON format from Commons. The first state fetches from the first element; the second state continues after the first element.

### 9.1. A convention using an absent value

If the contract chooses "no lastIndex means initial", the conversion can be expressed as:

```java
static OffsetScrollPosition decodeCheckpoint(Long lastConsumedIndex) {
    if (lastConsumedIndex == null) {
        return ScrollPosition.offset();
    }

    if (lastConsumedIndex < 0) {
        throw new IllegalArgumentException(
            "Checkpoint offset must not be negative"
        );
    }

    return ScrollPosition.offset(lastConsumedIndex);
}
```

Comparing the two helpers in this lesson:

| Input 0 | Result | Reason |
| --- | --- | --- |
| `positionForRowsToSkip(0)` | Initial | Skip no elements |
| `decodeCheckpoint(0L)` | Offset 0 | Already passed the element at index 0 |

They accept two different kinds of meaning, so do not interchange them just because both process a number.

At an HTTP or message boundary, do not let a default primitive value of 0 erase the information "caller did not send a checkpoint". You need to preserve the absent state according to the chosen contract before creating a non-null position object for the repository.

### 9.2. Tying the checkpoint to the query context

A checkpoint containing only an offset number is not enough to describe the query it belongs to. If the process needs to recover meaningfully, it must consistently retain or re-establish factors such as:

- Filter criteria and data scope of the scroll pass.
- Ordering and how equal values are broken apart.
- Version of the checkpoint contract if changes occur.
- Whether the saved point means "read" or "successfully processed".

The data access context must still be properly established by the application when continuing to read. A checkpoint does not grant permission to view data on its own and does not turn an offset into a position shared across arbitrary queries.

If not using a custom format, you still must ensure the chosen serialization mechanism can handle initial without trying to call `getOffset()` as on a specific position.

## 10. Changing result sets shift numeric positions

Maintaining a unique ordering eliminates one source of ambiguity, but does not make numeric positions resilient to all data mutations.

Suppose IDs 10, 20, 30 have been read and offset 2 is saved. Each scenario below starts from the initial data in section 4 and then mutates before the next read:

| Change | Start of new result set | First element after offset 2 | Consequence |
| --- | --- | --- | --- |
| No change | 10, 20, 30, 40, 50, ... | 40 | Continues as expected |
| Insert ID 5 before already-read items | 5, 10, 20, 30, 40, ... | 30 | May re-read an already-processed item |
| Delete ID 10 | 20, 30, 40, 50, 60, ... | 50 | May skip unprocessed ID 40 |

Offset 2 still means continue after index 2 of the current query. It does not remember that index 2 previously corresponded to ID 30.

### 10.1. A handler mutating the filter condition is a particularly important case

The example method only searches for `active = true`. If the handler finishes processing the first three items and sets them to `active = false`, the remaining matching set starts with:

```text
40, 50, 60, 70, 80
```

Continuing after offset 2 on the new set starts from ID 70, not ID 40. Items 40, 50, 60 can be skipped even though IDs are always sorted ascending.

Therefore, do not mechanically use an offset loop for a job that causes items before the boundary to drop out of the query set.

The design may need a fixed set of IDs, a read approach with appropriate consistency, or a key-based continuation mechanism if supported by the module and problem domain. Choose based on processing requirements; `OffsetScrollPosition` does not provide a snapshot on its own.

### 10.2. Ordering with a tie-breaker is still necessary

If sorting only by a timestamp that has many equal values, the order among items may be under-determined even without active data modifications.

A unique criterion like ID in the example, or an appropriate tie-breaker after the business criterion, gives positions clearer meaning on the target dataset.

This is a helpful condition for scrolling, but it does not solve insertions/deletions or sort-key updates shifting indices.

## 11. Offset is not synonymous with keyset or server cursor

### 11.1. A position object does not guarantee low deep-read cost

For many stores, deep offset queries may still have to traverse or discard many elements before fetching the desired window. A window containing only 3 items does not prove the total backend work corresponds to just 3 items.

Cost depends on the store, query, indexes, and data. The `OffsetScrollPosition` type does not automatically turn an offset query into a key-based seek.

Window size limits, query scope, and scroll depth are application decisions that need evaluation against actual capabilities. An offset value that is valid at the Commons level can still exceed practical limits or backend representation limits.

### 11.2. Do not assume an open ResultSet spans across all calls

Each repository call taking a position and returning a Window may be a separate query depending on the implementation. The abstraction does not require keeping a database cursor or a transaction open across the entire loop.

Therefore, do not infer that "being in the same scan loop" means every Window sees a single snapshot. Resource lifecycle and consistency levels belong to the store and data access configuration.

### 11.3. Keyset has different position semantics

Offset relies on numeric position. Keyset scrolling uses key values along the query ordering to express the boundary, as provided by the module.

Do not construct an offset from the last ID and treat it as a keyset, and do not cast a keyset position to an offset to continue another method. The two mechanisms have different support requirements and query generation strategies.

If switching strategies, revisit the position type, ordering, data needed to create checkpoints, and recovery contract. A shared `ScrollPosition` name does not mean every implementation can be swapped as-is.

## 12. Practice scenarios to verify boundaries

Use data with IDs 10 through 80 as in the table in section 4, with at most 3 items per Window. Each scenario is evaluated on the corresponding stable dataset:

| Scenario | What to verify |
| --- | --- |
| Start with `ScrollPosition.offset()` | First item is ID 10 |
| Start with `ScrollPosition.offset(0)` | First item is ID 20 |
| Continue from last position of first Window | Next Window has IDs 40, 50, 60 |
| Call `positionAt(2)` on the second Window | Receives offset 5, not 2 |
| Continue from offset 5 | Receives IDs 70, 80 |
| Complete only first two items then save second item's position | Next read starts again from ID 30 |
| Query has no data | Stops without calling positionAt with index -1 |
| Call getOffset on initial | Rejected per the API contract |
| Create a negative specific offset | Rejected, does not replace initial |
| Convert rowsToSkip 3 into a position | Uses offset 2 and starts from ID 40 |
| Serialize then restore offset 0 | Remains a specific position, not turned into initial |

These are practice design scenarios, not results of a test suite executed in this lesson.

You should use IDs that do not match indices to catch confusing "position" with "identifier". Data with IDs 0, 1, 2 can mask that difference in an overly simple example.

To see the impact of data mutations, run separate scenarios for inserting, deleting, or toggling `active` between two Window fetches. Do not mix them with stable-data scenarios and attribute every discrepancy to an off-by-one bug.

## 13. Diagnosing common errors

| Symptom | What to check |
| --- | --- |
| First read misses the first item | Was offset 0 used instead of initial |
| Next read misses one item at the boundary | Was rows-to-skip taken and used directly as position |
| Later Window repeats initial items | Was offset manually built from local index instead of positionAt |
| Logging or serialization fails right at start of scan | Was getOffset called on initial |
| Index error on empty query | Was positionAt(size - 1) called before checking emptiness |
| Missing items after partial Window processing | Was checkpoint saved by last loaded item instead of last completed item |
| Processing updates active and many items are skipped | Did the matching set shrink before the offset boundary |
| Same checkpoint with different query gives strange results | Are filter and ordering still in the same context |
| Deep offsets get progressively slower | Cost of skipping data and backend limits, not just Window size |
| ScrollPosition type error | Is the method receiving the position of the right strategy |

When investigating, log four pieces of information: whether the input position is initial, the specific offset if any, the IDs/order of items in the Window, and the position used for the next call. Separating index from ID reveals boundary errors faster than a log that only records "current offset".

## 14. Check your understanding

1. Why is `ScrollPosition.offset()` different from `ScrollPosition.offset(0)`?
2. Which index does the next read start from when given offset 5?
3. Why should `getOffset()` not be called unconditionally when a position may be initial?
4. Does `window.positionAt(2)` take a local index or a global offset?
5. Why can the second Window have its last element at local index 2 yet have offset 5?
6. To skip exactly 6 elements, which position should be used according to this lesson's conversion helper?
7. When processing fails on the third item, is the Window's last checkpoint necessarily a valid processing checkpoint?
8. Does sorting by unique ID prevent offsets from shifting when data is deleted?
9. Why does a position not inherently provide a snapshot or exactly-once guarantee?

When using offset scrolling, treat a position as **the continuation boundary after the element already passed**, with initial as a distinct state before the first item. Starting with the right factory, obtaining the continuation position from the Window, and keeping the query context consistent will prevent most confusion between indices, rows to skip, and entity identifiers.
