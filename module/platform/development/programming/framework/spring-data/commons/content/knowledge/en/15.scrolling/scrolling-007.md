# Obtaining the Next Position with Window.positionAt

## 1. Which element should the continuation position come from?

Scrolling splits an ordered result set into data windows. After reading a window, the application needs to know where to start the next read. In Spring Data Commons, `Window<T>` provides the content, whether more data remains, and the `positionAt` method to obtain the position associated with an element in the window.

The commonly used pattern is:

```java
ScrollPosition next = window.positionAt(window.size() - 1);
```

This pattern is only correct when the window is non-empty and the application wants to continue after the last element of the window. If only part of the window has been successfully processed, the checkpoint may need to be taken at a different element.

This lesson focuses on the relationship between the index inside Window, ScrollPosition, and processing state. These are shared Commons abstractions; the data store module determines scroll query capability, how offset or keyset positions are built, and which result types are supported.

Repository examples assume the project's module and version support derived queries returning Window with the corresponding ScrollPosition type. Entity mapping and data store integration still must be configured properly.

## 2. Core contract of positionAt

With the overload accepting an index, the usage form is:

```java
ScrollPosition position = window.positionAt(index);
```

The `Window` and `ScrollPosition` types belong to `org.springframework.data.domain`.

The method accepts a valid index of an element **inside the current Window** and returns the ScrollPosition associated with that element. Indexing starts at 0.

```text
0 <= index < window.size()
```

Four things to keep clear:

1. The argument is the window's local index, not an entity id.
2. The argument is not a global offset across the entire dataset.
3. The result is a ScrollPosition, not the number of the next page.
4. Obtaining the position does not call the repository to read a new window.

The application must pass the received position into an appropriate query call to continue.

### 2.1. Continuing under exclusive marker semantics

Scrolling uses a position as an already-passed marker. With the same query, sort, and appropriate scrolling mechanism, the next read continues after the element associated with the marker, rather than intentionally returning the marker element itself again.

If the current window is `[A, B, C]`:

| Position taken from | Continuation meaning |
| --- | --- |
| `positionAt(0)` | After A; B and C can still appear in the next read |
| `positionAt(1)` | After B; C has not been passed yet |
| `positionAt(2)` | After C; appropriate if the whole window has been processed |

This is why you do not pick a position arbitrarily just to "go to the next window". You must know which part of the window has been consumed under the processing contract.

### 2.2. Do not manually add one step to the returned position

The position already expresses the marker that the scrolling mechanism knows how to continue after. If the application manually adds to an offset or modifies keys to skip one more element, it can lose data.

Pass the ScrollPosition provided by Window in the exact type accepted by the query method, rather than turning it into a page number or a next id yourself.

## 3. Local index is not global position

Suppose the ordered result is A, B, C, D, E, F and each window returns three elements.

| Window | Local index | Element | Offset position of element in example |
| --- | --- | --- | --- |
| First | 0 | A | 0 |
| First | 1 | B | 1 |
| First | 2 | C | 2 |
| Second | 0 | D | 3 |
| Second | 1 | E | 4 |
| Second | 2 | F | 5 |

In the second window, `positionAt(2)` still takes the number 2, yet the created offset position must tie to F at global position 5 in the example.

The application does not need to calculate `offset + index` manually and pass that sum to `positionAt`. The Window creation mechanism is already responsible for linking an element to its source position.

Nor may you pass `F.getId()` to the index overload simply because id happens to be a small number. Identifier and index belong to two different semantic domains.

### 3.1. Actual size differs from maximum limit

If a query limits to 50 elements yet the last window only has 7, the last element has index 6. Using the constant 49 will go out of bounds.

```java
int lastIndex = window.size() - 1;
ScrollPosition afterLast = window.positionAt(lastIndex);
```

This snippet must check `window.isEmpty()` first. For an empty window, size is 0 and lastIndex is -1; there is no element from which to obtain a position.

If a module reads an extra element to determine `hasNext`, that lookahead element is not necessarily inside the public Window content. Do not use the limit or internal row count to construct an index outside the Window.

## 4. Initial position and position of the first element are not the same

For offset-based scrolling, Spring Data Commons has a way to express the starting point:

```java
OffsetScrollPosition start = ScrollPosition.offset();
```

This starting point does not yet represent having passed any element. It differs from:

```java
OffsetScrollPosition afterFirst = ScrollPosition.offset(0);
```

Under exclusive marker continuation rules, offset 0 already expresses the position of the first element. Continuing from it moves after the first element, rather than starting from it.

Therefore, if you want to read from the beginning, do not replace `ScrollPosition.offset()` with `ScrollPosition.offset(0)` merely from being used to 0-based page numbers.

| Concept | Meaning |
| --- | --- |
| Initial offset position | No element passed yet |
| Offset position of element 0 | First element is already the continuation marker |
| Page number 0 | Request for the first page in the Pageable model |

These are different abstractions. Do not mechanically convert between them using just an integer.

With keyset, you must also use the initial position of the keyset mechanism, such as `ScrollPosition.keyset()`, rather than constructing a fake keyset outside the data contract.

## 5. Example reading offset windows

Assume an `EventRecord` entity has the following properties:

| Property | Illustrative type | Role |
| --- | --- | --- |
| `id` | Long | Unique identifier |
| `tenantId` | Long | Data scope |
| `status` | String | Status filter |
| `occurredAt` | Instant | Event timestamp used for sorting |

The example assumes sort keys are populated and ordered ascending by `occurredAt`, then `id`. Entity mapping depends on the module.

Repository for the offset mechanism:

```java
import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface EventRecordRepository
        extends Repository<EventRecord, Long> {

    Window<EventRecord>
    findFirst50ByTenantIdAndStatusOrderByOccurredAtAscIdAsc(
            Long tenantId,
            String status,
            OffsetScrollPosition position);
}
```

The limit keyword in the example defines the maximum number of elements per window per the query method capabilities supported by the module. It does not state that the entire filter has at most 50 events.

Illustrative loop using Java 17 or newer:

```java
import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public final class EventWindowReader {
    private final EventRecordRepository repository;

    public EventWindowReader(EventRecordRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public void consumeAll(
            Long tenantId,
            String status,
            Consumer<? super EventRecord> handler) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(handler, "handler");

        OffsetScrollPosition position = ScrollPosition.offset();

        while (true) {
            Window<EventRecord> window =
                    repository
                        .findFirst50ByTenantIdAndStatusOrderByOccurredAtAscIdAsc(
                                tenantId, status, position);

            if (window.isEmpty()) {
                if (window.hasNext()) {
                    throw new IllegalStateException(
                            "No element available to obtain a continuation position");
                }
                return;
            }

            for (EventRecord event : window) {
                handler.accept(event);
            }

            if (!window.hasNext()) {
                return;
            }

            ScrollPosition afterLast =
                    window.positionAt(window.size() - 1);

            if (!(afterLast instanceof OffsetScrollPosition next)) {
                throw new IllegalStateException(
                        "Offset query received an incompatible position type");
            }
            position = next;
        }
    }
}
```

Access context must establish the tenant permitted to be read. Simply passing a tenantId does not replace application permission checks.

### 5.1. Why must the new position be retained?

`positionAt` returns a value; it does not mutate the service's position variable on its own. If you keep calling the repository with the old position, the program may re-read the same window.

The assignment `position = next` is the loop's state transition step. Having a new Window in memory does not automatically advance the subsequent query.

### 5.2. Why check the position type?

`Window.positionAt(int)` returns the `ScrollPosition` abstraction, whereas the example query method accepts `OffsetScrollPosition`. Code should not force every position to offset without knowing which mechanism the query used.

Type checking keeps the contract between loader and caller explicit. If an implementation uses keyset, use the corresponding keyset query and state; do not mix the two position types.

This loop treats an empty window that still reports more data as an uncontinuable state under its contract: there is no valid element on which to call positionAt. A custom protocol allowing empty segments must provide an explicit way to advance, rather than inferring from index -1.

## 6. With keyset, the position holds keys rather than a sequence number

A corresponding query method can accept `KeysetScrollPosition` in a supporting module:

```java
Window<EventRecord>
findFirst50ByTenantIdAndStatusOrderByOccurredAtAscIdAsc(
        Long tenantId,
        String status,
        KeysetScrollPosition position);
```

This is the variant using `org.springframework.data.domain.KeysetScrollPosition`. The starting point is the initial keyset position; subsequent positions are obtained from the Window produced by the keyset path.

Suppose the last processed element has:

```text
occurredAt = 2026-01-10T10:00:00Z
id = 103
```

With ascending order over the two keys, the idea of the continuation condition is:

```text
occurredAt > lastOccurredAt
OR (occurredAt = lastOccurredAt AND id > lastId)
```

This condition must still be combined with tenant, status, and any query filters. This is an explanation for the specific ordering in the example, not a formula for the application to hand-build cursors for arbitrary data stores.

If sort directions or key counts change, the continuation condition changes as well. Therefore, obtaining the position from `window.positionAt(...)` lets the application use metadata the implementation attached to the element, rather than assuming incrementing id alone suffices.

Offset and keyset both use local index when calling positionAt, yet the ScrollPosition content differs. An index of 2 does not mean the keyset position will be the number 2.

A keyset position also does not indicate total element count or "which page number this is" across the whole result set.

## 7. Having a valid position differs from having a next window

`positionAt` is tied to a present element. `hasNext()` provides metadata about whether more data may follow per the current read. These two questions are independent.

| Window state | Can obtain an element's position? | Typical usage |
| --- | --- | --- |
| Non-empty, hasNext true | Yes, with a valid index | Process then take marker to read further |
| Non-empty, hasNext false | Still has positions of present elements | Can save checkpoint; usually no need to query immediately |
| Empty | No element to call positionAt | Stop or handle per source protocol |

A final Window with three elements still allows obtaining the position of the third element. Having no more data at read time does not strip that element of its position.

If an API returns a continuation token to users, it may choose not to return a token when `hasNext` is false. If a job needs a checkpoint of the last completed element, it may still need to store that position. These are two different policies for using metadata.

### 7.1. An empty Window does not produce a new checkpoint

Having no elements means there is no "last element" to turn into a position. Do not use `positionAt(0)`, `positionAt(-1)`, or a fake id as a substitute.

If a job already has a prior checkpoint, an empty read can keep the existing checkpoint and record completion status separately. If no element has been processed yet, the initial state remains distinct from the marker of the first element.

With a mutable source, an empty result or hasNext false reflects that read, not an assertion that new data will never arrive in the future. One-shot scan behavior and continuous tailing behavior must be designed separately.

## 8. Position is only meaningful within the corresponding query contract

A cursor is not a universal address that can be fed into any query. It must be interpreted together with:

- Tenant or user scope permitted to be viewed.
- Filters such as status, time range, or event type.
- Order and directions of sort keys.
- Offset or keyset mechanism.
- How the module maps data and extracts position keys.

For example, the previous window was read with `status = NEW`, yet the next call uses the same cursor with `status = DONE`. The two calls are traversing two different result sets. A position does not prove on its own that the second read is the continuation of the first.

Similarly, changing `occurredAt ASC, id ASC` to `occurredAt DESC, id DESC` does not merely change presentation. It changes what before and after mean along the scrolling journey.

### 8.1. Keep search state separate from position state

The application can keep a search session description containing filters and sort, with the cursor merely representing progress within that session. If changing filters is allowed, specify clearly whether to restart or use a specially designed transition mechanism.

Do not reuse an old cursor simply because its Java type is still ScrollPosition. The right type is a necessary condition, not sufficient for right query semantics.

### 8.2. Sort keys must meet module requirements

With keyset, the implementation needs key values to build the continuation condition. Execution paths requiring non-null keys must be supplied data satisfying that condition.

If a query returns a projection, verify the projection contains all properties the module needs to extract positions. Displaying only the event name does not mean the query can omit all sort keys and still create a valid cursor.

Do not wait until calling positionAt and try to fill a missing key value with null or 0. The issue must be resolved in the data contract and supported mapping mechanism.

## 9. Content mapping must not misalign indices with positions

### 9.1. One-to-one mapping preserving order

Window allows `map` to create a Window of another type. When mapping one-to-one through that API, position metadata is preserved with the window per the mapping contract:

```java
Window<EventView> views = window.map(event ->
        new EventView(event.getId(), event.getOccurredAt()));
```

`EventView` is an application DTO, for example a record using Java 17 or newer:

```java
import java.time.Instant;

public record EventView(Long id, Instant occurredAt) {
}
```

Positions remain bound to the same source element ordering. Mapping to a DTO itself does not turn an offset Window into a keyset Window or vice versa.

However, mapping after fetching data differs from selecting a projection directly in the repository. If a projection is used in a keyset query, it still must satisfy the module's key-extraction requirements.

### 9.2. Filtering or re-sorting a List is a different situation

Suppose the source Window has ids `[101, 102, 103]`. The UI drops element 102 and keeps only `[101, 103]`.

If you take `filtered.size() - 1`, the value is 1. Yet calling `window.positionAt(1)` on the source Window returns the position of 102, not 103.

This is the mistake of mixing two index systems. Similarly, if you re-sort the content List and then use the new order's index on the old Window, the cursor may not match the element the program thinks it is selecting.

If a filter defines the actual result set to traverse, push the condition into the appropriate query. If it is purely a presentation rule and the application still considers the entire source window consumed, the cursor must be based on the consumed source portion, not on the number of displayed elements.

### 9.3. Do not build a new Window yourself with mismatched metadata

A custom implementation must attach positions to the right elements and right indices. Copying a List while reusing a position function built for a different order can produce wrong cursors even though the result objects look valid.

To verify, compare the element at index i with the source position the next read will use, rather than only verifying the List has enough elements.

## 10. Checkpoints must reflect successfully processed parts

### 10.1. Loaded does not mean completed

Suppose a Window has `[A, B, C]`:

1. A is processed and recorded as successful.
2. Processing B fails.
3. C has not been processed yet.

If `positionAt(2)` was saved right after loading the Window, a rerun starts after C and may skip both B and C.

A progress-safe checkpoint at this point can only pass A, assuming A's success has been recorded under the contract. The position to take is `positionAt(0)`.

Therefore, the last-element pattern only applies after the entire corresponding chunk is confirmed complete, or after a batch transaction commits successfully.

### 10.2. Per-element checkpointing model

Illustrative application-layer code may look like:

```java
for (int index = 0; index < window.size(); index++) {
    EventRecord event = window.getContent().get(index);

    processAndCommit(event);

    ScrollPosition completed = window.positionAt(index);
    checkpointStore.save(completed);
}
```

`processAndCommit` and `checkpointStore` are application-designed contracts, not built-in Commons methods. The example assumes an error stops the flow rather than being ignored while continuing to advance the checkpoint.

After processing succeeds yet before saving the checkpoint, there is still a window in which the process could stop. A rerun may re-process an element that already produced side effects.

If the checkpoint is saved before the side effect, there is conversely a risk of omission. Calling positionAt alone does not create an exactly-once guarantee. You need transaction policies, idempotency, or write coordination mechanisms appropriate for real systems.

### 10.3. Parallel processing requires a contiguous completed prefix

Suppose C finishes before B because handlers run in parallel. You must not save C's position merely because it is the completed element with the highest index.

A checkpoint advancing past C means everything before and up to C has been accepted as complete. If B is still failing or has not run, that position would jump over an unprocessed gap.

You must track the contiguous completed prefix in query order, rather than picking the highest id or last-completed task. With multi-key sorts, the largest id is not necessarily the last element in the traversal order either.

### 10.4. Do not silently ignore handler errors

If the system has a policy allowing a failed event to be skipped, that state must be explicitly recorded per the processing contract. Do not simply catch all exceptions, continue to the end of the Window, and mark the entire Window as successfully processed.

Cursor selection is part of confirmed progress, not a tool for hiding processing errors.

## 11. Mutable datasets can make positions insufficient for complete traversal

### 11.1. Offset is affected when the matching set shrinks

Suppose the filter is status NEW and initial data has A, B, C, D, E, F. The first window returns A, B, C with corresponding offset positions.

If the handler changes A, B, C to DONE and the changes are visible in the next query, the NEW set has D, E, F left. Continuing with an offset after three elements can skip D, E, F because the first three positions of the current set have changed.

In this situation, calling `positionAt(window.size() - 1)` may be completely right for the read Window. The mistake lies in expecting a count-based position to express the same progress after the matching set was altered.

### 11.2. Keyset helps when keys are stable, yet is not a snapshot

A keyset path over immutable keys can continue with a condition after C's keys without skipping three rows by count. This can fit certain read-and-mutate-status jobs better.

However, keyset does not freeze data on its own. If a record's sort key changes or a new record is added into the already-traversed key region, a single scan still may not carry the meaning "all data at all times".

You must identify the task's requirement: traversing a snapshot, traversing a fixed set of identifiers, processing eligible data at read time, or continuously tailing new data. Each requirement has a different consistency design.

### 11.3. Per-handler transactions do not span the entire journey

Each event may be processed in its own transaction. That does not automatically make all windows observe a single snapshot or make checkpoints atomic with all external side effects.

When stronger guarantees are needed, transaction boundaries and progress persistence mechanisms must be designed accordingly. Do not infer those guarantees merely because the repository returns a Window.

## 12. Storing and exchanging continuation positions

### 12.1. Do not use toString as a storage contract

A ScrollPosition may have a string representation useful for diagnostics. Do not assume `toString()` is a persistent storage format or API token that can be reliably parsed across versions.

If checkpoints must be saved or cursors returned externally, the application must have a format and adapter matching the capabilities of the chosen version, module, and scrolling strategy.

### 12.2. Information to bind to the cursor

A progress-storage contract may need:

| Component | Reason |
| --- | --- |
| Format version | Handle structural changes to tokens or models |
| Position type | Distinguish offset from keyset |
| Data scope | Prevent applying cursor to another tenant or viewable set |
| Filter or search session identifier | Keep the same result set |
| Sort description | Keep the same order and directions |
| Position value | Offset or keys needed for the continuation step |
| Processing state | Distinguish reading, completed, or needs retry |

This is application-design data, not a standard Commons token schema.

Timestamp and identifier keys must preserve exact types and precision. For example, losing precision on a timestamp during conversion can make the keyset condition no longer correspond to the marker element.

An incoming cursor still must be validated against current access scope; having a read position does not grant access to another tenant or filter.

### 12.3. Do not reconstruct missing keys yourself

If a keyset position needs multiple keys, do not store only id and assume it suffices to continue reading by `occurredAt, id`. Nor should you fill a missing key value with a default just to make the query run.

Use position-expression and construction mechanisms supported by your version, with an adapter carrying clear responsibility. If an old token is no longer compatible with a new sort contract, have an explicit handling policy rather than silently reinterpreting it.

## 13. Common mistakes when using positionAt

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Misses first element | Used offset 0 instead of initial position | Distinguish initial from element 0's marker |
| Index error on last window | Used limit 50 instead of actual size | Check emptiness, use size minus 1 |
| Re-reads same Window | Did not assign or pass new position | Compare input position on each call |
| Skips B and C after B fails | Checkpointed last element too early | Tie checkpoint to confirmed completion |
| Cursor only works on first window | Mixed local index with global offset | Argument to positionAt is always relative to current Window |
| Position type cast error | Mixed keyset and offset | Keep the query method's exact type |
| Cursor drifts after map or filter | Used modified List's index on source Window | Keep element-to-position mapping in order |
| Confusing results after changing filter | Old cursor belongs to different query set | Keep or validate query description with cursor |
| Skips items when updating NEW to DONE | Offset running over a shrinking set | Re-evaluate scrolling strategy and consistency |
| HasNext false yet new data arrives later | Mistook single-read metadata for permanent state | Distinguish current scan from tailing new data |

When diagnosing, compare filter, sort, position type, Window size, and actual marker element. You do not need to rely on internal proxy class names to explain most of these errors.

## 14. Verification cases in real projects

| Case | What to guard against |
| --- | --- |
| Empty initial result | Do not call positionAt when there are no elements |
| Single element only | Last index is 0, not 1 |
| Final window shorter than limit | Pick index using actual size |
| Multiple windows on stable data | No unintended lost or duplicated elements |
| Second window onward | Index still starts at 0, source position remains accurate |
| Continuing from middle index | Exactly what follows marker, does not skip entire Window |
| Non-empty final Window | Still has valid positions for saving checkpoints |
| Initial offset vs offset 0 | Does not unintentionally drop first element |
| Multiple equal occurredAt values | Secondary key produces right order and continuation marker |
| Query returning projection | Has enough data for module to extract position |
| Handler fails mid-Window | Checkpoint does not advance past unconfirmed items |
| Checkpoint save fails | Does not implicitly mark complete; retry behavior defined |
| Parallel processing | Advances only past contiguous completed prefix |
| Changing filter or sort | Does not reuse cursor against contract |
| Reading and mutating status in same job | Does not skip data because matching set changes |

A pre-built Window can help verify index-selection logic or handler progress. It does not prove the module's scroll query mapped keys, offsets, and limits correctly against the data store.

Those properties require integration verification with the module and representative data. In particular, if all timestamps differ or element counts are always smaller than the limit, tests are not sufficient to catch secondary-key bugs and multi-window transitions.

Do not use repository call counts alone to conclude every element was processed. Compare identities, ordering, and completion states of observed data.

## 15. Workflow for using positionAt in a read loop

1. **Choose a supported query and scrolling strategy.** Keep filters and sort explicit.
2. **Initialize with the initial position of the right type.** Do not confuse initial with an existing element's marker.
3. **Read the Window and check emptiness.** Do not compute the last index before knowing elements exist.
4. **Process the data portion to consume.** Record success per the task's contract.
5. **Select the index of the last confirmed element in the prefix.** If the whole Window succeeded, usually size minus 1.
6. **Obtain the ScrollPosition via positionAt.** Do not manually add offsets or keys.
7. **Save the checkpoint or pass the position to the next query.** Preserve the right type and query context.
8. **Use hasNext to decide whether to continue reading in the current pass.** Distinguish this metadata from persistent checkpoints and future data states.
9. **Handle mutations and retries intentionally.** Do not treat a read position as an exactly-once or snapshot guarantee.

## 16. Self-assessment scenarios

### A. Final window has 7 elements

The query limits to 50 elements. The author always calls `positionAt(49)` after processing, even on the final window that has only 7 elements.

Identify the right index and the condition to check before computing the index. Explain why query limit is not the size of every Window.

### B. First element missing

The program starts with `ScrollPosition.offset(0)` assuming the number 0 always means starting from the beginning.

Distinguish the initial position from the position of the first element. State how to test to catch the skipped element.

### C. Checkpoint before processing

Window has A, B, C. The job saves the position after C as soon as loading finishes, then fails at B.

Explain the risk of omission upon rerun. Identify which position can be saved if only A completed and what policy is needed for the gap between side effects and saving the checkpoint.

### D. Index after filtering

Source Window has `[101, 102, 103]`, filtered display List has `[101, 103]`. The program calls `window.positionAt(filtered.size() - 1)`.

Point out which element the position actually binds to. Propose how to keep the right relationship between consumed source data and cursor.

### E. Reading NEW then changing to DONE

A job uses offset, reads a window of NEW items, and changes all of them to DONE before calling again. Some remaining NEW events are never processed.

Explain how a shrinking matching set causes count-based positions to lose their intended meaning. Evaluate what must remain stable if switching to keyset or another strategy.

### F. Task C finishes before B

Three elements are processed in parallel. A and C finish while B is still failing; the system wants to save C's position because it is the largest completed index.

Explain why a checkpoint needs a contiguous completed prefix and how to reason properly about progress in query order.
