# The Difference Between ScrollPosition.offset() and offset(0)

## Lesson objectives

In Spring Data's offset scrolling, a scroll position describes the marker to continue reading **after**. Therefore, `ScrollPosition.offset()` and `ScrollPosition.offset(0)` have different meanings even though both are often associated with "starting from 0".

After this lesson, you will be able to:

- Distinguish an initial position from a specific offset position.
- Explain why using `offset(0)` for the first read can skip the first element.
- Obtain the continuation position from `Window` without manually adding the wrong offset.
- Intentionally convert between the number of elements to skip and an offset scrolling marker.
- Preserve the distinction between INITIAL and AFTER when storing or passing a cursor.

The examples use the Scrolling API of Spring Data Commons in a supported release line, together with a storage module that supports query methods returning `Window<T>`. Having the abstraction in dependencies does not guarantee every store or every query type supports scrolling.

## 1. Two non-equivalent factories

```java
import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.ScrollPosition;

OffsetScrollPosition initial = ScrollPosition.offset();
OffsetScrollPosition afterFirst = ScrollPosition.offset(0);
```

| Expression | Meaning | First element that may be read next |
| --- | --- | --- |
| `ScrollPosition.offset()` | Initial position, no element passed yet | Element at index 0 |
| `ScrollPosition.offset(0)` | Continue after element at index 0 | Element at index 1 |

A specific offset is a marker with exclusive semantics: continue after the marker, without re-reading the element at the marker.

You can picture it as:

```text
                    Index:      0      1      2      3
                                A      B      C      D

Initial position:          ↑
                        before A

offset(0) position:             ↑
                                after A, before B
```

The indices above belong to the filtered and sorted result set. They are not domain identifiers and do not necessarily match any `id` value.

If you want to read the entire set from the beginning, use `ScrollPosition.offset()` for the first call.

## 2. Offset scrolling uses the already-passed marker

Assume a stable result order:

| Index in result | Product id |
| --- | --- |
| 0 | 10 |
| 1 | 20 |
| 2 | 30 |
| 3 | 40 |
| 4 | 50 |
| 5 | 60 |
| 6 | 70 |
| 7 | 80 |

With a window of at most three elements:

| Passed position | Elements preceding the new read | Expected content |
| --- | --- | --- |
| `offset()` | 0 | 10, 20, 30 |
| `offset(0)` | 1 | 20, 30, 40 |
| `offset(2)` | 3 | 40, 50, 60 |
| `offset(5)` | 6 | 70, 80 |
| `offset(7)` | 8 | Empty |

For a specific offset `o`, the starting index of the next read has the meaning:

```text
 nextStartIndex = o + 1
```

For the initial position:

```text
 nextStartIndex = 0
```

This is the difference between **already-passed marker** and **number of elements to skip**. Do not convert both concepts into the same number without changing the rule.

### Do not infer offset from id

After reading the product with id 30 at index 2, its offset marker is 2, not 30. Passing `ScrollPosition.offset(30)` does not mean continuing after product id 30; it describes a different position in the result set.

If you want to continue based on key values and ordering, that is the keyset scrolling approach in a store that supports it, using a different type of position information.

## 3. Identifying an initial position via the API

```java
OffsetScrollPosition initial = ScrollPosition.offset();
OffsetScrollPosition zero = ScrollPosition.offset(0);

boolean firstIsInitial = initial.isInitial(); // true
boolean secondIsInitial = zero.isInitial();   // false
long secondOffset = zero.getOffset();         // 0
```

`isInitial()` is the way to distinguish the starting state. Do not treat every position associated with the number 0 as initial.

### Do not read a finite offset from initial as an ordinary value

An initial position does not yet have a specific offset of a passed element. Do not call `getOffset()` on initial to get a "starting offset"; the API does not provide it under that contract and the call may throw a state exception such as `IllegalStateException`.

A function describing a position for logging or inspection might look like:

```java
static String describe(OffsetScrollPosition position) {
    if (position.isInitial()) {
        return "INITIAL";
    }

    return "AFTER_INDEX_" + position.getOffset();
}
```

Do not rely on an internal sentinel value and do not call `offset(-1)` yourself to construct initial. Use the no-argument factory to express the initial state via the public API.

## 4. Example repository returning Window

Assume the Product domain type has `id`, `tenantId`, and `active`. Use ascending id order for illustration, with unique ids within a tenant scope:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

interface ProductScrollRepository extends Repository<Product, Long> {

    Window<Product> findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
            String tenantId, ScrollPosition position);
}
```

The example requires a module supporting derived queries with this Scrolling API. All calls in this lesson pass an offset position; a signature accepting ScrollPosition does not mean every position type is supported by every store.

In the illustrated scrolling contract:

- `TenantId` and `ActiveTrue` restrict the data scope.
- `OrderByIdAsc` defines the ordering.
- `First3` sets the maximum size of the window fetched in each call.
- `ScrollPosition` is the special parameter describing the continuation point.
- `Window<Product>` holds the content along with position info and whether a next window exists.

The window size here serves multi-batch reading. Do not misunderstand that the entire scrolling process is only allowed to read three products and then stop on its own.

### Comparing the two first calls

```java
Window<Product> fromBeginning = repository
        .findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, ScrollPosition.offset());

Window<Product> afterIndexZero = repository
        .findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, ScrollPosition.offset(0));
```

With the eight-product dataset from the previous section:

```text
fromBeginning  → 10, 20, 30
afterIndexZero → 20, 30, 40
```

Both queries can execute validly. The bug of using `offset(0)` to start is not necessarily an exception; it can be silently skipped data.

## 5. Obtaining the continuation marker from Window

After the first read:

```java
Window<Product> first = repository
        .findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, ScrollPosition.offset());
```

If `first` has three elements, the indices inside the window are 0, 1, and 2. The position of the last element is obtained with:

```java
ScrollPosition resumeAfterLast = first.positionAt(first.size() - 1);
```

With the first window containing ids 10, 20, 30, that position corresponds to offset marker 2. The next read starts after the element at marker 2:

```java
Window<Product> second = repository
        .findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
                tenantId, resumeAfterLast);
```

The result is ids 40, 50, 60 on stable data.

### Index within Window and global offset are two different values

| Window | Content | Index of last element in window | Offset of last element in result set |
| --- | --- | --- | --- |
| 1 | 10, 20, 30 | 2 | 2 |
| 2 | 40, 50, 60 | 2 | 5 |
| 3 | 70, 80 | 1 | 7 |

`positionAt(...)` takes the local index of the element within the Window and provides the corresponding ScrollPosition. Do not call `offset(window.size() - 1)` yourself after every window, because starting from the second window that approach would jump back to too early a marker.

Also do not use `positionAt(window.size())`: that index lies after the last element and is not a valid element from which to obtain a position.

### Do not add 1 to the returned marker

If the last element has offset 2, pass that exact marker to read after it. Manually changing it to `offset(3)` will request continuing after the element at index 3, skipping an extra element.

Exclusive semantics are already handled by the infrastructure; callers do not need to add an extra offset.

## 6. Loop for reading multiple windows

```java
import java.util.function.Consumer;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

void consumeAll(
        ProductScrollRepository repository,
        String tenantId,
        Consumer<Product> consumer) {

    ScrollPosition position = ScrollPosition.offset();

    while (true) {
        Window<Product> window = repository
                .findFirst3ByTenantIdAndActiveTrueOrderByIdAsc(
                        tenantId, position);

        if (window.isEmpty()) {
            break;
        }

        for (Product product : window) {
            consumer.accept(product);
        }

        if (!window.hasNext()) {
            break;
        }

        position = window.positionAt(window.size() - 1);
    }
}
```

The illustrative method is placed inside an application class. Key points:

1. Initialize with the no-argument `offset()` factory.
2. Check for an empty window before obtaining an element's position.
3. Process the elements of the current window.
4. Only request the next window when the result reports more data exists.
5. Use the position of the last processed element as the continuation marker.

With the illustrative data, the sequence of windows is:

```text
INITIAL
   ↓
10, 20, 30       last marker: offset(2)
   ↓
40, 50, 60       last marker: offset(5)
   ↓
70, 80          no next window
```

If persisting a checkpoint for a data processing task, only record the marker after the corresponding data chunk has been successfully processed by design. Having a ScrollPosition does not automatically guarantee exactly-once processing effects; retries and idempotency still belong to the task's contract.

## 7. Comparison with Pageable and backend offset

A common source of confusion is carrying the meaning of SQL OFFSET or Pageable over to offset scrolling.

With Pageable, offset usually means the number of elements to skip. With a specific OffsetScrollPosition, the number describes the marker of the element already passed.

Example with size 3:

| Page request | Number of elements to skip | Equivalent offset scrolling position for starting point |
| --- | --- | --- |
| PageRequest page 0 | 0 | `ScrollPosition.offset()` |
| PageRequest page 1 | 3 | `ScrollPosition.offset(2)` |
| PageRequest page 2 | 6 | `ScrollPosition.offset(5)` |

This correspondence assumes the same data, same filters, and same ordering. It describes the starting point; it does not assert that Page and Window have the same metadata or query cost.

### Converting number of elements to skip into a marker

If writing an adapter whose input is a count of skipped elements, you can use an explicit conversion function:

```java
static OffsetScrollPosition positionForSkippedCount(long skippedCount) {
    if (skippedCount < 0) {
        throw new IllegalArgumentException(
                "Number of skipped elements must be greater than or equal to 0");
    }

    return skippedCount == 0
            ? ScrollPosition.offset()
            : ScrollPosition.offset(skippedCount - 1);
}
```

This is an application helper, not an additional Spring Data factory.

If the Pageable version in use provides an API to convert to ScrollPosition, use it according to that version's exact contract and verify the boundary. Do not write `ScrollPosition.offset(pageable.getOffset())` yourself simply because both APIs contain the word offset: that pairing can skip one extra element.

Unpaged does not automatically provide a finite offset to convert into an equivalent scroll position. Make a separate decision if the adapter allows unpaged input.

## 8. Storing or passing a cursor without losing state

An offset scrolling token needs to preserve the distinction between the initial position and a specific marker of 0.

Two illustrative structures:

```json
{
  "mode": "OFFSET",
  "state": "INITIAL"
}
```

```json
{
  "mode": "OFFSET",
  "state": "AFTER",
  "offset": 0
}
```

The first token starts from the first element. The second token continues after the first element.

This is an illustrative application schema, not a mandatory default serialization format from Spring Data. When decoding, restore the right factory:

```text
INITIAL  → ScrollPosition.offset()
AFTER 0  → ScrollPosition.offset(0)
AFTER 5  → ScrollPosition.offset(5)
```

### Do not normalize initial into offset 0

If a system stores every position as a single numeric field and uses 0 to stand in for the initial state, restoring it with `offset(0)` will drop the first element.

Conversely, if every offset 0 is treated as initial, a cursor that truly indicates the first element has already been processed will re-read that element.

You need a discriminator, a separate state, or another representation that preserves the information. Do not infer the state from the bare number 0 alone.

### Position is also tied to query context

Offset 5 in a list ordered by `id ASC` does not have the same meaning as offset 5 in a list ordered by `createdAt DESC`. Likewise, changing tenant, status, or filters alters the set the index refers to.

A cursor contract must ensure the resumed query keeps the exact authorized context. A cursor does not replace permission checks and does not inherently validate which tenant the caller is allowed to access.

## 9. Conditions for a continuation to be meaningful

### 9.1. Ordering must be deterministic

An ordering solely by `createdAt` may not distinguish elements with identical timestamps. With stores that support it, there should be a sufficiently distinguishing secondary key, such as `createdAt DESC, id DESC`.

In this lesson's example, `id ASC` keeps the ordering simple and clear if id is unique within a tenant scope. Do not assume every model has a globally unique id.

### 9.2. The right factory does not create a snapshot on its own

Suppose A, B, C have been read and marker offset 2 is held:

```text
Before change: A, B, C, D, E, F
```

If X is inserted before A:

```text
After change:  X, A, B, C, D, E, F
```

Continuing after index 2 will start at C, re-reading an already-processed element.

If A is deleted instead of inserting X:

```text
After change:  B, C, D, E, F
```

Continuing after index 2 will start at E, causing D to be skipped in the process.

This is the issue of shifting indices when data changes, distinct from the mistake of initializing with `offset(0)`. Fixing the initial factory does not automatically solve consistency across multiple queries.

If business requirements need to avoid this kind of shift, evaluate keyset scrolling or a snapshot/transaction mechanism suitable for the store. Those mechanisms also have their own requirements and limitations.

### 9.3. Deep offsets still have cost

The backend may have to traverse or process a large range before returning a window at a deep offset. A small Window does not automatically guarantee fetching it is cheap.

You need to examine filters, indexes, ordering, and backend capabilities. The difference between `offset()` and `offset(0)` is starting-point semantics, not two query optimization modes.

## 10. Common position-drift mistakes

| Usage | Consequence | Fix |
| --- | --- | --- |
| Using `offset(0)` for the first read | Skips the element at index 0 | Use `offset()` |
| Calling getOffset on initial like a regular offset | May throw a state error | Check `isInitial()` first |
| Using the last id as the offset | Jumps to an unrelated position | Obtain the marker from Window |
| Creating offset from size minus 1 after every window | Jumps back to too early a marker from subsequent windows | Use `window.positionAt(...)` |
| Adding 1 to the last element's marker | Skips an extra element | Pass the returned ScrollPosition as-is |
| Calling `positionAt(window.size())` | Exceeds element indices in the window | Use size minus 1 after checking non-empty |
| Always calling positionAt even when Window is empty | No element to get a position from | Handle empty first |
| Saving initial as number 0 then decoding with offset(0) | Loses the first element after restoration | Store the initial state separately |
| Changing filter or sort while keeping the same cursor | Marker points into a different set | Preserve context or restart per contract |

Not every mistake throws an exception. The most dangerous bug in this lesson is often a valid read that misses just one element, so you need a small enough test dataset to observe the first element.

## 11. Test datasets that distinguish the two factories

| Dataset | Using offset() | Using offset(0) |
| --- | --- | --- |
| Empty | Empty | Empty |
| Single element A | Returns A | Empty |
| Two elements A, B; window size 1 | Starts with A | Starts with B |
| Multiple elements, size 3 | Fetches from index 0 | Fetches from index 1 |

Testing only an empty set will not catch choosing the wrong factory, because both return empty. A single-element set is an especially clear case: using initial must read that element.

For multi-window flows, you should verify:

- Every element is read in the right order on stable data.
- The first element is not lost.
- Boundaries between two windows have no duplicates or omissions.
- A partial last window is still processed.
- An empty window does not lead to `positionAt(-1)`.
- Saving and restoring the cursor preserves the difference between initial and offset 0.

These cases test the starting-point contract. Scenarios where data changes between calls must be evaluated separately according to consistency requirements.

## 12. Practice exercises

### Exercise 1: Where does it start?

The sorted result set is A, B, C, D. The window has at most two elements. What content do the two calls `offset()` and `offset(0)` start with?

**Answer hint:** Initial `offset()` returns A, B. `offset(0)` continues after A, so it returns B, C.

### Exercise 2: Marker after the first window

The first window has three elements at global indices 0, 1, 2. Is the continuation marker offset 2 or offset 3?

**Answer hint:** Offset 2, because a specific position is used with continue-after-marker semantics. Offset 3 would skip the element at index 3 as well.

### Exercise 3: Local index

The second window consists of elements at global indices 3, 4, 5. Should `window.positionAt(2)` be interpreted as going back to offset 2?

**Answer hint:** No. Argument 2 is the local index within the Window; the position provided for the last element corresponds to global offset 5 in the example.

### Exercise 4: Token with only the number 0

A system stores the initial token as the number 0, then restores every number using `ScrollPosition.offset(value)`. Does it preserve the meaning of initial?

**Answer hint:** No. `offset(0)` is after the first element, not initial. You need to store the initial state separately.

### Exercise 5: Converting from PageRequest

You want to skip the first six elements and then read further. For the starting point, should you use `offset(6)` or `offset(5)`?

**Answer hint:** Offset 5, because that is the marker of the last element among the six skipped elements. To skip 0 elements, use the no-argument factory.

### Exercise 6: Re-reading after data changes

Does properly initializing with `offset()` guarantee no duplicate or skipped elements if data is inserted or deleted before the marker between queries?

**Answer hint:** No. Offset is a position in the result set and can shift. You need to evaluate scrolling strategies and consistency separately.

## Key takeaways

- `ScrollPosition.offset()` expresses that no element has been passed yet; `offset(0)` expresses continuing after the element at index 0.
- Offset scrolling uses an exclusive marker, unlike the number of elements to skip in standard offset pagination.
- Use the position provided by Window for the last processed element; do not manually add to it or substitute id for offset.
- Check for an empty window and continuation capability before obtaining a position or calling the next query.
- Cursors must preserve the initial state alongside query context; using the right factory does not inherently create a snapshot or eliminate deep-offset costs.
